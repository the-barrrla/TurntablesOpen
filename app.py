"""Локальная вики для DnD-пати.

Запуск:  python app.py   (по умолчанию http://127.0.0.1:5000)
"""
import hashlib
import json
import math
import os
import re
import secrets
import sqlite3
import tempfile
import threading
import time
import uuid
import zipfile
from contextlib import closing
from datetime import datetime, timedelta
import functools
from functools import wraps
from html import unescape as html_unescape

import markdown
import xml.etree.ElementTree as etree
from markdown.extensions.toc import slugify_unicode
from markdown.inlinepatterns import InlineProcessor, SimpleTagInlineProcessor
from markdown.util import AtomicString
from flask import (Flask, Request, abort, after_this_request, flash, g, has_request_context, redirect, render_template, request,
                   jsonify, send_file, send_from_directory, session, url_for)
from markupsafe import Markup, escape
from werkzeug.datastructures import MultiDict
from werkzeug.formparser import FormDataParser
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from turntables import accounts     # имя и логин: правила и поиск аккаунта при входе
from turntables import login_guard  # предел попыток входа: пауза после неверных паролей подряд
from turntables import md_budget    # предел времени на разбор разметки одного текста
from turntables import bestiary
from turntables import dragon_templates   # шаблоны драколича и теневого дракона: кнопка у дракона в бестиарии
from turntables import md_images    # картинка из текста человека: свой адрес — только файл
from turntables import pic_safe     # присланная картинка: холст проверяется до разбора
from turntables import site_addr    # адрес сайта для ТВ и телефонов: вместо 127.0.0.1 — адрес компьютера в сети
from turntables import spell_adds as combat_spell_adds    # что держат концентрацией и каким кругом
from turntables import spell_effects    # заклинания, которые сайт применяет сам (окно «Действие», начало хода)
from turntables import monster_spells   # заклинания врагов из статблока: «Использование заклинаний», «Врождённое колдовство»
from turntables import class_numbers      # числа книжных умений: одна таблица на лист, бой и справочник
from turntables import class_links        # книжные умения у своих классов и подклассов
from turntables import class_options
from turntables import multiclass         # несколько классов у героя: путь по уровням, лист глазами каждого класса
from turntables import level_start        # герой не на стартовом уровне кампании: цепочка повышений, понизить, проверка листа
from turntables import passed_levels      # старт не с 1 уровня: повышения характеристик и хиты за пройденные уровни
from turntables import combat_rules
from turntables import contagion          # «Заражение»: счёт спасбросков и шесть болезней
from turntables import conc_holds         # состояние цели живёт, пока заклинатель держит концентрацию
from turntables import explain
from turntables import classes_data
from turntables import levelup_view      # подача повышения уровня: шапка, блоки, итог, «Последние приобретения»
from turntables import companions
from turntables import dnd_data
from turntables import proficiencies
from turntables import race_copy
from turntables import rune_item          # «Ваятель рун»: заклинания рун — пока предмет с рунами при герое
from turntables import inventory
from turntables import homebrew_spells     # homebrew-заклинания: какой архетип открывает
from turntables import hero_limit         # предел героев на игрока
from turntables import attunement         # предел настройки на магические предметы: число кампании
from turntables import ac_effects
from turntables import auras               # ауры на союзников: спасброски, КД, урон, сопротивление
from turntables import travel as travel_mod
from turntables import journey as journey_mod
from turntables import party_rules, sky as sky_mod, stage as stage_mod
from turntables import boss_more, boss_phases
from turntables import food as food_mod, food_tavern      # еда и голод: котёл отряда, вода, порча, меню таверны
from turntables import spell_rules
from turntables import page_cache          # собранные шаблоны страниц
from turntables import db_copies           # копия базы: запись с проверкой
from turntables import table_seen          # таблица боя: пишем только то, что Мастер изменил сам
from turntables import speeds              # ходьба, полёт, плавание, лазание, копание
from turntables import sidekicks           # напарники: НПС с классом бойца, эксперта или заклинателя
from turntables import book_rules         # допуск книг для рас, подклассов и предысторий
from turntables import fonts as fonts_mod
from turntables import starting_equipment
from turntables import webpush
from turntables import world_calendar as wcal
from turntables import fx_hits
from turntables import rules_text
from turntables import tracker
from turntables import resource_help     # пояснения к ресурсам трекера: текст умения из правил
from turntables import marks as marks_mod
from turntables import turn_panel
from turntables import hero_lock                  # согласованный герой: правку игрока решает Мастер
from turntables import rulings as rulings_mod     # «Не по правилам» — решает Мастер

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DND_DATA_DIR", os.path.join(BASE_DIR, "data"))
DB_PATH = os.path.join(DATA_DIR, "wiki.db")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
PORTRAIT_DIR = os.path.join(DATA_DIR, "portraits")
PORTRAIT_MAX_BYTES = 15 * 1024 * 1024      # максимальный размер загружаемого портрета
PORTRAIT_MAX_SIDE = 1024                   # портрет ужимается до 1024 px по большей стороне
CHARACTER_REVISION_LIMIT = 50              # сколько версий персонажа хранить
SECRET_FILE = os.path.join(DATA_DIR, "secret_key")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
TLS_DIR = os.path.join(DATA_DIR, "tls")
HANDOUT_DIR = os.path.join(DATA_DIR, "handouts")
MAP_DIR = os.path.join(DATA_DIR, "maps")            # карты кампаний (раздел «Карта»)
UPLOAD_MAX_BYTES = 20 * 1024 * 1024        # картинки вики
HTTPS = os.environ.get("DND_HTTPS", "").strip().lower() in ("1", "true", "yes", "on", "да")
BACKUP_KEEP = 20                           # сколько автоматических копий базы хранить (старые удаляются)
ALLOWED_IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "webp"}
# PDF, звук и видео в статьях вики: ![[карта.pdf]], ![[тема.mp3]], ![[ролик.mp4]] (render_content, media_html)
MEDIA_EXT = {"pdf": "pdf", "mp3": "audio", "ogg": "audio", "oga": "audio", "opus": "audio", "m4a": "audio", "wav": "audio",
             "flac": "audio", "mp4": "video", "webm": "video", "m4v": "video", "mov": "video", "ogv": "video"}
MEDIA_MIME = {"pdf": "application/pdf", "mp3": "audio/mpeg", "ogg": "audio/ogg", "oga": "audio/ogg", "opus": "audio/ogg",
              "m4a": "audio/mp4", "wav": "audio/wav", "flac": "audio/flac", "mp4": "video/mp4", "webm": "video/webm",
              "m4v": "video/mp4", "mov": "video/quicktime", "ogv": "video/ogg"}
MEDIA_MAX_BYTES = 150 * 1024 * 1024       # PDF, звук и видео вики

SITE_NAME = "Turntables"
SITE_TAGLINE = "A companion for tabletop campaigns"
LEGACY_WORLD_NAME = SITE_NAME
WORLD_NAME_MAX = 80


def load_styles():
    """Стили оформления — из static/tokens.css, чтобы был один
    источник: стиль задаёт шкалы и шрифты, тема стиля — цвета. Первая тема и первый шрифт стиля — по умолчанию."""
    css = open(os.path.join(BASE_DIR, "static", "tokens.css"), encoding="utf-8").read()
    styles = []
    for name, sid in re.findall(r'/\* -{5,} (.+?) -{5,} \*/\s*\n\[data-style="([a-z]+)"\]', css):
        themes = []
        for tid, tname, body in re.findall(r'\[data-style="' + sid + r'"\]:is\(\[data-theme="([a-z0-9]+)"\][^{]*\{\s*/\*\s*(.+?)\s*\*/([^}]*)\}', css):
            def color(var, body=body):
                m = re.search(r"--" + var + r":\s*(#[0-9a-fA-F]{6})", body)
                return m.group(1) if m else "#000000"
            note = re.search(r"\(([^)]*)\)\s*$", tname)
            themes.append({"id": tid, "name": re.sub(r"\s*\([^)]*\)\s*$", "", tname), "note": note.group(1) if note else "",
                           "scheme": "light" if "color-scheme: light" in body else "dark",
                           "c": [color("bg"), color("panel"), color("accent"), color("text")]})
        fonts, font_css = [], {}
        for fid, fname, body in re.findall(r'\[data-style="' + sid + r'"\]\[data-font="([a-z0-9]+)"\]\s*\{\s*/\*\s*(.+?)\s*\*/([^}]*)\}', css):
            fonts.append((fid, fname))
            # шрифты варианта — чтобы в окнах оформления каждый вариант был показан своим шрифтом
            font_css[fid] = {k: (re.search(r"--font-" + k + r":\s*([^;]+);", body) or [None, ""])[1].strip() for k in ("head", "ui", "body", "num")}
        style = {"id": sid, "name": re.sub(r"\s*\(по умолчанию\)", "", name), "themes": themes, "fonts": fonts, "font_css": font_css}
        # выбор шрифта по ролям (turntables/fonts.py): свои семейства стиля, остальные по видам, семейства каждого набора
        style["families_own"], style["family_groups"] = fonts_mod.style_families(sid)
        style["set_families"] = fonts_mod.set_families(style)
        styles.append(style)
    return styles


STYLES = load_styles()
STYLES_BY_ID = {st["id"]: st for st in STYLES}
DEFAULT_STYLE = "sukno"     # решение Мастера (12.11.2026): всем — «Сукно и свечи» с его темой по умолчанию
# стили в быстром меню «Оформление» (решение Мастера, 18.11.2026); остальные — на странице «Все настройки оформления»
QUICK_STYLES = ["sukno", "pult", "letopis", "paper"]
TEXT_SCALES = [("s", "Меньше", ".95"), ("m", "Обычный", "1"), ("l", "Крупнее", "1.1"), ("xl", "Крупный", "1.25"), ("xxl", "Очень крупный", "1.45")]
FONTS = [("serif", "Книга"), ("sans", "Ясность"),
         ("ptserif", "Летопись"), ("golostext", "Голос"),
         ("spectral", "Свиток"), ("comfortaa", "Облачко"),
         ("montserrat", "Город"), ("rubik", "Мозаика")]
# font — набор шрифтов стиля; шрифты отдельных ролей поверх набора хранятся по стилям в ui_font_roles (turntables/fonts.py).
UI_DEFAULTS = {"style": DEFAULT_STYLE, "theme": "tavern", "scale": "m", "font": "alegreya", "hpbar": "bar", "insp": "gem",
               "slots": "pip", "hitdice": "cube", "deathsv": "icons", "concv": "thread", "turnmark": "glass",
               "cond": "seal", "res": "token", "exh": "steps", "hphide": "veil", "ini": "d20"}
# тема и основной шрифт проверяются ещё и по спискам выбранного стиля (ui_prefs), остальное — по общим спискам
UI_ALLOWED = {"style": set(STYLES_BY_ID), "theme": {t["id"] for st in STYLES for t in st["themes"]},
              "scale": {k for k, _, _ in TEXT_SCALES}, "font": {f for st in STYLES for f, _ in st["fonts"]},
              # вид хитов и вдохновения в трекере героя (templates/_hero_parts.html) — «Все настройки оформления» → «Хиты и вдохновение»
              "hpbar": {"bar", "gauge", "heart", "chain"}, "insp": {"gem", "star", "coin", "candle"},
              # ячейки заклинаний, кости хитов, спасброски от смерти, концентрация и маркер хода в бою — там же
              "slots": {"pip", "crystal", "seal", "rune"}, "hitdice": {"cube", "counter", "flask", "face"},
              "deathsv": {"icons", "pip", "scale", "ring"}, "concv": {"thread", "line", "orb", "sigil"},
              "turnmark": {"glass", "arrow", "flag", "sword"},
              # состояния, ресурсы и истощение в трекере, скрытые хиты врагов и инициатива в таблице боя — там же
              "cond": {"seal", "chip", "card", "ribbon"}, "res": {"token", "counter", "bar", "tile"},
              "exh": {"steps", "line", "candle", "stone"}, "hphide": {"veil", "text", "fog", "shield"},
              "ini": {"d20", "num", "scroll", "medal"}}


def style_theme(style, theme_id):
    """Тема стиля по id или первая (по умолчанию)."""
    return next((t for t in style["themes"] if t["id"] == theme_id), style["themes"][0])

CHARACTER_STATUSES = {"alive": "Жив", "dead": "Погиб", "missing": "Пропал без вести",
                      "left": "Покинул отряд"}

# Разделы вики — как папки Development в Obsidian. Категория статьи — «Раздел»
# или «Раздел / Подраздел».
WIKI_SECTIONS = [
    ("Мир", ["Магия", "Планы", "Звёздная система"]),
    ("Пантеон", ["Культы", "Мёртвые боги", "Полубоги", "Фундаментальные боги", "Боги"]),
    ("География", ["Континенты", "Достопримечательности", "Карты", "Регионы",
                   "Поселения", "Государства", "Дикие земли"]),
    ("Фракции и NPC", ["Фракции", "NPC", "Места"]),
    ("Народы", ["Культуры", "Языки", "Имена", "Расы"]),
    ("Флора и фауна", ["Биомы"]),
    ("Артефакты", ["Материалы"]),
    ("История", ["Эпохи", "События"]),
    ("Кампании", ["Персонажи игроков", "Сессии", "Статблоки", "Раздаточные материалы",
                  "Подготовка"]),
    ("Мастерская", ["Черновики", "Таблицы случайностей"]),
    ("Ресурсы", ["Аудио", "Файлы", "Правила"]),
    ("Правила", []),
]
CATEGORY_SEP = " / "
# Разделы вики: значок и цвет (плитки на главной, точка раздела в «Все статьи», карточка при наведении)
WIKI_TONES = {"Мир": ("u-compass", "var(--accent)"), "Пантеон": ("u-crown", "var(--secret)"), "География": ("u-map", "var(--green)"),
              "Фракции и NPC": ("u-flag", "light-dark(#986014,#dfb66c)"), "Народы": ("u-users", "var(--blue)"),
              "Флора и фауна": ("u-leaf", "light-dark(#3c721e,#9ad26b)"), "Артефакты": ("u-gem", "light-dark(#20746d,#76d1c6)"),
              "История": ("u-hourglass", "var(--accent2)"), "Кампании": ("u-shield", "light-dark(#2c659a,#89c4ed)"),
              "Мастерская": ("u-quill", "light-dark(#635948,#bcae98)"), "Ресурсы": ("u-book", "var(--accent)"), "Правила": ("u-scroll", "var(--red)")}


def wiki_tone(category):
    """(значок, цвет) раздела по категории статьи «Раздел / Подраздел»."""
    return WIKI_TONES.get((category or "").split(CATEGORY_SEP, 1)[0], ("u-book", "var(--muted)"))


def plain_excerpt(text, n=170):
    """Начало статьи без разметки — для карточки-превью. Превью видят и игроки (список статей, метки на карте и поле),
    поэтому без шапки Obsidian и без тайного: %%…%%, > [!secret] и %% без пары (тайное, обрезанное на середине)."""
    t = player_text(bases.BLOCK_RE.sub(" ", MERMAID_FENCE_RE.sub(" ", FRONTMATTER_RE.sub("", text or "", count=1))))
    t = t.split("%%", 1)[0]
    t = re.sub(r"\[![^\]\s]+\][-+]?", "", t)                 # > [!note] Заголовок — без пометки вида
    t = re.sub(r"!\[\[[^\]]*\]\]", " ", t)                    # вставки ![[картинка.png]], ![[Книги.base#Вид]] — не текст
    t = re.sub(r"\[\[([^\]|]*\|)?([^\]]*)\]\]", r"\2", t)
    t = re.sub(r"^\s*#+\s.*$", "", t, flags=re.M)
    t = " ".join(re.sub(r"[*_>`#|\[\]]", "", t).split())
    return (t[:n].rsplit(" ", 1)[0] + "…") if len(t) > n else t
DEFAULT_CATEGORIES = [c for sec, subs in WIKI_SECTIONS
                      for c in [sec] + [sec + CATEGORY_SEP + sub for sub in subs]]

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(PORTRAIT_DIR, exist_ok=True)


def _load_secret_key():
    env = os.environ.get("DND_SECRET_KEY")
    if env:
        return env
    if os.path.exists(SECRET_FILE):
        with open(SECRET_FILE) as f:
            return f.read().strip()
    key = secrets.token_hex(32)
    with open(SECRET_FILE, "w") as f:
        f.write(key)
    return key


class FormParser(FormDataParser):
    """Перевод строки в поле — один знак и в браузере, и здесь. Форма присылает его двумя (\\r\\n), и текст ровно в предел поля
    терял на сервере хвост: по знаку за каждую строку."""
    def parse(self, stream, mimetype, content_length, options=None):
        stream, form, files = super().parse(stream, mimetype, content_length, options)
        return stream, self.cls([(k, v.replace("\r\n", "\n")) for k, v in form.items(multi=True)]), files


class SiteRequest(Request):
    form_data_parser_class = FormParser


app = Flask(__name__)
app.request_class = SiteRequest
app.config.update(
    SECRET_KEY=_load_secret_key(),
    MAX_CONTENT_LENGTH=160 * 1024 * 1024,     # раздаточные видео; у остальных загрузок — свои пределы
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=HTTPS,
)
INVITE_CODE = os.environ.get("DND_INVITE_CODE", "")

# --------------------------------------------------------------------------
# База данных
# --------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    is_admin      INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS world_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS wiki_seeds (
    id TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS articles (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    title_key  TEXT NOT NULL UNIQUE,
    category   TEXT NOT NULL DEFAULT '',
    content    TEXT NOT NULL DEFAULT '',
    is_secret  INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS revisions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    title      TEXT NOT NULL,
    category   TEXT NOT NULL,
    content    TEXT NOT NULL,
    is_secret  INTEGER NOT NULL DEFAULT 0,
    edited_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    edited_at  TEXT NOT NULL,
    comment    TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS links (
    from_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    to_key  TEXT NOT NULL,
    PRIMARY KEY (from_id, to_key)
);
CREATE INDEX IF NOT EXISTS idx_links_to ON links(to_key);
CREATE TABLE IF NOT EXISTS campaigns (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    number     INTEGER NOT NULL DEFAULT 1,
    name       TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'current',   -- current | finished
    summary    TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    number      INTEGER NOT NULL DEFAULT 1,
    title       TEXT NOT NULL DEFAULT '',
    date        TEXT NOT NULL DEFAULT '',
    recap       TEXT NOT NULL DEFAULT '',
    npcs        TEXT NOT NULL DEFAULT '',
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS characters (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id),
    owner_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    name        TEXT NOT NULL,
    data        TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    updated_by  INTEGER REFERENCES users(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS character_revisions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    campaign_id  INTEGER,
    owner_id     INTEGER,
    name         TEXT NOT NULL,
    data         TEXT NOT NULL,
    edited_by    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    edited_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_char_campaign ON characters(campaign_id);
CREATE TABLE IF NOT EXISTS character_drafts (   -- черновик героя, которого ещё создают: один на пользователя, пишется по ходу выбора
    owner_id    INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    campaign_id INTEGER,
    name        TEXT NOT NULL DEFAULT '',
    payload     TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS log_entries (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id    INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    session_number INTEGER,                    -- NULL — вне сессии
    ts             TEXT NOT NULL,              -- дата и время, до секунды
    sort           REAL NOT NULL,              -- порядок строк (вставленные заметки — между)
    kind           TEXT NOT NULL DEFAULT 'info',
    text           TEXT NOT NULL,
    user_id        INTEGER REFERENCES users(id) ON DELETE SET NULL,
    gm_only        INTEGER NOT NULL DEFAULT 0,
    inserted       INTEGER NOT NULL DEFAULT 0, -- заметка, вставленная позже
    undo           TEXT,                       -- снимок «до» для отмены
    undone         INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_log_campaign ON log_entries(campaign_id, sort);
CREATE TABLE IF NOT EXISTS items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_kind TEXT NOT NULL DEFAULT 'pc',     -- pc | npc
    owner_id   INTEGER NOT NULL,
    name       TEXT NOT NULL,
    kind       TEXT NOT NULL DEFAULT 'other',
    qty        INTEGER NOT NULL DEFAULT 1,
    weight     REAL NOT NULL DEFAULT 0,
    data       TEXT NOT NULL DEFAULT '{}',
    sort       INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_owner ON items(owner_kind, owner_id);
CREATE TABLE IF NOT EXISTS rests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL DEFAULT 'short',
    status      TEXT NOT NULL DEFAULT 'open',      -- open | closed
    created_at  TEXT NOT NULL,
    closed_at   TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS rest_dice (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    rest_id      INTEGER NOT NULL REFERENCES rests(id) ON DELETE CASCADE,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    dice         TEXT NOT NULL DEFAULT '[]',       -- [{"v": 5, "locked": true, "heal": 7}]
    done         INTEGER NOT NULL DEFAULT 0,
    hp0          INTEGER,                          -- хиты в начале отдыха: для итога привала
    kit          TEXT NOT NULL DEFAULT ''          -- заряд набора целителя (хоумрул, turntables/medkit.py): {"n": чей, "left": осталось}
);
CREATE TABLE IF NOT EXISTS monsters (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    data        TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS log_archives (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    text        TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chats (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    title       TEXT NOT NULL DEFAULT '',
    created_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_members (
    chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY (chat_id, user_id)
);
CREATE TABLE IF NOT EXISTS chat_messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id    INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    as_name    TEXT NOT NULL DEFAULT '',     -- от чьего лица (персонаж в момент отправки)
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chat_msg ON chat_messages(chat_id, id);
CREATE TABLE IF NOT EXISTS chat_reads (
    chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    last_id INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (chat_id, user_id)
);
CREATE TABLE IF NOT EXISTS handout_pins (    -- метки с заметками на картах-раздатках: ставить может кто угодно
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    handout_id INTEGER NOT NULL REFERENCES handouts(id) ON DELETE CASCADE,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    author     TEXT NOT NULL DEFAULT '',     -- подпись на момент создания (герой или «Мастер»)
    x          REAL NOT NULL,                -- доли картинки, 0..1
    y          REAL NOT NULL,
    text       TEXT NOT NULL DEFAULT '',
    scope      TEXT NOT NULL DEFAULT 'all',  -- all — видят все, me — автор и Мастер
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS combat_events (    -- итоги боя: каждое действие с уроном или лечением (пишется из окна «⚡ Действие»)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    combat_id   INTEGER NOT NULL,
    round       INTEGER NOT NULL DEFAULT 1,
    turn_name   TEXT NOT NULL DEFAULT '',     -- чей сейчас ход
    turn_side   TEXT NOT NULL DEFAULT '',     -- party | enemy
    actor       TEXT NOT NULL DEFAULT '',
    actor_side  TEXT NOT NULL DEFAULT '',
    target      TEXT NOT NULL DEFAULT '',
    target_key  TEXT NOT NULL DEFAULT '',     -- pc:N | npc:N | en:N
    target_side TEXT NOT NULL DEFAULT '',
    effect      TEXT NOT NULL,                -- damage | heal | temp
    amount      INTEGER NOT NULL DEFAULT 0,
    crit        INTEGER NOT NULL DEFAULT 0,
    defeated    INTEGER NOT NULL DEFAULT 0,
    dtype       TEXT NOT NULL DEFAULT '',
    label       TEXT NOT NULL DEFAULT '',
    hp_after    INTEGER,
    hp_max      INTEGER,
    created_at  TEXT NOT NULL,
    log_id      INTEGER                       -- запись лога этого действия: отменённое действие в итоги не идёт
);
CREATE INDEX IF NOT EXISTS idx_combat_events ON combat_events(combat_id, id);
CREATE TABLE IF NOT EXISTS combat_reports (   -- завершённые бои: участники и длительность (подробности — в combat_events)
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id    INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    combat_id      INTEGER NOT NULL UNIQUE,
    session_number INTEGER,
    started_at     TEXT NOT NULL DEFAULT '',
    ended_at       TEXT NOT NULL DEFAULT '',
    rounds         INTEGER NOT NULL DEFAULT 1,
    parts          TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS session_ratings (   -- оценка сессии игроком: настроение 1–5 и необязательный отзыв (виден Мастеру, с именем)
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    mood       INTEGER NOT NULL,
    comment    TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE (session_id, user_id)
);
CREATE TABLE IF NOT EXISTS levelups (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    from_level   INTEGER NOT NULL,
    status       TEXT NOT NULL DEFAULT 'pending',   -- pending | done | cancelled
    created_at   TEXT NOT NULL,
    done_at      TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS toasts (           -- всплывающие уведомления в углу: живут 3 минуты или до закрытия
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    text       TEXT NOT NULL,
    url        TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    dismissed  INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS gm_messages (      -- тайные послания Мастера: одна группа получателей — одно послание
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    batch       TEXT NOT NULL DEFAULT '',     -- послания, отправленные одной кнопкой (разные группы)
    body        TEXT NOT NULL,
    style       TEXT NOT NULL DEFAULT 'letter', -- letter | whisper | vision | voice | note, см. MESSAGE_STYLES
    sign        TEXT NOT NULL DEFAULT '',     -- подпись: '' — без подписи
    vanish      INTEGER NOT NULL DEFAULT 0,   -- исчезает через N секунд после открытия (0 — остаётся в «Посланиях»)
    typewriter  INTEGER NOT NULL DEFAULT 0,   -- текст проявляется по буквам
    sound       INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS gm_message_to (    -- кому послание и что с ним
    message_id   INTEGER NOT NULL REFERENCES gm_messages(id) ON DELETE CASCADE,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    delivered_at TEXT NOT NULL DEFAULT '',    -- окно открылось у игрока
    read_at      TEXT NOT NULL DEFAULT '',    -- «Прочитано» (или истекло время у исчезающего)
    PRIMARY KEY (message_id, user_id)
);
CREATE TABLE IF NOT EXISTS roll_requests (    -- «Мастер просит бросок»: проверка, скрытая Сл и герои
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    label       TEXT NOT NULL,                -- «Восприятие», «Спасбросок: Ловкость»…
    adv         TEXT NOT NULL DEFAULT '',     -- '' | adv | dis
    dc          INTEGER,                      -- скрытая Сл (игрок её не видит)
    note        TEXT NOT NULL DEFAULT '',     -- подсказка игроку: что происходит
    closed      INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS roll_request_to (  -- кому из героев и что выпало
    request_id   INTEGER NOT NULL REFERENCES roll_requests(id) ON DELETE CASCADE,
    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    bonus        INTEGER NOT NULL DEFAULT 0,  -- бонус героя на момент просьбы
    mode         TEXT NOT NULL DEFAULT '',    -- как бросал игрок: '' | adv | dis (по умолчанию — режим просьбы)
    die1         INTEGER,                     -- NULL — ещё не бросал
    die2         INTEGER,
    rolled       INTEGER,                     -- учтённое значение кости (с преимуществом или помехой)
    delivered_at TEXT NOT NULL DEFAULT '',
    rolled_at    TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (request_id, character_id)
);
CREATE TABLE IF NOT EXISTS roll_request_npc ( -- НПС в просьбе о броске: итог вписывает Мастер
    request_id INTEGER NOT NULL REFERENCES roll_requests(id) ON DELETE CASCADE,
    npc_id     INTEGER NOT NULL REFERENCES npcs(id) ON DELETE CASCADE,
    total      INTEGER,                       -- NULL — ещё не бросал
    rolled_at  TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (request_id, npc_id)
);
CREATE TABLE IF NOT EXISTS npc_state (
    npc_id     INTEGER PRIMARY KEY REFERENCES npcs(id) ON DELETE CASCADE,
    data       TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS character_state (
    character_id INTEGER PRIMARY KEY REFERENCES characters(id) ON DELETE CASCADE,
    data         TEXT NOT NULL DEFAULT '{}',
    updated_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS campaign_members (
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY (campaign_id, user_id)
);
CREATE TABLE IF NOT EXISTS npcs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    data        TEXT NOT NULL DEFAULT '{}',
    revealed    TEXT NOT NULL DEFAULT '[]',
    listed      INTEGER NOT NULL DEFAULT 1,
    portrait    TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS combats (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL UNIQUE REFERENCES campaigns(id) ON DELETE CASCADE,
    round       INTEGER NOT NULL DEFAULT 1,
    turn        INTEGER NOT NULL DEFAULT 0,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS combatants (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    combat_id   INTEGER NOT NULL REFERENCES combats(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL,              -- pc | npc | enemy
    ref_id      INTEGER,
    name        TEXT NOT NULL DEFAULT '',
    initiative  INTEGER,
    hp          INTEGER,
    hp_max      INTEGER,
    position    INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS last_actions (     -- последнее действие участника — для кнопки «Как в прошлый раз»
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    actor       TEXT NOT NULL,                 -- pc:1 / npc:2 / en:3
    label       TEXT NOT NULL DEFAULT '',
    data        TEXT NOT NULL DEFAULT '{}',    -- поля формы без выпавших чисел
    updated_at  TEXT NOT NULL,
    PRIMARY KEY (campaign_id, actor)
);
CREATE TABLE IF NOT EXISTS handouts (         -- раздаточные материалы (картинка, видео, звук, текст)
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id    INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    session_number INTEGER,                    -- в разделе какой сессии лежит
    title          TEXT NOT NULL,
    kind           TEXT NOT NULL DEFAULT 'image',
    file           TEXT NOT NULL DEFAULT '',   -- в data/handouts
    body           TEXT NOT NULL DEFAULT '',   -- текст записки или подпись (Markdown)
    replay         TEXT NOT NULL DEFAULT '{}', -- правила пересмотра, см. handout_replay()
    created_at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS handout_shows (    -- показы Мастером
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    handout_id INTEGER NOT NULL REFERENCES handouts(id) ON DELETE CASCADE,
    started_at TEXT NOT NULL,
    seconds    INTEGER,                        -- NULL — пока Мастер не закроет
    countdown  INTEGER NOT NULL DEFAULT 1,     -- игроки видят обратный отсчёт
    audience   TEXT NOT NULL DEFAULT '[]',     -- кому показан: [id игроков]
    ended_at   TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS handout_views (    -- пересмотры игроками
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    handout_id INTEGER NOT NULL REFERENCES handouts(id) ON DELETE CASCADE,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    started_at TEXT NOT NULL,
    seconds    INTEGER,
    ended_at   TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS journal_threads (  -- журнал отряда: задания, вопросы, зацепки
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL DEFAULT 'quest',   -- quest | question | lead | goal
    title       TEXT NOT NULL,
    body        TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'open',    -- open | done | failed | dropped
    pinned      INTEGER NOT NULL DEFAULT 0,
    author_id   INTEGER REFERENCES users(id) ON DELETE SET NULL,
    as_name     TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_at  TEXT NOT NULL,
    delete_req  INTEGER                         -- кто из игроков просит удалить (ждёт Мастера)
);
CREATE TABLE IF NOT EXISTS campaign_maps (     -- карты кампании: мир, регион, город; игроки видят опубликованные
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    file        TEXT NOT NULL,
    w           INTEGER NOT NULL,
    h           INTEGER NOT NULL,
    published   INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS map_places (        -- места на карте; статья вики — по названию
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id     INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    x          REAL NOT NULL,                  -- доли картинки, 0..1
    y          REAL NOT NULL,
    title      TEXT NOT NULL,
    kind       TEXT NOT NULL DEFAULT 'poi',
    article    TEXT NOT NULL DEFAULT '',
    note       TEXT NOT NULL DEFAULT '',
    hidden     INTEGER NOT NULL DEFAULT 0,     -- 1 — видит только Мастер
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS map_path (          -- путь отряда: последняя точка — где отряд сейчас
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id     INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    x          REAL NOT NULL,
    y          REAL NOT NULL,
    label      TEXT NOT NULL DEFAULT '',
    world_time INTEGER,                        -- время в мире (календарь), если задано
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS world_calendar (    -- календарь мира (общий для всех кампаний); нет строки — календарь по умолчанию
    id   INTEGER PRIMARY KEY CHECK (id = 1),
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS calendar_events (   -- отметки в календаре кампании: праздники, сроки, встречи
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    day         INTEGER NOT NULL,              -- номер дня от начала эпохи
    title       TEXT NOT NULL,
    note        TEXT NOT NULL DEFAULT '',
    gm_only     INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS push_subs (        -- push-уведомления «Ваш ход!»: подписки браузеров (одно устройство — одна строка)
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    endpoint   TEXT NOT NULL UNIQUE,
    p256dh     TEXT NOT NULL,
    auth       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS journal_tracks (   -- «закреплено у вас»: у каждого участника своя запись журнала на «Отряде»
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    thread_id   INTEGER NOT NULL REFERENCES journal_threads(id) ON DELETE CASCADE,
    created_at  TEXT NOT NULL,
    PRIMARY KEY (campaign_id, user_id)
);
CREATE TABLE IF NOT EXISTS journal_notes (    -- заметки, идеи, теории к записи журнала
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id  INTEGER NOT NULL REFERENCES journal_threads(id) ON DELETE CASCADE,
    kind       TEXT NOT NULL DEFAULT 'note',
    text       TEXT NOT NULL,
    author_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    as_name    TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_at TEXT NOT NULL,
    delete_req INTEGER
);
CREATE TABLE IF NOT EXISTS journal_events (   -- лента «что менялось» в журнале
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    thread_id   INTEGER,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    as_name     TEXT NOT NULL DEFAULT '',
    text        TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (            -- личные заметки: видят автор и Мастер
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_kind TEXT NOT NULL,                  -- npc | article | session | character | handout | loot | quest | campaign
    target_id   INTEGER NOT NULL,
    text        TEXT NOT NULL DEFAULT '',
    updated_at  TEXT NOT NULL,
    UNIQUE (user_id, target_kind, target_id)
);
CREATE TABLE IF NOT EXISTS fx_events (        -- события для анимаций у всего стола: сессия, отдых, конец боя, добыча
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL,
    data        TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS loot (             -- общая добыча отряда
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'other',
    qty         INTEGER NOT NULL DEFAULT 1,
    weight      REAL NOT NULL DEFAULT 0,
    data        TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS loot_coins (
    campaign_id INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
    data        TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS loot_deals (
    campaign_id INTEGER PRIMARY KEY REFERENCES campaigns(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL DEFAULT 1,
    data TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS tv_screen (        -- что сейчас на телевизоре (режим наблюдателя); одна строка, меняет пульт Мастера
    id          INTEGER PRIMARY KEY CHECK (id = 1),
    campaign_id INTEGER,
    page        TEXT NOT NULL DEFAULT 'party',   -- party | campaigns | recap | wiki
    arg         TEXT NOT NULL DEFAULT '',        -- номер сессии для recap, название статьи для wiki
    layout      TEXT NOT NULL DEFAULT 'table',   -- table («Стол») | scene («Сцена»)
    zoom        INTEGER NOT NULL DEFAULT 100,
    scroll      INTEGER NOT NULL DEFAULT 0,      -- прокрутка в шагах (на телевизоре шаг — полэкрана)
    seq         INTEGER NOT NULL DEFAULT 0,
    updated_at  TEXT NOT NULL DEFAULT '',
    style       TEXT NOT NULL DEFAULT '',        -- стиль и тема экрана — с пульта Мастера; пусто — стиль по умолчанию
    theme       TEXT NOT NULL DEFAULT '',
    saver       TEXT NOT NULL DEFAULT ''         -- заставка перерыва и простоя (TV_SAVERS): пусто — сюжеты сменяются случайно
);
CREATE TABLE IF NOT EXISTS tv_keys (          -- одноразовые коды входа наблюдателя на телевизоре
    code        TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tv_nav_commands (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    direction TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS request_keys (     -- номера уже выполненных запросов (поле rk): защита от повторной отправки
    key         TEXT PRIMARY KEY,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_char_rev ON character_revisions(character_id);
CREATE INDEX IF NOT EXISTS idx_rev_article ON revisions(article_id);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 5000")       # занятая база: ждать до 5 с, а не падать (поле пишет часто)
        g.db.execute("PRAGMA synchronous = NORMAL")      # с WAL этого достаточно: база не портится, запись быстрее
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def migrate(db):
    """Добавляет новые колонки в базы, созданные старыми версиями сайта."""
    def cols(table):
        return {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
    if "common_sound_only" not in cols("tv_screen"):
        db.execute("ALTER TABLE tv_screen ADD COLUMN common_sound_only INTEGER NOT NULL DEFAULT 0")
    if "nav" not in cols("tv_screen"):
        db.execute("ALTER TABLE tv_screen ADD COLUMN nav TEXT NOT NULL DEFAULT ''")
    for col in ("style", "theme", "saver"):
        if col not in cols("tv_screen"):
            db.execute(f"ALTER TABLE tv_screen ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
    # перерыв: до какого времени, когда начат, подпись, остановлен ли им таймер хода
    for col, decl in (("break_until", "TEXT NOT NULL DEFAULT ''"), ("break_started", "TEXT NOT NULL DEFAULT ''"),
                      ("break_note", "TEXT NOT NULL DEFAULT ''"), ("break_hold", "INTEGER NOT NULL DEFAULT 0"),
                      ("break_ended", "TEXT NOT NULL DEFAULT ''")):
        if col not in cols("sessions"):
            db.execute(f"ALTER TABLE sessions ADD COLUMN {col} {decl}")
    db.execute("CREATE TABLE IF NOT EXISTS break_ready (session_id INTEGER NOT NULL, user_id INTEGER NOT NULL,"
               " PRIMARY KEY (session_id, user_id))")
    if "log_id" not in cols("combat_events"):     # итоги боя: связь с записью лога — отменённые действия не считаются
        db.execute("ALTER TABLE combat_events ADD COLUMN log_id INTEGER")
    if "hp0" not in cols("rest_dice"):             # итог привала: сколько хитов было в начале отдыха
        db.execute("ALTER TABLE rest_dice ADD COLUMN hp0 INTEGER")
    if "kit" not in cols("rest_dice"):             # хоумрул «Кости хитов — только с набором целителя» (turntables/medkit.py)
        db.execute("ALTER TABLE rest_dice ADD COLUMN kit TEXT NOT NULL DEFAULT ''")
    if "back" not in cols("rest_dice"):            # что вернул привал: умения, ячейки — строка игрока в итоге (turntables/rest_day.py)
        db.execute("ALTER TABLE rest_dice ADD COLUMN back TEXT NOT NULL DEFAULT ''")
    if "last_seen" not in cols("users"):           # «был на сайте …» в пульте Мастера
        db.execute("ALTER TABLE users ADD COLUMN last_seen TEXT NOT NULL DEFAULT ''")
    for col in ("ui_style", "ui_theme", "ui_scale", "ui_font", "ui_font_head", "ui_font_ui", "ui_custom_theme", "ui_font_roles", "ui_hpbar", "ui_insp",
                "ui_slots", "ui_hitdice", "ui_deathsv", "ui_concv", "ui_turnmark",
                "ui_cond", "ui_res", "ui_exh", "ui_hphide", "ui_ini"):
        if col not in cols("users"):
            db.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
    # прежнее «Раздельно» (свой шрифт заголовков и кнопок) переезжает в выбор по ролям — в текущий стиль человека
    for uid, sid, head, btn in db.execute("SELECT id, ui_style, ui_font_head, ui_font_ui FROM users WHERE ui_font_roles = ''"
                                          " AND (ui_font_head NOT IN ('', 'same') OR ui_font_ui NOT IN ('', 'same'))").fetchall():
        roles = fonts_mod.legacy_roles(head, btn)
        store = {sid if sid in STYLES_BY_ID else DEFAULT_STYLE: roles} if roles else {}
        db.execute("UPDATE users SET ui_font_roles = ?, ui_font_head = '', ui_font_ui = '' WHERE id = ?", (fonts_mod.dump_store(store), uid))
    if "role" not in cols("users"):
        db.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT ''")      # 'spectator' — наблюдатель (телевизор)
    if "tutorial_seen" not in cols("users"):
        db.execute("ALTER TABLE users ADD COLUMN tutorial_seen INTEGER NOT NULL DEFAULT 0")
    if "tutorial_step" not in cols("users"):
        db.execute("ALTER TABLE users ADD COLUMN tutorial_step INTEGER NOT NULL DEFAULT 0")   # шаг туториала (0 — не начат)
        db.execute("ALTER TABLE users ADD COLUMN tutorial_on INTEGER NOT NULL DEFAULT 0")     # 1 — идёт сейчас
    if "pinned" not in cols("chat_members"):
        db.execute("ALTER TABLE chat_members ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0")          # закреплённая переписка
    if "hidden_at" not in cols("chat_members"):
        db.execute("ALTER TABLE chat_members ADD COLUMN hidden_at TEXT NOT NULL DEFAULT ''")         # «удалено у меня»: старше этого — не показываем
    ch = cols("characters")
    if "status" not in ch:
        db.execute("ALTER TABLE characters ADD COLUMN status TEXT NOT NULL DEFAULT 'alive'")
    if "portrait" not in ch:
        db.execute("ALTER TABLE characters ADD COLUMN portrait TEXT NOT NULL DEFAULT ''")
    if "portrait_mask" not in ch:       # выбранная вручную форма края портрета (-1 — по умолчанию)
        db.execute("ALTER TABLE characters ADD COLUMN portrait_mask INTEGER NOT NULL DEFAULT -1")
    if "approval" not in ch:            # согласование Мастером: draft / pending / rework / approved (прежние герои — согласованы)
        db.execute("ALTER TABLE characters ADD COLUMN approval TEXT NOT NULL DEFAULT 'approved'")
        db.execute("ALTER TABLE characters ADD COLUMN approval_note TEXT NOT NULL DEFAULT ''")
    if "portrait_crop" not in ch:       # последний кадр портрета «x,y,s» (доли исходника), чтобы окно кадра открывалось как сейчас
        db.execute("ALTER TABLE characters ADD COLUMN portrait_crop TEXT NOT NULL DEFAULT ''")
    camp = cols("campaigns")
    if "sandbox_user" not in camp:      # учебная кампания туториала: видит только этот пользователь
        db.execute("ALTER TABLE campaigns ADD COLUMN sandbox_user INTEGER")
    if "party_description" not in camp:
        db.execute("ALTER TABLE campaigns ADD COLUMN party_description TEXT NOT NULL DEFAULT ''")
    if "players_act" not in camp:
        db.execute("ALTER TABLE campaigns ADD COLUMN players_act INTEGER NOT NULL DEFAULT 0")
    if "live_version" not in camp:
        db.execute("ALTER TABLE campaigns ADD COLUMN live_version INTEGER NOT NULL DEFAULT 0")
    if "feats_off" not in camp:         # уровни, на которых Мастер выключил черты («6,10»); пусто — разрешены все
        db.execute("ALTER TABLE campaigns ADD COLUMN feats_off TEXT NOT NULL DEFAULT ''")
    for col, ddl in (("start_level", "INTEGER NOT NULL DEFAULT 1"),             # с какого уровня начинают новые герои
                     ("start_gold", "INTEGER NOT NULL DEFAULT 0"),              # сколько золотых получает новый герой
                     ("hp_mode", "TEXT NOT NULL DEFAULT 'choice'"),             # хиты при повышении: choice / roll / avg
                     ("multiclass", "TEXT NOT NULL DEFAULT 'off'"),             # новый класс при повышении: off / book (характеристики 13) / free
                     ("ability_methods", "TEXT NOT NULL DEFAULT 'standard,pointbuy,manual'"),
                     ("pointbuy_total", "INTEGER NOT NULL DEFAULT 27"),         # бюджет покупки очков (стандарт — 27)
                     ("enemy_hp_vis", "TEXT NOT NULL DEFAULT 'hidden'"),        # хиты врагов игрокам: hidden / bar / numbers
                     ("enemy_ac_vis", "INTEGER NOT NULL DEFAULT 0"),            # показывать ли КД врагов
                     ("weight_show", "INTEGER NOT NULL DEFAULT 1"),             # показывать ли игрокам вес предметов
                     ("tce_optional", "INTEGER NOT NULL DEFAULT 1"),            # опциональные умения и списки заклинаний Tasha
                     ("spell_books_off", "TEXT NOT NULL DEFAULT ''"),           # выключенные книги заклинаний: «xge,egw»
                     ("spells_off", "TEXT NOT NULL DEFAULT ''"),                # выключенные заклинания по одному: ID через запятую
                     ("books_off", "TEXT NOT NULL DEFAULT ''"),                 # выключенные книги, расы, подклассы и предыстории: JSON (book_rules)
                     ("variant_feat", "INTEGER NOT NULL DEFAULT 1"),            # черта варианта человека — сверх бесплатной на 1 уровне
                     ("heroes_max", "INTEGER NOT NULL DEFAULT 0"),              # сколько героев может быть у игрока (0 — без предела)
                     ("calm_since", "TEXT NOT NULL DEFAULT ''"),              # «Тихая сессия»: когда Мастер её включил (пусто — выключена)
                     ("attune_base", "INTEGER NOT NULL DEFAULT 3"),             # на сколько предметов можно настроиться (по книге — 3)
                     ("weight_warn", "INTEGER NOT NULL DEFAULT 0"),             # предупреждать о перегрузе
                     ("break_nudge", "INTEGER NOT NULL DEFAULT 1"),             # напоминание «Перерыв?» после долгой игры без перерыва
                     ("break_nudge_min", "INTEGER NOT NULL DEFAULT 90")):       # через сколько минут игры без перерыва напоминать
        if col not in camp:
            db.execute(f"ALTER TABLE campaigns ADD COLUMN {col} {ddl}")
    if "world_time" not in camp:        # время в мире кампании: минуты от начала эпохи (NULL — не задано)
        db.execute("ALTER TABLE campaigns ADD COLUMN world_time INTEGER")
    ses = cols("sessions")
    if "world_start" not in ses:        # время в мире на начале и конце сессии — «сколько прошло»
        db.execute("ALTER TABLE sessions ADD COLUMN world_start INTEGER")
        db.execute("ALTER TABLE sessions ADD COLUMN world_end INTEGER")
    if "status" not in ses:
        db.execute("ALTER TABLE sessions ADD COLUMN status TEXT NOT NULL DEFAULT 'planned'")
        db.execute("ALTER TABLE sessions ADD COLUMN started_at TEXT NOT NULL DEFAULT ''")
        db.execute("ALTER TABLE sessions ADD COLUMN finished_at TEXT NOT NULL DEFAULT ''")
    npc = cols("npcs")
    if "portrait_crop" not in npc:
        db.execute("ALTER TABLE npcs ADD COLUMN portrait_crop TEXT NOT NULL DEFAULT ''")
    if "portrait_mask" not in npc:      # форма края портрета, как у героя (-1 — клякса по номеру НПС)
        db.execute("ALTER TABLE npcs ADD COLUMN portrait_mask INTEGER NOT NULL DEFAULT -1")
    if "companion" not in npc:
        db.execute("ALTER TABLE npcs ADD COLUMN companion INTEGER NOT NULL DEFAULT 0")
        db.execute("ALTER TABLE npcs ADD COLUMN in_scene INTEGER NOT NULL DEFAULT 0")
    # НПС либо в сцене, либо в отряде (раньше можно было отметить оба)
    db.execute("UPDATE npcs SET in_scene = 0 WHERE companion = 1 AND in_scene = 1")
    if "state" not in cols("combatants"):
        db.execute("ALTER TABLE combatants ADD COLUMN state TEXT NOT NULL DEFAULT '{}'")
    if "econ" not in cols("combatants"):
        db.execute("ALTER TABLE combatants ADD COLUMN econ TEXT NOT NULL DEFAULT '{}'")
    if "monster" not in cols("combatants"):
        db.execute("ALTER TABLE combatants ADD COLUMN monster TEXT NOT NULL DEFAULT ''")
        db.execute("ALTER TABLE combatants ADD COLUMN ac INTEGER")
    if "defeated" not in cols("combatants"):
        db.execute("ALTER TABLE combatants ADD COLUMN defeated TEXT NOT NULL DEFAULT ''")      # поверженный враг: JSON с ударом, добившим его
    if "auto_defeat" not in cols("combats"):
        db.execute("ALTER TABLE combats ADD COLUMN auto_defeat INTEGER NOT NULL DEFAULT 1")    # автоматически добивать врагов и НПС с 0 хитов
    if "log_public" not in cols("campaigns"):
        db.execute("ALTER TABLE campaigns ADD COLUMN log_public INTEGER NOT NULL DEFAULT 0")
    if "private_to" not in cols("log_entries"):
        db.execute("ALTER TABLE log_entries ADD COLUMN private_to INTEGER")
    if "redo" not in cols("log_entries"):
        db.execute("ALTER TABLE log_entries ADD COLUMN redo TEXT")      # состояние после действия — для «Повторить» после отмены
    if "events" not in cols("combats"):
        db.execute("ALTER TABLE combats ADD COLUMN events TEXT NOT NULL DEFAULT '[]'")   # ждущие броски: смерть, повторные спасброски
    if "started_at" not in cols("combats"):
        db.execute("ALTER TABLE combats ADD COLUMN started_at TEXT NOT NULL DEFAULT ''")
    for col, ddl in (("turn_limit", "INTEGER NOT NULL DEFAULT 0"),      # таймер хода: лимит в секундах (0 — выключен)
                     ("turn_started", "TEXT NOT NULL DEFAULT ''"),     # когда начался текущий ход
                     ("turn_hold", "INTEGER NOT NULL DEFAULT -1")):    # -1 — идёт; иначе пауза с таким остатком секунд
        if col not in cols("combats"):
            db.execute(f"ALTER TABLE combats ADD COLUMN {col} {ddl}")
    if "source" not in cols("articles"):
        db.execute("ALTER TABLE articles ADD COLUMN source TEXT NOT NULL DEFAULT ''")    # путь в хранилище Obsidian
    if "private" not in cols("journal_notes"):
        # заметки в журнале теперь по умолчанию видят только автор и Мастер; старые оставляем видимыми всем
        db.execute("ALTER TABLE journal_notes ADD COLUMN private INTEGER NOT NULL DEFAULT 1")
        db.execute("UPDATE journal_notes SET private = 0")
        db.execute("ALTER TABLE journal_events ADD COLUMN private_to INTEGER")
    if "note" not in cols("character_revisions"):
        db.execute("ALTER TABLE character_revisions ADD COLUMN note TEXT NOT NULL DEFAULT ''")
    if "mode" not in cols("roll_request_to"):
        db.execute("ALTER TABLE roll_request_to ADD COLUMN mode TEXT NOT NULL DEFAULT ''")
        db.execute("UPDATE roll_request_to SET mode = (SELECT adv FROM roll_requests r WHERE r.id = request_id)")


def init_db():
    db = sqlite3.connect(DB_PATH)
    # журнал WAL: чтение не ждёт записи, частые записи поля не тормозят опросы; режим запоминается в файле базы
    db.execute("PRAGMA journal_mode = WAL")
    had_members = db.execute("SELECT 1 FROM sqlite_master WHERE name = 'campaign_members'").fetchone()
    db.executescript(SCHEMA + ritual_live.SCHEMA + vtt.SCHEMA + session_prep.SCHEMA + music.SCHEMA + combat_plus.SCHEMA + auras.SCHEMA
                     + rulings_mod.SCHEMA + reference_mod.ref_marks.SCHEMA   # закладки и заметки справочника
                     + tokens_mod.SCHEMA                                      # фишки героев и НПС (токенатор)
                     + media_mod.SCHEMA                                       # фото к статьям справочника и вики
                     + item_pics.SCHEMA)                                      # картинки вещей
    ritual_live.upgrade(db)
    campaign_sign.upgrade(db)   # знак кампании (campaigns.sign) — после столбцов ритуала: берёт знак прежних сборов
    accounts.upgrade(db)         # логин отдельно от имени
    session_prep.upgrade(db)     # подготовка сессии: prep и intro_run у сессий
    chapter.upgrade(db)          # «Новая глава» — сцена начала и конца сессии: chapter у сессий
    session_zero.upgrade(db)     # нулевая сессия: настройки пролога у кампании
    zero_flow.upgrade(db)        # нулевая сессия: записки и ход создания героев
    hero_veil.upgrade(db)        # загадка: герои, которых остальные игроки ещё не знают
    calendars_mod.upgrade(db)    # календари мира: таблица calendars и свой календарь у кампании
    random_tables.upgrade(db)                    # таблицы случайностей: свои таблицы и результаты
    db.executescript(party_vote.SCHEMA)          # голосование отряда: вопрос, варианты, голоса
    boons.upgrade(db)                            # дары: чары, благословения, эпические дары
    db.executescript(contracts_mod.SCHEMA)       # договоры: листы, подписи, показ на телевизоре
    torn_mod.upgrade(db, DATA_DIR)               # «Карта по кускам»: порванные карты, куски и уборка картинок без строк
    db.executescript(downtime.SCHEMA)            # простой между приключениями: дни отряда и выбор героев
    db.executescript(rest_day.SCHEMA)            # «Что дал отдых»: окно игрока после долгого отдыха
    db.executescript(shop_mod.SCHEMA)            # лавка торговца: товары, продажи, предложения игроков
    db.executescript(tavern_games.SCHEMA)        # игры в таверне: один стол на кампанию
    db.executescript(tool_uses.SCHEMA)           # инструменты: правки Мастера и свои применения
    db.executescript(auction_mod.SCHEMA)         # аукцион: лоты, ставки, соперники, складчины
    db.executescript(rule_nums.SCHEMA + screen_edit.SCHEMA + screen_own.SCHEMA + screen_traps.SCHEMA)     # правки Мастера на ширме: тексты, прежние версии, свои разделы, хоумрулы, ловушки
    db.executescript(briefs.SCHEMA + full_texts.SCHEMA + lss_skills.SCHEMA + class_forge.SCHEMA)      # правки пересказов и полных текстов, выбор героя для LSS и печати
    sketchpad.upgrade(db, DATA_DIR)              # листок для рисования: таблицы и уборка файлов без строк
    books_mod.upgrade(db, DATA_DIR)              # книги для игроков: страницы, полки и уборка картинок без строк
    veils.upgrade(db)                            # скрытые от игроков названия карт и книг
    gm_tools.upgrade(db)                         # вид панели Мастера и закреплённые кнопки: users.gm_tools
    boards.upgrade(db)                           # доски вики (холсты Obsidian): kind у статей
    vtt.upgrade(db)          # поле: новые колонки карт, боя и телевизора
    combat_plus.upgrade(db)  # бой по разделу 23: extra у участников и боя
    sidekicks.upgrade(db)    # напарники: npcs.sidekick
    rulings_mod.upgrade(db)  # «Не по правилам»: режим очереди в настройках кампании
    party_rules.upgrade(db)  # настройки «Дорога» у кампании
    sky_mod.upgrade(db)      # погода кампании: campaigns.sky
    boss_phases.upgrade(db)  # «Фазы босса»: combatants.boss, заготовки
    breakables.upgrade(db)   # разрушаемые предметы: таблица breakables, прочность преград
    stage_mod.upgrade(db)    # «Сцены за столом»: что идёт на телевизоре, часы беды, павшие
    world_map.upgrade(db)    # нарисованные карты мира: map_worlds, столицы у мест
    town_map.upgrade(db)     # карты городов и деревень: map_towns, жильцы домов
    town_talk.upgrade(db)    # слухи жильцов и связи между домами: map_ties
    town_look.upgrade(db)    # вид города вечером и ночью: map_town_pics, часы работы домов
    plan_map.upgrade(db)     # планы подземелий, домов и кораблей: map_plans, этажи
    map_fog.upgrade(db)      # туман на карте мира: map_fog
    map_marks.upgrade(db)    # метки игроков на карте мира: map_marks
    map_labels.upgrade(db)   # надписи поверх карты: map_labels
    own_fonts.upgrade(db)    # свои шрифты для карт: own_fonts
    db.executescript(journey_mod.SCHEMA)         # дорога по дням: маршруты на карте мира
    db.executescript(food_mod.SCHEMA + food_tavern.SCHEMA)       # еда и вода отряда, меню таверн
    db.executescript(factions_mod.SCHEMA)        # фракции: герб, события отношения, члены, связи
    db.executescript(faction_deeds.SCHEMA)       # фракции: вопросы «Кому это важно?»
    faction_plans.upgrade(db)                    # фракции: планы с кругом делений
    faction_ranks.upgrade(db)                    # фракции: что даёт звание
    faction_debts.upgrade(db)                    # фракции: долги и услуги
    faction_trade.upgrade(db)                    # фракции: чья лавка
    faction_letters.upgrade(db)                  # фракции: письмо с печатью
    faction_lands.upgrade(db)                    # фракции: владения на картах
    group_patron.upgrade(db)                     # покровитель отряда: плата, поручения, доверие
    level_start.upgrade(db)      # target: до какого уровня идёт цепочка повышений
    levelup_view.upgrade(db)     # итог повышения: summary и seen у заявок на повышение
    if not had_members:
        # при обновлении со старой версии: игроки остаются в кампаниях, где у них уже есть персонажи
        db.execute("INSERT OR IGNORE INTO campaign_members (campaign_id, user_id)"
                   " SELECT DISTINCT campaign_id, owner_id FROM characters WHERE owner_id IS NOT NULL")
    migrate(db)
    rest_night.upgrade(db)       # долгий отдых в два шага: data у отдыхов
    learn.upgrade(db)            # обучение по главам: learn у пользователей — после столбцов прежнего туториала
    # «Запись о сессии без игры» раньше оставалась запланированной: игра была — значит сыграна (подготовленные не трогаем)
    db.execute("UPDATE sessions SET status = 'finished' WHERE status = 'planned' AND prep IN ('', '{}')")
    db.row_factory = sqlite3.Row
    merge_duplicate_sessions(db)     # один номер — одна сессия
    db.row_factory = None
    proficiencies.seed_catalog(db, now())
    # «Стабилизацию» вики больше не получает; прежнюю, если её никто не правил, убираем один раз
    if db.execute("SELECT 1 FROM wiki_seeds WHERE id = 'stabilization-2014'").fetchone() and \
            db.execute("INSERT OR IGNORE INTO wiki_seeds (id) VALUES ('stabilization-2014-removed')").rowcount:
        db.execute("DELETE FROM articles WHERE title_key = ? AND category = 'Правила'"
                   " AND NOT EXISTS (SELECT 1 FROM revisions r WHERE r.article_id = articles.id)", (key_of("Стабилизация"),))
    # статья раздела «Правила», которая кладётся в вики один раз (на неё ссылаются настройки кампании)
    for seed_id, title, filename in (("feat-first-level-homerule", "Черта на 1 уровне (хоумрул)", "feat_first_level.md"),):
        if db.execute("INSERT OR IGNORE INTO wiki_seeds (id) VALUES (?)", (seed_id,)).rowcount:
            with open(os.path.join(BASE_DIR, "wiki_rules", filename), encoding="utf-8") as source:
                content = source.read().strip()
            ts = now()
            db.execute("INSERT OR IGNORE INTO articles (title, title_key, category, content, created_at, updated_at)"
                       " VALUES (?, ?, 'Правила', ?, ?, ?)", (title, key_of(title), content, ts, ts))
    if db.execute("SELECT COUNT(*) FROM campaigns").fetchone()[0] == 0:
        ts = now()
        db.execute("INSERT INTO campaigns (number, name, status, created_at) VALUES (1, 'Начало', 'current', ?)", (ts,))
    db.commit()
    db.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def key_of(title):
    return " ".join(title.split()).casefold()


# --------------------------------------------------------------------------
# Аутентификация и CSRF
# --------------------------------------------------------------------------
def current_user():
    if "user" not in g:
        g.user = None
        uid = session.get("uid")
        if uid:
            g.user = get_db().execute(
                "SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            if g.user is None:
                session.clear()
            elif (session.get("ep") or 0) != g.user["session_epoch"] or accounts.session_closed(get_db(), session.get("sid")):
                # пароль сменили или сбросили, нажали «Выйти на других устройствах» — либо из этого самого входа уже вышли
                for key in ("uid", "ep", "sid"):
                    session.pop(key, None)
                g.user = None
            elif not session.get("sid"):
                session["sid"] = secrets.token_hex(8)        # вход старше этой проверки: номер выдаётся на ходу
    return g.user


def start_session(uid, epoch=0):
    """Новый вход. В куке — номер аккаунта, номер входов (сменят пароль — вход закроется) и свой номер этого входа («Выйти» закрывает его)."""
    session.clear()
    session["uid"] = uid
    session["ep"] = epoch
    session["sid"] = secrets.token_hex(8)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            if not has_users():
                return redirect(url_for("register"))
            return redirect(url_for("login", next=request.full_path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user()["is_admin"]:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def is_admin():
    """Мастер ли смотрит. На страницах телевизора (g.tv_view) — всегда нет: экран строится так, как видят игроки."""
    u = current_user()
    return bool(u and u["is_admin"]) and not g.get("tv_view")


def is_spectator(user=None):
    """Наблюдатель (экран на телевизоре): ничего не меняет и видит только то, что известно всем игрокам сразу."""
    u = user if user is not None else current_user()
    return bool(u and not u["is_admin"] and u["role"] == "spectator")


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.before_request
def own_host_seen():
    """Имя, под которым сайт открыл вошедший человек: картинка с таким полным адресом — своя (turntables/md_images.py)."""
    if session.get("uid"):
        md_images.seen(request.host)


@app.before_request
def closed_session():
    """Вход, закрытый сменой пароля, перестаёт действовать до любого обработчика: часть кода читает номер аккаунта прямо из куки."""
    if session.get("uid") and request.endpoint != "static":
        current_user()


@app.before_request
def check_csrf():
    if request.method == "POST":
        token = request.form.get("csrf_token", "")
        if not token or not secrets.compare_digest(token, session.get("csrf", "")):
            abort(400, "Неверный CSRF-токен. Обновите страницу и попробуйте снова.")
        if request_key_seen():
            if request.endpoint in RK_OWN_ANSWER:       # трекер сам покажет нынешнее состояние, ничего не меняя
                g.rk_dup = True
            elif request.headers.get("X-Requested-With") == "fetch":
                return {"ok": True, "dup": True}
            else:
                flash("Это действие уже записано — второй раз не применяю.", "info")
                return redirect(safe_next(request.form.get("next")) if request.form.get("next") else (request.referrer or url_for("index")))


RK_OWN_ANSWER = {"character_track", "npc_track"}


def request_key_seen():
    """Номер запроса (поле rk) — защита от повторной отправки: два Enter подряд на медленной связи или повтор после того,
    как ответ потерялся по дороге, не должны записать урон дважды. Номер задаёт страница (static/live.js → RK): один на одно
    нажатие. Он пишется в базу в той же транзакции, что и само изменение: изменение не сохранилось — номер свободен.
    Пришёл уже записанный номер — True: запрос выполнять нельзя. Одновременный повтор ждёт первого запроса (busy_timeout)."""
    rk = request.form.get("rk", "")
    if not rk or len(rk) > 64:
        return False
    db = get_db()
    try:
        db.execute("INSERT INTO request_keys (key, created_at) VALUES (?, ?)", (rk, now()))
    except sqlite3.IntegrityError:
        return True
    db.execute("DELETE FROM request_keys WHERE created_at < ?", ((datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"),))
    return False


CUSTOM_COLORS = {"bg": "Фон", "panel": "Карточки", "text": "Текст",
                 "accent": "Основной акцент", "accent2": "Дополнительный акцент"}


def parse_custom_theme(raw, style=None):
    """Своя тема. Основа (base) — тема стиля; у старой своей темы (основа — тема до стилей) основой становится тема
    стиля по умолчанию: «нынешняя своя тема переносится как своя тема Сукна»."""
    if not raw or len(raw) > 512:
        return None
    try:
        palette = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(palette, dict) or palette.keys() != {"base", *CUSTOM_COLORS}:
        return None
    if not isinstance(palette["base"], str):
        return None
    style = style or STYLES_BY_ID[DEFAULT_STYLE]
    if palette["base"] not in {t["id"] for t in style["themes"]}:
        palette["base"] = style["themes"][0]["id"]
    if any(not isinstance(palette[k], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", palette[k])
           for k in CUSTOM_COLORS):
        return None
    return palette


def color_luminance(color):
    rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    return sum(v * weight for v, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def ui_prefs():
    """Оформление: из аккаунта, если вошли, иначе из cookie этого устройства."""
    user = current_user()
    prefs = {}
    for key, default in UI_DEFAULTS.items():
        value = (user[f"ui_{key}"] if user else "") or request.cookies.get(f"ui_{key}", "")
        prefs[key] = value if value in UI_ALLOWED[key] else default
    style = STYLES_BY_ID[prefs["style"]]
    prefs["style_meta"] = style
    prefs["themes"] = style["themes"]
    prefs["style_fonts"] = style["fonts"]
    prefs["theme"] = style_theme(style, prefs["theme"])["id"]
    if prefs["font"] not in {f for f, _ in style["fonts"]}:
        prefs["font"] = style["fonts"][0][0]
    # шрифты отдельных ролей поверх набора — свои у каждого стиля
    raw = (user["ui_font_roles"] if user else "") or request.cookies.get("ui_font_roles", "")
    store = fonts_mod.parse_store(raw, STYLES_BY_ID)
    if not raw:     # прежнее «Раздельно» у гостя лежит в cookie этого устройства
        legacy = fonts_mod.legacy_roles(request.cookies.get("ui_font_head"), request.cookies.get("ui_font_ui"))
        if legacy:
            store = {style["id"]: legacy}
    roles = fonts_mod.clean_roles(store.get(style["id"]))
    prefs["font_store"] = store
    prefs["font_roles"] = roles
    prefs["font_roles_css"] = fonts_mod.roles_css(roles)
    prefs["font_extra"] = [asset("fonts/fam-" + f + ".css") for f in fonts_mod.extra_families(roles, style["id"])]
    stored = user["ui_custom_theme"] if user else request.cookies.get("ui_custom_theme")
    prefs["custom"] = parse_custom_theme(stored, style)
    selected = (user["ui_theme"] if user else "") or request.cookies.get("ui_theme")
    if selected == "custom" and prefs["custom"]:
        prefs["theme"] = "custom"
        prefs["theme_base"] = prefs["custom"]["base"]
        prefs["custom_on_accent"] = "#000000" if color_luminance(prefs["custom"]["accent"]) > 0.179 else "#ffffff"
        prefs["custom_scheme"] = "light" if color_luminance(prefs["custom"]["bg"]) > 0.179 else "dark"
    else:
        prefs["theme_base"] = prefs["theme"]
    prefs["theme_meta"] = style_theme(style, prefs["theme_base"])
    if prefs.get("custom_scheme"):
        prefs["theme_meta"] = dict(prefs["theme_meta"], scheme=prefs["custom_scheme"])
    prefs["theme_bg"] = prefs["custom"]["bg"] if prefs["theme"] == "custom" else prefs["theme_meta"]["c"][0]
    return prefs


_ASSET_V = {}


def asset(filename):
    """Адрес статического файла с версией (время изменения) — телефоны не застрянут на старом оформлении."""
    path = os.path.join(app.static_folder, filename)
    try:
        v = int(os.path.getmtime(path))
    except OSError:
        v = 0
    return url_for("static", filename=filename, v=v)


app.jinja_env.globals["asset"] = asset
app.jinja_env.filters["tight"] = multiclass.tight           # «Следопыт 4» не разрывается
app.jinja_env.filters["wt"] = inventory.weight_text         # вес: «219», «4,5» — без «.0» и с запятой
app.jinja_env.globals["mc_line"] = lambda calc: multiclass.tight(multiclass.line(calc))          # «Следопыт 7» или «Следопыт 4 / Волшебник 3»
app.jinja_env.globals["mc_names"] = multiclass.names
app.jinja_env.globals["mc_parts"] = multiclass.parts
app.jinja_env.globals["mc_casters"] = multiclass.casters
app.jinja_env.globals["mc_dice"] = multiclass.calc_dice
app.jinja_env.globals["mc_path"] = multiclass.path_view
app.jinja_env.globals["spell_groups"] = multiclass.spell_groups
app.jinja_env.globals["fx_damage_options"] = fx_hits.SIMPLE_OPTIONS     # «вид урона» в простых формах (анимации)
app.jinja_env.globals["portrait_orig"] = lambda n: portrait_orig(n) or n     # доступно и в макросах, импортированных без контекста
# рамки портрета — формы края 100…107 (кляксы — 0…39); маски делает tools/gen_frames.py, тот же список — FRAMES в static/cropper.js
PORTRAIT_FRAMES = ["Медальон", "Щит", "Арка", "Стрельчатое окно", "Ромб", "Восьмигранник", "Картуш", "Знамя"]
app.jinja_env.globals["PORTRAIT_FRAMES"] = PORTRAIT_FRAMES


def portrait_mask_ok(m):
    """Можно ли сохранить такую форму края: клякса 0…39 или рамка 100…107."""
    return 0 <= m < 40 or 100 <= m < 100 + len(PORTRAIT_FRAMES)


@app.template_filter("tojson_u")
def tojson_u_filter(value):
    """Как tojson, но кириллица не превращается в \\uXXXX: страница с большим справочником в разы легче."""
    out = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    for ch, rep in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026"), ("'", "\\u0027")):
        out = out.replace(ch, rep)
    return Markup(out)


def icon_of(name):
    """Знак класса «k-<id>»: у своего класса — тот, что выбрал Мастер (turntables/class_forge.py)."""
    return (dnd_data.CLASSES_BY_ID.get(name[2:]) or {}).get("icon") or name if name.startswith("k-") else name


def icon(name, cls=""):
    """SVG-иконка из спрайта static/icons.svg; рисуется цветом текста."""
    name = icon_of(str(name))
    return Markup(f'<svg class="ic {escape(cls)}" aria-hidden="true" focusable="false">'
                  f'<use href="{asset("icons.svg")}#{escape(name)}"></use></svg>')



def icon_symbol(name, new_id):
    """Рисунок из спрайта прямо в странице, под своим id: печатный лист ставит его в печать, рамку и медальон."""
    name = icon_of(str(name))
    with open(os.path.join(app.static_folder, "icons.svg"), encoding="utf-8") as f:
        m = re.search(r'<symbol [^>]*?\bid="%s"[^>]*>.*?</symbol>' % re.escape(name), f.read(), re.S)
    return Markup(m.group(0).replace(f'id="{name}"', f'id="{escape(new_id)}"', 1)) if m else ""


# Эмодзи в текстах лога и уведомлений (в том числе старых записях в базе) → иконки интерфейса
EMOJI_ICONS = {
    "☕": "u-rest-short", "🌙": "u-rest-long", "⚔": "u-combat", "⬆": "u-levelup", "⚡": "u-action",
    "🎲": "u-dice", "🔒": "u-lock", "🧠": "u-concentration", "📖": "u-book", "🛡": "u-shield",
    "⚠": "u-warning", "❤": "u-heart", "👁": "u-eye", "😩": "u-exhaustion", "📜": "u-scroll",
    "✨": "u-spell", "🖼": "u-portrait", "🎨": "u-palette", "🧪": "u-potion", "👤": "u-user",
    "⚙": "u-gear", "📝": "u-quill", "❄": "u-frozen", "☠": "u-skull", "🏁": "u-flag",
    "🎒": "u-backpack", "📱": "u-phone", "⛔": "u-blocked", "🔔": "u-bell", "✦": "u-magic",
    "✎": "u-edit", "↶": "u-undo", "⬇": "u-download", "🎉": "u-celebrate",
    "🏃": "u-run", "🌀": "u-swirl", "✉": "u-mail", "⏳": "u-hourglass", "🍲": "u-food", "💧": "u-water",
}
_EMOJI_RE = re.compile("(" + "|".join(map(re.escape, EMOJI_ICONS)) + ")️?")


def iconize(text):
    """Экранирует текст и заменяет известные эмодзи иконками."""
    return Markup(_EMOJI_RE.sub(lambda m: str(icon(EMOJI_ICONS[m.group(1)])), str(escape(text))))


app.jinja_env.globals["icon"] = icon
app.jinja_env.globals["icon_symbol"] = icon_symbol
app.jinja_env.globals["wiki_tone"] = wiki_tone
app.jinja_env.globals["res_suggest"] = lambda cid: resource_help.suggestions_for(campaign_rules(cid)["nums"])     # список для «Свой ресурс» трекера
TURN_LIMITS = [30, 60, 90, 120, 180, 300]       # варианты таймера хода для Мастера, секунды
app.jinja_env.globals["turn_limits"] = TURN_LIMITS
app.jinja_env.globals["table_seen"] = table_seen.stamp
page_cache.install(app, DATA_DIR)         # собранные шаблоны — между запусками, в data/cache
app.jinja_env.globals["cp_text"] = lambda v: coins_value_text(int(v))      # медные → «2 зм 5 см»


def xv(text, e=None):
    """Число, у которого по нажатию видно, из чего оно складывается (объяснения — explain.py)."""
    if not e:
        return text
    return Markup('<span class="xv{}" role="button" tabindex="0" data-xv="{}">{}</span>').format(
        " xv-own" if e.get("o") else "", json.dumps(e, ensure_ascii=False), text)


_AB_NAME = {a["id"]: a["name"] for a in dnd_data.ABILITIES}
# поля раздела «Свои числа»: [ключ, подпись, вид]; у спасбросков подпись — сама характеристика (раздел уже «Спасброски»)
app.jinja_env.globals["own_fields"] = [[k, _AB_NAME[k[3:]] if k.startswith("sv:") else v[0], v[3]] for k, v in dnd_data.OWN_NUMS.items()]
app.jinja_env.globals["mc_req"] = {"req": multiclass.REQ, "min": multiclass.REQ_MIN}


app.jinja_env.globals["xv"] = xv
app.jinja_env.globals["speeds_own"] = speeds.owned
app.jinja_env.globals["race_speeds"] = speeds.of_race
app.jinja_env.globals["emoji_icons"] = EMOJI_ICONS
app.jinja_env.filters["iconize"] = iconize

# Главное число строки лога (макет «Лог», план 10.15): итог броска «= 19», урон и лечение «7 урона», «+6 хитов»,
# у ресурсов — «+1»; одно на строку, по порядку правил
_LOG_NUM = [re.compile(r"=\s?([+−-]?\d+)(?![\d/])"), re.compile(r"(?<![\w/.,])([+−-]?\d+)(?= (?:урона|хит))"),
            re.compile(r"хиты ([+−-]\d+)")]
_LOG_NUM_SIGNED = re.compile(r"(?<![\w/.,])([+−-]\d+)(?![\w/.,])")
_LOG_ARROW = re.compile(r"\s→\s(?![^()]*\))")                       # «→» не в скобках
_LOG_TAIL = re.compile(r"\s\(([^()]*\d/\d[^()]*→[^()]*)\)\s*$")       # «(2/11 → 5/11)» в конце


def log_rich(text, kind=""):
    """Строка ленты лога → (главное, подпись): число крупно, итог после «→» («хиты 1/11», «осталось 2/3») — подписью ниже."""
    text = text or ""
    if kind in ("note", "session"):
        return iconize(text), ""
    main, sub = text, ""
    m = _LOG_ARROW.search(text) or _LOG_TAIL.search(text)
    if m:
        main, sub = text[:m.start()].rstrip(" :—"), (m.group(1) if m.re is _LOG_TAIL else "→ " + text[m.end():])
    rules = _LOG_NUM + ([_LOG_NUM_SIGNED] if kind == "track" else [])
    for rx in rules:
        n = rx.search(main)
        if n:
            after = main[n.end(1):]
            tone = " dmg" if after.startswith(" урона") else " heal" if after.startswith(" хит") else ""
            main_html = Markup("{}<b class=\"lp-num{}\">{}</b>{}").format(iconize(main[:n.start(1)]), tone, n.group(1), iconize(after))
            break
    else:
        main_html = iconize(main)
    return main_html, (iconize(sub) if sub else "")


app.jinja_env.filters["log_rich"] = log_rich


@app.route("/manifest.webmanifest")
def manifest():
    icons = [{"src": asset("icons/icon-192.png"), "sizes": "192x192", "type": "image/png"},
             {"src": asset("icons/icon-512.png"), "sizes": "512x512", "type": "image/png"},
             {"src": asset("icons/maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]
    name = world_display_name()
    body = {"name": name, "short_name": name, "lang": "ru", "start_url": url_for("index"),
            "scope": "/", "display": "standalone", "background_color": "#1f1a16", "theme_color": "#1f1a16",
            "description": "Кампании, персонажи, бой и вики нашей партии", "icons": icons}
    resp = app.response_class(json.dumps(body, ensure_ascii=False), mimetype="application/manifest+json")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/sw.js")
def service_worker():
    resp = app.send_static_file("sw.js")
    resp.headers["Cache-Control"] = "no-cache"
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@app.route("/ca.crt")
def tls_ca():
    """Сертификат локального центра сертификации — его ставят на телефоны, чтобы HTTPS работал без предупреждений."""
    path = os.path.join(TLS_DIR, "ca.crt")
    if not os.path.isfile(path):
        abort(404)
    return send_file(path, mimetype="application/x-x509-ca-cert", as_attachment=True, download_name="turntables-ca.crt")


@app.route("/offline")
def offline():
    return render_template("offline.html")


@app.context_processor
def inject_globals():
    return {"current_user": current_user(), "csrf_token": csrf_token, "genders": GENDERS,
            "tv_common_sound_only": tv_common_sound_only(), "is_admin": is_admin(), "world_name": world_display_name(), "ui": ui_prefs(),
            "site_name": SITE_NAME, "site_tagline": SITE_TAGLINE, "world_name_max": WORLD_NAME_MAX,
            "themes": ui_prefs()["themes"], "ui_styles": STYLES, "quick_styles": [STYLES_BY_ID[s] for s in QUICK_STYLES],
            "text_scales": TEXT_SCALES, "fonts": FONTS,
            "font_roles_list": fonts_mod.ROLES, "font_family_by_id": fonts_mod.BY_ID}


@app.route("/appearance/components")
def components_showcase():
    """Витрина компонентов дизайн-системы: все общие элементы в текущей теме и стиле."""
    return render_template("components.html")


@app.route("/appearance", methods=["GET", "POST"])
def appearance():
    """Сохраняет стиль, тему, размер текста и шрифты (в аккаунт и в cookie устройства)."""
    if request.method == "GET":
        return render_template("appearance.html", custom_colors=CUSTOM_COLORS)
    values = {k: request.form.get(k) for k in UI_DEFAULTS if request.form.get(k) in UI_ALLOWED[k]}
    current = ui_prefs()
    style = STYLES_BY_ID[values.get("style") or current["style"]]
    store = dict(current["font_store"])
    entry = dict(store.get(style["id"], {}))
    if "style" in values:
        # новый стиль — его тема по умолчанию и набор шрифтов, выбранный в нём раньше (или первый)
        values.setdefault("theme", style["themes"][0]["id"])
        values.setdefault("font", entry.get("set") or style["fonts"][0][0])
    if "theme" in values and values["theme"] not in {t["id"] for t in style["themes"]}:
        values.pop("theme")
    if "font" in values and values["font"] not in {f for f, _ in style["fonts"]}:
        values.pop("font")
    font_touched = False
    if "font" in values:
        if "style" not in values:     # человек выбрал набор — он заменяет шрифты всех ролей
            entry = {}
        entry["set"] = values["font"]
        font_touched = True
    if "font_roles" in request.form:    # шрифты ролей поверх набора; пустая роль — «как в наборе»
        try:
            roles = json.loads(request.form["font_roles"])
        except ValueError:
            abort(400, "Неверный выбор шрифтов.")
        if not isinstance(roles, dict) or any(r not in fonts_mod.ROLE_IDS or (v != "" and v not in fonts_mod.BY_ID) for r, v in roles.items()):
            abort(400, "Неверный выбор шрифтов.")
        entry = {"set": entry.get("set") or values.get("font") or (current["font"] if style["id"] == current["style"] else style["fonts"][0][0])}
        entry.update(fonts_mod.clean_roles(roles))
        font_touched = True
    if font_touched:
        store[style["id"]] = entry
        values["font_roles"] = fonts_mod.dump_store(store)
    if request.form.get("theme") == "custom":
        if "custom_theme" in request.form:
            palette = parse_custom_theme(request.form["custom_theme"], style)
            if not palette:
                abort(400, "Неверные цвета пользовательской темы.")
            values["custom_theme"] = json.dumps(palette, separators=(",", ":"))
        elif not ui_prefs()["custom"]:
            abort(400, "Сначала настройте пользовательскую тему.")
        values["theme"] = "custom"
    user = current_user()
    if user and values:
        db = get_db()
        for k, v in values.items():
            db.execute(f"UPDATE users SET ui_{k} = ? WHERE id = ?", (v, user["id"]))
        db.commit()
    resp = app.response_class(status=204)
    for k, v in values.items():
        resp.set_cookie(f"ui_{k}", v, max_age=3600 * 24 * 365 * 2, samesite="Lax", httponly=True)
    if "font_roles" in values:      # прежнее «Раздельно» этого устройства уже учтено в новом выборе
        resp.delete_cookie("ui_font_head")
        resp.delete_cookie("ui_font_ui")
    return resp


def own_path(target):
    """Адрес этого сайта: путь с «/», а не «//чужой.сайт». Не проходят знаки, которые пропадают или меняют смысл по дороге к браузеру:
    табуляция и перевод строки («/<таб>/чужой.сайт» в заголовке Location становится «//чужой.сайт»), обратная черта (её читают как «/»)."""
    return (isinstance(target, str) and target.startswith("/") and not target.startswith("//") and "\\" not in target
            and not any(ord(ch) < 32 or ord(ch) == 127 for ch in target))


def safe_next(target):
    if own_path(target):
        return target
    return url_for("index")


def has_users():
    return get_db().execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None


# Аккаунты из tools/load_test_data.py: при них сайт всё ещё ждёт настоящего Мастера.
TEST_ACCOUNTS = ("test_gm", "test_player1", "test_player2")


def has_own_users():
    """Есть ли аккаунты, кроме тестовых и телевизора."""
    marks = ", ".join("?" * len(TEST_ACCOUNTS))
    return get_db().execute(f"SELECT 1 FROM users WHERE username NOT IN ({marks}) AND role IS NOT 'spectator' LIMIT 1",
                            TEST_ACCOUNTS).fetchone() is not None


def saved_world_name():
    row = get_db().execute("SELECT name FROM world_settings WHERE id = 1").fetchone()
    return row["name"] if row else None


def world_display_name():
    name = saved_world_name()
    # До первого сохранения старые установки продолжают показывать привычное имя.
    if name is None and has_users():
        return LEGACY_WORLD_NAME
    return name or SITE_NAME


def world_name_error(name):
    if not name or len(name) > WORLD_NAME_MAX or not name.isprintable() or not any(c.isalpha() for c in name):
        return f"Введите название мира до {WORLD_NAME_MAX} символов. В нём должна быть хотя бы одна буква."
    return None


def flash_field(message, field):
    """Ошибка сервера у конкретного поля (аудит доступности, п. 9): сообщение уходит с именем поля, а feedback.js показывает
    его под самим полем (aria-invalid, aria-describedby, фокус) — без поля на странице это обычное уведомление."""
    flash(message, "error|" + field)


def name_error(name, uid=0):
    """Почему имя не подходит; None — подходит. Имена, задуманные для участников идущего ритуала, тоже заняты."""
    return accounts.name_error(get_db(), name, uid) or ("Такое имя уже занято." if ritual_live.reserved(get_db(), name) else None)


def account_error(username, login, password, password2=None):
    """Что не так с новым аккаунтом: (поле, текст); None — всё в порядке."""
    for field, error in (("username", name_error(username)), ("login", accounts.login_error(get_db(), login))):
        if error:
            return field, error
    if len(password) < 6:
        return "password", "Пароль должен быть не короче 6 символов."
    if password2 is not None and password != password2:
        return "password2", "Пароли не совпадают."
    return None


def account_by_password(login, password):
    """Аккаунт, которому подходят логин и пароль; None — не подошли. Стартовый пароль со свитка можно набрать без чёрточки."""
    for user in accounts.holders(get_db(), login):
        if check_password_hash(user["password_hash"], password) or ritual_live.invite_login(get_db(), user, password):
            return user
    return None


def client_addr():
    """Адрес того, кто пришёл. За своим Caddy (он стоит на этом же компьютере) сосед по соединению — сам компьютер, а настоящий
    адрес Caddy дописывает последним в X-Forwarded-For. Заголовку от любого другого соседа веры нет."""
    addr = request.remote_addr or ""
    if addr in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
        sent = [part.strip() for part in request.headers.get("X-Forwarded-For", "").split(",") if part.strip()]
        if sent:
            return sent[-1][:64]
    return addr


def sign_in(login, password):
    """Вход по паролю с пределом попыток: (аккаунт, 0) — подошло; (None, 0) — не подошло; (None, секунд) — пауза после ошибок подряд.
    Во время паузы пароль не проверяется вовсе — и верный тоже."""
    addr = client_addr()
    keys = [("login", accounts.fold(login)[:64], addr), ("addr", addr)]
    pause = login_guard.wait(keys)
    if pause:
        return None, pause
    user = account_by_password(login, password)
    if user:
        login_guard.clear(keys[:1])
        return user, 0
    login_guard.fail(keys)
    return None, login_guard.wait(keys)


TV_DEFAULT_USER = "tvuser"
TV_DEFAULT_PASSWORD = "tvuser_password"


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("index"))
    db = get_db()
    if request.method == "POST":
        # Проверяем право на первый аккаунт под блокировкой записи.
        db.execute("BEGIN IMMEDIATE")
    first_user = not has_own_users()
    if request.method == "POST":
        if request.form.get("first_user") and not first_user:
            db.rollback()
            flash("Аккаунт Мастера уже создан. Войдите, чтобы продолжить.", "info")
            return redirect(url_for("login"))
        username = request.form.get("username", "").strip()
        login_name = request.form.get("login", username).strip()
        password = request.form.get("password", "")
        password2 = request.form.get("password2", "")
        invite = request.form.get("invite", "").strip()
        error = account_error(username, login_name, password, password2)
        if not error and INVITE_CODE and not first_user:
            tries = [("invite", client_addr())]          # код тоже не подобрать перебором: после ошибок подряд — пауза
            pause = login_guard.wait(tries)
            if not pause and invite != INVITE_CODE:
                login_guard.fail(tries)
                pause = login_guard.wait(tries)
                error = "invite", login_guard.text(pause) if pause else "Неверный код приглашения."
            elif pause:
                error = "invite", login_guard.text(pause)
            else:
                login_guard.clear(tries)
        if error:
            db.rollback()
            flash_field(error[1], error[0])
        else:
            cur = db.execute(
                "INSERT INTO users (username, login, password_hash, is_admin, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (username, login_name, generate_password_hash(password), int(first_user), now()))
            if first_user:
                db.execute("INSERT OR IGNORE INTO world_settings (id, name) VALUES (1, '')")
                # Вместе с Мастером сразу создаём аккаунт телевизора (наблюдатель).
                db.execute("INSERT OR IGNORE INTO users (username, password_hash, is_admin, role, created_at)"
                           " VALUES (?, ?, 0, 'spectator', ?)",
                           (TV_DEFAULT_USER, generate_password_hash(TV_DEFAULT_PASSWORD), now()))
            db.commit()
            start_session(cur.lastrowid)
            if first_user:
                return redirect(url_for("world_setup"))
            flash("Добро пожаловать в отряд!", "ok")
            return redirect(url_for("index"))
    return render_template("register.html", need_invite=bool(INVITE_CODE) and not first_user,
                           first_user=first_user)


@app.route("/setup/world", methods=["GET", "POST"])
@admin_required
def world_setup():
    if saved_world_name() != "":
        return redirect(url_for("index"))
    if request.method == "POST":
        name = request.form.get("world_name", "").strip()
        error = world_name_error(name)
        if not error:
            db = get_db()
            db.execute("UPDATE world_settings SET name = ? WHERE id = 1 AND name = ''", (name,))
            db.commit()
            return redirect(url_for("index"))
        flash(error, "error")
    return render_template("world_setup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("index"))
    if not has_users():
        return redirect(url_for("register"))
    if request.method == "POST":
        user, pause = sign_in(request.form.get("username", ""), request.form.get("password", ""))
        if pause:
            flash(login_guard.text(pause), "error")
            return render_template("ritual_login.html" if app.jinja_env.globals["ritual_active"]() else "login.html"), 429
        if user:
            if ritual_live.too_early(get_db(), user["id"]):
                flash("Сбор ещё не начался. Приглашение заработает, когда Мастер начнёт ритуал.", "error")
                return render_template("login.html")
            start_session(user["id"], user["session_epoch"])
            ritual_login_arrival()
            # участник ритуала остаётся в аккаунте, даже если браузер на планшете закроют: вход по свитку — один раз
            session.permanent = bool(request.form.get("remember")) or bool(ritual_seat())
            if user["is_admin"] and saved_world_name() == "":
                return redirect(url_for("world_setup"))
            return redirect(safe_next(request.args.get("next")))
        flash("Неверный логин или пароль.", "error")
    return render_template("ritual_login.html" if app.jinja_env.globals["ritual_active"]() else "login.html")


@app.route("/logout", methods=["POST"])
def logout():
    accounts.close_session(get_db(), session.get("uid"), session.get("sid"), now())       # копия куки этого входа больше не действует
    get_db().commit()
    session.clear()
    return redirect(url_for("login"))


@app.route("/tutorial/done", methods=["POST"])
@login_required
def tutorial_done():
    db = get_db()
    db.execute("UPDATE users SET tutorial_seen = 1 WHERE id = ?", (current_user()["id"],))
    db.commit()
    return ("", 204)


@app.route("/account", methods=["GET", "POST"])
@login_required
def account():
    if request.method == "POST" and request.form.get("action") == "rename":
        user = current_user()
        name = request.form.get("username", "").strip()
        if name == user["username"]:
            return redirect(url_for("account"))
        error = name_error(name, user["id"])
        if error:
            flash_field(error, "username")
        else:
            get_db().execute("UPDATE users SET username = ? WHERE id = ?", (name, user["id"]))
            get_db().commit()
            flash(f"Имя изменено на «{name}». Логин для входа прежний: {user['login']}.", "ok")
            return redirect(url_for("account"))
    elif request.method == "POST" and request.form.get("action") == "login":
        user = current_user()
        login_name = request.form.get("login", "").strip()
        if login_name == user["login"]:
            return redirect(url_for("account"))
        error = accounts.login_error(get_db(), login_name, user["id"])
        if error:
            flash_field(error, "login")
        else:
            get_db().execute("UPDATE users SET login = ? WHERE id = ?", (login_name, user["id"]))
            get_db().commit()
            flash(f"Логин изменён. Теперь входите на сайт как {login_name}.", "ok")
            return redirect(url_for("account"))
    elif request.method == "POST" and request.form.get("action") == "signout":
        session["ep"] = accounts.close_sessions(get_db(), current_user()["id"])       # этот вход остаётся
        get_db().commit()
        flash("Готово: на других устройствах нужно войти заново.", "ok")
        return redirect(url_for("account"))
    elif request.method == "POST":
        user = current_user()
        old = request.form.get("old", "")
        new = request.form.get("new", "")
        if not check_password_hash(user["password_hash"], old):
            flash_field("Текущий пароль указан неверно.", "old")
        elif len(new) < 6:
            flash_field("Новый пароль должен быть не короче 6 символов.", "new")
        else:
            db = get_db()
            session["ep"] = accounts.new_password(db, user["id"], generate_password_hash(new))      # этот вход остаётся, остальные закрыты
            db.commit()
            flash("Пароль изменён. На других устройствах нужно войти заново.", "ok")
            return redirect(url_for("account"))
    return render_template("account.html", https=HTTPS, ca_ready=os.path.isfile(os.path.join(TLS_DIR, "ca.crt")))


# --------------------------------------------------------------------------
# Рендеринг статей: Markdown + [[вики-ссылки]]
# --------------------------------------------------------------------------
# Полными именами: короткие («tables») библиотека ищет по своей папке *.dist-info. После обновления сайта «только изменённые
# файлы» от прошлой версии библиотеки оставалась пустая такая папка, части не находились, и весь текст показывался сырым.
MD_EXTENSIONS = tuple("markdown.extensions." + x for x in ("tables", "fenced_code", "sane_lists", "nl2br", "toc", "footnotes"))
WIKILINK_RE = re.compile(r"\[\[([^\[\]|]+?)(?:\\?\|([^\[\]]+?))?\]\]")     # \| — так Obsidian пишет «|» в таблице


class _NoRawHtml(markdown.Extension):
    """Запрещаем сырой HTML в статьях (он будет показан как текст) и ссылки, которые исполняют код (_SafeLinks)."""

    def extendMarkdown(self, md):
        md.preprocessors.deregister("html_block")
        md.inlinePatterns.deregister("html")
        md.treeprocessors.register(_SafeLinks(md), "safe_links", 12)   # после разбора строк (20), до оглавления (5)


MD_LINK_SCHEMES = ("http", "https", "mailto")
MD_LINK_JUNK_RE = re.compile("[\x00-\x20\x7f-\xa0\xad\u1680\u2000-\u200f\u2028-\u202f\u205f-\u2064\u3000\ufeff]+")
MD_LINK_ESC_RE = re.compile("\x02(\\d{1,3})\x03")           # так Markdown хранит «\_» и подобные до конца разбора


def link_as_read(url):
    """Адрес из текста человека так, как его прочтёт браузер: «&#106;» и «&colon;» раскрыты, пробелы и невидимые знаки выброшены."""
    url = MD_LINK_ESC_RE.sub(lambda m: chr(int(m.group(1))), (url or "").replace(markdown.util.AMP_SUBSTITUTE, "&"))
    return MD_LINK_JUNK_RE.sub("", html_unescape(url))


def safe_link(url):
    """Годится ли адрес из текста человека в href и src. Свой адрес без схемы, http, https и mailto — да; javascript:,
    data:, vbscript: и любая другая схема — нет. Адрес читается так, как его прочтёт браузер (link_as_read), регистр букв не важен."""
    scheme = re.match(r"([a-z][a-z0-9+.\-]*):", link_as_read(url).lower())
    return not scheme or scheme.group(1) in MD_LINK_SCHEMES


def safe_image(url):
    """Годится ли адрес из текста человека картинке: чужой сайт — да, свой адрес — только файл (turntables/md_images.py).
    Картинку браузер читателя запрашивает сам и с его входом: любой другой свой адрес открылся бы от имени читателя."""
    return safe_link(url) and md_images.allowed(app.url_map, link_as_read(url), request.host if has_request_context() else "")


class _SafeLinks(markdown.treeprocessors.Treeprocessor):
    """[текст](javascript:…) и картинка с таким адресом остаются текстом: щелчок по ссылке выполнил бы код автора
    на странице читателя и с его правами (игрок пишет в журнал отряда — Мастер щёлкает)."""

    def run(self, root):
        for el in root.iter():
            if el.tag == "a" and not safe_link(el.get("href")):
                el.tag = "span"
                el.attrib.clear()
            elif el.tag == "img" and not safe_image(el.get("src")):
                el.tag, el.text = "span", el.get("alt") or ""
                el.attrib.clear()


MD_QUOTE_RE = re.compile(r"(?: {0,3}>[ ]?)*")
MD_ITEM_RE = re.compile(r"( *)([-*+]|(\d{1,9})\.)( +)(?=\S)")
MD_HR_RE = re.compile(r" {0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})$")
MD_BREAK_RE = re.compile(r"#{1,6}(?:\s|$)|\|")      # заголовок или строка таблицы заканчивают список
MD_TAG_RE = re.compile(r"#{1,6}[^#\s]")
MD_TABLE_SEP_RE = re.compile(r" {0,3}\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)+\|?[ \t]*$|[ \t]*\|[ \t]*:?-+:?[ \t]*\|[ \t]*$")
MD_INLINE_NOTE_RE = re.compile(r"(`+).+?\1|\^\[([^\[\]]+)\]")     # ^[сноска прямо в строке]; внутри `кода` — нет
MD_URL_RE = r"(?<![\w/@:=\"'])https?://[^\s<>\"«»]+"
MD_SAFE_TAG_RE = r"(?i)<(/?)(br|u|sub|sup|mark|kbd|s|ins|del|small|b|i|em|strong)[ \t]*/?>"
MD_TASK_RE = re.compile(r"<li>(\s*<p>)?\[([ xX])\][ \t]+")
MD_NOTE_ID_RE = re.compile(r'((?:id|href)="#?)(fn|fnref\d*):')
MD_CALLOUT_RE = re.compile(r"\[!([^\]\s]+)\]([-+]?)[ \t]*(.*)$")
CALLOUT_HEAD_RE = re.compile(r"\s*<p>CALLOUTMK(\d{1,6})X[ \t]*(.*?)(?:<br />)?\s*</p>\s*", re.S)
# Выноски Obsidian: вид → (цвет и значок, заголовок по умолчанию). Свои виды ([!слухи]) — как заметка, заголовок — имя вида.
CALLOUT_KINDS = {
    "note": ("note", "Заметка"), "заметка": ("note", "Заметка"),
    "abstract": ("abstract", "Кратко"), "summary": ("abstract", "Итог"), "tldr": ("abstract", "Коротко"),
    "кратко": ("abstract", "Кратко"), "итог": ("abstract", "Итог"),
    "info": ("info", "Инфо"), "инфо": ("info", "Инфо"),
    "todo": ("todo", "Сделать"), "сделать": ("todo", "Сделать"),
    "tip": ("tip", "Совет"), "hint": ("tip", "Подсказка"), "important": ("tip", "Важно"),
    "совет": ("tip", "Совет"), "подсказка": ("tip", "Подсказка"), "важно": ("tip", "Важно"),
    "success": ("success", "Успех"), "check": ("success", "Готово"), "done": ("success", "Сделано"),
    "успех": ("success", "Успех"), "готово": ("success", "Готово"),
    "question": ("question", "Вопрос"), "help": ("question", "Помощь"), "faq": ("question", "Вопросы"),
    "вопрос": ("question", "Вопрос"),
    "warning": ("warning", "Внимание"), "caution": ("warning", "Осторожно"), "attention": ("warning", "Внимание"),
    "внимание": ("warning", "Внимание"), "осторожно": ("warning", "Осторожно"),
    "failure": ("failure", "Неудача"), "fail": ("failure", "Неудача"), "missing": ("failure", "Не хватает"),
    "неудача": ("failure", "Неудача"),
    "danger": ("danger", "Опасность"), "error": ("danger", "Ошибка"), "опасность": ("danger", "Опасность"),
    "ошибка": ("danger", "Ошибка"),
    "bug": ("bug", "Баг"), "баг": ("bug", "Баг"),
    "example": ("example", "Пример"), "пример": ("example", "Пример"),
    "quote": ("quote", "Цитата"), "cite": ("quote", "Цитата"), "цитата": ("quote", "Цитата"),
}
CALLOUT_ICONS = {"note": "u-quill", "abstract": "u-scroll", "info": "u-info", "todo": "u-flag", "tip": "u-idea",
                 "success": "u-celebrate", "question": "u-question", "warning": "u-warning", "failure": "u-blocked",
                 "danger": "u-flame", "bug": "u-wrench", "example": "u-book", "quote": "u-chat"}


MD_MEDIA_RE = re.compile(r'(<p>)?<img alt="([^"]*)" src="((?:/uploads/|https?://)[^"#?]+\.(\w+)(?:[?#][^"]*)?)"'
                         r'(?: title="[^"]*")? />(</p>)?')


def media_html(m):
    """![подпись](/uploads/файл.mp3) — плеер; .mp4 — видео; .pdf — просмотр PDF (на телефоне — кнопка «Открыть»)."""
    alt, src, ext = m.group(2), m.group(3), m.group(4).lower()
    kind = MEDIA_EXT.get(ext)
    if not kind:
        return m.group(0)
    file = src.split("#")[0].split("?")[0]
    name = alt or file.rsplit("/", 1)[-1]
    if kind == "audio":
        el = f'<audio controls preload="metadata" src="{src}" aria-label="{name}"></audio>'
    elif kind == "video":
        el = f'<video controls preload="metadata" playsinline src="{src}" aria-label="{name}"></video>'
    else:
        el = (f'<object class="md-pdf-view" data="{src}" type="application/pdf" aria-label="{name}">'
              f'<a href="{file}" target="_blank" rel="noopener">Открыть PDF</a></object>')
    link = f'<a class="md-pdf-open" href="{file}" target="_blank" rel="noopener">{icon("u-scroll")}{name}.pdf</a>'
    if not (m.group(1) and m.group(5)):                 # в строке текста: PDF — ссылкой, звук и видео — плеером
        return (m.group(1) or "") + (link if kind == "pdf" else el) + (m.group(5) or "")
    cap = (f'<figcaption>{link}<span class="muted"> открыть целиком</span></figcaption>' if kind == "pdf"
           else f"<figcaption>{name}</figcaption>" if alt else "")
    return f'<figure class="md-media md-{kind}">{el}{cap}</figure>'


def callouts_html(html, found):
    """Цитаты, помеченные в _ObsidianPre (CALLOUTMKnX — первая строка), становятся выносками:
    <div class="callout"> или сворачиваемой <details>. Вложенные цитаты разбираются по парам тегов."""
    out, stack, pos = [], [], 0
    for m in re.finditer(r"<blockquote>|</blockquote>", html):
        out.append(html[pos:m.start()])
        pos = m.end()
        if m.group(0) == "</blockquote>":
            out.append(stack.pop() if stack else m.group(0))
            continue
        head = CALLOUT_HEAD_RE.match(html, pos)
        if not head or int(head.group(1)) >= len(found):      # не выноска, или метку напечатал человек
            out.append(m.group(0))
            stack.append("</blockquote>")
            continue
        pos = head.end()
        kind, fold = found[int(head.group(1))]
        group, title = CALLOUT_KINDS.get(kind.lower(), ("note", kind[:1].upper() + kind[1:]))
        title = head.group(2).strip() or str(escape(title))
        tag, summary = ("details", "summary") if fold else ("div", "div")
        out.append(f'<{tag} class="callout" data-callout="{group}"{" open" if fold == "+" else ""}>'
                   f'<{summary} class="callout-title">{icon(CALLOUT_ICONS[group])}<span>{title}</span></{summary}>'
                   f'<div class="callout-content">')
        stack.append(f"</div></{tag}>")
    out.append(html[pos:])
    html = re.sub(r'<div class="callout-content">\s*</div>', "", "".join(out))
    return re.sub(r"CALLOUTMK\d+X ?", "", html)


# Формулы LaTeX ($x^2$, $$…$$) → MathML через latex2mathml. Библиотека не экранирует текст (\text{<img …>} — сырой
# HTML, \href{javascript:…} — ссылка), поэтому вывод разбирается как XML и собирается заново: только теги и атрибуты MathML.
MATH_TAGS = {"math", "mrow", "mi", "mn", "mo", "ms", "mtext", "mspace", "msub", "msup", "msubsup", "mfrac", "msqrt", "mroot",
             "mover", "munder", "munderover", "mtable", "mtr", "mtd", "mstyle", "mpadded", "mphantom", "menclose", "merror",
             "mmultiscripts", "mprescripts", "none", "semantics"}
MATH_ATTRS = {"display", "mathvariant", "stretchy", "fence", "form", "separator", "lspace", "rspace", "columnalign",
              "columnspacing", "rowspacing", "rowalign", "linebreak", "width", "height", "depth", "accent", "accentunder",
              "movablelimits", "displaystyle", "scriptlevel", "notation", "minsize", "maxsize", "symmetric", "largeop",
              "mathsize", "columnlines", "rowlines", "frame", "framespacing", "equalrows", "equalcolumns", "linethickness",
              "columnspan", "rowspan", "mathcolor", "mathbackground"}
MATH_VALUE_RE = re.compile(r"[\w#.%+\- ]{0,80}")
MATH_MAX = 3000
MD_MATH_INLINE_RE = r"(?<![\\$])\$(?=[^\s$])((?:\\.|[^$\\\n]){1,%d}?)(?<=[^\s\\])\$(?![\d$])" % MATH_MAX
MD_MATH_BLOCK_RE = re.compile(r"(`+)[^\n]*?\1|(^[ \t]*)?\$\$(.+?)\$\$([ \t]*$)?", re.S | re.M)


def _math_xml(el):
    tag = el.tag.rsplit("}", 1)[-1]
    if tag not in MATH_TAGS:                                     # чужой тег — только его текст
        return str(escape("".join(el.itertext())))
    attrs = "".join(f' {k}="{escape(v)}"' for k, v in el.attrib.items() if k in MATH_ATTRS and MATH_VALUE_RE.fullmatch(v))
    inner = str(escape(el.text or "")) + "".join(_math_xml(c) + str(escape(c.tail or "")) for c in el)
    return f"<{tag}{attrs}>{inner}</{tag}>"


def math_html(tex, block):
    """LaTeX → MathML; не разобралась — None."""
    tex = tex.strip()
    if not tex or len(tex) > MATH_MAX:
        return None
    tex = re.sub(r"\\(begin|end)\{(aligned|alignedat|split)\}", r"\\\1{align*}", tex)   # latex2mathml их не знает
    try:
        from latex2mathml.converter import convert
        root = etree.fromstring(convert(tex, display="block" if block else "inline"))
        out = _math_xml(root)
    except Exception:                    # ImportError, ошибки разбора LaTeX и XML, RecursionError
        return None
    return out if out.startswith("<math") else None


def math_stash(md, tex, block, own_line=False):
    """Формула в тайник Markdown: блоком — <div>, в строке — <span>; ошибка — код с пометкой."""
    html = math_html(tex, block)
    if html is None:
        mark = "$$" if block else "$"
        html = f'<code class="md-math-err" title="Формула не разобрана">{escape(mark + tex + mark)}</code>'
        return md.htmlStash.store(f"<p>{html}</p>" if own_line else html)
    if own_line:
        return md.htmlStash.store(f'<div class="md-math">{html}</div>')
    return md.htmlStash.store(f'<span class="md-math{" md-math-block" if block else ""}">{html}</span>')


class _MathBlock(markdown.preprocessors.Preprocessor):
    """$$…$$ — формула блоком (в том числе на нескольких строках); в `коде` и блоках кода — нет."""

    def run(self, lines):
        text = "\n".join(lines)
        if "$$" not in text:
            return lines

        def repl(m):
            if m.group(1):
                return m.group(0)
            tex, ends = m.group(3), m.group(4) is not None
            prefix = text[text.rfind("\n", 0, m.start()) + 1:m.start()]
            if m.group(2) is None and re.fullmatch(r"[ \t]*(?:>[ \t]?)+", prefix):     # в цитате и выноске: > $$ … > $$
                tex = re.sub(r"\n[ \t]*(?:>[ \t]?)*", "\n", tex)
                if not ends:
                    return math_stash(self.md, tex, True)
                q = prefix.rstrip()
                after = text[m.end():].split("\n", 2)
                more = len(after) > 1 and after[1].lstrip().startswith(">") and after[1].strip(" \t>")   # дальше текст цитаты
                return f"\n{q}\n{prefix}{math_stash(self.md, tex, True, True)}" + (f"\n{q}" if more else "")
            own = m.group(2) is not None and ends
            ph = math_stash(self.md, tex, True, own)
            return f"{m.group(2)}\n\n{ph}\n\n" if own else ph
        return MD_MATH_BLOCK_RE.sub(repl, text).split("\n")


class _MathInline(InlineProcessor):
    def handleMatch(self, m, data):
        return math_stash(self.md, m.group(1), False), m.start(0), m.end(0)


def tag_escape(line):
    """Строка с «#» в начале — не заголовок (в Obsidian заголовку нужен пробел). «#метка» помечаем для _TagInline,
    остальное («#1», «##…») экранируем."""
    return (wtags.MARK if wtags.TAG_RE.match(line) else "\\") + line


class _TagInline(InlineProcessor):
    """#метка в тексте — кнопка на список статей с ней, как в Obsidian. Внутри ссылок — просто текст."""
    ANCESTOR_EXCLUDES = ("a",)

    def handleMatch(self, m, data):
        el = etree.Element("a")
        el.set("class", "tag")
        el.set("href", wtags.url(m.group(1)))
        el.text = "#" + m.group(1)
        return el, m.start(0), m.end(0)


class _ObsidianSyntax(markdown.Extension):
    """Разметка, как её пишут в Obsidian. Python-Markdown строже и беднее: «- пункт» и таблица сразу под строкой
    текста остаются текстом, вложенный пункт требует отступа в 4 пробела, «#тег» в начале строки становится
    заголовком; нет ~~зачёркнутого~~, ==выделения==, голых адресов-ссылок и сносок ^[в строке]. Сырой HTML
    в статьях запрещён (_NoRawHtml) — кроме простых тегов без атрибутов: <br>, <u>, <sub>, <sup>, <mark>…"""

    def extendMarkdown(self, md):
        md.preprocessors.register(_ObsidianPre(md), "obsidian_blocks", 22)   # после fenced_code (25): код уже убран
        md.preprocessors.register(_MathBlock(md), "obsidian_math_block", 23)
        md.inlinePatterns.register(_MathInline(MD_MATH_INLINE_RE, md), "obsidian_math", 185)   # после `кода` (190)
        md.ESCAPED_CHARS.append("$")                                       # \$ — просто знак доллара
        md.inlinePatterns.register(_BareUrl(MD_URL_RE, md), "obsidian_url", 115)
        md.inlinePatterns.register(_TagInline(wtags.INLINE_RE, md), "obsidian_tag", 150)   # после ссылок (160) и \\# (180)
        md.inlinePatterns.register(_SafeTag(MD_SAFE_TAG_RE, md), "obsidian_html", 90)
        # конец ищется не дальше 2 000 знаков: без предела тысячи «~~а » без пары разбирались за квадрат длины текста
        md.inlinePatterns.register(SimpleTagInlineProcessor(r"(~~)(?=\S)(.{1,2000}?)(?<=\S)~~", "del"), "obsidian_del", 68)
        md.inlinePatterns.register(SimpleTagInlineProcessor(r"(==)(?=\S)(.{1,2000}?)(?<=\S)==", "mark"), "obsidian_mark", 67)


class _BareUrl(InlineProcessor):
    """https://… прямо в тексте — ссылка; точка, кавычка или скобка в конце предложения в адрес не входят."""
    ANCESTOR_EXCLUDES = ("a",)

    def handleMatch(self, m, data):
        url = m.group(0)
        while url[-1] in ".,;:!?…»\"'*_~=" or (url[-1] == ")" and url.count("(") < url.count(")")):
            url = url[:-1]
        el = etree.Element("a", href=url)
        el.text = AtomicString(url)
        return el, m.start(0), m.start(0) + len(url)


class _SafeTag(InlineProcessor):
    """Простые теги без атрибутов (в них нечему исполняться) — как есть, остальной HTML — текстом."""

    def handleMatch(self, m, data):
        tag = m.group(2).lower()
        return self.md.htmlStash.store("<br>" if tag == "br" else f"<{m.group(1)}{tag}>"), m.start(0), m.end(0)


class _ObsidianPre(markdown.preprocessors.Preprocessor):
    def run(self, lines):
        out, notes, depth, prev_blank, stack = [], [], 0, True, []   # stack — отступы маркеров открытых пунктов
        gap = quoted = False             # предыдущая строка пустая; последняя непустая — в цитате

        def inline_note(m):
            if not m.group(2):
                return m.group(0)
            notes.append(m.group(2))
            return f"[^obsidian-{len(notes)}]"

        for i, line in enumerate(lines):
            if "^[" in line:
                line = MD_INLINE_NOTE_RE.sub(inline_note, line)
            pre = MD_QUOTE_RE.match(line).group(0)       # «> » цитаты и выноски: внутри них то же самое
            rest = line[len(pre):]
            if ">" in pre and gap and quoted:             # «> а», пустая строка, «> б» — две цитаты (выноски), как в Obsidian
                out += ["QUOTESEPMK", ""]
            gap = not line.strip()
            quoted = ">" in pre if line.strip() else quoted
            if pre.count(">") != depth:
                depth, prev_blank, stack = pre.count(">"), True, []
            co = MD_CALLOUT_RE.match(rest) if depth and prev_blank else None
            if co:                                        # > [!note] Заголовок — первая строка выноски (callouts_html)
                found = self.md.__dict__.setdefault("obs_callouts", [])
                found.append((co.group(1), co.group(2)))
                out += [f"{pre}CALLOUTMK{len(found) - 1}X {co.group(3)}".rstrip(), pre.rstrip()]
                continue
            if not rest.strip():
                out.append(line)
                prev_blank = True
                continue
            m = None if MD_HR_RE.match(rest) else MD_ITEM_RE.match(rest)
            if m and not stack and (len(m.group(1)) > 3 or (not prev_blank and m.group(3) and int(m.group(3)) != 1)):
                m = None                                  # код с отступом; «2. …» посреди абзаца — не список (как в CommonMark)
            if m:
                ind = len(m.group(1))
                if not stack:
                    if not prev_blank:
                        out.append(pre.rstrip())          # пустая строка перед списком, иначе он склеится с абзацем
                    stack = [ind]
                else:
                    while len(stack) > 1 and stack[-1] > ind:
                        stack.pop()
                    if ind > stack[-1]:
                        stack.append(ind)
                line = pre + "    " * (len(stack) - 1) + rest[ind:]   # вложенность любым отступом — по 4 пробела
            elif stack and rest[:1] == " ":               # продолжение пункта: к тому, чей маркер левее
                body = rest.lstrip()
                level = sum(1 for s in stack if s < len(rest) - len(body))
                line = pre + "    " * level + (tag_escape(body) if MD_TAG_RE.match(body) else body)
            else:
                if stack and (prev_blank or MD_HR_RE.match(rest) or MD_BREAK_RE.match(rest)):
                    stack = []
                if MD_TAG_RE.match(rest):
                    line = pre + tag_escape(rest)
                elif not stack and not prev_blank and "|" in rest and i + 1 < len(lines):
                    nxt = lines[i + 1]
                    npre = MD_QUOTE_RE.match(nxt).group(0)
                    if npre.count(">") == depth and MD_TABLE_SEP_RE.match(nxt[len(npre):]):
                        out.append(pre.rstrip())          # таблица сразу под строкой текста — тоже таблица
            out.append(line)
            prev_blank = False
        if notes:
            out += [""] + [f"[^obsidian-{n}]: {text}" for n, text in enumerate(notes, 1)]
        return out


def plain_links(content):
    """[[Цель|текст]] -> текст, [[Цель]] -> Цель (для поиска и сниппетов)."""
    return WIKILINK_RE.sub(lambda m: (m.group(2) or m.group(1)).strip(), content)


def link_name(name):
    """Ссылка на файл Obsidian → имя статьи: [[Карта.canvas]] — доска, [[Цены.xlsx]] и [[Цены.univer]] — таблица."""
    name = name.strip()
    if name.lower().endswith(".canvas"):
        return name[:-7]
    if name.lower().endswith(".base"):                       # [[Книги.base]] — база (turntables/bases.py)
        return name[:-5]
    ext = sheets.file_ext(name)
    return name[:-len(ext)] if ext else name


def extract_link_keys(content):
    return {key_of(link_name(m.group(1).split("#")[0]))                         # [[Статья#Раздел]] — ссылка на статью
            for m in WIKILINK_RE.finditer(content) if m.group(1).split("#")[0].strip()}


def visible_articles_by_key():
    rows = get_db().execute("SELECT title, title_key, is_secret, kind FROM articles").fetchall()
    return {r["title_key"]: r for r in rows}


def link_target(target, known):
    """Название статьи по ссылке: доска и таблица, у которых есть заметка с тем же именем, — «Имя (доска)», «Имя (таблица)»."""
    if target.lower().endswith(".canvas"):
        return boards.board_title(target[:-7], known)
    if target.lower().endswith(".base"):
        return bases.base_title(target[:-5], known)
    ext = sheets.file_ext(target)
    return sheets.sheet_title(target[:-len(ext)], known) if ext else target


def wikilink_html(link, label, known, admin):
    """[[Статья#Раздел|текст]] → ссылка; скрытая статья — у игрока только название, ненаписанная — пометка."""
    page, _, section = link.partition("#")
    target = link_target(" ".join(page.split()), known)          # [[Карта.canvas]] — доска, [[Цены.xlsx]] — таблица
    section = " ".join(section.split("#")[-1].split())          # [[Статья#Раздел#Подраздел]] — последний
    anchor = "#" + slugify_unicode(section, "-") if section and not section.startswith("^") else ""   # #^блок — без якоря
    if not target:                                               # [[#Раздел]] — раздел этой же статьи
        label = (label or section or link).strip()
        return f'<a class="wikilink" href="{escape(anchor)}">{escape(label)}</a>' if anchor else str(escape(label))
    label = (label or (f"{target} › {section}" if anchor else target)).strip()
    art = known.get(key_of(target))
    if art and art["is_secret"] and not admin:
        return f'<span class="wikilink-hidden">{escape(label)}</span>'
    if art:
        cls = "wikilink secret" if art["is_secret"] else "wikilink"
        return f'<a class="{cls}" href="{url_for("article", title=art["title"])}{escape(anchor)}">{escape(label)}</a>'
    if admin:
        return f'<a class="wikilink new" title="Статья ещё не создана" href="{url_for("edit", title=target)}">{escape(label)}</a>'
    return f'<span class="wikilink missing" title="Статья ещё не написана">{escape(label)}</span>'


def special(kind):
    """Статья особого вида — доска (turntables/boards.py), таблица (turntables/sheets.py) или база (turntables/bases.py);
    обычная статья — None."""
    return {boards.KIND: boards, sheets.KIND: sheets, bases.KIND: bases}.get(kind)


FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)(?<=\n)---[ \t]*(?:\r?\n|\Z)", re.S)    # пустая шапка — тоже шапка
# Тайное внутри статьи (видит только Мастер, даже если статья опубликована): комментарии Obsidian %%…%%
# и выноски > [!secret] / [!gm] / [!мастер] / [!тайна]. Обычные выноски > [!note] — callouts_html.
SECRET_COMMENT_RE = re.compile(r"%%.*?%%", re.S)
SECRET_CALLOUT_RE = re.compile(r"^>[ \t]*\[!(?:secret|gm|dm|master|мастер|тайна|тайное|секрет)\][-+]?[^\n]*\n?(?:>[^\n]*\n?)*",
                               re.M | re.I)
SECRET_HEAD_RE = re.compile(r">[ \t]*\[![^\]]+\][-+]?[ \t]*(.*)")
# Схема ```mermaid … ``` (рисует static/mermaid.js): строки «%% …» в ней — комментарии Mermaid, как и в Obsidian,
# а не тайное %%…%% — иначе пара таких строк съела бы схему между ними.
MERMAID_FENCE_RE = re.compile(r"^(`{3,}|~{3,})[ \t]*mermaid[ \t]*\r?\n.*?^[ \t]*\1[ \t]*$", re.S | re.M | re.I)


def strip_mermaid_comments(content):
    if "%%" not in content or "mermaid" not in content.lower():
        return content
    return MERMAID_FENCE_RE.sub(lambda m: re.sub(r"(?m)^[ \t]*%%.*(?:\r?\n)?", "", m.group(0)), content)


# Свойства заметки — шапка Obsidian (YAML между ---). Тайные свойства (gm, мастер, тайна, секрет…) видит только Мастер.
PROP_SECRET_RE = re.compile(r"(?:secret|gm|dm|master|мастер|тайн\w*|секрет\w*)(?:[\s_.-].*)?", re.I | re.S)
PROP_HIDDEN = {"cssclasses", "cssclass", "publish", "permalink", "position", "obsidianuimode", "kanban-plugin",
               "excalidraw-plugin"}
PROP_LABELS = {"tags": "Теги", "tag": "Теги", "aliases": "Псевдонимы", "alias": "Псевдонимы"}
PROP_DT_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?)?(?:Z|[+-]\d{2}:?\d{2})?")
PROP_KEY_RE = re.compile(r"""(["']?)([^\s#"'-][^:]*?)\1[ \t]*:(?:[ \t]|$)""")
PROPS_MAX = 64 * 1024
_META_LOADER = []


def _meta_loader():
    """YAML как в Obsidian: «yes», «no», «on» — текст, а не «да/нет»; ссылки *имя запрещены (ими раздувают память)."""
    if not _META_LOADER:
        import yaml

        class MetaLoader(yaml.SafeLoader):
            def compose_node(self, parent, index):
                if self.check_event(yaml.AliasEvent):
                    raise yaml.YAMLError("ссылки *имя не поддерживаются")
                return super().compose_node(parent, index)

        MetaLoader.yaml_implicit_resolvers = {k: [(t, rx) for t, rx in v if t != "tag:yaml.org,2002:bool"]
                                              for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()}
        MetaLoader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"),
                                         list("tTfF"))
        _META_LOADER.append((yaml, MetaLoader))
    return _META_LOADER[0]


@functools.lru_cache(maxsize=4096)
def _parse_meta(raw):
    if len(raw) > PROPS_MAX:
        return {}, "шапка больше 64 КБ"
    try:
        yaml, loader = _meta_loader()
    except ImportError:
        return {}, "на сайте не установлена библиотека PyYAML (pip install PyYAML)"
    try:
        data = yaml.load(raw, Loader=loader)
    except Exception as e:                      # yaml.YAMLError, RecursionError от глубокой вложенности
        mark = getattr(e, "problem_mark", None)
        return {}, "ошибка в шапке (YAML)" + (f", строка {mark.line + 1} шапки" if mark else "")
    if data is None:
        return {}, None
    if not isinstance(data, dict):
        return {}, "шапка — не список «свойство: значение»"
    try:
        data = _tame_meta(data)
    except RecursionError:
        return {}, "шапка вложена слишком глубоко"
    return {str(k): v for k, v in data.items()}, None


INT_TEXT_BITS = 13000       # целое длиннее 4 300 цифр Python в строку не превращает (ValueError); столько бит — около 3 900 цифр
_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def big_int_text(v):
    """Огромное целое коротко: «1,21·10⁴³⁰⁰». Такое число приходит из шапки заметки: YAML читает 0xFFF… целым любой длины."""
    e = int((abs(v).bit_length() - 1) * 0.30102999566398)
    m = abs(v) / 10 ** e
    if m >= 9.995:
        m, e = m / 10, e + 1
    return ("−" if v < 0 else "") + f"{m:.3g}".replace(".", ",") + "·10" + str(e).translate(_SUP)


def _tame_meta(v):
    """Значения шапки, которые можно показать: огромные целые (и такие же ключи) заменены текстом big_int_text."""
    if isinstance(v, int) and not isinstance(v, bool):
        return v if v.bit_length() <= INT_TEXT_BITS else big_int_text(v)
    if isinstance(v, list):
        return [_tame_meta(i) for i in v]
    if isinstance(v, dict):
        return {_tame_meta(k) if isinstance(k, int) else k: _tame_meta(val) for k, val in v.items()}
    return v


def parse_meta(content):
    """Шапка заметки → ({свойство: значение}, ошибка или None). Словарь общий (кэш) — не менять."""
    m = FRONTMATTER_RE.match(content or "")
    return _parse_meta(m.group(1)) if m else ({}, None)


def prop_secret(key):
    return bool(PROP_SECRET_RE.fullmatch(str(key).strip()))


def visible_props(meta, admin):
    """[(свойство, значение, тайное)] для показа: без служебных (cssclasses…) и, у игрока, без тайных."""
    out = []
    for k, v in meta.items():
        low = k.strip().lower()
        if low in PROP_HIDDEN or low.startswith(("excalidraw-", "kanban-")):
            continue
        sec = prop_secret(k)
        if not sec or admin:
            out.append((k, v, sec))
    return out


def strip_secret_props(content):
    """Шапка без тайных свойств (строка свойства и её продолжение с отступом или «- пунктами»)."""
    m = FRONTMATTER_RE.match(content or "")
    if not m or not any(prop_secret(k) for k in parse_meta(content)[0]):
        return content
    keep, drop = [], False
    for ln in m.group(1).split("\n"):
        key = PROP_KEY_RE.match(ln)
        if key:
            drop = prop_secret(key.group(2))
        if not drop:
            keep.append(ln)
    return content[:m.start(1)] + "\n".join(keep) + content[m.end(1):]


def player_text(content):
    """Текст статьи без тайных кусков — для поиска у игроков."""
    return SECRET_COMMENT_RE.sub("", SECRET_CALLOUT_RE.sub("", strip_mermaid_comments(strip_secret_props(content or ""))))


def num_ru(v):
    """Число по-русски: 1,5 и 12 000."""
    if isinstance(v, float) and not v.is_integer():
        return f"{v:,.6g}".replace(",", "\u00a0").replace(".", ",") if abs(v) < 1e15 else str(v)
    if abs(v) < 1e18:
        return f"{int(v):,}".replace(",", "\u00a0")
    return big_int_text(v) if isinstance(v, int) and v.bit_length() > INT_TEXT_BITS else str(v)


def prop_date(v):
    """Дата свойства: «1 мая 2024», «1 мая 2024, 14:30»; не дата — None."""
    import datetime as dt
    if isinstance(v, dt.datetime):
        return f"{v.day} {MONTHS_FULL[v.month - 1]} {v.year}, {v:%H:%M}"
    if isinstance(v, dt.date):
        return f"{v.day} {MONTHS_FULL[v.month - 1]} {v.year}"
    m = PROP_DT_RE.fullmatch(str(v).strip()) if isinstance(v, str) else None
    if m and 1 <= int(m.group(2)) <= 12:
        day = f"{int(m.group(3))} {MONTHS_FULL[int(m.group(2)) - 1]} {m.group(1)}"
        return day + (f", {m.group(4)}:{m.group(5)}" if m.group(4) else "")
    return None


def prop_text_html(s, known, admin):
    """Текст свойства: [[ссылки]], адреса https://… и тайное %%…%% (Мастеру — бледным, игроку — ничего)."""
    s = str(s)[:4000]
    if not admin:
        s = SECRET_COMMENT_RE.sub("", s).split("%%", 1)[0]
    out, pos = [], 0
    for m in re.finditer(r"\[\[([^\[\]|]+?)(?:\\?\|([^\[\]]+?))?\]\]|%%(.*?)%%|" + MD_URL_RE, s, re.S):
        out.append(str(escape(s[pos:m.start()])))
        end = m.end()
        if m.group(1):
            out.append(wikilink_html(m.group(1), m.group(2), known, admin))
        elif m.group(3) is not None:
            out.append(f'<span class="gm-secret-inline" title="Видит только Мастер">{escape(m.group(3).strip())}</span>')
        else:
            url = m.group(0)
            while url[-1] in ".,;:!?…»\"'*_~=" or (url[-1] == ")" and url.count("(") < url.count(")")):
                url = url[:-1]
            end = m.start() + len(url)
            out.append(f'<a href="{escape(url)}" rel="noopener">{escape(url)}</a>')
        pos = end
    out.append(str(escape(s[pos:])))
    return "".join(out)


def prop_value_html(v, known, admin, tags=False):
    if isinstance(v, bool):
        return f'<input type="checkbox" disabled{" checked" if v else ""} aria-label="{"да" if v else "нет"}">'
    if v is None or v == "" or v == []:
        return '<span class="prop-empty">—</span>'
    if tags:
        items = v if isinstance(v, list) else re.split(r"[,\s]+", str(v))
        out = []
        for t in items[:100]:
            if isinstance(t, (list, dict)) or not str(t).strip().lstrip("#"):
                continue
            name = str(t).strip().lstrip("#")
            out.append(f'<a class="prop-tag" href="{escape(wtags.url(name))}">#{escape(name)}</a>' if wtags.clean(name)
                       else f'<span class="prop-tag">#{escape(name)}</span>')
        return "".join(out)
    if isinstance(v, (int, float)):
        return num_ru(v)
    if isinstance(v, list):
        if len(v) == 1 and isinstance(v[0], list) and len(v[0]) == 1 and isinstance(v[0][0], str):
            return prop_text_html(f"[[{v[0][0]}]]", known, admin)          # [[Ссылка]] без кавычек — так её читает YAML
        return '<span class="prop-list">' + "".join(f'<span class="prop-item">{prop_value_html(i, known, admin)}</span>'
                                                    for i in v[:200]) + "</span>"
    if isinstance(v, dict):
        return str(escape(", ".join(f"{k}: {val}" for k, val in list(v.items())[:50])))
    day = prop_date(v)
    return str(escape(day)) if day else prop_text_html(v, known, admin)


def props_html(content, known, admin):
    """Карточка свойств над статьёй, как панель «Свойства» в Obsidian."""
    meta, err = parse_meta(content)
    if err:
        return (f'<div class="props props-bad">{icon("u-warning")} Свойства не прочитаны: {escape(err)}. '
                f'Игроки их не видят.</div>') if admin else ""
    rows = visible_props(meta, admin)
    if not rows:
        return ""
    out = ['<dl class="props">']
    for k, v, sec in rows:
        low = k.strip().lower()
        tip = ' title="Видит только Мастер"' if sec else ""
        out.append(f'<div class="prop{" prop-secret" if sec else ""}"><dt{tip}>{icon("u-lock") if sec else ""}'
                   f'{escape(PROP_LABELS.get(low, k))}</dt><dd{tip}>{prop_value_html(v, known, admin, low in ("tags", "tag"))}'
                   f'</dd></div>')
    out.append("</dl>")
    return "".join(out)


def article_aliases(content):
    """Псевдонимы статьи из шапки Obsidian: aliases: [А, Б] / aliases: А / aliases: со списком «- А» ниже."""
    m = FRONTMATTER_RE.match(content or "")
    if not m:
        return []
    out, in_list = [], False
    for line in m.group(1).splitlines():
        key, sep, rest = line.partition(":")
        if sep and not line[:1].isspace() and not line.lstrip().startswith("-"):
            in_list = key.strip().lower() in ("aliases", "alias")
            if in_list and rest.strip():
                rest = rest.strip()
                items = rest[1:-1].split(",") if rest.startswith("[") and rest.endswith("]") else [rest]
                out += items
                in_list = False
        elif in_list and line.strip().startswith("-"):
            out.append(line.strip()[1:])
    out = [a.strip().strip("\"'").strip() for a in out]
    return [a for a in dict.fromkeys(out) if a]


# Знаков разметки под вставки таблиц и баз на одной странице; дальше вставка остаётся ссылкой. Статьи вики пишет Мастер,
# остальные тексты (журнал, предыстория) — и игроки, и на странице их много: им места меньше. На сто тысяч ячеек
# браузер тратит около десяти секунд, поэтому предел текстов — про секунду-две, а не про мегабайты.
EMBED_ROOM = {"article": 2_000_000, "text": 150_000}
EMBED_CUT = "не раскрыто: вставок на странице слишком много"


def embed_kind():
    """Чей счёт у вставок сейчас: «article» — статья вики (и страница самой базы), «text» — остальные тексты."""
    return g.get("embed_kind") or "article"


def embed_room(spent=0):
    """Сколько места осталось на странице под вставки таблиц и баз (![[Таблица]], ![[Имя.base]], блок ```base).
    Вставка в шесть знаков разворачивается в сотни строк, разметка у всех текстов сайта одна, а текстов на странице
    много (записи и заметки журнала, предыстория героя): без общего предела страница вырастала до десятков мегабайт.
    spent — сколько заняла очередная вставка."""
    room = g.setdefault("embed_room", dict(EMBED_ROOM))
    room[embed_kind()] -= spent
    return room[embed_kind()]


def render_content(content, article=False):
    """HTML текста: статьи, записи журнала, предыстории, заметки Мастера. Что бы ни было в тексте, страница с ним
    открывается: текст, который не удалось показать, выводится как есть — без разметки и, у игрока, без тайного.
    article — это статья вики: её вставкам таблиц и баз на странице отведено больше места (EMBED_ROOM)."""
    outer = g.get("embed_kind")                        # текст внутри текста (тайный блок) — на счету внешнего
    g.embed_kind = outer or ("article" if article else "text")
    try:
        return _render_md(content)
    except Exception as e:                             # ошибка в правиле показа; глубокая вложенность вне разбора разметки
        app.logger.warning("Текст показан без разметки: %s: %s", type(e).__name__, str(e)[:200])
        admin = is_admin() and not g.get("as_player")
        return Markup(md_budget.plain(str(content or "") if admin else player_text(str(content or ""))))
    finally:
        g.embed_kind = outer


def _sub_part(parts, m, pick=lambda part: part):
    """Подстановка вместо метки сайта (WIKILINKPH3X…). Номера нет в списке — метку напечатал человек: остаётся как набрана."""
    n = int(m.group(1))
    return pick(parts[n]) if n < len(parts) else m.group(0)


def _render_md(content):
    known = visible_articles_by_key()
    admin = is_admin() and not g.get("as_player")      # «как видят игроки» — предпросмотр для Мастера
    try:
        props = props_html(content, known, admin) if FRONTMATTER_RE.match(content or "") else ""   # шапка Obsidian — карточкой
    except Exception as e:                             # значение, которое не удалось показать: без карточки, текст — как обычно
        app.logger.warning("Свойства заметки не показаны: %s: %s", type(e).__name__, str(e)[:200])
        props = (f'<div class="props props-bad">{icon("u-warning")} Свойства не прочитаны: не удалось показать значение. '
                 f'Игроки их не видят.</div>') if admin else ""
    content = FRONTMATTER_RE.sub("", content or "", count=1)
    placeholders = []
    secret_parts = []

    def secret_block(m):
        if not admin:
            return "\n"
        lines = m.group(0).rstrip("\n").split("\n")
        head = SECRET_HEAD_RE.match(lines[0])
        secret_parts.append(("block", head.group(1).strip() if head else "",
                             "\n".join(re.sub(r"^>[ \t]?", "", ln) for ln in lines[1:])))
        return f"\n\nGMSECRETPH{len(secret_parts) - 1}X\n\n"

    def secret_comment(m):
        if not admin:
            return ""
        secret_parts.append(("inline", "", m.group(0)[2:-2].strip()))
        return f"GMSECRETPH{len(secret_parts) - 1}X"

    sheet_parts = []
    cut = []               # вставки, которым на странице не хватило места (embed_room): остались ссылками

    def folded(block=False):
        """Пояснение у первой нераскрытой вставки текста — метка, на место которой оно встанет; у следующих — ничего."""
        cut.append(1)
        if len(cut) > 1:
            return ""
        sheet_parts.append((f'<p class="muted small embed-cut">{icon("u-grid")} Базы {EMBED_CUT}.</p>' if block else
                            f'<span class="muted small embed-cut"> — {EMBED_CUT}</span>',))
        return f"\n\nSHEETPH{len(sheet_parts) - 1}X\n\n" if block else f"SHEETPH{len(sheet_parts) - 1}X"

    def embed(m):          # ![[картинка.png]], ![[карта.pdf#page=3]], ![[тема.mp3]]; ![[Таблица#Лист|A1:C5]] — кусок таблицы
        name, _, frag = m.group(1).strip().split("/")[-1].partition("#")
        ext = name.rsplit(".", 1)[-1].lower()
        if ext == "base":                              # ![[Книги.base]], ![[Книги.base#Вид]] — база (turntables/bases.py)
            name = " ".join(name.split())
            if embed_room() <= 0 and bases.embed_target(name, known, admin):
                return f"[[{name}]]{folded()}"
            sheet_parts.append((bases.embed_html(name, frag.strip(), known, admin),))
            embed_room(len(sheet_parts[-1][0]))
            return f"\n\nSHEETPH{len(sheet_parts) - 1}X\n\n"
        if (ext in ALLOWED_IMAGE_EXT or ext in MEDIA_EXT) and os.path.isfile(os.path.join(UPLOAD_DIR, secure_filename(name))):
            page = "#" + frag if ext == "pdf" and re.fullmatch(r"page=\d{1,5}", frag) else ""
            return f"![{name.rsplit('.', 1)[0]}]({url_for('uploaded', name=secure_filename(name))}{page})"
        target = m.group(1).strip().split("/")[-1]
        if embed_room() <= 0 and sheets.embed_target(target, known, admin):
            return f"[[{m.group(1).split('#')[0].strip()}]]{folded()}"
        got = sheets.embed_html(target, m.group(2) or "", known, admin)
        if got:
            sheet_parts.append(got)
            embed_room(len(got[0]))
            return f"SHEETPH{len(sheet_parts) - 1}X"
        return f"[[{m.group(1).split('#')[0].strip()}]]"

    content = SECRET_CALLOUT_RE.sub(secret_block, strip_mermaid_comments(content))
    content = SECRET_COMMENT_RE.sub(secret_comment, content)
    content = EMBED_RE.sub(embed, content)

    def base_block(m):                                 # ```base … ``` — база прямо в статье
        if embed_room() <= 0:                          # места на странице нет: блок остаётся текстом
            return m.group(0) + folded(block=True)
        sheet_parts.append((bases.block_html(m.group(2), admin),))
        embed_room(len(sheet_parts[-1][0]))
        return f"\n\nSHEETPH{len(sheet_parts) - 1}X\n\n"
    if "base" in content:
        content = bases.BLOCK_RE.sub(base_block, content)

    def repl(m):
        placeholders.append(wikilink_html(m.group(1), m.group(2), known, admin))
        return f"WIKILINKPH{len(placeholders) - 1}X"

    text = WIKILINK_RE.sub(repl, content)
    budget = md_budget.Budget(text)                    # мусорный текст не вешает страницу: turntables/md_budget.py
    md = markdown.Markdown(extensions=[*MD_EXTENSIONS, _NoRawHtml(), _ObsidianSyntax()],
        extension_configs={"markdown.extensions.toc": {"title": "Содержание", "slugify": budget.wrap(slugify_unicode)},     # id заголовков по-русски: для [[Статья#Раздел]]
                           "markdown.extensions.footnotes": {"BACKLINK_TITLE": "Назад к тексту", "BACKLINK_TEXT": "&#8617;&#xFE0E;"}})
    html = budget.convert(md)
    if html is None:                                   # разбор не уложился в предел: текст как есть, остальное (ссылки вики, тайное) — как обычно
        html = md_budget.plain(text)
    elif md.__dict__.get("obs_callouts"):
        html = callouts_html(html, md.obs_callouts)
    if "QUOTESEPMK" in html:
        html = re.sub(r"\s*<p>QUOTESEPMK</p>", "", html)
    html = html.replace(wtags.MARK, "")
    if "<img" in html:
        html = MD_MEDIA_RE.sub(media_html, html)
    html = MD_TASK_RE.sub(lambda m: f'<li class="task">{m.group(1) or ""}<input type="checkbox" disabled'
                                    f'{"" if m.group(2) == " " else " checked"}> ', html)          # - [ ] / - [x]
    if 'class="footnote' in html:                     # у сносок разных текстов на одной странице — разные id
        n = g.md_notes = g.get("md_notes", 0) + 1
        html = MD_NOTE_ID_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}-{n}-", html)
    html = re.sub(r"WIKILINKPH(\d{1,6})X", lambda m: _sub_part(placeholders, m), html)

    def secret_html(m):
        if int(m.group(1)) >= len(secret_parts):       # метку напечатал человек
            return m.group(0)
        kind, title, text = secret_parts[int(m.group(1))]
        if kind == "inline":
            return f'<span class="gm-secret-inline" title="Видит только Мастер">{escape(text)}</span>'
        return (f'<div class="gm-secret"><div class="gm-secret-label">{icon("u-lock")} Только Мастеру'
                f'{": " + str(escape(title)) if title else ""}</div>{render_content(text)}</div>')
    html = re.sub(r"(?:<p>)?GMSECRETPH(\d{1,6})X(?:</p>)?", secret_html, html)
    if sheet_parts:                                   # таблица одна в абзаце — блоком, одна ячейка или в тексте — в строку
        html = re.sub(r"<p>SHEETPH(\d{1,6})X</p>", lambda m: _sub_part(sheet_parts, m, lambda part: part[0]), html)
        html = re.sub(r"SHEETPH(\d{1,6})X", lambda m: _sub_part(sheet_parts, m, lambda part: part[0]), html)
    return Markup(props + html)


MONTHS_SHORT = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
MONTHS_FULL = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]


@app.template_filter("human_dt")
def human_dt(value, time=False):
    """«2026-11-09 14:24:09» → «сегодня в 14:24», «вчера в 21:05», «7 ноя», «30 дек 2025».
    time=True — и у старых дат время: «7 ноя в 14:24» (для истории изменений, сообщений, бросков)."""
    try:
        d = datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            d = datetime.strptime(str(value)[:10], "%Y-%m-%d")
        except ValueError:
            return value
    today = datetime.now().date()
    if d.date() == today:
        return f"сегодня в {d:%H:%M}"
    if d.date() == today - timedelta(days=1):
        return f"вчера в {d:%H:%M}"
    day = f"{d.day} {MONTHS_SHORT[d.month - 1]}" + ("" if d.year == today.year else f" {d.year}")
    return day + (f" в {d:%H:%M}" if time and len(str(value)) > 10 else "")


@app.template_filter("full_dt")
def full_dt(value):
    """Точное время для подсказки: «9 ноября 2026, 14:24»."""
    try:
        d = datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return value
    return f"{d.day} {MONTHS_FULL[d.month - 1]} {d.year}, {d:%H:%M}"


@app.template_filter("since_dt")
def since_dt(value):
    """Начало идущей сессии: сегодня — «21:40», а после полуночи с датой — «24 дек, 21:40» (другой год — «31 дек 2026, 21:40»)."""
    try:
        d = datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return str(value or "")[11:16]
    today = datetime.now().date()
    if d.date() == today:
        return f"{d:%H:%M}"
    return f"{d.day} {MONTHS_SHORT[d.month - 1]}" + ("" if d.year == today.year else f" {d.year}") + f", {d:%H:%M}"


@app.template_global("when")
def when_tag(value, time=True):
    """<time> с датой по-человечески и точным временем в подсказке."""
    if not value:
        return ""
    return Markup('<time datetime="{0}" data-tip="{1}">{2}</time>').format(value, full_dt(value), human_dt(value, time))


@app.template_filter("fromjson")
def fromjson_filter(raw):
    try:
        return json.loads(raw or "null") or []
    except ValueError:
        return []


@app.template_filter("rules")
def rules_filter(text):
    """Текст правил: абзацы, подзаголовки, таблицы и выделенные игровые значения."""
    return rules_text.render(text)


@app.template_filter("rules_plain")
def rules_plain_filter(text):
    return rules_text.plain(text)


@app.template_filter("plural")
def plural_filter(n, one, few, many):
    """{{ n|plural('строка', 'строки', 'строк') }}"""
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


@app.template_filter("spell_book")
def spell_book_filter(sp):
    """Книга заклинания: сокращение, полное название — при наведении. {{ sp|spell_book }}"""
    book = dnd_data.SPELL_BOOKS.get(sp.get("book_id") if hasattr(sp, "get") else sp) or {}
    if not book:
        return ""
    return Markup('<abbr class="spell-book" title="{}">{}</abbr>').format(book["name"], book["id"].removeprefix("hb-").upper())


# Ссылки в текстах на справочник (turntables/ref_links.py): описание заклинания — «рассеиванием магии [dispel magic]»,
# «огненный шар» в кавычках… → запись справочника; «зомби [zombie]» → бестиарий, только Мастеру. reflinks — любой текст.
from turntables import ref_links
app.add_template_filter(ref_links.spell_desc_filter, "spell_desc")
app.add_template_filter(ref_links.reflinks_filter, "reflinks")
# rules_links — текст правил на листе героя; ref_own(calc) — его класс, подкласс и раса: на них ссылок нет.
app.add_template_filter(ref_links.rules_links_filter, "rules_links")
app.add_template_global(ref_links.hero_own, "ref_own")


app.jinja_env.globals["spell_book_names"] = {b: v["name"] for b, v in dnd_data.SPELL_BOOKS.items()}
app.jinja_env.globals["mon_hints"] = bestiary.form_hints     # подсказки полей формы своего врага


@app.template_filter("rounds")
def rounds_filter(n):
    """Длительность в раундах по-человечески: 3 раунда, ≈ 10 мин (100 р.), ≈ 1 ч (600 р.)."""
    n = int(n)
    if n < 10:
        return f"{n} {plural_filter(n, 'раунд', 'раунда', 'раундов')}"
    minutes = n / 10
    if minutes < 60:
        return f"≈ {round(minutes)} мин ({n} р.)"
    hours = minutes / 60
    return f"≈ {round(hours) if hours >= 2 else round(hours, 1)} ч ({n} р.)".replace(".0 ч", " ч")


@app.template_filter("articleurl")
def article_url_filter(title):
    return url_for("article", title=title)


# --------------------------------------------------------------------------
# Вики
# --------------------------------------------------------------------------
def visible_filter():
    return "" if is_admin() else " AND a.is_secret = 0"


def get_article(title):
    row = get_db().execute(
        "SELECT a.*, cu.username AS creator, uu.username AS editor FROM articles a"
        " LEFT JOIN users cu ON cu.id = a.created_by"
        " LEFT JOIN users uu ON uu.id = a.updated_by"
        " WHERE a.title_key = ?", (key_of(title),)).fetchone()
    if row and row["is_secret"] and not is_admin():
        return None
    return row


def all_categories():
    rows = get_db().execute(
        "SELECT category, COUNT(*) AS n FROM articles a WHERE category != ''"
        + visible_filter() + " GROUP BY category ORDER BY category").fetchall()
    return rows


def category_tree():
    """Разделы вики со счётчиками: раздел учитывает и статьи подразделов."""
    rows = get_db().execute(
        "SELECT a.category, a.title, a.is_secret FROM articles a WHERE a.category != ''"
        + visible_filter()).fetchall()
    by_category = {}
    for row in sorted(rows, key=lambda r: r["title"].casefold()):
        by_category.setdefault(row["category"], []).append(row)

    def node(category, name, children=()):
        articles = by_category.get(category, [])
        return {"name": name, "articles": articles, "children": children,
                "n": len(articles) + sum(child["n"] for child in children)}

    tree = []
    for sec, subs in WIKI_SECTIONS:
        prefix = sec + CATEGORY_SEP
        extra = sorted({c[len(prefix):] for c in by_category if c.startswith(prefix)} - set(subs))
        tree.append(node(sec, sec, [node(prefix + sub, sub) for sub in subs + extra]))
    known = {sec for sec, _ in WIKI_SECTIONS}
    return tree + [node(c, c) for c in sorted(by_category) if c.split(CATEGORY_SEP, 1)[0] not in known]



@app.route("/wiki")
@login_required
def wiki_home():
    db = get_db()
    recent = db.execute(
        "SELECT a.title, a.category, a.updated_at, a.is_secret, a.kind, u.username AS editor"
        " FROM articles a LEFT JOIN users u ON u.id = a.updated_by WHERE 1=1"
        + visible_filter() + " ORDER BY a.updated_at DESC LIMIT 6").fetchall()       # под графом статей — коротко
    total = db.execute("SELECT COUNT(*) FROM articles a WHERE 1=1"
                       + visible_filter()).fetchone()[0]
    home = get_article("Главная")
    return render_template("wiki_home.html", recent=recent, total=total,
                           categories=category_tree(),
                           home_html=render_content(home["content"], article=True) if home and not special(home["kind"]) else None)


@app.route("/articles")
@login_required
def article_list():
    category = request.args.get("category")
    tag = wtags.clean(request.args.get("tag", "")) or None
    sql = ("SELECT a.title, a.category, a.updated_at, a.is_secret, a.kind,"
           " CASE WHEN a.kind != '' THEN a.content ELSE substr(a.content, 1, 600) END AS head FROM articles a"
           " WHERE 1=1" + visible_filter())
    params = []
    if category is not None:
        sql += " AND (a.category = ? OR (? != '' AND a.category LIKE ? ESCAPE '!'))"
        like = re.sub(r"([!%_])", r"!\1", category)
        params += [category, category, like + CATEGORY_SEP + "%"]
    rows = get_db().execute(sql, params).fetchall()
    if tag:
        admin = is_admin() and not g.get("as_player")
        tag = wtags.display(tag, admin)
        with_tag = wtags.titles_with(tag, admin)
        rows = [r for r in rows if r["title"] in with_tag]
    rows = sorted(rows, key=lambda r: r["title"].casefold())
    groups = {}
    for r in rows:
        letter = r["title"][:1].upper() or "#"
        mod = special(r["kind"])
        groups.setdefault(letter, []).append(dict(r, excerpt=mod.summary_of(r["head"]) if mod else plain_excerpt(r["head"])))
    return render_template("list.html", groups=groups, category=category, tag=tag,
                           subtags=wtags.children(tag, is_admin() and not g.get("as_player")) if tag else [],
                           categories=all_categories(), count=len(rows))


@app.route("/wiki/<path:title>")
@login_required
def article(title):
    art = get_article(title)
    if art is None:
        return render_template("missing.html", title=title), 404
    if art["title"] != title:
        return redirect(url_for("article", title=art["title"]))
    if special(art["kind"]):
        return special(art["kind"]).page(art)       # доска (turntables/boards.py) или таблица (turntables/sheets.py)
    g.as_player = is_admin() and request.args.get("as") == "player"
    g.base_this = art["title"]                        # this в базах, вставленных в статью (turntables/bases.py)
    backlinks = get_db().execute(
        "SELECT a.title, a.is_secret FROM links l JOIN articles a ON a.id = l.from_id"
        " WHERE l.to_key = ?" + visible_filter() + " ORDER BY a.title",
        (art["title_key"],)).fetchall()
    return render_template("article.html", art=art, html=render_content(art["content"], article=True),
                           backlinks=backlinks, as_player=g.as_player, secret_blocks=has_secret_blocks(art["content"]))


def save_links(db, article_id, content):
    db.execute("DELETE FROM links WHERE from_id = ?", (article_id,))
    db.executemany("INSERT OR IGNORE INTO links (from_id, to_key) VALUES (?, ?)",
                   [(article_id, k) for k in extract_link_keys(content)])


def add_revision(db, article_id, title, category, content, is_secret, comment):
    db.execute(
        "INSERT INTO revisions (article_id, title, category, content, is_secret,"
        " edited_by, edited_at, comment) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (article_id, title, category, content, is_secret,
         current_user()["id"], now(), comment))


def rename_links(db, old_title, new_title):
    """Переписывает [[Старое]] на [[Новое]] во всех статьях, ссылающихся на старое имя."""
    old_key = key_of(old_title)
    rows = db.execute(
        "SELECT a.* FROM links l JOIN articles a ON a.id = l.from_id WHERE l.to_key = ?",
        (old_key,)).fetchall()

    def repl(m):
        page, hash_, section = m.group(1).partition("#")
        if key_of(link_name(page)) != old_key:               # [[Старое#Раздел]], [[Старое.canvas]], ![[Старое|A1:C5]] — тоже
            return m.group(0)
        target = new_title + hash_ + section
        sep = "\\|" if "\\|" in m.group(0) else "|"           # в таблице Markdown разделитель экранирован
        if m.group(2):
            return f"[[{target}{sep}{m.group(2)}]]"
        if hash_ or (m.start() and m.string[m.start() - 1] == "!"):   # раздел и вставка ![[…]] — без подписи
            return f"[[{target}]]"
        label = link_name(page).strip()
        if label == new_title:
            return f"[[{new_title}]]"
        return f"[[{new_title}{sep}{label}]]"

    for r in rows:
        mod = special(r["kind"])
        content = mod.rename_in(r["content"], old_title, new_title, repl) if mod else WIKILINK_RE.sub(repl, r["content"])
        if content == r["content"]:
            continue
        db.execute("UPDATE articles SET content = ?, updated_at = ?, updated_by = ?"
                   " WHERE id = ?", (content, now(), current_user()["id"], r["id"]))
        add_revision(db, r["id"], r["title"], r["category"], content, r["is_secret"],
                     f"Автообновление ссылок: «{old_title}» → «{new_title}»")
        save_links(db, r["id"], mod.links_of(content) if mod else content)


@app.route("/edit/", defaults={"title": ""}, methods=["GET", "POST"])
@app.route("/edit/<path:title>", methods=["GET", "POST"])
@admin_required
def edit(title):
    db = get_db()
    art = get_article(title) if title else None
    if title and art is None and db.execute(
            "SELECT 1 FROM articles WHERE title_key = ?", (key_of(title),)).fetchone():
        abort(403)  # секретная статья, а пользователь не мастер
    if art is not None and special(art["kind"]):
        return redirect(url_for(special(art["kind"]).EDIT_ENDPOINT, title=art["title"]))
    form = {
        "title": art["title"] if art else title,
        "category": art["category"] if art else request.args.get("category", ""),
        "content": art["content"] if art else "",
        "is_secret": art["is_secret"] if art else 0,
        "comment": "",
    }
    preview = None
    if request.method == "POST":
        form = {
            "title": " ".join(request.form.get("title", "").split()),
            "category": " ".join(request.form.get("category", "").split()),
            "content": request.form.get("content", "").replace("\r\n", "\n"),
            "is_secret": int(bool(request.form.get("is_secret")) and is_admin()),
            "comment": request.form.get("comment", "").strip()[:240],
        }
        if art is not None and not is_admin():
            form["is_secret"] = art["is_secret"]
        error = None
        if not form["title"]:
            error = "Укажите название статьи."
        elif len(form["title"]) > 120 or any(c in form["title"] for c in "[]|#/\\"):
            error = "Название до 120 символов и без символов [ ] | # / \\"
        else:
            clash = db.execute("SELECT id FROM articles WHERE title_key = ?",
                               (key_of(form["title"]),)).fetchone()
            if clash and (art is None or clash["id"] != art["id"]):
                error = "Статья с таким названием уже существует."
        if request.form.get("action") == "preview":
            preview = render_content(form["content"], article=True)
        elif error:
            flash(error, "error")
        else:
            ts, uid = now(), current_user()["id"]
            if art is None:
                cur = db.execute(
                    "INSERT INTO articles (title, title_key, category, content, is_secret,"
                    " created_by, created_at, updated_by, updated_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (form["title"], key_of(form["title"]), form["category"],
                     form["content"], form["is_secret"], uid, ts, uid, ts))
                aid = cur.lastrowid
                comment = form["comment"] or "Создание статьи"
            else:
                aid = art["id"]
                db.execute(
                    "UPDATE articles SET title = ?, title_key = ?, category = ?, content = ?,"
                    " is_secret = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                    (form["title"], key_of(form["title"]), form["category"],
                     form["content"], form["is_secret"], uid, ts, aid))
                comment = form["comment"]
            add_revision(db, aid, form["title"], form["category"], form["content"],
                         form["is_secret"], comment)
            save_links(db, aid, form["content"])
            if art is not None and key_of(art["title"]) != key_of(form["title"]) \
                    and request.form.get("update_links"):
                rename_links(db, art["title"], form["title"])
            db.commit()
            flash("Статья сохранена.", "ok")
            return redirect(url_for("article", title=form["title"]))
    titles = [r["title"] for r in db.execute(
        "SELECT title FROM articles a WHERE 1=1" + visible_filter() + " ORDER BY title")]
    cats = sorted({r["category"] for r in all_categories()} | set(DEFAULT_CATEGORIES))
    return render_template("edit.html", art=art, form=form, preview=preview,
                           titles=titles, categories=cats)


@app.route("/delete/<path:title>", methods=["POST"])
@admin_required
def delete(title):
    art = get_article(title)
    if art is None:
        abort(404)
    db = get_db()
    db.execute("DELETE FROM articles WHERE id = ?", (art["id"],))
    db.commit()
    flash(f"Статья «{art['title']}» удалена.", "ok")
    return redirect(url_for("article_list"))


@app.route("/history/<path:title>")
@login_required
def history(title):
    art = get_article(title)
    if art is None:
        abort(404)
    revs = get_db().execute(       # версии, сохранённые пока статья была тайной, — только Мастеру: в них прежние название и текст
        "SELECT r.id, r.title, r.edited_at, r.comment, length(r.content) AS size,"
        " u.username FROM revisions r LEFT JOIN users u ON u.id = r.edited_by"
        " WHERE r.article_id = ?" + ("" if is_admin() else " AND r.is_secret = 0") + " ORDER BY r.id DESC", (art["id"],)).fetchall()
    return render_template("history.html", art=art, revs=revs)


@app.route("/revision/<int:rev_id>", methods=["GET", "POST"])
@login_required
def revision(rev_id):
    db = get_db()
    rev = db.execute(
        "SELECT r.*, u.username, a.title AS current_title, a.is_secret AS art_secret, a.kind AS art_kind"
        " FROM revisions r JOIN articles a ON a.id = r.article_id"
        " LEFT JOIN users u ON u.id = r.edited_by WHERE r.id = ?", (rev_id,)).fetchone()
    if rev is None or ((rev["art_secret"] or rev["is_secret"]) and not is_admin()):       # тайной была сама версия — тоже нет
        abort(404)
    if request.method == "POST":  # откат к этой версии
        if not is_admin():
            abort(403)
        art = get_article(rev["current_title"])
        mod = special(art["kind"])
        save_links(db, art["id"], mod.links_of(rev["content"]) if mod else rev["content"])
        db.execute("UPDATE articles SET content = ?, category = ?, updated_by = ?,"
                   " updated_at = ? WHERE id = ?",
                   (rev["content"], rev["category"], current_user()["id"], now(), art["id"]))
        add_revision(db, art["id"], art["title"], rev["category"], rev["content"],
                     art["is_secret"], f"Откат к версии от {rev['edited_at']}")
        db.commit()
        flash("Статья восстановлена из выбранной версии.", "ok")
        return redirect(url_for("article", title=art["title"]))
    if special(rev["art_kind"]):
        return special(rev["art_kind"]).revision_page(rev)
    return render_template("revision.html", rev=rev, html=render_content(rev["content"], article=True))


@app.route("/search")
@login_required
def search():
    q = request.args.get("q", "").strip()
    results = []
    if wtags.query_tag(q):                                   # «#нпс», «tag:нпс» — статьи с меткой, как поиск меток в Obsidian
        return redirect(url_for("article_list", tag=wtags.query_tag(q)))
    if q:
        exact = get_article(q)
        if exact and request.args.get("go"):
            return redirect(url_for("article", title=exact["title"]))
        needle = q.casefold()
        rows = get_db().execute(
            "SELECT a.title, a.category, a.content, a.is_secret, a.kind FROM articles a WHERE 1=1"
            + visible_filter()).fetchall()
        for r in rows:
            in_title = needle in r["title"].casefold()
            mod = special(r["kind"])
            content = (mod.search_of(r["content"], is_admin()) if mod
                       else plain_links(r["content"] if is_admin() else player_text(r["content"])))
            pos = content.casefold().find(needle)
            if not in_title and pos < 0:
                continue
            snippet = ""
            if pos >= 0:
                start = max(0, pos - 80)
                snippet = content[start:pos + len(q) + 120]
                snippet = ("…" if start else "") + snippet.replace("\n", " ") + "…"
            results.append({"title": r["title"], "category": r["category"],
                            "is_secret": r["is_secret"], "snippet": snippet,
                            "score": (0 if in_title else 1, r["title"].casefold())})
        results.sort(key=lambda x: x["score"])
    characters = []
    if q:
        needle = q.casefold()
        for ch in load_characters():
            hay = " ".join([ch["name"], ch["race_name"], ch["class_name"], ch["owner"] or "",
                            ch["data"].get("backstory", "") if sees_all(ch) else ""]).casefold()      # чужую предысторию поиск не выдаёт и по слову
            if needle in hay:
                characters.append(ch)
        if request.args.get("go") and not results and len(characters) == 1:
            return redirect(url_for("character_view", cid=characters[0]["id"]))
    npcs = []
    if q:
        needle = q.casefold()
        for r in get_db().execute("SELECT * FROM npcs" + ("" if is_admin() else " WHERE listed = 1")).fetchall():
            n = npc_info(r)
            if n["name"] and needle in n["name"].casefold():
                npcs.append(n)
    return render_template("search.html", q=q, results=results, characters=characters, npcs=npcs, factions=factions_search(q) if q else [],
                           exists=bool(q and get_article(q)))


@app.route("/search/suggest")
@login_required
def search_suggest():
    """До шести самых подходящих совпадений для подсказок в поле поиска шапки (только названия)."""
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify([])
    needle = q.casefold()
    found = []

    def add(name, kind, href):
        i = name.casefold().find(needle)
        if name and i >= 0:
            found.append(((0 if i == 0 else 1), name.casefold(), {"title": name, "kind": kind, "href": href}))

    if q.startswith("#"):
        return jsonify([{"title": "#" + t["tag"], "kind": f"метка · {t['n']}", "href": wtags.url(t["tag"])}
                        for t in wtags.find(q, is_admin() and not g.get("as_player"))])
    for r in get_db().execute("SELECT title FROM articles a WHERE 1=1" + visible_filter()).fetchall():
        add(r["title"], "статья", url_for("article", title=r["title"]))
    for ch in load_characters():
        add(ch["name"], "персонаж", url_for("character_view", cid=ch["id"]))
    for r in get_db().execute("SELECT * FROM npcs" + ("" if is_admin() else " WHERE listed = 1")).fetchall():
        n = npc_info(r)
        if n["name"]:
            add(n["name"], "НПС", url_for("npc_view", nid=n["id"]))
    for f in factions_search(q):
        add(f["name"], "фракция", f["url"])
    found.sort(key=lambda f: (f[0], f[1]))
    return jsonify([f[2] for f in found[:6]])


@app.template_filter("highlight")
def highlight(text, q):
    if not q:
        return escape(text)
    parts = re.split("(" + re.escape(q) + ")", text, flags=re.IGNORECASE)
    out = "".join(f"<mark>{escape(p)}</mark>" if i % 2 else str(escape(p))
                  for i, p in enumerate(parts))
    return Markup(out)


@app.route("/random")
@login_required
def random_article():
    row = get_db().execute("SELECT title FROM articles a WHERE 1=1" + visible_filter()
                           + " ORDER BY RANDOM() LIMIT 1").fetchone()
    if row is None:
        flash("В вики пока нет ни одной статьи.", "error")
        return redirect(url_for("wiki_home"))
    return redirect(url_for("article", title=row["title"]))


@app.route("/wanted")
@admin_required
def wanted():
    """Статьи, на которые есть ссылки, но которые ещё не написаны."""
    db = get_db()
    rows = db.execute(
        "SELECT l.to_key, GROUP_CONCAT(a.title, '\x1f') AS sources FROM links l"
        " JOIN articles a ON a.id = l.from_id WHERE 1=1" + visible_filter() +
        " AND l.to_key NOT IN (SELECT title_key FROM articles)"
        " GROUP BY l.to_key ORDER BY COUNT(*) DESC, l.to_key").fetchall()
    # восстановим исходное написание названия из текста ссылки
    items = []
    for r in rows:
        sources = sorted(set(r["sources"].split("\x1f")))
        src = db.execute("SELECT content FROM articles WHERE title = ?",
                         (sources[0],)).fetchone()
        name = r["to_key"]
        for m in WIKILINK_RE.finditer(src["content"] if src else ""):
            if key_of(m.group(1)) == r["to_key"]:
                name = " ".join(m.group(1).split())
                break
        items.append({"name": name, "sources": sources})
    return render_template("wanted.html", items=items)


# --------------------------------------------------------------------------
# Импорт из Obsidian и публикация: всё импортированное скрыто от игроков, пока Мастер не опубликует.
# --------------------------------------------------------------------------
OBSIDIAN_SKIP = ".obsidian, .trash, Templates, Шаблоны"
EMBED_RE = re.compile(r"!\[\[([^\[\]|]+?)(?:\\?\|([^\[\]]*))?\]\]")
TITLE_BAD_RE = re.compile(r"[\[\]|#/\\]+")


def vault_category(folders):
    """Раздел вики по папкам заметки: «Раздел / Подраздел», если они есть в WIKI_SECTIONS, иначе по папкам."""
    low = [f.casefold() for f in folders]
    for i, part in enumerate(low):
        for sec, subs in WIKI_SECTIONS:
            if part == sec.casefold():
                nxt = folders[i + 1] if i + 1 < len(folders) else None
                if nxt:
                    sub = next((s for s in subs if s.casefold() == nxt.casefold()), nxt)
                    return sec + CATEGORY_SEP + sub
                return sec
            if part in (s.casefold() for s in subs):          # подраздел без раздела в пути
                return sec + CATEGORY_SEP + next(s for s in subs if s.casefold() == part)
    return folders[-1] if folders else ""


def vault_title(path):
    """Название статьи по имени файла заметки."""
    return " ".join(TITLE_BAD_RE.sub(" ", path.split("/")[-1][:-3]).split())[:120]


def vault_saved_name(name, digest):
    """Имя, под которым вложение хранилища лежит в uploads: digest — sha1 содержимого."""
    stem, _, ext = name.rpartition(".")
    return f"obs-{digest[:10]}-{(secure_filename(stem) or 'file')[:40]}.{ext.lower()}"


def vault_convert(text, saved_of, is_sheet):
    """Текст заметки Obsidian → текст статьи: вставки ![[…]] становятся картинками и ссылками сайта.
    saved_of(имя файла строчными) — имя вложения на сайте или None; is_sheet(ключ названия) — есть ли такая таблица."""
    def embed(m):
        target = m.group(1).strip()
        file, _, frag = target.partition("#")
        base = file.split("/")[-1].casefold()
        saved = saved_of(base)
        if saved:
            page = "#" + frag if base.endswith(".pdf") and re.fullmatch(r"page=\d{1,5}", frag) else ""
            return f"![{file.split('/')[-1].rsplit('.', 1)[0]}]({url_for('uploaded', name=saved)}{page})"
        page = link_name(target.split("#")[0].split("/")[-1])
        if target.split("#")[0].strip().lower().endswith(".base"):
            return m.group(0)                          # ![[Книги.base#Вид]] — вставка базы: её покажет render_content
        if sheets.file_ext(target.split("#")[0]) or is_sheet(key_of(page)):
            return m.group(0)                          # ![[Таблица#Лист|A1:C5]] — вставка таблицы: её покажет render_content
        return f"[[{target.split('#')[0]}]]"
    return EMBED_RE.sub(embed, text.replace("\r\n", "\n"))


def vault_article(db, path, title):
    """Статья, в которую ложится файл хранилища: известная слежению (turntables/vault_watch.py) или с тем же названием."""
    aid = g.get("vault_targets", {}).get(path)
    row = db.execute("SELECT * FROM articles WHERE id = ?", (aid,)).fetchone() if aid else None
    return row or db.execute("SELECT * FROM articles WHERE title_key = ?", (key_of(title),)).fetchone()


def import_vault(files, overwrite=True, skip=OBSIDIAN_SKIP, strip_top=True, sheet_names=(), targets=None):
    """files — [(путь в хранилище, байты)]. Возвращает отчёт {created, updated, same, skipped, images, errors}.
    Слежение за папкой берёт отдельные файлы: strip_top=False — пути уже от корня хранилища, sheet_names — таблицы, которых
    нет среди files, targets — {путь: номер статьи}, если статью на сайте переименовали."""
    import hashlib
    db, uid, ts = get_db(), current_user()["id"], now()
    g.vault_targets = targets or {}
    skip_set = {s.strip().casefold() for s in skip.split(",") if s.strip()}
    files = [(p.replace("\\", "/").lstrip("/"), b) for p, b in files]
    files = [(p, b) for p, b in files if not any(part.casefold() in skip_set or part.startswith(".")
                                                 for part in p.split("/")[:-1]) and not p.split("/")[-1].startswith(".")]
    # общая верхняя папка (сам архив хранилища) отбрасывается
    tops = {p.split("/")[0] for p, _ in files if "/" in p}
    if strip_top and len(tops) == 1 and all("/" in p for p, _ in files):
        top = tops.pop()
        files = [(p[len(top) + 1:], b) for p, b in files]
    report = {"created": [], "updated": [], "same": 0, "skipped": [], "images": 0, "media": 0, "boards": 0, "sheets": 0,
              "bases": 0, "errors": []}
    images, media = {}, {}               # {имя файла (casefold): имя на сайте}: картинки; PDF, звук и видео
    for p, b in files:
        name = p.split("/")[-1]
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext in ALLOWED_IMAGE_EXT or ext in MEDIA_EXT:
            limit = UPLOAD_MAX_BYTES if ext in ALLOWED_IMAGE_EXT else MEDIA_MAX_BYTES
            if len(b) > limit:
                report["errors"].append(f"{p}: {'картинка' if ext in ALLOWED_IMAGE_EXT else 'файл'} больше {limit // (1024 * 1024)} МБ")
                continue
            saved = vault_saved_name(name, hashlib.sha1(b).hexdigest())
            path = os.path.join(UPLOAD_DIR, saved)
            if not os.path.exists(path):
                with open(path, "wb") as fh:
                    fh.write(b)
                report["images" if ext in ALLOWED_IMAGE_EXT else "media"] += 1
            (images if ext in ALLOWED_IMAGE_EXT else media)[name.casefold()] = saved

    sheet_files = {key_of(sheets.file_title(p)) for p, b in files if sheets.claims(p, b)}
    sheet_files |= {r["title_key"] for r in db.execute("SELECT title_key FROM articles WHERE kind = ?", (sheets.KIND,))} | set(sheet_names)
    if len(files) > 1:                   # из двух заметок с одним названием статья остаётся за той, из которой она пришла раньше
        known = {r["source"] for r in db.execute("SELECT source FROM articles WHERE source != ''")}
        files.sort(key=lambda f: f[0] not in known)
    seen = {}

    for p, b in files:
        if not p.lower().endswith(".md") or sheets.claims(p, b):      # таблицы Sheet Plus (.univer.md) — ниже, sheets.import_sheets
            continue
        parts = p.split("/")
        title = vault_title(p)
        if not title:
            continue
        if key_of(title) in seen:
            report["errors"].append(f"{p}: статья «{title}» уже взята из файла {seen[key_of(title)]}")
            continue
        seen[key_of(title)] = p
        try:
            text = b.decode("utf-8-sig")
        except UnicodeDecodeError:
            report["errors"].append(f"{p}: не UTF-8")
            continue
        content = vault_convert(text, lambda name: images.get(name) or media.get(name), sheet_files.__contains__)
        category = vault_category(parts[:-1])
        row = vault_article(db, p, title)
        if row is not None and row["kind"]:            # доска, таблица или база с тем же названием — не затираем
            report["errors"].append(f"{p}: название «{title}» уже занято ({special(row['kind']).LABEL if special(row['kind']) else row['kind']})")
            continue
        if row is None:
            aid = db.execute("INSERT INTO articles (title, title_key, category, content, is_secret, created_by, created_at,"
                             " updated_by, updated_at, source) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?)",
                             (title, key_of(title), category, content, uid, ts, uid, ts, p)).lastrowid
            add_revision(db, aid, title, category, content, 1, "Импорт из Obsidian (скрыта)")
            save_links(db, aid, content)
            report["created"].append(title)
        elif row["content"] == content:
            report["same"] += 1
            if not row["source"]:
                db.execute("UPDATE articles SET source = ? WHERE id = ?", (p, row["id"]))
        elif overwrite:
            cat = row["category"] or category
            db.execute("UPDATE articles SET content = ?, category = ?, updated_by = ?, updated_at = ?, source = ? WHERE id = ?",
                       (content, cat, uid, ts, p, row["id"]))
            add_revision(db, row["id"], row["title"], cat, content, row["is_secret"], "Импорт из Obsidian (обновление)")
            save_links(db, row["id"], content)
            report["updated"].append(row["title"])
        else:
            report["skipped"].append(row["title"])
    boards.import_canvas(files, images, report, overwrite)      # доски .canvas — после заметок (turntables/boards.py)
    sheets.import_sheets(files, report, overwrite)              # таблицы: Excel, CSV, Sheet Plus (turntables/sheets.py)
    bases.import_bases(files, report, overwrite)                # базы .base (turntables/bases.py)
    return report


def has_secret_blocks(content):
    content = strip_mermaid_comments(content or "")
    return bool(SECRET_COMMENT_RE.search(content) or SECRET_CALLOUT_RE.search(content)
                or any(prop_secret(k) for k in parse_meta(content)[0]))


@app.route("/wiki/publish", methods=["GET", "POST"])
@admin_required
def publish():
    """Панель Мастера: импорт из Obsidian, проверка и публикация статей."""
    db = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "import":
            files = []
            up = request.files.get("archive")
            if up and up.filename:
                try:
                    with zipfile.ZipFile(up.stream) as z:
                        for info in z.infolist():
                            low = info.filename.lower()
                            if info.is_dir() or (low.endswith(sheets.IMPORT_EXTS) and info.file_size > sheets.MAX_FILE):
                                continue
                            ext = low.rsplit(".", 1)[-1]
                            if low.endswith((".md", ".canvas") + sheets.IMPORT_EXTS + bases.IMPORT_EXTS) or ext in ALLOWED_IMAGE_EXT \
                                    or ext in MEDIA_EXT:
                                files.append((info.filename, z.read(info)))
                except zipfile.BadZipFile:
                    flash("Это не zip-архив. Заархивируйте папку хранилища Obsidian или выберите папку целиком.", "error")
                    return redirect(url_for("publish"))
            for f in request.files.getlist("files"):
                if f and f.filename:
                    files.append((f.filename, f.read()))
            if not files:
                flash("Выберите архив или папку хранилища.", "error")
                return redirect(url_for("publish"))
            backup_db("перед импортом из Obsidian")
            rep = import_vault(files, overwrite=bool(request.form.get("overwrite")), skip=request.form.get("skip", OBSIDIAN_SKIP))
            db.commit()
            msg = (f"Импорт готов: новых статей {len(rep['created'])} (скрыты от игроков), обновлено {len(rep['updated'])}, "
                   f"без изменений {rep['same']}, картинок {rep['images']}"
                   + (f", PDF, звуков и видео {rep['media']}" if rep["media"] else "")
                   + (f", досок {rep['boards']}" if rep["boards"] else "")
                   + (f", таблиц {rep['sheets']}" if rep["sheets"] else "")
                   + (f", баз {rep['bases']}" if rep["bases"] else "")
                   + (f", пропущено (уже есть) {len(rep['skipped'])}" if rep["skipped"] else "")
                   + (". Ошибки: " + "; ".join(rep["errors"][:5]) if rep["errors"] else "") + ".")
            flash(msg, "ok" if not rep["errors"] else "error")
            return redirect(url_for("publish", status="hidden", recent=1))
        ids = [int(x) for x in request.form.getlist("aid") if x.isdigit()]
        if not ids and request.form.get("one", "").isdigit():
            ids = [int(request.form.get("one"))]
        if not ids:
            flash("Отметьте статьи.", "error")
        elif action in ("publish", "hide"):
            secret = 0 if action == "publish" else 1
            for aid in ids:
                row = db.execute("SELECT * FROM articles WHERE id = ?", (aid,)).fetchone()
                if row and row["is_secret"] != secret:
                    db.execute("UPDATE articles SET is_secret = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                               (secret, current_user()["id"], now(), aid))
                    add_revision(db, aid, row["title"], row["category"], row["content"], secret,
                                 "Опубликована" if action == "publish" else "Скрыта от игроков")
            db.commit()
            flash(f"{'Опубликовано' if action == 'publish' else 'Скрыто'}: {len(ids)}.", "ok")
        elif action == "category":
            cat = " ".join(request.form.get("category", "").split())[:120]
            db.executemany("UPDATE articles SET category = ? WHERE id = ?", [(cat, i) for i in ids])
            db.commit()
            flash(f"Раздел изменён у {len(ids)} статей.", "ok")
        elif action == "delete":
            db.executemany("DELETE FROM articles WHERE id = ?", [(i,) for i in ids])
            db.commit()
            flash(f"Удалено статей: {len(ids)}.", "ok")
        return redirect(safe_next(request.form.get("back")) if request.form.get("back") else url_for("publish"))
    status = request.args.get("status", "hidden")
    sql = "SELECT id, title, category, is_secret, updated_at, source, content, kind FROM articles WHERE 1=1"
    args = []
    if status == "hidden":
        sql += " AND is_secret = 1"
    elif status == "published":
        sql += " AND is_secret = 0"
    if request.args.get("source") == "obsidian":
        sql += " AND source != ''"
    cat = request.args.get("category", "")
    if cat:
        sql += " AND (category = ? OR category LIKE ? ESCAPE '!')"
        args += [cat, re.sub(r"([!%_])", r"!\1", cat) + CATEGORY_SEP + "%"]
    qtext = (request.args.get("q") or "").strip()
    rows = db.execute(sql + " ORDER BY category COLLATE NOCASE, title COLLATE NOCASE", args).fetchall()
    if qtext:
        rows = [r for r in rows if qtext.casefold() in (r["title"] + " " + r["content"]).casefold()]
    items = [dict(r, label=special(r["kind"]).LABEL if special(r["kind"]) else "",
                  secret_blocks=special(r["kind"]).secrets_of(r["content"]) if special(r["kind"]) else has_secret_blocks(r["content"]))
             for r in rows]
    counts = {k: db.execute(f"SELECT COUNT(*) FROM articles WHERE {w}").fetchone()[0]
              for k, w in (("hidden", "is_secret = 1"), ("published", "is_secret = 0"), ("all", "1=1"))}
    cats = sorted({r["category"] for r in all_categories()} | set(DEFAULT_CATEGORIES))
    return render_template("publish.html", items=items, status=status, counts=counts, categories=cats, cat=cat, q=qtext,
                           source=request.args.get("source", ""), skip_default=OBSIDIAN_SKIP)


# --------------------------------------------------------------------------
# Кампании и сессии
# --------------------------------------------------------------------------
def campaign_title(c):
    if "sandbox_user" in c.keys() and c["sandbox_user"]:
        return c["name"]
    return f"Кампания {c['number']}: {c['name']}"


app.jinja_env.globals["campaign_title"] = campaign_title


def get_campaign(cid):
    c = get_db().execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone()
    if c is None or not sandbox_visible(c):
        abort(404)
    return c


def rules_of(c):
    """Настройки кампании из строки таблицы в удобном виде."""
    k = c.keys()
    def get(name, default):
        return c[name] if name in k and c[name] is not None else default
    hp_mode, enemy_hp = get("hp_mode", "choice"), get("enemy_hp_vis", "hidden")
    return {"cid": get("id", None), "book": bool(get("sandbox_user", None)),        # book — учебная кампания: ширма и числа только по книге
            "feats_off": dnd_data.feats_off_set(get("feats_off", "")),
            "start_level": max(1, min(20, int(get("start_level", 1)))), "start_gold": max(0, int(get("start_gold", 0))),
            "hp_mode": hp_mode if hp_mode in dnd_data.HP_MODES else "choice",
            "multiclass": multiclass.mode_of(get("multiclass", "")),
            "methods": dnd_data.methods_list(get("ability_methods", "")), "pb_total": max(1, min(54, int(get("pointbuy_total", 27)))),
            "enemy_hp": enemy_hp if enemy_hp in dnd_data.ENEMY_HP_MODES else "hidden", "enemy_ac": bool(get("enemy_ac_vis", 0)),
            "variant_feat": bool(get("variant_feat", 1)),
            "heroes_max": hero_limit.clean(get("heroes_max", 0)),
            "attune_base": attunement.clean(get("attune_base", 3)),
            "weight_show": bool(get("weight_show", 1)), "weight_warn": bool(get("weight_warn", 0)), "break_nudge": bool(get("break_nudge", 1)),
            "break_nudge_min": max(15, min(300, int(get("break_nudge_min", 90)))),
            "tce": bool(get("tce_optional", 1)), **spell_bans(get("spell_books_off", ""), get("spells_off", "")),
            **book_rules.bans(get("books_off", "")),                                 # книги рас, подклассов и предысторий
            "vtt": dict(vtt.VTT_DEFAULTS, **vtt.jload(get("vtt", "{}"))),          # настройки поля (раздел «Поле»)
            "combat": turn_panel.rules_from(get("combat_rules", "{}")),              # настройки боя (раздел «Бой»)
            "rulings": rulings_mod.mode_from(get("rulings_mode", "")),             # «Не по правилам»: сразу или ждать
            **party_rules.rules_from(get("party_rules", "{}")),                      # «Дорога»: rules["road"] (turntables/party_rules.py)
            "nums": rule_nums.current(get("id", None), bool(get("sandbox_user", None)))}     # числа правил (turntables/rule_nums.py)


def spell_bans(books_text, spells_text):
    """Запреты заклинаний кампании: выключенные книги, выключенные по одному и все запрещённые ID (spell_rules)."""
    books = spell_rules.clean_books(spell_rules.parse_ids(books_text))
    spells = spell_rules.clean_spells(spell_rules.parse_ids(spells_text))
    return {"spell_books_off": books, "spells_off": spells, "spells_banned": spell_rules.banned_ids(books, spells)}


def campaign_rules(cid):
    """Настройки кампании по её номеру, с памятью на время запроса. Нет кампании — настройки по умолчанию."""
    cache = getattr(g, "_camp_rules", None)
    if cache is None:
        cache = g._camp_rules = {}
    if cid not in cache:
        row = get_db().execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone()
        cache[cid] = rules_of(row) if row else rules_of({})
    return cache[cid]


def campaign_feats_off(cid):
    """Уровни, на которых Мастер выключил черты в кампании (множество)."""
    return campaign_rules(cid)["feats_off"]


def camp_feat_slots(data, cid):
    """Сколько черт положено герою по правилам его кампании."""
    rules = campaign_rules(cid)
    return dnd_data.feat_slots(data, rules["feats_off"], rules["variant_feat"])


def campaign_spells_banned(ch):
    """Запрещённые в кампании героя заклинания (выключенные книги и отдельные заклинания); без кампании — пусто."""
    return campaign_rules(ch["campaign_id"])["spells_banned"] if ch.get("campaign_id") else set()


def spell_ban_notes(ch):
    """Пометки к заклинаниям листа, запрещённым в кампании: {id: текст}. Выбранное игроком — «не по правилам кампании»,
    выданное умением — «запрещено в кампании, выдано: …» (такие заклинания из листа не убираются)."""
    banned = campaign_spells_banned(ch)
    if not banned:
        return {}
    own = set(spell_rules.own_spell_ids(ch["data"]))
    return {sp["id"]: "не по правилам кампании" if sp["id"] in own or not sp.get("tag")
            else "запрещено в кампании, выдано: " + spell_rules.grant_source(sp, ch["calc"])
            for sp in ch["calc"].get("spells") or [] if sp["id"] in banned}


def sandbox_visible(c):
    """Учебную кампанию туториала видит только тот, кто его проходит."""
    if current_user() and ritual_sandboxed():
        return c["sandbox_user"] == current_user()["id"]
    return not c["sandbox_user"] or (current_user() is not None and c["sandbox_user"] == current_user()["id"])


def all_campaigns():
    """Все кампании, которые видит пользователь (чужие учебные — нет), учебная — первой."""
    uid = current_user()["id"] if current_user() else -1
    if uid != -1 and ritual_sandboxed():        # новичок посреди сбора (turntables/ritual_live.py)
        return get_db().execute("SELECT * FROM campaigns WHERE sandbox_user=?", (uid,)).fetchall()
    return get_db().execute(
        "SELECT * FROM campaigns WHERE sandbox_user IS NULL OR sandbox_user = ?"
        " ORDER BY sandbox_user IS NULL, status = 'finished', number DESC, id DESC", (uid,)).fetchall()


def real_campaigns():
    return [c for c in all_campaigns() if not c["sandbox_user"]]


def member_campaign_ids(uid=None):
    uid = uid or current_user()["id"]
    return {r[0] for r in get_db().execute(
        "SELECT campaign_id FROM campaign_members WHERE user_id = ?", (uid,))}


def allowed_campaigns(extra_id=None):
    """Кампании, в которых текущий пользователь может создавать персонажей."""
    camps = all_campaigns()
    if is_admin():
        return camps
    ids = member_campaign_ids() | ({extra_id} if extra_id else set())
    return [c for c in camps if c["id"] in ids]


def hero_can_add(cid, uid, chars):
    """Звать ли игрока создать героя: есть предел — пока есть место; нет предела — пока героев нет (второго заводят в «Моих персонажах»)."""
    if campaign_rules(cid)["heroes_max"]:
        return not hero_limit.refusal(sys.modules[__name__], cid)
    return not any(ch["owner_id"] == uid for ch in chars)


def hero_hp(ch):
    """Хиты героя для плитки на главной: сколько есть, максимум, процент, временные."""
    try:
        st, ctx = load_char_state(ch["id"]), char_ctx(ch)
        hp = tracker.current_hp(st, ctx)
    except Exception:
        return None
    if not ctx.hp_max:
        return None
    mx = tracker.max_hp(st, ctx)
    return {"hp": hp, "max": mx, "temp": st["temp"], "pct": max(0, min(100, round(100 * (hp or 0) / mx))),
            "down": hp == 0}


@app.route("/")
@login_required
def index():
    if is_admin() and saved_world_name() == "":
        return redirect(url_for("world_setup"))
    db = get_db()
    uid = current_user()["id"]
    if not is_admin() and not request.args.get("site") and zero_home(uid):      # идёт нулевая сессия: игроку — её страница
        return redirect(url_for("zero_page", cid=zero_home(uid)))
    chars = load_characters()
    members = member_campaign_ids()
    campaigns = []
    for c in all_campaigns():
        sessions = db.execute("SELECT * FROM sessions WHERE campaign_id = ? ORDER BY number, id",
                              (c["id"],)).fetchall()
        if not is_admin():      # подготовленная, но ещё не сыгранная сессия (название, вступление) — тайна Мастера
            sessions = [s for s in sessions if not (s["status"] == "planned" and s["prep"] not in ("", "{}"))]
        cchars = [ch for ch in chars if ch["campaign_id"] == c["id"]]
        campaigns.append({
            "row": c, "title": campaign_title(c),
            "summary_html": render_content(c["summary"]) if c["summary"].strip() else None,
            "sessions": [{"row": s, "recap_html": render_content(s["recap"]) if s["recap"].strip() else None,
                          "npcs_html": render_content(s["npcs"]) if s["npcs"].strip() else None}
                         for s in sessions],
            "characters": [dict(ch, hp=hero_hp(ch)) for ch in cchars if ch["owner_id"] == uid],   # остальных — во вкладке «Отряд»
            "can_add": is_admin() or (c["id"] in members and hero_can_add(c["id"], uid, cchars)),
            # не участвовал (не в составе и без героя) — видит только сюжет: отряд и журнал не для него
            "member": is_admin() or c["id"] in members or any(ch["owner_id"] == uid for ch in cchars),
            "handouts": group_by_session(handout_items(c["id"], uid)),
            "gm": gm_panel(c, sessions) if is_admin() else None,
        })
    current = [c for c in campaigns if c["row"]["status"] == "current"]
    finished = [c for c in campaigns if c["row"]["status"] != "current"]
    total = db.execute("SELECT COUNT(*) FROM articles a WHERE 1=1" + visible_filter()).fetchone()[0]
    return render_template("home.html", current=current, finished=finished, articles_total=total)


def gm_panel(c, sessions):
    """Всё, что нужно панели Мастера в «Кампании»: идёт ли сессия, что ждёт Мастера, краткая сводка настроек."""
    db, cid, rules = get_db(), c["id"], rules_of(c)
    ses, last = running_session(cid), last_session(cid)
    numbers = [x["number"] for x in sessions]
    next_number = ((ses or last)["number"] + (0 if ses else 1)) if (ses or last) else \
        ((max(numbers) + 1) if numbers else session_zero.first_number(c))       # кампания с прологом начинает с сессии 0
    waiting = db.execute("SELECT COUNT(*) FROM characters WHERE campaign_id = ? AND approval = 'pending'", (cid,)).fetchone()[0]
    levels = db.execute("SELECT COUNT(*) FROM levelups l JOIN characters ch ON ch.id = l.character_id WHERE l.campaign_id = ? AND " + LEVELUP_LIVE,
                        (cid,)).fetchone()[0]
    hp_words = {"hidden": "скрыты", "bar": "шкала", "numbers": "числа"}
    return {"ses": ses, "last": last, "next_number": next_number, "waiting": waiting, "levels": levels,
            # (текст, включено / None — настройка кампании, на какой переключатель «Отряда» вести)
            "chips": [("Игроки вносят данные сами" if c["players_act"] else "Данные вносит только Мастер", bool(c["players_act"]), "players-act-switch"),
                      ("Лог виден игрокам" if c["log_public"] else "Лог только у Мастера", bool(c["log_public"]), "log-public-switch"),
                      (f"Старт: {rules['start_level']} ур." + (f", {rules['start_gold']} зм" if rules["start_gold"] else ""), None, ""),
                      (f"Черты: {len(dnd_data.FEAT_LEVELS) - len(rules['feats_off'])} из {len(dnd_data.FEAT_LEVELS)} уровней", None, ""),
                      (f"Хиты врагов: {hp_words[rules['enemy_hp']]}", None, "")]
            + ([(f"Героев на игрока: {rules['heroes_max']}" + (", у кого-то больше" if hero_limit.over(sys.modules[__name__], cid) else ""), None, "")]
               if rules["heroes_max"] else [])
            + ([(f"Рас{' и подрас' if any('/' in x for x in rules['races_banned']) else ''} под запретом: {len(rules['races_banned'])}", None, "")]
               if rules["races_banned"] else [])
            + ([(f"Классов под запретом: {len(rules['classes_off'])}", None, "")] if rules["classes_off"] else [])
            + ([(f"Подклассов под запретом: {len(rules['subs_closed'])}", None, "")] if rules["subs_closed"] else [])
            + ([(f"Архетипов homebrew: {len(rules['hb_on'])}", None, "")] if rules["hb_on"] else [])
            + ([(f"Предысторий под запретом: {len(rules['bgs_banned'])}", None, "")] if rules["bgs_banned"] else [])
            + ([(f"Черт под запретом: {len(rules['feats_banned'])}", None, "")] if rules["feats_banned"] else [])
            + ([(f"Заклинаний под запретом: {len(rules['spells_banned'])}", None, "")] if rules["spells_banned"] else [])}


def group_by_session(items):
    out = {}
    for it in items:
        out.setdefault(it["session"], []).append(it)
    return out


def int_field(name, default=0, lo=0, hi=10000):
    try:
        return max(lo, min(hi, int(request.form.get(name, default))))
    except ValueError:
        return default


@app.route("/campaign/new", defaults={"cid": None}, methods=["GET", "POST"])
@app.route("/campaign/<int:cid>/edit", methods=["GET", "POST"])
@admin_required
def campaign_edit(cid):
    db = get_db()
    c = get_campaign(cid) if cid else None
    shown = rules_of(c if c else {})
    if request.method == "POST":
        f = request.form
        name = " ".join(f.get("name", "").split())[:150]
        status = "finished" if f.get("status") == "finished" else "current"
        number = int_field("number", 1, 0, 999)
        summary = f.get("summary", "").replace(chr(13) + chr(10), chr(10))
        # черты по уровням: отмеченные — разрешены, остальные — выключены (в базе хранятся выключенные)
        feat_on = {int(x) for x in f.getlist("feat_on") if x.isdigit()}
        methods = [m for m in dnd_data.ABILITY_METHODS if m in f.getlist("method")] or list(dnd_data.ABILITY_METHODS)
        sign = ritual_live.sign_id(f.get("sign"))
        sign = sign if campaign_sign.known(db, sign) else ""
        values = {
            "name": name, "status": status, "number": number, "summary": summary,
            "feats_off": dnd_data.feats_off_text(l for l in dnd_data.FEAT_LEVELS if l not in feat_on),
            "start_level": int_field("start_level", 1, 1, 20), "start_gold": int_field("start_gold", 0, 0, 1_000_000),
            "hp_mode": f.get("hp_mode") if f.get("hp_mode") in dnd_data.HP_MODES else "choice",
            "multiclass": multiclass.mode_of(f.get("multiclass") or shown["multiclass"]),      # поля нет в форме — как было
            "ability_methods": ",".join(methods), "pointbuy_total": int_field("pb_total", dnd_data.POINT_BUY_TOTAL, 1, 54),
            "enemy_hp_vis": f.get("enemy_hp") if f.get("enemy_hp") in dnd_data.ENEMY_HP_MODES else "hidden",
            "enemy_ac_vis": 1 if f.get("enemy_ac") else 0,
            "weight_show": 1 if f.get("weight_show") else 0, "weight_warn": 1 if f.get("weight_warn") else 0,
            "variant_feat": (1 if f.get("variant_feat") else 0) if f.get("variant_form") else int(shown["variant_feat"]),
            "heroes_max": hero_limit.clean(f.get("heroes_max"), shown["heroes_max"]),        # поля нет в форме — как было
            "attune_base": attunement.clean(f.get("attune_base"), shown["attune_base"]),      # поля нет в форме — как было
            "break_nudge": 1 if f.get("break_nudge") else 0,
            "break_nudge_min": int_field("break_nudge_min", 90, 15, 300) if f.get("break_nudge_min") else (c["break_nudge_min"] if c else 90),
            "tce_optional": 1 if f.get("tce_optional") else 0,
            # блок «Нулевая сессия» (turntables/session_zero.py) есть в форме — берём его; нет — не меняем
            "zero": session_zero.from_form(f) if f.get("zero_form") else (c["zero"] if c else "{}"),
            # знак кампании (turntables/campaign_sign.py): раздел есть в форме — берём выбранный; нет — не меняем
            "sign": sign if f.get("sign_form") else (c["sign"] if c else ""),
            # раздел «Поле» есть в форме — берём его; нет (старая форма) — не меняем
            "vtt": json.dumps(vtt.vtt_play.clean_rules(f, vtt.jload(c["vtt"]) if c else {}), ensure_ascii=False) if f.get("vtt_rules")
            else (c["vtt"] if c else "{}"),
            "combat_rules": json.dumps(turn_panel.clean_rules(f)) if f.get("combat_rules_form") else (c["combat_rules"] if c else "{}"),
            "rulings_mode": rulings_mod.mode_text(f) if f.get("rulings_form") else (c["rulings_mode"] if c else ""),
            "party_rules": party_rules.clean_form(f, c["party_rules"] if c else "{}"),
            # раздел «Заклинания» есть в форме — отмеченные книги и заклинания разрешены; нет (старая форма) — не меняем
            "spell_books_off": spell_rules.ids_text({b for b, (n, _) in spell_rules.book_counts().items() if n} - set(f.getlist("book_on")))
            if f.get("spell_rules") else spell_rules.ids_text(shown["spell_books_off"]),
            "spells_off": spell_rules.ids_text(set(dnd_data.SPELLS_BY_ID) - set(f.getlist("spell_on")))
            if f.get("spell_rules") else spell_rules.ids_text(shown["spells_off"]),
            "books_off": book_rules.from_form(f, c["books_off"] if c else ""),       # раздел «Книги»: расы, подклассы, предыстории
        }
        wrong = rule_nums.wrong_form(cid, f) if f.get("rn_form") else ""        # пороги перепутаны местами
        if not name or wrong:
            flash("Укажите название кампании." if not name else "Числа правил: " + wrong, "error")
            shown = rules_of({"feats_off": values["feats_off"], "start_level": values["start_level"], "start_gold": values["start_gold"],
                              "hp_mode": values["hp_mode"], "multiclass": values["multiclass"], "ability_methods": values["ability_methods"], "pointbuy_total": values["pointbuy_total"],
                              "enemy_hp_vis": values["enemy_hp_vis"], "enemy_ac_vis": values["enemy_ac_vis"],
                              "weight_show": values["weight_show"], "weight_warn": values["weight_warn"], "attune_base": values["attune_base"], "heroes_max": values["heroes_max"], "variant_feat": values["variant_feat"],
                              "break_nudge": values["break_nudge"], "break_nudge_min": values["break_nudge_min"],
                              "tce_optional": values["tce_optional"], "spell_books_off": values["spell_books_off"],
                              "spells_off": values["spells_off"], "books_off": values["books_off"], "vtt": values["vtt"], "combat_rules": values["combat_rules"],
                              "rulings_mode": values["rulings_mode"], "party_rules": values["party_rules"]})
            shown["cid"] = cid
        else:
            if c:
                db.execute("UPDATE campaigns SET " + ", ".join(f"{k}=?" for k in values) + " WHERE id=?", (*values.values(), c["id"]))
                campaign_sign_choose(c["id"], values["sign"])        # подготовленный сбор кампании берёт тот же знак
            else:
                new = db.execute("INSERT INTO campaigns (" + ", ".join(values) + ", created_at) VALUES (" + ", ".join("?" for _ in values) + ", ?)",
                                 (*values.values(), now())).lastrowid
            if f.get("rn_form"):                                     # раздел «Числа правил»
                rule_nums.save(db, c["id"] if c else new, rule_nums.from_form(f), current_user()["id"], bool(f.get("rn_all")))
            db.commit()
            _PROBLEM_CACHE.clear()        # чек готовности зависит от настроек кампании
            flash("Кампания сохранена.", "ok")
            if c and values["attune_base"] < shown["attune_base"]:       # предел понизили: у кого теперь лишняя настройка
                g._camp_rules = {}
                over = attunement.excess(sys.modules[__name__], c["id"])
                if over:
                    flash("Настроены на предметы сверх нового предела: " + ", ".join(f"{n} ({have} из {lim})" for n, have, lim in over)
                          + ". Настройка у них осталась, лишнее отмечено в снаряжении.", "info")
            if not c and f.get("ritual"):
                # «С ритуалом сбора»: подготовка первой сессии с раскрытым блоком ритуала (turntables/ritual_live.py)
                return redirect(url_for("session_prep", cid=new, sid=session_prep_open(new), ritual=1) + "#ritual")
            return redirect(url_for("index"))
    next_num = (db.execute("SELECT MAX(number) FROM campaigns WHERE sandbox_user IS NULL").fetchone()[0] or 0) + 1
    n_chars = db.execute("SELECT COUNT(*) FROM characters WHERE campaign_id = ?", (cid,)).fetchone()[0] if c else 0
    n_sessions = db.execute("SELECT COUNT(*) FROM sessions WHERE campaign_id = ?", (cid,)).fetchone()[0] if c else 0
    return render_template("campaign_edit.html", c=c, next_num=next_num, feat_levels=dnd_data.FEAT_LEVELS, feats_off=shown["feats_off"], rules=shown,
                           n_chars=n_chars, n_sessions=n_sessions, attune_over=attunement.excess(sys.modules[__name__], cid) if c else [],
                           heroes_over=hero_limit.over(sys.modules[__name__], cid) if c else [],
                           multi_heroes=[r["name"] for r in get_db().execute("SELECT name, data FROM characters WHERE campaign_id = ? AND data LIKE '%class_path%' ORDER BY name", (cid,))
                                         if multiclass.is_multi(json.loads(r["data"] or "{}"))] if c else [],
                           asi_levels={"default": classes_data.DEFAULT_ASI, **classes_data.ASI_LEVELS}, **campaign_spell_page(), **book_rules.page())


def campaign_spell_page():
    """Раздел «Заклинания» настроек кампании: книги с числом заклинаний и выдаваемых умениями, все заклинания по кругам."""
    counts, forced = spell_rules.book_counts(), spell_rules.forced_grants()
    books = [dict(b, total=counts[b["id"]][0], forced=counts[b["id"]][1]) for b in dnd_data.SPELL_BOOKS.values()]
    spells = sorted(dnd_data.SPELLS, key=lambda s: (s["level"], s["name"]))
    return {"spell_books": books, "spell_list": spells, "spell_forced": forced, "spell_givers": homebrew_spells.givers()}


@app.route("/campaign/<int:cid>/delete", methods=["POST"])
@admin_required
def campaign_delete(cid):
    db = get_db()
    c = get_campaign(cid)
    if db.execute("SELECT 1 FROM characters WHERE campaign_id = ?", (cid,)).fetchone():
        flash("В кампании есть персонажи. Сначала перенесите или удалите их.", "error")
        return redirect(url_for("campaign_edit", cid=cid))
    db.execute("DELETE FROM campaigns WHERE id = ?", (cid,))
    screen_own.forget_campaign(db, cid)
    screen_traps.forget_campaign(db, cid)
    screen_edit.forget_campaign(db, cid)
    rule_nums.forget_campaign(db, cid)
    db.commit()
    flash(f"Кампания «{c['name']}» удалена.", "ok")
    return redirect(url_for("index"))


def delete_session(c, s, rollback=True, wipe_log=True, wipe_chat=True):
    """Удаляет сессию без следа: откатывает все её отменяемые изменения (от последнего к первому),
    стирает её строки лога и сообщения чата, отправленные за время сессии."""
    db, cid, done = get_db(), c["id"], []
    rows = db.execute("SELECT * FROM log_entries WHERE campaign_id = ? AND session_number = ? ORDER BY sort DESC",
                      (cid, s["number"])).fetchall()
    if rollback:
        n = 0
        for e in rows:
            if e["undo"] and not e["undone"]:
                restore_snapshot(e["undo"])
                n += 1
        if n:
            done.append(f"откачено изменений: {n}")
    if wipe_log and rows:
        db.execute("DELETE FROM log_entries WHERE campaign_id = ? AND session_number = ?", (cid, s["number"]))
        done.append(f"строк лога удалено: {len(rows)}")
    keys = s.keys()
    start = s["started_at"] if "started_at" in keys else ""
    if wipe_chat and start:
        end = (s["finished_at"] if "finished_at" in keys else "") or now()
        ids = [r[0] for r in db.execute(
            "SELECT m.id FROM chat_messages m JOIN chats ch ON ch.id = m.chat_id WHERE ch.campaign_id = ?"
            " AND m.created_at >= ? AND m.created_at <= ?", (cid, start, end))]
        if ids:
            db.executemany("DELETE FROM chat_messages WHERE id = ?", [(i,) for i in ids])
            db.execute("DELETE FROM chats WHERE campaign_id = ? AND id NOT IN (SELECT DISTINCT chat_id FROM chat_messages)", (cid,))
            done.append(f"сообщений чата удалено: {len(ids)}")
    if rollback and "status" in keys and s["status"] == "running":
        db.execute("DELETE FROM combats WHERE campaign_id = ?", (cid,))
    for f in db.execute("SELECT file FROM session_files WHERE session_id = ?", (s["id"],)).fetchall():
        try:
            os.remove(os.path.join(SESSION_FILE_DIR, f["file"]))
        except OSError:
            pass
    db.execute("DELETE FROM session_files WHERE session_id = ?", (s["id"],))
    db.execute("DELETE FROM sessions WHERE id = ?", (s["id"],))
    bump(cid)
    db.commit()
    return done


SESSION_RANK = {"planned": 0, "finished": 1, "running": 2}


def session_date_iso(v):
    """Дата игры для <input type=date>: «12.10.2026» или «2026-10-12» → «2026-10-12»; иначе None (старый свободный текст)."""
    v = (v or "").strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(v, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


def session_date_out(v):
    """Дата из формы — в привычном виде «12.10.2026» (свободный текст остаётся как есть)."""
    v = (v or "").strip()[:50]
    try:
        return datetime.strptime(v, "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return v


def merge_text(old, new, caption):
    """Две части одной сессии: старая, черта, подпись, новая. Пустая часть разделителя не получает."""
    old, new = (old or "").rstrip(), (new or "").strip()
    if not new or new == old.strip():
        return old
    if not old.strip():
        return new
    return f"{old}\n\n---\n\n{caption}\n\n{new}\n"


def merge_session(t, vals, src=None, db=None):
    """Дописывает запись о сессии в уже существующую сессию t с тем же номером: рекап и НПС — через черту
    с подписью, пустые название и дата — из записи. Если src — другая строка sessions, к t переходят её
    заметки, оценки, файлы подготовки и время игры, а сама строка удаляется. db — при запуске (без запроса)."""
    live, db = db is None, db or get_db()
    caption = "*Дописано " + datetime.now().strftime("%d.%m.%Y") + (
        f" — из записи «{vals['title']}»" if vals["title"] and vals["title"] != t["title"] else "") + (
        f", игра {vals['date']}" if vals["date"] and vals["date"] != t["date"] else "") + "*"
    status = max(t["status"], src["status"] if src else "finished", key=lambda x: SESSION_RANK.get(x, 0))
    upd = {"title": t["title"] or vals["title"], "date": t["date"] or vals["date"],
           "recap": merge_text(t["recap"], vals["recap"], caption), "npcs": merge_text(t["npcs"], vals["npcs"], caption),
           "status": status, "updated_at": now()}
    if src:
        sid = src["id"]
        starts = [x for x in (t["started_at"], src["started_at"]) if x]
        upd["started_at"] = min(starts) if starts else ""
        upd["finished_at"] = "" if status == "running" else max(t["finished_at"], src["finished_at"])
        ws = [x for x in (t["world_start"], src["world_start"]) if x is not None]
        we = [x for x in (t["world_end"], src["world_end"]) if x is not None]
        upd["world_start"], upd["world_end"] = (min(ws) if ws else None), (max(we) if we else None)
        if t["prep"] in ("", "{}") and src["prep"] not in ("", "{}"):
            upd["prep"], upd["intro_run"] = src["prep"], src["intro_run"]
        db.execute("UPDATE session_files SET session_id = ? WHERE session_id = ?", (t["id"], sid))
        db.execute("UPDATE OR IGNORE session_ratings SET session_id = ? WHERE session_id = ?", (t["id"], sid))
        for n in db.execute("SELECT * FROM notes WHERE target_kind = 'session' AND target_id = ?", (sid,)).fetchall():
            mine = db.execute("SELECT * FROM notes WHERE target_kind = 'session' AND target_id = ? AND user_id = ?",
                              (t["id"], n["user_id"])).fetchone()
            if mine:
                db.execute("UPDATE notes SET text = ?, updated_at = ? WHERE id = ?",
                           (merge_text(mine["text"], n["text"], ""), now(), mine["id"]))
                db.execute("DELETE FROM notes WHERE id = ?", (n["id"],))
            else:
                db.execute("UPDATE notes SET target_id = ? WHERE id = ?", (t["id"], n["id"]))
        db.execute("DELETE FROM sessions WHERE id = ?", (sid,))
    db.execute("UPDATE sessions SET " + ", ".join(f"{k} = ?" for k in upd) + " WHERE id = ?", tuple(upd.values()) + (t["id"],))
    if live:
        bump(t["campaign_id"])


def merge_duplicate_sessions(db):
    """Один раз при запуске: сессии с одинаковым номером в кампании сливаются в старшую по id (через черту)."""
    dups = db.execute("SELECT campaign_id, number FROM sessions GROUP BY campaign_id, number HAVING COUNT(*) > 1").fetchall()
    for d in dups:
        rows = db.execute("SELECT * FROM sessions WHERE campaign_id = ? AND number = ? ORDER BY id",
                          (d["campaign_id"], d["number"])).fetchall()
        for src in rows[1:]:
            t = db.execute("SELECT * FROM sessions WHERE id = ?", (rows[0]["id"],)).fetchone()
            merge_session(t, {"title": src["title"], "date": src["date"], "recap": src["recap"], "npcs": src["npcs"]}, src, db)
    return len(dups)


@app.route("/campaign/<int:cid>/session/new", defaults={"sid": None}, methods=["GET", "POST"])
@app.route("/campaign/<int:cid>/session/<int:sid>", methods=["GET", "POST"])
@admin_required
def session_edit(cid, sid):
    db = get_db()
    c = get_campaign(cid)
    s = None
    if sid:
        s = db.execute("SELECT * FROM sessions WHERE id = ? AND campaign_id = ?", (sid, cid)).fetchone()
        if s is None:
            abort(404)
    if request.method == "POST":
        if request.form.get("action") == "delete" and s:
            if request.form.get("confirm_number", "").strip() != str(s["number"]):
                flash(f"Чтобы удалить, впишите номер сессии ({s['number']}).", "error")
                return redirect(url_for("session_edit", cid=cid, sid=s["id"]))
            done = delete_session(c, s, rollback=bool(request.form.get("rollback")),
                                  wipe_log=bool(request.form.get("wipe_log")), wipe_chat=bool(request.form.get("wipe_chat")))
            flash("Сессия удалена" + (": " + ", ".join(done) if done else "") + ".", "ok")
            return redirect(url_for("index"))
        number = int_field("number", 1, 0, 9999)
        vals = {"title": request.form.get("title", "").strip()[:240],
                "date": session_date_out(request.form.get("date", "")),
                "recap": request.form.get("recap", "").replace("\r\n", "\n"),
                "npcs": request.form.get("npcs", "").replace("\r\n", "\n")}
        # один номер — одна сессия: запись с занятым номером дописывается в ту сессию (через разделитель)
        other = db.execute("SELECT * FROM sessions WHERE campaign_id = ? AND number = ? AND id != ? ORDER BY id LIMIT 1",
                           (cid, number, s["id"] if s else 0)).fetchone()
        if other:
            merge_session(other, vals, s)
            db.commit()
            flash(f"Сессия {number} уже была: запись дописана в неё, части разделены чертой.", "ok")
            return redirect(url_for("index"))
        if s:
            db.execute("UPDATE sessions SET number=?, title=?, date=?, recap=?, npcs=?, updated_at=? WHERE id=?",
                       (number, vals["title"], vals["date"], vals["recap"], vals["npcs"], now(), s["id"]))
        else:       # запись о сессии без игры: игра уже была, просто не на сайте
            db.execute("INSERT INTO sessions (number, title, date, recap, npcs, updated_at, campaign_id, status)"
                       " VALUES (?, ?, ?, ?, ?, ?, ?, 'finished')",
                       (number, vals["title"], vals["date"], vals["recap"], vals["npcs"], now(), cid))
        db.commit()
        flash("Сессия сохранена.", "ok")
        return redirect(url_for("index"))
    top = db.execute("SELECT MAX(number) FROM sessions WHERE campaign_id = ?", (cid,)).fetchone()[0]
    next_num = session_zero.first_number(c) if top is None else top + 1
    want = request.args.get("number", type=int)          # «Черновик рекапа сессии N» из лога, записи о которой ещё нет (log_recap)
    want = want if s is None and want is not None and 0 <= want <= 9999 else None
    if want is not None:
        next_num = want
    draft = recap_draft(cid, s["number"] if s else want) if request.args.get("draft") and (s or want is not None) else ""
    taken = {r["number"]: r["title"] for r in db.execute(          # для подсказки «запись допишется в сессию N»
        "SELECT number, title FROM sessions WHERE campaign_id = ? AND id != ? ORDER BY id DESC", (cid, s["id"] if s else 0))}
    return render_template("session_edit.html", c=c, s=s, next_num=next_num, draft=draft, taken=taken,
                           date_iso=session_date_iso(s["date"] if s else ""))


# --------------------------------------------------------------------------
# Персонажи
# --------------------------------------------------------------------------
_STR_LIMITS = {
    "age": 50, "race": 50, "subrace": 50, "class": 50, "subclass": 50, "background": 50,
    "alignment": 10, "ability_method": 20, "ac": 20, "hp_max": 6,
    "languages": 2400, "proficiencies": 2400, "equipment": 6000, "spells": 6000,
    "features": 10000, "notes": 10000, "backstory": 30000,
}
_APPEARANCE = {"gender": 50, "height": 50, "weight": 50, "eyes": 75, "hair": 75, "skin": 75,
               "description": 3600}
_PERSONALITY = {"traits": 2400, "ideals": 2400, "bonds": 2400, "flaws": 2400}


def clean_character_data(raw):
    """Оставляет только известные поля разумной длины."""
    if not isinstance(raw, dict):
        raw = {}

    def txt(v, limit):
        return str(v if v is not None else "")[:limit]

    out = {k: txt(raw.get(k), lim).strip() if lim <= 60 else txt(raw.get(k), lim)
           for k, lim in _STR_LIMITS.items()}
    try:
        out["level"] = max(1, min(20, int(raw.get("level", 1))))
    except (TypeError, ValueError):
        out["level"] = 1
    for key in ("abilities_base", "abilities_extra"):
        d = raw.get(key) if isinstance(raw.get(key), dict) else {}
        vals = {}
        for a in dnd_data.ABILITY_IDS:
            try:
                vals[a] = max(-10, min(30, int(d.get(a, 10 if key == "abilities_base" else 0))))
            except (TypeError, ValueError):
                vals[a] = 10 if key == "abilities_base" else 0
        out[key] = vals

    def id_list(key, allowed, limit):
        v = raw.get(key) if isinstance(raw.get(key), list) else []
        res = []
        for x in v:
            if isinstance(x, str) and x in allowed and x not in res:
                res.append(x)
        return res[:limit]

    race = dnd_data.RACES_BY_ID.get(out.get("race"))
    sub = next((s for s in (race or {}).get("subraces", []) if s["id"] == out.get("subrace")), None)
    if out.get("subrace") and not sub:
        out["subrace"] = ""   # недоступные и неизвестные разновидности расы не сохраняются
    rule, _, chosen = dnd_data.race_asi_selection(raw, race, sub)
    variants = (rule or {}).get("variants", {})
    mode = raw.get("race_ability_variant")
    out["race_ability_variant"] = mode if isinstance(mode, str) and mode in variants else "2-1" if variants else ""
    out["race_ability_choices"] = chosen
    out["skills"] = id_list("skills", dnd_data.ALL_SKILLS, 18)
    out["feats"] = id_list("feats", dnd_data.FEATS_BY_ID, 20)
    # повторяемые черты («Стихийный адепт») — по числу взятых раз, но не больше пяти (по числу стихий)
    rep = [x for x in out["feats"] if dnd_data.feat_repeatable(x)]
    room = 5
    for fid in rep:
        n = min(room, raw["feats"].count(fid))
        room -= n
        out["feats"] = ([x for x in out["feats"] if x != fid] + [fid] * n)[:20]
    out["expertise"] = id_list("expertise", dnd_data.ALL_SKILLS + list(dnd_data.TOOL_EXPERTISE), 18)
    inf = raw.get("infusions") if isinstance(raw.get("infusions"), list) else []
    out["infusions"] = list(dict.fromkeys(x for x in inf if classes_data.infusion_info(x)))[:12]
    rolls = raw.get("hp_rolls") if isinstance(raw.get("hp_rolls"), dict) else {}
    out["hp_rolls"] = {str(k): max(1, min(20, int(v))) for k, v in rolls.items()          # к20 — самая большая кость своего класса; по кости класса режет passed_levels.clean
                       if str(k).isdigit() and 2 <= int(k) <= 20 and str(v).isdigit()}
    out["spell_ids"] = id_list("spell_ids", dnd_data.SPELLS_BY_ID, 200)
    # R24: подготовленные на день хранятся отдельно от книги волшебника и от известных заклинаний
    out["prepared_ids"] = id_list("prepared_ids", dnd_data.SPELLS_BY_ID, 80)
    multiclass.clean(raw, out)           # несколько классов: путь по уровням, подклассы и заклинания каждого класса
    passed_levels.clean(raw, out)        # что взято на каждом повышении характеристик, броски — не больше кости класса
    dnd_data.split_prepared(out)
    # замены заклинаний подкласса (Аберрантный разум, Заводная душа): {исходное: новое}
    swaps = raw.get("subclass_swaps") if isinstance(raw.get("subclass_swaps"), dict) else {}
    out["subclass_swaps"] = {k: v for k, v in list(swaps.items())[:20]
                             if k in dnd_data.SPELLS_BY_ID and isinstance(v, str) and v in dnd_data.SPELLS_BY_ID}
    # выборы внутри класса: {набор: [варианты]} — только известные наборы и варианты
    ch = raw.get("choices") if isinstance(raw.get("choices"), dict) else {}
    choices = {}
    for set_id, vals in ch.items():
        spec = class_options.OPTIONS.get(set_id)
        if not spec or not isinstance(vals, list):
            continue
        allowed = {"opt": spec.get("by_id", {}), "skill": dnd_data.SKILLS_BY_ID, "spell": dnd_data.SPELLS_BY_ID,
                   "weapon": inventory.WEAPONS, "ability": set(spec.get("from") or [])}.get(spec["type"])
        if allowed is None:
            continue
        res = []
        for x in vals:
            if isinstance(x, str) and x in allowed and x not in res:
                res.append(x)
        if res:
            choices[set_id] = res[:40]
    out["choices"] = choices
    for key, fields in (("appearance", _APPEARANCE), ("personality", _PERSONALITY)):
        d = raw.get(key) if isinstance(raw.get(key), dict) else {}
        out[key] = {f: txt(d.get(f), lim) for f, lim in fields.items()}
    out["own_nums"] = dnd_data.clean_own_nums(raw.get("own_nums"))      # свои числа героя: поверх расчёта (dnd_data.compute)
    for key in ("proficiency_ids", "proficiency_choices", "proficiency_removed", "proficiency_version", "proficiency_skills_snapshot"):
        if key in raw:
            out[key] = raw[key]
    sheet_extras(raw, out)
    return proficiencies.clean(out)


# Ключи листа, которых нет в редакторе: их пишут свои страницы — опыт («Дать опыт», turntables/monsters_plus.py) и
# «О каких реакциях спрашивать» (turntables/reactions.py). Лист при каждом сохранении собирается заново, поэтому чистильщик
# переносит их сам; раньше они молча пропадали при правке листа, повышении уровня, выборах после отдыха, решении Мастера.
SHEET_EXTRAS = ("xp", "react_off")
SHEET_FROM_BROWSER = ("character_edit", "rules_check", "own_auto")       # здесь лист прислал браузер


def sheet_extras(raw, out):
    """Переносит SHEET_EXTRAS в лист out. Обычно — из листа raw, который чистят. Когда лист прислал браузер, — из
    сохранённого: копия в открытой форме могла устареть (опыт выдали, пока лист правили), и сам игрок их не меняет.
    Чего в источнике нет, того не будет и в out."""
    src = raw
    if has_request_context() and request.endpoint in SHEET_FROM_BROWSER:
        row = get_db().execute("SELECT data FROM characters WHERE id = ?", ((request.view_args or {}).get("cid") or 0,)).fetchone()
        try:
            src = json.loads(row["data"] or "{}") if row else {}
        except ValueError:
            src = {}
    src = src if isinstance(src, dict) else {}
    for key in SHEET_EXTRAS:
        out.pop(key, None)
    xp = src.get("xp")
    if isinstance(xp, int) and not isinstance(xp, bool) and xp > 0:
        out["xp"] = min(xp, 10**9)
    off = src.get("react_off")
    off = list(dict.fromkeys(k for k in off if isinstance(k, str) and 0 < len(k) <= 80))[:200] if isinstance(off, list) else []
    if off:
        out["react_off"] = off


def character_info(row, everyone=False):
    unknown = not hero_known(row)       # загадка (turntables/hero_veil.py): чужой тайный герой
    if unknown and not everyone:        # прочитан мимо load_characters — наружу уходит пустая заглушка
        return hero_mask(row)
    data = dnd_data.split_prepared(json.loads(row["data"] or "{}"))
    boons.load(get_db(), row, data)     # действующие дары (turntables/boons.py); выше — прежние листы: подготовленные — отдельно (R24)
    # доспехи — скорость; предметы с характеристикой (рукавицы силы огра) или прибавкой к магии (амулет благочестия) — сами числа
    gear = [{"name": g["name"], "kind": g["kind"], "qty": g["qty"], "data": json.loads(g["data"] or "{}")} for g in get_db().execute(
        "SELECT name, kind, qty, data FROM items WHERE owner_kind = 'pc' AND owner_id = ?"
        " AND (kind IN ('armor', 'shield') OR data LIKE '%\"abil\"%' OR data LIKE '%\"spell_%' OR data LIKE '%\"daily\"%' OR data LIKE '%\"mid\": \"_%')", (row["id"],))]
    cursed = lyc_traits(row)            # ликантропия (turntables/lycanthropy.py): скрытая не меняет ничего
    calc = dnd_data.compute(data, lyc_worn(gear, cursed))
    rune_item.settle(get_db(), row["id"], data, calc, lambda d: dnd_data.compute(d, lyc_worn(gear, cursed)))       # «Ваятель рун»
    armor = [g for g in gear if g["kind"] in ("armor", "shield") or g["data"].get("mid")]
    if armor:       # бонусы «без доспехов», доспех без нужной Силы, предметы с полётом и плаванием (inventory.apply_speed)
        inventory.apply_speed(calc, armor)
    resist = inventory.daily_resist(gear)
    if resist:      # «Доспех сопротивления»: наравне с сопротивлениями расы и умений
        calc["fx"] = dict(calc["fx"], resist=list(calc["fx"].get("resist") or []) + resist)
    lyc_apply(calc, cursed)
    keys = row.keys()
    return {
        "id": row["id"], "name": row["name"], "campaign_id": row["campaign_id"],
        "owner_id": row["owner_id"], "owner": row["owner"] if "owner" in keys else None,
        "updated_at": row["updated_at"] if "updated_at" in keys else "",
        "data": data, "calc": calc, "race_name": calc["race_name"], "class_name": calc["class_name"],
        "status": row["status"] if "status" in keys else "alive",
        "status_name": CHARACTER_STATUSES.get(row["status"] if "status" in keys else "alive", ""),
        "portrait": row["portrait"] if "portrait" in keys else "",
        "portrait_mask": row["portrait_mask"] if "portrait_mask" in keys else -1,
        "portrait_crop": row["portrait_crop"] if "portrait_crop" in keys else "",
        "approval": row["approval"] if "approval" in keys else "approved",
        "approval_note": row["approval_note"] if "approval_note" in keys else "",
        "veiled": hero_secret(row),       # остальные игроки героя ещё не знают
        "unknown": unknown,               # и смотрящий тоже (бывает только при everyone): наружу такого не отдавать
    }


def load_characters(where="", params=(), everyone=False):
    """Герои глазами смотрящего. everyone=True — все, включая чужих тайных (ch["unknown"]): только для расчётов,
    которым нужен весь отряд; показывать таких героев нельзя."""
    # герои чужих учебных кампаний не видны нигде
    hide = "c.campaign_id NOT IN (SELECT id FROM campaigns WHERE sandbox_user IS NOT NULL AND sandbox_user != ?)"
    uid = current_user()["id"] if current_user() else -1
    rows = get_db().execute(
        "SELECT c.*, u.username AS owner FROM characters c LEFT JOIN users u ON u.id = c.owner_id"
        # загадка (turntables/hero_veil.py): чужих тайных героев для игрока и телевизора нет ни в одном списке
        + " WHERE " + hide + " AND " + ("1" if everyone else hero_known_sql("c")) + (" AND (" + where + ")" if where else "")
        + " ORDER BY c.status != 'alive', c.name COLLATE NOCASE", (uid,) + tuple(params)).fetchall()
    return [character_info(r, everyone) for r in rows]


def get_character(cid):
    rows = load_characters("c.id = ?", (cid,))
    if not rows:       # и чужого тайного героя по прямому адресу тоже нет
        abort(404)
    return rows[0]


def hero_whole(cid):
    """Герой целиком, кто бы ни смотрел, в том числе вне запроса: только для расчётов при записи его состояния.
    Показывать такого нельзя: тайного героя (turntables/hero_veil.py) он отдаёт как есть."""
    row = get_db().execute("SELECT c.*, u.username AS owner FROM characters c LEFT JOIN users u ON u.id = c.owner_id WHERE c.id = ?", (cid,)).fetchone()
    return character_info(row, everyone=True) if row else None


def can_edit(ch):
    return is_admin() or ch["owner_id"] == current_user()["id"]


app.jinja_env.globals["character_statuses"] = CHARACTER_STATUSES
app.jinja_env.globals["sources"] = class_options.SOURCES


def add_character_revision(db, cid, name, campaign_id, owner_id, blob, note=""):
    """Сохраняет версию персонажа и удаляет самые старые сверх лимита."""
    db.execute("INSERT INTO character_revisions (character_id, campaign_id, owner_id, name, data,"
               " edited_by, edited_at, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
               (cid, campaign_id, owner_id, name, blob, current_user()["id"], now(), note))
    db.execute("DELETE FROM character_revisions WHERE character_id = ? AND id NOT IN ("
               " SELECT id FROM character_revisions WHERE character_id = ? ORDER BY id DESC LIMIT ?)",
               (cid, cid, CHARACTER_REVISION_LIMIT))


def portrait_orig(name):
    """Исходник портрета (для повторного кадрирования) лежит рядом: X.webp → X.orig.webp."""
    return name[:-5] + ".orig.webp" if name and name.endswith(".webp") else ""


def crop_from_form(form):
    """Кадр из окна обрезки: доли от размеров исходной картинки (x, y — левый верхний угол, s — сторона квадрата)."""
    try:
        x, y, size = (float(form.get(k, "")) for k in ("crop_x", "crop_y", "crop_s"))
    except ValueError:
        return None
    return (x, y, size) if size > 0 else None


def render_portrait(cid, file, old_name, prefix="", crop=None):
    """Готовит файлы портрета (WebP, до PORTRAIT_MAX_SIDE, и исходник рядом), в базу ничего не пишет. Без файла —
    перекадрирует исходник портрета old_name. → (имя файла или None, ошибка или None)."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None, "Для портретов нужна библиотека Pillow: выполните pip install -r requirements.txt"
    try:
        if file is not None:
            file.stream.seek(0, os.SEEK_END)
            size = file.stream.tell()
            file.stream.seek(0)
            if size > PORTRAIT_MAX_BYTES:
                return None, f"Картинка слишком большая: максимум {PORTRAIT_MAX_BYTES // (1024 * 1024)} МБ."
            src = pic_safe.open_image(file.stream, (2048, 2048))
        else:
            if not old_name:
                return None, "Сначала загрузите портрет."
            path = os.path.join(PORTRAIT_DIR, portrait_orig(old_name))
            if not os.path.isfile(path):
                path = os.path.join(PORTRAIT_DIR, secure_filename(old_name))   # старые портреты без исходника
            src = Image.open(path)
        src = ImageOps.exif_transpose(src)
        src = src.convert("RGBA" if "A" in src.getbands() or src.mode == "P" else "RGB")
        src.thumbnail((2048, 2048))
        img = src
        if crop:
            w, h = src.size
            side = max(8, min(int(round(crop[2] * w)), w, h))
            x = max(0, min(int(round(crop[0] * w)), w - side))
            y = max(0, min(int(round(crop[1] * h)), h - side))
            img = src.crop((x, y, x + side, y + side))
        img = img.copy()
        img.thumbnail((PORTRAIT_MAX_SIDE, PORTRAIT_MAX_SIDE))
        name = f"{prefix}{cid}-{secrets.token_hex(4)}.webp"
        img.save(os.path.join(PORTRAIT_DIR, name), "WEBP", quality=86)
        src.save(os.path.join(PORTRAIT_DIR, portrait_orig(name)), "WEBP", quality=88)
    except pic_safe.TooBig as e:
        return None, str(e)
    except Exception:
        return None, "Не удалось прочитать картинку. Подойдут JPG, PNG, WebP или GIF."
    return name, None


def save_portrait(cid, file=None, table="characters", prefix="", crop=None):
    """Сохраняет портрет. Без файла — перекадрирует уже загруженный исходник: он хранится отдельно, чтобы кадр можно было
    поменять позже. Возвращает ошибку или None."""
    assert table in ("characters", "npcs")
    db = get_db()
    old = db.execute(f"SELECT portrait FROM {table} WHERE id = ?", (cid,)).fetchone()
    old_name = old["portrait"] if old else ""
    name, err = render_portrait(cid, file, old_name, prefix, crop)
    if err:
        return err
    db.execute(f"UPDATE {table} SET portrait = ?, portrait_crop = ? WHERE id = ?",
               (name, ",".join(f"{v:.5f}" for v in crop) if crop else "", cid))
    db.commit()
    remove_portrait_file(old_name)
    return None


def remove_portrait_file(name):
    for n in (name, portrait_orig(name)):
        if n:
            path = os.path.join(PORTRAIT_DIR, secure_filename(n))
            if os.path.isfile(path):
                os.remove(path)


@app.route("/portraits/<name>")
@login_required
def portrait_file(name):
    name = secure_filename(name)
    # Загадка (turntables/hero_veil.py): портрет чужого тайного героя по прямой ссылке не отдаётся — ни кадр, ни исходник.
    base = name[:-10] + ".webp" if name.endswith(".orig.webp") else (tokens_mod.portrait_of_token(name) or name)   # фишка — как её портрет
    row = get_db().execute("SELECT * FROM characters WHERE portrait = ?", (base,)).fetchone() if base else None
    if row is not None and not hero_known(row):
        abort(404)
    if row is None and hero_lock.file_owner(name) is not None and not is_admin():      # портрет ещё не принят Мастером
        mine = get_db().execute("SELECT owner_id FROM characters WHERE id = ?", (hero_lock.file_owner(name),)).fetchone()
        if mine is None or mine["owner_id"] != current_user()["id"]:
            abort(404)
    draft = re.fullmatch(r"draft-(\d+)\.orig\.webp", name)        # исходник портрета черновика — только его автору и Мастеру
    if draft and not is_admin() and int(draft.group(1)) != current_user()["id"]:
        abort(404)
    return send_from_directory(PORTRAIT_DIR, name)


def portrait_asked(ch, new):
    """Герой согласован: портрет сменится, когда примет Мастер (turntables/hero_lock.py)."""
    hero_lock.portrait(ch, new)
    get_db().commit()
    flash("Портрет отправлен Мастеру. На листе он сменится, когда Мастер примет.", "ok")
    return redirect(url_for("character_view", cid=ch["id"]) + "#rulings")


@app.route("/character/<int:cid>/portrait", methods=["POST"])
@login_required
def character_portrait(cid):
    ch = get_character(cid)
    if not can_edit(ch):
        abort(403)
    if request.form.get("action") == "mask":
        try:
            m = int(request.form.get("mask", "-1"))
        except ValueError:
            m = -1
        m = m if portrait_mask_ok(m) else -1
        if hero_lock.locked(ch):
            return portrait_asked(ch, {"mask": m})
        db = get_db()
        db.execute("UPDATE characters SET portrait_mask = ? WHERE id = ?", (m, cid))
        db.commit()
        flash("Форма портрета обновлена.", "ok")
    elif request.form.get("action") == "delete":
        if hero_lock.locked(ch):
            return portrait_asked(ch, {"delete": True})
        db = get_db()
        db.execute("UPDATE characters SET portrait = '' WHERE id = ?", (cid,))
        notify_owner(ch, f"{ch['name']}: портрет удалён", url_for("character_view", cid=cid))
        db.commit()
        remove_portrait_file(ch["portrait"])
        flash("Портрет удалён.", "ok")
    else:
        f = request.files.get("portrait")
        crop = crop_from_form(request.form)
        if hero_lock.locked(ch) and (f and f.filename or crop):
            new, err = hero_lock.upload(ch, f if f and f.filename else None, crop)
            if new:
                return portrait_asked(ch, new)
        elif f and f.filename:
            err = save_portrait(cid, f, crop=crop)
        else:
            err = save_portrait(cid, None, crop=crop) if crop else "Выберите файл."
        if not err:
            notify_owner(ch, f"{ch['name']}: портрет обновлён", url_for("character_view", cid=cid))
            get_db().commit()
        flash(err or "Портрет обновлён.", "error" if err else "ok")
    return redirect(url_for("character_view", cid=cid))


@app.route("/character/<int:cid>/status", methods=["POST"])
@admin_required
def character_status(cid):
    ch = get_character(cid)
    status = request.form.get("status")
    if status in CHARACTER_STATUSES:
        db = get_db()
        snap = Snapshot().char(cid) if ch["status"] == "dead" and status == "alive" else None
        db.execute("UPDATE characters SET status = ? WHERE id = ?", (status, cid))
        if snap:        # погибшего не лечат — статус «Жив» и есть воскрешение: встаёт с 1 хитом; «Отменить» вернёт как было
            st, notes = load_char_state(cid), []
            tracker.revive(st, char_ctx(dict(ch, status=status)), notes)
            save_char_state(cid, st)
            log_event(ch["campaign_id"], notes or f"{ch['name']} возвращается к жизни.", kind="track", undo=snap.dump())
        if status != ch["status"]:
            notify_owner(ch, f"{ch['name']}: статус «{CHARACTER_STATUSES[status]}»", url_for("character_view", cid=cid))
            bump(ch["campaign_id"])               # статус в лог не пишется, а экраны должны узнать о нём сразу (гибель — сцена у всех)
        db.commit()
        flash(f"Статус: {CHARACTER_STATUSES[status]}.", "ok")
        extra = status in hero_limit.HOLDS and ch["status"] not in hero_limit.HOLDS and hero_limit.warning(sys.modules[__name__], ch["campaign_id"], ch["owner_id"])
        if extra:
            flash(extra, "error")
    return redirect(url_for("character_view", cid=cid))


APPROVAL_NAMES = {"draft": "Черновик", "pending": "На согласовании", "rework": "На переделке", "approved": "Согласован"}
app.jinja_env.globals["approval_names"] = APPROVAL_NAMES


def hero_moved(chid, campaign_id, owner_id):
    """Игрок перенёс героя в другую кампанию. Согласие Мастера осталось в прежней: здесь герой — как только что созданный,
    черновик, которого отряд ещё не видел (в учебной кампании, как и при создании, согласован сразу). Возвращает новый статус."""
    db = get_db()
    sandbox = db.execute("SELECT sandbox_user FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()[0]
    veiled, joined = hero_fresh(campaign_id, owner_id, False)
    approval = "approved" if sandbox else "draft"
    db.execute("UPDATE characters SET approval = ?, approval_note = '', veiled = ?, joined = ? WHERE id = ?", (approval, veiled, joined, chid))
    return approval


@app.route("/character/<int:cid>/approval", methods=["POST"])
@login_required
def character_approval(cid):
    """Согласование героя: игрок отправляет (submit), Мастер согласует (approve) или возвращает на переделку (rework)."""
    ch = get_character(cid)
    action = request.form.get("action")
    db = get_db()
    url = url_for("character_view", cid=cid)
    if action == "submit":
        if not can_edit(ch):
            abort(403)
        if ch["approval"] not in ("draft", "rework"):
            return redirect(url)
        if any(p["level"] == "error" for p in problems_of(ch)):
            flash("Сначала устраните проблемы из чека готовности, потом отправляйте героя Мастеру.", "error")
            return redirect(url)
        db.execute("UPDATE characters SET approval = 'pending', approval_note = '' WHERE id = ?", (cid,))
        notify_admins(f"{ch['name']}: персонаж ждёт согласования", url, ch["campaign_id"])
        flash("Отправлено Мастеру на согласование.", "ok")
        if not is_admin() and zero_active(ch["campaign_id"]) is not None:
            url = url_for("zero_page", cid=ch["campaign_id"])
    elif action in ("approve", "rework"):
        if not is_admin():
            abort(403)
        if action == "approve":
            db.execute("UPDATE characters SET approval = 'approved', approval_note = '' WHERE id = ?", (cid,))
            hero_approved(cid)       # в первый раз герой входит в отряд: открыто или под «?»
            notify_owner(ch, f"{ch['name']}: персонаж согласован, он создан!", url)
            flash("Персонаж согласован!", "celebrate")
        else:
            note = " ".join((request.form.get("note") or "").split())[:500]
            db.execute("UPDATE characters SET approval = 'rework', approval_note = ? WHERE id = ?", (note, cid))
            notify_owner(ch, f"{ch['name']}: вернули на переделку" + (f": {note}" if note else ""), url)
            flash("Персонаж возвращён на переделку.", "ok")
    else:
        abort(400)
    db.commit()
    _PROBLEM_CACHE.clear()            # у согласованного героя недостающая черта — предупреждение, у черновика — ошибка
    return redirect(url)


@app.route("/characters/my")
@login_required
def my_characters():
    admin = is_admin()
    owner = request.args.get("owner", "")
    if admin:       # Мастер управляет всеми героями — и с игроками, и без
        chars = load_characters()
        if owner == "none":
            chars = [ch for ch in chars if not ch["owner_id"]]
        elif owner.isdigit():
            chars = [ch for ch in chars if ch["owner_id"] == int(owner)]
    else:
        chars = load_characters("c.owner_id = ?", (current_user()["id"],))
    groups = []
    for c in all_campaigns():
        cc = [ch for ch in chars if ch["campaign_id"] == c["id"]]
        if cc or (admin and not owner):
            groups.append({"campaign": c, "title": campaign_title(c), "characters": cc})
    users = get_db().execute("SELECT id, username FROM users ORDER BY username COLLATE NOCASE").fetchall() if admin else []
    camps = allowed_campaigns()
    full = {} if admin else hero_limit.full(sys.modules[__name__], camps)
    return render_template("my_characters.html", groups=groups, can_create=bool(camps), can_start=len(full) < len(camps), users=users, owner=owner,
                           hero_full=[(campaign_title(c), full[c["id"]]) for c in camps if c["id"] in full],
                           draft=my_draft())


DRAFT_MAX_CHARS = 400_000


def my_draft():
    """Незаконченный новый герой текущего пользователя: {name, campaign_id, updated_at, payload} или None."""
    user = current_user()
    row = user and get_db().execute("SELECT * FROM character_drafts WHERE owner_id = ?", (user["id"],)).fetchone()
    if not row:
        return None
    try:
        payload = json.loads(row["payload"])
    except ValueError:
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("st"), dict):
        return None
    return {"name": row["name"], "campaign_id": row["campaign_id"], "updated_at": row["updated_at"], "payload": payload}


app.jinja_env.globals["my_draft"] = my_draft


def draft_portrait_path(uid):
    """Исходник портрета черновика (до кадрирования): один файл на пользователя."""
    return os.path.join(PORTRAIT_DIR, f"draft-{int(uid)}.orig.webp")


def drop_draft_portrait(uid):
    path = draft_portrait_path(uid)
    try:
        os.remove(path)
    except OSError:       # нет файла или он как раз отдаётся браузеру — в следующий раз уберётся
        pass


@app.route("/character/draft/portrait", methods=["GET", "POST"])
@login_required
def character_draft_portrait():
    """Портрет черновика лежит на сайте отдельным файлом: после перезагрузки страница забирает его обратно."""
    uid = current_user()["id"]
    path = draft_portrait_path(uid)
    if request.method == "GET":
        if not os.path.isfile(path):
            abort(404)
        return send_file(path, mimetype="image/webp", max_age=0)
    f = request.files.get("portrait")
    if not f or not f.filename or not allowed_campaigns():
        abort(400)
    f.stream.seek(0, os.SEEK_END)
    size = f.stream.tell()
    f.stream.seek(0)
    if size > PORTRAIT_MAX_BYTES:
        abort(413, f"Картинка слишком большая: максимум {PORTRAIT_MAX_BYTES // (1024 * 1024)} МБ.")
    try:
        from PIL import ImageOps
        src = ImageOps.exif_transpose(pic_safe.open_image(f.stream, (2048, 2048)))
        src = src.convert("RGBA" if "A" in src.getbands() or src.mode == "P" else "RGB")
        src.thumbnail((2048, 2048))
        src.save(path, "WEBP", quality=88)
    except pic_safe.TooBig as e:
        abort(413, str(e))
    except Exception:
        abort(400, "Не удалось прочитать картинку.")
    return jsonify(ok=True)


@app.route("/character/draft", methods=["POST"])
@login_required
def character_draft_save():
    """Автосохранение черновика нового героя: страница создания присылает всё, что выбрано на данный момент."""
    if not allowed_campaigns():
        abort(403)
    raw = request.form.get("payload", "")
    if len(raw) > DRAFT_MAX_CHARS:
        abort(413, "Черновик слишком большой.")
    try:
        payload = json.loads(raw)
    except ValueError:
        abort(400, "Черновик повреждён.")
    if not isinstance(payload, dict) or not isinstance(payload.get("st"), dict):
        abort(400, "Черновик повреждён.")
    name = " ".join(str(payload.get("name") or "").split())[:100]
    ts = now()
    if not payload.get("portrait"):       # портрет убрали — файл больше не нужен
        drop_draft_portrait(current_user()["id"])
    db = get_db()
    db.execute("INSERT INTO character_drafts (owner_id, campaign_id, name, payload, updated_at) VALUES (?, ?, ?, ?, ?)"
               " ON CONFLICT(owner_id) DO UPDATE SET campaign_id = excluded.campaign_id, name = excluded.name,"
               " payload = excluded.payload, updated_at = excluded.updated_at",
               (current_user()["id"], _int_or(payload.get("campaign_id"), 0) or None, name, raw, ts))
    db.commit()
    return jsonify(ok=True, at=ts)


@app.route("/character/draft/delete", methods=["POST"])
@login_required
def character_draft_delete():
    """Выбросить черновик: из окна «Отмена» на странице создания (fetch) или с карточки в «Моих персонажах»."""
    db = get_db()
    db.execute("DELETE FROM character_drafts WHERE owner_id = ?", (current_user()["id"],))
    db.commit()
    drop_draft_portrait(current_user()["id"])
    if request.form.get("json"):
        return jsonify(ok=True)
    flash("Черновик персонажа удалён.", "ok")
    return redirect(url_for("my_characters"))


@app.route("/character/own-auto", methods=["POST"])
@login_required
def own_auto():
    """Числа «по правилам» для раздела «Свои числа» редактора: лист как в форме, без своих чисел."""
    try:
        raw = json.loads(request.form.get("data", "{}"))
    except ValueError:
        raw = {}
    data = clean_character_data(raw if isinstance(raw, dict) else {})
    data["own_nums"] = {}
    calc = dnd_data.compute(data)
    sp = calc.get("spell") or calc.get("race_spell") or {}
    nums = {"speed": calc.get("speed"), **{k: speeds.as_dict(calc.get("speeds")).get(k) for k in speeds.ORDER[1:]}, "init": calc["initiative"], "passive": calc["passive"], "dv": calc.get("darkvision"),
            "spell_dc": sp.get("dc"), "spell_atk": sp.get("attack")}
    for p in multiclass.casters(calc) if calc.get("classes") else []:       # Сл и атака второго и следующих классов
        if p["own_key"]:
            nums.update({"spell_dc" + p["own_key"]: p["spell"]["dc"], "spell_atk" + p["own_key"]: p["spell"]["attack"]})
    nums.update({f"sv:{s['id']}": s["bonus"] for s in calc["saves"]})
    nums.update({f"sk:{s['id']}": s["bonus"] for s in calc["skills"]})
    out = {k: ("нет" if v is None else f"{v} фт." if dnd_data.OWN_NUMS[k][3] == "ft" else str(v)) for k, v in nums.items()}
    return jsonify(auto=out, caster=bool(sp), speeds=[[m["name"], m["ft"], m["icon"]] for m in speeds.owned(calc.get("speeds"), off=False)])


def can_class_path(ch, rules):
    """Кто раскладывает уровни по классам в редакторе: Мастер — всегда; игрок — пока герой новый и не согласован, если Мастер
    разрешил мультикласс. Согласованному герою класс прибавляет только повышение уровня."""
    return is_admin() or rules["multiclass"] != multiclass.OFF and (ch is None or ch.get("approval", "approved") != "approved")


def keep_class_path(ch, data, rules):
    """Лист сохраняет игрок (на месте): раскладка уровней по классам остаётся прежней, если менять её может только Мастер."""
    if can_class_path(ch, rules):
        return
    old = ch["data"] if ch else {}
    if multiclass.is_multi(old):
        subs = data.get("subclasses") or old.get("subclasses") or {}
        new = dict(data, class_path=old["class_path"], subclasses=subs, **{k: data.get(k) or old.get(k) or {} for k in ("spells_by", "prepared_by")})
        if new["class"] != old["class_path"][0]:
            new["subclass"] = subs.get(old["class_path"][0], "")
    elif multiclass.is_multi(data):
        new = {k: v for k, v in data.items() if k not in ("class_path", "subclasses", "spells_by", "prepared_by")}
        if ch:
            new.update({k: old.get(k) for k in ("class", "subclass", "level")})
    else:
        return
    new = clean_character_data(new)
    data.clear()
    data.update(new)


def class_path_refusal(ch, data, rules):
    """Почему игрок не может сохранить такую раскладку: не хватает характеристик по книге. Пусто — можно."""
    if rules["multiclass"] != multiclass.BOOK or not multiclass.is_multi(data) or ch and ch["data"].get("class_path") == data["class_path"]:
        return ""
    scores = {a["id"]: a["score"] for a in dnd_data.compute(data)["abilities"]}
    low = [f"{dnd_data.CLASSES_BY_ID[c]['name']}: {multiclass.need_text(c, scores)}" for c in dict.fromkeys(data["class_path"]) if multiclass.missing(c, scores)]
    return "Мультикласс по правилам книги: не хватает характеристик. " + "; ".join(low) + "." if low else ""


@app.route("/character/new", defaults={"cid": None}, methods=["GET", "POST"])
@app.route("/character/<int:cid>/edit", methods=["GET", "POST"])
@login_required
def character_edit(cid):
    db = get_db()
    ch = get_character(cid) if cid else None
    draft = None
    if ch and not can_edit(ch):
        abort(403)
    campaigns = allowed_campaigns(ch["campaign_id"] if ch else None)
    if not campaigns:
        flash("Мастер ещё не добавил вас ни в одну кампанию. Попросите его об этом." if all_campaigns()
              else "Сначала Мастер должен создать кампанию.", "error")
        return redirect(url_for("index"))
    users = db.execute("SELECT id, username FROM users ORDER BY username COLLATE NOCASE").fetchall() \
        if is_admin() else []
    # предел героев на игрока (turntables/hero_limit.py): куда этот игрок героя уже не добавит; своё место в своей кампании — его
    heroes_full = {k: v for k, v in hero_limit.full(sys.modules[__name__], campaigns).items() if not ch or (k != ch["campaign_id"] and ch["status"] in hero_limit.HOLDS)}
    rules_warn = []
    lock = bool(ch) and hero_lock.locked(ch)      # согласованный герой: правку игрока решает Мастер
    if request.method == "POST":
        try:
            raw = json.loads(request.form.get("data", "{}"))
        except ValueError:
            raw = {}
        if lock and isinstance(raw, dict):        # уровень растёт только через «Повышение»
            raw = {k: v for k, v in raw.items() if k not in hero_lock.LEVEL}
            raw.update({k: ch["data"][k] for k in hero_lock.LEVEL if k in ch["data"]})
        data = clean_character_data(raw)
        campaign_id = ch["campaign_id"] if lock else int_field("campaign_id", 0, 0, 10**9)
        if not any(c["id"] == campaign_id for c in campaigns):
            campaign_id = ch["campaign_id"] if ch else campaigns[0]["id"]
        moved = bool(ch) and campaign_id != ch["campaign_id"]      # перенос в другую кампанию: игроку герой там — как только что созданный
        rules = campaign_rules(campaign_id)
        if not is_admin():
            keep_class_path(ch, data, rules)
        if not is_admin():      # нулевая сессия: пока идут записки, героя не создают; класс и раса из записок — только Мастеру
            if (ch is None or moved) and zero_waits(campaign_id, current_user()["id"]):
                abort(400, "Сначала записки: герой создаётся после них.")
            refusal = zero_hero_refusal(next(c for c in campaigns if c["id"] == campaign_id), current_user()["id"], data, ch is None or moved)
            if refusal:
                abort(400, refusal)
        if ch is None and not is_admin():       # новый герой игрока: стартовый уровень и разрешённые способы — как задал Мастер
            if multiclass.is_multi(data):
                path_ = (data["class_path"] + [data["class_path"][-1]] * 20)[:rules["start_level"]]
                fit = {"class_path": path_, "level": len(path_), "subclass": (data.get("subclasses") or {}).get(path_[0], "")}
            else:
                fit = {"level": rules["start_level"]}
            if any(data.get(k) != v for k, v in fit.items()):
                if not isinstance(raw, dict) or not isinstance(raw.get("asi_picks"), dict):
                    data.pop("asi_picks", None)         # старый клиент о выборе за уровни не знает — и спрашивать с него нечего
                data = clean_character_data(dict(data, **fit))
            if (data.get("ability_method") or "standard") not in rules["methods"]:
                abort(400, "Этот способ распределения характеристик Мастер в кампании не разрешил.")
        if not is_admin() and not lock:         # хиты за пройденные уровни — как велит кампания
            passed_levels.by_campaign(data, ch["data"] if ch else None, rules["hp_mode"])
        # выключенные расы, подклассы и предыстории: игрок не выберет их заново; выбранное раньше остаётся — о нём скажет чек
        book_no = "" if is_admin() else book_rules.refusal(rules, data, ch["data"] if ch else None, bool(ch) and ch["campaign_id"] != campaign_id,
                                                           zero_lock(campaign_id, current_user()["id"]))
        # вторая черта варианта человека выключена: новый герой и черновик лишнюю черту не возьмут; согласованному — вопрос Мастеру
        if not is_admin() and not rules["variant_feat"] and not book_no and (
                ch is None or not rulings_mod.applies(ch) and len(data["feats"]) > len(ch["data"].get("feats", []))):
            book_no = extra_feats_problem(data, campaign_id)
        book_no = book_no or ("" if is_admin() else class_path_refusal(ch, data, rules))
        seen = 0 if ch or is_admin() else int_field("level_seen", 0, 0, 20)
        if seen and seen != rules["start_level"] and not book_no:       # уровень сменили, пока лист был открыт: сперва показать игроку новый
            book_no = f"Мастер сменил стартовый уровень: было {seen}, теперь {rules['start_level']}. Герой не сохранён: проверьте новые выборы и сохраните ещё раз."
        book_no = heroes_full.get(campaign_id) or book_no       # мест нет: лист остаётся в форме, герой не создан и не перенесён
        if data.get("class") and data["class"] not in dnd_data.CLASSES_BY_ID:      # свой класс убрали в черновик или удалили, пока лист был открыт; лист откатили к версии с ним
            book_no = "Такого класса больше нет. Выберите другой класс и сохраните ещё раз."
        starter_counts = None
        if ch is None and data.get('class') in starting_equipment.RULES:
            calc = dnd_data.compute(data)
            selections = raw.get('starting_equipment')
            if selections is None:  # Older API clients still receive real equipment.
                selections = starting_equipment.choose(data['class'], calc, __import__('random').Random(0))
            try:
                starter_counts = starting_equipment.resolve(data['class'], selections, calc)
            except ValueError as exc:
                abort(400, str(exc))
        elif ch is None and data.get('class') in dnd_data.CLASSES_BY_ID:      # свой класс из мастерской: готового набора у него нет — выдаётся снаряжение предыстории
            calc, selections, starter_counts = dnd_data.compute(data), [], {}
        if isinstance(raw, dict) and raw.get("proficiency_version") == 1:
            errors = proficiencies.resolve(dict(data, proficiency_choices=raw.get("proficiency_choices")))["errors"]
            if errors:
                abort(400, "; ".join(errors))
        name = " ".join(request.form.get("name", "").split())[:100]
        if is_admin():
            owner_id = int_field("owner_id", 0, 0, 10**9) or None
            if owner_id and not any(u["id"] == owner_id for u in users):
                owner_id = current_user()["id"]
        else:
            owner_id = ch["owner_id"] if ch else current_user()["id"]
        # «Не по правилам»: новое нарушение правил игрок сначала видит сам; «Отправить Мастеру» — в очередь,
        # режим кампании (б) — лист не меняется, пока Мастер не примет
        rules_new = rulings_mod.new_problems(ch, data, campaign_id) if ch and name and not book_no else []
        rules_warn = rules_new if rules_new and not request.form.get("rules_ack") else []
        rules_hold = bool(rules_new) and not rules_warn and rulings_mod.mode_for(campaign_id) == "b"
        if not name or rules_warn or book_no:
            if book_no:
                flash(book_no, "error")
            if ch is None and starter_counts is not None:
                data["starting_equipment"] = selections
            if not name:
                flash("Укажите имя персонажа.", "error")
            ch_form = {"name": name, "campaign_id": campaign_id, "owner_id": owner_id, "data": data,
                       "status": request.form.get("status", ch["status"] if ch else "alive")}
        elif lock:
            return hero_lock.from_editor(ch, data, name, rules_new)
        else:
            ts, uid, blob = now(), current_user()["id"], json.dumps(data, ensure_ascii=False)
            status = request.form.get("status") if is_admin() else None
            arrived = ""        # игрок перенёс героя: кем тот стал в новой кампании
            if ch and rules_hold:
                rulings_mod.submit(ch, rules_new, "sheet", "Лист героя", "b", ch["data"], data, ch["name"], name)
                new_id = ch["id"]
            elif ch:
                db.execute("UPDATE characters SET name=?, campaign_id=?, owner_id=?, data=?, updated_at=?,"
                           " updated_by=? WHERE id=?", (name, campaign_id, owner_id, blob, ts, uid, ch["id"]))
                if not is_admin() and moved:
                    arrived = hero_moved(ch["id"], campaign_id, owner_id)
                elif not is_admin() and ch["approval"] == "pending":      # правка после отправки — отправить заново
                    db.execute("UPDATE characters SET approval = 'draft' WHERE id = ?", (ch["id"],))
                new_id = ch["id"]
            else:
                sandbox = db.execute("SELECT sandbox_user FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()[0]
                # герой игрока сначала черновик: его должен согласовать Мастер (учебные и созданные Мастером — сразу согласованы)
                veiled, joined = hero_fresh(campaign_id, owner_id, is_admin())       # загадка: turntables/hero_veil.py
                new_id = db.execute(
                    "INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by, approval, veiled, joined)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (campaign_id, owner_id, name, blob, ts, ts, uid, "approved" if is_admin() or sandbox else "draft", veiled, joined)).lastrowid
                if is_admin():
                    hero_created(new_id)
            bg_coins = {}
            if ch is None and starter_counts is not None:
                starting_equipment.grant(db, new_id, starter_counts, calc, ts)
                # снаряжение предыстории — вместе со снаряжением класса: вещи в инвентарь, монеты кошеля — в кошелёк
                bg_coins = starting_equipment.grant_background(db, new_id, data.get("background"), data, calc, ts)
            if ch is None and (rules["start_gold"] or any(bg_coins.values())):   # стартовое золото кампании и монеты предыстории — один раз, при создании
                st0 = load_char_state(new_id)
                for coin, n in [("gp", rules["start_gold"]), *bg_coins.items()]:
                    st0["coins"][coin] = min(10**7, st0["coins"].get(coin, 0) + n)
                save_char_state(new_id, st0)
            if status in CHARACTER_STATUSES:
                db.execute("UPDATE characters SET status = ? WHERE id = ?", (status, new_id))
            if is_admin():      # нулевая сессия: Мастер сменил класс или расу — записка идёт за листом
                zero_master_saved(campaign_id, owner_id, data)
                own_allow(db, new_id, campaign_id, data)     # свои числа, убранное и данное Мастером — уже его решение
            if ch and (data != ch["data"] or name != ch["name"]
                       or (status in CHARACTER_STATUSES and status != ch["status"])):
                notify_owner({"owner_id": owner_id}, f"{name}: изменён лист персонажа", url_for("character_view", cid=new_id))
            elif ch is None:
                notify_owner({"owner_id": owner_id}, f"{name}: создан новый персонаж для вас", url_for("character_view", cid=new_id))
            if not rules_hold:
                add_character_revision(db, new_id, name, campaign_id, owner_id, blob)
            if rules_new and not rules_hold:
                rulings_mod.submit(ch, rules_new, "sheet", "Лист героя", "a", ch["data"], data, ch["name"], name)
            if ch is None:      # герой создан — черновик больше не нужен
                db.execute("DELETE FROM character_drafts WHERE owner_id = ?", (uid,))
            db.commit()
            if ch is None:
                drop_draft_portrait(uid)      # портрет уже ушёл вместе с формой
            f = request.files.get("portrait")
            if request.form.get("portrait_delete") and not (f and f.filename) and ch and ch["portrait"]:
                db.execute("UPDATE characters SET portrait = '', portrait_mask = -1 WHERE id = ?", (new_id,))
                db.commit()
                remove_portrait_file(ch["portrait"])
            err = save_portrait(new_id, f, crop=crop_from_form(request.form)) if f and f.filename else None
            pm = request.form.get("portrait_mask", "")
            if not err and pm.lstrip("-").isdigit() and portrait_mask_ok(int(pm)) \
                    and db.execute("SELECT portrait FROM characters WHERE id = ?", (new_id,)).fetchone()["portrait"]:
                db.execute("UPDATE characters SET portrait_mask = ? WHERE id = ?", (int(pm), new_id))
                db.commit()
            if err:
                flash("Персонаж сохранён, но портрет не загружен: " + err, "error")
            elif rules_hold:
                flash("Изменения отправлены Мастеру на решение. В листе они появятся, когда он их примет.", "ok")
            elif rules_new:
                flash("Персонаж сохранён. Всё, что не по правилам, ушло Мастеру на решение (в листе помечено «на рассмотрении»).", "ok")
            elif arrived == "draft":
                flash("Персонаж сохранён и перенесён в другую кампанию. Там он черновик: отправьте его Мастеру на согласование.", "ok")
            else:
                flash("Персонаж сохранён.", "ok")
            if is_admin():      # Мастеру предел героев не указ, но о лишнем он узнаёт сразу
                was = (ch["campaign_id"], ch["owner_id"], ch["status"] in hero_limit.HOLDS) if ch else None
                holds = (status if status in CHARACTER_STATUSES else ch["status"] if ch else "alive") in hero_limit.HOLDS
                extra = holds and was != (campaign_id, owner_id, True) and hero_limit.warning(sys.modules[__name__], campaign_id, owner_id)
                if extra:
                    flash(extra, "error")
            return redirect(url_for("character_view", cid=new_id))
    elif ch:
        ch_form = {"name": ch["name"], "campaign_id": ch["campaign_id"], "owner_id": ch["owner_id"],
                   "data": ch["data"], "status": ch["status"]}
        asked = hero_lock.pending(ch["id"], "edit") if lock else None
        if asked is not None:       # прошлая правка ещё у Мастера — продолжаем с неё, а не с нынешнего листа
            ch_form.update(name=asked["name_after"] or ch["name"], data=hero_lock.overlay(ch["data"], asked))
    else:
        default_c = request.args.get("campaign", type=int)
        if not any(c["id"] == default_c for c in campaigns):
            default_c = next((c["id"] for c in campaigns if c["id"] not in heroes_full), campaigns[0]["id"])
        if default_c in heroes_full:         # объясняем до начала, а не после часа за листом
            flash(hero_limit.SHORT, "error")
            return redirect(url_for("my_characters"))
        ch_form = {"name": "", "campaign_id": default_c, "owner_id": current_user()["id"], "data": {},
                   "status": "alive"}
        if not is_admin() and zero_waits(default_c, current_user()["id"]):
            flash("Сначала записки: героя создают после них.", "ok")
            return redirect(url_for("zero_page", cid=default_c))
        draft = my_draft()
        if draft:       # игрок не дошёл до конца в прошлый раз — продолжаем с того же места
            p = draft["payload"]
            ch_form["name"], ch_form["data"] = draft["name"], p["st"]
            if any(c["id"] == draft["campaign_id"] and c["id"] not in heroes_full for c in campaigns):
                ch_form["campaign_id"] = draft["campaign_id"]
            if is_admin():
                if any(u["id"] == _int_or(p.get("owner_id"), 0) for u in users):
                    ch_form["owner_id"] = _int_or(p.get("owner_id"), 0)
                if p.get("status") in CHARACTER_STATUSES:
                    ch_form["status"] = p["status"]
            crop = p.get("crop")
            if not (isinstance(crop, list) and len(crop) == 3 and all(isinstance(v, (int, float)) for v in crop)):
                crop = None
            draft = {"updated_at": draft["updated_at"], "ts": _int_or(p.get("ts"), 0), "mask": _int_or(p.get("mask"), -1),
                     "portrait": bool(p.get("portrait")) and os.path.isfile(draft_portrait_path(current_user()["id"])), "crop": crop}
    ch_form["data"] = proficiencies.migrate(ch_form["data"])
    camp_rules = {c["id"]: {"feats_off": sorted(rules_of(c)["feats_off"]), "start_level": rules_of(c)["start_level"],
                            "start_gold": rules_of(c)["start_gold"], "methods": rules_of(c)["methods"], "pb_total": rules_of(c)["pb_total"],
                            "tce": rules_of(c)["tce"], "variant_feat": rules_of(c)["variant_feat"], "spells_banned": sorted(rules_of(c)["spells_banned"]),
                            "races_banned": sorted(rules_of(c)["races_banned"]), "subs_banned": sorted(rules_of(c)["subs_banned"]),
                            "classes_banned": sorted(rules_of(c)["classes_banned"]),
                            "bgs_banned": sorted(rules_of(c)["bgs_banned"]),
                            "feats_banned": sorted(rules_of(c)["feats_banned"]), "multiclass": rules_of(c)["multiclass"],
                            "hp_mode": rules_of(c)["hp_mode"], "mc_can": can_class_path(ch, rules_of(c))}
                  for c in campaigns}
    return render_template("character_edit.html", ch=ch, form=ch_form, draft=draft, campaigns=campaigns, camp_rules=camp_rules, hb_closed=sorted(rules_of({})["subs_banned"]), heroes_full=heroes_full,
                           rules_warn=rules_warn, rules_check=bool(ch and rulings_mod.applies(ch)),
                           rules_mode=rulings_mod.mode_for(ch["campaign_id"]) if ch and rulings_mod.applies(ch) else "",
                           ruled_secs=sorted({p["sec"] for p in character_problems(ch)} - {p["sec"] for p in problems_of(ch)}) if ch else [],
                           fresh=ch is None and request.method == "GET" and not draft,
                           lock=lock, asked=hero_lock.pending(ch["id"], "edit") if lock else None,
                           zero=zero_constructor(campaigns, current_user()["id"], is_admin()),
                           starter_rules=starting_equipment.RULES, starter_catalog=starting_equipment.CATALOG,
                           users=users, dnd=dnd_data.client_data(), spell_count=len(dnd_data.SPELLS),
                           portrait_mb=PORTRAIT_MAX_BYTES // (1024 * 1024))


def option_name(set_id, x):
    """Название выбранного варианта любого типа набора (вариант, навык, заклинание, оружие)."""
    spec = class_options.OPTIONS.get(set_id) or {}
    t = spec.get("type")
    if t == "opt":
        return class_options.item_view(set_id, x)
    if t == "skill":
        return {"id": x, "name": dnd_data.SKILLS_BY_ID.get(x, {}).get("name", x), "desc": "", "src": ""}
    if t == "spell":
        sp = dnd_data.SPELLS_BY_ID.get(x) or {}
        return {"id": x, "name": sp.get("name", x), "desc": f"{'заговор' if not sp.get('level') else str(sp.get('level')) + ' круг'}, "
                f"{(sp.get('school') or '').lower()}", "src": ""}
    if t == "weapon":
        return {"id": x, "name": inventory.WEAPONS.get(x, {}).get("name", x), "desc": "", "src": ""}
    if t == "ability":
        return {"id": x, "name": next((a["name"] for a in dnd_data.ABILITIES if a["id"] == x), x), "desc": "", "src": ""}
    return {"id": x, "name": x, "desc": "", "src": ""}


def choice_slots_view(calc):
    """Выборы внутри класса для листа: что выбрано и сколько ещё можно выбрать."""
    out = []
    for set_id, slot in (calc.get("slots") or {}).items():
        spec = class_options.OPTIONS.get(set_id)
        if not spec:
            continue
        chosen = (calc.get("chosen") or {}).get(set_id, [])
        if slot["n"] is None and not chosen:
            continue      # необязательные опциональные умения, ничего не выбрано
        missing = 0 if slot["n"] is None or spec.get("optional") else max(0, slot["n"] - len(chosen))
        out.append({"set": set_id, "name": spec["name"], "n": slot["n"], "from": slot["from"],
                    "picked": [option_name(set_id, x) for x in chosen], "missing": missing})
    return out


def class_passport(ch):
    """Паспорт класса. У мультикласса "parts" — паспорт каждого класса, а в самом словаре — общее для героя: все умения,
    общие ячейки, выборы предыстории, расы и черт, счётчики, которые не от класса."""
    calc = ch["calc"]
    if not calc.get("cls"):
        return None
    if not calc.get("classes"):
        return one_passport(ch, calc)
    presets = dnd_data.resource_presets(ch["data"], calc)
    choices, set_of = choice_slots_view(calc), calc.get("set_of") or {}
    parts, taken = [], set()
    for p in multiclass.parts(calc):
        cid_, own = p["cls"]["id"], p.get("fx_own") or {}
        keys = {r[0] for r in dnd_data.class_resources(p)} | {r[0] for r in own.get("res", [])}
        taken |= keys
        parts.append(dict(one_passport(ch, p, own), k=p, id=cid_, choices=[c for c in choices if set_of.get(c["set"]) == cid_],
                          uses=[use_row(*r) for r in presets if r[0] in keys],
                          infusions=[x for x in map(classes_data.infusion_info, ch["data"].get("infusions", [])) if x] if class_links.level(cid_, "", p["level"], "artificer", "Инфузии") else []))
    slots, pact = multiclass.slots(calc)
    fx = calc.get("fx") or {}
    return dict(parts[0], parts=parts, slots=slots, pact=pact, k=calc, id="", slots_note=multiclass.slots_note(calc),
                features=[f for p in parts for f in p["features"]], feature_cards=[f for p in parts for f in p["feature_cards"]],
                choices=[c for c in choices if not set_of.get(c["set"])], spell_notes=fx.get("spell_notes", []),
                uses=[use_row(*r) for r in presets if r[0] not in taken])


def use_row(key, name, n, reset):
    """Счётчик умения для паспорта класса."""
    return {"name": name, "max": n, "reset": "раз в 1к4 долгих отдыха" if key in tracker.WAIT_DICE else RESET_LABELS[reset]}


def one_passport(ch, calc, fx=None):
    """Постоянная информация о классе для листа: умения, растущие числа, использования, ячейки. calc — у мультикласса лист
    глазами одного класса (multiclass.parts), fx — эффекты только его умений."""
    cid_, sid, lvl = calc["cls"]["id"], (calc["subclass"] or {}).get("id"), calc["level"]
    mods = {a["id"]: dnd_data.mod(a["score"]) for a in calc["abilities"]}
    slots, pact = dnd_data.spell_slots(cid_, sid, lvl) if fx is None else ([], None)
    slots = boons.slot9(calc, slots)
    asi = [x for x in classes_data.asi_levels(cid_) if x > lvl]
    replaced = {r for x in calc.get("chosen", {}).get(f"tce_{cid_}", [])
                for r in class_options.OPTIONS[f"tce_{cid_}"]["by_id"][x].get("replaces", [])}
    fx, nums = (calc.get("fx") or {}) if fx is None else fx, briefs.numbers(calc)

    def card(f):
        """Умение с пересказом: числа героя подставлены, правка Мастера учтена (turntables/briefs.py)."""
        c = classes_data.feature_card(cid_, calc["subclass"], f)
        key = briefs.key_class(cid_, sid if c["is_sub"] else None, c["lvl"], c["name"])
        brief = briefs.text(key, nums)
        return dict(c, key=key, brief=brief if brief != c["desc"] else "")
    return {
        "features": [f for f in classes_data.features_up_to(cid_, sid, lvl) if (f[3] or {}).get("key") not in replaced],
        "feature_cards": [card(f) for f in classes_data.features_up_to(cid_, sid, lvl) if (f[3] or {}).get("key") not in replaced],
        "choices": choice_slots_view(calc),
        "traits": [(t, ", ".join(fx.get(k, []))) for k, t in (("senses", "Чувства"), ("move", "Передвижение"),
                   ("resist", "Сопротивление"), ("immune", "Иммунитет"), ("prof", "Владения от класса"))
                   if fx.get(k)],
        "spell_notes": fx.get("spell_notes", []),
        "scaling": classes_data.scaling(cid_, sid, lvl, mods, multiclass.hero_level(calc)),
        "uses": [use_row(*r) for r in dnd_data.resource_presets(ch["data"], calc)],
        "slots": slots, "pact": pact,
        "infusions": [x for x in map(classes_data.infusion_info, ch["data"].get("infusions", [])) if x],
        "next_asi": asi[0] if asi else None,
        "subclass_level": calc["cls"]["subclass_level"], "subclass_label": calc["cls"]["subclass_label"],
    }


def spell_counts(calc, data):
    """Долги выбора заклинаний: сколько заговоров и заклинаний положено по таблицам класса и сколько выбрано
    игроком (без выданных умениями). want_* = None — у класса такого выбора нет. У волшебника want_s — минимум книги."""
    out = {"want_c": None, "have_c": 0, "want_s": None, "have_s": 0, "wizard": False}
    cls = calc["cls"]
    if not cls:
        return out
    lvl, cid_, sid = calc["level"], cls["id"], (calc["subclass"] or {}).get("id")
    # выданные умениями не считаются выбором игрока; заклинания «из книги» (Мастерство заклинателя, фирменные) — считаются
    book = {i for set_id, ids in (data.get("choices") or {}).items() if class_options.OPTIONS.get(set_id, {}).get("book") for i in ids}
    granted = {sp["id"] for sp in calc["spells"] if sp.get("tag")} - book
    mine = [dnd_data.SPELLS_BY_ID[i] for i in dict.fromkeys(data.get("spell_ids", [])) if i in dnd_data.SPELLS_BY_ID and i not in granted]
    out["have_c"] = sum(1 for sp in mine if sp["level"] == 0)
    out["have_s"] = sum(1 for sp in mine if sp["level"] > 0)
    out["wizard"] = cid_ in dnd_data.BOOK_CLASSES
    out["want_c"], out["want_s"] = classes_data.spell_table(cid_, sid, lvl)     # Волшебная рука ловкача — сверх выбора, она дана умением
    return out


def expertise_allowed(cls_id, sub_id, level):
    """Сколько навыков с компетентностью дают умения класса «Компетентность» до этого уровня (плут, бард)."""
    return sum(f[3]["n"] for f in classes_data.features_up_to(cls_id, sub_id, level) if f[3] and f[3].get("kind") == "expertise")


def expertise_of(calc):
    """То же для героя: у мультикласса — сумма по классам."""
    return sum(expertise_allowed(p["cls"]["id"], (p["subclass"] or {}).get("id"), p["level"]) for p in multiclass.parts(calc) if p["cls"])


def infusions_known(level, cid="artificer", sid="", field="known"):
    """Сколько инфузий знает изобретатель; field «items» — в скольких предметах держит разом."""
    has = class_links.level(cid, sid or "", level, "artificer", "Инфузии") >= 2
    return class_numbers.value(cid, sid or "", level, "artificer", "Инфузии", field) if has else 0


OWN_PROBLEM = "Свои числа вместо расчёта: "


def own_nums_problem(calc):
    """Пункт «не по правилам» про свои числа героя: «Свои числа вместо расчёта: Скорость 35 фт., Инициатива +5».
    Названия через запятую — rulings.covered: разрешённый список покрывает его часть."""
    own = {k: o for k, o in (calc.get("own") or {}).items() if o["v"] != o["auto"]}    # совпало с расчётом — не нарушение
    if not own:
        return ""
    return OWN_PROBLEM + ", ".join(f"{dnd_data.OWN_NUMS[k][0]} {o['text']}" for k, o in own.items())


REMOVED_PROBLEM = "Убраны владения и языки: "
EXTRA_SKILLS_PROBLEM = "Навыки без источника (не из выборов класса, расы, предыстории или черт): "


def removed_problem(calc):
    """Пункт «не по правилам» про «Убрать у этого героя»: «Убраны владения и языки: Великаний, Эльфийский»."""
    names = [r["name"] for r in calc["proficiencies"].get("removed_items") or []]
    return REMOVED_PROBLEM + ", ".join(names) if names else ""


def extra_skills_problem(calc):
    """Навык, данный отдельно: не из выборов класса, расы, предыстории или черт (R23)."""
    extra = [dnd_data.SKILLS_BY_ID[k[6:]]["name"] for k, src in calc["proficiencies"]["owned"].items()
             if k.startswith("skill:") and k[6:] in dnd_data.SKILLS_BY_ID and src == ["Дополнительно / прежняя запись"]]
    return EXTRA_SKILLS_PROBLEM + ", ".join(extra) + " — уберите или согласуйте с Мастером" if extra else ""


EXTRA_FEATS_PROBLEM = "Черт выбрано больше положенного: "


def extra_feats_problem(data, campaign_id):
    """Черт у героя больше, чем положено по уровню и правилам кампании."""
    slots = camp_feat_slots(data, campaign_id)
    have, total = len([f for f in data.get("feats", []) if f in dnd_data.FEATS_BY_ID]), slots["total"] - bool(slots["bg"] and not slots["bg_got"])
    return EXTRA_FEATS_PROBLEM + f"{have} из {total} (бесплатные и вместо повышения характеристик на уровнях, которые разрешил Мастер)" \
        if have > total else ""


def feat_req_problems(data, calc):
    """R07: черты, требования которых герой не выполняет."""
    out = []
    for fid in dict.fromkeys(data.get("feats", [])):
        ok_, text = dnd_data.feat_requirement(fid, calc)
        if fid in dnd_data.FEATS_BY_ID and not ok_:
            out.append(f"Черта «{dnd_data.FEATS_BY_ID[fid]['name']}»: не выполнено требование — {text.lower()}")
    return out


def own_allow(db, cid, campaign_id, data):
    """Мастер сам вписал свои числа, убрал владение, дал навык или черту — это его решение: разрешение героя заменяет
    прежнее (решения по вопросам игрока не трогает)."""
    calc = dnd_data.compute(data)
    for head, texts in ((OWN_PROBLEM, [own_nums_problem(calc)]), (REMOVED_PROBLEM, [removed_problem(calc)]),
                        (EXTRA_SKILLS_PROBLEM, [extra_skills_problem(calc)]),
                        (EXTRA_FEATS_PROBLEM, [extra_feats_problem(data, campaign_id)]),
                        ("Черта «%»: не выполнено требование", feat_req_problems(data, calc))):
        db.execute("DELETE FROM rule_allowances WHERE character_id = ? AND ruling_id IS NULL AND text LIKE ?", (cid, head + "%"))
        for text in filter(None, texts):
            db.execute("INSERT OR REPLACE INTO rule_allowances (character_id, campaign_id, text, ruling_id, created_at, created_by, once)"
                       " VALUES (?, ?, ?, NULL, ?, ?, 0)", (cid, campaign_id, text, now(), current_user()["id"]))


def character_problems(ch):
    """Чек готовности персонажа: что не выбрано и что выбрано лишнего. Список {level, text, sec}:
    level — "error" (так играть нельзя) или "warn" (стоит поправить), sec — раздел редактора."""
    calc, data, out = ch["calc"], ch["data"], []

    def bad(text, sec, level="error"):
        out.append({"level": level, "text": text, "sec": sec})
    race, sub, cls = calc["race"], calc["subrace"], calc["cls"]
    lvl = calc["level"]
    if not race:
        bad("Не выбрана раса", "race")
    else:
        if race.get("subraces") and not sub:
            bad(f"Раса «{race['name']}»: не выбрано — {(race.get('subraces_label') or 'подраса').lower()}", "race")
        rule, amounts, picked = dnd_data.race_asi_selection(data, race, sub)
        if rule and sum(1 for x in picked if x) < len(amounts):
            bad(f"Не распределён бонус характеристик расы: {sum(1 for x in picked if x)} из {len(amounts)}", "abilities")
    if not cls:
        bad("Не выбран класс", "class")
    # у мультикласса каждая проверка класса — по каждому классу отдельно: (лист его глазами, его данные, « (следопыт)»)
    each = [(p, multiclass.view(data, p["cls"]["id"]), f" ({p['cls']['name'].lower()})" if calc.get("classes") else "")
            for p in multiclass.parts(calc)] if cls else []
    for p, _, of in each:
        c_ = p["cls"]
        if p["level"] >= c_["subclass_level"] and not p["subclass"]:
            if not c_["subclasses"]:          # свой класс, к которому подклассов не сделали: выбирать нечего, отправке это не мешает
                bad(f"Не выбран подкласс{of} ({c_['subclass_label'].lower()}) — у класса «{c_['name']}» их пока нет, решает Мастер", "class", "warn")
            elif book_rules.class_closed(campaign_rules(ch["campaign_id"]), c_):
                bad(f"Не выбран подкласс{of} ({c_['subclass_label'].lower()}) — в кампании они все выключены, решает Мастер", "class", "warn")
            else:
                bad(f"Не выбран подкласс{of} ({c_['subclass_label'].lower()}) — он нужен с {c_['subclass_level']} уровня", "class")
    for text, sec in book_rules.problems(campaign_rules(ch["campaign_id"]), race, cls, calc["subclass"], sub, calc["background"], data):
        bad(text, sec, "warn")
    for p, _, _of in each[1:]:
        for text, sec in book_rules.problems(campaign_rules(ch["campaign_id"]), None, p["cls"], p["subclass"], None, None, None):
            bad(text, sec, "warn")
    if calc.get("classes") and campaign_rules(ch["campaign_id"])["multiclass"] == multiclass.BOOK:       # Книга игрока, стр. 163
        scores = {a["id"]: a["score"] for a in calc["abilities"]}
        low = [f"{p['cls']['name'].lower()} — {multiclass.need_text(p['cls']['id'], scores)}" for p, _, _of in each
               if multiclass.missing(p["cls"]["id"], scores)]
        if low:
            bad("Мультикласс: не хватает характеристик: " + "; ".join(low), "abilities", "warn")
    if not calc["background"]:
        bad("Не выбрана предыстория", "background")
    if not calc["alignment"]:
        bad("Не выбрано мировоззрение", "alignment", "warn")
    pr = calc["proficiencies"]
    for c in choice_slots_view(calc):
        if any(c["name"] in p_["label"] for p_ in pr["pending"]):
            continue        # тот же выбор уже назван в «Владениях» (инструменты дварфа, навыки)
        if c["missing"]:
            bad(f"{c['name']}: не выбрано {c['missing']} (выбрано {len(c['picked'])} из {c['n']})", "choices")
        elif c["n"] is not None and len(c["picked"]) > c["n"]:
            bad(f"{c['name']}: выбрано лишнее — {len(c['picked'])} вместо {c['n']}", "choices")
    for p_ in pr["pending"]:
        bad(f"{p_['label']}: не выбрано {p_['missing']}", "prof")
    for e in pr["errors"]:
        bad(e, "prof")
    # характеристики
    if (data.get("ability_method") or "standard") not in campaign_rules(ch["campaign_id"])["methods"]:
        bad("Способ распределения характеристик не разрешён Мастером в этой кампании — выберите другой", "abilities", "warn")
    if data.get("ability_method") == "pointbuy":
        spent = sum(dnd_data.POINT_BUY_COST.get(_int_or(data.get("abilities_base", {}).get(a["id"]), 8), 99) for a in dnd_data.ABILITIES)
        budget = campaign_rules(ch["campaign_id"])["pb_total"]
        if spent > budget:
            bad(f"Покупка очков: потрачено {spent} из {budget} — лишнее", "abilities")
        elif spent < budget:
            bad(f"Покупка очков: не потрачено {budget - spent}", "abilities", "warn")
    elif data.get("ability_method", "standard") == "standard":
        vals = sorted(_int_or(data.get("abilities_base", {}).get(a["id"]), 10) for a in dnd_data.ABILITIES)
        if vals != sorted(dnd_data.STANDARD_ARRAY):
            bad("Стандартный набор характеристик не соответствует 15, 14, 13, 12, 10, 8 — выберите другой способ или поправьте значения", "abilities", "warn")
    # характеристика выше предела 20 (у варвара 20 уровня Сила и Телосложение — до 24): «не по правилам», решает Мастер
    top_score = multiclass.num(calc, "barbarian", "Дикий чемпион", "cap") if multiclass.lv(calc, "barbarian", "Дикий чемпион") >= 20 else 20
    caps = {"str": top_score, "con": top_score}
    short = {a["id"]: a["short"] for a in dnd_data.ABILITIES}
    high = [f"{short.get(a['id'], a['id'])} {a['score']}" for a in calc["abilities"] if a["score"] > caps.get(a["id"], 20)]
    if high:
        bad("Характеристики выше предела 20: " + ", ".join(high) + " — уберите или согласуйте с Мастером", "abilities", "warn")
    if cls and level_problem(ch):         # герой игрока не на стартовом уровне кампании (загружен из LSS, уровень сменили)
        bad(level_problem(ch), "level", "warn")         # решают на листе, в блоке над проверкой (#level-start)
    # пройденные уровни (старт не с 1 уровня): повышения характеристик и хиты — тот же долг, что недобранные заклинания
    young = ch.get("approval") != "approved"
    late = passed_levels.open_slots(data) if cls else []
    if late:
        bad(f"Повышение характеристик не выбрано: {passed_levels.where(late, bool(calc.get('classes')))}", "past", "error" if young else "warn")
    dry = passed_levels.no_roll(data) if cls and young and campaign_rules(ch["campaign_id"])["hp_mode"] == "roll" else []
    if dry:
        bad(f"Хиты: не вписано, что выпало за {'уровни' if len(dry) > 1 else 'уровень'} {passed_levels.spans(dry)}", "past")
    own_text = own_nums_problem(calc)        # свои числа вместо расчёта: вписанное Мастером разрешено (own_allow)
    if own_text:
        bad(own_text, "own", "warn")
    gone_text = removed_problem(calc)       # «Убрать у этого героя»: убранное Мастером разрешено (own_allow)
    if gone_text:
        bad(gone_text, "prof", "warn")
    # опциональные правила Tasha выключены Мастером: выбранные опциональные умения и заклинания дополнительных списков
    for p, v, of in each if not campaign_rules(ch["campaign_id"])["tce"] else []:
        tce_set = class_options.OPTIONS.get(f"tce_{p['cls']['id']}") or {}
        picked = [tce_set["by_id"][x]["name"] for x in (calc.get("chosen") or {}).get(f"tce_{p['cls']['id']}", []) if x in tce_set.get("by_id", {})]
        if picked:
            bad("Опциональные умения Tasha выключены в кампании: " + ", ".join(f"«{n}»" for n in picked), "choices", "warn")
        sc_ = spell_class_id(p)
        extra = set(p.get("expanded") or [])
        own = [dnd_data.SPELLS_BY_ID[i] for i in dict.fromkeys(list(v.get("spell_ids") or []) + list(v.get("prepared_ids") or []))
               if i in dnd_data.SPELLS_BY_ID and i not in extra]
        off = [sp["name"] for sp in own if dnd_data.tce_spell(sp, sc_)]
        if off:
            bad("Заклинания из дополнительных списков Tasha выключены в кампании: " + ", ".join(off), "spells", "warn")
    # запреты кампании: выбранные игроком заклинания выключенных книг и выключенные по одному (выданные умениями — в листе)
    banned = campaign_spells_banned(ch)
    off = [dnd_data.SPELLS_BY_ID[i]["name"] for i in spell_rules.own_spell_ids(data) if i in banned and i in dnd_data.SPELLS_BY_ID]
    if off:
        bad("Не по правилам кампании — заклинания запрещены Мастером: " + ", ".join(off), "spells", "warn")
    # заклинания не из списка класса: известные и в книге, взятые через «Все заклинания» («Кодировка мыслей» нет
    # ни в одном списке), — «не по правилам», решает Мастер. Своё: список класса и открытые умениями списки, расширенный
    # список подкласса, выданное расой, чертой и умениями (выборы «из книги» волшебника — не выдача)
    book = {i for set_id, ids in (data.get("choices") or {}).items() if class_options.OPTIONS.get(set_id, {}).get("book") for i in ids}
    for p, v, of in each or [(calc, data, "")]:
        sc_ = spell_class_id(p)
        given = ({sp["id"] for sp in calc["spells"] if sp.get("tag")} - book) | set(p.get("expanded") or [])
        lists = set(p.get("spell_lists") or []) | ({sc_} if sc_ else set())
        off = [sp["name"] for sp in (dnd_data.SPELLS_BY_ID.get(i) for i in dict.fromkeys(v.get("spell_ids") or []))
               if sp and sp["id"] not in given and not lists & set(sp["classes"])]
        if off:
            bad(f"Заклинания не из списка класса{of}: " + ", ".join(off) + " — уберите или согласуйте с Мастером", "spells", "warn")
    # заклинания: заговоры и известные заклинания по таблицам класса (долги выбора — раздел 9)
    for p, v, of in each:
        cid_, lvl_ = p["cls"]["id"], p["level"]
        cnt = spell_counts(p, v)
        for label, have, want in ((f"Заговоры{of}", cnt["have_c"], cnt["want_c"]),
                                  (("Известные заклинания" if cid_ not in dnd_data.BOOK_CLASSES else "Заклинания в книге") + of, cnt["have_s"], cnt["want_s"])):
            if want is None or (not want and not have):
                continue
            if have < want:
                bad(f"{label}: выбрано {have} из {want}", "spells")
            elif have > want and not (cnt["wizard"] and not label.startswith("Заговоры")):   # в книгу волшебника — сверх минимума можно
                bad(f"{label}: выбрано лишнее — {have} вместо {want}", "spells")
        # R24: подготовленные на день — по формуле класса; «всегда подготовленные» в счёт не входят
        prep = p.get("prep")
        if prep:
            pool = {sp["id"] for sp in dnd_data.prepare_pool(v, p)}       # уже подготовленное не отнимаем — о выключенных списках скажет чек выше
            lim, have = prep["limit"] or 0, prep["have"]
            if have > lim:
                bad(f"Подготовленные заклинания{of}: лишнее — {have} вместо {lim}" if lim else
                    f"Подготовленные заклинания{of}: на этом уровне класс ещё не готовит заклинания", "spells")
            elif pool and not have:
                bad(f"Подготовленные заклинания{of}: не выбраны (можно {lim}) — нажмите «Подготовить» на листе героя", "spells")
            elif have < min(lim, len(pool)):
                bad(f"Подготовленные заклинания{of}: выбрано {have} из {lim}", "spells", "warn")
            off = [dnd_data.SPELLS_BY_ID[i]["name"] for i in prep["ids"] if i not in pool]
            if off:
                bad(f"Подготовлены заклинания не из списка класса или выше доступного круга{of}: " + ", ".join(off)
                    + " — уберите или согласуйте с Мастером", "spells", "warn")
        # инфузии изобретателя и компетентность плута и барда — тоже долги, если недобраны при повышении
        inf_lv = class_links.level(cid_, (calc["subclass"] or {}).get("id") or "", lvl_, "artificer", "Инфузии")
        if inf_lv >= 2:
            have_i, want_i = len(data.get("infusions", [])), infusions_known(lvl_, cid_, (calc["subclass"] or {}).get("id"))
            if have_i < want_i:
                bad(f"Инфузии: выбрано {have_i} из {want_i}", "class")
            elif have_i > want_i:
                bad(f"Инфузии: выбрано лишнее — {have_i} вместо {want_i}", "class")
            if "replicate_item" in data.get("infusions", []):
                bad("«Копия магического предмета»: не выбран предмет — выберите копию конкретного предмета", "class", "warn")
            late = [i["name"] for i in map(classes_data.infusion_info, data.get("infusions", [])) if i and i["level"] > inf_lv]
            if late:
                bad("Инфузии не по уровню: " + ", ".join(late), "class")
    if cls:
        # R23: навык без источника (не из выборов класса, расы, предыстории, черт) — «не по правилам»
        extra_text = extra_skills_problem(calc)
        if extra_text:
            bad(extra_text, "skills", "warn")
        want_e, have_e = expertise_of(calc), list(dict.fromkeys(data.get("expertise", [])))
        if want_e or have_e:
            prof_ids = {s["id"] for s in calc["skills"] if s["prof"]}
            off = [dnd_data.SKILLS_BY_ID[x]["name"] for x in have_e if x in dnd_data.SKILLS_BY_ID and x not in prof_ids]
            if off:
                bad("Компетентность без владения навыком: " + ", ".join(off), "skills")
            tools_ok = {t["id"] for t in calc.get("tool_expertise") or []}
            off = [dnd_data.TOOL_EXPERTISE[x][1] for x in have_e if x in dnd_data.TOOL_EXPERTISE and x not in tools_ok]
            if off:
                bad("Компетентность в инструментах есть только у плута, который ими владеет: " + ", ".join(off), "skills")
            if len(have_e) < want_e:
                bad(f"Компетентность: выбрано {len(have_e)} из {want_e}", "skills")
            elif len(have_e) > want_e:
                bad(f"Компетентность: выбрано лишнее — {len(have_e)} вместо {want_e}", "skills")
    # черты: бесплатные (1 уровень, вариант человека) нужно выбрать; больше положенного — нельзя
    slots = camp_feat_slots(data, ch["campaign_id"])
    have_f = len([f for f in data.get("feats", []) if f in dnd_data.FEATS_BY_ID]) - bool(slots["bg_got"]) \
        - len(passed_levels.level_feats(data))      # черта предыстории и взятые вместо повышения характеристик — отдельно
    if slots["bg"] and not slots["bg_got"]:
        bad("Черта от предыстории не выбрана: " + " или ".join(f"«{dnd_data.FEATS_BY_ID[f]['name']}»" for f in slots["bg"]), "feats",
            "warn" if ch.get("approval") == "approved" else "error")
    if have_f < slots["free"]:
        # у уже согласованных героев пропущенная бесплатная черта — лишь предупреждение, чтобы не краснеть без причины
        bad(f"Черты: выбрано {have_f} из {slots['free']} бесплатных"
            + (" (на 1 уровне и от варианта человека)" if slots["free1"] and slots["variant"] else " (бесплатная черта 1 уровня)" if slots["free1"] else " (черта варианта человека)"),
            "feats", "warn" if ch.get("approval") == "approved" else "error")
    elif extra_feats_problem(data, ch["campaign_id"]):       # черту сверх положенного, поставленную Мастером, он уже разрешил (own_allow)
        bad(extra_feats_problem(data, ch["campaign_id"]), "feats", "warn")
    for set_id in ("mi_cantrip", "mi_spell", "rc_ritual"):      # R21: заклинания черты — одного выбранного класса
        spec = class_options.OPTIONS[set_id]
        picked_cls = (data.get("choices") or {}).get(spec["class_from"], [])[:1]
        wrong = [dnd_data.SPELLS_BY_ID[i]["name"] for i in (calc.get("chosen") or {}).get(set_id, [])
                 if picked_cls and i in dnd_data.SPELLS_BY_ID and picked_cls[0] not in dnd_data.SPELLS_BY_ID[i]["classes"]]
        if wrong:
            bad(f"{spec['name']}: не из списка выбранного класса — " + ", ".join(wrong), "choices")
    for text in feat_req_problems(data, calc):     # поставленную Мастером он уже разрешил (own_allow)
        bad(text, "feats", "warn")
    if not ch.get("owner_id"):
        bad("У персонажа нет игрока-владельца", "top", "warn")
    return out


def _int_or(v, default):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


_PROBLEM_CACHE = {}


def problems_of(ch):
    """character_problems с памятью: пересчитывается только после правки персонажа. Разрешённое Мастером (хоумрулы,
    раздел 8) убрано, то, что ждёт его решения, — с пометкой «на рассмотрении» (turntables/rulings.py)."""
    key = (ch["id"], ch["updated_at"], ch["name"], ch["owner_id"])
    hit = _PROBLEM_CACHE.get(key)
    if hit is None:
        if len(_PROBLEM_CACHE) > 2000:
            _PROBLEM_CACHE.clear()
        hit = _PROBLEM_CACHE[key] = character_problems(ch)
    return rulings_mod.visible(ch, hit)


def nav_problems():
    """{id героя: [ошибки]} для подсветки вкладки: у игрока — его живые герои, у Мастера — все живые герои текущих кампаний.
    Считается один раз за запрос; в самих плашках — только тяжёлые проблемы (error)."""
    if hasattr(g, "_nav_problems"):
        return g._nav_problems
    out = {}
    user = current_user()
    if user:
        where = "c.status = 'alive' AND c.campaign_id IN (SELECT id FROM campaigns WHERE status = 'current')"
        params = ()
        if not is_admin():
            where += " AND c.owner_id = ?"
            params = (user["id"],)
        for ch in load_characters(where, params):
            errs = [x for x in problems_of(ch) if x["level"] == "error"]
            if ch["approval"] == "pending" and is_admin():
                errs = [{"level": "error", "text": "Ждёт вашего согласования", "sec": "top"}] + errs
            elif ch["approval"] == "rework" and not is_admin():
                errs = [{"level": "error", "text": "Мастер вернул на переделку" + (f": {ch['approval_note']}" if ch["approval_note"] else ""), "sec": "top"}] + errs
            elif ch["approval"] == "draft" and not is_admin():
                errs = [{"level": "error", "text": "Не отправлен Мастеру на согласование", "sec": "top"}] + errs
            if errs:
                out[ch["id"]] = errs
    g._nav_problems = out
    return out


app.jinja_env.globals["nav_problems"] = nav_problems


@app.route("/character/<int:cid>")
@login_required
def character_view(cid):
    ch = get_character(cid)
    camp = get_campaign(ch["campaign_id"])
    if not sees_all(ch):       # чужой герой: только то, что видно глазами персонажа
        return render_template("character_public.html", ch=ch, campaign=camp)
    inv = inventory_view(ch, can_edit(ch))
    chk = check_payload(ch, campaign=camp) if ch["calc"]["abilities"] else None
    return render_template("character_view.html", ch=ch, campaign=camp, revision=None,
                           ex=explain.char(ch, inv, chk), gains=levelup_view.gains(get_db(), ch),      # «Новое с N-го уровня»
                           backstory_html=render_content(ch["data"].get("backstory", "")),
                           portrait_mb=PORTRAIT_MAX_BYTES // (1024 * 1024),
                           **conds_for(ch["campaign_id"]),
                           passport=class_passport(ch), inv=inv, chk=chk, problems=problems_of(ch),
                           spell_ways=spell_ways(ch), spell_bans=spell_ban_notes(ch), companions=companions.for_hero(ch["calc"], ch["data"]),
                           feat_numbers=dnd_data.feat_numbers(ch["calc"]),
                           prep_open=bool(load_char_state(ch["id"])["prep_open"]) if any(p.get("prep") for p in multiclass.parts(ch["calc"])) else False,
                           eq=inventory.EQUIPMENT, item_kinds=inventory.KINDS, damage_types=inventory.DAMAGE_TYPES,
                           item_props=inventory.PROPS, item_actions=inventory.ACTIONS, ability_choices=inventory.ABILITY_CHOICES)


@app.route("/character/<int:cid>/companion/<ref>")
@app.route("/character/<int:cid>/companion/<ref>/<key>")
@login_required
def character_companion(cid, ref, key=""):
    """Статблок существа из бестиария для листа героя: форма фамильяра, зверь-спутник, призванное существо.
    Открывается только тем, кто видит лист целиком, и только для существ, положенных этому герою."""
    ch = get_character(cid)
    mine = [x for x in companions.for_hero(ch["calc"], ch["data"]) if any(f["ref"] == ref for f in x["forms"]) or ref == "own" and x["sb"] and x["key"] == key] if sees_all(ch) else []
    if not mine:
        abort(404)
    if ref == "own":          # статблок посчитан по листу: стальной защитник, дух дикого огня
        return render_template("_statblock.html", sb=mine[0]["sb"], frag=True)
    plus = next((x.get("plus") for x in mine if x["key"] == key), None)          # зверь следопыта и верховой грифон сильнее обычных
    sb = bestiary.statblock(companions.boosted(ref, plus) if plus else bestiary.SRD_BY_ID[ref])
    return render_template("_statblock.html", sb=dict(sb, ref=None), frag=True)


def companion_sheet(ex, ref=""):
    """Адрес статблока спутника с числами его хозяина: ex — extra участника боя, ref — существо бестиария. None — обычный враг."""
    owner = str(ex.get("owner") or "")
    if not (ex.get("sb") and ex.get("comp") and owner.startswith("pc:")):
        return None
    return url_for("character_companion", cid=int(owner[3:]), ref=(ref or "").removeprefix("srd:") or "own", key=ex["comp"])


def companion_heroes(ref):
    """Свои герои игрока, которым положено существо бестиария «srd:…»: форма фамильяра, зверь-спутник, гончая, нежить
    «Восставшего трупа», дух заклинания призыва (turntables/companions.py). Чужим игрокам и по другим существам — пусто."""
    if not ref.startswith("srd:"):
        return []
    out = []
    for ch in load_characters("c.owner_id = ?", (current_user()["id"],)):
        item = companions.bestiary_item(ch["calc"], ch["data"], ref[4:])
        if item:
            out.append({"id": ch["id"], "name": ch["name"], "what": item["title"], "source": item["source"]})
    return out


@app.route("/character/<int:cid>/print")
@login_required
def character_print(cid):
    """Лист героя для печати и PDF; стиль, портрет, рамку и плотность выбирают на самой странице (templates/character_print.html, static/print)."""
    ch = get_character(cid)
    if not sees_all(ch):
        abort(403)
    camp = get_campaign(ch["campaign_id"]) if ch["campaign_id"] else None
    st = load_char_state(ch["id"])
    d = datetime.now()
    # кольцо и плащ защиты: в расчёте героя их нет (они в «Проверках» листа), а на бумаге нужны те же числа, что на листе.
    # Временное — «Замедление», аура союзника рядом, травмы — на бумагу не идёт
    worn = sum(v for _, v in inventory.save_bonuses(load_items(ch["id"])))
    saves = [{**s, "bonus": dnd_data.fmt_mod(s["bonus_n"] + worn)} for s in ch["calc"]["saves"]]
    return render_template("character_print.html", ch=ch, campaign=camp, inv=inventory_view(ch, False), passport=class_passport(ch), saves=saves,
                           skills=lss_skills.section(ch), can_edit=can_edit(ch), skipped=print_edit_mod.skipped(ch), ac=character_ac(ch, st), tv=tracker_view(ch),
                           backstory_html=render_content(ch["data"].get("backstory", "")),
                           today=f"{d.day} {MONTHS_FULL[d.month - 1]} {d.year}")


@app.route("/character/<int:cid>/prepare", methods=["GET", "POST"])
@login_required
def character_prepare(cid):
    """Подготовка заклинаний на день (R24). Волшебник готовит из своей книги, жрец, друид, паладин и изобретатель —
    из всего списка класса; число — по формуле класса, «всегда подготовленные» в счёт не входят. Список меняют после
    долгого отдыха (пока не потрачена ни одна ячейка); свободные места можно заполнять в любое время. Мастер может
    менять всегда и может открыть смену игроку."""
    ch = get_character(cid)
    if not can_edit(ch):
        abort(403)
    whole, calc, data = ch["data"], ch["calc"], ch["data"]
    tabs = multiclass.parts(calc) if calc.get("classes") else []       # мультикласс: вкладка на класс, готовят каждому отдельно
    if tabs:
        calc = next((p for p in tabs if p["cls"]["id"] == request.values.get("as") and p["prep"]), None) or next((p for p in tabs if p["prep"]), calc)
        data = multiclass.view(whole, calc["cls"]["id"])
    here = url_for("character_prepare", cid=cid, **({"as": calc["cls"]["id"]} if tabs else {}))
    prep = calc.get("prep")
    if not prep:
        abort(404)
    pool = dnd_data.prepare_pool(data, calc, campaign_rules(ch["campaign_id"])["tce"], campaign_spells_banned(ch))
    by_id = {sp["id"]: sp for sp in pool}
    limit, cur = prep["limit"] or 0, list(prep["ids"])
    off = [dnd_data.SPELLS_BY_ID[i] for i in cur if i not in by_id]      # вне списка класса или выше доступного круга
    st = load_char_state(cid)
    spent = bool(st["slots_used"]) or bool(st["pact_used"])
    can_swap_owner = st["prep_open"] == "gm" or bool(st["prep_open"] and not spent)
    if tabs and st.get("prep_left") and calc["cls"]["id"] not in st["prep_left"]:
        can_swap_owner = False               # этому классу список сегодня уже сменили
    can_swap = is_admin() or can_swap_owner
    soft = rulings_mod.applies(ch)        # игрок: больше положенного — не запрет, а вопрос Мастеру
    rules_warn = []
    if request.method == "POST":
        db = get_db()
        if request.form.get("op") == "reopen":
            if not is_admin():
                abort(403)
            snap = Snapshot().char(cid)
            st["prep_open"], st["prep_left"] = "gm", []       # разрешение Мастера действует и после потраченных ячеек
            save_char_state(cid, st)
            if ch["campaign_id"]:
                log_event(ch["campaign_id"], f"{ch['name']}: Мастер разрешил сменить подготовленные заклинания.",
                          kind="track", undo=snap.dump(), private_to=ch["owner_id"])
            if ch["owner_id"] and ch["owner_id"] != current_user()["id"]:
                get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)",
                                 (ch["owner_id"], f"{ch['name']}: Мастер разрешил сменить подготовленные заклинания",
                                  url_for("character_prepare", cid=cid), now()))
            db.commit()
            flash("Игрок может сменить подготовленные заклинания.", "ok")
            return redirect(here)
        allowed = set(by_id) | set(cur)
        picked = [i for i in dict.fromkeys(request.form.getlist("spell")) if i in allowed]
        removed = [i for i in cur if i not in picked]
        added = [i for i in picked if i not in cur]
        errors = []
        if len(picked) > limit and (added or not removed) and not (soft and added):     # добавить сверх — вопрос Мастеру
            errors.append(f"Можно подготовить не больше {limit}: выбрано {len(picked)}.")
        if removed and not can_swap:
            errors.append("Сменить подготовленные заклинания можно после долгого отдыха, пока не потрачена ни одна ячейка. "
                          "Сейчас можно только заполнить свободные места или попросить Мастера открыть смену.")
        if errors:
            for e in errors:
                flash(e, "error")
        elif added or removed:
            name = lambda i: dnd_data.SPELLS_BY_ID[i]["name"]      # noqa: E731
            # «всегда подготовленные», попавшие в список раньше, не теряются: они не входят в счёт и здесь не показаны
            new = dict(data, prepared_ids=picked + [i for i in data.get("prepared_ids", []) if i not in cur and i not in picked])
            new = clean_character_data(multiclass.merge_view(dict(whole), new, calc["cls"]["id"]) if tabs else new)
            of = f", {calc['cls']['name'].lower()}" if tabs else ""
            rules_new = rulings_mod.new_problems(ch, new) if soft else []
            if rules_new and not request.form.get("rules_ack"):
                rules_warn = rules_new          # сначала — игроку: «Исправить» или «Отправить Мастеру»
            elif rules_new and rulings_mod.mode_for(ch["campaign_id"]) == "b":
                rulings_mod.submit(ch, rules_new, "prepare", "Подготовка заклинаний" + of, "b", whole, new)
                db.commit()
                flash("Подготовка отправлена Мастеру на решение. Она применится, когда он её примет.", "ok")
                return redirect(url_for("character_view", cid=cid) + "#rulings")
        if not errors and (added or removed) and not rules_warn:
            snap = Snapshot().data(cid).char(cid)
            blob = json.dumps(new, ensure_ascii=False)
            db.execute("UPDATE characters SET data = ?, updated_at = ?, updated_by = ? WHERE id = ?",
                       (blob, now(), current_user()["id"], cid))
            if not is_admin() and st["prep_open"]:
                # выбор сделан — до следующего долгого отдыха; у мультикласса каждый готовящий класс меняет список сам
                left = [c for c in (st.get("prep_left") or [p["cls"]["id"] for p in tabs if p["prep"]]) if c != calc["cls"]["id"]]
                st["prep_left"], st["prep_open"] = left, bool(left) and st["prep_open"]
                save_char_state(cid, st)
            if ch["campaign_id"]:
                log_event(ch["campaign_id"], f"{ch['name']}: подготовка заклинаний{of} ({len(picked)} из {limit})"
                          + (" — добавлено: " + ", ".join(map(name, added)) if added else "")
                          + ("; убрано: " + ", ".join(map(name, removed)) if removed else "") + ".",
                          kind="track", undo=snap.dump(), private_to=ch["owner_id"])
            if is_admin():
                notify_owner(ch, f"подготовленные заклинания героя «{ch['name']}»", url_for("character_view", cid=cid))
            if rules_new:
                rulings_mod.submit(ch, rules_new, "prepare", "Подготовка заклинаний" + of, "a", whole, new)
            db.commit()
            flash(f"Подготовлено заклинаний: {len(picked)} из {limit}."
                  + (" Что сверх положенного, ушло Мастеру на решение." if rules_new else ""), "ok")
            return redirect(url_for("character_view", cid=cid) + "#spells")
        elif not errors and not rules_warn:
            rest_day_prepared(cid, calc["cls"]["id"] if tabs else None)           # «Что дал отдых»: оставили вчерашний список
            if ch["campaign_id"]:
                bump(ch["campaign_id"])
            db.commit()
            flash("Список подготовленных не изменился.", "ok")
            return redirect(url_for("character_view", cid=cid) + "#spells")
    chosen = set(request.form.getlist("spell")) if request.method == "POST" else set(cur)
    return render_template("prepare.html", ch=dict(ch, calc=calc) if tabs else ch, tabs=tabs, prep=prep, limit=limit, pool=pool, off=off, chosen=chosen, cur=set(cur),
                           rules_warn=rules_warn, soft=soft, rules_mode=rulings_mod.mode_for(ch["campaign_id"]) if soft else "",
                           can_swap=can_swap, can_swap_owner=can_swap_owner, prep_open=st["prep_open"], spent=spent,
                           fixed=[sp for sp in calc["spells"] if sp["mode"] == "always"],
                           rituals=[sp for sp in pool if sp.get("ritual")] if prep["book"] else [],
                           level=calc["level"], mod=next(a["mod"] for a in calc["abilities"] if a["name"] == prep["ability"]))


@app.route("/character/<int:cid>/delete", methods=["POST"])
@admin_required
def character_delete(cid):
    ch = get_character(cid)
    db = get_db()
    db.execute("DELETE FROM characters WHERE id = ?", (cid,))
    db.commit()
    remove_portrait_file(ch["portrait"])
    flash(f"Персонаж «{ch['name']}» удалён.", "ok")
    return redirect(url_for("my_characters"))    # назад на вкладку «Персонажи», откуда героя и открывали


@app.route("/character/<int:cid>/history")
@admin_required
def character_history(cid):
    ch = get_character(cid)
    revs = get_db().execute(
        "SELECT r.id, r.name, r.edited_at, r.note, length(r.data) AS size, u.username FROM character_revisions r"
        " LEFT JOIN users u ON u.id = r.edited_by WHERE r.character_id = ? ORDER BY r.id DESC",
        (cid,)).fetchall()
    return render_template("character_history.html", ch=ch, revs=revs, limit=CHARACTER_REVISION_LIMIT)


@app.route("/character/revision/<int:rid>", methods=["GET", "POST"])
@admin_required
def character_revision(rid):
    db = get_db()
    r = db.execute(
        "SELECT r.*, u.username AS editor, o.username AS owner, r.edited_at AS updated_at"
        " FROM character_revisions r LEFT JOIN users u ON u.id = r.edited_by"
        " LEFT JOIN users o ON o.id = r.owner_id WHERE r.id = ?", (rid,)).fetchone()
    if r is None:
        abort(404)
    current = get_character(r["character_id"])
    if request.method == "POST":  # откат к этой версии: набранный опыт и «О каких реакциях спрашивать» — нынешние
        try:
            old = json.loads(r["data"] or "{}")
        except ValueError:
            old = None
        blob = r["data"]
        if isinstance(old, dict):
            sheet_extras(current["data"], old)
            blob = json.dumps(old, ensure_ascii=False)
        db.execute("UPDATE characters SET name = ?, data = ?, updated_at = ?, updated_by = ? WHERE id = ?",
                   (r["name"], blob, now(), current_user()["id"], current["id"]))
        add_character_revision(db, current["id"], r["name"], current["campaign_id"], current["owner_id"],
                               blob, note=f"Откат к версии от {r['edited_at']}")
        notify_owner(current, f"{r['name']}: лист возвращён к версии от {r['edited_at']}",
                     url_for("character_view", cid=current["id"]))
        db.commit()
        flash(f"Персонаж восстановлен из версии от {r['edited_at']}.", "ok")
        return redirect(url_for("character_view", cid=current["id"]))
    ch = character_info(r)
    ch.update(id=r["character_id"], portrait=current["portrait"], status=current["status"],
              status_name=current["status_name"])
    camp = get_db().execute("SELECT * FROM campaigns WHERE id = ?", (r["campaign_id"],)).fetchone()
    return render_template("character_view.html", ch=ch, campaign=camp, revision=r,
                           backstory_html=render_content(ch["data"].get("backstory", "")))


# --------------------------------------------------------------------------
# Живая игра: сессии, лог, отмена, права
# --------------------------------------------------------------------------
def bump(cid):
    """Сообщает открытым страницам, что в кампании что-то изменилось (для живых обновлений)."""
    get_db().execute("UPDATE campaigns SET live_version = live_version + 1 WHERE id = ?", (cid,))
    try:
        g.setdefault("push_cids", set()).add(cid)       # после ответа проверим, не сменился ли ход (push «Ваш ход!»)
    except RuntimeError:
        pass



# --------------------------------------------------------------------------
# Игровой календарь: дата и время в мире кампании (turntables/world_calendar.py)
# --------------------------------------------------------------------------
def cal_cfg(cid=None):
    """Календарь кампании cid (turntables/calendars.py); без кампании или без своего календаря — основной."""
    cache = g.setdefault("cal_cfgs", {})
    if cid not in cache:
        db = get_db()
        row = db.execute("SELECT k.id, k.data FROM campaigns c JOIN calendars k ON k.id = c.calendar_id WHERE c.id = ?",
                         (cid,)).fetchone() if cid else None
        row = row or db.execute("SELECT id, data FROM calendars ORDER BY is_default DESC, id LIMIT 1").fetchone()
        cfg = wcal.load(row["data"] if row else None)
        cfg["id"] = row["id"] if row else None
        cache[cid] = cfg
    return cache[cid]


def world_clock(c):
    """Что показать о времени в мире: дата, время, время суток, сезон (или None, если Мастер ещё не задал)."""
    wt = c["world_time"] if "world_time" in c.keys() else None
    if wt is None:
        return None
    cfg = cal_cfg(c["id"])
    s = wcal.split(wt, cfg)
    # солнце днём (6:00–18:00) и луна ночью идут по дуге слева направо — для «неба» на странице календаря
    mins = s["hour"] * 60 + s["minute"]
    sun = 360 <= mins <= 1080
    k = (mins - 360) / 720 if sun else ((mins + 360) % 1440) / 720
    ang = math.pi * (1 - k)
    arc = {"sun": sun, "x": round(100 + 90 * math.cos(ang), 1), "y": round(100 - 90 * math.sin(ang), 1)}
    return dict(s, t=wt, arc=arc, date=wcal.date_text(wt, cfg), date_short=wcal.date_text(wt, cfg, year=False), time=wcal.time_text(wt),
                url=url_for("calendar_page", cid=c["id"]))


app.jinja_env.globals["world_clock"] = world_clock


def hero_day(key):
    """Сегодняшний день в мире кампании героя — для надписи на камне в сцене гибели (static/fx-scenes.js); '' — календарь не задан.
    key — ключ карточки из fx_attrs: pc-N — герой, cb-N — строка боя (на телевизоре — с приставкой tv-)."""
    m = re.fullmatch(r"(?:tv-)?(pc|cb)-(\d+)", str(key or ""))
    sql = {"pc": "SELECT c.id, c.world_time FROM campaigns c JOIN characters h ON h.campaign_id = c.id WHERE h.id = ?",
           "cb": "SELECT c.id, c.world_time FROM campaigns c JOIN combats b ON b.campaign_id = c.id JOIN combatants t ON t.combat_id = b.id WHERE t.id = ?"}
    row = get_db().execute(sql[m.group(1)], (int(m.group(2)),)).fetchone() if m else None
    return wcal.date_text(row["world_time"], cal_cfg(row["id"])) if row and row["world_time"] is not None else ""


app.jinja_env.globals["hero_day"] = hero_day
CLOCK_STEPS = [(10, "+10 мин"), (60, "+1 ч"), (8 * 60, "+8 ч"), (24 * 60, "+1 день"), (7 * 24 * 60, "+7 дней")]
app.jinja_env.globals["clock_steps"] = CLOCK_STEPS


@app.route("/campaign/<int:cid>/time", methods=["POST"])
@admin_required
def world_time_set(cid):
    c = get_campaign(cid)
    db = get_db()
    cfg = cal_cfg(cid)
    action = request.form.get("action")
    wt = c["world_time"]
    if action == "add" and wt is not None:
        step = request.form.get("minutes", type=int) or 0
        if -366 * 24 * 60 <= step <= 366 * 24 * 60:
            wt = max(0, wt + step)
    elif action == "set":
        try:
            era = request.form.get("era", type=int)          # год вписан внутри эпохи; без эпохи — в последней (идущей)
            year = wcal.era_start(cfg, len(cfg["eras"]) - 1 if era is None else era) + (request.form.get("year", type=int) or 1) - 1
            wt = wcal.join(cfg, year, request.form.get("month", type=int) or 0,
                           request.form.get("day", type=int) or 1, *[int(x) for x in (request.form.get("time") or "12:00").split(":")[:2]])
        except (TypeError, ValueError):
            flash("Не получилось разобрать дату.", "error")
            return redirect(safe_next(request.form.get("next")) if request.form.get("next") else url_for("calendar_page", cid=cid))
    elif action == "clear":
        wt = None
    old_wt = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
    db.execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (wt, cid))
    world_time_moved(cid, old_wt, wt)        # свет догорает, на рассвете — заряды предметов
    if action in ("set", "add") and wt is not None:
        log_event(cid, f"🕯 Время в мире: {wcal.date_text(wt, cfg)}, {wcal.time_text(wt)}", kind="note")
    bump(cid)
    db.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return {"ok": True}
    return redirect(safe_next(request.form.get("next")) if request.form.get("next") else url_for("calendar_page", cid=cid))


@app.route("/campaign/<int:cid>/calendar")
@login_required
def calendar_page(cid):
    c = my_campaign(cid)
    cfg = cal_cfg(cid)
    admin = is_admin()
    clock = world_clock(c)
    today = clock["absday"] if clock else None
    base = wcal.split(clock["t"], cfg) if clock else {"year": 1, "month": 0}
    ey = request.args.get("ey", type=int)            # «Перейти к месяцу»: год внутри выбранной эпохи
    if ey:
        last_era = len(cfg["eras"]) - 1
        era = request.args.get("era", type=int)
        era = last_era if era is None else max(0, min(last_era, era))
        if era < last_era:                            # прошедшая эпоха кончается: год не перескакивает в следующую
            ey = min(ey, cfg["eras"][era]["years"])
        year = wcal.era_start(cfg, era) + max(1, min(99999, ey)) - 1
    else:
        year = max(1, request.args.get("y", type=int) or base["year"])
    month = request.args.get("m", type=int)
    month = base["month"] if month is None else max(0, min(len(cfg["months"]) - 1, month))
    first = wcal.absday_of(cfg, year, month, 1)
    last = first + cfg["months"][month]["days"] - 1
    db = get_db()
    ev_sql = "SELECT * FROM calendar_events WHERE campaign_id = ? AND day BETWEEN ? AND ?" + ("" if admin else " AND gm_only = 0")
    events = {}
    for e in db.execute(ev_sql + " ORDER BY day, id", (cid, first, last)):
        events.setdefault(e["day"], []).append(e)
    sessions = db.execute("SELECT * FROM sessions WHERE campaign_id = ? ORDER BY number, id", (cid,)).fetchall()
    marks = {}
    timeline = []
    prev_end = None
    for s in sessions:
        if s["world_start"] is not None:
            marks.setdefault(s["world_start"] // wcal.DAY, []).append(s)
        if s["world_start"] is None and s["world_end"] is None:
            continue
        item = {"s": s, "start": s["world_start"], "end": s["world_end"],
                "start_text": wcal.date_text(s["world_start"], cfg) + ", " + wcal.time_text(s["world_start"]) if s["world_start"] is not None else "",
                "end_text": wcal.date_text(s["world_end"], cfg) + ", " + wcal.time_text(s["world_end"]) if s["world_end"] is not None else "",
                "inside": wcal.span_text(s["world_end"] - s["world_start"], cfg) if s["world_start"] is not None and s["world_end"] is not None else "",
                "gap": wcal.passed(wcal.span_text(s["world_start"] - prev_end, cfg)) if prev_end is not None and s["world_start"] is not None and s["world_start"] > prev_end else ""}
        timeline.append(item)
        prev_end = s["world_end"] if s["world_end"] is not None else prev_end
    ym = [(year if month else year - 1, month - 1 if month else len(cfg["months"]) - 1),
          (year if month < len(cfg["months"]) - 1 else year + 1, month + 1 if month < len(cfg["months"]) - 1 else 0)]
    return render_template("calendar.html", c=c, cfg=cfg, clock=clock, year=year, month=month, mon=cfg["months"][month],
                           grid=wcal.month_grid(cfg, year, month), today=today, events=events, marks=marks, timeline=timeline,
                           prev=ym[0], next=ym[1], seasons=wcal.season_map(cfg), ylabel=lambda y: wcal.year_label(cfg, y),
                           year_len=wcal.year_days(cfg), campaigns=all_campaigns(), view_era=wcal.era_of(cfg, year))


@app.route("/campaign/<int:cid>/calendar/event", methods=["POST"])
@admin_required
def calendar_event(cid):
    get_campaign(cid)
    db = get_db()
    back = safe_next(request.form.get("next")) if request.form.get("next") else url_for("calendar_page", cid=cid)
    if request.form.get("action") == "delete":
        db.execute("DELETE FROM calendar_events WHERE id = ? AND campaign_id = ?", (request.form.get("id", type=int), cid))
    else:
        title = (request.form.get("title") or "").strip()[:100]
        day = request.form.get("day", type=int)
        if not title or day is None or day < 0:
            flash("Впишите, что за событие.", "error")
            return redirect(back)
        db.execute("INSERT INTO calendar_events (campaign_id, day, title, note, gm_only, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                   (cid, day, title, (request.form.get("note") or "").strip()[:600], 1 if request.form.get("gm_only") else 0, now()))
    bump(cid)
    db.commit()
    return redirect(back)


# --------------------------------------------------------------------------
# Карта кампании: места со ссылками на вики, путь отряда с датами календаря, показ на телевизоре
# --------------------------------------------------------------------------
MAP_KINDS = {"city": ("Город", "u-home"), "village": ("Деревня", "u-leaf"), "castle": ("Крепость", "u-shield"),
             "dungeon": ("Подземелье", "u-skull"), "camp": ("Лагерь", "u-rest-short"), "temple": ("Храм", "u-magic"),
             "port": ("Порт", "u-anchor"), "tower": ("Башня", "u-tower"), "ruins": ("Руины", "u-ruins"),
             "danger": ("Опасность", "u-warning"), "treasure": ("Сокровище", "u-gem"), "poi": ("Место", "u-map")}
app.jinja_env.globals["MAP_KINDS"] = MAP_KINDS


def hidden_combatants(cid):
    """Участники боя, скрытые от игроков (спрятанные фишки на поле). Заменяется модулем поля turntables/vtt.py."""
    return set()


VEILED = "Кто-то"          # так в общих строках назван участник боя, чья фишка спрятана на поле


def veiled(cid, key, hid=None):
    """Не называть ли участника боя игрокам: враг или НПС, чья фишка спрятана на поле. Отряд не прячется, как и в
    action_participants: герои, их спутники и НПС-спутники из списка отряда названы всегда. hid — готовый hidden_combatants."""
    kind, _, ref = (key or "").partition(":")
    if kind not in ("en", "npc") or not ref.isdigit():
        return False
    hid = hidden_combatants(cid) if hid is None else hid
    if not hid:
        return False
    db = get_db()
    if kind == "en":
        row = db.execute("SELECT id, extra FROM combatants WHERE id = ?", (int(ref),)).fetchone()
        return row is not None and row["id"] in hid and '"owner"' not in (row["extra"] or "")
    row = db.execute("SELECT m.id, n.companion, n.listed FROM combatants m JOIN combats b ON b.id = m.combat_id JOIN npcs n ON n.id = m.ref_id"
                     " WHERE b.campaign_id = ? AND m.kind = 'npc' AND m.ref_id = ?", (cid, int(ref))).fetchone()
    return row is not None and row["id"] in hid and not (row["companion"] and row["listed"])


def veiled_name(cid, key, name, hid=None):
    """Имя участника для общих строк лога: спрятанный на поле — «Кто-то», НПС — как его знают игроки, остальные — как есть."""
    if veiled(cid, key, hid):
        return VEILED
    if key.startswith("npc:") and key[4:].isdigit():
        row = get_db().execute("SELECT * FROM npcs WHERE id = ?", (int(key[4:]),)).fetchone()
        return npc_display(row) if row else name
    return name


def veil_note(names):
    """Строка Мастеру: кого в общей записи назвали «Кто-то»."""
    many = len(names) > 1
    return (f"«{VEILED}» здесь — {', '.join(names)}. " + ("Фишки спрятаны" if many else "Фишка спрятана") + " на поле: игрокам "
            + ("имена не показаны." if many else "имя не показано."))


vtt_map_page = vtt_field_edit = vtt_tv_field = vtt_area_done = None      # страницы и правки поля — подставляет turntables/vtt.py
fog_payload = fog_file = fog_drop = None                    # туман на карте мира — подставляет turntables/map_fog.py
world_payload = world_file = world_drop = None           # нарисованная карта: данные, картинка, уборка — подставляет turntables/world_map.py


def campaign_has_map(cid):
    """Есть ли у кампании карта, которую видит пользователь (Мастер — любая, игрок — опубликованная)."""
    return get_db().execute("SELECT 1 FROM campaign_maps WHERE campaign_id = ?" + ("" if is_admin() else " AND published = 1"),
                            (cid,)).fetchone() is not None


app.jinja_env.globals["campaign_has_map"] = campaign_has_map
os.makedirs(MAP_DIR, exist_ok=True)


def get_map(mid):
    m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (mid,)).fetchone()
    if m is None:
        abort(404)
    my_campaign(m["campaign_id"])        # карта чужой кампании постороннему закрыта
    if not (is_admin() or m["published"]):
        abort(404)
    return eyes(m)                       # скрытое название игроку не уходит (turntables/veils.py)


def map_payload(m):
    """Места и путь отряда — для страницы карты и телевизора (скрытое от игроков — только Мастеру)."""
    db = get_db()
    admin = is_admin()
    cfg = cal_cfg(m["campaign_id"])
    places = []
    for r in db.execute("SELECT * FROM map_places WHERE map_id = ? ORDER BY title COLLATE NOCASE", (m["id"],)):
        if r["hidden"] and not admin:
            continue
        art = get_article(r["article"]) if r["article"] else None
        if art is not None and art["is_secret"] and not admin:
            art = None
        kind = r["kind"] if r["kind"] in MAP_KINDS else "poi"
        places.append({"id": r["id"], "x": r["x"], "y": r["y"], "title": r["title"], "kind": kind, "kind_name": MAP_KINDS[kind][0],
                       "icon": MAP_KINDS[kind][1], "note": r["note"], "hidden": bool(r["hidden"]),
                       "article": r["article"] if admin or art else "",          # название тайной статьи — тоже тайна
                       "href": url_for("article", title=art["title"]) if art else "",
                       "excerpt": plain_excerpt(art["content"], 220) if art else ""})
    path = []
    for r in db.execute("SELECT * FROM map_path WHERE map_id = ? ORDER BY id", (m["id"],)):
        path.append({"id": r["id"], "x": r["x"], "y": r["y"], "label": r["label"], "way": json.loads(r["via"] or "[]"),
                     "when": (wcal.date_text(r["world_time"], cfg) + ", " + wcal.time_text(r["world_time"])) if r["world_time"] is not None else "",
                     "short": wcal.date_text(r["world_time"], cfg, year=False) if r["world_time"] is not None else ""})
    # версия — отпечаток всего, что видит зритель: меняется и при перетаскивании, и при правке места (раньше — только при добавлении)
    trip = journey_payload(m)            # маршрут и день пути: Мастеру — всё, игрокам и ТВ — без того, что знает только он (turntables/journey.py)
    data = world_payload(m, {"id": m["id"], "title": eyes(m)["title"], "w": m["w"], "h": m["h"], "published": bool(m["published"]),
                             "places": places, "path": path, **trip,
                             "mpp": travel_scale(m) if admin else None})            # масштаб карты, миль в пикселе (turntables/travel.py)
    data = fog_payload(m, data)          # неизведанное игрокам не уходит: ни картинкой, ни местами
    clock = world_clock(get_campaign(m["campaign_id"]))
    if clock:                            # часы мира в карточке «Где отряд» идут вместе с картой
        data["clock"] = {"sky": clock["part"]["key"], "icon": clock["part"]["icon"], "date": clock["date_short"], "time": clock["time"]}
    data["ver"] = hashlib.md5(json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]
    return data


@app.route("/campaign/<int:cid>/map")
@login_required
def campaign_map(cid):
    c = my_campaign(cid)
    if request.args.get("f", type=int) or request.args.get("tab") == "fields":
        return vtt_map_page(c)             # поле или библиотека полей (turntables/vtt.py)
    admin = is_admin()
    maps = get_db().execute("SELECT * FROM campaign_maps WHERE campaign_id = ? AND kind = 'world'" + ("" if admin else " AND published = 1")
                            + " ORDER BY id", (cid,)).fetchall()
    maps = [eyes(x) for x in maps]
    m = next((x for x in maps if x["id"] == request.args.get("m", type=int)), maps[0] if maps else None)
    titles = [r["title"] for r in get_db().execute("SELECT title FROM articles a WHERE 1=1" + visible_filter() + " ORDER BY title COLLATE NOCASE")] if admin else []
    tv_on = False
    if admin and m is not None:
        scr = tv_screen_row()
        tv_on = scr["page"] == "map" and scr["arg"] == str(m["id"])
    fields_n = get_db().execute("SELECT COUNT(*) FROM campaign_maps WHERE campaign_id = ? AND kind = 'field'"
                                + ("" if admin else " AND published = 1"), (cid,)).fetchone()[0]
    return render_template("campaign_map.html", c=c, maps=maps, m=m, data=map_payload(m) if m else None, titles=titles, tv_on=tv_on,
                           clock=world_clock(c), fields_n=fields_n, veil=veil_of("map", m["id"]) if admin and m else None)


@app.route("/campaign/<int:cid>/map/upload", methods=["POST"])
@admin_required
def map_upload(cid):
    get_campaign(cid)
    f = request.files.get("file")
    if not (f and f.filename):
        f = picked_session_file(request.form, cid, ("image",)) or f     # «Из файлов сессий» (session_prep.py)
    title = (request.form.get("title") or "").strip()[:100] or "Карта"
    data, ext, err = picture_in(f)          # PSD, TIFF и BMP приходят уже картинкой для браузера (turntables/pic_import.py)
    if err:
        flash(err, "error")
        return redirect(url_for("campaign_map", cid=cid))
    if len(data) > 40 * 1024 * 1024:
        flash("Карта больше 40 МБ. Уменьшите картинку.", "error")
        return redirect(url_for("campaign_map", cid=cid))
    from PIL import Image
    import io
    try:
        with Image.open(io.BytesIO(data)) as im:
            w, h = im.size
            im.verify()
    except Exception:
        flash("Не получилось прочитать картинку.", "error")
        return redirect(url_for("campaign_map", cid=cid))
    name = f"{uuid.uuid4().hex}.{'jpg' if ext == 'jpeg' else ext}"
    with open(os.path.join(MAP_DIR, name), "wb") as out:
        out.write(data)
    db = get_db()
    mid = db.execute("INSERT INTO campaign_maps (campaign_id, title, file, w, h, published, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)",
                     (cid, title, name, w, h, now())).lastrowid
    try:
        words = len(labels_add(mid, json.loads(request.form.get("labels") or "[]")))    # названия из SVG — сразу надписями (static/mapimport.js)
    except ValueError:
        words = 0
    db.commit()
    flash("Карта загружена." + (f" Названий из файла стало надписями: {words}." if words else "") + " Пока её видите только вы: отметьте места и включите «Видна игрокам».", "ok")
    return redirect(url_for("campaign_map", cid=cid, m=mid))


@app.route("/map/<int:mid>/file")
@login_required
def map_file(mid):
    m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (mid,)).fetchone()
    if m is None:
        abort(404)
    if is_spectator() and not is_admin():                 # телевизор: только карта, которую показывают
        scr = tv_screen_row()
        if not (scr["page"] == "map" and scr["arg"] == str(mid)) and not (m["published"] and travel_map_shown(m["campaign_id"], mid)):
            abort(403)
    else:
        get_map(mid)
    if not is_admin() and m["kind"] == "field" and vtt.jload(m["settings"]).get("fog", "none") != "none":
        abort(404)                         # под туманом картинку целиком (и миниатюру) игроку и ТВ не отдаём — только открытые плитки (turntables/vtt_tiles.py)
    fogged = fog_file(m) if request.args.get("fog") or not is_admin() else None      # карта мира под туманом: игрокам всегда, Мастеру — на телевизоре
    if fogged:
        resp = send_from_directory(MAP_DIR, fogged, conditional=True)
        resp.headers["Cache-Control"] = "private, max-age=3600"
        return resp
    # экранные копии и миниатюра поля (?v=screen2048 | screen4096 | thumb); нет копии — отдаём оригинал
    derived = json.loads(m["files"] or "{}").get(vtt.FILE_KEYS.get(request.args.get("v"), ""))
    if derived and os.path.isfile(os.path.join(MAP_DIR, derived)):
        resp = send_from_directory(MAP_DIR, derived, conditional=True)
        resp.headers["Cache-Control"] = "private, max-age=86400"
        return resp
    resp = send_from_directory(MAP_DIR, world_file(m), conditional=True)
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp


@app.route("/map/<int:mid>/data")
@login_required
def map_data(mid):
    return map_payload(get_map(mid))


@app.route("/map/<int:mid>/edit", methods=["POST"])
@admin_required
def map_edit(mid):
    m = get_map(mid)
    if m["kind"] == "field":
        return vtt_field_edit(m)           # у поля свои правки: сетка, папка, копия, сброс (turntables/vtt.py)
    db = get_db()
    act = request.form.get("action")
    if act == "rename":
        db.execute("UPDATE campaign_maps SET title = ? WHERE id = ?", ((request.form.get("title") or "").strip()[:100] or m["title"], mid))
        if veil_map_form(m, request.form) and m["published"]:
            log_event(m["campaign_id"], f"🗺 Известно название карты: «{get_map(mid)['title']}»", kind="note")
    elif act == "publish":
        db.execute("UPDATE campaign_maps SET published = ? WHERE id = ?", (1 if request.form.get("on") == "1" else 0, mid))
        if request.form.get("on") == "1":
            log_event(m["campaign_id"], f"🗺 Мастер открыл карту «{map_name(m)}»", kind="note")
    elif act == "delete":
        world_drop(m)
        fog_drop(mid)
        db.execute("DELETE FROM campaign_maps WHERE id = ?", (mid,))
        try:
            os.remove(os.path.join(MAP_DIR, m["file"]))
        except OSError:
            pass
    elif act == "tv":
        tv_screen_set(campaign_id=m["campaign_id"], page="map", arg=str(mid), scroll=0)
    bump(m["campaign_id"])
    db.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return {"ok": True}
    return redirect(url_for("campaign_map", cid=m["campaign_id"], m=None if act == "delete" else mid))


def _frac(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if 0 <= x <= 1 else None


@app.route("/map/<int:mid>/place", methods=["POST"])
@admin_required
def map_place(mid):
    m = get_map(mid)
    db, f = get_db(), request.form
    act = f.get("action")
    if act == "delete":
        db.execute("DELETE FROM map_places WHERE id = ? AND map_id = ?", (f.get("id", type=int), mid))
    elif act == "move":
        x, y = _frac(f.get("x")), _frac(f.get("y"))
        if x is not None and y is not None:
            db.execute("UPDATE map_places SET x = ?, y = ? WHERE id = ? AND map_id = ?", (x, y, f.get("id", type=int), mid))
    else:
        title = (f.get("title") or "").strip()[:100]
        kind = f.get("kind") if f.get("kind") in MAP_KINDS else "poi"
        article = (f.get("article") or "").strip()[:240]
        note = (f.get("note") or "").strip()[:600]
        hidden = 1 if f.get("hidden") else 0
        secret = f["secret"].strip()[:1200] if "secret" in f else None          # тайна места — только для Мастера
        if not title:
            return {"ok": False, "error": "Впишите название места."}, 400
        if act == "edit":
            db.execute("UPDATE map_places SET title = ?, kind = ?, article = ?, note = ?, hidden = ?, secret = COALESCE(?, secret) WHERE id = ? AND map_id = ?",
                       (title, kind, article, note, hidden, secret, f.get("id", type=int), mid))
        else:
            x, y = _frac(f.get("x")), _frac(f.get("y"))
            if x is None or y is None:
                return {"ok": False, "error": "Не удалось определить место на карте."}, 400
            db.execute("INSERT INTO map_places (map_id, x, y, title, kind, article, note, hidden, secret, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (mid, x, y, title, kind, article, note, hidden, secret or "", now()))
    told = faction_place(m, f) if act not in ("delete", "move") else ""          # чьё место: turntables/faction_lands.py
    bump(m["campaign_id"])
    db.commit()
    return {"ok": True, "note": told, "data": map_payload(m)}


@app.route("/map/<int:mid>/path", methods=["POST"])
@admin_required
def map_path(mid):
    m = get_map(mid)
    db, f = get_db(), request.form
    act = f.get("action")
    c = get_campaign(m["campaign_id"])
    if act == "undo":
        last = db.execute("SELECT id FROM map_path WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,)).fetchone()
        if last:
            db.execute("DELETE FROM map_path WHERE id = ?", (last["id"],))
    elif act == "clear":
        db.execute("DELETE FROM map_path WHERE map_id = ?", (mid,))
    else:
        x, y = _frac(f.get("x")), _frac(f.get("y"))
        if x is None or y is None:
            return {"ok": False, "error": "Не удалось определить место на карте."}, 400
        label = (f.get("label") or "").strip()[:100]
        wt, trip, prev = c["world_time"], None, db.execute("SELECT * FROM map_path WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,)).fetchone()
        if f.get("travel") == "1" and wt is not None:        # переход: часы мира идут до прибытия (turntables/travel.py)
            trip = travel_compute(m, c, f, x, y)
            if trip and trip["minutes"]:
                wt += trip["minutes"]
                db.execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (wt, m["campaign_id"]))
                clock_passed(m["campaign_id"], wt - trip["minutes"], wt)     # в пути сроки заклинаний и эффектов короче
                shapes_expire(m["campaign_id"], wt)          # и «Дикий облик» спадает по времени
                items_dawn_passed(m["campaign_id"], wt - trip["minutes"], wt)       # рассвет в пути — заряды предметов
            else:
                trip = None
        db.execute("INSERT INTO map_path (map_id, x, y, label, world_time, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                   (mid, x, y, label, wt, now()))
        travel_event(m, prev, label, x, y, c["world_time"], trip)         # сцена «Отряд в пути» (turntables/fx_table.py)
        journey_moved(m, x, y)           # отряд был в дороге — маршрут продолжится отсюда
        if label or trip:
            log_event(m["campaign_id"], "🗺 Отряд: " + (label or "в пути") + (f", {trip['text']}" if trip else ""), kind="note")
    bump(m["campaign_id"])
    db.commit()
    if act == "clear" and request.headers.get("X-Requested-With") != "fetch":
        return redirect(url_for("campaign_map", cid=m["campaign_id"], m=mid))          # обычная форма (скрипт карты не загрузился): обратно на карту, а не страница с данными
    return {"ok": True, "data": map_payload(m)}

# ---------- Push «Ваш ход!»: сообщение на телефон, когда наступил ход героя, а игрок не смотрит на сайт ----------
PUSH_SEEN = {}          # user_id → время последнего опроса /live из видимой вкладки (скрытая вкладка не опрашивает)
PUSH_TURN = {}          # campaign_id → ход, о котором уже сообщили
_push_key = None


def push_key():
    global _push_key
    if _push_key is None:
        _push_key = webpush.load_key(DATA_DIR)
    return _push_key


def push_send(user_id, data, topic=None):
    """Разослать сообщение по всем устройствам игрока в фоне; устаревшие подписки удаляются."""
    subs = [dict(r) for r in get_db().execute("SELECT * FROM push_subs WHERE user_id = ?", (user_id,))]
    if not subs:
        return 0
    key = push_key()

    def run():
        dead = [s["id"] for s in subs if webpush.send(key, s, data, topic=topic) in (404, 410)]
        if dead:
            con = sqlite3.connect(DB_PATH)
            con.execute("DELETE FROM push_subs WHERE id IN (" + ",".join("?" * len(dead)) + ")", dead)
            con.commit(); con.close()
    threading.Thread(target=run, daemon=True).start()
    return len(subs)


def push_turn_check(cid):
    cs = combat_state(cid)
    cur = cs["current"] if cs else None
    if not cur or cur.get("initiative") is None:       # пока инициативу не бросили, ходов ещё нет
        PUSH_TURN.pop(cid, None)
        return
    key = f"{cs['round']}-{cs['turn']}-{cur.get('id')}"
    if PUSH_TURN.get(cid) == key:
        return
    PUSH_TURN[cid] = key
    sent = set()
    for it in cs.get("group") or [cur]:          # «ходят вместе»: «Ваш ход!» — каждому игроку группы
        if it["kind"] != "pc" or not it.get("char_id"):
            continue
        row = get_db().execute("SELECT ch.owner_id, c.name AS camp FROM characters ch JOIN campaigns c ON c.id = ch.campaign_id"
                               " WHERE ch.id = ?", (it["char_id"],)).fetchone()
        if not row or not row["owner_id"] or row["owner_id"] in sent or time.time() - PUSH_SEEN.get(row["owner_id"], 0) < 8:
            continue    # игрок смотрит на сайт — там свой сигнал «Ваш ход!»
        sent.add(row["owner_id"])
        push_send(row["owner_id"], {"title": "Ваш ход!", "body": f"{it['name']} · раунд {cs['round']} — {row['camp']}",
                                    "url": url_for("party", cid=cid) + "#combat", "tag": f"turn-{cid}"}, topic=f"turn{cid}")


@app.after_request
def _push_after(resp):
    for cid in g.pop("push_cids", ()) if "push_cids" in g else ():
        try:
            push_turn_check(cid)
        except Exception:           # уведомление не должно ломать ответ
            app.logger.exception("push: проверка хода")
    return resp


@app.route("/push/key")
@login_required
def push_public_key():
    return {"key": webpush.public_key(push_key())}


@app.route("/push/subscribe", methods=["POST"])
@login_required
def push_subscribe():
    try:
        sub = json.loads(request.form.get("sub", ""))
        endpoint, keys = sub["endpoint"], sub["keys"]
        p256dh, auth = keys["p256dh"], keys["auth"]
    except (ValueError, KeyError, TypeError):
        return {"error": "Неверная подписка."}, 400
    if not str(endpoint).startswith("https://") or len(endpoint) > 1000 or len(p256dh) > 200 or len(auth) > 100:
        return {"error": "Неверная подписка."}, 400
    db = get_db()
    db.execute("INSERT INTO push_subs (user_id, endpoint, p256dh, auth, created_at) VALUES (?, ?, ?, ?, ?)"
               " ON CONFLICT(endpoint) DO UPDATE SET user_id = excluded.user_id, p256dh = excluded.p256dh, auth = excluded.auth",
               (current_user()["id"], endpoint, p256dh, auth, now()))
    db.commit()
    return {"ok": True}


@app.route("/push/unsubscribe", methods=["POST"])
@login_required
def push_unsubscribe():
    db = get_db()
    db.execute("DELETE FROM push_subs WHERE endpoint = ? AND user_id = ?", (request.form.get("endpoint", ""), current_user()["id"]))
    db.commit()
    return {"ok": True}


@app.route("/push/test", methods=["POST"])
@login_required
def push_test():
    n = push_send(current_user()["id"], {"title": "Ваш ход!", "body": "Проверка: так придёт сигнал, когда наступит ход вашего героя.",
                                         "url": url_for("index"), "tag": "turn-test"})
    return {"ok": bool(n), "devices": n}


def running_session(cid):
    return get_db().execute("SELECT * FROM sessions WHERE campaign_id = ? AND status = 'running'"
                            " ORDER BY id DESC LIMIT 1", (cid,)).fetchone()


BREAK_MINUTES = (5, 10, 15, 20, 30)


def _break_end(cid, ses, early=False):
    """Конец перерыва: запись в лог, таймер хода продолжает с того же места, отметки «вернулся» сброшены."""
    db = get_db()
    st = _parse_ts(ses["break_started"])
    mins = max(1, int(round((datetime.now() - st).total_seconds() / 60))) if st else 0
    db.execute("UPDATE sessions SET break_until = '', break_started = '', break_note = '', break_hold = 0, break_ended = ? WHERE id = ?",
               (now(), ses["id"]))
    for (uid,) in db.execute("SELECT user_id FROM campaign_members WHERE campaign_id = ? UNION"
                             " SELECT owner_id FROM characters WHERE campaign_id = ? AND owner_id IS NOT NULL", (cid, cid)).fetchall():
        try:
            push_send(uid, {"title": "Перерыв окончен", "body": "Возвращаемся к игре!", "url": url_for("party", cid=cid), "tag": f"break-{cid}"})
        except Exception:      # push — по возможности: без ключей или подписок просто ничего не уходит
            pass
    db.execute("DELETE FROM break_ready WHERE session_id = ?", (ses["id"],))
    if ses["break_hold"]:
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        tm = turn_timer(cb) if cb else None
        if tm and tm["paused"]:
            back = datetime.now() - timedelta(seconds=tm["limit"] - tm["left"])
            db.execute("UPDATE combats SET turn_started = ?, turn_hold = -1 WHERE id = ?", (back.strftime("%Y-%m-%d %H:%M:%S"), cb["id"]))
    log_event(cid, f"▶ Продолжаем (перерыв {mins} мин.)" + (" — раньше срока" if early else ""), kind="session")
    bump(cid)


def break_facts(cid, ses):
    """«Пока вы отдыхаете» на ТВ: только то, что знают все — итоги сессии из открытого лога,
    где отряд на опубликованной карте, дата в мире, цитата из журнала."""
    db, facts = get_db(), []
    rows = db.execute("SELECT kind, COUNT(*) AS n FROM log_entries WHERE campaign_id = ? AND session_number = ? AND gm_only = 0 AND undone = 0"
                      " AND private_to IS NULL GROUP BY kind", (cid, ses["number"])).fetchall()
    total = sum(r["n"] for r in rows)
    if total:
        by = {r["kind"]: r["n"] for r in rows}
        bits = [f"{by[k]} {plural_filter(by[k], *w)}" for k, w in (("combat", ("запись боя", "записи боя", "записей боя")),
                                                                   ("check", ("проверка", "проверки", "проверок")),
                                                                   ("action", ("действие", "действия", "действий"))) if by.get(k)]
        facts.append({"t": session_zero.session_name(ses["number"]), "v": f"В журнале уже {total} {plural_filter(total, 'запись', 'записи', 'записей')}"
                      + (": " + ", ".join(bits) if bits else "")})
    place = db.execute("SELECT p.label FROM map_path p JOIN campaign_maps m ON m.id = p.map_id WHERE m.campaign_id = ? AND m.published = 1"
                       " AND p.label != '' ORDER BY p.id DESC LIMIT 1", (cid,)).fetchone()
    if place:
        facts.append({"t": "Где отряд", "v": place["label"]})
    c = db.execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone()
    wc = world_clock(c) if c else None
    if wc:
        facts.append({"t": "В мире", "v": f"{wc['date']}, {wc['time']}"})
    quote = db.execute("SELECT text FROM log_entries WHERE campaign_id = ? AND gm_only = 0 AND undone = 0 AND kind IN ('note', 'story')"
                       " AND private_to IS NULL AND length(text) BETWEEN 20 AND 220 ORDER BY RANDOM() LIMIT 1", (cid,)).fetchone()
    if quote:
        facts.append({"t": "Из журнала", "v": "«" + quote["text"] + "»"})
    return facts


def break_nudges():
    """Напоминание «Перерыв?» для Мастера: идёт сессия, перерыва не было столько минут, сколько задано в настройках
    кампании (по умолчанию 90; считается с начала сессии или с прошлого перерыва), и напоминание не выключено."""
    out = []
    for ses in get_db().execute("SELECT s.*, c.break_nudge_min AS nudge_min FROM sessions s JOIN campaigns c ON c.id = s.campaign_id"
                                " WHERE s.status = 'running' AND s.break_until = '' AND c.break_nudge = 1").fetchall():
        since = _parse_ts(ses["break_ended"] or "") or _parse_ts(ses["started_at"] or "")
        if since and (datetime.now() - since).total_seconds() >= max(15, ses["nudge_min"] or 90) * 60:
            out.append({"cid": ses["campaign_id"], "key": f"nudge-{ses['id']}-{ses['break_ended'] or ses['started_at']}",
                        "url": url_for("party", cid=ses["campaign_id"], brk=1)})
    return out


def break_active(cid):
    ses = running_session(cid)
    return bool(ses and "break_until" in ses.keys() and ses["break_until"])


def session_break(cid, uid=None):
    """Идущий перерыв кампании для опроса: None — нет; кончился по часам сервера — завершается здесь же."""
    ses = running_session(cid)
    if ses is None or "break_until" not in ses.keys() or not ses["break_until"]:
        return None
    until = _parse_ts(ses["break_until"])
    left = int((until - datetime.now()).total_seconds()) if until else 0
    if left <= 0:
        _break_end(cid, ses)
        get_db().commit()
        return {"cid": cid, "over": True, "key": f"brk-{ses['id']}-{ses['break_started']}"}
    db = get_db()
    ready = {r["user_id"] for r in db.execute("SELECT user_id FROM break_ready WHERE session_id = ?", (ses["id"],))}
    heroes = [{"name": ch["name"], "portrait": url_for("portrait_file", name=ch["portrait"]) if ch["portrait"] else "",
               "ready": ch["owner_id"] in ready}
              for ch in load_characters("c.campaign_id = ? AND c.status = 'alive'", (cid,)) if ch["owner_id"]]
    return {"cid": cid, "key": f"brk-{ses['id']}-{ses['break_started']}", "left": left, "until": until.strftime("%H:%M"),
            "facts": break_facts(cid, ses) if uid is None else [],
            "note": ses["break_note"], "heroes": heroes, "mine": uid in ready if uid else False,
            "all_back": bool(heroes) and all(h["ready"] for h in heroes)}


def last_session(cid):
    """Последняя сыгранная: с наибольшим номером (записи о сессиях без игры тоже считаются)."""
    return get_db().execute("SELECT * FROM sessions WHERE campaign_id = ? AND status != 'planned'"
                            " ORDER BY number DESC, started_at DESC, id DESC LIMIT 1", (cid,)).fetchone()


class Snapshot:
    """Запоминает состояние строк до изменения, чтобы действие можно было отменить."""
    def __init__(self):
        self.items = []
        self._seen = set()
        if has_request_context():
            g.snap_last = self          # чем отменить то, что трекер снимет сам при сохранении (безумие кончилось: turntables/madness.py)

    def _add(self, key, value):
        if key not in self._seen:
            self._seen.add(key)
            self.items.append({"k": key, "v": value})

    def char(self, cid):
        row = get_db().execute("SELECT data FROM character_state WHERE character_id = ?", (cid,)).fetchone()
        self._add(f"char:{cid}", row["data"] if row else None)
        life = get_db().execute("SELECT status FROM characters WHERE id = ?", (cid,)).fetchone()
        if life:            # статус «Погиб» ставит сам трекер (save_char_state) — отмена возвращает и его
            self._add(f"life:{cid}", life["status"])
        return self

    def npc(self, nid):
        row = get_db().execute("SELECT data FROM npc_state WHERE npc_id = ?", (nid,)).fetchone()
        self._add(f"npc:{nid}", row["data"] if row else None)
        return self

    def combat(self, campaign_id):
        db = get_db()
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (campaign_id,)).fetchone()
        val = None
        if cb:
            val = {"combat": dict(cb), "rows": [dict(r) for r in db.execute(
                "SELECT * FROM combatants WHERE combat_id = ?", (cb["id"],))]}
        self._add(f"combat:{campaign_id}", val)
        return self

    def item(self, iid):
        row = get_db().execute("SELECT * FROM items WHERE id = ?", (iid,)).fetchone() \
            if get_db().execute("SELECT 1 FROM sqlite_master WHERE name = 'items'").fetchone() else None
        self._add(f"item:{iid}", dict(row) if row else None)
        return self

    def wtime(self, cid):
        """Время в мире кампании (календарь) — отмена отдыха возвращает и часы."""
        row = get_db().execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()
        self._add(f"wtime:{cid}", row["world_time"] if row else None)
        return self

    def data(self, cid):
        """Данные листа персонажа (уровень, хиты по уровням, черты …) — для отмены повышения уровня."""
        row = get_db().execute("SELECT name, data FROM characters WHERE id = ?", (cid,)).fetchone()
        self._add(f"sheet:{cid}", dict(row) if row else None)
        return self

    def xp(self, cid):
        """Опыт героя — и только он: отмена раздачи опыта не трогает остальной лист, который игрок мог успеть поправить."""
        row = get_db().execute("SELECT data FROM characters WHERE id = ?", (cid,)).fetchone()
        if row:
            self._add(f"xp:{cid}", json.loads(row["data"] or "{}").get("xp"))
        return self

    def place(self, nid):
        """Где НПС: в сцене / в отряде — для отмены переключателя."""
        row = get_db().execute("SELECT companion, in_scene FROM npcs WHERE id = ?", (nid,)).fetchone()
        self._add(f"place:{nid}", dict(row) if row else None)
        return self

    def pal(self, nid):
        """Напарник: класс, числа карточки и место НПС (turntables/sidekicks.py)."""
        return pal_snap(self, nid)

    def row(self, table, rid):
        row = get_db().execute(f"SELECT * FROM {table} WHERE id = ?", (rid,)).fetchone()
        self._add(f"row:{table}:{rid}", dict(row) if row else None)
        return self

    def dump(self):
        return json.dumps(self.items, ensure_ascii=False) if self.items else None


def restore_snapshot(raw):
    """Возвращает строки к тому, что запомнил снимок. Часть, которой некуда вернуться (героя или НПС после действия
    удалили), пропускается: остальное встаёт на место, а «Отменить» и удаление сессии с откатом не упираются в неё навсегда."""
    db = get_db()
    if not db.in_transaction:
        db.execute("BEGIN")                     # точки сохранения — внутри общей записи: иначе первая же снятая точка записала бы свою часть сразу
    for it in json.loads(raw or "[]"):
        db.execute("SAVEPOINT snap_part")
        try:
            restore_part(db, it)
        except sqlite3.IntegrityError:          # строка ссылается на то, чего больше нет
            db.execute("ROLLBACK TO snap_part")
        db.execute("RELEASE snap_part")


def restore_part(db, it):
    """Одна часть снимка (restore_snapshot)."""
    kind, _, key = it["k"].partition(":")
    v = it["v"]
    if kind in ("char", "npc"):
        table, col = ("character_state", "character_id") if kind == "char" else ("npc_state", "npc_id")
        if v is None:
            db.execute(f"DELETE FROM {table} WHERE {col} = ?", (int(key),))
        else:
            db.execute(f"INSERT INTO {table} ({col}, data, updated_at) VALUES (?, ?, ?) ON CONFLICT({col}) "
                       "DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at", (int(key), v, now()))
    elif kind == "combat":
        db.execute("DELETE FROM combats WHERE campaign_id = ?", (int(key),))
        if v:
            c = v["combat"]
            db.execute(f"INSERT INTO combats ({', '.join(c)}) VALUES ({', '.join('?' * len(c))})", tuple(c.values()))
            for r in v["rows"]:
                db.execute(f"INSERT INTO combatants ({', '.join(r)}) VALUES ({', '.join('?' * len(r))})", tuple(r.values()))
    elif kind == "item":
        db.execute("DELETE FROM items WHERE id = ?", (int(key),))
        if v:
            db.execute(f"INSERT INTO items ({', '.join(v)}) VALUES ({', '.join('?' * len(v))})", tuple(v.values()))
    elif kind == "row":
        table, _, rid = key.partition(":")
        assert table in ("levelups", "items", "rests", "rest_dice", "loot", "item_prompts", "downtimes", "downtime_heroes", "journal_events",
                         "xp_awards") + affliction_tables
        if not v:
            db.execute(f"DELETE FROM {table} WHERE id = ?", (int(rid),))
        elif db.execute(f"SELECT 1 FROM {table} WHERE id = ?", (int(rid),)).fetchone():          # строка на месте — правим: удаление унесло бы всё, что к ней привязано
            db.execute(f"UPDATE {table} SET {', '.join(k + ' = ?' for k in v)} WHERE id = ?", (*v.values(), int(rid)))
        else:
            db.execute(f"INSERT INTO {table} ({', '.join(v)}) VALUES ({', '.join('?' * len(v))})", tuple(v.values()))
    elif kind == "lootc":
        db.execute("INSERT INTO loot_coins (campaign_id, data) VALUES (?, ?) ON CONFLICT(campaign_id)"
                   " DO UPDATE SET data = excluded.data", (int(key), json.dumps(v or {})))
    elif kind == "place" and v:
        db.execute("UPDATE npcs SET companion = ?, in_scene = ? WHERE id = ?",
                   (v["companion"], v["in_scene"], int(key)))
    elif kind == "pal":
        sidekicks.restore(db, key, v)
    elif kind == "sheet" and v:
        db.execute("UPDATE characters SET name = ?, data = ? WHERE id = ?", (v["name"], v["data"], int(key)))
    elif kind == "xp":          # опыт героя (Snapshot.xp): остальной лист остаётся как есть
        row = db.execute("SELECT data FROM characters WHERE id = ?", (int(key),)).fetchone()
        if row:
            data = json.loads(row["data"] or "{}")
            data.pop("xp", None)
            if v is not None:
                data["xp"] = v
            db.execute("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), int(key)))
    elif kind == "wtime":
        db.execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (v, int(key)))
    elif kind in ("bookpage", "bookshelf"):          # книги: состояние страницы, место на полке (turntables/books.py)
        books_restore(kind, key, v)
    elif kind == "brkw":          # преграда поля, по которой били (turntables/breakables.py)
        break_restore(key, v)
    elif kind == "life" and v in CHARACTER_STATUSES:
        db.execute("UPDATE characters SET status = ? WHERE id = ?", (v, int(key)))


def capture_like(raw):
    """Снимок текущего состояния тех же строк, что в снимке raw (для «Повторить»: что было после действия)."""
    snap = Snapshot()
    for it in json.loads(raw or "[]"):
        kind, _, key = it["k"].partition(":")
        if kind == "char": snap.char(int(key))
        elif kind == "npc": snap.npc(int(key))
        elif kind == "combat": snap.combat(int(key))
        elif kind == "item": snap.item(int(key))
        elif kind == "sheet": snap.data(int(key))
        elif kind == "xp": snap.xp(int(key))
        elif kind == "place": snap.place(int(key))
        elif kind == "pal": snap.pal(int(key))
        elif kind == "row":
            table, _, rid = key.partition(":")
            snap.row(table, int(rid))
        elif kind == "lootc": snap._add(it["k"], loot_raw(int(key)))
        elif kind == "wtime": snap.wtime(int(key))
        elif kind in ("bookpage", "bookshelf"): books_capture(snap, kind, key)
        elif kind == "brkw": break_capture(snap, key)
    return snap.dump()


PRIVATE_OPS = {"slot", "pact", "hd", "daily_use", "res_add", "res_presets", "res_set", "res_remove", "inspiration", "temp", "death"}


def log_event(cid, lines, kind="info", gm_only=False, undo=None, private_to=None):
    """Пишет строки в лог кампании (в текущую сессию, если она идёт). Отмена привязывается к первой строке.
    private_to — id игрока: такие строки видят только он и Мастер (ячейки, ресурсы, кости хитов чужих героев)."""
    if isinstance(lines, str):
        lines = [lines]
    lines = [ln for ln in lines if ln]
    if not lines:
        return None
    db = get_db()
    if undo:      # новое действие — повторять отменённое уже нельзя
        db.execute("UPDATE log_entries SET redo = NULL WHERE campaign_id = ? AND redo IS NOT NULL", (cid,))
    ses = running_session(cid)
    sort = (db.execute("SELECT MAX(sort) FROM log_entries WHERE campaign_id = ?", (cid,)).fetchone()[0] or 0)
    ts = now()
    uid = current_user()["id"] if current_user() else None
    first = None
    for i, text in enumerate(lines):
        sort += 1
        only, to = gm_only, private_to
        hush = set() if gm_only else hero_named(cid, text)       # загадка: turntables/hero_veil.py
        if hush:       # строку, где назван тайный герой, видят только его владелец и Мастер
            owners = hush - {None}
            if len(owners) == 1 and None not in hush and to in (None, next(iter(owners))):
                to = next(iter(owners))
            else:       # названы двое тайных или строка уже чья-то личная — остаётся одному Мастеру
                only = True
        cur = db.execute("INSERT INTO log_entries (campaign_id, session_number, ts, sort, kind, text, user_id, gm_only, undo,"
                         " private_to) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         (cid, ses["number"] if ses else None, ts, sort, kind if i == 0 else "info", text[:750], uid,
                          int(only), undo if i == 0 else None, to))
        first = first or cur.lastrowid
    if undo and not gm_only:
        notify_changed(undo, lines)
    bump(cid)
    return first


def changed_characters(undo):
    """Id персонажей, которые сейчас отличаются от снимка для отмены (то есть реально изменились)."""
    db, out = get_db(), []
    for it in json.loads(undo or "[]"):
        kind, _, key = it["k"].partition(":")
        v, chid = it["v"], None
        if kind == "char":
            row = db.execute("SELECT data FROM character_state WHERE character_id = ?", (int(key),)).fetchone()
            chid = int(key) if (row["data"] if row else None) != v else None
        elif kind == "sheet":
            row = db.execute("SELECT name, data FROM characters WHERE id = ?", (int(key),)).fetchone()
            chid = int(key) if (dict(row) if row else None) != v else None
        elif kind == "xp":
            row = db.execute("SELECT data FROM characters WHERE id = ?", (int(key),)).fetchone()
            chid = int(key) if row and json.loads(row["data"] or "{}").get("xp") != v else None
        elif kind == "item":
            row = db.execute("SELECT * FROM items WHERE id = ?", (int(key),)).fetchone()
            cur = dict(row) if row else None
            owner = cur or v
            if cur != v and owner and owner["owner_kind"] == "pc":
                chid = owner["owner_id"]
        if chid and chid not in out:
            out.append(chid)
    return out


def notify_changed(undo, lines, url=None):
    """Уведомляет владельцев героев, которых изменил кто-то другой: в текст идут строки лога про этого героя."""
    for chid in changed_characters(undo):
        ch = get_db().execute("SELECT id, name, owner_id FROM characters WHERE id = ?", (chid,)).fetchone()
        if not ch:
            continue
        mine = [ln for ln in lines if ch["name"] in ln] or lines[:1]
        notify_owner(ch, "; ".join(mine), url or url_for("character_view", cid=chid), auto=True)


def players_can_act(campaign):
    return bool(campaign["players_act"]) and running_session(campaign["id"]) is not None


def sees_all(ch):
    """Видит ли пользователь всё о персонаже (лист, ячейки, ресурсы…): Мастер и владелец.
    Остальные игроки видят только то, что заметно в игре: имя, портрет, расу, класс, уровень, игрока, хиты, состояния."""
    return is_admin() or (current_user() and ch["owner_id"] == current_user()["id"])


def can_act_char(ch, campaign=None):
    """Может ли текущий пользователь менять живое состояние персонажа (хиты, ячейки, действия)."""
    if is_admin():
        return True
    campaign = campaign or get_campaign(ch["campaign_id"])
    return ch["owner_id"] == current_user()["id"] and players_can_act(campaign)


# --------------------------------------------------------------------------
# Трекер состояния (персонажи и НПС)
# --------------------------------------------------------------------------
RESET_LABELS = {"short": "короткий отдых", "long": "долгий отдых", "none": "вручную", "zero": "копится в деле, после долгого отдыха пуст"}


def load_char_state(cid):
    row = get_db().execute("SELECT data FROM character_state WHERE character_id = ?", (cid,)).fetchone()
    st = tracker.normalize(json.loads(row["data"]) if row else {})
    if (st.get("form") or {}).get("conc"):     # «Превращение» держится концентрацией заклинателя
        shape_prune(st)
    return st


def save_char_state(cid, st):
    conc_holds.saving(f"pc:{cid}", st)          # концентрация кончилась — с целей уходит то, что она держала
    row = get_db().execute('SELECT data FROM characters WHERE id=?', (cid,)).fetchone()
    if row and st["exhaustion"] >= tracker.EXH_HALF:          # истощение меняют многие окна (еда, дорога, болезни): что оно делает с хитами и жизнью, считается здесь
        who, said = hero_whole(cid), []
        tracker.exhausted(st, char_ctx(who), said)
        if said and has_request_context():
            log_event(who["campaign_id"], said)
    if st["hp"] == 0 and st["death"]["f"] >= 3:
        # третий провал или мгновенная смерть: герой погибает сразу, «Отменить» в журнале вернёт статус
        old = get_db().execute("SELECT data FROM character_state WHERE character_id = ?", (cid,)).fetchone()
        if (tracker.normalize(json.loads(old["data"]) if old else {})["death"]["f"] < 3
                and get_db().execute("UPDATE characters SET status = 'dead' WHERE id = ? AND status = 'alive'", (cid,)).rowcount):
            dead = get_db().execute("SELECT id, name, owner_id FROM characters WHERE id = ?", (cid,)).fetchone()
            if has_request_context():
                notify_owner(dead, f"{dead['name']}: статус «Погиб»", url_for("character_view", cid=cid))
    if row and st.get('ac_effects'):
        calc = dnd_data.compute(json.loads(row['data']))
        equipped = [i for i in load_items(cid) if i['qty'] > 0 and i['data'].get('equipped')]
        armor = next((i for i in equipped if inventory.is_armor(i)), None)
        shield = next((i for i in equipped if i['kind']=='shield'), None)
        weapons = [i for i in equipped if i['kind']=='weapon']
        st['ac_effects'] = [e for e in st['ac_effects'] if not (e['key']=='mage-armor' and armor)
            and not (e['key']=='bladesong' and not ac_effects.applies('bladesong',calc,armor,shield,weapons,st))]
    if st.get("form_end"):               # облик только что спал — сцена «Облик спал» у всех (turntables/shapes.py)
        old_st = get_db().execute("SELECT data FROM character_state WHERE character_id = ?", (cid,)).fetchone()
        shape_revert_check(f"pc:{cid}", json.loads(old_st["data"]) if old_st else {}, st)
    get_db().execute("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)"
                     " ON CONFLICT(character_id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at",
                     (cid, json.dumps(st, ensure_ascii=False), now()))


def load_npc_state(nid):
    row = get_db().execute("SELECT data FROM npc_state WHERE npc_id = ?", (nid,)).fetchone()
    st = tracker.normalize(json.loads(row["data"]) if row else {})
    if (st.get("form") or {}).get("conc"):     # «Превращение» на НПС держится концентрацией заклинателя (1.2)
        shape_prune(st)
    return st


def save_npc_state(nid, st):
    conc_holds.saving(f"npc:{nid}", st)
    if (st.get("exhaustion") or 0) >= tracker.EXH_HALF:       # как у героя (save_char_state): половина максимума хитов, на шестой степени смерть
        row, said = get_db().execute("SELECT * FROM npcs WHERE id = ?", (nid,)).fetchone(), []
        if row:
            tracker.exhausted(st, npc_ctx(row), said)
        if said and has_request_context():
            log_event(row["campaign_id"], said, gm_only=True)          # кому видно имя НПС, здесь неизвестно — строка только Мастеру
    if st.get("form_end"):               # облик только что спал — сцена «Облик спал» (turntables/shapes.py)
        old_st = get_db().execute("SELECT data FROM npc_state WHERE npc_id = ?", (nid,)).fetchone()
        shape_revert_check(f"npc:{nid}", json.loads(old_st["data"]) if old_st else {}, st)
    get_db().execute("INSERT INTO npc_state (npc_id, data, updated_at) VALUES (?, ?, ?)"
                     " ON CONFLICT(npc_id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at",
                     (nid, json.dumps(st, ensure_ascii=False), now()))


def conc_advantage(calc):
    """Откуда преимущество на спасброски концентрации: «Боевой заклинатель», «Мистический разум»… ('' — нет)."""
    src = ([dnd_data.feat_called(calc, "war_caster", "Боевой заклинатель")] if "war_caster" in calc["feat_ids"] else []) + (calc.get("fx") or {}).get("conc_adv", [])
    return ", ".join(f"«{x}»" for x in src)


def char_ctx(ch):
    calc = ch["calc"]
    slots, pact = multiclass.slots(calc)
    return tracker.Ctx(ch["name"], hp_max=calc["hp"], is_pc=True, level=calc["level"], con_save=calc["con_save_n"],
                       war_caster=conc_advantage(calc), presets=dnd_data.resource_presets(ch["data"], calc),
                       slots=slots, pact=pact, calc=calc, dead=ch.get("status") == "dead",
                       hook=wound_hook(f"pc:{ch['id']}", ch.get("campaign_id")), nums=campaign_rules(ch.get("campaign_id"))["nums"],
                       guard=auras.guard(lambda: ch), key=f"pc:{ch['id']}")


def npc_ctx(row):
    pal = pal_of(row)
    if pal:                                  # напарник: спасброски от смерти, кости хитов, ячейки и счётчики — как у героя
        ctx = tracker.Ctx(row["name"], hp_max=pal["hp"], level=pal["dice"], con_save=pal["saves"]["con"], presets=pal["presets"], slots=pal["slots"],
                          dead=pal_dead(row["id"]), hook=wound_hook(pal["key"], row["campaign_id"]), nums=campaign_rules(row["campaign_id"])["nums"],
                          guard=auras.guard(lambda: auras.mate(row["campaign_id"], pal["key"])))
        ctx.keep_conc = pal["keep_conc"]
        return ctx
    data = json.loads(row["data"] or "{}")
    try:
        hp = int(str(data.get("hp", "")).strip())
    except ValueError:
        hp = None
    return tracker.Ctx(row["name"], hp_max=hp, is_pc=False, hook=wound_hook(f"npc:{row['id']}", row["campaign_id"]),
                       nums=campaign_rules(row["campaign_id"])["nums"], guard=auras.guard(lambda: auras.mate(row["campaign_id"], f"npc:{row['id']}")))


def conds_for(cid):
    """Списки состояний и уровней истощения для окон трекера — с текстами кампании (правки Мастера на ширме)."""
    rules = campaign_rules(cid)
    return {"conditions": rules_screen.conditions(rules), "exhaustion_levels": rules_screen.exhaustion(rules)}


def condition_view(st, cid=None):
    rules = campaign_rules(cid) if st["conditions"] else None
    return [dict(dnd_data.CONDITIONS_BY_ID[c["key"]], desc=rules_screen.text("cond/" + c["key"], rules), rounds=c["rounds"], last=c["rounds"] == 1,
                 until=(c.get("until") or {}).get("label", ""), held=(c.get("conc") or {}).get("spell", ""),
                 save=tracker.save_label(c["save"]) if c.get("save") else "") for c in st["conditions"]]


NOTE_TTL = 180   # секунд: итоги действия остаются в трекере, пока не сделано новое действие (или прошло время)


def recent_track_notes(ch):
    """Итоги последнего действия текущего пользователя над героем — строки лога той же секунды.
    Без этого они пропадали при первом же обновлении трекера (страница перерисовывается заново)."""
    me = current_user()
    if not me:
        return []
    db = get_db()
    prefix = ch["name"] + ":"
    last = db.execute("SELECT ts FROM log_entries WHERE campaign_id = ? AND user_id = ? AND kind = 'track'"
                      " AND ts >= datetime('now', 'localtime', ?) AND substr(text, 1, ?) = ? ORDER BY id DESC LIMIT 1",
                      (ch["campaign_id"], me["id"], f"-{NOTE_TTL} seconds", len(prefix), prefix)).fetchone()
    if not last:
        return []
    # вся пачка строк той же секунды; строки, относящиеся к другим героям кампании, отбрасываем
    others = tuple(r["name"] + ":" for r in db.execute("SELECT name FROM characters WHERE campaign_id = ? AND id != ?",
                                                        (ch["campaign_id"], ch["id"])))
    rows = db.execute("SELECT text FROM log_entries WHERE campaign_id = ? AND user_id = ? AND ts = ? ORDER BY id",
                      (ch["campaign_id"], me["id"], last["ts"])).fetchall()
    return [r["text"] for r in rows if not r["text"].startswith(others)]


def mark_views(st, cid, owner_id=None, ch=None, sure=False):
    """Чипы меток глазами смотрящего: о недуге (болезнь, безумие) чужие видят меньше, чем хозяин героя и Мастер.
    ch — герой или auras.mate(): к меткам прибавятся ауры, которые до него достают (sure — только с известным расстоянием)."""
    me = current_user()
    eye = "gm" if is_admin() else "own" if me and owner_id and me["id"] == owner_id else "other"
    live = live_marks(st, cid)
    return [marks_mod.view(m, eye) for m in live if marks_mod.seen(m, eye) and not marks_mod.shadow(live, m)] + (auras.chips(ch, st, sure) if ch else [])


def tracker_view(ch=None, st=None, editable=False, notes=None, npc=None):
    """Всё, что нужно шаблону трекера (персонаж или НПС-спутник), в готовом виде."""
    if npc is not None:
        st = st or load_npc_state(npc["id"])
        ctx = npc_ctx(npc)
        uid, url, name, spells = f"npc-{npc['id']}", url_for("npc_track", nid=npc["id"]), npc["name"], []
        pal = pal_of(npc)                       # напарник (turntables/sidekicks.py): кости хитов, ячейки, спасброски от смерти
        level, die = (pal["dice"], pal["die"]) if pal else (None, None)
    else:
        st = st or (tracker.normalize({}) if ch.get("masked") else load_char_state(ch["id"]))      # заглушка тайного героя — без состояния
        ctx = char_ctx(ch)
        calc, pal = ch["calc"], None
        uid, url, name, spells = f"pc-{ch['id']}", url_for("character_track", cid=ch["id"]), ch["name"], calc["spells"]
        level, die = calc["level"], (calc["cls"]["hit_die"] if calc["cls"] else None)
    tracker.sync_resources(st, ctx)
    pools = multiclass.pools(ch["calc"], st) if npc is None and len(ctx.dice) > 1 else []
    hp = tracker.current_hp(st, ctx)
    have_keys = {r["key"] for r in st["resources"]}
    res_help = resource_help.explain(ch["calc"] if npc is None else None, st["resources"])
    ac_res = character_ac(ch, st) if npc is None else None
    if npc is None and notes is None:       # обычная отрисовка страницы: итоги своего последнего действия ещё на месте
        notes = recent_track_notes(ch)
    exh_levels = rules_screen.exhaustion(campaign_rules((npc or ch)["campaign_id"]))
    return {
        "uid": uid, "url": url, "name": name, "is_npc": npc is not None,
        "ac_result": ac_res, "ac_x": ac_explain(ac_res) if ac_res else None,
        "ac_effects": st.get('ac_effects', []), "ac_specs": {k: v for k, v in ac_effects.SPECS.items() if not k.startswith("spell-")},
        "owner_id": ch["owner_id"] if npc is None else (pal or {}).get("lead"), "level": (pal["lv"] if pal else level) or "", "pal": bool(pal),
        "status": ch.get("status", "") if npc is None else "dead" if pal and ctx.dead else "",
        "hp": hp, "hp_max": tracker.max_hp(st, ctx), "temp": st["temp"],
        "pct": max(0, min(100, round(100 * (hp or 0) / tracker.max_hp(st, ctx)))) if ctx.hp_max else 100,
        "down": hp == 0 and (npc is None or pal is not None), "death": st["death"], "death_dc": ctx.nums["death_dc"], "dust": bool(st.get("dust")),
        "conditions": condition_view(st, (npc or ch)["campaign_id"]), "active": {c["key"]: c["rounds"] for c in st["conditions"]},
        "form": st.get("form"), "form_end": time.time() - (st.get("form_end") or 0) < 8,
        "form_end_age": round(max(0.0, time.time() - (st.get("form_end") or 0)), 2),
        "cid": (npc or ch)["campaign_id"],
        "marks": mark_views(st, (npc or ch)["campaign_id"], (pal or {}).get("lead") if npc else ch["owner_id"], auras.mate(npc["campaign_id"], f"npc:{npc['id']}") if npc else ch),
        "shock": wound_shock_view(f"npc:{npc['id']}" if npc else f"pc:{ch['id']}", (npc or ch)["campaign_id"], st),
        "wounds": injury_view(st, f"npc:{npc['id']}" if npc else f"pc:{ch['id']}", (npc or ch)["campaign_id"]),      # длительные травмы
        "exhaustion": st["exhaustion"], "exhaustion_text": exh_levels[st["exhaustion"]],
        "exhaustion_fx": exh_levels[1:st["exhaustion"] + 1], "exh_chase": st.get("exh_chase", 0),
        "conc": st["conc"], "conc_check": st["conc_check"], "roll": st.get("roll"), "hit": st.get("hit"),
        "con_save": dnd_data.fmt_mod(pal_save(pal, "con") if pal else con_bonus_of(ch) if npc is None and (st["conc_check"] or st.get("shock")) else ctx.con_save or 0), "war_caster": ctx.war_caster,
        "inspiration": st["inspiration"],
        "slots": [{"level": i + 1, "max": n + (st.get("bonus_slots") or {}).get(str(i + 1), 0), "used": min(n + (st.get("bonus_slots") or {}).get(str(i + 1), 0), st["slots_used"].get(str(i + 1), 0)),
                   "mask": tracker.slot_mask(st["slots_used"].get(str(i + 1), 0), n, st["slots_pick"].get(str(i + 1)))}
                  for i, n in enumerate(ctx.slots)],
        "pact": {"count": ctx.pact[0], "level": ctx.pact[1], "used": min(ctx.pact[0], st["pact_used"]),
                 "mask": tracker.slot_mask(st["pact_used"], ctx.pact[0], st["slots_pick"].get("pact"))} if ctx.pact else None,
        "hd": {"max": level, "used": min(level, st["hd_used"]), "die": die} if level else {"die": None},
        "hds": [dict(p, x=explain.hit_dice(ch["calc"], p["die"])) for p in pools],       # мультикласс: кости хитов по видам
        "hd_back": multiclass.back_view(st, ctx.dice) if pools and editable else None,    # какие вернулись после отдыха — решает игрок
        "resources": [dict(r, idx=i, reset_label=tracker.wait_label(st, r["key"]) if r["key"] in tracker.WAIT_DICE else RESET_LABELS[r["reset"]], help=res_help[i], wait=r["key"] in tracker.WAIT_DICE,
                           day=tracker.daily_view(st, r["key"]))
                      for i, r in enumerate(st["resources"]) if not boons.is_boon(r["key"]) or any(p[0] == r["key"] for p in ctx.presets)],          # дар ушёл — и счётчика нет
        "presets_missing": [p[1] for p in ctx.presets if p[0] not in have_keys],
        # те же счётчики — окну «Действие»: заводятся при первой трате (tracker.counter_index), до неё запас полный
        "presets_new": [{"idx": f"key:{p[0]}", "key": p[0], "name": p[1], "cur": dnd_data.filled(p), "max": p[2]} for p in ctx.presets if p[0] not in have_keys],
        "conc_choices": conc_choices(ch) if npc is None else [],
        "editable": editable, "notes": notes or [],
        "x_hp": explain.hp_now(explain.hp(ch["calc"], ch["data"], ch["calc"].get("feats") or []), ctx.hp_max, tracker.max_hp(dict(st, exhaustion=0), ctx),
                               st["exhaustion"], tracker.max_hp(st, ctx)) if npc is None else None,
        "x_hd": explain.hit_dice(ch["calc"]) if level and die and npc is None else None,
    }


def tracker_response(html_kwargs, cid_redirect):
    if request.headers.get("X-Requested-With") == "fetch":
        return {"ac": html_kwargs["tv"].get("ac_result"), "uid": html_kwargs["tv"]["uid"], "html": render_template("_tracker.html", **html_kwargs,
                                        **conds_for(html_kwargs["tv"]["cid"]))}
    return redirect(safe_next(request.form.get("next")) if request.form.get("next") else cid_redirect)


@app.route("/character/<int:cid>/track", methods=["POST"])
@login_required
def character_track(cid):
    ch = get_character(cid)
    if not can_act_char(ch):
        abort(403)
    if request.form.get("op") in ("short_rest", "long_rest") and not is_admin():
        abort(403)          # отдых объявляет Мастер (кнопками в своей панели)
    if g.get("rk_dup"):     # повтор уже выполненного запроса: показываем, как есть сейчас
        return tracker_response({"tv": tracker_view(ch, load_char_state(cid), True, [])}, url_for("party", cid=ch["campaign_id"]))
    snap = Snapshot().char(cid)
    st, notes = load_char_state(cid), []
    was = load_char_state(cid) if request.form.get("op") in ("short_rest", "long_rest") else None
    hit = fx_hits.simple(request.form.get("dsrc")) if request.form.get("op") == "damage" else ("", "", "")
    if hit[0]:      # выбран вид урона — анимация карточки сыграет по нему
        tracker.mark_hit(st, *hit)
    form = request.form
    if form.get("op") == "death_roll" and form.get("bonus") in (None, ""):
        # бонус не прислали (приложение игрока): считаем сами — «Алмазная душа», предметы, аура паладина рядом
        auto = death_save_bonus(ch, load_characters("c.campaign_id = ?", (ch["campaign_id"],)))["bonus"]
        form = _OpForm(op="death_roll", roll=form.get("roll"), bonus=auto)
    tracker.apply(st, char_ctx(ch), form, notes)
    if request.form.get('op') == 'ac_add' and st.get('ac_effects'):
        key = request.form.get('ac_key')
        effect = next((e for e in st['ac_effects'] if e['key'] == key), None)
        if effect and ac_effects.SPECS[key][3]:
            cbrow = get_db().execute("SELECT b.id FROM combatants b JOIN combats c ON c.id=b.combat_id WHERE c.campaign_id=? AND b.kind='pc' AND b.ref_id=?", (ch['campaign_id'],cid)).fetchone()
            if cbrow: effect['until']={'who':f"cb:{cbrow['id']}",'when':'start'}; effect['rounds']=0
        if effect and key in ac_effects.CONCENTRATION and (st.get('conc') or {}).get('spell') == dnd_data.SPELLS_BY_ID[key]['name']:
            effect['source']=f'pc:{cid}'
    save_char_state(cid, st)
    if was is not None:         # «Что дал отдых» — и когда отдохнул один герой
        rest_day_solo(ch, form.get("op").split("_")[0], was, st, snap)
        ch, st = get_character(cid), load_char_state(cid)
    log_event(ch["campaign_id"], notes, kind="track", undo=snap.dump(),
              private_to=ch["owner_id"] if request.form.get("op") in PRIVATE_OPS else None)
    get_db().commit()
    return tracker_response({"tv": tracker_view(ch, st, True, notes)}, url_for("party", cid=ch["campaign_id"]))


@app.route("/npc/<int:nid>/track", methods=["POST"])
@login_required
def npc_track(nid):
    row = get_npc(nid)
    if not pal_may(row) or not is_admin() and request.form.get("op") in ("short_rest", "long_rest"):      # напарника ведёт игрок, отдых — у Мастера
        abort(403)
    if g.get("rk_dup"):     # повтор уже выполненного запроса: показываем, как есть сейчас
        return tracker_response({"tv": tracker_view(npc=row, st=load_npc_state(nid), editable=True, notes=[])},
                                url_for("party", cid=row["campaign_id"]))
    snap = Snapshot().npc(nid)
    st, notes = load_npc_state(nid), []
    hit = fx_hits.simple(request.form.get("dsrc")) if request.form.get("op") == "damage" else ("", "", "")
    if hit[0]:
        tracker.mark_hit(st, *hit)
    tracker.apply(st, npc_ctx(row), request.form, notes)
    save_npc_state(nid, st)
    lead = pal_lead(row)
    log_event(row["campaign_id"], notes, kind="track", gm_only=not row["listed"] and lead is None, undo=snap.dump(),
              private_to=lead if lead and (request.form.get("op") in PRIVATE_OPS or not row["listed"] or "name" not in json.loads(row["revealed"] or "[]")) else None)
    get_db().commit()
    return tracker_response({"tv": tracker_view(npc=row, st=st, editable=True, notes=notes)},
                            url_for("party", cid=row["campaign_id"]))


def session_begin(cid, form):
    """Начало сессии по окну «Начать сессию» (form — его поля): копия базы, запись в журнал, «Новая глава», вступление.
    Ритуал сбора зовёт её сам, когда отряд собран (turntables/ritual_live.py). Возвращает сообщение Мастеру или None, если сессия уже идёт."""
    c = get_campaign(cid)
    db = get_db()
    c_wt = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
    try:
        number = min(max(int(form.get("number", 1)), 0), 9999)
    except (TypeError, ValueError):
        number = 1
    if running_session(cid):
        return None
    row = db.execute("SELECT * FROM sessions WHERE campaign_id = ? AND number = ? ORDER BY id LIMIT 1",
                     (cid, number)).fetchone()
    if row is None:
        sid = db.execute("INSERT INTO sessions (campaign_id, number, updated_at) VALUES (?, ?, ?)",
                         (cid, number, now())).lastrowid
        resumed = False
    else:
        sid, resumed = row["id"], row["status"] == "finished"
    if not c["sandbox_user"]:           # учебные сессии (turntables/learn.py) копий не заводят: иначе они вытеснят настоящие
        if backup_db(f"сессия {number}") is None:  # копия базы перед каждой сессией — если что-то пойдёт не так
            log_event(cid, "Копия базы перед сессией не сохранилась", kind="session", gm_only=True)
    db.execute("UPDATE sessions SET status = 'running', started_at = ?, finished_at = '' WHERE id = ?", (now(), sid))
    if c_wt is not None:
        db.execute("UPDATE sessions SET world_start = COALESCE(world_start, ?) WHERE id = ?", (c_wt, sid))
    log_event(cid, "▶ " + session_zero.session_event(number, "resumed" if resumed else "started"), kind="session")
    if number == 0 and session_zero.settings(get_campaign(cid))["prologue"]:
        zero_start(cid)         # пролог открывает записки (если их не открыл ритуал сбора)
    elif number > 0:
        zero_finish(cid)        # началась глава — нулевая сессия позади
    # «Новая глава» (turntables/chapter.py): название, номер главы, дата в мире и эпиграф из окна «Начать сессию».
    # Окно заполнено для одной сессии; если Мастер сменил номер на уже существующую — её название не трогаем.
    if row is None or form.get("chapter_for") == str(number):
        if "title" in form:
            db.execute("UPDATE sessions SET title = ? WHERE id = ?", (form["title"].strip()[:240], sid))
        chapter_save(sid, form)
    ses_row = db.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
    # вступление из подготовки (заставка, хайлайт, песня) — если Мастер не выключил его в окне «Начать сессию»
    splash_in_intro = not form.get("no_intro") and not resumed and start_intro(cid, sid)
    if not splash_in_intro:
        fx_event(cid, "session-start", **chapter_start(cid, ses_row, resumed))
    return session_zero.session_event(number, "resumed" if resumed else "started") + ". Игроки видят, что игра идёт."


@app.route("/campaign/<int:cid>/session/live", methods=["POST"])
@admin_required
def session_live(cid):
    c = get_campaign(cid)
    db = get_db()
    c_wt = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
    if request.form.get("action") == "start":
        if running_session(cid):
            flash("Сессия уже идёт. Сначала завершите её.", "error")
            return redirect(url_for("party", cid=cid))
        if request.form.get("ritual") and ritual_prepared(cid):
            # «Начать с ритуала сбора»: сессия начнётся сама, когда отряд собран; пульт — в новой вкладке
            return ritual_launch(cid, request.form)
        flash(session_begin(cid, request.form), "ok")
    elif request.form.get("action") == "stop":
        ses = running_session(cid)
        if ses:
            cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
            if cb and request.form.get("end_combat"):   # бой и сессию — одной кнопкой
                snap = Snapshot().combat(cid)
                end_combat_ac(cid, snap)
                ended = combat_end_data(cid, cb)
                finish_combat_report(cid, cb)
                clock = combat_time(cid, cb, snap)        # часы мира идут вперёд на длину боя (turntables/clock_effects.py)
                c_wt = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
                db.execute("DELETE FROM combats WHERE id = ?", (cb["id"],))
                log_event(cid, [f"⚔ Бой завершён (раундов: {cb['round']})"] + ground_left(cid, cb) + clock, kind="combat", undo=snap.dump())
                log_event(cid, f"■ {session_zero.session_event(ses['number'], 'finished')} концом боя", kind="session")
                fx_event(cid, "combat-end", **ended)
            else:
                log_event(cid, "■ " + session_zero.session_event(ses["number"], "finished"), kind="session")
            chapter_save(ses["id"], request.form)       # день следующей встречи и фраза-тизер из окна «Завершить сессию»
            fx_event(cid, "session-end", **chapter_end(db.execute("SELECT * FROM sessions WHERE id = ?", (ses["id"],)).fetchone()))
            db.execute("UPDATE sessions SET status = 'finished', finished_at = ? WHERE id = ?", (now(), ses["id"]))
            if c_wt is not None:
                db.execute("UPDATE sessions SET world_end = ? WHERE id = ?", (c_wt, ses["id"]))
            db.commit()
            flash(session_zero.session_event(ses["number"], "finished") + ".", "ok")
            return redirect(url_for("session_edit", cid=cid, sid=ses["id"], draft=1))
    db.commit()
    return redirect(url_for("party", cid=cid))


@app.route("/campaign/<int:cid>/players-act", methods=["POST"])
@admin_required
def players_act_toggle(cid):
    c = get_campaign(cid)
    value = 0 if c["players_act"] else 1
    get_db().execute("UPDATE campaigns SET players_act = ? WHERE id = ?", (value, cid))
    bump(cid)       # у игроков страница сразу перерисуется с кнопками или без
    log_event(cid, "Мастер разрешил игрокам самим вносить действия своих персонажей" if value
              else "Мастер снова вносит все действия сам (игрокам — только просмотр)", kind="setting")
    get_db().commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True, players_act=bool(value))
    return redirect(url_for("party", cid=cid))


@app.route("/campaign/<int:cid>/note", methods=["POST"])
@admin_required
def log_note(cid):
    get_campaign(cid)
    text = " ".join(request.form.get("text", "").split())[:600]
    if text:
        log_event(cid, "✎ " + text, kind="note", gm_only=bool(request.form.get("gm_only")))
        get_db().commit()
    return redirect(safe_next(request.form.get("next")) if request.form.get("next") else url_for("party", cid=cid))


def last_undoable(cid):
    return get_db().execute("SELECT * FROM log_entries WHERE campaign_id = ? AND undo IS NOT NULL AND undone = 0"
                            " ORDER BY sort DESC LIMIT 1", (cid,)).fetchone()


@app.route("/campaign/<int:cid>/undo", methods=["POST"])
@login_required
def undo_last(cid):
    c = get_campaign(cid)
    e = last_undoable(cid)
    if e is None:
        flash("Отменять нечего.", "error")
    elif not is_admin() and (e["user_id"] != current_user()["id"] or not players_can_act(c)):       # как кнопка на «Отряде»: своё и пока игроки сами вносят данные
        abort(403)
    else:
        if not e["gm_only"]:
            notify_changed(e["undo"], [f"↶ Отменено: {e['text']}"])   # до отката: снимок ещё отличается от текущего
        after = capture_like(e["undo"])
        restore_snapshot(e["undo"])
        if get_db().execute("SELECT 1 FROM loot_deals WHERE campaign_id=?", (cid,)).fetchone():
            row = get_db().execute("SELECT data FROM loot_deals WHERE campaign_id=?", (cid,)).fetchone()
            if json.loads(row["data"])["pool"] != deal_pool(cid):
                deal_open(cid)
        get_db().execute("UPDATE log_entries SET undone = 1, redo = ? WHERE id = ?", (after, e["id"]))
        log_event(cid, f"↶ Отменено: {e['text']}", kind="undo", gm_only=bool(e["gm_only"]), private_to=e["private_to"])
        get_db().commit()
        flash(f"Отменено: {e['text']}", "ok")
    return redirect(safe_next(request.form.get("next")) if request.form.get("next") else url_for("party", cid=cid))


def last_redoable(cid):
    """Отменённое действие, которое можно вернуть: последнее отменённое (отмены идут с конца — повтор с самого раннего)."""
    return get_db().execute("SELECT * FROM log_entries WHERE campaign_id = ? AND undone = 1 AND redo IS NOT NULL"
                            " ORDER BY sort LIMIT 1", (cid,)).fetchone()


@app.route("/campaign/<int:cid>/redo", methods=["POST"])
@login_required
def redo_last(cid):
    c = get_campaign(cid)
    e = last_redoable(cid)
    if e is None:
        flash("Повторять нечего.", "error")
    elif not is_admin() and (e["user_id"] != current_user()["id"] or not players_can_act(c)):
        abort(403)
    else:
        if not e["gm_only"]:
            notify_changed(e["undo"], [f"↷ Повторено: {e['text']}"])
        restore_snapshot(e["redo"])
        get_db().execute("UPDATE log_entries SET undone = 0, redo = NULL WHERE id = ?", (e["id"],))
        log_event(cid, f"↷ Повторено: {e['text']}", kind="undo", gm_only=bool(e["gm_only"]), private_to=e["private_to"])
        get_db().commit()
        flash(f"Повторено: {e['text']}", "ok")
    return redirect(safe_next(request.form.get("next")) if request.form.get("next") else url_for("party", cid=cid))


def log_rows(cid, session_number="all", limit=None, gm=None):
    gm = is_admin() if gm is None else gm
    sql = "SELECT l.*, u.username, u.is_admin AS user_admin FROM log_entries l LEFT JOIN users u ON u.id = l.user_id WHERE l.campaign_id = ?"
    params = [cid]
    if session_number == "none":
        sql += " AND l.session_number IS NULL"
    elif session_number != "all":
        sql += " AND l.session_number = ?"
        params.append(session_number)
    if not gm:
        sql += " AND l.gm_only = 0 AND (l.private_to IS NULL OR l.private_to = ?)"
        params.append(current_user()["id"] if current_user() else -1)
    sql += " ORDER BY l.sort DESC" + (f" LIMIT {int(limit)}" if limit else "")
    rows = get_db().execute(sql, params).fetchall()
    return rows if limit else rows[::-1]


@app.route("/campaign/<int:cid>/log")
@admin_required
def log_view(cid):
    c = get_campaign(cid)
    numbers = [r[0] for r in get_db().execute(
        "SELECT DISTINCT session_number FROM log_entries WHERE campaign_id = ? AND session_number IS NOT NULL"
        " ORDER BY session_number", (cid,))]
    sel = request.args.get("session", str(numbers[-1]) if numbers else "all")
    key = int(sel) if sel.isdigit() else sel
    archives = get_db().execute("SELECT id, title FROM log_archives WHERE campaign_id = ? ORDER BY id DESC", (cid,)).fetchall()
    rows = log_rows(cid, key)
    total = len(rows)
    # на странице — все строки сессии: фильтры «Кто», вид и поиск работают сразу, без перезагрузки (10.15);
    # не подходящие под фильтр из адреса приходят скрытыми
    shown, flt = filter_log(rows, request.args)
    shown = {r["id"] for r in shown}
    kind_n = {}
    for r in rows:
        kind_n[r["kind"]] = kind_n.get(r["kind"], 0) + 1
    rows = rows[::-1]
    pcs = load_characters("c.campaign_id = ?", (cid,))
    who = [ch["name"] for ch in pcs] +           [r["name"] for r in get_db().execute("SELECT name FROM npcs WHERE campaign_id = ? ORDER BY name COLLATE NOCASE", (cid,))]
    return render_template("log.html", c=c, rows=rows, shown=shown, total=total, numbers=numbers, sel=sel, archives=archives,
                           flt=flt, who_options=who, kinds=[(k, n, kind_n.get(k, 0)) for k, n in LOG_KINDS], chars=pcs)


# Виды строк лога — для фильтра «Что»
LOG_KINDS = [("combat", "Бой"), ("action", "Действия"), ("track", "Хиты, ячейки, ресурсы"), ("check", "Проверки"),
             ("item", "Снаряжение и деньги"), ("rest", "Отдых"), ("levelup", "Уровни"), ("scene", "НПС и сцена"),
             ("session", "Сессии"), ("note", "Заметки"), ("undo", "Отмены"), ("setting", "Настройки"), ("pc", "Персонажи"),
             ("info", "Прочее")]


def filter_log(rows, args):
    """Фильтр лога: who — имя героя или НПС (ищется в тексте), kind — вид строки, q — любой текст."""
    flt = {k: (args.get(k) or "").strip() for k in ("who", "kind", "q")}
    if flt["kind"]:
        rows = [r for r in rows if r["kind"] == flt["kind"]]
    for k in ("who", "q"):
        if flt[k]:
            needle = flt[k].casefold()
            rows = [r for r in rows if needle in r["text"].casefold()]
    return rows, flt


@app.route("/campaign/<int:cid>/log/insert", methods=["POST"])
@admin_required
def log_insert(cid):
    db = get_db()
    get_campaign(cid)
    after = db.execute("SELECT * FROM log_entries WHERE id = ? AND campaign_id = ?",
                       (int_field("after", 0, 0, 10**9), cid)).fetchone()
    text = " ".join(request.form.get("text", "").split())[:600]
    if after is None or not text:
        abort(400)
    nxt = db.execute("SELECT MIN(sort) FROM log_entries WHERE campaign_id = ? AND sort > ?", (cid, after["sort"])).fetchone()[0]
    sort = (after["sort"] + nxt) / 2 if nxt is not None else after["sort"] + 1
    t = request.form.get("time", "").strip()
    if not re.fullmatch(r"\d{1,2}:\d{2}(:\d{2})?", t):
        t = after["ts"][11:19]
    if len(t) == 5:
        t += ":00"
    ts = after["ts"][:10] + " " + t.zfill(8)
    db.execute("INSERT INTO log_entries (campaign_id, session_number, ts, sort, kind, text, user_id, gm_only, inserted)"
               " VALUES (?, ?, ?, ?, 'note', ?, ?, ?, 1)",
               (cid, after["session_number"], ts, sort, text, current_user()["id"], int(bool(request.form.get("gm_only")))))
    bump(cid)
    db.commit()
    return redirect(url_for("log_view", cid=cid, session=request.form.get("session", "all")) + f"#e{after['id']}")


@app.route("/campaign/<int:cid>/log/<int:eid>/delete", methods=["POST"])
@admin_required
def log_delete(cid, eid):
    db = get_db()
    db.execute("DELETE FROM log_entries WHERE id = ? AND campaign_id = ? AND inserted = 1", (eid, cid))
    db.commit()
    return redirect(url_for("log_view", cid=cid, session=request.form.get("session", "all")))


def log_text(c, rows, title):
    lines = [title, ""]
    for r in rows:
        mark = " [добавлено позже]" if r["inserted"] else ""
        mark += " [отменено]" if r["undone"] else ""
        mark += " [скрыто от игроков]" if r["gm_only"] else ""
        sess = f"С{r['session_number']} " if r["session_number"] is not None else ""
        lines.append(f"{r['ts']}  {sess}{r['text']}{mark}")
    return "\n".join(lines) + "\n"


@app.route("/campaign/<int:cid>/log.txt")
@admin_required
def log_export(cid):
    c = get_campaign(cid)
    sel = request.args.get("session", "all")
    rows, flt = filter_log(log_rows(cid, int(sel) if sel.isdigit() else sel), request.args)
    note = ", ".join(v for v in (flt["who"], dict(LOG_KINDS).get(flt["kind"], ""), flt["q"] and f"«{flt['q']}»") if v)
    lines = [log_text(c, rows, f"{campaign_title(c)} — лог" + (f", сессия {sel}" if sel.isdigit() else "")
                      + (f" (фильтр: {note})" if note else ""))]
    name = f"log-{cid}-{sel}.txt"
    return app.response_class(lines[0], mimetype="text/plain; charset=utf-8",
                              headers={"Content-Disposition": f"attachment; filename={name}"})


@app.route("/campaign/<int:cid>/log/public", methods=["POST"])
@admin_required
def log_public_toggle(cid):
    c = get_campaign(cid)
    get_db().execute("UPDATE campaigns SET log_public = ? WHERE id = ?", (0 if c["log_public"] else 1, cid))
    bump(cid)
    get_db().commit()
    if request.headers.get("X-Requested-With") == "fetch":      # переключатель в «Отряде» — без перезагрузки страницы
        return jsonify(ok=True, log_public=not c["log_public"])
    return redirect(url_for("party", cid=cid) + "#log")


@app.route("/campaign/<int:cid>/log/clear", methods=["POST"])
@admin_required
def log_clear(cid):
    """Очищает лог кампании; по желанию сначала сохраняет его копию в архив (дата, время, сессии в названии)."""
    c = get_campaign(cid)
    db = get_db()
    rows = log_rows(cid, "all", gm=True)
    if not rows:
        flash("Лог и так пуст.", "ok")
        return redirect(safe_next(request.form.get("next")) if request.form.get("next") else url_for("party", cid=cid))
    if request.form.get("mode") == "save":
        nums = sorted({r["session_number"] for r in rows if r["session_number"] is not None})
        ses_names = []
        for n in nums:
            s = db.execute("SELECT title FROM sessions WHERE campaign_id = ? AND number = ? ORDER BY id LIMIT 1", (cid, n)).fetchone()
            ses_names.append(session_zero.session_name(n) + (f" «{s['title']}»" if s and s["title"] else ""))
        title = f"{now()[:16].replace('T', ' ')} — " + (", ".join(ses_names) if ses_names else "вне сессий")
        db.execute("INSERT INTO log_archives (campaign_id, title, text, created_at) VALUES (?, ?, ?, ?)",
                   (cid, title, log_text(c, rows, f"{campaign_title(c)} — {title}"), now()))
    db.execute("DELETE FROM log_entries WHERE campaign_id = ?", (cid,))
    bump(cid)
    db.commit()
    flash("Лог сохранён в архив и очищен." if request.form.get("mode") == "save" else "Лог очищен.", "ok")
    return redirect(safe_next(request.form.get("next")) if request.form.get("next") else url_for("party", cid=cid))


@app.route("/log/archive/<int:aid>", methods=["GET", "POST"])
@admin_required
def log_archive(aid):
    db = get_db()
    a = db.execute("SELECT * FROM log_archives WHERE id = ?", (aid,)).fetchone()
    if a is None:
        abort(404)
    if request.method == "POST":
        db.execute("DELETE FROM log_archives WHERE id = ?", (aid,))
        db.commit()
        flash("Сохранённый лог удалён.", "ok")
        return redirect(url_for("log_view", cid=a["campaign_id"]))
    fname = "log " + re.sub(r"[^\w\- .,«»]+", "_", a["title"]) + ".txt"
    from urllib.parse import quote
    return app.response_class(a["text"], mimetype="text/plain; charset=utf-8",
                              headers={"Content-Disposition": f"attachment; filename=log-{aid}.txt; filename*=UTF-8''{quote(fname)}"})


@app.route("/campaign/<int:cid>/log/recap/<int:number>")
@admin_required
def log_recap(cid, number):
    """Открывает редактор сессии с черновиком рекапа из лога. Записи о сессии, если её ещё нет, здесь не появляется:
    её создаёт «Сохранить» в редакторе. Простое открытие адреса ничего не меняет — его запросит и картинка в чужой записи."""
    get_campaign(cid)
    row = get_db().execute("SELECT id FROM sessions WHERE campaign_id = ? AND number = ? ORDER BY id LIMIT 1",
                           (cid, number)).fetchone()
    if row is None:
        return redirect(url_for("session_edit", cid=cid, number=number, draft=1))
    return redirect(url_for("session_edit", cid=cid, sid=row["id"], draft=1))


def recap_draft(cid, number):
    """Черновик рекапа: ключевые события сессии из лога. Рекап читают игроки, поэтому в него идут только общие строки:
    строк «только Мастеру» (хиты и КД врагов, спрятанные участники) и личных строк игроков в черновике нет."""
    keep = ("note", "session", "combat", "levelup", "rest", "action")
    keywords = ("без сознания", "погибает", "Бой", "уровень")
    out = []
    for r in log_rows(cid, number, gm=True):
        if r["undone"] or r["kind"] == "undo" or r["gm_only"] or r["private_to"]:
            continue
        if r["kind"] in keep or any(k in r["text"] for k in keywords):
            out.append(f"- {r['ts'][11:16]} — {r['text']}")
    return "\n".join(out)


# --------------------------------------------------------------------------
# Инвентарь
# --------------------------------------------------------------------------
COINS = [("pp", "пм"), ("gp", "зм"), ("ep", "эм"), ("sp", "см"), ("cp", "мм")]


def load_items(chid, kind="pc"):
    rows = get_db().execute("SELECT * FROM items WHERE owner_kind = ? AND owner_id = ? ORDER BY sort, id",
                            (kind, chid)).fetchall()
    out = []
    for r in rows:
        it = dict(r)
        it["data"] = json.loads(r["data"] or "{}")
        out.append(it)
    if kind == "pc":
        boons.bless_items(get_db(), chid, out)          # оружие, которое усилил дар
    for it in out:
        it["summary"] = inventory.summary(it)
        it["kind_name"] = inventory.KIND_NAMES.get(it["kind"], "")
    return out


def get_item(iid):
    row = get_db().execute("SELECT * FROM items WHERE id = ?", (iid,)).fetchone()
    if row is None or row["owner_kind"] != "pc":
        abort(404)
    ch = get_character(row["owner_id"])
    if not can_edit(ch):
        abort(403)
    return row, ch


@app.route('/equipment/<ident>')
@login_required
def equipment_detail(ident):
    if ident in inventory.MAGIC:            # магический предмет — своя карточка справочника
        return redirect(url_for('ref_section', sec='magic', rid=ident))
    entry = starting_equipment.CATALOG.get(ident)
    if not entry: abort(404)
    name, kind, qty, weight, data = inventory.clean_item(MultiDict(inventory.catalog_form(entry['name'])))
    item = dict(name=name,kind=kind,data=data)
    return render_template('equipment_detail.html', entry=entry, kind=inventory.KIND_NAMES[kind],
                           summary=inventory.summary(item), props=inventory.PROP_NAMES)


def char_attacks(items, calc):
    """Атаки персонажа: оружие из инвентаря (с боевыми стилями и умениями) и особые атаки без предмета."""
    armed = [i for i in items if i["kind"] == "weapon" and i["data"].get("equipped")]
    out = [inventory.weapon_attack(i, calc, other_weapons=sum(1 for o in armed if o["id"] != i["id"]))
           for i in items if i["kind"] == "weapon"]
    return out + inventory.special_attacks(calc)


def end_combat_ac(cid, snap):
    """Turn-bound effects cannot outlive the combat whose turn IDs they use."""
    for row in get_db().execute('SELECT id FROM characters WHERE campaign_id=?',(cid,)).fetchall():
        state=load_char_state(row['id'])
        effects=state.get('ac_effects',[])
        kept=[e for e in effects if not e.get('until') and e.get('rounds') != 1]
        if kept != effects:
            snap.char(row['id'])
            state['ac_effects']=kept
            save_char_state(row['id'],state)


def character_ac(ch, state=None):
    state = dict(state if state is not None else load_char_state(ch['id']))
    aura, aura_how = auras.armor(ch, state)
    if state.get('form'):         # «Дикий облик» или «Превращение»: КД — зверя, и прибавки умений, которые включились с ним
        f, tied = state['form'], {f"{m.get('src')}#{m.get('sp')}"[:40] for m in state.get('marks') or [] if m.get('end') == 'wild'}
        plus = [e for e in state.get('ac_effects') or [] if e['key'] == 'custom' and e.get('source') in tied]
        ac = f['ac'] + sum(e['value'] for e in plus) + aura
        return {'value': str(ac), 'auto': ac, 'how': ''.join([f"облик «{f['name']}»: КД зверя"] + [f", {e['label']} {e['value']:+d}" for e in plus]) + aura_how, 'manual': False}
    effects = []
    for effect in state.get('ac_effects', []):
        source = effect.get('source', '')
        if source.startswith('pc:') and '#' not in source and effect['key'] in ac_effects.CONCENTRATION:
            try: source_state = state if int(source[3:]) == ch['id'] else load_char_state(int(source[3:]))
            except ValueError: continue
            spell = dnd_data.SPELLS_BY_ID[effect['key']]
            if (source_state.get('conc') or {}).get('spell') not in (spell['name'], spell['en']): continue
        elif source.startswith(('pc:', 'npc:', 'en:')) and '#' in source and not source.startswith(f"pc:{ch['id']}#") \
                and not live_ac({'marks': state.get('marks'), 'ac_effects': [effect]}, ch['campaign_id']):
            continue            # чужая концентрация кончилась: «Вуаль сумерек» союзника уже не держит
        effects.append(effect)
    state['ac_effects'] = effects
    items = load_items(ch['id'])
    auto, how = ac_effects.of_features(*inventory.armor_class(items, ch['calc'], state), ch['calc'], items)
    auto, how = auto + aura, how + aura_how
    manual = ch['data'].get('ac', '').strip()
    return {'value': manual or auto, 'auto': auto, 'how': how, 'manual': bool(manual)}


def ac_explain(ac):
    """Пояснение к КД: открывается по нажатию на число (как у хитов и костей хитов)."""
    if ac["manual"]:
        return explain.E("Класс доспеха", [["Указан вручную", ac["value"]], ["Автоматически", ac["auto"]]],
                         "Ручное значение с листа персонажа; автоматический расчёт показан для справки.")
    return explain.E("Класс доспеха", [["Расчёт", ac["how"]]])


def inventory_view(ch, editable):
    items = medkit_show(load_items(ch["id"]))
    if not is_admin():               # неопознанный предмет: без настоящего названия и свойств; проклятие — тайна Мастера
        for i in items:
            i["data"] = item_public_data(i["data"])
    calc = ch["calc"]
    st = load_char_state(ch["id"])
    ac_result = character_ac(ch, st)
    ac, ac_how = ac_result["auto"], ac_result["how"]
    attuned = sum(1 for i in items if i["data"].get("attuned"))
    weight = round(sum(i["weight"] * i["qty"] for i in items), 1)
    carry = next(a["score"] for a in calc["abilities"] if a["id"] == "str")
    rules = campaign_rules(ch["campaign_id"])         # Мастер решает, видят ли игроки вес и предупреждать ли о перегрузе
    carry_more, carry_why = inventory.carry_boost(calc)          # большой размер или «Мощное телосложение»: вдвое, как в блоке «Тело»
    carry *= rules["nums"]["carry"] * carry_more
    return {
        "items": items, "editable": editable,
        "groups": [(name, [i for i in items if i["kind"] == k]) for k, name in inventory.KINDS if any(i["kind"] == k for i in items)],
        "attacks": char_attacks(items, calc), "crit": rules["combat"]["crit"],
        "ac": ac, "ac_how": ac_how, "attuned": attuned, "attune_limit": inventory.attunement_limit(calc, rules["attune_base"]), "attune_base": rules["attune_base"],
        "weight": weight, "carry": carry, "carry_mul": rules["nums"]["carry"], "carry_boost": carry_more, "carry_why": carry_why,
        "carry_how": f"Сила × {rules['nums']['carry']}" + (f" × {carry_more}" if carry_more > 1 else ""), "weight_show": is_admin() or rules["weight_show"], "overload": rules["weight_warn"] and weight > carry,
        "coins": [(k, label, st.get("coins", {}).get(k, 0)) for k, label in COINS],
    }


def hero_only(ch):
    """Кому видна строка лога о скрытом у героя (вещи, деньги): владельцу и Мастеру; у героя без игрока — одному Мастеру.
    Подставляется в log_event: log_event(..., **hero_only(ch))."""
    return {"private_to": ch["owner_id"], "gm_only": not ch["owner_id"]}


def item_log(ch, text, snap, public=False):
    """Строка о вещах и деньгах героя. Чужое снаряжение — тайна: строку видят владелец
    и Мастер. public — то, что и так происходит при всех: вещь легла в общую добычу."""
    log_event(ch["campaign_id"], f"{ch['name']}: {text}", kind="item", undo=snap.dump(), **({} if public else hero_only(ch)))


def item_back(ch, error=None, ok=None):
    """Ответ после действия с предметом. С листа — назад к «Снаряжению» (сообщение — плашкой);
    из «Отряд → Герой» (static/hero-inv.js, fetch) — JSON: блок там перерисовывается сам, сообщение — всплывашкой."""
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=not error, error=error or "", message=ok or "")
    if error:
        flash(error, "error")
    elif ok:
        flash(ok, "ok")
    return redirect(url_for("character_view", cid=ch["id"]) + "#inventory")


PLAY_GROUPS = (("use", "Под рукой"), ("worn", "Надето"), ("bag", "В сумке"))


def inventory_play(inv):
    """«Отряд → Герой»: предметы из inventory_view(), разложенные для игры за столом — что тратится (расходники,
    боеприпасы, заряды, свет), что надето или настроено, что лежит в сумке. Это те же записи, что на листе: остаток один.
    У оружия — готовые цифры атаки (char_attacks), у свитков и источников света — свои значки."""
    from turntables import magic_items
    from turntables.items_plus import light_minutes
    atk = {a["id"]: a for a in inv["attacks"]}
    groups = {k: [] for k, _ in PLAY_GROUPS}
    for i in inv["items"]:
        d, low = i["data"], i["name"].lower()
        it = dict(i, atk=atk.get(i["id"]), light=light_minutes(i["name"]))
        it["icon"] = ("u-torch" if it["light"] else "u-scroll" if "свит" in low
                      else {"weapon": "u-combat", "armor": "u-shield", "shield": "u-shield", "consumable": "u-potion",
                            "magic": "u-magic", "treasure": "u-gem", "ammo": "u-combat", "tool": "u-wrench",
                            "gear": "u-backpack"}.get(i["kind"], "u-chest"))
        if i["kind"] in ("consumable", "ammo") or d.get("charges_max") or it["light"] or magic_items.daily(d):
            groups["use"].append(it)
        elif d.get("equipped") or d.get("attuned"):
            groups["worn"].append(it)
        else:
            groups["bag"].append(it)
    return [(k, title, groups[k]) for k, title in PLAY_GROUPS if groups[k]]


TOAST_TTL = 180   # секунд
FX_TTL = 90       # секунд: столько событие для анимации ждёт тех, кто ещё не открыл страницу
FX_MOMENTS = ("crit-hit", "tv-nat20", "tv-nat1", "tv-session-start", "shape-enter", "shape-revert", "tv-shock", "tv-wound", "lyc-turn", "lyc-back", "valhalla")      # сцены одного мгновения (static/fx-moments.js): опоздавшим их показывать поздно
FX_MOMENT_TTL = 20              # секунд: столько ждёт сцена мгновения
FX_MOMENT_SQL = (" AND (kind NOT IN (%s) OR created_at >= datetime('now', 'localtime', '-%d seconds'))"
                 % (", ".join("'%s'" % k for k in FX_MOMENTS), FX_MOMENT_TTL))


def fx_event(cid, kind, /, **data):
    """Анимация у всех участников кампании (static/fx.js, FX.SCENES): session-start, session-end, initiative, combat-end,
    short-rest, rest-done, long-rest, loot, travel. Каждое устройство показывает её один раз. Ключ gm в data получает
    только Мастер (turntables/fx_table.py, fx_rows).
    Вид с приставкой «tv-» (tv-level) — только для телевизора: игрокам и Мастеру /live его не отдаёт."""
    db = get_db()
    data = hero_scrub(cid, data)       # загадка: turntables/hero_veil.py
    if kind == "loot":
        notify_campaign(cid, "В общей добыче новые находки: " + data.get("sub", ""),
                        url_for("party", cid=cid) + "#loot")
    db.execute("DELETE FROM fx_events WHERE created_at < datetime('now', 'localtime', ?)", (f"-{FX_TTL * 4} seconds",))
    db.execute("INSERT INTO fx_events (campaign_id, kind, data, created_at) VALUES (?, ?, ?, ?)",
               (cid, kind, json.dumps(data, ensure_ascii=False), now()))


def notify_owner(ch, text, url="", auto=False):
    """Всплывающее уведомление владельцу героя, если его правит кто-то другой (обычно Мастер).
    auto — пересказ строки лога (notify_changed). За одно действие о герое приходит одно уведомление: если у действия
    есть своё («выдано: …», с подсказкой), строка лога его не дублирует, а пришедшая раньше — заменяется им."""
    me = current_user()
    if not ch["owner_id"] or (me and me["id"] == ch["owner_id"]):
        return
    who = "Мастер" if is_admin() else (me["username"] if me else "")
    body = (f"{who} изменил — " if who else "") + text[:400]
    sent = g.setdefault("owner_toasts", {})       # {(владелец, герой): ("auto" | "own", id уведомления)} — в пределах запроса
    key = (ch["owner_id"], ch["id"] if "id" in ch.keys() else None)
    kind, tid = sent.get(key, (None, None))
    if auto and kind == "own":
        return
    if not auto and kind == "auto":
        get_db().execute("UPDATE toasts SET text = ?, url = ? WHERE id = ?", (body, url, tid))
        sent[key] = ("own", tid)
        return
    tid = get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)",
                           (ch["owner_id"], body, url, now())).lastrowid
    sent[key] = ("auto" if auto else "own", tid)


@app.route("/character/<int:cid>/items", methods=["POST"])
@login_required
def item_add(cid):
    ch = get_character(cid)
    if not can_edit(ch):
        abort(403)
    name, kind, qty, weight, data = inventory.clean_item(request.form)
    if not name:
        return item_back(ch, "Укажите название предмета.")
    if data["srd"] in inventory.WEAPONS and "proficient" not in request.form and request.form.get("auto_prof"):
        data["proficient"] = inventory.proficient_with(data["srd"], ch["calc"])
    item_pic_take(request.form.get, data)
    food_aged(ch["campaign_id"], request.form, data)
    if hero_lock.locked(ch):
        return item_back(ch, ok=hero_lock.ask(ch, [{"op": "add", "name": name, "kind": kind, "qty": qty, "weight": weight, "data": data,
                                                    "unpack": bool(request.form.get("unpack") and packs_mod.contents_of(data))}]))
    if request.form.get("unpack") and packs_mod.contents_of(data):     # набор — сразу отдельными вещами
        return pack_add_unpacked(ch, qty, data)
    db = get_db()
    sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (cid,)).fetchone()[0] or 0) + 1
    iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at)"
                     " VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                     (cid, name, kind, qty, weight, json.dumps(data, ensure_ascii=False), sort, now())).lastrowid
    snap = Snapshot()
    snap._add(f"item:{iid}", None)          # отмена = удалить добавленный предмет
    item_log(ch, f"в инвентарь добавлено «{name}»" + (f" ×{qty}" if qty != 1 else ""), snap)
    db.commit()
    return item_back(ch)


@app.route("/item/<int:iid>", methods=["POST"])
@login_required
def item_edit(iid):
    row, ch = get_item(iid)
    db = get_db()
    snap = Snapshot().item(iid).char(ch["id"])
    action = request.form.get("action", "save")
    data = json.loads(row["data"] or "{}")
    error = None
    if action != "delete" and book_locked(data):          # название и вес книги — от самой книги, правит её Мастер
        return item_back(ch, "Книгу правят в её окне: откройте «Книги».")
    lock = hero_lock.locked(ch)            # согласованный герой: тратить и надевать можно, добавлять, править и убирать — через Мастера
    if action == "delete" and lock:
        return item_back(ch, ok=hero_lock.ask(ch, [{"op": "delete", "iid": iid, "name": row["name"]}]))
    if action == "delete":
        db.execute("DELETE FROM items WHERE id = ?", (iid,))
        item_log(ch, f"из инвентаря убрано «{row['name']}»", snap)
    elif action == "qty":
        delta = int(request.form.get("delta", "0") or 0)
        if lock and delta > 0:
            return item_back(ch, ok=hero_lock.ask(ch, [{"op": "qty", "iid": iid, "name": row["name"], "delta": delta}]))
        qty = max(0, row["qty"] + delta)
        db.execute("UPDATE items SET qty = ? WHERE id = ?", (qty, iid))
        item_log(ch, f"«{row['name']}» {'+' if delta > 0 else '−'}{abs(delta)} → {qty}", snap)
    elif action in ("equip", "attune"):
        key = "equipped" if action == "equip" else "attuned"
        if key == "attuned" and item_cursed_lock(row, data):          # от настройки на проклятый предмет не отказаться
            return item_back(ch, item_cursed_lock(row, data))
        if key == "attuned" and not data.get("attuned"):
            limit = inventory.attunement_limit(ch["calc"], campaign_rules(ch["campaign_id"])["attune_base"])
            if sum(1 for i in load_items(ch["id"]) if i["data"].get("attuned")) >= limit:
                return item_back(ch, attunement.refusal(limit))
        data[key] = not data.get(key)
        db.execute("UPDATE items SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), iid))
        verb = ("надевает / берёт в руки" if data[key] else "снимает") if key == "equipped" else             ("настраивается на" if data[key] else "прекращает настройку на")
        item_log(ch, f"{verb} «{row['name']}»", snap)
    elif data.get("unid") and not is_admin():          # неопознанный предмет игрок не правит — свойства знает Мастер
        error = "Свойства неопознанного предмета неизвестны. Сначала опознайте его."
    else:
        name, kind, qty, weight, new = inventory.clean_item(request.form, data)
        item_pic_take(request.form.get, new)
        food_aged(ch["campaign_id"], request.form, new)
        if name and is_admin() and request.form.get("for_all"):      # текст из справочника Мастер правит сразу у всех
            error = full_texts.item_for_all(db, row, data, name, new["notes"], current_user()["id"])
        if name and lock:
            was, now_ = hero_lock.snapshot_of(row), {"name": name, "kind": kind, "qty": qty, "weight": weight, "data": new}
            if was == now_:
                return item_back(ch)
            return item_back(ch, ok=hero_lock.ask(ch, [{"op": "edit", "iid": iid, "was": was, "now": now_}]))
        if name and not error:
            db.execute("UPDATE items SET name = ?, kind = ?, qty = ?, weight = ?, data = ? WHERE id = ?",
                       (name, kind, qty, weight, json.dumps(new, ensure_ascii=False), iid))
            item_log(ch, f"изменён предмет «{name}»", snap)
    save_char_state(ch["id"], load_char_state(ch["id"]))
    db.commit()
    return item_back(ch, error)


@app.route("/item/<int:iid>/deposit", methods=["POST"])
@login_required
def item_deposit(iid):
    """Перенос из личного инвентаря в добычу своей кампании; обе стороны отменяются вместе."""
    db = get_db()
    # Блокировка до чтения количества: два одновременных запроса не дублируют предмет.
    db.execute("BEGIN IMMEDIATE")
    row, ch = get_item(iid)
    get_campaign(ch["campaign_id"])
    try:
        qty = int(request.form.get("qty", ""))
    except (TypeError, ValueError):
        abort(400, "Укажите целое количество предметов.")
    if not 1 <= qty <= row["qty"]:
        abort(400, "Количество должно быть от 1 до остатка в инвентаре.")
    # Старая форма не должна случайно отправить только что отредактированный предмет.
    if request.form.get("expected_qty") != str(row["qty"]):
        abort(400, "Инвентарь изменился. Обновите страницу и повторите перенос.")
    snap = Snapshot().item(iid)
    data = json.loads(row["data"] or "{}")
    data.update(equipped=False, attuned=False, proficient=False)
    lid = db.execute(
        "INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ch["campaign_id"], row["name"], row["kind"], qty, row["weight"],
         json.dumps(data, ensure_ascii=False), now())).lastrowid
    snap._add(f"row:loot:{lid}", None)
    if qty == row["qty"]:
        db.execute("DELETE FROM items WHERE id = ?", (iid,))
    else:
        db.execute("UPDATE items SET qty = qty - ? WHERE id = ?", (qty, iid))
    text = f"в общую добычу положено «{row['name']}» ×{qty}"
    item_log(ch, text, snap, public=True)
    fx_event(ch["campaign_id"], "loot", sub=f"{row['name']} ×{qty}", **loot_card_one([(row["name"], row["kind"], qty, 0, data)]))
    notify_owner(ch, f"{ch['name']}: {text}", url_for("character_view", cid=ch["id"]) + "#inventory")
    if db.execute("SELECT 1 FROM loot_deals WHERE campaign_id=?", (ch["campaign_id"],)).fetchone():
        deal_open(ch["campaign_id"])
    db.commit()
    return item_back(ch, ok=f"«{row['name']}» ×{qty} теперь в общей добыче.")


@app.route("/character/<int:cid>/coins", methods=["POST"])
@login_required
def coins_edit(cid):
    ch = get_character(cid)
    if not can_edit(ch):
        abort(403)
    snap = Snapshot().char(cid)
    st = load_char_state(cid)
    before = dict(st.get("coins", {}))
    coins = {}
    for k, _ in COINS:
        try:
            coins[k] = max(0, min(10**7, int(request.form.get(k, "0") or 0)))
        except ValueError:
            coins[k] = before.get(k, 0)
    asked = hero_lock.coins_ask(ch, before, coins)      # денег стало больше — это решает Мастер; заплатить и разменять можно самому
    if asked:
        return item_back(ch, ok=asked)
    st["coins"] = coins
    save_char_state(cid, st)
    diff = [f"{label} {'+' if coins[k] - before.get(k, 0) > 0 else '−'}{abs(coins[k] - before.get(k, 0))}"
            for k, label in COINS if coins[k] != before.get(k, 0)]
    if diff:
        item_log(ch, "деньги: " + ", ".join(diff) + " → " + ", ".join(f"{coins[k]} {label}" for k, label in COINS if coins[k]), snap)
    get_db().commit()
    return item_back(ch)


# --------------------------------------------------------------------------
# Действия: кто, что, чем, по кому
# --------------------------------------------------------------------------
ECON_TEXT = {"action": "действием", "bonus": "бонусным действием", "reaction": "реакцией", "free": "", "attack": ""}   # attack — следующая атака того же действия «Атака»
EFFECTS = [("damage", "Урон"), ("heal", "Лечение"), ("temp", "Временные хиты"), ("none", "Без хитов")]


def npc_display(row):
    """Имя НПС так, как его видят игроки."""
    revealed = set(json.loads(row["revealed"] or "[]"))
    return row["name"] if "name" in revealed and row["listed"] else "???"


def lair_name(key, cid):
    """Название строки «Логово» в бою кампании по ключу участника, иначе None. Логово — действующее лицо окна «Действие»
    (его ход на инициативе 20), но не цель: в список участников оно не входит."""
    kind, _, ref = key.partition(":")
    row = get_db().execute("SELECT m.name, m.extra FROM combatants m JOIN combats b ON b.id = m.combat_id WHERE m.id = ? AND b.campaign_id = ?"
                           " AND m.kind = 'enemy'", (int(ref), cid)).fetchone() if kind == "en" and ref.isdigit() else None
    return row["name"] if row and "lair" in json.loads(row["extra"] or "{}") else None


def action_participants(c):
    """Все, на кого можно направить действие (и кто может действовать). Участников боя, спрятанных на поле, игрок не получает:
    в таблице боя их для него нет — нет и здесь, ни именем, ни ключом. Отряд (герои, спутники, напарники) не прячется."""
    cid, admin, db = c["id"], is_admin(), get_db()
    ses = running_session(cid)
    out, seen = [], set()
    hid = set() if admin else hidden_combatants(cid)
    hid_npc = {r["ref_id"] for r in db.execute("SELECT m.id, m.ref_id FROM combatants m JOIN combats b ON b.id = m.combat_id"
                                               " WHERE b.campaign_id = ? AND m.kind = 'npc'", (cid,)) if r["id"] in hid} if hid else set()
    for ch in load_characters("c.campaign_id = ?", (cid,)):
        if ch["status"] != "dead":
            out.append({"key": f"pc:{ch['id']}", "name": ch["name"], "group": "Отряд"})
            seen.add(f"pc:{ch['id']}")
    for r in db.execute("SELECT * FROM npcs WHERE campaign_id = ? ORDER BY name COLLATE NOCASE", (cid,)):
        own = pal_mine(r)
        name = r["name"] if admin or own else npc_display(r)
        if r["companion"] and pal_of(r) and pal_dead(r["id"]):          # погибший напарник: цель только для воскрешения, как и герой
            seen.add(f"npc:{r['id']}")
        elif r["companion"] and (admin or r["listed"] or own):
            out.append({"key": f"npc:{r['id']}", "name": name, "group": "Отряд"})
            seen.add(f"npc:{r['id']}")
        elif r["id"] in hid_npc:
            seen.add(f"npc:{r['id']}")
        elif r["in_scene"] and (admin or (r["listed"] and ses)):
            out.append({"key": f"npc:{r['id']}", "name": name, "group": "НПС в сцене"})
            seen.add(f"npc:{r['id']}")
    cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    if cb:
        for r in combat_order(cb["id"]):
            if r["id"] in hid and '"owner"' not in (r["extra"] or ""):        # спутник героя — из отряда, остальных спрятанных нет
                continue
            if r["kind"] == "enemy" and '"lair"' not in (r["extra"] or ""):     # логово — не цель
                out.append({"key": f"en:{r['id']}", "name": r["name"], "group": "Отряд" if '"owner"' in (r["extra"] or "") else "Враги в бою"})
            elif r["kind"] == "npc" and f"npc:{r['ref_id']}" not in seen:
                n = db.execute("SELECT * FROM npcs WHERE id = ?", (r["ref_id"],)).fetchone()
                if n:
                    out.append({"key": f"npc:{n['id']}", "name": n["name"] if admin else npc_display(n), "group": "В бою"})
    return out


# заклинания, возвращающие погибшего: с 1 хитом или с полными; «Возрождение» — только в первую минуту после смерти
RAISE_SPELLS = {"revivify": False, "raise-dead": False, "resurrection": True, "true-resurrection": True, "reincarnate": True,
                "wish": True}
DUST_RAISE = ("true-resurrection", "wish")        # после «Распада» (прах) поднимают только они


def raise_from_dead(db, cb, t_cb, spell, t_st, t_ctx, tkey, t_pub, label, notes):
    """Заклинание воскрешения на цель. True — погибший вернулся к жизни (другие эффекты действия к нему не применяются)."""
    if not ((tkey.startswith("pc:") or pal_by_key(tkey)) and (t_ctx.dead or (tracker.current_hp(t_st, t_ctx) == 0 and t_st["death"]["f"] >= 3))):
        notes.append(f"{t_pub}: «{label}» не сработало — цель не погибла.")
        return False
    if t_st.get("dust") and spell not in DUST_RAISE:
        notes.append(f"{t_pub}: «{label}» не сработало — от героя остался прах («Распад»). Поднять может только "
                     "«Истинное воскрешение» или «Исполнение желаний».")
        return False
    row = db.execute("SELECT extra FROM combatants WHERE id = ?", (t_cb,)).fetchone() if cb and t_cb else None
    extra = json.loads(row["extra"] or "{}") if row else {}
    died = extra.get("died_round")       # раунд гибели (строка боя); «Нетленные останки» останавливают счёт
    ago = (extra.get("repose_round") or cb["round"]) - died if died is not None else 0
    if spell == "revivify" and died is not None and ago >= 10:
        notes.append(f"{t_pub}: с гибели прошло {ago} р. — «{label}» помогает только в первую минуту "
                     "после смерти (10 раундов). Нужно «Оживление» или сильнее.")
        return False
    tracker.revive(t_st, t_ctx, notes, full=RAISE_SPELLS[spell])
    if spell == "reincarnate":
        notes.append(f"{t_pub}: новое тело — раса может измениться. Мастер бросает к100 по таблице «Реинкарнации» "
                     "или выбирает сам; поправьте расу на листе героя.")
    if tkey.startswith("pc:"):
        db.execute("UPDATE characters SET status = 'alive' WHERE id = ? AND status = 'dead'", (int(tkey[3:]),))
    if spell in ("raise-dead", "resurrection"):
        notes.append(f"{t_pub}: возвращение с того света — штраф −4 к броскам атаки, спасброскам и проверкам; "
                     "после каждого долгого отдыха он уменьшается на 1.")
    return True


def subject_by_key(key, cid, snap):
    """(state, ctx, save, gm_only, public_name, combatant_id) для участника действия."""
    db = get_db()
    kind, _, ref = key.partition(":")
    try:
        ref = int(ref)
    except ValueError:
        return None
    cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    def cbid(k, rid):
        if not cb:
            return None
        row = db.execute("SELECT id FROM combatants WHERE combat_id = ? AND kind = ? AND " +
                         ("id" if k == "enemy" else "ref_id") + " = ?", (cb["id"], k, rid)).fetchone()
        return row["id"] if row else None
    if kind == "pc":
        ch = next(iter(load_characters("c.id = ? AND c.campaign_id = ?", (ref, cid))), None)
        if not ch:
            return None
        snap.char(ch["id"])
        st = load_char_state(ch["id"])
        return st, char_ctx(ch), (lambda: save_char_state(ch["id"], st)), False, ch["name"], cbid("pc", ch["id"])
    if kind == "npc":
        row = db.execute("SELECT * FROM npcs WHERE id = ? AND campaign_id = ?", (ref, cid)).fetchone()
        if not row:
            return None
        snap.npc(ref)
        st = load_npc_state(ref)
        return st, npc_ctx(row), (lambda: save_npc_state(ref, st)), True, VEILED if veiled(cid, key) else npc_display(row), cbid("npc", ref)
    if kind == "en" and cb:
        row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (ref, cb["id"])).fetchone()
        if not row:
            return None
        st, ctx, save, gm = combatant_subject(row, {}, {}, snap)
        return st, ctx, save, True, VEILED if veiled(cid, key) else row["name"], row["id"]
    return None


PASSIVE_FEATURES = ("Увеличение характеристик", "Использование заклинаний", "Языки", "Тёмное зрение", "Скорость")


def char_abilities(ch):
    """Активные умения класса, выбранные варианты (приёмы, руны, опциональные умения…), черты расы и черты:
    [{name, desc, group, econ, econ_name, conc}] — для окна действия и концентрации. Пассивные умения (R26)
    остаются только в листе; econ — как применяется (действие, бонусное, реакция, особое)."""
    calc, out, seen = ch["calc"], [], set()

    def add(name, desc, group, meta=None, of=""):
        if of and name in seen and desc not in {o["src"] for o in out if o["name"] == name}:
            name = f"{name} ({of})"          # «Божественный канал» жреца и паладина
        if not name or name in seen or name.startswith(PASSIVE_FEATURES) and not (meta or {}).get("econ"):          # «как применяется» указано прямо — умение активное
            return
        text = rules_text.plain(desc or "")
        act = classes_data.activation(name, text, meta)
        if act == "passive":
            return
        seen.add(name)
        out.append({"name": name, "desc": text, "group": group, "econ": act, "econ_name": classes_data.ACT_NAMES[act],
                    "conc": bool(classes_data.CONC_RX.search(text)), "src": desc})
    pp = class_passport(ch)
    for p in (pp.get("parts") or [pp]) if pp else []:
        of = p["k"]["class_name"].lower() if pp.get("parts") else ""
        for f in p["features"]:
            add(f[1], f[2], f"Умения класса: {of}" if of else "Умения класса", f[3], of)
    for set_id, ids in (calc.get("chosen") or {}).items():
        spec = class_options.OPTIONS.get(set_id) or {}
        if spec.get("type") == "opt":
            for i in ids:
                it = spec["by_id"].get(i)
                if it:
                    add(it["name"], it.get("desc"), "Опциональные умения" if set_id.startswith("tce_") else spec["name"],
                        {"fx": it.get("fx")})
    for src in (calc["race"], calc["subrace"]):
        for t in (src or {}).get("traits") or []:
            add(t[0], t[1], "Черты расы")
    for ft in calc.get("feats") or []:
        add(ft.get("name"), ft.get("desc"), "Черты", {"fx": dnd_data.feat_fx(ft)})
    for x in boons.actions(ch):          # дары, которые применяют сами (turntables/boons.py)
        add(x["name"], x["desc"], boons.GROUP, {"fx": x["fx"], "econ": x["econ"]})
    for o in out:
        o.pop("src")
    return out


def conc_choices(ch, items=None):
    """Группы для выбора концентрации: [(группа, [{name, rounds}])] — заклинания с концентрацией, умения, которые
    сами её требуют, и магические предметы (R26: заклинания без концентрации и пассивные умения не предлагаются)."""
    spells = [sp for sp in ch["calc"]["spells"] if sp["castable"]]      # R24: не подготовленное не предлагается
    rnd = lambda sp: dnd_data.concentration_rounds(sp["duration"])
    groups = [("Заклинания с концентрацией", [{"name": sp["name"], "rounds": rnd(sp)} for sp in spells if sp["concentration"]])]
    by = {}
    for a in char_abilities(ch):
        if a["conc"]:
            by.setdefault(a["group"], []).append({"name": a["name"], "rounds": None})
    groups += list(by.items())
    items = load_items(ch["id"]) if items is None else items
    groups.append(("Предметы", [{"name": i["name"], "rounds": None} for i in items if i["kind"] == "magic"]))
    return [(g, lst) for g, lst in groups if lst]


def spell_ways(ch, st=None):
    """Способы накладывания заклинаний героя с состоянием счётчиков: {id заклинания: [способ]}.
    Способ — как в dnd_data.cast_way плюс res_name, cur, max (счётчик из трекера или его заготовка) и text —
    подпись для выбора: «за 2 единицы чародейства (осталось 5 из 7)», «Фирменное заклинание: Огненный шар (1 из 1)»."""
    st = st or load_char_state(ch["id"])
    have = {r["key"]: r for r in st["resources"] if r.get("key")}
    presets = {p[0]: p for p in dnd_data.resource_presets(ch["data"], ch["calc"])}
    out = {}
    for sp in ch["calc"]["spells"]:
        ways = []
        for w in sp.get("ways") or []:
            w = dict(w)
            if w["res"]:
                p, r = presets.get(w["res"]), have.get(w["res"])
                if not p and not r:
                    continue          # счётчика у героя нет (умение ещё не получено) — способа тоже нет
                w["res_name"] = (r or {}).get("name") or p[1]
                w["max"] = p[2] if p else r["max"]
                w["cur"] = min(r["cur"], w["max"]) if r else w["max"]
                own = w["res"] not in dnd_data.RES_UNITS
                w["text"] = (f"{w['res_name']} — " + ("ячейкой договора, " if w["slot"] == "pact" else "без ячейки, ") if own
                             else f"{w['label']} — {w['res_name']}, ") + f"осталось {w['cur']} из {w['max']}"
            else:
                w["text"] = w["label"]
            if w.get("note"):
                w["text"] += f" ({w['note']})"
            ways.append(w)
        out[sp["id"]] = ways
    return out


def is_hd(key):
    """Счётчик ли это «Кости Хитов»: hd8 — сначала к8 (кость своего класса), hd — любая; ими платят умения своих классов."""
    return bool(key) and re.fullmatch(r"hd\d*", key) is not None


def hd_left(calc, st):
    """Сколько Костей Хитов осталось — всех видов вместе."""
    return sum(p["left"] for p in hit_dice_pools({"calc": calc}, st)) if calc else 0


def spend_resource(st, ctx, key, n):
    """Списывает n единиц счётчика по ключу (счётчик класса добавляется в трекер, если его там ещё нет).
    Возвращает (подпись траты, None) или (None, текст ошибки)."""
    if is_hd(key):
        left, die = hd_left(ctx.calc, st), int(key[2:] or 0)
        if left < n:
            return None, f"Кости Хитов: осталось {left}, нужно {n}."
        spent = [hit_die_spend({"calc": ctx.calc}, st, die) for _ in range(n)]
        return "Кость Хитов " + ", ".join(f"к{d}" for d in spent) + f", осталось {left - n}", None
    r = next((x for x in st["resources"] if x.get("key") == key), None)
    if r is None:
        p = next((x for x in ctx.presets if x[0] == key), None)
        if p is None:
            return None, "У героя нет нужного счётчика для этого способа."
        r = {"key": key, "name": p[1], "max": p[2], "cur": dnd_data.filled(p), "reset": p[3]}
        st["resources"].append(r)
    if r["cur"] < n:
        return None, f"«{r['name']}»: осталось {r['cur']}, нужно {n}."
    r["cur"] -= n
    more = subclass_mech.on_spend(st, ctx, key, n) if n > 0 else ""          # «Танец огня», «Разбухшее эго»: трата сама что-то включает
    return f"{r['name']} −{n}" + (f"; {more}" if more else ""), None


def monster_options(out, mon, ms, st):
    """Действия и заклинания статблока — в списки окна «Действие»: враг, спутник, напарник. ms — его колдовство (monster_spells)."""
    from turntables.action_win import monster_line
    for group, lst in (("", mon.get("actions")), ("легендарное: ", mon.get("legendary")),
                       ("бонусное: ", mon.get("bonus")), ("реакция: ", mon.get("reactions"))):
        for i, a in enumerate(lst or []):
            if a.get("n") in ("Мультиатака", "Multiattack") and not a.get("l") or monster_spells.is_list(lst, i):
                out["multi"] = out["multi"] or (a.get("d") or a.get("t") or "" if a.get("n") in ("Мультиатака", "Multiattack") else "")
                continue                         # список заклинаний — на вкладке «Заклинание»
            line, save, text = monster_line(a, mon.get("actions"))          # «Атака хвостом» дракона — числа его «Хвоста»
            dt = re.findall(r"\) ([а-яё ]+?)(?: плюс| ·|$)", line)
            out["monster_actions"].append({"name": group + (a.get("n") or "Действие"), "hint": line,
                                           "dtype": dt[0].strip() if dt else "",
                                           "econ": {"": "action", "бонусное: ": "bonus", "реакция: ": "reaction"}.get(group, "free"),
                                           "save": save, "text": text})   # «Дыхание»: спасбросок по области; text — действие без чисел: «Телепортация»
    if ms and ms["spells"]:                # «Использование заклинаний», «Врождённое колдовство»
        out["spells"], out["slots"], out["spell_attack"] = monster_spells.cast_info(ms, st)
        out["mon_spells"] = ms


def actor_options(key, cid):
    """Чем может действовать участник: оружие, заклинания, расходники, ресурсы, ячейки."""
    kind, _, ref = key.partition(":")
    if kind != "pc":
        out = {"weapons": [], "spells": [], "items": [], "bag": [], "resources": [], "slots": [], "pact": None, "is_pc": False,
               "monster_actions": [], "statblock": None, "multi": ""}
        if kind == "en" and ref.isdigit():
            row = get_db().execute("SELECT monster, extra, state FROM combatants WHERE id = ?", (int(ref),)).fetchone()
            ex = json.loads(row["extra"] or "{}") if row else {}
            mon = ex.get("sb") or (bestiary.get(row["monster"], get_db()) if row and row["monster"] else None)          # sb — спутник со статблоком из листа героя
            if mon:
                out["statblock"] = companion_sheet(ex, row["monster"]) or url_for("bestiary_view", ref=row["monster"])
                monster_options(out, mon, monster_spells.parse(mon), tracker.normalize(json.loads(row["state"] or "{}")))
        elif kind == "npc":
            pal_options(out, key, cid)            # напарник: его статблок, умения класса, заклинания, счётчики
        return out
    ch = get_character(int(ref))
    tv = tracker_view(ch)
    items = load_items(ch["id"])
    ways = spell_ways(ch)
    form = load_char_state(ch["id"]).get("form")
    beast = bestiary.get(form["ref"], get_db()) if form else None
    return {
        "monster_actions": [dict(zip(("hint", "save", "text"), action_win.monster_line(x, beast["actions"])), name=x.get("n") or "Действие", dtype="", econ="action")
                            for x in (beast or {}).get("actions") or [] if x.get("n") not in ("Мультиатака", "Multiattack") or x.get("l")],
        "form": form,
        "is_pc": True, "ch": ch,
        "weapons": lyc_weapons(ch, char_attacks(items, ch["calc"])),
        # R24: только то, что можно наложить сейчас — заговоры, известные, подготовленные, «всегда подготовленные»,
        # заклинания умений и ритуалы из книги волшебника; остальная книга и неподготовленный список класса — нет
        "spells": [dict(sp, ways=ways[sp["id"]]) for sp in ch["calc"]["spells"] if sp["castable"]],
        "prep": ch["calc"].get("prep"), "prep_url": url_for("character_prepare", cid=ch["id"]),
        "items": [i for i in medkit_show(items) if (i["kind"] in ("consumable", "ammo", "magic", "gear", "other") or i["data"].get("charges_max")) and i["qty"] > 0],     # и оружие с зарядами: посохи
        # вся сумка — окну «Действие»: и доспех, и инструменты, и рубин; оружие без зарядов — во вкладке «Атака»
        "bag": [i for i in medkit_show(items) if i["qty"] > 0 and (i["kind"] != "weapon" or i["data"].get("charges_max"))],
        "resources": [r for r in tv["resources"] + tv["presets_new"] if r["cur"] > 0], "res_all": tv["resources"],
        "slots": [x for x in tv["slots"] if x["max"] - x["used"] > 0], "pact": tv["pact"],
        "spell_attack": dnd_data.innate_spell(ch["calc"]), "atk_minus": marks_mod.plain_mods(load_char_state(ch["id"]).get("marks"), "atk"),     # глазная гниль: −1 к атакам
        "abilities": char_abilities(ch), "conc_choices": conc_choices(ch, items),
    }


def can_act_key(key, c):
    if is_admin():
        return True
    kind, _, ref = key.partition(":")
    if kind == "en" and ref.isdigit():          # спутник героя: действует его владелец
        r = get_db().execute("SELECT * FROM combatants WHERE id = ?", (int(ref),)).fetchone()
        ch = companion_owner(c["id"], r) if r is not None else None
        return bool(ch and ch["owner_id"] == current_user()["id"] and players_can_act(c))
    if kind == "npc" and ref.isdigit():         # напарник: действует игрок, который его ведёт
        r = get_db().execute("SELECT * FROM npcs WHERE id = ? AND campaign_id = ?", (int(ref), c["id"])).fetchone()
        return bool(r is not None and pal_mine(r) and players_can_act(c))
    if kind != "pc" or not ref.isdigit():
        return False
    row = get_db().execute("SELECT owner_id, campaign_id FROM characters WHERE id = ?", (int(ref),)).fetchone()
    return bool(row and row["campaign_id"] == c["id"] and row["owner_id"] == current_user()["id"] and players_can_act(c))


@app.route("/campaign/<int:cid>/action", methods=["GET", "POST"])
@login_required
def action(cid):
    c = get_campaign(cid)
    actor_key = request.values.get("actor", "")
    if not can_act_key(actor_key, c):
        abort(403)
    if not is_admin():
        who = subject_by_key(actor_key, cid, Snapshot())
        if who and tracker.current_hp(who[0], who[1]) == 0:
            abort(403, "Персонаж без сознания и не может действовать.")
    back = safe_next(request.values.get("next")) if request.values.get("next") else url_for("party", cid=cid) + "#combat"
    parts = action_participants(c)
    names = {p["key"]: p["name"] for p in parts}
    actor_name = names.get(actor_key) or lair_name(actor_key, cid)      # логово действует само, но целью не бывает: в names его нет
    if not actor_name:
        abort(404)
    fallen = [{"key": f"pc:{ch['id']}", "name": ch["name"]}          # павшие — цели только для заклинаний воскрешения
              for ch in load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "dead"]
    fallen += [{"key": p["key"], "name": r["name"] if is_admin() or pal_mine(r) else npc_display(r)} for r, p in party_pals(cid)
               if pal_dead(r["id"]) and (is_admin() or r["listed"] or pal_mine(r))]
    opts = actor_options(actor_key, cid)
    if not opts["is_pc"] and not opts.get("pal"):            # у врагов и НПС нет листа заклинаний: заклинания, которые сайт применяет сам
        own = {sp["id"] for sp in opts["spells"]}           # и заклинания из статблока врага (turntables/monster_spells.py)
        opts["spells"] = opts["spells"] + [sp for sp in spell_npc_list() if sp["id"] not in own]
    if request.method == "GET":
        db = get_db()
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        econ, off_turn, ko_hp = {}, False, {}
        if cb:
            snap0 = Snapshot()
            subj = subject_by_key(actor_key, cid, snap0)
            cs0 = combat_state(cid) or {}
            # «Оглушить, а не убить» (1.30): хиты целей, которые видны этому человеку — галочка, только если удар доводит до 0
            ko_hp = {e["akey"]: (e["hp"] or 0) + (e.get("temp") or 0) for e in cs0.get("entries") or []
                     if e.get("hp_visible") and e.get("hp") is not None}
            if subj and subj[5]:
                econ = json.loads(db.execute("SELECT econ FROM combatants WHERE id = ?", (subj[5],)).fetchone()["econ"] or "{}")
                cur = cs0.get("current")
                off_turn = bool(cur and cur["id"] != subj[5])     # не свой ход — значит, реакция (атака по возможности и т. п.)
        last = db.execute("SELECT label, data FROM last_actions WHERE campaign_id = ? AND actor = ?",
                          (cid, actor_key)).fetchone()
        mh = request.args.get("mh", "") if cb and mark_pending(cid, actor_key, request.args.get("mh")) else ""      # удар вслед помеченному
        for w in opts["weapons"]:              # «Оружие дыхания» и подобное: не бросок атаки, а спасбросок целей
            w["save"] = action_weapon_save(w)
        cast_mod = action_cast_numbers(opts)   # модификатор заклинателя — прибавку к лечению считает сайт
        me_st = (subject_by_key(actor_key, cid, Snapshot()) or [{}])[0]
        conc_name = str((me_st.get("conc") or {}).get("spell") or "")
        conc_sp = next((sp for sp in opts["spells"] if sp["name"].lower() == conc_name.lower()), None)
        fired = next((dict(m, sp=sp["name"]) for sp in opts["spells"] for m in [combat_spell_adds.fired(me_st, sp)] if m), None) if off_turn or request.args.get("paid") == "1" else None
        sa_st = load_char_state(opts["ch"]["id"]) if opts.get("is_pc") and (opts["ch"]["calc"].get("fx") or {}).get("spell_add") else None
        return render_template("action.html", c=c, mh=mh, mh_name=names.get(request.args.get("t", ""), "") if mh else "", actor_key=actor_key, actor_name=actor_name, parts=parts,
                               fallen=fallen, raise_spells=list(RAISE_SPELLS) + list(spell_fallen_only), spell_auto=spell_hints, contagion_ills=contagion.ILLS,
                               actor_conc=conc_name, fired=fired, conc_level=combat_spell_adds.held_level(me_st, conc_sp),
                               last={"label": last["label"], "data": last_action_data(last["data"], names)} if last else None,
                               opts=opts, econ=econ, in_combat=bool(cb), off_turn=off_turn, back=back, paid=request.args.get("paid") == "1" and bool(econ.get("reaction")), effects=EFFECTS, ko_hp=ko_hp,
                               chain=request.args.get("chain", "") if re.fullmatch(r"\d/\d", request.args.get("chain", "")) else "",
                               damage_types=inventory.DAMAGE_TYPES, conditions=dnd_data.CONDITIONS, env_sources=fx_hits.ENV, melee_moves=fx_hits.MELEE,
                               abilities=dnd_data.ABILITIES, econ_slots=ECON, ac_specs=ac_effects.SPECS,
                               ac_features=ac_effects.ACTION_FEATURES, spells_json=[{"id": sp["id"], "name": sp["name"], "en": sp.get("en", ""), "kind": spell_kind_of(sp["id"]) if opts.get("is_pc") else None, "level": sp["level"], **spell_aim_of(sp["id"]),
                                                              "conc": sp["concentration"], "time": sp["time"],
                                                              "ritual_only": bool(sp.get("ritual_only")),
                                                              "ways": [{"id": w["id"], "text": w["text"], "slot": w["slot"],
                                                                        "left": w.get("cur"), "n": w["n"], "res": w["res"], "econ": w.get("econ", ""), "lv": w.get("lv", 0)} for w in sp["ways"]],
                                                              "rounds": dnd_data.concentration_rounds(sp["duration"]),
                                                              "gift": action_with_mod(opts, hero_gifts.nums(opts["ch"]["calc"], sp["id"], "gift", sa_st)) if opts.get("is_pc") else None,
                                                              "cls": action_with_mod(opts, hero_gifts.nums(opts["ch"]["calc"], sp["id"], "slot", sa_st)) if opts.get("is_pc") and (opts["ch"]["calc"].get("classes") or (opts["ch"]["calc"].get("fx") or {}).get("spell_add")) else None,
                                                              "adds": spell_adds(opts["ch"]["calc"], dnd_data.SPELLS_BY_ID[sp["id"]], spell_numbers_cast(sp["id"]), sa_st) if opts.get("is_pc") and (opts["ch"]["calc"].get("fx") or {}).get("spell_add") else pal_spell_adds(opts["pal"], dnd_data.SPELLS_BY_ID[sp["id"]], spell_numbers_cast(sp["id"])) if opts.get("pal") else [],
                                                              "crit": spell_can_crit(sp["id"], spell_numbers_cast(sp["id"])),
                                                              "keep": spell_save_keeps(sp["id"], spell_numbers_cast(sp["id"])),
                                                              "nums": spell_marks_homebrew.hd_nums(sp["id"], spell_numbers_cast(sp["id"]), opts["ch"]["calc"] if opts.get("is_pc") else None),
                                                              "mm": metamagic_fits(sp, spell_numbers_cast(sp["id"])) if opts.get("is_pc") else []}
                                                             for sp in opts["spells"]],
                               caster_level=opts["ch"]["calc"]["level"] if opts.get("is_pc") else (opts.get("mon_spells") or {}).get("level") or 1,
                               cast_mod=cast_mod, foe_cast=cast_offer(cid, actor_key) if cb and any(sp["id"] == "counterspell" for sp in opts["spells"]) else None, side=next((p["group"] for p in parts if p["key"] == actor_key), ""))
    f = request.form
    db = get_db()
    snap = Snapshot().combat(cid)
    actor = subject_by_key(actor_key, cid, snap)
    if not actor:
        abort(404)
    a_st, a_ctx, a_save, a_gm, a_pub, a_cb = actor
    hid = hidden_combatants(cid)
    veils = {k: v for k, v in names.items() if veiled(cid, k, hid)} if hid else {}      # кого в этой записи игрокам не называют: ключ → имя для Мастера
    names = {k: VEILED if k in veils else v for k, v in names.items()}
    if opts.get("pal"):
        tracker.sync_resources(a_st, a_ctx)          # счётчики напарника — в том же порядке, что в окне
    # чем цели отличались до заклинания: «Контрзаклинание» вернёт разницу (turntables/counterspell.py)
    cast_before = cast_look(cid, [actor_key] + [k for k in f.getlist("target") if k in names]) if f.get("type") == "spell" and a_cb else {}
    def toi(v, d=0):
        try:
            return int(str(v).strip())
        except (TypeError, ValueError):
            return d
    kind = f.get("type", "other")
    label = " ".join(f.get("desc", "").split())[:150]
    feature_name = f.get('src_sel', '').removeprefix('src-feature=') if kind == 'feature' else ''
    feature_key = ac_effects.action_feature(feature_name, opts.get('abilities', [])) if f.get('src_sel', '').startswith('src-feature=') else ''
    ac_key = feature_key
    if kind == 'spell' and f.get('src_sel', '').startswith('src-spell='):
        candidate = f['src_sel'].removeprefix('src-spell=')
        if candidate in ac_effects.SPECS and candidate in {sp['id'] for sp in opts['spells']}:
            ac_key = candidate
    ac_roll = None
    if ac_key == 'defensive-duelist':
        ac_roll = 2 + (opts['ch']['calc']['level'] - 1) // 4
    elif ac_key == 'glorious-defense':
        ac_roll = max(1, next(dnd_data.mod(a['score']) for a in opts['ch']['calc']['abilities'] if a['id'] == 'cha'))
    elif ac_key and ac_effects.SPECS[ac_key][1] is None:
        try:
            ac_roll = int(f.get('ac_roll', ''))
        except (TypeError, ValueError):
            ac_roll = None
        if ac_roll is None or not 1 <= ac_roll <= 30:
            flash('Укажите выпавший бонус КД от 1 до 30.', 'error')
            return redirect(url_for('action', cid=cid, actor=actor_key, next=request.values.get('next')))
    spends, problems = [], []
    # --- траты: ячейка, ресурс, предмет ---
    slot = f.get("slot", "")
    src_spell = f.get("src_sel", "").removeprefix("src-spell=") if kind == "spell" else ""
    if slot and any(sp["id"] == src_spell and sp.get("ritual_only") for sp in opts["spells"]):
        # R24: заклинание в книге, но не подготовлено — из книги его можно наложить только ритуалом, без ячейки
        problems.append("Это заклинание не подготовлено: из книги его можно наложить только ритуалом, без ячейки.")
        slot = ""
    # способ накладывания: трата привязана к заклинанию — свой счётчик, единицы чародейства,
    # ци; ячейка тратится, только если способ её требует
    cast_sp = next((sp for sp in opts["spells"] if sp["id"] == src_spell), None) if opts["is_pc"] and src_spell else None
    way = next((w for w in cast_sp["ways"] if w["id"] == f.get("cast_way")), None) if cast_sp and f.get("cast_way") else None
    gift_nums = hero_gifts.nums(opts["ch"]["calc"], src_spell, way and way["id"], load_char_state(opts["ch"]["id"])) if cast_sp else None
    if gift_nums:
        opts["spell_attack"] = gift_nums        # Сл и атака — от характеристики, с которой Мастер дал заклинание
    # повтор под своей концентрацией (следующий ход «Лунного луча»): заплачено при накладывании, круг — тот же
    # или подготовленное заклинание, которое сработало: ячейка ушла ещё при подготовке («fired» — метка, с которой открыли окно)
    any_sp = dnd_data.SPELLS_BY_ID.get(src_spell) if kind == "spell" and not slot and not f.get("conc") else None
    fired, holds = combat_spell_adds.fired(a_st, any_sp), bool(any_sp and any_sp["concentration"] and combat_spell_adds.held(a_st, any_sp))
    if fired and not holds and f.get("fired") != fired["id"]:
        fired = None
    again, fired_lv = bool(fired or holds), (fired or {}).get("lv") or 0
    again_lv = (fired_lv if fired else combat_spell_adds.held_level(a_st, any_sp)) if again else 0
    if fired:
        marks_mod.remove(a_st, fired["id"])
    if again:
        way = None
    if way and way["slot"] != "manual":
        if way["slot"] == "pact":
            slot = "pact"
        elif not way["slot"]:
            slot = ""
        elif not slot:
            problems.append(f"«{cast_sp['name']}» накладывается ячейкой: выберите, какой.")
        if way["res"] and not problems:
            spent, err = spend_resource(a_st, a_ctx, way["res"], way["n"])
            if err:
                problems.append(err)
            else:
                spends.append(spent)
    way_lv = (way or {}).get("lv") or 0          # заклинание монаха, усиленное лишними ци: круг без ячейки
    msp = next((sp for sp in opts["spells"] if sp["id"] == src_spell and sp.get("mon")), None) if not opts["is_pc"] and src_spell else None
    if msp and msp["mon"]["use"] != "slot":
        slot = ""                    # заклинание существа «неограниченно» или «N/день»: ячейка не тратится
        if msp["mon"]["use"] == "day" and not again:
            spent, err = monster_spells.spend_day(a_st, msp)
            (problems if err else spends).append(err or spent)
    if slot == "pact" and opts.get("pact"):
        if opts["pact"]["used"] >= opts["pact"]["count"]:
            problems.append("Ячейки договора закончились.")
        else:
            a_st["pact_used"] += 1
            spends.append(f"ячейка договора ({opts['pact']['level']} круг)")
    elif slot.isdigit() and (opts["is_pc"] or opts.get("mon_spells")):
        lvl = int(slot)                  # у врага-заклинателя ячейки из статблока, потраченные — в его состоянии боя
        free = next((x for x in (tracker_view(opts["ch"])["slots"] if opts["is_pc"] else opts["slots"]) if x["level"] == lvl), None)
        if not free or free["used"] >= free["max"]:
            problems.append(f"Нет свободных ячеек {lvl} круга.")
        else:
            a_st["slots_used"][str(lvl)] = a_st["slots_used"].get(str(lvl), 0) + 1
            spends.append(f"ячейка {lvl} круга")
    if cast_sp and not problems:             # магия крови: заклинание берёт ещё и кости хитов
        spell_blood(cast_sp, slot or str(fired_lv or ""), way, opts, a_st, a_ctx, spends, problems)
    meta = None
    if cast_sp and f.get("mm"):              # метамагия (turntables/metamagic.py): дальше действует форма с её поправками
        meta, m_problems, m_spends = metamagic_read(cid, opts, f, cast_sp, int(slot) if slot.isdigit() else opts["pact"]["level"] if slot == "pact" and opts.get("pact")
                                                    else again_lv or cast_sp["level"], a_st, a_ctx)
        f = meta["form"] if meta else f
        problems += m_problems
        spends += m_spends
    lay_on = False
    # «Ярость» варвара: запись умения включает её — с уроном и сопротивлениями, как переключатель в броске атаки
    raging = kind == "feature" and opts["is_pc"] and feature_name == "Ярость" and any(p[0] == "rage" for p in a_ctx.presets)
    rage_paid = False
    if raging and a_st["toggles"].get("rage"):
        problems.append("Ярость уже идёт, вторая не потрачена. Закончить её можно переключателем «Ярость» в броске атаки.")
    res_pick = f.get("res_idx", "")
    if res_pick.startswith("key:") and (opts["is_pc"] or opts.get("pal")):        # счётчик класса, которого ещё нет в трекере: заводится сейчас
        res_pick = str(max(-1, tracker.counter_index(a_st, a_ctx, res_pick[4:]))).replace("-1", "")
    if res_pick != "" and (opts["is_pc"] or opts.get("pal")):
        i, n = toi(res_pick, -1), max(1, toi(f.get("res_n"), 1))
        if 0 <= i < len(a_st["resources"]):
            r = a_st["resources"][i]
            if r["cur"] < n:
                problems.append(f"«{r['name']}»: осталось только {r['cur']}.")
            else:
                r["cur"] -= n
                spends.append(f"{r['name']} −{n}")
            rage_paid = r.get("key") == "rage" or r["name"].strip().lower() == "ярость"
            lay_on = f.get("lay") in LAY and r.get("key") == "lay_on_hands"       # «Наложение рук» на болезнь или яд (turntables/cures.py)
            problems += [e_ for e_ in (lay_problem(f, r),) if e_]
    if raging and not rage_paid and not problems:        # счётчика в форме нет (не заведён или пуст) — списывает сайт
        spent, err = spend_resource(a_st, a_ctx, "rage", 1)
        (problems if err else spends).append(err or spent)
    mech = mech_opt = None
    if kind == "feature" and opts["is_pc"]:       # облик или стойка подкласса
        found = subclass_mech.for_feature(opts["ch"]["calc"], feature_name)
        res_i = toi(res_pick, -1) if res_pick != "" else None
        mech, mech_opt, m_problems, m_spends = subclass_mech.check(found, f, a_st, a_ctx, res_i)
        problems += m_problems
        spends += m_spends
        potent = bool(mech and (mech.get("dose") or mech.get("brew")))          # «Отравитель»: дозы яда лежат в сумке
        problems += [e_ for e_ in (potent and potent_problem(opts["ch"], mech, mech_opt, a_st),) if e_]
    used_item = None
    if f.get("use_item") and opts["is_pc"]:
        row = db.execute("SELECT * FROM items WHERE id = ? AND owner_kind = 'pc' AND owner_id = ?",
                         (toi(f.get("use_item")), opts["ch"]["id"])).fetchone()
        n = max(1, toi(f.get("use_n"), 1))
        kit = bool(row and medkit_counted(row))         # набор целителя — 10 использований (turntables/medkit.py)
        charged_item = kit or bool(row and json.loads(row["data"] or "{}").get("charges_max"))     # у жезла тратятся заряды
        if not row or row["qty"] < (1 if charged_item else n) or (kit and medkit_left(row) < n):
            problems.append("Такого предмета не осталось.")
        else:
            snap.item(row["id"])
            used_item = (row, n)
            spends.append(f"{row['name']} −{n}")
    if kind == "common" and f.get("common") == "disarm":        # «Выбить оружие»: проверить форму до записи (turntables/disarm.py)
        problems += [e_ for e_ in (disarm_attempt(cid, actor_key, f)[1],) if e_]
    elif kind == "common":                                      # манёвры и толчок вбок: включены ли, есть ли цель и кости (turntables/stunts.py)
        problems += [e_ for e_ in (stunt_problem(cid, actor_key, f),) if e_]
    if kind == "attack" and f.get("atk_id"):        # яд на клинке или в укусе отмечен, а кости не вписаны (turntables/poisons.py)
        problems += poison_problems(cid, actor_key, f)
        problems += charge_problems(cid, actor_key, f)       # заряды посоха: не больше, чем осталось
    own_res = next((w for w in opts["weapons"] if w.get("res") and f"src-weapon={w['id']}" == f.get("src_sel")), None) if kind == "attack" else None
    if own_res and not problems:                 # «Бросок камня»: атака сама тратит свой счётчик
        why = attack_left(a_st, a_ctx, own_res)[2]
        spent = "" if why else spend_resource(a_st, a_ctx, own_res["res"], 1)[0]
        (problems if why else spends).append(why or spent)
    problems += hd_problems(opts, f, way, a_st)          # кость хитов в черте: «Дварфийская стойкость», «Искажённая метка»
    if problems:
        for pmsg in problems:
            flash(pmsg, "error")
        return redirect(url_for("action", cid=cid, actor=actor_key, next=request.values.get("next")))
    warns = rule_warnings(cid, actor_key, f)             # предупреждения по правилам (1.18): не запрещают, но спрашивают
    hard = [w["text"] for w in warns if w["level"] == "warn"]
    if hard and not f.get("override") and not is_admin():
        for w in hard:
            flash("⚠ " + w + " Если всё равно нужно, нажмите «Всё равно записать».", "error")
        return redirect(url_for("action", cid=cid, actor=actor_key, next=request.values.get("next")))
    spend_material(cid, actor_key, warns, spends, a_st if actor_key.startswith("pc:") else None)
    atk = take_attack_roll(cid, toi(f.get("atk_id"), 0), actor_key) if kind in ("attack", "spell") and f.get("atk_id") else None
    if atk and kind == "spell" and atk.get("src") != f.get("src_sel"):
        atk = None                                 # бросок был для другого заклинания
    man_miss = f.get("man") == "miss" and not atk      # «Бросили без сайта: промах»
    saved_keys = set(f.getlist("saved"))               # кто уже спасся, бросив за столом: состояния нет, урона — ноль или половина
    if atk:
        use_help_marks(a_st, atk.get("reasons"))       # «Помощь» — на первую атаку: метка снята
        if opts["is_pc"]:                              # «Направленный удар», «+10 от бога войны» — на одну атаку
            subclass_mech.use_once(a_st, opts["ch"]["calc"], actor_key)
    charged = None
    if used_item and charged_item:      # жезл: тратятся заряды, не штуки
        charged, used_item = used_item, None
        spends[:] = [s_ for s_ in spends if s_ != f"{charged[0]['name']} −{charged[1]}"]
    if used_item:
        db.execute("UPDATE items SET qty = qty - ? WHERE id = ?", (used_item[1], used_item[0]["id"]))
    pub_notes, gm_notes = [], []
    if charged:
        spends.append(item_spend_charges(charged[0], charged[1], pub_notes, snap))
    if kind == "attack":
        item_shoot(cid, actor_key, f.get("src_sel", ""), pub_notes, spends,       # выстрел списывает боеприпас
                   snap if "poison" in f.getlist("addon") else None)
    elif kind == "common" and f.get("common") == "disarm":
        item_shoot(cid, actor_key, f.get("dis_src", ""), pub_notes, spends)
        if opts["is_pc"]:
            subclass_mech.use_once(a_st, opts["ch"]["calc"], actor_key)
    common_text = common_action(cid, actor_key, f, a_st, a_ctx, a_cb, a_pub, snap, pub_notes, gm_notes) if kind == "common" else ""
    addon_names = apply_addons(cid, actor_key, f.getlist("addon"), a_st, a_ctx, opts, atk, spends, gm_notes, pub_notes, snap) \
        if atk and atk["hit"] else []           # «После попадания»: Скрытая атака, Кара, Ошеломляющий удар, заряды посоха…
    venom = poison_spend(cid, actor_key, a_pub, atk, f, snap, addon_names) if atk and atk["hit"] else None      # яд ушёл с клинка
    if mech:
        if potent:
            potent_use(opts["ch"], mech, mech_opt, a_st, snap, spends, gm_notes if a_gm else pub_notes)
        subclass_mech.apply(mech, mech_opt, f, a_st, a_ctx, actor_key, gm_notes if a_gm else pub_notes, a_cb)
    if kind == "spell" and opts["is_pc"] and not problems:      # ограждение — «Магическая защита» создаётся или восполняется
        subclass_mech.on_spell(opts["ch"]["calc"], a_st, a_ctx, src_spell,
                               int(slot) if slot.isdigit() else opts["pact"]["level"] if slot == "pact" and opts.get("pact") else fired_lv,
                               gm_notes if a_gm else pub_notes, by_slot=bool(slot))
    hd_use(cid, actor_key, opts, f, way, a_st, a_ctx, a_pub, names, snap, pub_notes, gm_notes, gm_notes if a_gm else pub_notes)
    if raging and rage_on(cid, opts["ch"], actor_key, a_st, pub_notes):         # Путь дикой магии
        pub_notes.append(f"{a_pub}: всплеск дикости — ждём к8")
    # --- концентрация ---
    if f.get("conc") and f.get("conc_spell"):
        tracker.start_concentration(a_st, a_ctx, f.get("conc_spell"), toi(f.get("conc_rounds"), None) or None,
                                    gm_notes if a_gm else pub_notes)
        if kind == "spell" and (slot or way_lv) and (a_st["conc"] or {}).get("spell") == f.get("conc_spell"):          # круг ячейки: урон зоны на поле растёт с ним
            a_st["conc"]["lvl"] = int(slot) if slot.isdigit() else way_lv or (opts.get("pact") or {}).get("level") or 0
    held = conc_holds.link(actor_key, a_st, src_spell) if f.get("conc") and (a_st["conc"] or {}).get("spell") == (f.get("conc_spell") or "").strip()[:100] \
        else None          # состояние цели от этого заклинания держится, пока держится концентрация (turntables/conc_holds.py)
    # --- экономия действий ---
    econ_slot = f.get("econ", "action")
    behind = kind == "attack" and mark_strike(cid, actor_key, f.get("mh"), done=True)        # «Пометка»: удар вслед реакцию не тратит
    if behind:
        econ_slot = "free"
    if a_cb and econ_slot in ECON_TEXT and econ_slot not in ("free", "attack"):
        row = db.execute("SELECT econ FROM combatants WHERE id = ?", (a_cb,)).fetchone()
        econ = json.loads(row["econ"] or "{}")
        if econ_slot == "action" and econ.get("action") and econ.get("surge") and not econ.get("action2"):
            econ["action2"] = True                       # второе действие от «Всплеска действий»
        else:
            econ[econ_slot] = True
        if kind == "spell" and econ_slot == "bonus":
            econ["bspell"] = True                        # бонусное заклинание: дальше в этот ход — только заговор действием
        elif kind == "spell" and econ_slot == "action" and cast_sp and cast_sp["level"]:
            econ["aspell"] = True
        db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), a_cb))
    if a_cb and kind == "feature" and feature_name.startswith("Всплеск действий"):     # второе действие в этот ход
        econ = json.loads(db.execute("SELECT econ FROM combatants WHERE id = ?", (a_cb,)).fetchone()["econ"] or "{}")
        econ["surge"] = True
        db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), a_cb))
    # невидимость, которая кончается от своей атаки, заклинания или вреда («Исчезновение»): бросок атаки её уже учёл
    others = [k for k in f.getlist("target") if k != actor_key]
    tracker.break_veil(a_st, a_ctx, kind == "attack" or kind == "common" and f.get("common") in ("grapple", "shove", "disarm"), kind == "spell",
                       bool(others) and (f.get("effect") == "damage" or bool(f.get("gs_on"))), gm_notes if a_gm else pub_notes)
    a_save()
    # --- цели ---
    effect = f.get("effect", "none")
    dtype = " ".join(f.get("dtype", "").split())[:30]
    crit_mode = combat_rules_of(cid)["crit"] if effect == "damage" and (f.get("crit") or atk and atk["crit"]) else "dice"      # как считать крит — настройка кампании
    dmg_parts = damage_parts(f, toi(f.get("amount")), crit_mode) if effect == "damage" else []       # «+ ещё вид»: урон из частей
    dmg_total = sum(p["n"] for p in dmg_parts)
    one_key, one_more = spell_one_add(cid, f, dmg_parts, src_spell) if kind == "spell" and dmg_parts and f.get("one_to") else ("", [])       # «Сияющая душа»: одной из целей
    dmg_magic = source_magical(actor_key, cid, f.get("src_sel", ""), kind)
    dtype_all = ", ".join(dict.fromkeys([dtype] * bool(dtype) + [p["ru"] for p in dmg_parts[1:] if p["ru"]]))[:60]
    cond = f.get("cond", "")
    cur_turn_cb = None
    cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    if cb:
        order = combat_order(cb["id"])
        if order:
            cur_turn_cb = order[min(cb["turn"], len(order) - 1)]["id"]
    tparts, cev_ids = [], []      # cev_ids — записи итогов боя этого действия (получат log_id)
    spell_key = ac_key if kind == 'spell' else ''
    hit_kind, hit_sub, hit_types = fx_hits.resolve(f.get('src_sel', ''), kind, dtype_all, {str(w['id']): w.get('srd', '') for w in opts['weapons']},
                                                    {sp['id'] for sp in opts['spells']}, [a['name'] for a in opts['monster_actions']] if 'monster_actions' in opts else (), label,
                                                    {str(i['id']): (i.get('data') or {}).get('srd', '') for i in opts['items']}, bool(f.get('thrown')))
    hit_crit = bool(f.get('crit'))
    hit_mod = f.get('hitmod') if f.get('hitmod') in ('r', 'v', 'i') else ''      # сопротивление, уязвимость, иммунитет цели
    hit_manual = f.get('hitmod') in ('r', 'v', 'i', 'n')     # защиту цели указали вручную — сайт урон не пересчитывает
    src_sel = f.get('src_sel', '')
    src_ranged = any(f"src-weapon={w['id']}" == src_sel and w.get('ranged') for w in opts['weapons']) or (
        src_sel.startswith('src-monster=') and src_sel[12:].isdigit() and 0 < int(src_sel[12:]) <= len(opts.get('monster_actions') or [])
        and re.search(r"Дальнобойная атака", opts['monster_actions'][int(src_sel[12:]) - 1]['hint'] or "", re.I)
        and not re.search(r"Рукопашная", opts['monster_actions'][int(src_sel[12:]) - 1]['hint'] or "", re.I))
    melee_hit = kind == 'attack' and effect == 'damage' and not f.get('thrown') and not (atk and atk.get('ranged')) \
        and not (not atk and src_ranged)
    knock = bool(f.get('ko')) and melee_hit          # «Оглушить» — только рукопашный удар (1.30)
    target_keys = f.getlist('target')
    if atk:                                                   # окно броска атаки: итог против КД уже известен
        hit_crit = hit_crit or atk["crit"]
        if atk.get("redirect"):              # «Аура защитника», «Защитная связь»: урон принимает союзник-защитник
            target_keys = [atk["redirect"] if k == atk["target"] else k for k in target_keys]
            atk["target"] = atk["redirect"]
        if atk["target"] not in target_keys:              # и промах тоже — в лог «промах»
            target_keys.append(atk["target"])
    things, target_keys = break_split(f, atk, target_keys)          # предметы и преграды — отдельно (turntables/breakables.py)
    if ac_key and not target_keys:
        target_keys=[actor_key]
    if spell_key == 'shield': target_keys=[actor_key]
    def cond_terms():
        """Срок состояния и повторный спасбросок из полей формы: (раунды, «до хода», спасбросок)."""
        dur, until, rounds = f.get("cond_dur", "rounds"), None, toi(f.get("cond_rounds"), 0) or None
        if dur in ("start", "end") and a_cb:
            rounds = None
            until = {"who": f"cb:{a_cb}", "when": dur, "skip": 1 if (dur == "end" and a_cb == cur_turn_cb) else 0,
                     "label": f"до {'начала' if dur == 'start' else 'конца'} след. хода: {a_pub}"}
        elif dur in ("start", "end"):
            rounds = 1
        save = None
        if f.get("cond_save_ab") in tracker.SAVE_ABILITIES and toi(f.get("cond_save_dc"), 0) > 0:
            save = {"ab": f.get("cond_save_ab"), "dc": max(1, min(40, toi(f.get("cond_save_dc")))),
                    "when": f.get("cond_save_when") if f.get("cond_save_when") in tracker.SAVE_WHEN else "end"}
        return rounds, until, save

    gs_text, gs_id = "", None
    cast_lvl = (int(slot) if slot.isdigit() else opts["pact"]["level"] if slot == "pact" and opts.get("pact")
                else way_lv or again_lv or (dnd_data.SPELLS_BY_ID.get(src_spell) or {}).get("level", 0)) if kind == "spell" else 0
    spell_keys = [k for k in target_keys if k in names]          # цели заклинания — для триггеров подкласса после него
    if f.get("gs_on") and f.get("gs_ab") in tracker.SAVE_ABILITIES and kind != "attack" and effect in ("damage", "none"):
        gs_keys = [k for k in target_keys if k in names]          # спасброски по области (1.9): урон и состояние — после бросков
        gs_half = bool(f.get("gs_half"))          # «При успехе»: «1» — половина урона, «all» — весь (спасбросок только от эффекта), пусто — без урона
        gs_keep = f.get("gs_half") == "all"
        if kind == "spell" and opts["is_pc"] and gs_keys:       # «Мощный заговор», «Построение заклинаний»
            gs_keys, gs_half = subclass_triggers.gs_shape(opts["ch"]["calc"], src_spell, cast_lvl, gs_keys, gs_half, names,
                                                          a_pub, gm_notes if a_gm else pub_notes)
            if not gs_keys:
                target_keys = []
        if gs_keys:
            dc = toi(f.get("gs_dc"), 0) or (opts.get("spell_attack") or {}).get("dc") or 10
            gs_id, gs_text = group_save_create(cid, actor_key, a_pub, label or what_of(kind), f.get("gs_ab"), max(1, min(40, dc)),
                                           gs_half and not gs_keep, dmg_parts, dtype_all, cond if cond in dnd_data.CONDITIONS_BY_ID else "",
                                           gs_keys, dmg_magic or kind == "spell", spell=kind == "spell", sp=src_spell,
                                           cond_opt=cond_terms() + (held,) if cond in dnd_data.CONDITIONS_BY_ID else None,
                                           mark=subclass_mech.fail_mark(mech, actor_key, a_pub) or speed_effects.fail_mark(src_spell, actor_key, a_pub),      # «Изгнание нечистого» — при провале
                                           reap=subclass_triggers.reap(opts["ch"]["calc"], src_spell, cast_lvl)
                                           if kind == "spell" and opts["is_pc"] else 0,       # «Мрачная жатва»
                                           tweak=spell_adds_tweak(metamagic_tweak(meta), one_key, one_more), ext=bool(meta and meta["ext"]), keep=gs_keep and bool(dmg_parts), area=toi(f.get("aoe"), 0))
            target_keys = []
            if kind == "spell":
                spell_save_note(gs_id, src_spell, f, cast_lvl, a_ctx)
    if toi(f.get("aoe"), 0) and not gs_id:          # область с поля применена сразу, без списка спасбросков
        vtt_area_done(cid, toi(f.get("aoe"), 0))
    boom_id, boom_text = spell_burst_ask(cid, f, opts, actor_key, a_pub, label or "Заклинание", src_spell, cast_lvl, names, meta) if kind == "spell" else (None, "")
    if src_spell in RAISE_SPELLS or src_spell in spell_fallen_only:
        names.update({p["key"]: p["name"] for p in fallen})
    se = spell_cast(cid, f, opts, actor_key, a_pub, a_cb, cur_turn_cb, slot or str(way_lv or again_lv or ""), src_spell, target_keys, names, snap) \
        if kind == "spell" else None          # заклинание, которое сайт применяет сам (turntables/spell_effects.py)
    if se and se.get("sp") in spell_force_heal:
        effect = "heal"
    killed, healed, foes_down = [], [], []          # для «Мрачной жатвы», «Благословенного целителя» (turntables/subclass_triggers.py) и ножа Ракдосов
    for tkey in target_keys:
        if tkey not in names:
            continue
        if tkey == actor_key:
            subj = actor
            subj = (a_st, a_ctx, a_save, a_gm, a_pub, a_cb)
        else:
            subj = subject_by_key(tkey, cid, snap)
        if not subj:
            continue
        t_st, t_ctx, t_save, t_gm, t_pub, t_cb = subj
        if atk and tkey == atk["target"] and not atk["hit"]:
            tparts.append(f"{t_pub}: промах" + (" (натуральная 1)" if atk.get("nat1") else ""))
            continue
        if src_spell in RAISE_SPELLS and raise_from_dead(db, cb, t_cb, src_spell, t_st, t_ctx, tkey, t_pub, label or "заклинание",
                                                         gm_notes if t_gm else pub_notes):
            t_save()                # «Возрождение» и др.: погибший встаёт (статус «Жив»); «Отменить» вернёт смерть
            tparts.append(t_pub)
            continue
        if spell_instead(se, tkey, t_st, t_ctx, t_pub, t_cb, gm_notes if t_gm else pub_notes,
                         max(0, toi(f.get(f"amt_{tkey}"), toi(f.get("amount"))))):
            t_save()                # «Уход за умирающим», «Подмога», «Слово силы»…: своё действие вместо урона и лечения
            if t_cb and cb is not None:
                check_defeat(db, cb, t_cb, t_st, t_ctx)
            tparts.append(t_pub)
            continue
        if man_miss and tkey != actor_key:
            tparts.append(f"{t_pub}: промах")
            continue
        half = bool(f.get(f"half_{tkey}")) and f.get("gs_half") != "all"
        t_mod, t_knocked = hit_mod, False
        own_amount = f.get(f"amt_{tkey}") not in (None, "")
        t_parts = spell_adds_grown(dmg_parts, one_more) if tkey == one_key else dmg_parts
        dcalc = target_damage(cid, tkey, t_parts, dmg_magic, half, extra=atk.get("resist") or () if atk and tkey == atk["target"] else subclass_triggers.peace_resist(cid, tkey, actor_key) if effect == "damage" else (),
                               spell=kind == "spell") if dmg_parts and not own_amount and not hit_manual else None
        if dcalc:            # сопротивления, уязвимости и иммунитеты цели (1.10)
            amount, t_mod = dcalc["total"], dcalc["mod"]
            if dcalc["changed"] or len(dmg_parts) > 1 or dcalc["warn"]:
                gm_notes.append("Расчёт урона — " + dcalc["text"] + (f" ⚠ {dcalc['warn']}" if dcalc["warn"] else ""))
        else:
            amount = max(0, toi(f.get(f"amt_{tkey}"), sum(p["n"] for p in t_parts) if dmg_parts else toi(f.get("amount"))))
            if own_amount:
                amount = combat_rules.crit_total(amount, crit_mode, sum(crit_maxes(f)))
            if half:
                amount //= 2
        if tkey in saved_keys and not half and f.get("gs_half") != "all":       # спасся, а половины урона у этого заклинания нет
            amount = 0
        if atk and tkey == atk["target"] and effect == "damage":     # реакция цели: «Невероятное уклонение», «Отражение снарядов»
            if atk.get("half"):
                amount //= 2
            if atk.get("reduce"):
                amount = max(0, amount - atk["reduce"])
            if atk.get("ward_by"):           # «Проекция защиты»: сначала хиты Магической защиты волшебника
                amount = subclass_mech.project_ward(cid, atk["ward_by"], amount, t_pub, gm_notes if t_gm else pub_notes, snap)
        notes = gm_notes if t_gm else pub_notes
        if effect in ("damage", "heal") and (se or effect == "heal"):     # «Поражение» не ниже 1, «Маяк надежды» — максимум…
            amount = spell_adjust(se, tkey, t_st, t_ctx, t_pub, effect, amount, notes, gm_notes)
        if mech:              # заготовка подкласса: лечение не выше половины хитов, метка на цели («Обет вражды»)
            amount = subclass_mech.on_target(mech, effect, amount, t_st, t_ctx, tkey, actor_key, a_pub, notes)
        if kind == "spell" and opts["is_pc"] and effect == "heal":      # «Высшее исцеление»: максимум костей
            amount = subclass_triggers.heal_up(opts["ch"]["calc"], se, kind, effect, amount, cast_lvl, t_pub, notes)
        hp_before = tracker.current_hp(t_st, t_ctx)
        cleave_need = cleave_room(t_st, t_ctx) if melee_hit and (tkey == atk["target"] if atk else len(target_keys) == 1) else None      # «Рассечение»
        if effect == "damage" and hit_kind and t_mod == "i" and not amount:      # иммунитет: хитов не убыло, но анимации «удар отражён» нужен след удара
            tracker.mark_hit(t_st, hit_kind, hit_sub, hit_types, hit_crit, "i")
        echo = atk.get("echo") if atk and tkey == atk["target"] and effect == "damage" and amount else None      # реакция цели, которой нужен сам урон
        if echo:
            amount = subclass_mech.echo_before(cid, echo, amount, t_st, t_ctx, notes)
        if effect == "damage" and amount:
            if kind == 'attack': t_st['ac_effects']=[e for e in t_st.get('ac_effects',[]) if e['key']!='brittle-shell']
            if hit_kind:      # чем нанесён удар — для анимаций карточки (fx_hits.py)
                tracker.mark_hit(t_st, hit_kind, hit_sub, hit_types, hit_crit, t_mod or ("h" if half else ""))
            hurt = None
            if not atk and tkey != actor_key and (t_ctx.is_pc or reaction_ally(cid, tkey, actor_key)):      # урон без броска атаки: реакция героя вернёт лишнее (reactions.hurt_done)
                hurt = [{"n": p["n"], "dt": p["dt"]} for p in dcalc["rows"]] if dcalc else [{"n": amount, "dt": combat_rules.dtype_id(dtype_all)}]
                hurt_by = {"key": actor_key, "name": a_pub, "spell": src_spell, "magic": kind == "spell"}
                hurt = (hurt_offers(cid, tkey, hurt, dmg_magic, hurt_by), hurt, (tracker.current_hp(t_st, t_ctx), int(t_st.get("temp") or 0)))
            mine = not atk or tkey == atk["target"]          # крит известен про цель броска атаки; без броска — только отмеченный
            tracker.apply(t_st, t_ctx, _OpForm(op="damage", n=amount, crit=True if hit_crit and mine else False if atk and mine else None), notes)
            for d_name, part in (opts.get("drain") or ()) if atk and tkey == atk["target"] else ():          # «Вытягивание жизни»: лечение на нанесённый урон
                if int(amount * part):
                    d_notes = []
                    tracker.apply(a_st, a_ctx, _OpForm(op="heal", n=int(amount * part)), d_notes)
                    pub_notes.append(f"{a_pub}: «{d_name}» — лечение {int(amount * part)}.")
                    a_save()
            if echo and subclass_mech.echo_after(echo, amount, t_st, t_ctx, (a_st, a_ctx, a_pub), notes):
                a_save()
                if a_cb and cb is not None:
                    check_defeat(db, cb, a_cb, a_st, a_ctx)
            if t_ctx.is_pc:
                subclass_mech.hurt_kinds(t_st, t_ctx, dcalc["rows"] if dcalc else [{"n": amount, "dt": combat_rules.dtype_id(dtype_all)}], notes)
            if hurt and hurt[0]:
                hurt_done(cid, tkey, hurt[0], hurt[1], dmg_magic, label or what_of(kind), hurt[2], amount, hurt_by)
            if hit_crit:     # крит — повод для «Длительной травмы» (turntables/injuries.py)
                t_ctx.tell("crit", t_st, {}, notes)
            if knock:        # «Оглушить, а не убить»: без сознания и стабилен
                t_knocked = knock_out(t_st, t_ctx, t_ctx.is_pc, notes)
            if hp_before and not t_knocked and tkey != actor_key and subclass_triggers.dead_now(t_st, t_ctx):
                killed.append(t_pub)
                foes_down.append(subclass_triggers.foe_kind(combat_creature(tkey, cid)))
        elif effect == "heal" and amount:
            if kind == "spell" and t_ctx.is_pc and combat_rules.fx_of(t_ctx.calc).get("healed"):          # «Гуще, чем вода»: магия лечит вас сильнее
                plus = sum(x["n"] for x in t_ctx.calc["fx"]["healed"])
                amount += plus
                notes.append(f"{t_pub}: «{t_ctx.calc['fx']['healed'][0]['name']}» — лечение больше на {plus}.")
            tracker.apply(t_st, t_ctx, _OpForm(op="heal", n=amount), notes)
            healed.append(tkey)
        elif effect == "temp" and amount:
            tracker.apply(t_st, t_ctx, _OpForm(op="temp", n=amount), notes)
        if amount and effect in ("damage", "heal"):      # временные хиты вслед за уроном или лечением (turntables/subclass_triggers.py)
            mech_after(opts, mech, kind, effect, amount, t_st, t_ctx, healed == [tkey], notes)
        if cond in dnd_data.CONDITIONS_BY_ID and tkey not in saved_keys:
            rounds, until, save = cond_terms()
            tracker.add_condition(t_st, t_ctx, cond, rounds, until, notes, save, None, held)
        spell_after(se, tkey, t_st, t_ctx, t_pub, effect, amount, half, notes)      # «Распад», «Поражение», «Полное исцеление»…
        if lay_on:
            lay_on = False                      # одно касание — одно существо
            lay_touch(cid, f, actor_key, tkey, t_st, t_ctx, t_pub, notes, gm_notes, snap)
        if ac_key:
            ac_effects.add(t_st,ac_key,value=ac_roll or 0,source=actor_key,
                           who=f'cb:{a_cb}' if a_cb else '')
            notes.append(f"{t_pub}: действует «{ac_effects.SPECS[ac_key][0]}»")
        if kind == 'attack' and t_st.get('ac_effects'):
            ac_effects.after_attack(t_st)
        if f.get("mark") and kind == "attack" and not atk and a_cb and not f.get("thrown") and not src_ranged and mark_option(cid, actor_key, True):
            mark_put(cid, actor_key, a_cb, t_st)       # «Пометить цель», а урон записан без броска атаки
        t_save()
        defeated_now = False
        if t_cb and cb is not None and (effect in ("damage", "heal", "temp")):
            if check_defeat(db, cb, t_cb, t_st, t_ctx, amount if effect == "damage" else None,
                            {"k": "ko", "s": "", "t": "", "c": False} if t_knocked else
                            {"k": hit_kind, "s": hit_sub, "t": hit_types, "c": hit_crit} if hit_kind and effect == "damage" else None):
                pub_notes.append(f"{t_pub} оглушён" if t_knocked else f"{t_pub} повержен")
                defeated_now = True
        if cleave_need is not None:          # нетронутый упал с одного рукопашного удара: «Остаток урона 8: кому?» (turntables/cleave.py)
            cleave_after_hit(cid, actor_key, a_cb, a_pub, atk, src_sel, dmg_magic, tkey, t_pub, cleave_need, t_st, t_ctx, amount,
                             dmg_parts, dcalc["rows"] if dcalc else None, (hit_kind, hit_sub, hit_types), hit_crit, t_knocked, gm_notes)
        if cb is not None and effect in ("damage", "heal", "temp") and amount:
            cev_ids.append(combat_stat(cid, cb, cur_turn_cb, a_pub, actor_key, tkey, t_pub, t_st, t_ctx, effect, amount, hit_crit and effect == "damage", defeated_now, dtype, label))
        piece = t_pub + ((": критическое попадание" if atk["crit"] else ": попадание") if atk and tkey == atk["target"] else "")
        if effect in ("damage", "heal", "temp") and amount:
            piece += f" — {amount}" + (" (спасся, половина)" if half else "")
        elif half or tkey in saved_keys:
            piece += " (спасся)"
        tparts.append(piece)
    if things:
        break_strike(cid, things, f, {"actor": actor_key, "kind": kind, "effect": effect, "parts": dmg_parts, "magic": dmg_magic, "atk": atk, "spell": src_spell,
                                      "one": (one_key, one_more), "grown": spell_adds_grown, "miss": man_miss, "mode": crit_mode}, snap, tparts, pub_notes, gm_notes)
    if addon_names and opts["is_pc"] and atk["target"] in names:
        if hit_heal(cid, f, opts, atk["target"], dmg_magic, a_st, a_ctx, gm_notes if a_gm else pub_notes):      # «Хватка алчности»
            a_save()
        opts["struck"] = dmg_parts          # «Смертельный удар»: провал — весь этот урон ещё раз
        pub_notes += hit_saves(cid, actor_key, a_pub, f, opts, atk["target"], a_cb, cur_turn_cb, dmg_magic, snap)      # «Удар великанов»: спасбросок цели
    venom_ask = poison_ask(cid, atk["target"], venom, snap, pub_notes, gm_notes) if venom and atk["target"] in names else None      # спасбросок цели
    if atk and atk["hit"] and atk["target"] in names:
        group_save_counter(cid, actor_key, atk["target"], pub_notes)          # «Контратака убийцы»: попал — спасбросок успешен
        ill_bite(cid, actor_key, f.get("src_sel", ""), atk["target"], snap)          # заразный укус: полоса Мастеру
        if killed:
            kill_charge(cid, actor_key, atk, pub_notes, snap)          # ритуальный нож Ракдосов: душа убитого остаётся внутри
    if atk["hit"] if atk else (melee_hit and dmg_total):        # «Пламя Флегетоса»: попавший рядом обжигается
        for tkey in [atk["target"]] if atk else target_keys:
            subclass_triggers.thorns(cid, tkey, actor_key, a_pub, pub_notes, melee=bool(atk.get("melee")) if atk else True)
    if opts["is_pc"] and (kind in ("attack", "spell") or effect == "damage"):        # «Эмиссар искупления»: кого тронули сами, от того не защищены
        subclass_triggers.peace_break(cid, actor_key, target_keys, pub_notes)
    give_dice(cid, actor_key, a_pub, kind, f.get("src_sel", ""), [k for k in target_keys if k in names], opts, snap, pub_notes)   # чужие кубики (1.16)
    spell_finish(se, a_st, a_ctx, a_save, a_gm, a_cb, cb, pub_notes, gm_notes)     # лечение заклинателя, «Исцеляющий дух»
    if kind == "spell" and opts.get("is_pc") and subclass_triggers.after_spell(      # триггеры подкласса
            opts["ch"]["calc"], src_spell, cast_lvl, effect, spell_keys, actor_key, killed, healed, a_st, a_ctx, a_pub, names,
            gm_notes if a_gm else pub_notes, overchannel=f.get("overchannel") == "1"):
        a_save()
    if killed and opts.get("is_pc") and subclass_triggers.slain(opts["ch"]["calc"], a_st, a_ctx, killed, gm_notes if a_gm else pub_notes,
                                                                     src=next((s for s in attack_sources(actor_key, cid) if s["sel"] == f.get("src_sel")), None) if kind == "attack" else None, foes=foes_down):      # «герой добил врага»
        a_save()
    if kind == "spell":
        cure_sought(cid, actor_key, a_pub, src_spell, snap)          # «Обнаружение болезней и яда»: ответ Мастеру
    if kind == "spell":          # «Полёт», «Паук», «Скороход»: скорость на время (turntables/speed_effects.py)
        spell_speed(cid, src_spell, f, cast_lvl, actor_key, (a_st, a_ctx, a_save, a_gm, a_pub, a_cb), target_keys, names, snap, gm_notes if a_gm else pub_notes,
                    miss=set(target_keys) if man_miss else {atk["target"]} if atk and not atk["hit"] else (),
                    nums=dict(opts.get("spell_attack") or {}, mod=action_cast_numbers(opts)))
    elif kind == "item" and opts["is_pc"]:          # «Зелье полёта», «Крылья полёта», «Сапоги скорости»
        item_speed(cid, f, opts["ch"], actor_key, (a_st, a_ctx, a_save, a_gm, a_pub, a_cb), target_keys, names, snap, gm_notes if a_gm else pub_notes)
    if kind == "spell":          # «Свет», «Тёмное зрение»…: сайт сам не применяет — метка со сроком (turntables/clock_effects.py)
        spell_timer(cid, src_spell, actor_key, (a_st, a_ctx, a_save, a_gm, a_pub, a_cb), target_keys, names, atk, effect,
                    cond in dnd_data.CONDITIONS_BY_ID, snap, gm_notes if a_gm else pub_notes)
    if meta:
        metamagic_after(cid, meta, cast_sp, actor_key, (a_st, a_ctx, a_save, a_gm, a_pub, a_cb), spell_keys, names, a_pub, bool(gs_text or boom_text), snap, pub_notes)
    if kind == "spell" and opts.get("is_pc") and f.get("bombard") == "1":      # «Разрушительные заклинания»: кость урона — раз в ход
        addon_names += spell_bombard(cid, actor_key, gm_notes)
    if kind == "spell" and opts.get("is_pc") and cast_sp and f.getlist("spadd"):          # прибавки подкласса по отметке (turntables/spell_adds.py)
        addon_names += spell_adds_apply(cid, actor_key, opts, cast_sp, f, a_st, a_ctx, a_save, gm_notes if a_gm else pub_notes)
    if kind == "spell" and opts.get("is_pc") and cast_sp and spell_adds_used(opts["ch"]["calc"], cast_sp, spell_numbers_cast(src_spell), a_st, f):
        a_save()          # «Родство со стихией» у «Пылающей сферы»: одному броску, а не каждый ход
    if kind == "spell" and opts.get("is_pc") and cast_sp:                # чародей дикой магии: «Попросить к20 на волну?»
        wild_on_spell(cid, opts["ch"], int(slot) if slot.isdigit() else (opts["pact"]["level"] if slot == "pact" and opts.get("pact") else way_lv or cast_sp["level"]), src_spell)
    injury_heal(cid, kind, src_spell, cast_lvl, label, healed, spell_keys, (actor_key, actor), names, snap, pub_notes, gm_notes)     # магия снимает излечимые травмы
    kind_word = {"attack": "атакует", "spell": "колдует", "heal": "лечит", "item": "использует", "feature": "использует"}.get(kind, "")
    addon_names = addon_names + (meta["names"] if meta else [])
    what = common_text or ((label or kind_word or "действие") + (" + " + ", ".join(addon_names) if addon_names else ""))
    line = f"{a_pub}: {'впадает в ярость' if raging and what == 'Ярость' else what}"
    if spends:
        line += f" ({', '.join(spends)})"
    if ECON_TEXT.get(econ_slot) and a_cb:
        line += f", {ECON_TEXT[econ_slot]}"
    if behind:
        line += ", вслед помеченной цели (реакция не тратится)"
    if tparts:
        eff = {"damage": " урона" + (f" ({dtype_all})" if dtype_all else ""), "heal": " лечения", "temp": " временных хитов"}.get(effect, "")
        line += " → " + ", ".join(tparts) + (eff if any("—" in t for t in tparts) else "")
    for asked in filter(None, (gs_text, boom_text)):
        line += " → " + asked
    if cond in dnd_data.CONDITIONS_BY_ID:
        line += f"; {'при провале — ' if gs_text else ''}состояние: {dnd_data.CONDITIONS_BY_ID[cond]['name'].lower()}"
    note = " ".join(f.get("note", "").split())[:240]
    if note:
        line += f" — {note}"
    if kind == "spell" and actor_key.split(":")[0] in ("en", "npc") and not opts.get("pal") and cb is not None and actor_key not in veils:      # враг колдует — «Контрзаклинание?»; спрятанного не видно, а прервать можно только того, кого видишь
        for r_ in combat_order(cb["id"]):
            if r_["kind"] == "pc":
                reaction_ask(cid, f"pc:{r_['ref_id']}", None, None, a_pub, spell_name=label or "—")
    if kind == "spell" and src_spell == "counterspell" and a_cb:         # последним: заклинатель и сам мог быть целью, его состояние уже записано
        line += " → " + cast_counter(cid, actor_key, f, cast_lvl, action_cast_numbers(opts), snap, pub_notes, gm_notes)
    pass_turn_if_defeated(cid, snap, pub_notes, gm_notes)       # добили того, чей сейчас ход, — ход переходит дальше
    veil_say = [veils[k] + (" (действует)" if k == actor_key else "") for k in dict.fromkeys([actor_key] + f.getlist("target") + ([atk["target"]] if atk else [])) if k in veils]
    if veil_say:          # в общих строках спрятанный назван «Кто-то» — Мастеру сказано, кто это
        gm_notes.insert(0, veil_note(veil_say))
    log_id = log_event(cid, [line] + pub_notes, kind="action", undo=snap.dump())
    break_after(cid, log_id)                     # удар по преграде — шаг истории поля
    stunt_after(cid, log_id)                     # удачный толчок сдвигает фишку на поле (turntables/vtt_stunt.py)
    if kind == "spell" and a_cb and cb is not None:
        cast_remember(cid, cb, actor_key, a_pub, label or "заклинание", src_spell, cast_lvl if src_spell else None, cast_before, log_id, gs_id or boom_id)
    for ev in filter(None, cev_ids):      # отмена этой записи убирает её удары из итогов боя и статистики (log_id)
        db.execute("UPDATE combat_events SET log_id = ? WHERE id = ?", (log_id, ev))
    if hard:          # записано вопреки предупреждению — решает Мастер (пункт «Не по правилам»)
        gm_notes.insert(0, f"⚠ Не по правилам — на решение Мастеру: {a_pub}: " + " ".join(hard))
        if not is_admin():      # в очередь «На решение»: счётчик ⚠ у Мастера, тост пачкой, в бою — тихо
            rulings_mod.submit_action(cid, opts.get("ch"), a_pub, hard)
    if crit_mode != "dice" and dmg_total:       # как из броска вышел урон крита
        rolled = sum(p["n"] for p in damage_parts(f, toi(f.get("amount"))))
        gm_notes.append(f"Критический удар: {combat_rules.crit_how(rolled, crit_mode, dmg_total - rolled)}."
                        + (" Максимум костей не вписан." if crit_mode == "max" and dmg_total == rolled else ""))
    if gm_notes:
        log_event(cid, gm_notes, kind="info", gm_only=True)
    instead = {"grapple": "Захват", "shove": "Толчок", "disarm": "«Выбить оружие»"}.get(f.get("common")) if kind == "common" else None   # вместо одной из атак (1.17)
    told = f.getlist("target") if not instead else [f.get("ct_target")]      # состязание: кого, а не чем кончился прошлый бросок
    remember_action(cid, actor_key, metamagic_plain(f, meta), instead.strip("«»") if instead else what, [names.get(p["key"], p["name"]) for p in parts if p["key"] in told],
                    res_idx=res_pick)
    chain = chain_attack(cid, actor_key, econ_slot, opts) if (kind == "attack" or instead) and a_cb else None
    db.commit()
    if chain and chain[0] < chain[1]:        # действие «Атака» с несколькими атаками: окно не закрывается
        done = f"{instead} вместо атаки {chain[0]} из {chain[1]} записан{'о' if f.get('common') == 'disarm' else ''}" if instead             else f"Атака {chain[0]} из {chain[1]} записана"
        flash(f"{done}.", "ok")
        same = None                              # та же цель, если она ещё на ногах: сменить её — одно нажатие
        if kind == "attack" and len(told) == 1 and told[0] in names:
            foe = subject_by_key(told[0], cid, Snapshot())
            same = told[0] if foe and tracker.current_hp(foe[0], foe[1]) != 0 else None
        return redirect(url_for("action", cid=cid, actor=actor_key, next=request.values.get("next") or None,
                                chain=f"{chain[0] + 1}/{chain[1]}", pick=(f.get("src_sel") or None) if kind == "attack" else None, t=same))
    flash("Действие записано в лог." + (f" {venom['spec']['name']}: ждём спасбросок цели." if venom_ask else ""), "ok")
    return redirect(back)


def what_of(kind):
    return {"spell": "Заклинание", "item": "Предмет", "feature": "Умение"}.get(kind, "Спасбросок")


REPEAT_FIELDS = ("type", "src_sel", "desc", "econ", "cast_way", "slot", "res_idx", "res_n", "use_item", "use_n", "effect", "dtype",
                 "cond", "cond_dur", "cond_rounds", "cond_save_ab", "cond_save_dc", "cond_save_when",
                 "conc", "conc_spell", "conc_rounds",
                 "help_ally", "help_vs", "ct_target", "shove_mode", "ct_askill", "dis_src", "dis_bonus", "dis_item")        # «Помощь» и состязания


def last_action_data(raw, names):
    """Прошлое действие для «Как в прошлый раз». Игроку — без целей, которых в его окне нет (спрятаны на поле)."""
    data = json.loads(raw)
    if not is_admin():
        data["target"] = [k for k in data.get("target") or [] if k in names]
    return data


def remember_action(cid, actor_key, form, what, target_names, res_idx=None):
    """Запоминает действие для кнопки «Как в прошлый раз» — всё, кроме выпавших чисел и заметки.
    res_idx — номер потраченного счётчика в трекере: в форме вместо него мог быть ключ счётчика, которого тогда ещё не было."""
    data = {k: form.get(k) for k in REPEAT_FIELDS if form.get(k) not in (None, "")}
    if res_idx and "res_idx" in data:
        data["res_idx"] = res_idx
    data["target"] = form.getlist("target")
    label = what + (" → " + ", ".join(target_names) if target_names else "")
    get_db().execute("INSERT INTO last_actions (campaign_id, actor, label, data, updated_at) VALUES (?, ?, ?, ?, ?)"
                     " ON CONFLICT(campaign_id, actor) DO UPDATE SET label = excluded.label, data = excluded.data,"
                     " updated_at = excluded.updated_at",
                     (cid, actor_key, label[:160], json.dumps(data, ensure_ascii=False), now()))


# --------------------------------------------------------------------------
# Проверки и спасброски: окно с выбором преимущества/помехи и разбором бонусов
# --------------------------------------------------------------------------
SIGHT_SKILLS = {"perception", "investigation"}


def check_sheet(ch, st=None, items=None):
    """Все проверки персонажа с разбором бонусов и подсказками от состояний. Ничего не бросает."""
    calc = ch["calc"]
    st = st or load_char_state(ch["id"])
    items = items if items is not None else load_items(ch["id"])
    prof = calc["prof_n"]
    mods = {a["id"]: dnd_data.mod(a["score"]) for a in calc["abilities"]}
    names = {a["id"]: a["name"] for a in calc["abilities"]}
    shorts = {a["id"]: a["short"] for a in calc["abilities"]}
    subrace_id = (calc.get("subrace") or {}).get("id")
    feats = set(calc.get("feat_ids", []))
    conds = {c["key"] for c in st["conditions"]}
    exh = st["exhaustion"]
    sped = {e.get("key") for e in live_ac(st, ch.get("campaign_id"))} & {"haste", "slow"}          # «Ускорение» и «Замедление» меняют и спасброски Ловкости
    cn = lambda k: dnd_data.CONDITIONS_BY_ID[k]["name"]  # noqa: E731
    jack = multiclass.lv(calc, "bard", "Мастер на все руки") >= 2
    athlete = multiclass.sub_lv(calc, "fighter", "champion", "Выдающийся атлет") >= 7
    fx = calc.get("fx") or {}
    race_notes = {}   # подсказки рас из данных: {"sv:*": [...], "sk:stealth": [...]}
    for src in (calc.get("race"), calc.get("subrace")):
        for k, v in ((src or {}).get("notes") or {}).items():
            race_notes.setdefault(k, []).extend(v)

    def fx_for(*keys):
        """Подсказки, преимущества и добавки из умений и выбранных вариантов для ключей проверки."""
        notes, adv, add = [], [], []
        for k in keys:
            notes += (fx.get("notes") or {}).get(k, []) + race_notes.get(k, [])
            adv += (fx.get("adv") or {}).get(k, [])
            add += (fx.get("check_add") or {}).get(k, [])
        return notes, adv, add

    def check_flags(ability, skill=None):
        """Общие для проверок характеристик (и навыков) помехи и провалы."""
        adv, dis, fail, notes = [], [], [], []
        if "poisoned" in conds:
            dis.append(cn("poisoned"))
        if "frightened" in conds:
            dis.append(cn("frightened") + " (пока источник страха виден)")
        if exh >= 1:
            dis.append(f"Истощение {exh}")
        if "blinded" in conds and (skill is None or skill in SIGHT_SKILLS):
            notes.append(f"⚠ {cn('blinded')}: автоматический провал, если проверка требует зрения")
        if "deafened" in conds and skill in (None, "perception"):
            notes.append(f"⚠ {cn('deafened')}: автоматический провал, если проверка требует слуха")
        return adv, dis, fail, notes

    def half_prof_part(ability):
        if jack:
            return ("Мастер на все руки (½ мастерства)", prof // 2)
        if athlete and ability in ("str", "dex", "con"):
            return ("Выдающийся атлет (½ мастерства, ↑)", (prof + 1) // 2)
        return None

    groups = []
    # --- проверки характеристик
    rows = []
    for a in calc["abilities"]:
        parts = [(f"Модификатор {a['short']}", mods[a["id"]])]
        hp = half_prof_part(a["id"])
        if hp:
            parts.append(hp)
        adv, dis, fail, notes = check_flags(a["id"])
        n2, a2, add = fx_for(f"ab:{a['id']}", "ab:*")
        notes += n2
        adv += a2
        parts += [(f"{label}", v) for label, v in add]
        rows.append({"key": f"ab:{a['id']}", "name": f"Проверка: {a['name']}", "short": a["name"], "parts": parts,
                     "adv": adv, "dis": dis, "fail": fail, "notes": notes})
    # инициатива — это проверка Ловкости
    parts = [("Модификатор ЛОВ", mods["dex"])]
    hp = half_prof_part("dex")
    if hp:
        parts.append(hp)
    for name, n in dnd_data.feat_parts(calc, "init_add"):
        parts.append((f"Черта «{name}»", n))
    parts += [(label, v) for label, v in calc.get("init_fx", [])]
    adv, dis, fail, notes = check_flags("dex")
    n2, a2, add = fx_for("init", "ab:dex", "ab:*")
    notes += n2
    adv += a2
    parts += [(label, v) for label, v in add]
    rows.append({"key": "init", "name": "Инициатива", "short": "Инициатива", "parts": parts,
                 "adv": adv, "dis": dis, "fail": fail, "notes": notes})
    groups.append(("Характеристики", rows))

    # --- спасброски
    rows = []
    aura = max(1, mods["cha"]) if multiclass.lv(calc, "paladin", "Аура защиты") >= 6 else 0
    item_saves = inventory.save_bonuses(items)      # плащ и кольцо защиты, инфузии изобретателя — пока надеты и настроены
    for sv in calc["saves"]:
        a = sv["id"]
        parts = [(f"Модификатор {shorts[a]}", mods[a])]
        if sv["prof"]:
            parts.append(("Владение (мастерство)", prof))
        adv, dis, fail, notes = [], [], [], []
        if aura and "unconscious" in conds:
            notes.append(f"Аура защиты (+{aura}) не действует: паладин без сознания")
        elif aura:
            parts.append(("Аура защиты", aura))
        parts += [(f"Предмет: {n}", v) for n, v in item_saves]
        if exh >= 3:
            dis.append(f"Истощение {exh}")
        if a in ("str", "dex"):
            for k in ("paralyzed", "stunned", "unconscious", "petrified"):
                if k in conds:
                    fail.append(cn(k))
        if a == "dex" and "restrained" in conds:
            dis.append(cn("restrained"))
        if a == "dex" and "haste" in sped:          # Книга игрока, с. 285: спасброски Ловкости с преимуществом
            adv.append("Ускорение")
        if a == "dex" and "slow" in sped:           # там же, с. 225: штраф −2 к КД и спасброскам Ловкости
            parts.append(("Замедление", -2))
        n2, a2, add = fx_for(f"sv:{a}", "sv:*") if a != "con" else fx_for(f"sv:{a}", "sv:*", "conc")
        notes += n2
        adv += a2
        parts += [(label, v) for label, v in add]
        if a == "con" and conc_advantage(calc):
            notes.append(f"Концентрация с преимуществом: {conc_advantage(calc)}")
        rows.append({"key": f"sv:{a}", "name": f"Спасбросок: {names[a]}", "short": names[a], "parts": parts,
                     "adv": adv, "dis": dis, "fail": fail, "notes": notes, "prof": sv["prof"]})
    groups.append(("Спасброски", rows))

    # --- навыки
    rows = []
    quiet = (calc.get("fx") or {}).get("quiet_armor") or []          # доспехи этих видов не мешают Скрытности: «Благоволение луны»
    stealth_dis = [i["name"] for i in items if i["kind"] == "armor" and i["data"].get("equipped") and i["data"].get("stealth_dis")
                   and not (i["data"].get("armor_cat") == "medium" and "medium_armor_master" in feats) and i["data"].get("armor_cat") not in quiet]
    for sk in calc["skills"]:
        ab = sk["ability_id"]
        parts = [(f"Модификатор {shorts[ab]}", mods[ab])]
        if sk["expert"]:
            parts.append(("Компетентность (мастерство ×2)", prof * 2))
        elif sk["prof"]:
            parts.append(("Владение (мастерство)" + (f", {sk['source']}" if sk.get("source") else ""), prof))
        else:
            hp = half_prof_part(ab)
            if hp:
                parts.append(hp)
        adv, dis, fail, notes = check_flags(ab, sk["id"])
        if sk["id"] == "stealth" and stealth_dis:
            dis.append("Доспех: " + ", ".join(stealth_dis))
        n2, a2, add = fx_for(f"sk:{sk['id']}", "sk:*", f"ab:{ab}", "ab:*")
        notes += n2 if sk["prof"] else [x for x in n2 if "владеете навыком" not in x]
        adv += a2
        parts += [(label, v) for label, v in add]
        if sk["id"] == "perception":
            notes += [f"{name}: {n:+d} к пассивному Восприятию" for name, n in dnd_data.feat_parts(calc, "passive_add")]
        rows.append({"key": f"sk:{sk['id']}", "name": sk["name"], "short": sk["name"], "ability": shorts[ab],
                     "parts": parts, "adv": adv, "dis": dis, "fail": fail, "notes": notes,
                     "prof": sk["prof"], "expert": sk["expert"]})
    groups.append(("Навыки", rows))

    halfling_lucky = bool((calc.get("race") or {}).get("lucky"))
    skill_ab = {s["id"]: s["ability"] for s in dnd_data.SKILLS}
    own, near = calc.get("own") or {}, auras.reaching(ch, st)
    for _, rows_ in groups:
        for r in rows_:
            o = own.get(r["key"])
            if o and o["v"] != o["auto"]:     # своё число героя: поправка к расчёту, бонусы состояний сверху
                r["parts"].append((f"Своё число {o['text']} вместо {o['auto_text']}", o["v"] - o["auto"]))
            t_adv, t_dis = marks_mod.roll_flags(st.get("marks"), r["key"], skill_ab.get(r["key"][3:]))   # травмы и безумие из таблиц
            r["parts"] += marks_mod.plain_mods(st.get("marks"), *(r["key"] + ":").split(":")[:2], skill_ab.get(r["key"][3:]))     # глазная гниль: −1
            r["adv"] += t_adv
            r["dis"] += t_dis
            auras.rolls(near, r, skill_ab.get(r["key"][3:]))          # ауры — своя и союзников рядом
            r["bonus_n"] = sum(v for _, v in r["parts"])
            r["bonus"] = dnd_data.fmt_mod(r["bonus_n"])
            if halfling_lucky:
                r["notes"].append("Везучий: если на к20 выпала 1 — перебросьте и возьмите новый результат")
            if st.get("inspiration"):
                r["notes"].append("Есть вдохновение: можно потратить его и бросить с преимуществом")
    return {"groups": groups, "subrace": subrace_id}


def check_payload(ch, st=None, items=None, campaign=None):
    out = check_sheet(ch, st, items)
    out.update(id=ch["id"], name=ch["name"], url=url_for("character_check", chid=ch["id"]),
               can_log=can_act_char(ch, campaign),
               flat={r["key"]: r for _, rows in out["groups"] for r in rows})
    for sk, helps in tool_for_skills(ch, items).items():          # «▲ Инструменты каменщика» в окне навыка
        out["flat"][f"sk:{sk}"]["tools"] = helps
    return out


def check_lookup(ch, key):
    if key.startswith(("tl:", "ts:")):          # инструменты: turntables/tool_uses.py
        return tool_check(ch, key)
    for _, rows in check_sheet(ch)["groups"]:
        for r in rows:
            if r["key"] == key:
                return r
    return None


@app.route("/character/<int:chid>/check", methods=["POST"])
@login_required
def character_check(chid):
    """Записывает в лог проверку, брошенную за столом (значения к20 вводит игрок или Мастер)."""
    ch = get_character(chid)
    if not can_act_char(ch):
        abort(403)
    chk = check_lookup(ch, request.form.get("key", ""))
    if chk is None:
        abort(400)
    msg, text, _ = check_rolled(ch, chk)
    if msg:
        if request.headers.get("X-Requested-With") == "fetch":
            return {"error": msg}, 400
        flash(msg, "error")
        return redirect(url_for("character_view", cid=chid))
    if chk.get("dc") and not chk.get("secret"):          # дело с инструментом: Сл обычная, исход решает Мастер
        text += f". Обычно Сл {chk['dc']}"
    log_event(ch["campaign_id"], text, kind="check")
    get_db().commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return {"ok": True, "text": text}
    flash("Записано в лог: " + text, "ok")
    return redirect(url_for("character_view", cid=chid))


def check_rolled(ch, chk):
    """Бросок из окна проверки (к20 игрок бросил за столом): (что не так, строка журнала, итог)."""
    mode = request.form.get("mode") if request.form.get("mode") in ("adv", "dis") else "normal"

    def d20(name):
        try:
            v = int(request.form.get(name, ""))
        except ValueError:
            return None
        return v if 1 <= v <= 20 else None
    d1, d2 = d20("d1"), d20("d2")
    if d1 is None:
        return "Впишите, что выпало на к20 (от 1 до 20).", "", 0
    mode_txt = {"adv": " с преимуществом", "dis": " с помехой", "normal": ""}[mode]
    if mode != "normal" and d2 is not None:
        d = max(d1, d2) if mode == "adv" else min(d1, d2)
        dice = f"к20: {d1} и {d2} → {d}"
    else:
        d = d1
        dice = f"к20: {d}"
    plus = max(-20, min(40, request.form.get("extra", type=int) or 0))      # чужие кубики, «Благословение»…
    total = d + chk["bonus_n"] + plus
    extra = " ".join((request.form.get("note") or "").split())[:150]
    text = f"🎲 {ch['name']}: {chk['name']}{mode_txt} — {dice} {chk['bonus']}" + (f" {dnd_data.fmt_mod(plus)} (добавки)" if plus else "") + f" = {total}" + \
        (" (натуральная 20!)" if d == 20 else " (натуральная 1)" if d == 1 else "") + (f"; {extra}" if extra else "")
    return "", text, total


# --------------------------------------------------------------------------
# Отдых по кнопке Мастера; кости хитов на коротком отдыхе
# --------------------------------------------------------------------------
def open_rest(cid):
    """Идущий короткий отдых; долгий — night_open (turntables/rest_night.py)."""
    return get_db().execute("SELECT * FROM rests WHERE campaign_id = ? AND status = 'open' AND kind = 'short' ORDER BY id DESC LIMIT 1",
                            (cid,)).fetchone()


@app.route("/campaign/<int:cid>/rest", methods=["POST"])
@admin_required
def rest_start(cid):
    get_campaign(cid)
    db = get_db()
    kind = "long" if request.form.get("kind") == "long" else "short"
    chars = [ch for ch in load_characters("c.campaign_id = ?", (cid,))
             if str(ch["id"]) in request.form.getlist("pc") and ch["status"] != "dead"]     # погибший не отдыхает
    if not chars:
        flash("Отметьте хотя бы одного персонажа.", "error")
        return redirect(url_for("party", cid=cid))
    if night_open(cid):
        flash("Долгий отдых уже идёт. Сначала завершите его.", "error")
        return redirect(url_for("party", cid=cid))
    if kind == "long":                  # спокойный, со стычкой или сорванный: turntables/rest_night.py
        return night_start(cid, chars, request.form)
    if open_rest(cid):
        flash("Короткий отдых уже идёт. Сначала завершите его.", "error")
        return redirect(url_for("party", cid=cid))
    snap = Snapshot()
    notes, back = [], {}
    for ch in chars:
        snap.char(ch["id"])
        old, st = load_char_state(ch["id"]), load_char_state(ch["id"])
        tracker.short_rest(st, char_ctx(ch), notes)
        temp = rest_choices.resilience(ch, st, chars)          # «Небесное сопротивление»
        save_char_state(ch["id"], st)
        back[ch["id"]] = json.dumps(rest_day.short_back(old, st, char_ctx(ch)) + ([f"временные хиты +{temp}"] if temp else []), ensure_ascii=False)
    pals = pal_rest(cid, "short", snap, pal_picked(request.form))           # напарники отдыхают вместе с отрядом
    rid = db.execute("INSERT INTO rests (campaign_id, kind, created_at) VALUES (?, 'short', ?)", (cid, now())).lastrowid
    snap._add(f"row:rests:{rid}", None)
    for ch in chars:
        did = db.execute("INSERT INTO rest_dice (rest_id, character_id, hp0, back) VALUES (?, ?, ?, ?)",
                         (rid, ch["id"], tracker.current_hp(load_char_state(ch["id"]), char_ctx(ch)), back[ch["id"]])).lastrowid
        snap._add(f"row:rest_dice:{did}", None)
    g.clock_snap = snap                 # окна зарядов и сроки остальных — в ту же отмену отдыха
    items_recharge_prompts(cid, chars, ("short",))     # заряды предметов
    wt = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
    if wt is not None:                  # календарь: короткий отдых — час
        snap.wtime(cid)
        db.execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (wt + 60, cid))
        g.clock_skip = {ch["id"] for ch in chars} | {f"npc:{i}" for i in pals}     # отдыхавшие этот срок уже прожили в самом отдыхе (tracker.pass_time)
        world_time_moved(cid, wt, wt + 60)             # сроки остальных, свет догорает, рассвет
        notes.append(f"🕯 В мире {wcal.passed(wcal.span_text(60))}: теперь {wcal.date_text(wt + 60, cal_cfg(cid), year=False)}, {wcal.time_text(wt + 60)}")
    g.pop("clock_snap", None)
    log_event(cid, ["☕ Короткий отдых: " + ", ".join(ch["name"] for ch in chars)] + notes, kind="rest", undo=snap.dump())
    pal_rest_tell(cid)
    span = {"from": wcal.time_text(wt), "to": wcal.time_text(wt + 60)} if wt is not None else {}
    db.execute("UPDATE rests SET data = ? WHERE id = ?", (json.dumps(dict(span, pals=pals)), rid))
    fx_event(cid, "short-rest", rid=rid, **span)
    db.commit()
    flash("☕ Короткий отдых начат. Игроки увидят окно с костями хитов.", "ok")
    return redirect(url_for("party", cid=cid))


@app.route("/rest/<int:rid>/close", methods=["POST"])
@admin_required
def rest_close(rid):
    db = get_db()
    row = db.execute("SELECT * FROM rests WHERE id = ?", (rid,)).fetchone()
    if row and row["kind"] == "long":
        if row["status"] == "open":
            night_finish(row)
    elif row and row["status"] == "open":
        db.execute("UPDATE rests SET status = 'closed', closed_at = ? WHERE id = ?", (now(), rid))
        log_event(row["campaign_id"], "☕ Короткий отдых завершён", kind="rest")
        rest_done_event(row["campaign_id"], rid)
        rest_day_short(row)              # кому есть что выбрать после короткого отдыха
        db.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return {"ok": True}
    return redirect(url_for("party", cid=row["campaign_id"]) if row else url_for("index"))


def rest_entry(rid, chid):
    db = get_db()
    rest = db.execute("SELECT * FROM rests WHERE id = ?", (rid,)).fetchone()
    entry = db.execute("SELECT * FROM rest_dice WHERE rest_id = ? AND character_id = ?", (rid, chid)).fetchone()
    if rest is None or entry is None:
        abort(404)
    ch = get_character(chid)
    if not (is_admin() or ch["owner_id"] == current_user()["id"]):
        abort(403)
    return rest, entry, ch


def hit_dice_pools(ch, st):
    """Кости хитов по видам: [{"die", "max", "used", "left", "who"}] — у мультикласса их несколько, крупные сначала."""
    n = ch["calc"]["level"]
    return multiclass.pools(ch["calc"], st) or [{"die": 8, "max": n, "used": min(n, st["hd_used"]), "left": max(0, n - st["hd_used"]), "who": ""}]


def hit_dice_info(ch, st, die=None):
    """(кость, модификатор ТЕЛ, сколько осталось, «Выносливый»). die — вид кости у мультикласса; не назван — самая крупная из
    оставшихся, а осталось — костей всех видов."""
    calc, pools = ch["calc"], hit_dice_pools(ch, st)
    con = next(dnd_data.mod(a["score"]) for a in calc["abilities"] if a["id"] == "con")
    one = next((p for p in pools if p["die"] == die), None)
    left = one["left"] if one else sum(p["left"] for p in pools)
    return (one or next((p for p in pools if p["left"]), pools[0]))["die"], con, left, "durable" in calc["feat_ids"]


def hit_die_spend(ch, st, die=None):
    """Списать кость хитов этого вида (на месте) → какая кость списана."""
    dice = multiclass.calc_dice(ch["calc"])
    if len(dice) > 1:
        return multiclass.spend(st, dice, die)
    st["hd_used"] += 1
    return hit_dice_info(ch, st)[0]


def hit_die_heal(ch, st, v, low=0):
    """Сколько лечит кость хитов, на которой выпало v: + ТЕЛ, не меньше low (с «Выносливым» — 2 × ТЕЛ). → (хиты, почему меньше)."""
    _, con, _, durable = hit_dice_info(ch, st)
    heal = max(low, v + con, 2 * con if durable else 0) + sum(max(0, r.get("hd") or 0) for r in tracker.rest_rows(ch["calc"]))
    if ch["calc"]["boon"]["hd2"]:          # «Благословение затягивающихся ран»
        heal *= 2
    ill = max((m.get("hdh") or 0 for m in st.get("marks") or []), default=0)        # болезнь: 1 — половина, 2 — кости не лечат (turntables/diseases.py)
    if not ill:
        return heal, ""
    why = "болезнь: " if any(m.get("hdh") and m.get("eye") != "own" for m in st.get("marks") or []) else ""       # видит один игрок — столу причину не называем
    return (heal // 2, f", {why}половина") if ill == 1 else (0, f", {why}хиты не вернулись")


def rest_lock(ch, st, dice, v):
    """Кость хитов потрачена: герой лечится на выпавшее + ТЕЛ (с «Выносливым» — не меньше 2 × ТЕЛ). Последний кубик в dice закрепляется."""
    die, con, _, _ = hit_dice_info(ch, st, dice[-1].get("die"))
    heal, why = hit_die_heal(ch, st, v)
    ctx = char_ctx(ch)
    before = tracker.hp_str(st, ctx)
    hit_die_spend(ch, st, die)
    tracker.heal(st, ctx, heal, [])
    dice[-1] = {"v": v, "locked": True, "heal": heal, **({"die": die} if ch["calc"].get("classes") else {})}
    more = "".join(f", {n} +{x}" for n, x in rest_auto(ch, st, dice))        # «Железный желудок» — вместе с первой костью
    more += tracker.rest_die(st, ctx, first=len([d for d in dice if d.get("v")]) == 1)
    save_char_state(ch["id"], st)
    return heal, (f"{ch['name']}: кость хитов к{die} — выпало {v}{' ' + dnd_data.fmt_mod(con) + ' ТЕЛ' if con else ''}"
                  f"{why} = +{heal} хитов{more} ({before} → {tracker.hp_str(st, ctx)})")


@app.route("/rest/<int:rid>/<int:chid>", methods=["GET", "POST"])
@login_required
def rest_dice(rid, chid):
    """Окно костей хитов. Та же запись из сцены «Привал» (static/fx-table.js): action=spend — кость и выпавшее разом, ответ — JSON."""
    rest, entry, ch = rest_entry(rid, chid)
    db = get_db()
    dice = json.loads(entry["dice"] or "[]")
    st = load_char_state(chid)
    pools = hit_dice_pools(ch, st)
    many = len(pools) > 1               # мультикласс: какую кость бросить — решает игрок
    want = request.form.get("die", type=int) if many else None
    if many and request.form.get("action") == "lock" and dice:
        want = dice[-1].get("die")
    die, con, left, durable = hit_dice_info(ch, st, want)
    if request.method == "POST":
        none_left = f"Костей хитов к{die} не осталось." if want else "Костей хитов не осталось."
        scene = request.headers.get("X-Requested-With") == "fetch" and request.form.get("from") == "scene"
        if rest["status"] != "open":
            if scene:
                return {"ok": False, "closed": True, "error": "Отдых уже завершён."}
            flash("Отдых уже завершён.", "error")
            return redirect(url_for("party", cid=ch["campaign_id"]))
        action, kit_of = request.form.get("action"), request.form.get("kit", type=int)
        snap = Snapshot().char(chid).row("rest_dice", entry["id"])
        if action == "spend":
            v = request.form.get("value", type=int) or 0
            error = ("Погибший не восстанавливает хиты: кости хитов не тратятся." if ch["status"] == "dead" else
                     "Вы уже закончили отдых." if entry["done"] else none_left if left <= 0 else
                     "" if 1 <= v <= die else f"На к{die} выпадает число от 1 до {die}.")
            error = error or medkit_pay(entry, ch, kit_of)      # хоумрул: перед первой костью — заряд набора целителя
            if error:
                return {"ok": False, "error": error, "kits": medkit_need(ch["campaign_id"], entry)}
            snap = Snapshot().char(chid).row("rest_dice", entry["id"])
            if not dice or dice[-1]["locked"]:          # кубик мог уже ждать числа в обычном окне отдыха
                dice.append({"v": None, "locked": False})
            if many:
                dice[-1]["die"] = die
            heal, text = rest_lock(ch, st, dice, v)
            db.execute("UPDATE rest_dice SET dice = ? WHERE id = ?", (json.dumps(dice), entry["id"]))
            log_event(ch["campaign_id"], text, kind="rest", undo=snap.dump(), private_to=ch["owner_id"])
            bump(ch["campaign_id"])
            db.commit()
            return {"ok": True, "heal": heal, "left": sum(p["left"] for p in hit_dice_pools(ch, st)), "food": rest_food(rid, dice),
                    "pools": hit_dice_pools(ch, st) if many else None,
                    "extra": [{"name": d["name"], "heal": d["heal"]} for d in dice[max(i for i, d in enumerate(dice) if not d.get("x")) + 1:]]}       # «Железный желудок», горячая еда
        if action == "food":            # «Особая еда» повара (turntables/feat_dice.py)
            heal, text, error = ((0, "", "Вы уже закончили отдых.") if entry["done"] or ch["status"] == "dead" else
                                 rest_eat(rid, ch, st, dice, request.form.get("value", type=int)))
            if not error:
                db.execute("UPDATE rest_dice SET dice = ? WHERE id = ?", (json.dumps(dice), entry["id"]))
                log_event(ch["campaign_id"], text, kind="rest", undo=snap.dump(), private_to=ch["owner_id"])
                bump(ch["campaign_id"])
                db.commit()
            if scene:
                return {"ok": False, "error": error} if error else {"ok": True, "heal": heal}
            if error:
                flash(error, "error")
            return redirect(url_for("rest_dice", rid=rid, chid=chid))
        if action == "add":
            if dice and not dice[-1]["locked"]:
                flash("Сначала внесите и закрепите значение на предыдущем кубике.", "error")
            elif left <= 0:
                flash(none_left, "error")
            elif entry["done"]:
                flash("Вы уже закончили отдых.", "error")
            elif error := medkit_pay(entry, ch, kit_of):
                flash(error, "error")
            else:
                dice.append({"v": None, "locked": False, **({"die": die} if many else {})})
                db.execute("UPDATE rest_dice SET dice = ? WHERE id = ?", (json.dumps(dice), entry["id"]))
        elif action == "lock":
            try:
                v = int(request.form.get("value", ""))
            except ValueError:
                v = 0
            if ch["status"] == "dead":
                flash("Погибший не восстанавливает хиты: кости хитов не тратятся.", "error")
            elif not dice or dice[-1]["locked"]:
                flash("Нечего закреплять: сначала добавьте кубик.", "error")
            elif not 1 <= v <= die:
                flash(f"Значение должно быть от 1 до {die}.", "error")
            else:
                _, text = rest_lock(ch, st, dice, v)
                db.execute("UPDATE rest_dice SET dice = ? WHERE id = ?", (json.dumps(dice), entry["id"]))
                log_event(ch["campaign_id"], text, kind="rest", undo=snap.dump(), private_to=ch["owner_id"])
        elif action == "done":
            if dice and not dice[-1]["locked"]:
                if scene:
                    return {"ok": False, "error": "Впишите, что выпало на добавленном кубике."}
                flash("Добавленный кубик удалить нельзя. Впишите и закрепите его значение.", "error")
                return redirect(url_for("rest_dice", rid=rid, chid=chid))
            snap.row("rests", rid)
            db.execute("UPDATE rest_dice SET done = 1 WHERE id = ?", (entry["id"],))
            log_event(ch["campaign_id"], f"{ch['name']}: короткий отдых — потрачено костей хитов: "
                      f"{sum(1 for d in dice if d['locked'] and not d.get('x'))}", kind="rest", undo=snap.dump(), private_to=ch["owner_id"])
            if not entry["done"] and not db.execute("SELECT 1 FROM rest_dice WHERE rest_id = ? AND done = 0", (rid,)).fetchone():
                db.execute("UPDATE rests SET status = 'closed', closed_at = ? WHERE id = ?", (now(), rid))     # отдохнули все — привал окончен
                log_event(ch["campaign_id"], "☕ Короткий отдых завершён", kind="rest")
                rest_done_event(ch["campaign_id"], rid)
                rest_day_short(db.execute("SELECT * FROM rests WHERE id = ?", (rid,)).fetchone())
        bump(ch["campaign_id"])
        db.commit()
        if scene:
            return {"ok": True}
        return redirect(url_for("rest_dice", rid=rid, chid=chid))
    return render_template("rest.html", rest=rest, entry=entry, ch=ch, dice=dice, die=die, con=con, left=left, pools=pools if many else None,
                           durable=durable, tv=tracker_view(ch, st), food=rest_food(rid, dice) if rest["status"] == "open" and not entry["done"] else None,
                           kits=medkit_need(ch["campaign_id"], entry) if rest["status"] == "open" else None)


# --------------------------------------------------------------------------
# Повышение уровня
# --------------------------------------------------------------------------
def spell_class_id(calc):
    cls = (calc["cls"] or {}).get("id")
    sub = (calc["subclass"] or {}).get("id")
    if sub in dnd_data.THIRD_CASTER_SUBCLASSES:
        return dnd_data.SUB_MAGIC[sub][1]
    return cls if cls in dnd_data.FULL_CASTERS + dnd_data.HALF_CASTERS + dnd_data.HALF_UP_CASTERS + list(dnd_data.OWN_SLOTS) else None


def open_choice(need, calc):
    """Требование варианта («к своей стихии»): набор need[0] ещё не выбран, но выбирают его сейчас. → «Стихия: Огонь» или ""."""
    slot = (calc.get("slots") or {}).get(need[0]) if need else None
    if not slot or slot["n"] is None or len(calc["chosen"].get(need[0], [])) >= slot["n"]:
        return ""
    return f"{class_options.OPTIONS[need[0]]['name']}: {class_options.OPTIONS[need[0]]['by_id'][need[1]]['name']}"


def pick_options(set_id, slot, calc, data, exclude=(), banned=()):
    """Варианты, которые можно выбрать в наборе set_id для персонажа calc: [{id, name, desc, src, group}].
    banned — заклинания, запрещённые в кампании: в наборах типа spell не предлагаются."""
    spec = class_options.OPTIONS[set_id]
    chosen = set((data.get("choices") or {}).get(set_id, [])) | set(exclude)
    level = calc["level"]
    out = []
    if spec["type"] == "opt":
        info = {"level": level, "choices": data.get("choices") or {}, "sub": (calc.get("subclass") or {}).get("id"),
                "spells_en": {sp["en"] for sp in calc["spells"]}}
        for it in spec["items"]:
            if it["id"] in chosen or (slot.get("only") and it["id"] not in slot["only"]):
                continue
            req = it.get("req") or {}
            late = open_choice(req.get("chosen"), calc)          # «стихия огня», а стихию берут тут же: вариант появится вслед за ней
            if not class_options.item_req_ok(dict(it, req={k: v for k, v in req.items() if k != "chosen"}) if late else it, info):
                continue
            note = [late] if late else []
            if req.get("lvl"):
                note.append(f"с {req['lvl']} ур.")
            if req.get("pact"):
                note.append(class_options.OPTIONS["pact"]["by_id"][req["pact"]]["name"])
            out.append({"id": it["id"], "name": it["name"], "desc": it["desc"], "src": it["src"], "group": "",
                        "req": ", ".join(note), **({"needs_set": req["chosen"][0], "needs": req["chosen"][1]} if late else {})})
    elif spec["type"] == "skill":
        have = {x["id"]: x for x in calc["skills"]}
        pool = spec.get("from") or [x["id"] for x in dnd_data.SKILLS]
        for sid in pool:
            sk = have.get(sid)
            if sid in chosen or not sk:
                continue
            if spec.get("mode") == "expert" and not spec.get("from"):
                if not sk["prof"] or sk["expert"]:
                    continue        # компетентность — только во владеемом навыке
            elif sk["expert"] if spec.get("mode") == "up" else sk["prof"] and spec.get("mode") != "expert":          # up — владение, а у владеющего — удвоенный бонус
                continue
            out.append({"id": sid, "name": sk["name"], "desc": f"{sk['ability']}, сейчас {sk['bonus']}", "src": "", "group": "", "req": ""})
    elif spec["type"] == "spell":
        known = chosen if spec.get("known") else {sp["id"] for sp in calc["spells"]} | chosen          # known — известные герою тоже подходят
        book = set(data.get("spell_ids", []))      # «из книги» — только записанные заклинания
        lv = spec.get("level")
        maxl = dnd_data.max_spell_level((calc["cls"] or {}).get("id"), (calc["subclass"] or {}).get("id"), level)
        classes = spec.get("classes")
        picked = (data.get("choices") or {}).get(spec.get("class_from")) or []
        if picked and not spec.get("class_all"):
            classes = picked[:1]      # R21: класс, выбранный для черты
        elif picked and len(picked) >= (((calc.get("slots") or {}).get(spec["class_from"]) or {}).get("n") or 0):
            classes = picked          # class_all — списки всех выбранных классов («Открытия в магии»); класс ещё выбирают — покажем все, лишнее скроет форма
        names = {n.lower() for n in spec.get("names", [])}
        for sp in dnd_data.SPELLS:
            if sp["id"] in banned:
                continue
            if spec.get("book"):
                if sp["id"] not in book or sp["id"] in chosen:
                    continue
            elif sp["id"] in known:
                continue
            if names and sp["en"].lower() not in names:
                continue
            if sp.get("hb") and not (names or classes or spec.get("book") or sp["id"] in calc.get("expanded", [])):
                continue          # homebrew-заклинание — только из списка архетипа, в «любое заклинание» не попадает
            if lv == "max":
                if not 1 <= sp["level"] <= max(1, maxl) and sp["level"] != 0:
                    continue
            elif isinstance(lv, list):
                if sp["level"] not in lv:
                    continue
            elif lv is not None and sp["level"] != lv:
                continue
            if classes and not set(classes) & set(sp["classes"]):
                # расширенный список покровителя (например, «Желание» у гения) тоже подходит для арканума
                if not (sp["id"] in set(calc.get("expanded", [])) and (calc["cls"] or {}).get("id") in classes):
                    continue
            if spec.get("school") and sp["school"] not in spec["school"]:
                continue
            if spec.get("ritual") and not sp["ritual"]:
                continue
            out.append({"id": sp["id"], "name": sp["name"], "desc": f"{sp['en']} ({sp['school'].lower()})", "src": "",
                        "group": "Заговоры" if sp["level"] == 0 else f"{sp['level']} круг", "req": "", "level": sp["level"],
                        "classes": sp["classes"]})
        out.sort(key=lambda x: (x["level"], x["name"]))
    elif spec["type"] == "ability":
        for a in calc["abilities"]:
            if a["id"] in (spec.get("from") or []) and a["id"] not in chosen:
                out.append({"id": a["id"], "name": a["name"], "desc": f"сейчас {a['score']}", "src": "", "group": "", "req": ""})
    elif spec["type"] == "weapon":
        for w in inventory.EQUIPMENT["weapons"]:
            if w["id"] in chosen or w["category"] not in ("simple", "martial"):
                continue
            if spec.get("filter") == "kensei" and not (("heavy" not in w["props"] and "special" not in w["props"]) or w["id"] == "longbow"):
                continue
            if spec.get("filter") == "blade" and (w["ranged"] or "two_handed" in w["props"]):
                continue
            out.append({"id": w["id"], "name": w["name"], "desc": f"{w['damage']} {w['dtype']}" + (", дальнобойное" if w["ranged"] else ""),
                        "src": "", "group": "", "req": ""})
    return out


def swap_allowed(set_id, need, new_level, calc):
    """Можно ли при этом повышении заменить один уже выбранный вариант набора."""
    rule = class_options.OPTIONS[set_id].get("swap")
    if rule == "level":
        return True
    if rule == "gain":
        return need > 0
    if isinstance(rule, list):
        return new_level in rule
    if rule == "asi_variant" and new_level in classes_data.asi_levels(calc["cls"]["id"]):
        variants = set((calc.get("chosen") or {}).get(f"tce_{calc['cls']['id']}", []))
        return bool(variants & {"martial_versatility", "sorcerous_versatility"})
    return False


def grown(ch, data):
    """Герой после повышения: (лист, его расчёт глазами растущего класса, общий расчёт). ch — герой до повышения (у мультикласса —
    levelup_as), data — его лист с уже сделанными на этом повышении выборами."""
    cid_ = ch["calc"]["cls"]["id"]
    full = multiclass.raised(ch.get("whole") or ch["data"], data, cid_)
    calc = dnd_data.compute(full)
    return full, multiclass.part(calc, cid_), calc


def levelup_as(ch, cid_):
    """Герой глазами класса, который растёт: calc и data — этого класса, whole и whole_calc — всего героя."""
    calc, own = ch["calc"], multiclass.part(ch["calc"], cid_)
    if own and not calc.get("classes"):
        return ch
    return dict(ch, whole=ch["data"], whole_calc=calc, data=multiclass.as_class(ch["data"], cid_), calc=own or multiclass.new_part(calc, cid_))


def plan_picks(ch, new_level, sub_id):
    """Выборы на новом уровне (с подклассом sub_id): сколько добавить в каждом наборе, из чего и можно ли заменить."""
    data = json.loads(json.dumps(ch["data"]))
    data["level"], data["subclass"] = new_level, sub_id or ""
    calc = grown(ch, data)[1]
    old_slots = ch["calc"].get("slots") or {}
    set_of, mine = calc.get("set_of") or {}, calc["cls"]["id"]      # мультикласс: выборы других классов на этом уровне не меняются
    out = []
    tce_on = campaign_rules(ch["campaign_id"])["tce"] if ch.get("campaign_id") else True
    banned = campaign_spells_banned(ch)
    for set_id, slot in calc["slots"].items():
        spec = class_options.OPTIONS[set_id]
        chosen = calc["chosen"].get(set_id, [])
        if set_of.get(set_id) not in (None, "", mine):
            continue
        if set_id.startswith("tce_") and not tce_on:
            continue          # Мастер выключил опциональные умения Tasha в кампании
        if slot["n"] is None:
            options = pick_options(set_id, slot, calc, data, banned=banned)
            new_only = [o for o in options if o["req"].startswith(f"с {new_level} ур.") or set_id not in old_slots]
            if new_only:
                out.append({"set": set_id, "name": spec["name"], "type": spec["type"], "need": 0, "optional": True,
                            "options": options, "from": slot["from"], "swap": [], "known": []})
            continue
        need = max(0, slot["n"] - len(chosen))
        swap = swap_allowed(set_id, need, new_level, calc) and chosen
        if not need and not swap:
            continue
        if spec.get("rest"):
            continue      # выбирают только после отдыха (turntables/rest_choices.py)
        if spec.get("optional") and (old_slots.get(set_id) or {}).get("n") == slot["n"]:
            continue      # необязательный выбор, который был и раньше, — не напоминаем на каждом уровне
        if spec["type"] == "ability":
            continue      # +1 от черты выбирается рядом с самой чертой (блок «Увеличение характеристик»)
        out.append({"set": set_id, "name": spec["name"], "type": spec["type"], "need": need, "class_from": spec.get("class_from"),
                    "class_all": " ".join(calc["chosen"].get(spec["class_from"], [])) if spec.get("class_all") else None, "optional": bool(spec.get("optional")), "options": pick_options(set_id, slot, calc, data, banned=banned),
                    "from": slot["from"], "swap": [option_name(set_id, x) for x in chosen] if swap else [],
                    "known": [option_name(set_id, x) for x in chosen]})
    return out, calc


def apply_picks(data, picks, form, errors):
    """Записывает в data["choices"] выбранное в форме повышения уровня; возвращает строки для лога."""
    parts = []
    choices = data.setdefault("choices", {})
    for pk in picks:
        allowed = {o["id"]: o for o in pk["options"] if not o.get("needs_set") or o["needs"] in form.getlist(f"pick:{o['needs_set']}")}
        vals = [v for v in dict.fromkeys(form.getlist(f"pick:{pk['set']}")) if v in allowed]
        limit = pk["need"] if pk["need"] else (None if pk["optional"] and pk["type"] == "opt" else 0)
        if limit is not None:
            vals = vals[:limit]
        if pk["need"] and not pk["optional"] and len(vals) < min(pk["need"], len(allowed)):
            errors.append(f"{pk['name']}: выберите ещё {min(pk['need'], len(allowed)) - len(vals)}.")
        lst = choices.setdefault(pk["set"], [])
        frm, to = form.get(f"swap_from:{pk['set']}"), form.get(f"swap_to:{pk['set']}")
        if pk["swap"] and frm in lst and to in allowed and to not in vals:
            lst[lst.index(frm)] = to
            parts.append(f"{pk['name']}: «{option_name(pk['set'], frm)['name']}» → «{allowed[to]['name']}»")
        if vals:
            lst.extend(v for v in vals if v not in lst)
            parts.append(f"{pk['name']}: " + ", ".join(allowed[v]["name"] for v in vals))
    return parts


PROF_GROUPS = {"skill": "Навыки", "tool": "Инструменты", "language": "Языки", "armor": "Доспехи", "weapon": "Оружие", "save": "Спасброски"}


def feat_prof_picks(data, fid):
    """Навыки, инструменты и языки на выбор от черты fid (она уже в data): те же выборы, что в конструкторе, — [{set, need, options…}]."""
    return source_prof_picks(data, f"feat:{fid}", dnd_data.FEATS_BY_ID[fid]["name"])


def class_prof_picks(data, cid_):
    """То же — от нового класса героя (мультикласс): навык, музыкальный инструмент."""
    return source_prof_picks(data, f"multiclass:{cid_}", dnd_data.CLASSES_BY_ID[cid_]["name"])


def source_prof_picks(data, src, name):
    res, known, out = proficiencies.resolve(data), proficiencies.index(), []
    skills = {x["id"]: x for x in dnd_data.compute(data)["skills"]}
    for c in res["choices"]:
        if not c["id"].startswith((src + ":", f"replace:{src}:")):
            continue
        rows = [known[x] for x in c["pool"] if x in known and x not in res["owned"]]
        rows.sort(key=lambda r: list(PROF_GROUPS).index(r["kind"]) if r["kind"] in PROF_GROUPS else 9)
        opts = [{"id": r["id"], "name": r["name"], "src": "", "req": "", "group": PROF_GROUPS.get(r["kind"], ""), "desc":
                 f"{skills[r['id'][6:]]['ability']}, сейчас {skills[r['id'][6:]]['bonus']}" if r["kind"] == "skill" and r["id"][6:] in skills else ""}
                for r in rows]
        need = min(c["n"], len(opts)) - len(c["selected"])
        if need > 0:
            out.append({"set": "prof:" + c["id"], "name": c["label"].split(": ", 1)[-1], "type": "prof", "need": need, "optional": bool(c.get("optional")),
                        "options": opts, "from": [name], "swap": [], "known": []})
    return out


def apply_prof_picks(data, picks, form, errors):
    """Владения, выбранные вместе с чертой или новым классом: в proficiency_choices, как из конструктора. Возвращает строки для лога."""
    parts = []
    for pk in picks:
        allowed = {o["id"]: o["name"] for o in pk["options"]}
        vals = [v for v in dict.fromkeys(form.getlist("pick:" + pk["set"])) if v in allowed][:pk["need"]]
        if len(vals) < pk["need"] and not pk["optional"]:
            errors.append(f"{pk['name']}: выберите ещё {pk['need'] - len(vals)}.")
        if vals:
            data["proficiency_choices"] = {**(data.get("proficiency_choices") or {}), pk["set"][5:]: vals}
            parts.append(f"{pk['name']}: " + ", ".join(allowed[v] for v in vals))
    return parts


def nested_picks(ch, plan):
    """Выборы, которые откроет вариант или черта, выбранные на этом повышении (R04, R05): [{parent, picks}].
    parent — "pick:<набор>=<вариант>" (Договор гримуара → 3 заговора) или "feat=<черта>" («Посвящённый в магию»)."""
    if plan["needs_sub"]:
        return []
    data, new, sid = ch["data"], plan["new"], (ch["calc"]["subclass"] or {}).get("id")
    base = {pk["set"]: pk["need"] for pk in plan["picks"]}
    out = []

    def opened(d2):
        # набор уже есть на странице (колдун меняет воззвание и берёт «Адепта таинств») — здесь только прибавка от черты, замена там
        return [dict(x, need=x["need"] - base[x["set"]], swap=[]) if x["set"] in base else x
                for x in plan_picks(dict(ch, data=d2), new, sid)[0]
                if x["need"] > base.get(x["set"], 0)]
    for pk in plan["picks"]:
        spec = class_options.OPTIONS[pk["set"]]
        if spec["type"] != "opt":
            continue
        for o in pk["options"]:
            it = spec["by_id"].get(o["id"])
            if it and any(one.get("picks") for one in class_options._fx_list(it.get("fx"))):
                d2 = json.loads(json.dumps(data))
                d2.setdefault("choices", {}).setdefault(pk["set"], []).append(o["id"])
                more = opened(d2)
                if more:
                    out.append({"parent": f"pick:{pk['set']}={o['id']}", "picks": more})
    if plan["asi"] and plan["feat_ok"]:
        for ft in dnd_data.FEATS:
            rule = class_options.FEAT_RULES.get(ft["id"]) or {}
            own = [p for p in rule.get("picks", []) if not p["set"].startswith("asi_") and p["set"] != "elemental_type"]
            grants = proficiencies.rules().get("feat:" + ft["id"])
            if not (own or grants) or (ft["id"] in data.get("feats", []) and not dnd_data.feat_repeatable(ft["id"])):
                continue
            d2 = json.loads(json.dumps(data))
            d2.setdefault("feats", []).append(ft["id"])
            more = opened(d2) if own else []
            prof = feat_prof_picks(d2, ft["id"]) if grants else []
            for pk in more:      # компетентность в навыке, который даёт эта же черта: виден, когда навык отмечен выше
                if class_options.OPTIONS[pk["set"]].get("mode") == "expert" and not class_options.OPTIONS[pk["set"]].get("from"):
                    have = {o["id"] for o in pk["options"]}
                    pk["options"] = pk["options"] + [dict(o, id=o["id"][6:], needs=o["id"], group="") for p in prof for o in p["options"]
                                                     if o["id"].startswith("skill:") and o["id"][6:] not in have]
            more = prof + more
            if more:
                out.append({"parent": f"feat={ft['id']}", "picks": more})
    return out


SUB_SWAP_SCHOOLS = {"aberrant_mind": ("Прорицание", "Очарование"), "clockwork": ("Ограждение", "Преобразование")}
SUB_SWAP_LISTS = {"greenblood": ("sorcerer", "druid")}          # заклинание архетипа — на любое того же круга из этих списков


def levelup_magic(ch, sid, new):
    """Заклинания нового уровня с подклассом sid: сколько заговоров и заклинаний выбрать, из чего, ограничения школ
    и что добавится само (R17: заклинания подкласса и умений). Для каждого варианта подкласса — своё (R01)."""
    calc, data = ch["calc"], ch["data"]
    cid_ = calc["cls"]["id"]
    data_new = {**data, "subclass": sid or "", "level": new}
    _full, calc_new, all_new = grown(ch, data_new)
    common = [sp for sp in all_new["spells"] if sp.get("by") == [""]]       # мультикласс: заклинания расы и черт — общие, не от класса
    # долги выбора (R02, R03): положено на новом уровне минус уже выбранное — недобор прошлых уровней не теряется;
    # заговоры, данные умением (Волшебная рука у ловкача), игрок не выбирает
    cnt = spell_counts(calc_new, data_new)
    new_cantrips = max(0, (cnt["want_c"] or 0) - cnt["have_c"])
    new_spells = max(0, (cnt["want_s"] or 0) - cnt["have_s"])
    if cid_ in dnd_data.BOOK_CLASSES:
        new_spells = max(2, new_spells)      # два бесплатных в книгу на каждом уровне, даже если переписано больше
    sc = spell_class_id(calc_new)
    max_lvl = dnd_data.max_spell_level(cid_, sid, new)
    # уже известные и те, что на новом уровне выдадут умения (Волшебная рука ловкача, заклинания домена), не предлагаются
    known = set(data.get("spell_ids", [])) | {sp["id"] for sp in calc["spells"]} | {sp["id"] for sp in calc_new["spells"] + common if sp["tag"]}
    extra_lists = set(calc_new.get("spell_lists", []))
    expanded = set(calc_new.get("expanded", []))
    tce_on = campaign_rules(ch["campaign_id"])["tce"] if ch.get("campaign_id") else True
    banned = campaign_spells_banned(ch)       # запреты кампании: новые, замена известного и замена заклинания подкласса
    listed = lambda sp: sp["id"] not in banned and ((sc in sp["classes"] and (tce_on or not dnd_data.tce_spell(sp, sc))) or
                                                   extra_lists & set(sp["classes"]) or sp["id"] in expanded)      # noqa: E731
    spells = [sp for sp in dnd_data.SPELLS if sc and listed(sp)
              and sp["level"] <= max_lvl and sp["id"] not in known] if (new_cantrips or new_spells) else []
    # Мистический рыцарь/ловкач: заклинания вне своих школ — только по числу «свободных» выборов (3, 8, 14, 20 ур.)
    school = dnd_data.third_school_status(sid, new, data.get("spell_ids", []))
    if school:
        spells = [{**sp, "exception": True} if sp["level"] >= 1 and sp["school"] not in school["schools"] else sp
                  for sp in spells if sp["level"] == 0 or sp["school"] in school["schools"] or school["left"] > 0]
    had = {sp["id"] for sp in calc["spells"]}
    auto = [sp for sp in calc_new["spells"] if sp["tag"] and sp["id"] not in had]
    had_all = {sp["id"] for sp in (ch.get("whole_calc") or calc)["spells"]} | {sp["id"] for sp in auto}
    auto += [sp for sp in common if sp["tag"] and sp["id"] not in had_all]
    # R18: замена одного известного заклинания (бард, следопыт, чародей, колдун, мистические рыцарь и ловкач) — на
    # заклинание своего списка доступного круга; у рыцаря и ловкача итог проверяется по школам
    swap_from, swap_to = [], []
    if (cid_ in classes_data.SPELLS_KNOWN or sid in dnd_data.THIRD_CASTER_SUBCLASSES) and sid == (calc["subclass"] or {}).get("id"):
        granted = {sp["id"] for sp in calc["spells"] if sp["tag"]}
        swap_from = sorted((dnd_data.SPELLS_BY_ID[i] for i in dict.fromkeys(data.get("spell_ids", []))
                            if i in dnd_data.SPELLS_BY_ID and dnd_data.SPELLS_BY_ID[i]["level"] > 0 and i not in granted),
                           key=lambda s: (s["level"], s["name"]))
        if swap_from:
            schools = dnd_data.THIRD_CASTER_SCHOOLS.get(sid)
            swap_to = [dict(sp, exception=bool(schools and sp["school"] not in schools)) for sp in dnd_data.SPELLS
                       if sc and 1 <= sp["level"] <= max_lvl and sp["id"] not in known
                       and listed(sp)]
    # особое правило подкласса: заклинание подкласса — на заклинание того же круга определённых школ
    sub_from, sub_to = [], []
    if sid in SUB_SWAP_SCHOOLS and sid == (calc["subclass"] or {}).get("id"):
        sub_from = [sp for sp in calc["spells"] if sp["tag"].startswith("всегда подготовлено") and sp["level"] > 0]
        sub_to = [sp for sp in dnd_data.SPELLS if 1 <= sp["level"] <= max_lvl and sp["id"] not in known and sp["id"] not in banned
                  and sp["school"] in SUB_SWAP_SCHOOLS[sid] and {"sorcerer", "warlock", "wizard"} & set(sp["classes"])]
    if sid in SUB_SWAP_LISTS and sid == (calc["subclass"] or {}).get("id"):
        sub_from = [sp for sp in calc["spells"] if sp["tag"].startswith("всегда подготовлено") and sp["level"] > 0]
        sub_to = [sp for sp in dnd_data.SPELLS if 1 <= sp["level"] <= max_lvl and sp["id"] not in known and sp["id"] not in banned and set(SUB_SWAP_LISTS[sid]) & set(sp["classes"])]
    return {"new_cantrips": new_cantrips, "new_spells": new_spells, "spells": spells, "school": school,
            "max_spell_level": max_lvl, "auto": auto, "swap_from": swap_from, "swap_to": swap_to,
            "sub_swap_from": sub_from, "sub_swap_to": sub_to,
            "sub_swap_schools": SUB_SWAP_SCHOOLS.get(sid, ())}


def levelup_plan(ch):
    """Всё, что даёт следующий уровень."""
    calc, data = ch["calc"], ch["data"]
    cls = calc["cls"]
    old, new = calc["level"], min(20, calc["level"] + 1)
    cid_, sid = cls["id"], (calc["subclass"] or {}).get("id")
    mods = {a["id"]: dnd_data.mod(a["score"]) for a in calc["abilities"]}
    die = cls["hit_die"]
    per_level = (calc["subrace"] or {}).get("hp_per_level", 0) + sum(f.get("hp_per_level", 0) for f in calc["feats"])
    needs_sub = not sid and new >= cls["subclass_level"]
    race_id = race_copy.kind_of(calc["race"])
    camp = campaign_rules(ch["campaign_id"]) if ch.get("campaign_id") else rules_of({})      # выключенные Мастером подклассы не предлагаются
    sub_options = [{"id": x["id"], "name": x["name"], "desc": x["desc"], "src": x.get("src", ""), "only": x.get("only"),
                    "features": [f for f in classes_data.features_up_to(cid_, x["id"], new) if f[4]],
                    "picks": plan_picks(ch, new, x["id"])[0], "magic": levelup_magic(ch, x["id"], new)}
                   for x in cls["subclasses"] if (not x.get("only") or x["only"] == race_id)
                   and not book_rules.sub_off(camp, cid_, x["id"])] if needs_sub else []
    no_subs = needs_sub and not sub_options         # выбирать не из чего: уровень применяется без подкласса
    needs_sub = needs_sub and not no_subs
    picks, calc_new = plan_picks(ch, new, sid) if not needs_sub else ([], None)
    feats_new = classes_data.features_at(cid_, sid, new)
    whole, (full, _own, all_new) = ch.get("whole_calc") or calc, grown(ch, data)
    per_level += dnd_data.hp_by_level(all_new) - dnd_data.hp_by_level(whole)         # умения: число может вырасти за все уровни сразу
    if all_new.get("classes"):          # ячейки общие для всех классов
        (s_old, pact_old), (s_new, pact_new) = multiclass.slots(whole), multiclass.slots(all_new)
    else:
        s_old, pact_old = dnd_data.spell_slots(cid_, sid, old)
        s_new, pact_new = dnd_data.spell_slots(cid_, sid, new)
    inf_lv = class_links.level(cid_, sid or "", new, "artificer", "Инфузии")
    new_inf = max(0, infusions_known(new, cid_, sid) - len(data.get("infusions", []))) if inf_lv else 0
    magic = levelup_magic(ch, sid, new)
    max_lvl = magic["max_spell_level"]
    have_inf = set(data.get("infusions", []))
    inf_can = [i for i in classes_data.infusion_choices() if i["level"] <= inf_lv and i["id"] not in have_inf] if inf_lv else []
    hero_old = multiclass.hero_level(calc) if old else multiclass.hero_level(whole)
    expertise_n = max(0, expertise_of(all_new) - len(set(data.get("expertise", []))))
    fresh = not old                     # новый класс героя: владения второго класса и навык
    prof_picks = class_prof_picks(full, cid_) if fresh else []
    prof_from = all_new if fresh else calc
    prof_skills = [x for x in prof_from["skills"] if x["prof"] and not x["expert"]]
    # компетентность в навыке, который даёт этот же класс: видна, когда навык отмечен выше
    prof_skills += [{"id": o["id"][6:], "name": o["name"], "bonus": o["desc"].split("сейчас ")[-1], "needs": o["id"]}
                    for pk in prof_picks for o in pk["options"] if o["id"].startswith("skill:")] if expertise_n else []
    # плут может отдать компетентность воровским инструментам вместо одного из навыков
    prof_skills += [{"id": i, "name": name, "bonus": dnd_data.fmt_mod(mods[ab] + calc["prof_n"])}
                    for i, (owner, name, ab) in dnd_data.TOOL_EXPERTISE.items()
                    if cid_ == owner and i in prof_from["proficiencies"]["owned"] and i not in data.get("expertise", [])]
    return {
        # old и new — уровень класса; hero_old и hero_new — героя: у одного класса это одно и то же
        "hero_old": hero_old, "hero_new": min(20, hero_old + 1), "multi": bool(all_new.get("classes")), "fresh": fresh, "cls_id": cid_,
        "cls_name": cls["name"], "prof_picks": prof_picks, "profs": levelup_view.class_profs(whole, cid_) if fresh else None,
        "pact_old": pact_old, "dice_old": multiclass.dice_text(multiclass.calc_dice(whole)), "dice_new": multiclass.dice_text(multiclass.calc_dice(all_new)),
        "old": old, "new": new, "die": die, "avg": die // 2 + 1, "con": mods["con"], "per_level": per_level,
        "features": feats_new, "scaling": classes_data.scaling_diff(cid_, sid, new, mods, min(20, hero_old + 1)),
        "slots_old": s_old, "slots_new": s_new, "pact": pact_new, "max_spell_level": max_lvl,
        "needs_sub": needs_sub, "no_subs": no_subs, "sub_options": sub_options, "sub_label": cls["subclass_label"],
        "subs_none": no_subs and not cls["subclasses"],          # у класса их нет вовсе, а не выключены в кампании
        "hp_policy": campaign_rules(ch["campaign_id"])["hp_mode"] if ch.get("campaign_id") else "choice",
        "asi": new in classes_data.asi_levels(cid_), "feat_ok": new not in (campaign_feats_off(ch["campaign_id"]) if ch.get("campaign_id") else ()),
        "new_cantrips": magic["new_cantrips"], "new_spells": magic["new_spells"], "school": magic["school"],
        "spells": magic["spells"], "auto_spells": magic["auto"], "prepared": levelup_view.prepares(cid_, sid), "book": cid_ in dnd_data.BOOK_CLASSES,
        "swap_from": magic["swap_from"], "swap_to": magic["swap_to"], "sub_swap_from": magic["sub_swap_from"],
        "sub_swap_to": magic["sub_swap_to"], "sub_swap_schools": magic["sub_swap_schools"],
        "new_inf": new_inf, "infusions": inf_can,
        "inf_groups": [(g, t, rows) for g, t in classes_data.INF_GROUPS.items() if (rows := [i for i in inf_can if i["group"] == g])],
        # R22: каждое повышение изобретателя — можно заменить одну известную инфузию другой
        "inf_swap_from": [x for x in map(classes_data.infusion_info, data.get("infusions", [])) if x] if inf_lv else [],
        "expertise_n": expertise_n, "prof_skills": prof_skills,
        "text_choices": [f for f in feats_new if f[3] and f[3].get("kind") == "text"],
        "picks": picks,
        "hp_manual": dnd_data._int(data.get("hp_max"), 0, 0, 999),
        "hp_auto": dnd_data.compute({**(ch.get("whole") or data), "hp_max": ""})["hp"],
    }


def levelup_summary(ch, plan, after=None):
    """Сводка «было → стало» для страницы повышения: {"rows": [{name, old, new, key}],
    "features": [названия], "auto": [заклинания], "choose": [что выбрать], "hp": данные для живого пересчёта хитов}.
    Считается для нынешнего подкласса; если подкласс выбирают на этом уровне — без его умений (note).
    after — уже сохранённый лист после повышения: тогда числа берутся из него."""
    data, whole = ch["data"], ch.get("whole_calc") or ch["calc"]
    full = after or grown(ch, data)[0]
    all_new = dnd_data.compute(full)
    calc, new = whole, all_new
    rows = [{"name": "Уровень героя" if plan["multi"] else "Уровень", "old": plan["hero_old"], "new": plan["hero_new"]}]
    if plan["multi"]:
        rows.append({"name": plan["cls_name"], "old": plan["old"] or "—", "new": plan["new"]})

    def row(name, a, b, key=""):
        if a != b and all(r["name"] != name for r in rows):
            rows.append({"name": name, "old": "—" if a in (None, "") else a, "new": b, "key": key})
    row("Бонус мастерства", calc["prof"], new["prof"])
    rows.append({"name": "Максимум хитов", "old": calc["hp"], "new": "", "key": "hp"})
    rows.append({"name": "Кости хитов", "old": plan["dice_old"], "new": plan["dice_new"]})
    for p in multiclass.casters(all_new) if plan["multi"] else []:      # у каждого класса со своей магией — свои числа
        was, of = (multiclass.part(whole, p["cls"]["id"]) or {}).get("spell") or {}, f" ({p['cls']['name'].lower()})"
        row("Сл заклинаний" + of, was.get("dc"), p["spell"]["dc"])
        row("Атака заклинанием" + of, was.get("attack"), p["spell"]["attack"])
    for key in ("spell", "race_spell"):         # числа заклинаний класса, а без магии класса — расовых
        if calc.get(key) and new.get(key) and not (plan["multi"] and (key == "spell" or new.get("spell"))):
            row("Сл заклинаний", calc[key]["dc"], new[key]["dc"])
            row("Атака заклинанием", calc[key]["attack"], new[key]["attack"])
    for i, n in enumerate(plan["slots_new"]):
        row(f"Ячейки {i + 1} круга", plan["slots_old"][i] if i < len(plan["slots_old"]) else None, n)
    pact_old, pact_new = plan["pact_old"], plan["pact"]
    if pact_new:
        row("Ячейки договора", f"{pact_old[0]} × {pact_old[1]} круг" if pact_old else None, f"{pact_new[0]} × {pact_new[1]} круг")
    own_old, own_new = ch["calc"], multiclass.part(all_new, plan["cls_id"])
    c_old = spell_counts(own_old, data) if plan["old"] else {"want_c": None, "want_s": None}
    c_new = spell_counts(own_new, multiclass.view(full, plan["cls_id"]))
    # названия — те же, что в таблице класса (classes_data.scaling): иначе то же число встало бы второй строкой
    free = [classes_data.free_cantrips(plan["cls_id"], (o["subclass"] or {}).get("id"), o["level"]) if o else 0 for o in (own_old if plan["old"] else None, own_new)]
    row("Известных заговоров", *(n and n + more for n, more in zip((c_old["want_c"], c_new["want_c"]), free)))          # с «Волшебной рукой» ловкача, как в таблице
    row("Заклинаний в книге (минимум)" if c_new["wizard"] else "Известных заклинаний", c_old["want_s"], c_new["want_s"])
    row("Готовите заклинаний", (own_old.get("prep") or {}).get("limit"), (own_new.get("prep") or {}).get("limit"))
    res_old = {k: (n, m) for k, n, m, _r in dnd_data.resource_presets(ch.get("whole") or data, calc)}
    cap = lambda m: "∞" if m >= 99 else m      # noqa: E731
    for k, n, m, _r in dnd_data.resource_presets(full, new):
        row(n, cap(res_old[k][1]) if k in res_old else None, cap(m))
    for name, before, after in plan["scaling"]:
        row(name, None if before == "—" else before, after)
    # скорости — в том же снаряжении, что и на листе: сапоги и доспех не выглядят переменой от уровня
    ways_old, ways_new = ({m["k"]: m["ft"] for m in speeds.owned((x if "speeds" in x else inventory.apply_speed(dict(x), load_items(ch["id"])))["speeds"])}
                          for x in (calc, new))
    for k, ft in ways_new.items():      # полёт, плавание, лазание «как ходьба» растут вместе с ней
        row("Скорость" if k == "walk" else speeds.NAMES[k], ways_old.get(k), ft)
    row("Тёмное зрение", calc.get("darkvision"), new.get("darkvision"))
    choose = [f"{pk['name'].lower()}: {pk['need']}" for pk in plan["prof_picks"]]
    if plan["needs_sub"]:
        choose.append(plan["sub_label"].lower())
    if plan["asi"]:
        choose.append("увеличение характеристик" + (" или черту" if plan["feat_ok"] else ""))
    if plan["new_cantrips"]:
        choose.append(f"заговоры: {plan['new_cantrips']}")
    if plan["new_spells"]:
        choose.append(f"заклинания: {plan['new_spells']}")
    if plan["new_inf"]:
        choose.append(f"инфузии: {plan['new_inf']}")
    if plan["expertise_n"]:
        choose.append(f"компетентность: {plan['expertise_n']}")
    choose += [f"{pk['name'].lower()}: {pk['need']}" for pk in plan["picks"] if pk.get("need")]
    return {
        "rows": rows, "features": [f[1] for f in plan["features"]], "auto": [sp["name"] for sp in plan["auto_spells"]],
        "choose": choose, "note": "После выбора подкласса добавятся его умения и заклинания." if plan["needs_sub"] else "",
        "hp": {"now": plan["hp_manual"] or calc["hp"] or 0, "con": plan["con"], "per": plan["per_level"], "avg": plan["avg"],
               "level": plan["hero_new"]},
        "abilities": {a["id"]: a["score"] for a in calc["abilities"]},
    }


# Заявка на повышение ждёт, пока герой на том уровне, с которого она выдана: другую страница повышения не откроет. Уровень
# сменили мимо окна повышения (правка листа, откат версии, загрузка файла) — такая заявка спит: ждущей её не считает никто,
# иначе окно «Новый уровень!» висит у игрока без конца, а Мастер не может выдать следующий уровень. Вернули уровень —
# заявка снова ждёт. Уровень в запросе — то же число, что dnd_data._int(data["level"], 1, 1, 20) в расчёте листа.
LEVELUP_LIVE = ("l.status = 'pending' AND l.from_level = MAX(1, MIN(20, CAST(COALESCE("
                "CASE WHEN json_valid(ch.data) THEN json_extract(ch.data, '$.level') END, 1) AS INTEGER)))")


def pending_levelup(chid):
    return get_db().execute("SELECT l.* FROM levelups l JOIN characters ch ON ch.id = l.character_id WHERE l.character_id = ? AND "
                            + LEVELUP_LIVE + " ORDER BY l.id LIMIT 1", (chid,)).fetchone()


@app.route("/campaign/<int:cid>/levelup", methods=["POST"])
@admin_required
def levelup_start(cid):
    get_campaign(cid)
    db = get_db()
    names, steps = [], []
    for ch in load_characters("c.campaign_id = ?", (cid,)):
        if str(ch["id"]) in request.form.getlist("pc") and xp_strict_block(ch):      # строгий режим опыта
            flash(xp_strict_block(ch), "error")
            continue
        if str(ch["id"]) in request.form.getlist("pc") and ch["calc"]["cls"] and ch["calc"]["level"] < 20 \
                and not pending_levelup(ch["id"]):
            # новая заявка заменяет те, что остались от другого уровня героя: проснуться позже им незачем
            db.execute("UPDATE levelups SET status = 'cancelled' WHERE character_id = ? AND status = 'pending'", (ch["id"],))
            db.execute("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)",
                       (cid, ch["id"], ch["calc"]["level"], now()))
            names.append(f"{ch['name']} ({ch['calc']['level']} → {ch['calc']['level'] + 1})")
            if ch["calc"]["level"] not in steps:
                steps.append(ch["calc"]["level"])
    if names:
        log_event(cid, "⬆ Повышение уровня: " + ", ".join(names), kind="levelup")
        for lvl in steps:      # праздник на телевизоре — без имени героя, по одному на каждый новый уровень
            fx_event(cid, "tv-level", **{"from": lvl, "to": lvl + 1})
        flash("Игроки увидят окно повышения уровня.", "ok")
    db.commit()
    return redirect(url_for("party", cid=cid))


@app.route("/levelup/<int:lid>/cancel", methods=["POST"])
@admin_required
def levelup_cancel(lid):
    db = get_db()
    row = db.execute("SELECT * FROM levelups WHERE id = ?", (lid,)).fetchone()
    if row and row["status"] == "pending":
        db.execute("UPDATE levelups SET status = 'cancelled' WHERE id = ?", (lid,))
        bump(row["campaign_id"])
        db.commit()
    return redirect(url_for("party", cid=row["campaign_id"]) if row else url_for("index"))


@app.route("/levelup/<int:lid>", methods=["GET", "POST"])
@login_required
def levelup(lid):
    db = get_db()
    row = db.execute("SELECT * FROM levelups WHERE id = ?", (lid,)).fetchone()
    if row is None:
        abort(404)
    ch = get_character(row["character_id"])
    if not (is_admin() or ch["owner_id"] == current_user()["id"]):
        abort(403)
    if row["status"] != "pending" or ch["calc"]["level"] != row["from_level"]:
        flash("Это повышение уровня уже применено или отменено.", "info")
        return redirect(url_for("character_view", cid=ch["id"]))
    # какой класс растёт (мультикласс): из адреса или формы; недоступный — остаётся тот, что рос последним
    hero = ch
    camp_ = campaign_rules(ch["campaign_id"])
    cards = levelup_view.class_cards(ch, camp_["multiclass"], request.values.get("as") or "", camp_["classes_banned"])
    ch = levelup_as(ch, cards["cid"])
    plan = levelup_plan(ch)
    errors, rules_warn, rules_new = [], [], []
    if request.method == "POST":
        f = request.form
        data = json.loads(json.dumps(ch["data"]))
        data["asi_picks"] = passed_levels.settled(hero["data"])      # что взято на прежних уровнях; выбор этого — ниже
        asi_key = passed_levels.key_of(plan["cls_id"], plan["new"])
        parts, choices_text = [], []
        # хиты: Мастер в настройках кампании может оставить только бросок или только среднее
        hp_mode = {"roll": "roll", "avg": "avg"}.get(plan["hp_policy"]) or ("roll" if f.get("hp_mode") == "roll" else "avg")
        if hp_mode == "roll":
            try:
                roll = int(f.get("hp_roll", ""))
            except ValueError:
                roll = 0
            if not 1 <= roll <= plan["die"]:
                errors.append(f"Значение кости хитов должно быть от 1 до {plan['die']}.")
            else:
                data.setdefault("hp_rolls", {})[str(plan["hero_new"])] = roll
        else:
            roll = plan["avg"]
            data.setdefault("hp_rolls", {}).pop(str(plan["hero_new"]), None)
        if f.get("as") and f["as"] != cards["cid"]:
            errors.append(cards["why"] or "Этот класс взять нельзя: мультикласс в кампании выключен.")
        if plan["multi"]:
            parts.append(f"новый класс — {plan['cls_name']}" if plan["fresh"] else f"{plan['cls_name']} {plan['new']}")
            parts += apply_prof_picks(data, plan["prof_picks"], f, errors)
        # подкласс
        magic = plan
        if plan["needs_sub"]:
            sub = f.get("subclass")
            if sub not in {x["id"] for x in plan["sub_options"]}:
                errors.append(f"Выберите: {plan['sub_label'].lower()}.")
            else:
                magic = next(x["magic"] for x in plan["sub_options"] if x["id"] == sub)
                data["subclass"] = sub
                parts.append(f"{plan['sub_label']}: " + next(x["name"] for x in plan["sub_options"] if x["id"] == sub))
                parts += apply_picks(data, next(x["picks"] for x in plan["sub_options"] if x["id"] == sub), f, errors)
        # выборы внутри класса (стили, приёмы, воззвания…)
        if not plan["needs_sub"]:
            parts += apply_picks(data, plan["picks"], f, errors)
        # увеличение характеристик или черта
        soft = rulings_mod.applies(ch)       # игрок: «не по правилам» решает Мастер, а не запрет
        if plan["asi"]:
            mode = f.get("asi_mode")
            extra = data.setdefault("abilities_extra", {})
            names = {a["id"]: a["short"] for a in dnd_data.ABILITIES}
            score = {a["id"]: a["score"] for a in ch["calc"]["abilities"]}
            def over(a, n):   # увеличение характеристик и черты не поднимают значение выше 20
                if score[a] + n > 20 and not soft:
                    errors.append(f"{names[a]} {score[a]}: увеличение +{n} даст больше 20. Выберите другую характеристику.")
                    return True
                return False
            if mode == "plus2" and f.get("a1") in names:
                if not over(f["a1"], 2):
                    extra[f["a1"]] = int(extra.get(f["a1"], 0)) + 2
                    data["asi_picks"][asi_key] = {"m": passed_levels.PLUS2, "a": [f["a1"]]}
                    parts.append(f"+2 {names[f['a1']]}")
            elif mode == "plus11" and f.get("a1") in names and f.get("a2") in names and f["a1"] != f["a2"]:
                if not any([over(f["a1"], 1), over(f["a2"], 1)]):
                    for a in (f["a1"], f["a2"]):
                        extra[a] = int(extra.get(a, 0)) + 1
                    data["asi_picks"][asi_key] = {"m": passed_levels.PLUS11, "a": [f["a1"], f["a2"]]}
                    parts.append(f"+1 {names[f['a1']]}, +1 {names[f['a2']]}")
            elif mode == "feat" and not plan["feat_ok"]:
                errors.append(f"Мастер выключил черты на {plan['new']} уровне. Выберите увеличение характеристик.")
            elif mode == "feat" and f.get("feat") in campaign_rules(ch["campaign_id"])["feats_banned"]:
                errors.append(f"Мастер выключил эту черту в кампании: {dnd_data.FEATS_BY_ID[f['feat']]['name']}. Выберите другую.")
            elif mode == "feat" and f.get("feat") in dnd_data.FEATS_BY_ID and (f["feat"] not in data.get("feats", []) or dnd_data.feat_repeatable(f["feat"])):
                allowed_asi = class_options.FEAT_ASI.get(f["feat"])
                a = None
                if allowed_asi:
                    a = f.get("feat_asi") if f.get("feat_asi") in allowed_asi else allowed_asi[0]
                    if score[a] >= 20 and any(score[x] < 20 for x in allowed_asi):
                        over(a, 1)
                elem = None
                if dnd_data.feat_repeatable(f["feat"]):     # новый экземпляр — со своим видом урона, отличным от уже выбранных
                    have = data.get("choices", {}).get("elemental_type", [])
                    left = [o["id"] for o in class_options.OPTIONS["elemental_type"]["items"] if o["id"] not in have]
                    elem = f.get("feat_elem")
                    if elem not in left:
                        errors.append(f"«{dnd_data.FEATS_BY_ID[f['feat']]['name']}»: выберите вид урона, который ещё не выбран.")
                if f["feat"] in data.get("feats", []) and not dnd_data.feat_repeatable(f["feat"]):
                    errors.append("Эта черта уже есть.")
                req_ok, req_text = dnd_data.feat_requirement(f["feat"], hero["calc"], plan["hero_new"])
                if not req_ok and not soft:     # R07: требования черты проверяются (у игрока — вопросом Мастеру)
                    errors.append(f"Черта «{dnd_data.FEATS_BY_ID[f['feat']]['name']}»: не выполнено требование — {req_text.lower()}.")
                if not errors:
                    data.setdefault("feats", []).append(f["feat"])
                    data["asi_picks"][asi_key] = {"m": passed_levels.FEAT, "f": f["feat"]}
                    if elem:
                        data.setdefault("choices", {}).setdefault("elemental_type", []).append(elem)
                        parts.append("вид урона: " + next(o["name"] for o in class_options.OPTIONS["elemental_type"]["items"] if o["id"] == elem))
                    parts.append("черта «" + dnd_data.FEATS_BY_ID[f["feat"]]["name"] + "»")
                    if a:
                        data.setdefault("choices", {})[f"asi_{f['feat']}"] = [a]
                        if score[a] < 20:
                            parts.append(f"+1 {names[a]}")
            elif mode not in ("plus2", "plus11", "feat"):     # блок не тронут: без явного выбора уровень не сохраняется
                errors.append("Не всё выбрано: увеличение характеристик" + (" или черта" if plan["feat_ok"] else "")
                              + " — выберите вариант, отложить его нельзя.")
            else:
                errors.append("Выберите увеличение характеристик или черту.")
        # вложенные выборы (R04, R05): то, что открыли выбранные выше вариант или черта (Договор гримуара — заговоры,
        # «Посвящённый в магию» — заговоры и заклинание, «Боевой адепт» — приёмы), делается в том же повышении
        if not errors and plan["asi"] and f.get("asi_mode") == "feat":
            parts += apply_prof_picks(data, feat_prof_picks(data, f["feat"]), f, errors)      # навык или инструмент от черты — раньше компетентности в нём
        if not errors:
            for _ in range(3):
                more = [pk for pk in plan_picks(dict(ch, data=data), plan["new"], data.get("subclass") or None)[0]
                        if pk["need"]]
                if not more:
                    break
                errs = []
                parts += apply_picks(data, more, f, errs)
                if errs:
                    errors += errs
                    break
        # заклинания, инфузии, компетентность
        allowed = {sp["id"]: sp for sp in magic["spells"]}
        picked = [x for x in dict.fromkeys(f.getlist("spell")) if x in allowed]
        # одно заклинание не выбирается дважды: в списке класса и в выборе умения (заговор круга земли, тайны магии…)
        in_picks = {i for set_id, ids in (data.get("choices") or {}).items()
                    if class_options.OPTIONS.get(set_id, {}).get("type") == "spell" for i in ids}
        twice = [allowed[x]["name"] for x in picked if x in in_picks]
        if twice:
            errors.append("Уже выбрано в другом блоке этого повышения: " + ", ".join(twice) + ". Выберите другое.")
        short = []      # недобор (R03): разрешён только с отметкой «выберу позже», долг остаётся на листе
        for label, lvl_ok, need in (("заговоров", lambda s: s["level"] == 0, magic["new_cantrips"]),
                                    ("заклинаний", lambda s: s["level"] > 0, magic["new_spells"])):
            got = sum(1 for x in picked if lvl_ok(allowed[x]))
            if got > need:
                errors.append(f"Выбрано {got} {label}, а на этом уровне можно {need}.")
            elif got < min(need, sum(1 for s in magic["spells"] if lvl_ok(s))):
                short.append(f"{label} {got} из {need}")
        if magic["school"] and sum(1 for x in picked if allowed[x].get("exception")) > magic["school"]["left"]:
            errors.append("Заклинаний вне школ подкласса (" + ", ".join(magic["school"]["schools"]).lower()
                          + ") можно взять не больше " + str(magic["school"]["left"]) + ": «любая школа» доступна только на 3, 8, 14 и 20 уровнях.")
        if picked:
            data.setdefault("spell_ids", []).extend(picked)
            parts.append("заклинания: " + ", ".join(allowed[x]["name"] for x in picked))
        # R18: замена одного известного заклинания при повышении
        s_from, s_to = f.get("swap_spell_from"), f.get("swap_spell_to")
        if s_from or s_to:
            fr = {s["id"]: s for s in magic.get("swap_from", [])}
            to = {s["id"]: s for s in magic.get("swap_to", [])}
            if s_from not in fr or s_to not in to or s_to in picked:
                errors.append("Замена заклинания: выберите, какое известное заменить и на какое новое.")
            else:
                ids = data["spell_ids"]
                ids[ids.index(s_from)] = s_to
                st_ = dnd_data.third_school_status(data.get("subclass"), plan["new"], ids)
                if st_ and len(st_["off"]) > st_["free"]:
                    errors.append("Замена заклинания: вне школ подкласса (" + ", ".join(st_["schools"]).lower() +
                                  f") можно знать не больше {st_['free']}. Выберите заклинание этих школ.")
                parts.append(f"замена: «{fr[s_from]['name']}» → «{to[s_to]['name']}»")
        # R18: заклинание Аберрантного разума или Заводной души — на заклинание того же круга своих школ
        u_from, u_to = f.get("swap_sub_from"), f.get("swap_sub_to")
        if u_from or u_to:
            fr = {s["id"]: s for s in magic.get("sub_swap_from", [])}
            to = {s["id"]: s for s in magic.get("sub_swap_to", [])}
            if u_from not in fr or u_to not in to or fr[u_from]["level"] != to[u_to]["level"]:
                schools = ", ".join(magic.get("sub_swap_schools", ())).lower()
                errors.append("Замена заклинания подкласса: нужно заклинание того же круга" + (f" из школ {schools}." if schools else "."))
            else:
                swaps = data.setdefault("subclass_swaps", {})
                orig = next((k for k, v in swaps.items() if v == u_from), u_from)
                swaps[orig] = u_to
                parts.append(f"заклинание подкласса: «{fr[u_from]['name']}» → «{to[u_to]['name']}»")
        inf_ok = {i["id"]: i for i in plan["infusions"]}
        inf = [x for x in dict.fromkeys(f.getlist("infusion")) if x in inf_ok]
        if len(inf) > plan["new_inf"]:
            errors.append(f"Инфузий выбрано {len(inf)}, а можно {plan['new_inf']}.")
        elif len(inf) < min(plan["new_inf"], len(inf_ok)):
            short.append(f"инфузий {len(inf)} из {plan['new_inf']}")
        if inf:
            data.setdefault("infusions", []).extend(inf)
            parts.append("инфузии: " + ", ".join(inf_ok[x]["name"] for x in inf))
        i_from, i_to = f.get("swap_inf_from"), f.get("swap_inf_to")
        if i_from or i_to:      # R22: замена одной известной инфузии
            known_inf = data.get("infusions", [])
            if i_from not in known_inf or i_to not in inf_ok or i_to in inf or i_to in known_inf:
                errors.append("Замена инфузии: выберите, какую известную заменить и на какую новую.")
            else:
                known_inf[known_inf.index(i_from)] = i_to
                parts.append(f"инфузия: «{classes_data.infusion_info(i_from)['name']}» → «{inf_ok[i_to]['name']}»")
        taken = {v for pk in plan["prof_picks"] for v in f.getlist("pick:" + pk["set"])}
        exp_ok = {x["id"] for x in plan["prof_skills"] if not x.get("needs") or x["needs"] in taken}
        exp = [x for x in dict.fromkeys(f.getlist("expertise")) if x in exp_ok]
        if len(exp) > plan["expertise_n"]:
            errors.append(f"Компетентность: выбрано {len(exp)}, а можно {plan['expertise_n']}.")
        elif len(exp) < min(plan["expertise_n"], len(exp_ok)):
            short.append(f"компетентность {len(exp)} из {plan['expertise_n']}")
        if short and not f.get("defer_choices"):
            errors.append("Не всё выбрано: " + ", ".join(short) + ". Выберите недостающее или отметьте внизу «…выберу позже».")
        elif short:
            parts.append("отложено: " + ", ".join(short))
        if exp:
            data.setdefault("expertise", []).extend(exp)
            parts.append("компетентность: " + ", ".join(dnd_data.SKILLS_BY_ID[x]["name"] if x in dnd_data.SKILLS_BY_ID
                                                        else dnd_data.TOOL_EXPERTISE[x][1] for x in exp))
        for i, feat in enumerate(plan["text_choices"]):
            txt = " ".join(f.get(f"choice_{i}", "").split())[:360]
            if txt:
                choices_text.append(f"Ур. {plan['new']} — {feat[1]}: {txt}")
        if choices_text:
            data["features"] = (data.get("features", "").rstrip() + "\n" + "\n".join(choices_text)).strip()
            parts.extend(choices_text)
        if not errors:
            if plan["hp_manual"]:   # вписанный вручную максимум не замирает: прибавка уровня — к нему, либо расчёт сайта
                gain = (grown(ch, {**data, "hp_max": ""})[2]["hp"] or 0) - (plan["hp_auto"] or 0)
                data["hp_max"] = "" if f.get("hp_manual") == "auto" else str(min(999, plan["hp_manual"] + max(0, gain)))
            clean = clean_character_data(grown(ch, data)[0])
            rules_new = rulings_mod.new_problems(hero, clean)        # «Не по правилам»
            if rules_new and not f.get("rules_ack"):
                rules_warn = rules_new
        if not errors and not rules_warn:
            snap = Snapshot().data(ch["id"]).char(ch["id"]).row("levelups", lid)
            old_max = ch["calc"]["hp"] or 0
            calc_new = dnd_data.compute(clean)
            new_max = calc_new["hp"] or old_max
            blob = json.dumps(clean, ensure_ascii=False)
            db.execute("UPDATE characters SET data = ?, updated_at = ?, updated_by = ? WHERE id = ?",
                       (blob, now(), current_user()["id"], ch["id"]))
            add_character_revision(db, ch["id"], ch["name"], ch["campaign_id"], ch["owner_id"], blob,
                                   note=f"Повышение уровня до {plan['hero_new']}" + (f": {calc_new['class_name']}" if plan["multi"] else ""))
            st = load_char_state(ch["id"])
            if st["hp"] is not None:
                st["hp"] += max(0, new_max - old_max)
                save_char_state(ch["id"], st)
            # итог повышения: рост чисел и полученное — для итоговой карточки и «Последних приобретений» листа
            done = levelup_view.result(ch, plan, calc_new, levelup_summary(ch, plan, clean)["rows"], parts,
                                       {"old": old_max, "new": new_max, "roll": roll, "avg": hp_mode != "roll"})
            db.execute("UPDATE levelups SET status = 'done', done_at = ?, summary = ? WHERE id = ?",
                       (now(), json.dumps(done, ensure_ascii=False), lid))
            hp_txt = f"хиты +{new_max - old_max} (к{plan['die']}: {roll}{' — среднее' if hp_mode != 'roll' else ''}" \
                     f"{', ТЕЛ ' + dnd_data.fmt_mod(plan['con']) if plan['con'] else ''})"
            log_event(ch["campaign_id"], f"⬆ {ch['name']}: {plan['hero_new']} уровень — " + "; ".join([hp_txt] + parts),
                      kind="levelup", undo=snap.dump())
            if plan["fresh"] and not is_admin():       # новый класс игрок берёт сам — Мастер узнаёт об этом сразу
                notify_admins(f"{ch['name']} — новый класс: {plan['cls_name']} (теперь {calc_new['class_name']})",
                              url_for("character_view", cid=ch["id"]), ch["campaign_id"])
            if rules_new:
                rulings_mod.submit(hero, rules_new, "levelup", f"Повышение до {plan['hero_new']} уровня", "a", hero["data"], clean)
            step = level_follow(row, plan["hero_new"])       # герой догоняет стартовый уровень кампании — сразу следующий
            db.commit()
            if step:
                flash(f"{plan['hero_new']} уровень готов.", "ok")
                return redirect(url_for("levelup", lid=step))
            return redirect(url_for("levelup_done", lid=lid))      # итоговая карточка: праздник — только после сохранения
        for e in errors:
            flash(e, "error")
    return render_template("levelup.html", ch=ch, plan=plan, lid=lid, cards=cards, abilities=dnd_data.ABILITIES, nested=nested_picks(ch, plan),
                           rules_warn=rules_warn, rules_soft=rulings_mod.applies(ch), chain=level_steps(row),
                           summary=levelup_summary(ch, plan), gist=levelup_view.gist(ch["calc"], plan),
                           auto=levelup_view.auto_cards(ch["calc"], plan), debts=levelup_view.debts(plan, plan["book"]),
                           feats=[dict(f, req_ok=dnd_data.feat_requirement(f["id"], hero["calc"], plan["hero_new"])[0], elem=dnd_data.feat_repeatable(f["id"])) for f in dnd_data.FEATS
                                  if (f["id"] not in ch["data"].get("feats", []) or dnd_data.feat_repeatable(f["id"]))
                                  and f["id"] not in campaign_rules(ch["campaign_id"])["feats_banned"]],
                           elements=[o for o in class_options.OPTIONS["elemental_type"]["items"]
                                     if o["id"] not in ch["data"].get("choices", {}).get("elemental_type", [])],
                           feat_asi=class_options.FEAT_ASI, form=request.form if request.method == "POST" else MultiDict())


@app.route("/levelup/<int:lid>/done")
@login_required
def levelup_done(lid):
    """Итоговая карточка повышения: рост чисел и полученное. Открывается после подтверждённого сохранения;
    заставка «Новый уровень!» играет только здесь и только на свежем итоге (static/levelup.css, templates/levelup_done.html)."""
    row = get_db().execute("SELECT * FROM levelups WHERE id = ?", (lid,)).fetchone()
    if row is None:
        abort(404)
    ch = get_character(row["character_id"])
    if not (is_admin() or ch["owner_id"] == current_user()["id"]):
        abort(403)
    done = levelup_view.load(row)
    if row["status"] != "done" or not done:
        return redirect(url_for("levelup", lid=lid) if row["status"] == "pending" else url_for("character_view", cid=ch["id"]))
    fresh = row["done_at"] >= (datetime.now() - timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
    return render_template("levelup_done.html", ch=ch, lid=lid, done=levelup_view.done_view(done, ch["calc"]), fresh=fresh, chain=level_steps(row))


@app.route("/levelup/<int:lid>/seen", methods=["POST"])
@login_required
def levelup_seen(lid):
    """«Прочитано» в блоке «Новое с N-го уровня» листа героя: key — одно умение или заклинание, all — всё сразу."""
    db = get_db()
    row = db.execute("SELECT * FROM levelups WHERE id = ?", (lid,)).fetchone()
    if row is None:
        abort(404)
    ch = get_character(row["character_id"])
    if not (is_admin() or ch["owner_id"] == current_user()["id"]):
        abort(403)
    left = levelup_view.mark_seen(db, row, ch["calc"], request.form.getlist("key"), bool(request.form.get("all")))
    db.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return {"ok": True, "left": left}
    return redirect(url_for("character_view", cid=ch["id"]) + "#lu-new")


# --------------------------------------------------------------------------
# Отряд: персонажи, НПС, бой
# --------------------------------------------------------------------------
NPC_FIELDS = [
    ("name", "Имя", "line"), ("hp", "Хиты", "line"), ("ac", "КД", "line"), ("race", "Раса", "line"), ("occupation", "Род занятий", "line"),
    ("age", "Возраст", "line"), ("gender", "Пол", "line"), ("location", "Где встречается", "line"),
    ("faction", "Фракция / связи", "line"), ("attitude", "Отношение к отряду", "line"),
    ("appearance", "Внешность", "text"), ("personality", "Характер", "text"),
    ("description", "Что известно", "text"),
]
NPC_TEXT_MAX = 30000            # длинные поля НПС и заметки Мастера; тот же предел стоит в самих полях (static/limits.js)
app.jinja_env.globals["NPC_TEXT_MAX"] = NPC_TEXT_MAX
NPC_REVEALABLE = ["portrait"] + [f[0] for f in NPC_FIELDS]
NPC_ATTITUDES = ["Враждебно", "Недружелюбно", "Настороженно", "Нейтрально", "Безразлично",
                 "Дружелюбно", "Положительно", "Доверительно", "Преданно"]
GENDERS = ["мужской", "женский"]
NPC_SUGGEST = {"race", "faction", "location", "attitude"}      # поля с подсказками из списка (можно вписать своё)


def wiki_options(categories):
    """Статьи вики из разделов (вместе с подразделами) — для подсказок: [{"v": название, "a": [псевдонимы]}]."""
    rows = get_db().execute("SELECT a.title, a.category, a.content FROM articles a WHERE 1=1" + visible_filter()
                            + " ORDER BY a.title COLLATE NOCASE").fetchall()
    return [{"v": r["title"], "a": article_aliases(r["content"])} for r in rows
            if any(r["category"] == c or r["category"].startswith(c + CATEGORY_SEP) for c in categories)]


def npc_suggest():
    races, seen = [], set()
    for o in [{"v": r["name"], "a": []} for r in dnd_data.RACES if not r.get("of")] + wiki_options(["Народы" + CATEGORY_SEP + "Расы"]):
        if key_of(o["v"]) not in seen:
            seen.add(key_of(o["v"]))
            races.append(o)
    return {"race": races,
            "faction": wiki_options(["Фракции и NPC" + CATEGORY_SEP + "Фракции"]),
            "location": wiki_options(["География", "Фракции и NPC" + CATEGORY_SEP + "Места"]),
            "attitude": [{"v": a, "a": []} for a in NPC_ATTITUDES]}


NPC_ALWAYS = {"race", "occupation", "age", "gender"}     # игрокам всегда видна строка (хоть «???»), прочие — только открытые и заполненные
NPC_PLACES = {"none": "нигде", "scene": "в сцене", "party": "в отряде"}


def npc_place(row):
    return "party" if row["companion"] else ("scene" if row["in_scene"] else "none")


def npc_info(row):
    """Карточка НПС. Игрок получает только открытые Мастером поля, остальное — None."""
    admin = is_admin()
    data = json.loads(row["data"] or "{}")
    data["name"] = row["name"]
    revealed = set(json.loads(row["revealed"] or "[]"))
    pal = pal_of(row)
    own = pal_mine(row)              # ведущему игроку — имя, портрет, хиты и КД напарника; остальное НПС — как всем
    fields = []
    for key, label, kind in NPC_FIELDS:
        shown = key in revealed or own and key in ("hp", "ac")
        value = (data.get(key) or "").strip()
        if not admin and (not shown or (key in NPC_ALWAYS and not value)):
            value = None
        html = render_content(value) if kind == "text" and value else None
        fields.append({"key": key, "label": label, "kind": kind, "value": value, "shown": shown, "html": html,
                       "visible": admin or key in NPC_ALWAYS or bool(value)})
    by = {f["key"]: f for f in fields}
    portrait_shown = "portrait" in revealed
    return {
        "id": row["id"], "campaign_id": row["campaign_id"], "listed": row["listed"],
        "companion": row["companion"], "in_scene": row["in_scene"], "place": npc_place(row),
        "fields": fields, "f": by, "revealed": revealed,
        "name": row["name"] if (admin or own or "name" in revealed) else None, "pal": pal_brief(row, pal) if pal else None,
        "portrait": row["portrait"] if (admin or own or portrait_shown) else "",
        "portrait_shown": portrait_shown, "portrait_mask": row["portrait_mask"], "gm_notes": data.get("gm_notes", "") if admin else "",
    }


def load_npcs(cid):
    rows = get_db().execute("SELECT * FROM npcs WHERE campaign_id = ?" + ("" if is_admin() else " AND listed = 1")
                            + " ORDER BY name COLLATE NOCASE", (cid,)).fetchall()
    return [npc_info(r) for r in rows]


def get_npc(nid):
    row = get_db().execute("SELECT * FROM npcs WHERE id = ?", (nid,)).fetchone()
    if row is None or (not row["listed"] and not is_admin() and not pal_mine(row)):
        abort(404)
    if not campaign_open(row["campaign_id"]):          # НПС чужой кампании постороннему закрыт
        abort(403)
    return row


class _OpForm(dict):
    """Мини-заменитель request.form для вызова tracker.apply из кода."""
    def getlist(self, key):
        v = self.get(key)
        return v if isinstance(v, list) else ([] if v is None else [v])


def combatant_subject(r, chars, npc_names, snap=None):
    """Состояние участника боя для трекера: (state, ctx, save, gm_only) или None.
    Персонажи и НПС хранят состояние у себя (оно живёт и вне боя), враги — в строке боя."""
    db = get_db()
    if r["kind"] == "pc":
        ch = chars.get(r["ref_id"])
        if ch is None:
            return None
        if snap:
            snap.char(ch["id"])
        st = load_char_state(ch["id"])
        return st, char_ctx(ch), (lambda: save_char_state(ch["id"], st)), False
    if r["kind"] == "npc":
        row = db.execute("SELECT * FROM npcs WHERE id = ?", (r["ref_id"],)).fetchone()
        if row is None:
            return None
        if snap:
            snap.npc(row["id"])
        st = load_npc_state(row["id"])
        return st, npc_ctx(row), (lambda: save_npc_state(row["id"], st)), True
    st = tracker.normalize(json.loads(r["state"] or "{}"))
    if (st.get("form") or {}).get("conc"):     # «Превращение» на враге держится концентрацией заклинателя (1.2)
        shape_prune(st)
    camp = db.execute("SELECT campaign_id FROM combats WHERE id = ?", (r["combat_id"],)).fetchone()
    ctx = tracker.Ctx(r["name"], hp_max=r["hp_max"], is_pc=False, hook=wound_hook(f"en:{r['id']}", None, r["combat_id"]),
                      nums=campaign_rules(camp["campaign_id"])["nums"] if camp else None,
                      guard=auras.guard(lambda: auras.mate(camp["campaign_id"], f"en:{r['id']}")) if camp else None)
    mx = tracker.max_hp(st, ctx)             # с «Подмогой» и «Поражением»
    st["hp"] = None if (r["hp"] is not None and mx is not None and r["hp"] >= mx) else r["hp"]
    if r["hp"] is None and r["hp_max"] is None:
        st["hp"] = None
    gate = ctx.gate = boss_gate(r, st, ctx, camp["campaign_id"]) if camp and "boss" in r.keys() and r["boss"] else None      # «Фазы босса» (turntables/boss_phases.py)

    def save():
        conc_holds.saving(f"en:{r['id']}", st)
        if gate:
            gate.check([])
            gate.flush()
        hp = st["hp"] if st["hp"] is not None else tracker.max_hp(st, ctx)
        keep = {k: v for k, v in st.items() if k != "hp"}
        if st.get("form_end"):           # облик врага спал — сцена «Облик спал» (turntables/shapes.py)
            old_st = db.execute("SELECT state FROM combatants WHERE id = ?", (r["id"],)).fetchone()
            shape_revert_check(f"en:{r['id']}", json.loads(old_st["state"] or "{}") if old_st else {}, st)
        db.execute("UPDATE combatants SET hp = ?, state = ? WHERE id = ?", (hp, json.dumps(keep, ensure_ascii=False), r["id"]))
    return st, ctx, save, True


def combat_order(combat_id):
    rows = get_db().execute("SELECT * FROM combatants WHERE combat_id = ?", (combat_id,)).fetchall()
    return combat_order_rows(rows)        # спутники «сразу после хозяина» и скакун — за хозяином (companions_combat.py)


FINAL_WINDOW = 15      # секунд: столько после добивания устройства ещё могут сыграть финальную анимацию


def defeated_info(row):
    """Сведения о добившем ударе у поверженного участника боя или None."""
    try:
        d = json.loads(row["defeated"]) if "defeated" in row.keys() and row["defeated"] else None
    except (ValueError, TypeError):
        d = None
    return d if isinstance(d, dict) else None


def final_attr(d):
    """Значение data-fx-final для финальной анимации: «счётчик.вид.подтип.типы.крит.степень», пока не прошло окно показа."""
    if not d or time.time() - d.get("at", 0) > FINAL_WINDOW:
        return ""
    return f"{d.get('n', 0)}.{d.get('k', '')}.{d.get('s', '')}.{d.get('t', '')}.{1 if d.get('c') else 0}.{d.get('tier', 0)}"


def mark_defeated(db, cbrow, amount=None, hit=None):
    """Участник боя повержен: ставим постоянную метку. Степень финала — по избыточному урону относительно максимума хитов."""
    ratio = (amount or 0) / cbrow["hp_max"] if cbrow["hp_max"] else 0
    tier = 2 if ratio >= 1 else 1 if ratio >= .5 else 0
    hit = hit or {}
    if hit.get("c"):
        tier = min(2, tier + 1)
    d = {"n": int(time.time() * 1000), "at": int(time.time()), "k": hit.get("k", ""), "s": hit.get("s", ""), "t": hit.get("t", ""), "c": bool(hit.get("c")), "tier": tier}
    db.execute("UPDATE combatants SET defeated = ? WHERE id = ?", (json.dumps(d), cbrow["id"]))
    return d


def check_defeat(db, cb, cbid, st, ctx, amount=None, hit=None):
    """После урона: враг или НПС в бою упал до 0 хитов — автоматически ставим метку «повержен»; хиты выше нуля её снимают."""
    row = db.execute("SELECT * FROM combatants WHERE id = ?", (cbid,)).fetchone()
    if not row or row["kind"] == "pc" or row["kind"] == "npc" and pal_by_key(f"npc:{row['ref_id']}"):      # напарник с 0 хитов бросает от смерти, как герой
        return False
    hp = tracker.current_hp(st, ctx)
    was = defeated_info(row) is not None
    if hp is not None and hp > 0 and was:
        db.execute("UPDATE combatants SET defeated = '' WHERE id = ?", (cbid,))
        return False
    if hp == 0 and not was and cb["auto_defeat"]:
        mark_defeated(db, row, amount, hit)
        return True
    return False


def tick_combat_round(cb_id, chars, npc_names, snap, pc_notes, gm_notes):
    """Новый раунд: длительности состояний и концентрации уменьшаются у всех участников."""
    for r in get_db().execute("SELECT * FROM combatants WHERE combat_id = ?", (cb_id,)).fetchall():
        subj = combatant_subject(r, chars, npc_names, snap)
        if subj:
            st, ctx, save, gm = subj
            tracker.tick_round(st, ctx, gm_notes if gm else pc_notes)
            save()


def step_turn(order, turn, rnd, step, on_new_round):
    """Следующий (step=1) или предыдущий (step=-1) ход, пропуская поверженных. on_new_round() — при переходе в новый раунд вперёд."""
    count = len(order)
    alive = any(defeated_info(r) is None for r in order)
    for _ in range(count + 1):
        turn += step
        if turn >= count:
            turn, rnd = 0, rnd + 1
            on_new_round()
        elif turn < 0:
            turn, rnd = count - 1, max(1, rnd - 1)
        if not alive or defeated_info(order[turn]) is None:
            break
    return turn, rnd


def pass_turn_if_defeated(cid, snap, pc_notes, gm_notes):
    """Того, чей сейчас ход, добили: ход сразу переходит к следующему живому (Мастер может вернуть павшего)."""
    db = get_db()
    cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    if cb is None:
        return
    order = combat_order(cb["id"])
    if not order or defeated_info(order[min(cb["turn"], len(order) - 1)]) is None or all(defeated_info(r) for r in order):
        return
    chars = {c["id"]: c for c in load_characters("c.campaign_id = ?", (cid,))}
    npc_names = {r["id"]: r["name"] for r in db.execute("SELECT id, name FROM npcs WHERE campaign_id = ?", (cid,))}
    turn, rnd = step_turn(order, min(cb["turn"], len(order) - 1), cb["round"], 1,
                          lambda: tick_combat_round(cb["id"], chars, npc_names, snap, pc_notes, gm_notes))
    new_cur = order[turn]
    prompts = combat_prompts(cb)
    db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (turn_panel.fresh_econ(new_cur), new_cur["id"]))
    fire_turn_event(new_cur, "start", combat_order(cb["id"]), chars, npc_names, snap, pc_notes, gm_notes)
    add_turn_prompts(prompts, new_cur, "start", chars, npc_names)
    db.execute("UPDATE combats SET turn = ?, round = ?, events = ?, turn_started = ?, turn_hold = -1, updated_at = ? WHERE id = ?",
               (turn, rnd, json.dumps(with_hurt_saves(prompts), ensure_ascii=False), now(), now(), cb["id"]))
    who = chars[new_cur["ref_id"]]["name"] if new_cur["kind"] == "pc" and new_cur["ref_id"] in chars else         npc_names.get(new_cur["ref_id"], new_cur["name"]) if new_cur["kind"] == "npc" else new_cur["name"]
    if new_cur["id"] in hidden_combatants(cid):
        who = "Кто-то"                # спрятанный участник: игроки не узнают, чей ход
    pc_notes.append((f"— Раунд {rnd} — " if rnd != cb["round"] else "") + f"Ход: {who}")


def fire_turn_event(who_row, when, rows, chars, npc_names, snap, pc_notes, gm_notes):
    """Начало/конец хода участника: снимаем у всех эффекты «до начала/конца следующего хода» этого участника."""
    who = f"cb:{who_row['id']}"
    for r in rows:
        subj = combatant_subject(r, chars, npc_names, snap)
        if subj:
            st, ctx, save, gm = subj
            if when == "start" and r["id"] == who_row["id"]:
                contagion.own_turn(st, who)          # «Склизкая смерть»: ошеломление до конца своего хода
            if any((c.get("until") or {}).get("who") == who for c in st["conditions"] + st.get("ac_effects", []) + st.get("marks", [])):
                tracker.turn_event(st, ctx, who, when, gm_notes if gm else pc_notes)
                save()
            if when == "start" and r["id"] == who_row["id"] and any(m.get("sp") == FUME for m in st.get("marks") or []):
                fume_turn(r, st, snap, pc_notes, gm_notes)      # «Дым жжёного отура»: спасбросок в начале хода


ECON = [("action", "Д", "Действие"), ("bonus", "Б", "Бонусное действие"), ("reaction", "Р", "Реакция")]


def turn_timer(cb):
    """Необязательный таймер хода: None — выключен; иначе {limit, left, paused} в секундах."""
    keys = cb.keys()
    limit = cb["turn_limit"] if "turn_limit" in keys else 0
    if not limit:
        return None
    if cb["turn_hold"] >= 0:
        return {"limit": limit, "left": min(limit, cb["turn_hold"]), "paused": True}
    st = _parse_ts(cb["turn_started"])
    spent = (datetime.now() - st).total_seconds() if st else 0
    return {"limit": limit, "left": max(0, min(limit, int(round(limit - spent)))), "paused": False}


def combat_state(cid):
    db = get_db()
    cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    if cb is None:
        return None
    if request.method == "GET":          # спутник исчезает сам: концентрация хозяина сорвалась, хиты упали до 0
        gone = companions_cleanup(cid, cb, []) + shapes_sweep(cid, cb)      # и «Превращение», чья концентрация кончилась
        if gone:
            log_event(cid, gone, kind="combat")
            db.commit()
    rows = db.execute("SELECT * FROM combatants WHERE combat_id = ?", (cb["id"],)).fetchall()
    rows = combat_order_rows(rows)
    chars = {c["id"]: c for c in load_characters("c.campaign_id = ?", (cid,))}
    npcs = {n["id"]: n for n in load_npcs(cid)} if rows else {}
    npc_names = {r["id"]: r["name"] for r in db.execute("SELECT id, name FROM npcs WHERE campaign_id = ?", (cid,))}
    admin = is_admin()
    uid = current_user()["id"]
    camp = get_campaign(cid)
    pact = players_can_act(camp)
    turn = min(cb["turn"], len(rows) - 1) if rows else 0
    items = []
    for idx, r in enumerate(rows):
        econ = json.loads(r["econ"] or "{}") if "econ" in r.keys() else {}
        item = {"id": r["id"], "kind": r["kind"], "initiative": r["initiative"], "hp": r["hp"], "econ": econ,
                "hp_max": r["hp_max"], "name": r["name"], "portrait": "", "link": None,
                "hp_visible": admin or r["kind"] == "pc", "char_id": None, "can_resolve": admin,
                "conds": [], "conc": None, "conc_check": None, "temp": 0, "death": None, "exhaustion": 0,
                "details_visible": admin or r["kind"] == "pc",
                "ac": r["ac"] if "ac" in r.keys() else None,
                "stage_ref": (r["monster"] or "") if admin and "monster" in r.keys() else "",      # «Появление на ТВ»: только Мастеру
                "statblock": (companion_sheet(json.loads(r["extra"] or "{}"), r["monster"]) or r["monster"] and url_for("bestiary_view", ref=r["monster"])) or None if admin and "monster" in r.keys() else None}
        item["ills"] = ill_carrier(r["monster"]) if item["statblock"] and r["monster"] else ""          # что разносит — только Мастеру
        if not admin and r["kind"] != "pc":      # КД и хиты врагов видны игрокам только так, как разрешил Мастер (настройки кампании)
            item["ac"] = None
            if r["kind"] == "enemy":
                rules = campaign_rules(cid)
                if rules["enemy_hp"] == "numbers":
                    item["hp_visible"] = True
                elif rules["enemy_hp"] == "bar":
                    item["hp_pct"], item["hp_word"] = dnd_data.hp_state(r["hp"], r["hp_max"])
                if rules["enemy_ac"] and "ac" in r.keys() and r["ac"] is not None:
                    item["ac_pub"] = r["ac"]
        pal = auras.mate(cid, f"npc:{r['ref_id']}" if r["kind"] == "npc" else f"en:{r['id']}") if r["kind"] != "pc" else None      # свой: на него действуют ауры героев
        for k in ("ac", "ac_pub") if pal else ():
            if item.get(k) is not None:
                item[k] = auras.armored(item[k], pal)
        if r["kind"] == "enemy" and '"ac_effects": [{' in (r["state"] or ""):          # «Щит веры» или «Замедление» на враге
            for k in ("ac", "ac_pub"):
                if item.get(k) is not None:
                    item[k] = foe_ac(item[k], bestiary.get(r["monster"], get_db()) if r["monster"] else None, tracker.normalize(json.loads(r["state"])), cid)
        if r["kind"] == "pc" and r["ref_id"] in chars:
            ch = chars[r["ref_id"]]
            item.update(name=ch["name"], portrait=ch["portrait"], link=url_for("character_view", cid=ch["id"]),
                        char_id=ch["id"], can_resolve=admin or ch["owner_id"] == uid,
                        ini_bonus=auras.initiative(ch), mine=ch["owner_id"] == uid)
            if admin:
                item["ac"] = character_ac(ch)["value"]
        elif r["kind"] == "npc":
            n = npcs.get(r["ref_id"])
            if n:
                item.update(name=n["name"] or "???", portrait=n["portrait"], mask=n["portrait_mask"], link=url_for("npc_view", nid=n["id"]))
            elif not admin:
                item["name"] = "???"
        if r["kind"] == "enemy" and admin and r["monster"]:
            mon = bestiary.get(r["monster"], db)
            if mon:
                item["ini_bonus"] = bestiary.fmt(bestiary.mod((mon.get("ab") or [10] * 6)[1]) + auras.plus(pal, "init"))
        side = pal_entry(cid, item, r)              # напарник: его ведёт игрок (turntables/sidekicks.py)
        subj = combatant_subject(r, chars, npc_names)
        if subj:
            st, ctx, _, _ = subj
            if idx == turn:          # что напомнить тому, чей сейчас ход
                hs, he = tracker.turn_hints(st, ctx, "start"), tracker.turn_hints(st, ctx, "end")
                item["hints_start"] = hs["hints"] + (hs["private"] if item["can_resolve"] else [])
                item["hints_end"] = he["hints"]
            hp = tracker.current_hp(st, ctx)
            item["marks"] = mark_views(st, cid, (chars.get(r["ref_id"]) or {}).get("owner_id") if r["kind"] == "pc" else (side or {}).get("lead"),
                                       chars.get(r["ref_id"]) if r["kind"] == "pc" else pal, r["kind"] == "pc")          # у НПС и спутника «Торин рядом» — здесь
            if marks_mod.no_reaction(st.get("marks")):          # «Массивный урон»: реакций нет — кружок «Р» погашен
                item["econ"] = dict(econ, reaction=True)
            item.update(hp=hp, hp_max=tracker.max_hp(st, ctx), temp=st["temp"], conds=condition_view(st, cid), roll=st.get("roll"), hit=st.get("hit"),
                        exhaustion=st["exhaustion"], death=st["death"] if ((r["kind"] == "pc" or side) and hp == 0) else None)
            if item["details_visible"]:
                item.update(conc=st["conc"], conc_check=st["conc_check"],
                            shock=wound_shock_view({"pc": f"pc:{r['ref_id']}", "npc": f"npc:{r['ref_id']}"}.get(r["kind"], f"en:{r['id']}"), cid, st))
                if r["kind"] == "pc" and item["can_resolve"]:      # бонус спасброска — только своим и Мастеру
                    item["con_save"] = dnd_data.fmt_mod(con_bonus_of(chars[r["ref_id"]]) if st["conc_check"] or item["shock"] else ctx.con_save or 0)
                    item["war_caster"] = ctx.war_caster
                elif side and item["can_resolve"]:
                    item["con_save"] = dnd_data.fmt_mod(pal_save(side, "con"))
            if admin or item["can_resolve"] and st.get("marks"):      # длительные травмы (turntables/injuries.py)
                inj_key = {"pc": f"pc:{r['ref_id']}", "npc": f"npc:{r['ref_id']}"}.get(r["kind"], f"en:{r['id']}")
                item["wounds"], item["inj_act"] = injury_view(st, inj_key, cid), injury_act(cid, inj_key, st, r)
            if admin:
                item["fx"] = json.dumps({"id": r["id"], "name": item["name"] if r["kind"] != "npc" else ctx.name,
                                         "conds": {c["key"]: c["rounds"] for c in st["conditions"]},
                                         "exhaustion": st["exhaustion"], "temp": st["temp"],
                                         "conc": st["conc"]}, ensure_ascii=False)
        d = defeated_info(r)
        item.update(defeated=d, fallen=d is not None, final=final_attr(d))        # поверженный: серая строка; final — окно показа финальной анимации
        combat_entry_hook(cid, item, r, idx == turn, cb)     # ЛД/ЛС, застигнут, логово, «погиб N раундов назад» (monsters_plus.py)
        companion_entry_hook(cid, item, r, cb)              # «спутник Лиры», скакун и всадник (companions_combat.py)
        items.append(item)
    for it in items:
        it["key"] = f"cb:{it['id']}"
        it["akey"] = {"pc": f"pc:{it['char_id']}", "npc": f"npc:{rows[items.index(it)]['ref_id']}"}.get(it["kind"], f"en:{it['id']}")
        it["can_act"] = admin or (it["kind"] == "pc" and it["can_resolve"] and pact) or bool((it.get("owner_name") or it.get("pal")) and it.get("mine") and pact)
        it["can_ini"] = admin or bool((it["kind"] == "pc" or it.get("pal") and not it.get("follows")) and it.get("mine") and pact)
    by_id = {it["id"]: it for it in items}
    prompts = []
    for p in combat_prompts(cb):
        it = by_id.get(p["cb"])
        if not it:
            continue
        if p["type"] == "death" and (not it["death"] or max(it["death"].values()) >= 3):
            continue
        prompts.append(dict(p, name=it["name"], text=prompt_text(p), can_enter=it["can_act"]))
    prompts += poison_prompt_rows(cid, {it["akey"]: (it["id"], it["name"], it["can_act"]) for it in items})     # спасброски от яда
    secs = (cb["round"] - 1) * 6
    gids = [r["id"] for r in turn_group_at(cid, rows, turn)] if rows else []     # хоумрул «ходят вместе» (turn_panel.py)
    done = set(json.loads(cb["extra"] or "{}").get("done") or []) if "extra" in cb.keys() else set()
    for it in items:
        it["in_group"] = len(gids) > 1 and it["id"] in gids
        it["turn_done"] = it["id"] in done
    # «Ходят сейчас»: все участники общего хода, кто ещё не закончил (иначе — тот, чей ход по списку)
    acting = [it for it in items if it["in_group"] and not it["turn_done"] and not it.get("fallen")]
    if not acting and items and not items[turn].get("fallen"):
        acting = [items[turn]]
    for it in items:
        it["now"] = any(x is it for x in acting)
    return {"row": cb, "entries": items, "econ_slots": ECON, "turn": turn, "round": cb["round"], "auto_defeat": bool(cb["auto_defeat"]),
            "group": [it for it in items if it["id"] in gids], "players_act": pact, "acting": acting,
            "current": items[turn] if items else None, "prompts": prompts, "timer": turn_timer(cb), "ground": ground_items(cid, cb, items),
            "game_time": f"{secs // 60}:{secs % 60:02d}",
            "waiting_ini": [it for it in items if it["initiative"] is None and not it.get("follows")]}      # напарник «сразу после своего игрока» не бросает


def combat_prompts(cb):
    """Ждущие броски боя (хранятся в combats.events): [{"id", "type": "death" | "save", "cb", ...}]."""
    try:
        lst = json.loads(cb["events"] or "[]")
    except (ValueError, TypeError):
        lst = []
    return [p for p in lst if isinstance(p, dict) and p.get("id") and p.get("type") in ("death", "save", "contest", "cleave", "markhit")] \
        if isinstance(lst, list) else []


def prompt_text(p):
    if p["type"] == "death":
        return "спасбросок от смерти"
    if p["type"] == "cleave":       # «Рассечение» (turntables/cleave.py)
        return f"рассечение, остаток урона {p.get('left')}: кому?"
    if p["type"] == "markhit":      # «Пометка» (turntables/marking.py)
        return f"{p.get('target_name', '')} уходит — " + ("атака по возможности" if p.get("aoo") else "удар вслед с преимуществом, реакция не тратится")
    if p["type"] == "contest":      # цель — герой: итог нападающего до своего броска игрок не видит (его видит Мастер в логе)
        hid = str(p.get("target", "")).startswith("pc:")
        if p.get("kind") == "disarm":
            total = "" if hid else f" (атака {p.get('a_total')})"
            return f"{p.get('actor_name', '')} выбивает оружие{total} — бросьте Атлетику или Акробатику"
        return stunt_say(p, hid)
    if p.get("vs"):
        return f"спасбросок {tracker.SAVE_ABILITIES.get(p['ab'], '?')} Сл {p['dc']}, {p['vs']}"
    return (f"спасбросок {tracker.SAVE_ABILITIES.get(p['ab'], '?')} Сл {p['dc']} против "
            f"«{p.get('mark') or dnd_data.CONDITIONS_BY_ID[p['cond']]['name']}»" if p.get("mark") or p.get("cond") in dnd_data.CONDITIONS_BY_ID else "спасбросок")


def add_turn_prompts(prompts, row, when, chars, npc_names):
    """Начало/конец хода: спасбросок от смерти (у героя с 0 хитов) и повторные спасброски состояний."""
    subj = combatant_subject(row, chars, npc_names)
    if not subj:
        return
    h = tracker.turn_hints(subj[0], subj[1], when)
    if h["death"]:
        prompts[:] = [p for p in prompts if not (p["cb"] == row["id"] and p["type"] == "death")]
        prompts.append({"id": secrets.token_hex(4), "type": "death", "cb": row["id"]})
    for key, sv in h["saves"]:
        prompts[:] = [p for p in prompts if not (p["cb"] == row["id"] and p["type"] == "save" and p.get("cond") == key)]
        sick = contagion.trying(subj[0], key)
        prompts.append({"id": secrets.token_hex(4), "type": "save", "cb": row["id"], "cond": key,
                        "ab": sv["ab"], "dc": sv["dc"], "when": when, **({"mark": sv["name"]} if sv.get("name") else {}), **({"vs": f"«Заражение»: {contagion.score(sick)}"} if sick else {})})


def ask_hurt_saves(akey, cid, st, ctx, info, notes):
    """Существо получило урон, а его состояние снимает спасбросок «когда получит урон» («Драконий страх») — просьба в бой."""
    notes += [f"{ctx.name}: получен урон — «{name}» кончается." for name in subclass_mech.hurt(st)]
    saves = [(x["key"], x["save"]) for x in st["conditions"] if (x.get("save") or {}).get("when") == "hurt"] if info["now"] and not ctx.dead else []
    if not saves:
        return
    cb, row = combat_row_of(cid, akey)
    for key, sv in saves:
        notes.append(f"{ctx.name}: получен урон — спасбросок {tracker.SAVE_ABILITIES[sv['ab']]} Сл {sv['dc']} против «{dnd_data.CONDITIONS_BY_ID[key]['name']}».")
        if row is not None:
            g.setdefault("hurt_saves", []).append({"id": secrets.token_hex(4), "type": "save", "cb": row["id"], "cond": key, "ab": sv["ab"], "dc": sv["dc"], "when": "now"})
    if row is not None:
        if g.get("snap_last") is not None:
            g.snap_last.combat(cid)          # «Отменить» уберёт и просьбу
        get_db().execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps(with_hurt_saves(combat_prompts(cb)), ensure_ascii=False), cb["id"]))


def with_hurt_saves(prompts):
    """Ждущие броски вместе с теми, что появились от урона в этом же запросе: смена хода держит свой список и записывает его поверх."""
    for new in g.get("hurt_saves") or []:
        prompts[:] = [p for p in prompts if not (p["cb"] == new["cb"] and p["type"] == "save" and p.get("cond") == new["cond"])] + [new]
    return prompts


def queue_first_turn(prompts, cb, before, chars, npc_names):
    # До заполнения инициатив порядок первого хода ещё не определён.
    if cb["round"] != 1 or cb["turn"] != 0 or not any(r["initiative"] is None for r in before):
        return
    order = combat_order(cb["id"])
    if order and all(r["initiative"] is not None for r in order):
        add_turn_prompts(prompts, order[0], "start", chars, npc_names)


def save_bonus_of(row, chars, ab):
    """Бонус спасброска участника боя (число) или None, если неизвестен. У героя — тот же итог, что в листе и окне
    проверки: с надетыми предметами и аурой паладина, пока он в сознании."""
    if row["kind"] == "pc" and row["ref_id"] in chars:
        chk = check_lookup(chars[row["ref_id"]], f"sv:{ab}")
        return chk["bonus_n"] if chk else None
    key, cid = row_key(row), row_camp(row)
    return auras.creature_save(cid, key, (combat_creature(key, cid) or {}).get("sb"), ab)[0]


def row_key(row):
    """Ключ участника боя: pc:1 | npc:2 | en:3."""
    return f"{row['kind']}:{row['ref_id']}" if row["kind"] in ("pc", "npc") else f"en:{row['id']}"


def row_camp(row):
    r = get_db().execute("SELECT campaign_id FROM combats WHERE id = ?", (row["combat_id"],)).fetchone()
    return r["campaign_id"] if r else None


def con_bonus_of(ch):
    """Спасбросок Телосложения героя целиком: с надетыми предметами и аурами — для концентрации и «Массивного урона»."""
    chk = check_lookup(ch, "sv:con")
    return chk["bonus_n"] if chk else ch["calc"]["con_save_n"]


def death_save_bonus(ch, _party=()):
    """Бонус к спасброску от смерти: {"bonus": итог, "parts": [{label, value, opt}], "off": [подсказки]}.
    Складываются владение всеми спасбросками («Алмазная душа»), надетые предметы и ауры союзников (turntables/auras.py):
    opt — сайт не знает, рядом ли хозяин ауры, и игрок снимает отметку, если тот далеко. Своя аура не действует: у героя 0 хитов."""
    calc, parts = ch["calc"], []
    if calc.get("death_save_n"):
        parts.append({"label": "Алмазная душа (владение)", "value": calc["death_save_n"], "opt": False})
    for name, v in inventory.save_bonuses(load_items(ch["id"])):
        parts.append({"label": f"Предмет: {name}", "value": v, "opt": False})
    parts += [{"label": name, "value": v, "opt": False} for name, ab, v in ch["calc"]["boon"]["save"] if ab == "*"]          # дар: ко всем спасброскам
    parts += auras.death(ch)
    return {"bonus": sum(p["value"] for p in parts), "parts": parts, "off": auras.silent(ch)}


def can_roll_for(row, c, chars):
    """Может ли текущий пользователь вносить броски за участника боя (инициатива, спасброски)."""
    if is_admin():
        return True
    if row["kind"] == "npc":                  # напарник: бросает игрок, который его ведёт
        n = get_db().execute("SELECT * FROM npcs WHERE id = ?", (row["ref_id"],)).fetchone()
        return bool(n is not None and pal_mine(n) and players_can_act(c))
    ch = chars.get(row["ref_id"]) if row["kind"] == "pc" else None
    return bool(ch and ch["owner_id"] == current_user()["id"] and players_can_act(c))


def preferred_campaign():
    camps = all_campaigns()
    if not camps:
        return None
    if current_user()["tutorial_on"]:          # идёт туториал — «Отряд» ведёт в учебную кампанию
        sb = next((c for c in camps if c["sandbox_user"]), None)
        if sb:
            return sb
    mine = member_campaign_ids()
    for pred in (lambda c: c["status"] == "current" and c["id"] in mine,
                 lambda c: c["status"] == "current", lambda c: True):
        for c in camps:
            if pred(c):
                return c


@app.route("/party")
@login_required
def party_tab():
    c = preferred_campaign()
    if c is None:
        flash("Кампаний пока нет.", "error")
        return redirect(url_for("index"))
    return redirect(url_for("party", cid=c["id"]))


@app.post("/campaign/<int:cid>/party/description")
@admin_required
def party_description(cid):
    get_campaign(cid)
    text = " ".join(request.form.get("description", "").split())[:240]
    db = get_db()
    db.execute("UPDATE campaigns SET party_description = ? WHERE id = ?", (text, cid))
    bump(cid)
    db.commit()
    return redirect(url_for("party", cid=cid))


@app.route("/campaign/<int:cid>/party")
@login_required
def party(cid):
    c = my_campaign(cid)
    db = get_db()
    admin, uid = is_admin(), current_user()["id"]
    chars = load_characters("c.campaign_id = ?", (cid,))
    can_add = admin or (cid in member_campaign_ids() and hero_can_add(cid, uid, chars))
    ses, last = running_session(cid), last_session(cid)
    # свой персонаж — большая панель сверху (если их несколько — выбирается)
    mine = [ch for ch in chars if ch["owner_id"] == uid and ch["status"] != "dead"] if not admin else []
    hero = next((ch for ch in mine if ch["id"] == request.args.get("char", type=int)), mine[0] if mine else None)
    tvs = {ch["id"]: tracker_view(ch, editable=can_act_char(ch, c)) for ch in chars}
    hero_inv = inventory_view(hero, can_edit(hero)) if hero else None      # «Герой → Инвентарь»: то же, что на листе
    for cid_, mark in roll_marks(cid, None if admin else uid).items():
        if cid_ in tvs:
            tvs[cid_]["roll_mark"] = mark
    npc_rows = db.execute("SELECT * FROM npcs WHERE campaign_id = ? ORDER BY name COLLATE NOCASE", (cid,)).fetchall()
    def npc_tv(r):
        own = pal_mine(r)
        tv = tracker_view(npc=r, editable=admin or own and pal_may(r, c))
        if not admin and not own and "hp" not in json.loads(r["revealed"] or "[]"):     # хиты НПС — только если Мастер открыл поле «Хиты»
            tv.update(hp=None, hp_max=None, temp=0, pct=100, down=False, hp_hidden=True)
        return tv
    companions = [(npc_info(r), npc_tv(r)) for r in npc_rows if r["companion"] and (admin or r["listed"] or pal_mine(r))]
    # НПС в сцене игроки видят всегда, если Мастер отметил «Игроки знают об этом НПС» (и вне сессии тоже)
    scene = [npc_info(r) for r in npc_rows if r["in_scene"] and not r["companion"] and (admin or r["listed"])]
    undo = last_undoable(cid)
    if undo and not admin and (undo["user_id"] != uid or not players_can_act(c)):
        undo = None
    redo = last_redoable(cid)
    if redo and not admin and (redo["user_id"] != uid or not players_can_act(c)):
        redo = None
    sessions = db.execute("SELECT number FROM sessions WHERE campaign_id = ? ORDER BY number", (cid,)).fetchall()
    next_number = (ses or last)["number"] + (0 if ses else 1) if (ses or last) else \
        ((sessions[-1]["number"] + 1) if sessions else session_zero.first_number(c))
    return render_template(
        "party.html", c=c, chars=chars, abilities=dnd_data.ABILITIES, tvs=tvs, hero=hero, mine=mine, mystery=hero_unknown(cid),
        chk=check_payload(hero, campaign=c) if hero else None,
        exs={ch["id"]: explain.char(ch, None, check_sheet(ch)) for ch in chars} if admin else {},
        full={ch["id"]: sees_all(ch) for ch in chars},
        members=[ch for ch in chars if not hero or ch["id"] != hero["id"]], companions=companions, scene=scene,
        all_npcs=[npc_info(r) for r in npc_rows] if admin else [],
        npc_tvs={r["id"]: tracker_view(npc=r, editable=True) for r in npc_rows} if admin else {},
        npc_fields=NPC_FIELDS, npc_places=NPC_PLACES, npc_suggest=npc_suggest() if admin else None,
        **conds_for(cid),
        npcs=load_npcs(cid), combat=combat_state(cid), campaigns=all_campaigns(), can_add=can_add,
        ses=ses, last=last, next_number=next_number, log_tail=log_rows(cid, limit=12), undo=undo, redo=redo,
        night=night_view(cid), rest=open_rest(cid), rest_rows={r["character_id"]: r for r in db.execute(
            "SELECT d.* FROM rest_dice d JOIN rests r ON r.id = d.rest_id WHERE r.campaign_id = ? AND r.status = 'open'", (cid,))},
        levelups={r["character_id"]: r for r in db.execute(
            "SELECT l.* FROM levelups l JOIN characters ch ON ch.id = l.character_id WHERE l.campaign_id = ? AND " + LEVELUP_LIVE + " ORDER BY l.id DESC", (cid,))},
        players_act=bool(c["players_act"]),
        journal=journal_summary(cid),
        loot=loot_items(cid), loot_deal=deal_payload(cid), loot_money=loot_coins(cid), loot_got=loot_got(cid), coin_value=COIN_VALUE, can_loot=can_take_loot(c), coin_names=COINS,
        eq_names=[x["name"] for x in inventory.EQUIPMENT["weapons"] + inventory.EQUIPMENT["armor"] + inventory.EQUIPMENT["gear"]],
        eq_items=[{"n": x["name"], "g": "e" if x.get("opt") else g, "i": (x.get("damage", "") + (" " + x.get("dtype", "") if x.get("dtype") else "")) if g == "w"
                   else (f"КД {x['ac']}" if x.get("ac") else "") if g == "a" else "", "w": x.get("weight") or 0}
                  for g, src in (("w", "weapons"), ("a", "armor"), ("g", "gear")) for x in inventory.EQUIPMENT[src]],
        item_kinds=inventory.KINDS,
        hero_inv=hero_inv, hero_inv_groups=inventory_play(hero_inv) if hero_inv else [],
        damage_types=inventory.DAMAGE_TYPES, item_props=inventory.PROPS, item_actions=inventory.ACTIONS,
        ability_choices=inventory.ABILITY_CHOICES,
        handouts=handout_items(cid, uid), handout_players=campaign_players(cid) if admin else [],
        msg_styles=MESSAGE_STYLES, msg_groups=MESSAGE_GROUPS,
        handout_active=active_shows(cid) if admin else [], handout_default=handout_session_default(cid),
        handout_sessions=[r["number"] for r in sessions][::-1])


def npc_form_fields(data, whole=False):
    """Поля НПС из формы — поверх того, что уже хранится: отношения к героям, Восприятие и существо бестиария не стираются.
    Новое слово в «Отношение к отряду» заменяет прежнюю ступень отряда; отношения к отдельным героям остаются."""
    was = data.get("attitude") or ""
    for key, _, kind in NPC_FIELDS:
        if key != "name" and (whole or key in request.form):
            data[key] = request.form.get(key, "")[: (NPC_TEXT_MAX if kind == "text" else 150)]
    if (data.get("attitude") or "") != was:
        (data.get("attitudes") or {}).pop("all", None)
    return data


@app.route("/npc/<int:nid>/quick", methods=["POST"])
@admin_required
def npc_quick(nid):
    """Быстрая правка НПС прямо из «Отряда»: поля и что из них знают игроки."""
    row = get_npc(nid)
    db = get_db()
    data = npc_form_fields(json.loads(row["data"] or "{}"))
    name = " ".join(request.form.get("name", row["name"]).split())[:100] or row["name"]
    revealed = [k for k in NPC_REVEALABLE if request.form.get("show_" + k)]
    db.execute("UPDATE npcs SET name = ?, data = ?, revealed = ?, listed = ?, updated_at = ? WHERE id = ?",
               (name, json.dumps(data, ensure_ascii=False), json.dumps(revealed), int(bool(request.form.get("listed"))),
                now(), nid))
    pal_resync(nid)          # хиты и КД напарника считает его лист
    bump(row["campaign_id"])
    db.commit()
    flash(f"НПС «{name}» сохранён.", "ok")
    return redirect(url_for("party", cid=row["campaign_id"]) + "#scene")


@app.route("/npc/<int:nid>/scene", methods=["POST"])
@admin_required
def npc_scene(nid):
    """Где НПС: нигде / в сцене / в отряде — что-то одно."""
    row = get_npc(nid)
    place = request.form.get("place")
    if place not in NPC_PLACES or place == npc_place(row):
        return redirect(url_for("party", cid=row["campaign_id"]) + "#scene")
    was = npc_place(row)
    snap = Snapshot().place(nid)
    get_db().execute("UPDATE npcs SET companion = ?, in_scene = ? WHERE id = ?",
                     (int(place == "party"), int(place == "scene"), nid))
    text = {"scene": "появляется в сцене", "party": "присоединяется к отряду"}.get(place) or         {"scene": "покидает сцену", "party": "больше не член отряда"}[was]
    log_event(row["campaign_id"], f"{row['name']} {text}", kind="scene",
              gm_only=not row["listed"] or ("name" not in json.loads(row["revealed"] or "[]")), undo=snap.dump())
    bump(row["campaign_id"])
    get_db().commit()
    return redirect(url_for("party", cid=row["campaign_id"]) + "#scene")


# --------------------------------------------------------------------------
# Раздаточные материалы: Мастер показывает картинку, видео, звук или текст — на время или пока не закроет.
# Материалы лежат в разделе своей сессии; пересмотр — по правилам, которые задал Мастер.
# --------------------------------------------------------------------------
HANDOUT_MAX_BYTES = 150 * 1024 * 1024
HANDOUT_EXT = {"image": {"png", "jpg", "jpeg", "gif", "webp"}, "video": {"mp4", "webm", "mov", "m4v"},
               "audio": {"mp3", "ogg", "m4a", "wav"}}
HANDOUT_KINDS = {"image": "Картинка", "video": "Видео", "audio": "Звук", "text": "Текст"}
HANDOUT_ICONS = {"image": "u-portrait", "video": "u-eye", "audio": "u-bell", "text": "u-scroll"}


def handout_replay(raw):
    """Правила пересмотра: можно ли, сколько раз (на отряд или каждому) и сколько секунд."""
    r = raw if isinstance(raw, dict) else {}
    def num(v, d, lo, hi):
        try:
            return max(lo, min(hi, int(v)))
        except (TypeError, ValueError):
            return d
    return {"allow": bool(r.get("allow")),
            "limit_mode": r.get("limit_mode") if r.get("limit_mode") in ("none", "party", "each") else "none",
            "limit": num(r.get("limit"), 1, 1, 99),
            "time_mode": r.get("time_mode") if r.get("time_mode") in ("same", "custom", "unlimited") else "same",
            "seconds": num(r.get("seconds"), 30, 3, 3600)}


def replay_from_form(f):
    return handout_replay({"allow": f.get("replay_allow"), "limit_mode": f.get("limit_mode"), "limit": f.get("limit"),
                           "time_mode": f.get("time_mode"), "seconds": f.get("replay_seconds")})


def replay_text(r):
    if not r["allow"]:
        return "пересматривать нельзя"
    times = {"none": "без ограничений", "party": f"{r['limit']} раз на весь отряд",
             "each": f"{r['limit']} раз каждому"}[r["limit_mode"]]
    secs = {"same": "столько же, сколько при показе", "custom": f"по {r['seconds']} с",
            "unlimited": "без ограничения времени"}[r["time_mode"]]
    return f"пересмотр: {times}, {secs}"


def campaign_players(cid):
    """Игроки кампании (не Мастера): участники и владельцы героев — [{id, username, chars}]. В учебной кампании Мастера
    игрок — он сам: иначе ему некому показать материал и отправить послание."""
    db = get_db()
    own = db.execute("SELECT sandbox_user FROM campaigns WHERE id = ?", (cid,)).fetchone()
    own = own["sandbox_user"] if own else None
    ids = {r[0] for r in db.execute("SELECT user_id FROM campaign_members WHERE campaign_id = ?", (cid,))}
    ids |= {r[0] for r in db.execute("SELECT owner_id FROM characters WHERE campaign_id = ? AND owner_id IS NOT NULL", (cid,))}
    out = []
    for u in db.execute("SELECT id, username, is_admin, role FROM users ORDER BY username COLLATE NOCASE"):
        if u["id"] in ids and (not u["is_admin"] or u["id"] == own) and u["role"] != "spectator":
            chars = [r[0] for r in db.execute("SELECT name FROM characters ch WHERE campaign_id = ? AND owner_id = ?"          # погибший и ушедший из отряда — не подпись игрока
                                              " AND status NOT IN ('dead', 'left') AND " + hero_known_sql("ch") + " ORDER BY id", (cid, u["id"]))]
            out.append({"id": u["id"], "username": u["username"], "chars": chars})
    return out


def _parse_ts(ts):
    try:
        return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


def time_left(started, seconds):
    """Сколько секунд осталось (None — без ограничения, 0 — время вышло)."""
    if seconds is None:
        return None
    st = _parse_ts(started)
    return max(0, int(seconds - (datetime.now() - st).total_seconds())) if st else 0


def active_shows(cid):
    out = []
    for s in get_db().execute("SELECT s.*, h.title, h.kind, h.campaign_id FROM handout_shows s JOIN handouts h ON h.id = s.handout_id"
                              " WHERE h.campaign_id = ? AND s.ended_at = '' ORDER BY s.id DESC", (cid,)):
        left = time_left(s["started_at"], s["seconds"])
        if left is None or left > 0:
            out.append(dict(s, left=left, audience=json.loads(s["audience"] or "[]")))
    return out


def active_view(uid, hid=None):
    for v in get_db().execute("SELECT v.*, h.title, h.kind, h.campaign_id FROM handout_views v JOIN handouts h ON h.id = v.handout_id"
                              " WHERE v.user_id = ? AND v.ended_at = ''" + (" AND v.handout_id = ?" if hid else "")
                              + " ORDER BY v.id DESC", (uid, hid) if hid else (uid,)):
        left = time_left(v["started_at"], v["seconds"])
        if left is None or left > 0:
            return dict(v, left=left)
    return None


def handout_received(h, uid):
    """Показывали ли материал этому игроку."""
    return any(uid in json.loads(s["audience"] or "[]") for s in get_db().execute(
        "SELECT audience FROM handout_shows WHERE handout_id = ?", (h["id"],)))


def handout_can_open(h, uid):
    """Можно ли сейчас отдать файл или текст: Мастеру — всегда, игроку — во время показа или своего пересмотра."""
    if is_admin():
        return True
    if any(s["handout_id"] == h["id"] and uid in s["audience"] for s in active_shows(h["campaign_id"])):
        return True
    return active_view(uid, h["id"]) is not None


def replay_state(h, uid):
    """Для игрока: можно ли пересмотреть, сколько раз осталось, на сколько секунд — и почему нельзя."""
    r = handout_replay(json.loads(h["replay"] or "{}"))
    db = get_db()
    last_show = db.execute("SELECT seconds FROM handout_shows WHERE handout_id = ? ORDER BY id DESC LIMIT 1", (h["id"],)).fetchone()
    secs = {"same": last_show["seconds"] if last_show else None, "custom": r["seconds"], "unlimited": None}[r["time_mode"]]
    out = {"can": False, "left": None, "seconds": secs, "why": ""}
    if not r["allow"]:
        out["why"] = "Мастер не разрешил пересматривать"
        return out
    if r["limit_mode"] == "party":
        used = db.execute("SELECT COUNT(*) FROM handout_views WHERE handout_id = ?", (h["id"],)).fetchone()[0]
        out["left"] = max(0, r["limit"] - used)
    elif r["limit_mode"] == "each":
        used = db.execute("SELECT COUNT(*) FROM handout_views WHERE handout_id = ? AND user_id = ?", (h["id"], uid)).fetchone()[0]
        out["left"] = max(0, r["limit"] - used)
    out["can"] = out["left"] is None or out["left"] > 0
    if not out["can"]:
        out["why"] = "просмотры закончились" + (" (общие на отряд)" if r["limit_mode"] == "party" else "")
    return out


HANDOUT_NEW_DAYS = 14


def handout_fresh(hid, uid, last_shown):
    """«Новое» в списке игрока: показали за последние две недели, а сам он после показа материал ещё не открывал."""
    since = (datetime.now() - timedelta(days=HANDOUT_NEW_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    return bool(last_shown) and last_shown >= since and get_db().execute(
        "SELECT 1 FROM handout_views WHERE handout_id = ? AND user_id = ? AND started_at >= ?", (hid, uid, last_shown)).fetchone() is None


def handout_items(cid, uid=None, admin=None):
    """Материалы кампании для списка: Мастеру — все со статистикой, игроку — только показанные ему."""
    admin = is_admin() if admin is None else admin
    db = get_db()
    out = []
    for h in db.execute("SELECT * FROM handouts WHERE campaign_id = ? ORDER BY session_number IS NULL, session_number DESC, id DESC", (cid,)):
        if not admin and not handout_received(h, uid):
            continue
        shows = db.execute("SELECT COUNT(*), MAX(started_at) FROM handout_shows WHERE handout_id = ?", (h["id"],)).fetchone()
        item = {"row": h, "id": h["id"], "title": h["title"], "kind": h["kind"], "kind_name": HANDOUT_KINDS[h["kind"]],
                "icon": HANDOUT_ICONS[h["kind"]], "session": h["session_number"], "shown": shows[0],
                "last_shown": shows[1] or "", "replay": handout_replay(json.loads(h["replay"] or "{}"))}
        item["replay_text"] = replay_text(item["replay"])
        if admin:
            item["views"] = db.execute("SELECT COUNT(*) FROM handout_views WHERE handout_id = ?", (h["id"],)).fetchone()[0]
            item["src"] = url_for("handout_file", hid=h["id"], v=h["file"]) if h["file"] else ""
        else:
            item["state"] = replay_state(h, uid)
            item["new"] = item["state"]["can"] and handout_fresh(h["id"], uid, item["last_shown"])
        out.append(item)
    return out


def handout_session_default(cid):
    ses = running_session(cid) or last_session(cid)
    return ses["number"] if ses else None


def save_handout_file(f):
    """Сохраняет загруженный файл материала. Возвращает (имя, вид) или (None, текст ошибки)."""
    ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
    kind = next((k for k, exts in HANDOUT_EXT.items() if ext in exts), None)
    if not kind:
        return None, "Можно загрузить картинку (png, jpg, gif, webp), видео (mp4, webm, mov) или звук (mp3, ogg, m4a, wav)."
    f.stream.seek(0, os.SEEK_END)
    size = f.stream.tell()
    f.stream.seek(0)
    if size > HANDOUT_MAX_BYTES:
        return None, f"Файл слишком большой: максимум {HANDOUT_MAX_BYTES // (1024 * 1024)} МБ."
    os.makedirs(HANDOUT_DIR, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    f.save(os.path.join(HANDOUT_DIR, name))
    return name, kind


def get_handout(hid):
    h = get_db().execute("SELECT * FROM handouts WHERE id = ?", (hid,)).fetchone()
    if h is None:
        abort(404)
    return h


def handout_back(cid):
    return redirect(safe_next(request.form.get("next")) if request.form.get("next") else url_for("party", cid=cid) + "#handouts")


@app.route("/campaign/<int:cid>/handouts", methods=["POST"])
@admin_required
def handout_new(cid):
    get_campaign(cid)
    f = request.form
    title = " ".join(f.get("title", "").split())[:150]
    body = f.get("body", "").replace("\r\n", "\n")[:20000]
    up = request.files.get("file")
    if not (up and up.filename):
        up = picked_session_file(f, cid) or up        # «Из файлов сессий» вместо загрузки (session_prep.py)
    name, kind = "", "text"
    if up and up.filename:
        name, kind = save_handout_file(up)
        if name is None:
            flash(kind, "error")
            return handout_back(cid)
    elif not body.strip():
        flash("Добавьте файл или напишите текст.", "error")
        return handout_back(cid)
    title = title or (os.path.splitext(up.filename)[0][:150] if up and up.filename else "Записка")
    ses = f.get("session_number", "")
    db = get_db()
    db.execute("INSERT INTO handouts (campaign_id, session_number, title, kind, file, body, replay, created_at)"
               " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
               (cid, int(ses) if ses.isdigit() else None, title, kind, name, body,
                json.dumps(replay_from_form(f)), now()))
    bump(cid)
    db.commit()
    flash(f"Материал «{title}» добавлен. Нажмите «Показать», когда придёт время.", "ok")
    return handout_back(cid)


@app.route("/handout/<int:hid>/edit", methods=["POST"])
@admin_required
def handout_edit(hid):
    h = get_handout(hid)
    f = request.form
    db = get_db()
    name, kind = h["file"], h["kind"]
    up = request.files.get("file")
    if not (up and up.filename):
        up = picked_session_file(f, h["campaign_id"]) or up
    if up and up.filename:
        new, k = save_handout_file(up)
        if new is None:
            flash(k, "error")
            return handout_back(h["campaign_id"])
        if h["file"]:
            try:
                os.remove(os.path.join(HANDOUT_DIR, h["file"]))
            except OSError:
                pass
        name, kind = new, k
    ses = f.get("session_number", "")
    db.execute("UPDATE handouts SET title = ?, body = ?, session_number = ?, replay = ?, file = ?, kind = ? WHERE id = ?",
               (" ".join(f.get("title", "").split())[:150] or h["title"], f.get("body", "").replace("\r\n", "\n")[:20000],
                int(ses) if ses.isdigit() else None, json.dumps(replay_from_form(f)), name, kind, hid))
    bump(h["campaign_id"])
    db.commit()
    flash("Материал сохранён.", "ok")
    return handout_back(h["campaign_id"])


@app.route("/handout/<int:hid>/delete", methods=["POST"])
@admin_required
def handout_delete(hid):
    h = get_handout(hid)
    db = get_db()
    db.execute("DELETE FROM handouts WHERE id = ?", (hid,))
    if h["file"]:
        try:
            os.remove(os.path.join(HANDOUT_DIR, h["file"]))
        except OSError:
            pass
    bump(h["campaign_id"])
    db.commit()
    flash(f"Материал «{h['title']}» удалён.", "ok")
    return handout_back(h["campaign_id"])


@app.route("/handout/<int:hid>/show", methods=["POST"])
@admin_required
def handout_show(hid):
    """Показать материал: всем игрокам или выбранным, на N секунд или пока Мастер не закроет."""
    h = get_handout(hid)
    cid, f, db = h["campaign_id"], request.form, get_db()
    players = campaign_players(cid)
    if f.get("audience") == "some":
        picked = {int(x) for x in f.getlist("uid") if x.isdigit()}
        audience = [p["id"] for p in players if p["id"] in picked]
        if not audience:
            flash("Отметьте, кому показать.", "error")
            return handout_back(cid)
    else:
        audience = [p["id"] for p in players]
    try:
        seconds = None if f.get("until_closed") else max(3, min(3600, int(f.get("seconds", "30"))))
    except ValueError:
        seconds = 30
    db.execute("UPDATE handout_shows SET ended_at = ? WHERE ended_at = '' AND handout_id IN"
               " (SELECT id FROM handouts WHERE campaign_id = ?)", (now(), cid))     # одновременно — один показ
    db.execute("INSERT INTO handout_shows (handout_id, started_at, seconds, countdown, audience) VALUES (?, ?, ?, ?, ?)",
               (hid, now(), seconds, int(bool(f.get("countdown"))), json.dumps(audience)))
    if h["session_number"] is None and handout_session_default(cid) is not None:
        db.execute("UPDATE handouts SET session_number = ? WHERE id = ?", (handout_session_default(cid), hid))
    some = len(audience) < len(players)
    who = ", ".join(" / ".join(p["chars"]) or p["username"] for p in players if p["id"] in audience)
    log_event(cid, f"🖼 Мастер показывает «{h['title']}»" + (f" — {who}" if some else "")
              + (f" ({seconds} с)" if seconds else ""), kind="scene", gm_only=some)
    db.commit()
    return handout_back(cid)


@app.route("/handout/show/<int:sid>/end", methods=["POST"])
@admin_required
def handout_show_end(sid):
    row = get_db().execute("SELECT s.id, h.campaign_id FROM handout_shows s JOIN handouts h ON h.id = s.handout_id"
                           " WHERE s.id = ?", (sid,)).fetchone()
    if row is None:
        abort(404)
    get_db().execute("UPDATE handout_shows SET ended_at = ? WHERE id = ?", (now(), sid))
    bump(row["campaign_id"])
    get_db().commit()
    return handout_back(row["campaign_id"])


@app.route("/handout/<int:hid>/view", methods=["POST"])
@login_required
def handout_view(hid):
    """Игрок пересматривает материал (если Мастер разрешил и просмотры не закончились)."""
    h = get_handout(hid)
    uid = current_user()["id"]
    fetch_req = request.headers.get("X-Requested-With") == "fetch"
    if is_admin():
        return {"ok": True} if fetch_req else redirect(url_for("party", cid=h["campaign_id"]) + "#handouts")
    if not handout_received(h, uid):
        abort(403)
    if active_view(uid, hid) is None:
        st = replay_state(h, uid)
        if not st["can"]:
            if fetch_req:
                return {"ok": False, "error": st["why"]}, 409
            flash(f"Нельзя пересмотреть: {st['why']}.", "error")
            return redirect(request.referrer or url_for("index"))
        get_db().execute("INSERT INTO handout_views (handout_id, user_id, started_at, seconds) VALUES (?, ?, ?, ?)",
                         (hid, uid, now(), st["seconds"]))
        get_db().commit()
    return {"ok": True} if fetch_req else redirect(request.referrer or url_for("index"))


@app.route("/handout/view/<int:vid>/end", methods=["POST"])
@login_required
def handout_view_end(vid):
    get_db().execute("UPDATE handout_views SET ended_at = ? WHERE id = ? AND user_id = ?", (now(), vid, current_user()["id"]))
    get_db().commit()
    return {"ok": True}


@app.route("/handout/<int:hid>/file")
@login_required
def handout_file(hid):
    h = get_handout(hid)
    if not h["file"] or not handout_can_open(h, current_user()["id"]):
        abort(403)
    resp = send_from_directory(HANDOUT_DIR, h["file"], conditional=True)
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


def pin_payload(h, uid):
    """Метки карты, видимые пользователю: Мастер видит все, игрок — общие и свои."""
    admin = is_admin()
    out = []
    for r in get_db().execute("SELECT * FROM handout_pins WHERE handout_id = ? ORDER BY id", (h["id"],)):
        if not (admin or r["scope"] == "all" or r["user_id"] == uid):
            continue
        mine = r["user_id"] == uid
        out.append({"id": r["id"], "x": r["x"], "y": r["y"], "text": r["text"], "author": r["author"] or "—", "scope": r["scope"],
                    "mine": mine, "can_edit": mine or admin, "can_scope": mine, "at": r["updated_at"][5:16].replace("-", ".")})
    return out


@app.route("/handout/<int:hid>/pins", methods=["GET", "POST"])
@login_required
def handout_pins(hid):
    """Метки на карте. GET — список; POST: add (x, y, text, scope), edit (id, text, scope), delete (id)."""
    h = get_handout(hid)
    uid = current_user()["id"]
    if h["kind"] != "image" or not handout_can_open(h, uid):
        abort(403)
    db = get_db()
    err = None
    if request.method == "POST":
        act, f = request.form.get("action"), request.form
        text = (f.get("text") or "").strip()[:360]
        scope = "me" if f.get("scope") == "me" else "all"
        if act == "add":
            try:
                x, y = float(f.get("x")), float(f.get("y"))
            except (TypeError, ValueError):
                x = y = None
            if x is None or not (0 <= x <= 1 and 0 <= y <= 1):
                err = "Не удалось определить место на карте."
            elif not text:
                err = "Напишите заметку к метке."
            else:
                db.execute("INSERT INTO handout_pins (handout_id, user_id, author, x, y, text, scope, created_at, updated_at)"
                           " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (hid, uid, author_name(h["campaign_id"]), x, y, text, scope, now(), now()))
        else:
            row = db.execute("SELECT * FROM handout_pins WHERE id = ? AND handout_id = ?", (f.get("id", type=int), hid)).fetchone()
            if row is None:
                err = "Метка не найдена."
            elif act == "edit" and row["user_id"] == uid:
                if not text:
                    err = "Напишите заметку к метке."
                else:
                    db.execute("UPDATE handout_pins SET text = ?, scope = ?, updated_at = ? WHERE id = ?", (text, scope, now(), row["id"]))
            elif act == "delete" and (row["user_id"] == uid or is_admin()):
                db.execute("DELETE FROM handout_pins WHERE id = ?", (row["id"],))
            else:
                abort(403)
        db.commit()
    return {"ok": err is None, "error": err, "pins": pin_payload(h, uid)}


@app.route("/handout/<int:hid>/map")
@login_required
def handout_map(hid):
    """Карта с метками отдельной страницей (Мастеру — всегда; игроку — пока материал ему открыт)."""
    h = get_handout(hid)
    if h["kind"] != "image" or not handout_can_open(h, current_user()["id"]):
        abort(403)
    return render_template("handout_map.html", h=h, c=get_campaign(h["campaign_id"]), pins=pin_payload(h, current_user()["id"]))


@app.route("/handout/<int:hid>/content")
@login_required
def handout_content(hid):
    h = get_handout(hid)
    if not handout_can_open(h, current_user()["id"]):
        abort(403)
    return {"title": h["title"], "kind": h["kind"], "html": str(render_content(h["body"])) if h["body"].strip() else "",
            "src": url_for("handout_file", hid=hid, v=h["file"]) if h["file"] else ""}


def live_handout(uid, cids):
    """Что показать игроку поверх страницы: идущий показ Мастера или свой пересмотр."""
    for cid in cids:
        for s in active_shows(cid):
            if uid in s["audience"]:
                return {"key": f"show-{s['id']}", "hid": s["handout_id"], "title": s["title"], "kind": s["kind"],
                        "left": s["left"], "total": s["seconds"], "countdown": bool(s["countdown"]),
                        "content": url_for("handout_content", hid=s["handout_id"]), "mine": False}
    v = active_view(uid)
    if v and v["campaign_id"] in cids:
        return {"key": f"view-{v['id']}", "hid": v["handout_id"], "title": v["title"], "kind": v["kind"],
                "left": v["left"], "total": v["seconds"], "countdown": True,
                "content": url_for("handout_content", hid=v["handout_id"]), "mine": True,
                "end": url_for("handout_view_end", vid=v["id"])}
    return None


# --------------------------------------------------------------------------
# «Мастер просит бросок»: игрок вводит выпавшее на d20, бонус героя добавляет сайт; итог и Сл видит только Мастер.
# --------------------------------------------------------------------------
ROLL_ADV = {"": "обычный бросок", "adv": "с преимуществом", "dis": "с помехой"}


def roll_spec(ch, kind, ref):
    """(название проверки, бонус героя ch) или None. Число — то самое, что на листе (check_sheet): с кольцом и плащом защиты,
    аурой паладина, половиной мастерства барда и чемпиона, своим числом героя. Свой счёт здесь расходился с листом: игрок видел
    в окне просьбы «+2», на листе «+3», а «успех / провал» у Мастера считался по меньшему."""
    key = {"skill": f"sk:{ref}", "init": "init", "save": f"sv:{ref}", "ability": f"ab:{ref}"}.get(kind)
    row = check_lookup(ch, key) if key else None
    return (row["name"], int(row["bonus_n"])) if row else None


def roll_choices():
    """Что можно запросить: [(значение формы, название)] — по группам."""
    abil = dnd_data.ABILITIES
    return [("Навыки", [(f"skill:{s['id']}", s["name"]) for s in dnd_data.SKILLS]),
            ("Спасброски", [(f"save:{a['id']}", a["name"]) for a in abil]),
            ("Проверки характеристик", [(f"ability:{a['id']}", a["name"]) for a in abil]),
            ("Другое", [("init:", "Инициатива")])]


def roll_kind(label):
    """Раздел просьбы по названию проверки: для подзаголовков в списке Мастера."""
    return "save" if label.startswith("Спасбросок") else "ability" if label.startswith("Проверка:") else "other" if label == "Инициатива" else "skill"


ROLL_KIND_NAMES = [("skill", "Навыки"), ("save", "Спасброски"), ("ability", "Проверки характеристик"), ("tool", "Инструменты"), ("other", "Другое")]


def roll_rows(cid, closed=None, limit=30):
    """Просьбы кампании для Мастера с результатами по героям и НПС. closed: False — активные, True — прошлые, None — все."""
    db = get_db()
    out = []
    where = "" if closed is None else " AND closed = %d" % int(closed)
    for r in db.execute("SELECT * FROM roll_requests WHERE campaign_id = ?" + where + " ORDER BY id DESC LIMIT ?", (cid, limit)):
        to, m = [], json.loads(r["meta"] or "{}")
        if "aff" in m:              # спасброски «Недугов» — в своём окне (turntables/afflictions_win.py)
            continue
        for t in db.execute("SELECT t.*, ch.name FROM roll_request_to t JOIN characters ch ON ch.id = t.character_id"
                            " WHERE t.request_id = ? ORDER BY ch.name COLLATE NOCASE", (r["id"],)):
            total = t["rolled"] + t["bonus"] if t["rolled"] is not None else None
            to.append({**dict(t), "npc": False, "ref": t["character_id"], "total": total, "bonus_txt": dnd_data.fmt_mod(t["bonus"]),
                       "mode_name": ROLL_ADV.get(t["mode"], ""), "two": roll_mode_for(r["adv"], m, t["character_id"]) != "",
                       "mode_here": roll_mode_for(r["adv"], m, t["character_id"]),
                       "pass": None if total is None or r["dc"] is None else total >= r["dc"],
                       "crit": "nat20" if t["rolled"] == 20 else "nat1" if t["rolled"] == 1 else "",
                       "url": url_for("roll_answer", rid=r["id"], chid=t["character_id"])})
        for t in db.execute("SELECT t.*, n.name FROM roll_request_npc t JOIN npcs n ON n.id = t.npc_id"
                            " WHERE t.request_id = ? ORDER BY n.name COLLATE NOCASE", (r["id"],)):
            to.append({**dict(t), "npc": True, "ref": t["npc_id"], "die1": t["total"], "die2": None, "rolled": t["total"],
                       "bonus_txt": "", "mode_name": "", "two": False, "crit": "", "delivered_at": "1",
                       "pass": None if t["total"] is None or r["dc"] is None else t["total"] >= r["dc"],
                       "url": url_for("roll_npc_answer", rid=r["id"], nid=t["npc_id"])})
        out.append({**dict(r), "to": to, "adv_name": ROLL_ADV.get(r["adv"], ""), "kind": "tool" if m.get("tl") else roll_kind(r["label"]), "m": m, "anon": roll_anon(r["label"])})
    return roll_group_rows(out)          # групповая: «справились 3 из 5»; «Скрытность отряда против…» — кто замечен


def roll_mode_for(adv, meta, chid):
    """Режим броска героя: свой (страх: «Храбрость») или общий для просьбы."""
    return (meta.get("modes") or {}).get(str(chid), adv or "")


def roll_anon(label):
    """«Скрыть, что именно бросают»: что видит игрок вместо названия."""
    return "Спасбросок" if label.startswith("Спасбросок") else label if label == "Инициатива" else "Проверка"


def roll_groups(rows):
    """Активные просьбы по разделам: [(название раздела, [просьбы])], пустые разделы пропускаются."""
    return [(name, [r for r in rows if r["kind"] == k]) for k, name in ROLL_KIND_NAMES if any(r["kind"] == k for r in rows)]


def roll_marks(cid, owner_id=None):
    """Отметки для карточек отряда: {id героя: 'wait' | 'done'} по незакрытым просьбам. Мастеру — все, игроку — только его."""
    rows = get_db().execute(
        "SELECT t.character_id, t.die1 FROM roll_request_to t JOIN roll_requests r ON r.id = t.request_id JOIN characters ch ON ch.id = t.character_id"
        " WHERE r.campaign_id = ? AND r.closed = 0" + (" AND r.meta NOT LIKE '%\"self\"%' AND ch.owner_id = ?" if owner_id is not None else "") + " ORDER BY r.id",
        (cid,) if owner_id is None else (cid, owner_id)).fetchall()
    out = {}
    for t in rows:                      # новее просьба — важнее; «ждёт» важнее «ответил»
        done = t["die1"] is not None
        out[t["character_id"]] = "done" if done and out.get(t["character_id"]) != "wait" else "wait"
    return out


def live_rolls(uid):
    """Незакрытые просьбы игроку: окно с бонусом героя и полем для выпавшего. Сл не передаётся."""
    db = get_db()
    rows = db.execute("SELECT t.request_id, t.character_id, t.bonus, t.delivered_at, r.label, r.adv, r.note, r.campaign_id, r.meta, ch.name AS hero"
                      " FROM roll_request_to t JOIN roll_requests r ON r.id = t.request_id JOIN characters ch ON ch.id = t.character_id"
                      " WHERE ch.owner_id = ? AND r.closed = 0 AND t.die1 IS NULL AND r.meta NOT LIKE '%\"self\"%' ORDER BY r.id, ch.id", (uid,)).fetchall()
    out = []
    keys = {}       # название просьбы → ключ проверки листа: из чего бонус (пунктир на числе в окне)
    if rows:
        chk_of = {"skill": "sk:", "save": "sv:", "ability": "ab:"}
        keys = {roll_label(*v.split(":", 1)): (chk_of[v.split(":")[0]] + v.split(":", 1)[1]) if v.split(":")[0] in chk_of else "init"
                for _, items in roll_choices() for v, _ in items}
    for t in rows:
        if not t["delivered_at"]:
            db.execute("UPDATE roll_request_to SET delivered_at = ? WHERE request_id = ? AND character_id = ?",
                       (now(), t["request_id"], t["character_id"]))
            bump(t["campaign_id"])
        meta = json.loads(t["meta"] or "{}")
        mode = roll_mode_for(t["adv"], meta, t["character_id"])
        if meta.get("hide"):            # тайный бросок: ни названия, ни бонуса, ни причины второй кости
            out.append({"key": f"roll-{t['request_id']}-{t['character_id']}", "label": roll_anon(t["label"]), "hero": t["hero"], "hero_id": t["character_id"],
                        "hidden": True, "bonus": "", "bonus_n": 0, "adv": mode, "note": t["note"], "parts": None,
                        "url": url_for("roll_answer", rid=t["request_id"], chid=t["character_id"])})
            continue
        why = (meta.get("why") or {}).get(str(t["character_id"]))
        ref = keys.get(t["label"]) or (meta.get("tl") or {}).get(str(t["character_id"]))
        chk = check_lookup(get_character(t["character_id"]), ref) if ref else None
        out.append({"key": f"roll-{t['request_id']}-{t['character_id']}", "label": t["label"], "hero": t["hero"], "hero_id": t["character_id"],
                    "bonus": dnd_data.fmt_mod(t["bonus"]), "bonus_n": t["bonus"], "adv": mode, "note": t["note"],
                    "why": ("▲ " if mode == "adv" else "▼ ") + ", ".join(why) if why else "",
                    "tools": tool_for_skills(get_character(t["character_id"])).get(ref[3:]) if ref and ref.startswith("sk:") and not why else None,
                    # разбор — только если бонус с тех пор не изменился: иначе он не сойдётся с числом в окне
                    "parts": [[n, v] for n, v in chk["parts"]] if chk and chk["bonus_n"] == t["bonus"] else None,
                    "url": url_for("roll_answer", rid=t["request_id"], chid=t["character_id"])})
    if rows:
        db.commit()
    return out


def roll_label(kind, ref):
    """Название проверки по значению формы (без героя) или None."""
    names = {v: n for _, items in roll_choices() for v, n in items}
    n = names.get(f"{kind}:{ref}")
    if n is None:
        return None
    return n if kind in ("skill", "init") else ("Спасбросок: " if kind == "save" else "Проверка: ") + n


@app.route("/campaign/<int:cid>/rolls", methods=["GET", "POST"])
@admin_required
def gm_rolls(cid):
    """Мастер: попросить бросок (одну или несколько проверок) у героев и НПС, следить за итогами."""
    c = get_campaign(cid)
    db = get_db()
    heroes = [ch for ch in load_characters("c.campaign_id = ? AND c.owner_id IS NOT NULL AND c.status != 'dead'", (cid,))]
    npcs = load_npcs(cid)
    if request.method == "POST":
        f = request.form
        chosen = [ch for ch in heroes if str(ch["id"]) in f.getlist("hero")]
        chosen_npcs = [n for n in npcs if str(n["id"]) in f.getlist("npc")]
        checks = []
        for v in dict.fromkeys(f.getlist("check")):
            kind, _, ref = v.partition(":")
            label = roll_label(kind, ref)
            if label is not None:
                raw = (f.get(f"dc:{v}") or f.get("dc") or "").strip()      # у каждой проверки своя Сл; общая «dc» — запасная
                checks.append((kind, ref, label, int(raw) if raw.isdigit() and 1 <= int(raw) <= 40 else None))
        adv = f.get("adv") if f.get("adv") in ("adv", "dis") else ""
        plan = [(k, r_, lab, dc, [(ch, roll_spec(ch, k, r_)) for ch in chosen]) for k, r_, lab, dc in checks]
        if not checks or not (chosen or chosen_npcs) or any(s is None for *_, specs in plan for _, s in specs):
            if request.headers.get("X-Requested-With") == "fetch":
                return {"ok": False, "error": "Выберите хотя бы одну проверку и хотя бы одного героя или НПС."}, 400
            flash("Выберите хотя бы одну проверку и хотя бы одного героя или НПС.", "error")
            return redirect(url_for("gm_rolls", cid=cid))
        note = " ".join(f.get("note", "").split())[:240]
        who = [ch["name"] for ch in chosen] + [n["name"] for n in chosen_npcs]
        vs = roll_vs_from_form(cid, f)      # «Скрытность отряда против…» (1.38): к Скрытности или к единственной проверке
        for kind_, ref_, label, dc, specs in plan:
            vs_here = vs if vs and ((kind_, ref_) == ("skill", "stealth") or len(plan) == 1) else []
            rid = db.execute("INSERT INTO roll_requests (campaign_id, label, adv, dc, note, created_at, grp, meta) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                             (cid, label, adv, dc, note, now(), 1 if f.get("group") else 0,
                              json.dumps({**({"vs": vs_here} if vs_here else {}), **({"hide": 1} if f.get("hide") else {})}, ensure_ascii=False))).lastrowid
            db.executemany("INSERT INTO roll_request_to (request_id, character_id, bonus) VALUES (?, ?, ?)",
                           [(rid, ch["id"], s[1]) for ch, s in specs])
            db.executemany("INSERT INTO roll_request_npc (request_id, npc_id) VALUES (?, ?)", [(rid, n["id"]) for n in chosen_npcs])
            log_event(cid, f"🎲 Просьба о броске: {label}{' (Сл ' + str(dc) + ')' if dc else ''} — " + ", ".join(who),
                      kind="scene", gm_only=True)
        bump(cid)
        db.commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        flash("Просьба отправлена: " + ", ".join(who) + ".", "ok")
        return redirect(url_for("gm_rolls", cid=cid))
    active = roll_rows(cid, closed=False, limit=60)
    context = dict(c=c, heroes=heroes, npcs=npcs, choices=roll_choices(), groups=roll_groups(active), rows=roll_rows(cid, closed=True),
                   adv_names=ROLL_ADV)
    if request.args.get("part") == "live":
        return render_template("_rolls_live.html", **context)
    if request.args.get("panel") == "1":
        return render_template("_rolls_panel.html", dialog=True, **context)
    return render_template("rolls.html", **context)


@app.route("/roll/<int:rid>/npc/<int:nid>", methods=["POST"])
@admin_required
def roll_npc_answer(rid, nid):
    """Мастер вписывает итог броска НПС."""
    db = get_db()
    t = db.execute("SELECT t.*, r.label, r.dc, r.campaign_id, n.name FROM roll_request_npc t JOIN roll_requests r ON r.id = t.request_id"
                   " JOIN npcs n ON n.id = t.npc_id WHERE t.request_id = ? AND t.npc_id = ?", (rid, nid)).fetchone()
    if t is None:
        abort(404)
    v = request.form.get("total", "").strip().replace("−", "-")
    if not re.fullmatch(r"-?\d{1,3}", v):
        return {"ok": False, "error": "Впишите итог числом."}, 400
    db.execute("UPDATE roll_request_npc SET total = ?, rolled_at = ? WHERE request_id = ? AND npc_id = ?", (int(v), now(), rid, nid))
    verdict = "" if t["dc"] is None else (" — успех" if int(v) >= t["dc"] else " — провал") + f" (Сл {t['dc']})"
    log_event(t["campaign_id"], f"🎲 {t['name']} (НПС): {t['label']} — итог {int(v)}{verdict}", kind="scene", gm_only=True)
    bump(t["campaign_id"])
    db.commit()
    return {"ok": True}


ROLL_HOOKS = []          # fn(cid, meta просьбы, итог, Сл, id героя) — после ответа на «Мастер просит бросок»


@app.route("/roll/<int:rid>/<int:chid>", methods=["POST"])
@login_required
def roll_answer(rid, chid):
    """Игрок вводит выпавшее на d20 (при преимуществе или помехе — две кости)."""
    db = get_db()
    t = db.execute("SELECT t.*, r.label, r.adv, r.dc, r.closed, r.campaign_id, r.meta, ch.name AS hero, ch.owner_id FROM roll_request_to t"
                   " JOIN roll_requests r ON r.id = t.request_id JOIN characters ch ON ch.id = t.character_id"
                   " WHERE t.request_id = ? AND t.character_id = ?", (rid, chid)).fetchone()
    if t is None:
        abort(404)
    if not (is_admin() or t["owner_id"] == current_user()["id"]):
        abort(403)
    if t["closed"] or t["die1"] is not None:
        return {"ok": False, "error": "Эта просьба уже закрыта."}, 409
    def die(name):
        v = request.form.get(name, "").strip()
        return int(v) if v.isdigit() and 1 <= int(v) <= 20 else None
    meta = json.loads(t["meta"] or "{}") if t["meta"] else {}
    mine = roll_mode_for(t["adv"], meta, chid)
    mode = mine if meta.get("hide") else request.form.get("mode", mine)
    mode = mode if mode in ("adv", "dis") else ""       # игрок сам выбирает режим: просьба задаёт лишь начальный
    d1, d2 = die("die1"), die("die2") if mode else None
    if d1 is None or (mode and d2 is None):
        return {"ok": False, "error": "Впишите число от 1 до 20" + (" для обеих костей." if mode else ".")}, 400
    eff = d1 if not mode else max(d1, d2) if mode == "adv" else min(d1, d2)
    extra = max(-20, min(40, request.form.get("extra", type=int) or 0))      # чужие кубики: «к8 Вдохновения» и т. п.
    db.execute("UPDATE roll_request_to SET die1 = ?, die2 = ?, rolled = ?, mode = ?, rolled_at = ?, bonus = bonus + ? WHERE request_id = ? AND character_id = ?",
               (d1, d2, eff, mode, now(), extra, rid, chid))
    total = eff + t["bonus"] + extra
    verdict = "" if t["dc"] is None else (" — успех" if total >= t["dc"] else " — провал") + f" (Сл {t['dc']})"
    dice = f"{d1}" if d2 is None else f"{d1} и {d2}, учтено {eff}"
    how = f" ({ROLL_ADV[mode]})" if mode else ""
    log_event(t["campaign_id"], f"🎲 {t['hero']}: {t['label']}{how} — {dice} {dnd_data.fmt_mod(t['bonus'])}"
              + (f" {dnd_data.fmt_mod(extra)} (добавки)" if extra else "") + f" = {total}{verdict}",
              kind="scene", gm_only=True)
    for hook in ROLL_HOOKS:          # последствия броска: истощение после лишнего рывка в погоне (turntables/party_chase.py)
        hook(t["campaign_id"], meta, total, t["dc"], chid)
    bump(t["campaign_id"])
    db.commit()
    return {"ok": True}


@app.route("/roll/<int:rid>/close", methods=["POST"])
@admin_required
def roll_close(rid):
    r = get_db().execute("SELECT * FROM roll_requests WHERE id = ?", (rid,)).fetchone()
    if r is None:
        abort(404)
    get_db().execute("UPDATE roll_requests SET closed = 1 WHERE id = ?", (rid,))
    bump(r["campaign_id"])
    get_db().commit()
    flash("Просьба завершена: окно у ещё не ответивших исчезло.", "ok")
    return redirect(url_for("gm_rolls", cid=r["campaign_id"]))


@app.route("/roll/<int:rid>/delete", methods=["POST"])
@admin_required
def roll_delete(rid):
    r = get_db().execute("SELECT * FROM roll_requests WHERE id = ?", (rid,)).fetchone()
    if r is None:
        abort(404)
    get_db().execute("DELETE FROM roll_requests WHERE id = ?", (rid,))
    bump(r["campaign_id"])
    get_db().commit()
    return redirect(url_for("gm_rolls", cid=r["campaign_id"]))


# --------------------------------------------------------------------------
# Тайные послания Мастера: разным игрокам — разный текст. Видит только адресат (и Мастер в архиве).
# --------------------------------------------------------------------------
# (код, название, что будет у игрока — подсказка на карточке вида, значок)
MESSAGE_STYLES = [("letter", "Письмо", "ляжет в инвентарь", "u-mail"), ("whisper", "Шёпот", "тихо, курсивом", "u-chat"),
                  ("vision", "Видение или сон", "в дымке", "u-eye"), ("voice", "Голос в голове", "без источника", "u-magic"),
                  ("note", "Записка под дверью", "тоже ляжет в инвентарь", "u-scroll")]
MESSAGE_STYLE_IDS = {s[0] for s in MESSAGE_STYLES}
MESSAGE_GROUPS = 8          # групп получателей в одной отправке


def message_rows(cid):
    """Архив посланий кампании для Мастера: новые сверху, с получателями и отметками."""
    db = get_db()
    players = {p["id"]: p for p in campaign_players(cid)}
    names = {r["id"]: r["username"] for r in db.execute("SELECT id, username FROM users")}
    out = []
    for m in db.execute("SELECT * FROM gm_messages WHERE campaign_id = ? ORDER BY id DESC", (cid,)):
        to = []
        for r in db.execute("SELECT * FROM gm_message_to WHERE message_id = ? ORDER BY user_id", (m["id"],)):
            p = players.get(r["user_id"])
            to.append({"uid": r["user_id"], "who": " / ".join(p["chars"]) if p and p["chars"] else names.get(r["user_id"], "?"),
                       "user": names.get(r["user_id"], "?"), "delivered": r["delivered_at"], "read": r["read_at"]})
        out.append({**dict(m), "to": to, "style_name": dict((s[0], s[1]) for s in MESSAGE_STYLES).get(m["style"], "")})
    return out


def message_view(m, to=None):
    """Послание для окна у игрока (и для списка «Послания»)."""
    return {"key": f"msg-{m['id']}", "id": m["id"], "cid": m["campaign_id"], "body": m["body"], "style": m["style"],
            "sign": m["sign"], "vanish": m["vanish"], "typewriter": bool(m["typewriter"]), "sound": bool(m["sound"]),
            "at": m["created_at"], "read_at": (to or {}).get("read_at", "") if to else "",
            "read_url": url_for("message_read", mid=m["id"])}


def live_message(uid, cids):
    """Первое непрочитанное послание игроку; отмечает «доставлено», когда окно впервые уходит на устройство."""
    if not cids:
        return None
    db = get_db()
    row = db.execute("SELECT m.*, t.delivered_at FROM gm_messages m JOIN gm_message_to t ON t.message_id = m.id"
                     f" WHERE t.user_id = ? AND t.read_at = '' AND m.campaign_id IN ({','.join('?' * len(cids))})"
                     " ORDER BY m.id LIMIT 1", (uid, *cids)).fetchone()
    if row is None:
        return None
    if not row["delivered_at"]:
        db.execute("UPDATE gm_message_to SET delivered_at = ? WHERE message_id = ? AND user_id = ?", (now(), row["id"], uid))
        bump(row["campaign_id"])
        db.commit()
    return message_view(row)


@app.route("/campaign/<int:cid>/messages", methods=["GET", "POST"])
@admin_required
def gm_messages(cid):
    """Мастер: составить послание (несколько групп — разный текст) и архив отправленного."""
    c = get_campaign(cid)
    players = campaign_players(cid)
    pids = {p["id"] for p in players}
    db = get_db()
    if request.method == "POST":
        f = request.form
        style = f.get("style") if f.get("style") in MESSAGE_STYLE_IDS else "letter"
        sign = {"gm": "Мастер", "none": ""}.get(f.get("sign_mode"), " ".join(f.get("sign", "").split())[:100])
        own = faction_sign(cid, f)               # от лица фракции: turntables/faction_letters.py
        sign = sign if own is None else own
        try:
            vanish = max(3, min(600, int(f.get("vanish_sec") or 20))) if f.get("vanish") else 0
        except ValueError:
            vanish = 20
        groups, bad = [], False
        for i in range(MESSAGE_GROUPS):
            to = [int(x) for x in f.getlist(f"to_{i}") if x.isdigit() and int(x) in pids]
            body = f.get(f"body_{i}", "").strip()[:5000]
            if to and body:
                groups.append((sorted(set(to)), body))
            elif to or body:
                flash(f"Группа {i + 1}: {'напишите текст' if to else 'отметьте, кому'}.", "error")
                bad = True
        if bad:
            flash("Ничего не отправлено. Исправьте группы и отправьте снова.", "error")
            return redirect(safe_next(f.get("next")) if f.get("next") else url_for("gm_messages", cid=cid))
        if not groups:
            flash("Отметьте получателей и напишите текст хотя бы в одной группе.", "error")
            return redirect(url_for("gm_messages", cid=cid))
        batch, ts, whos = secrets.token_hex(4), now(), []
        byid = {p["id"]: p for p in players}
        for to, body in groups:
            mid = db.execute("INSERT INTO gm_messages (campaign_id, batch, body, style, sign, vanish, typewriter, sound, created_at)"
                             " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                             (cid, batch, body, style, sign, vanish, int(bool(f.get("typewriter"))), int(bool(f.get("sound"))), ts)).lastrowid
            db.executemany("INSERT INTO gm_message_to (message_id, user_id) VALUES (?, ?)", [(mid, u) for u in to])
            whos.append(", ".join(" / ".join(byid[u]["chars"]) or byid[u]["username"] for u in to))
            faction_seal(cid, mid, f, whos[-1])
        log_event(cid, "✉ Тайное послание — " + "; ".join(whos), kind="scene", gm_only=True)
        db.commit()
        flash("Послание отправлено: " + "; ".join(whos) + ".", "ok")
        return redirect(safe_next(f.get("next")) if f.get("next") else url_for("gm_messages", cid=cid))
    npcs = [r["name"] for r in db.execute("SELECT name FROM npcs WHERE campaign_id = ? ORDER BY name COLLATE NOCASE", (cid,))]
    return render_template("messages.html", c=c, players=players, styles=MESSAGE_STYLES, rows=message_rows(cid),
                           npc_names=npcs, groups=MESSAGE_GROUPS)


@app.route("/message/<int:mid>/delete", methods=["POST"])
@admin_required
def message_delete(mid):
    m = get_db().execute("SELECT * FROM gm_messages WHERE id = ?", (mid,)).fetchone()
    if m is None:
        abort(404)
    get_db().execute("DELETE FROM gm_messages WHERE id = ?", (mid,))
    bump(m["campaign_id"])
    get_db().commit()
    flash("Послание удалено, у игроков его больше нет.", "ok")
    return redirect(url_for("gm_messages", cid=m["campaign_id"]))


KEPT_STYLES = {"letter": "Письмо", "note": "Записка"}      # их можно положить в карман; шёпот, видение и голос — нет


def keep_message_item(mid, uid):
    """Прочитанное письмо или записку получатель оставляет у себя: предмет в инвентаре его героя с текстом послания.
    Исчезающее послание не сохраняется — оно для того и исчезает."""
    db = get_db()
    m = db.execute("SELECT * FROM gm_messages WHERE id = ?", (mid,)).fetchone()
    if m is None or m["style"] not in KEPT_STYLES or m["vanish"]:
        return None
    ch = db.execute("SELECT id FROM characters WHERE campaign_id = ? AND owner_id = ? AND status != 'dead'"          # сначала — тот, кто сейчас в отряде и согласован, а не черновик
                    " ORDER BY status = 'alive' DESC, approval = 'approved' DESC, id LIMIT 1", (m["campaign_id"], uid)).fetchone()
    if ch is None:
        return None
    name = KEPT_STYLES[m["style"]] + (f": {m['sign'].lstrip('— ').strip()}" if m["sign"] and m["sign"] != "Мастер" else "")
    data = {"notes": m["body"], "message_id": m["id"]}
    sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
    return db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'other', 1, 0, ?, ?, ?)",
                      (ch["id"], name[:100], json.dumps(data, ensure_ascii=False), sort, now())).lastrowid


@app.route("/message/<int:mid>/read", methods=["POST"])
@login_required
def message_read(mid):
    """Игрок прочитал послание (или у исчезающего вышло время)."""
    db = get_db()
    uid = current_user()["id"]
    m = db.execute("SELECT m.campaign_id FROM gm_messages m JOIN gm_message_to t ON t.message_id = m.id"
                   " WHERE m.id = ? AND t.user_id = ?", (mid, uid)).fetchone()
    if m is None:
        abort(403)
    ts = now()
    first = db.execute("UPDATE gm_message_to SET read_at = ?, delivered_at = CASE WHEN delivered_at = '' THEN ? ELSE delivered_at END"
                       " WHERE message_id = ? AND user_id = ? AND read_at = ''", (ts, ts, mid, uid)).rowcount
    if first:
        keep_message_item(mid, uid)
    bump(m["campaign_id"])
    db.commit()
    return {"ok": True}


@app.route("/messages")
@login_required
def my_messages():
    """Игрок: полученные послания, которые не исчезают после прочтения."""
    if is_admin():
        cid = request.args.get("cid", type=int)
        c = next((x for x in all_campaigns() if x["id"] == cid), None) or preferred_campaign()
        return redirect(url_for("gm_messages", cid=c["id"])) if c else redirect(url_for("index"))
    db = get_db()
    uid = current_user()["id"]
    rows = []
    for m in db.execute("SELECT m.*, t.read_at FROM gm_messages m JOIN gm_message_to t ON t.message_id = m.id"
                        " WHERE t.user_id = ? AND (m.vanish = 0 OR t.read_at = '') ORDER BY m.id DESC", (uid,)):
        c = db.execute("SELECT * FROM campaigns WHERE id = ?", (m["campaign_id"],)).fetchone()
        if c is None or not sandbox_visible(c):
            continue
        rows.append({**message_view(m, {"read_at": m["read_at"]}), "campaign": campaign_title(c)})
    return render_template("my_messages.html", rows=rows, styles=dict((s[0], s[1]) for s in MESSAGE_STYLES))


# --------------------------------------------------------------------------
# Журнал отряда: задания, вопросы и зацепки. Пишут и правят все — всегда, не только в сессию.
# Удаление записи игроком ждёт подтверждения Мастера. Все изменения видны в ленте «Что менялось».
# --------------------------------------------------------------------------
JOURNAL_KINDS = [("quest", "Задание", "u-flag"), ("question", "Вопрос", "u-question"), ("lead", "Зацепка", "u-compass"),
                 ("goal", "Цель отряда", "u-pin")]
JOURNAL_STATUSES = [("open", "Открыто"), ("done", "Выполнено"), ("failed", "Провалено"), ("dropped", "Отложено")]
JOURNAL_NOTE_KINDS = [("note", "Заметка", "u-quill"), ("idea", "Идея", "u-idea"), ("theory", "Теория", "u-theory"),
                      ("proposal", "Предложение", "u-compass"), ("answer", "Ответ", "u-flag")]
JK = {k: (n, i) for k, n, i in JOURNAL_KINDS}
JNK = {k: (n, i) for k, n, i in JOURNAL_NOTE_KINDS}
JS = dict(JOURNAL_STATUSES)


def can_see_campaign(cid):
    """Мастер, участник кампании или владелец героя в ней."""
    if is_admin():
        return True
    uid = current_user()["id"]
    return cid in member_campaign_ids(uid) or bool(get_db().execute(
        "SELECT 1 FROM characters WHERE campaign_id = ? AND owner_id = ?", (cid, uid)).fetchone())


def campaign_open(cid):
    """Можно ли этому человеку открыть страницы кампании: «Отряд», бой, карту, поля, НПС. Постороннему аккаунту — нет.
    Телевизор и «Глазами игрока» приходят только за тем, что показывает пульт: их адреса ограждены отдельно (spectator_fence, tv_allowed)."""
    return bool(g.get("tv_view")) or is_spectator() or can_see_campaign(cid)


def my_campaign(cid):
    """Кампания cid — или 403 тому, кто в ней не состоит."""
    c = get_campaign(cid)
    if not campaign_open(cid):
        abort(403)
    return c


def author_name(cid, uid=None):
    """Как подписать запись: Мастер — «Мастер», игрок — его герои в этой кампании (или ник)."""
    u = current_user() if uid is None else get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if u is None:
        return "?"
    if u["is_admin"]:
        return "Мастер"
    # тайный герой (загадка) автора не называет: подпись хранится и видна всем — тогда остаётся ник
    names = [r[0] for r in get_db().execute("SELECT name FROM characters WHERE campaign_id = ? AND owner_id = ?"
                                            " AND status != 'dead' AND veiled = 0 AND joined = 1 ORDER BY id", (cid, u["id"]))]
    return " / ".join(names) or u["username"]


def journal_event(cid, text, thread_id=None, private_to=None):
    """Строка ленты «Что менялось». private_to — видят только этот игрок и Мастер (тайная заметка)."""
    get_db().execute("INSERT INTO journal_events (campaign_id, thread_id, user_id, as_name, text, created_at, private_to)"
                     " VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (cid, thread_id, current_user()["id"], author_name(cid), text[:300], now(), private_to))
    bump(cid)


def can_see_jnote(n):
    """Тайную заметку журнала видят только её автор и Мастер."""
    return not n["private"] or is_admin() or n["author_id"] == current_user()["id"]


def notify_admins(text, url, cid=None):
    if cid and get_db().execute("SELECT sandbox_user FROM campaigns WHERE id = ?", (cid,)).fetchone()[0]:
        return          # в учебной кампании Мастера не беспокоим
    for a in get_db().execute("SELECT id FROM users WHERE is_admin = 1"):
        get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)", (a["id"], text[:400], url, now()))


def notify_campaign(cid, text, url):
    """Всплывающее уведомление всем участникам кампании (и Мастеру), кроме того, кто это сделал."""
    db = get_db()
    if db.execute("SELECT sandbox_user FROM campaigns WHERE id = ?", (cid,)).fetchone()[0]:
        return          # учебная кампания — только у её хозяина
    admins = {r[0] for r in db.execute("SELECT id FROM users WHERE is_admin = 1")}
    hush = hero_named(cid, text)       # загадка: о тайном герое узнают только его владелец и Мастер
    ids = (admins | (hush - {None})) if hush else ({p["id"] for p in campaign_players(cid)} | admins)
    for u in ids - {current_user()["id"]}:
        db.execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)", (u, text[:400], url, now()))


def journal_data(cid):
    db = get_db()
    threads = []
    for t in db.execute("SELECT * FROM journal_threads WHERE campaign_id = ? ORDER BY pinned DESC,"
                        " status = 'open' DESC, updated_at DESC", (cid,)):
        notes = [dict(n, kind_name=JNK[n["kind"]][0], icon=JNK[n["kind"]][1], html=render_content(n["text"]),
                      mine=n["author_id"] == current_user()["id"])
                 for n in db.execute("SELECT * FROM journal_notes WHERE thread_id = ? ORDER BY id", (t["id"],)) if can_see_jnote(n)]
        threads.append(dict(t, kind_name=JK[t["kind"]][0], icon=JK[t["kind"]][1], status_name=JS[t["status"]],
                            html=render_content(t["body"]) if t["body"].strip() else None, notes=notes))
    return threads


@app.route("/campaign/<int:cid>/journal")
@login_required
def journal(cid):
    c = get_campaign(cid)
    if not can_see_campaign(cid):
        abort(403)
    threads = journal_data(cid)
    events = get_db().execute("SELECT * FROM journal_events WHERE campaign_id = ?"
                              + ("" if is_admin() else " AND (private_to IS NULL OR private_to = ?)")
                              + " ORDER BY id DESC LIMIT 40", (cid,) if is_admin() else (cid, current_user()["id"])).fetchall()
    # записи, сменившие статус в последние секунды: из отфильтрованного списка они уходят не сразу, а со своей печатью
    fresh = (datetime.now() - timedelta(seconds=20)).strftime("%Y-%m-%d %H:%M:%S")
    just = [e["thread_id"] for e in events if e["thread_id"] and e["created_at"] >= fresh and "» → " in e["text"]]
    return render_template("journal.html", c=c, threads=threads, events=events, just=just, kinds=JOURNAL_KINDS,
                           statuses=JOURNAL_STATUSES, note_kinds=JOURNAL_NOTE_KINDS, me=author_name(cid),
                           f_status=request.args.get("status", "open"), f_kind=request.args.get("kind", ""))


def journal_back(cid, anchor=""):
    if request.headers.get("X-Requested-With") == "fetch":
        return {"ok": True}
    return redirect((safe_next(request.form.get("next")) if request.form.get("next")
                     else url_for("journal", cid=cid, status=request.form.get("f_status") or None)) + anchor)


def get_thread(tid):
    t = get_db().execute("SELECT * FROM journal_threads WHERE id = ?", (tid,)).fetchone()
    if t is None:
        abort(404)
    if not can_see_campaign(t["campaign_id"]):
        abort(403)
    return t


@app.route("/campaign/<int:cid>/journal/new", methods=["POST"])
@login_required
def journal_new(cid):
    get_campaign(cid)
    if not can_see_campaign(cid):
        abort(403)
    f = request.form
    title = " ".join(f.get("title", "").split())[:200]
    if not title:
        flash("Напишите, что это за задание или вопрос.", "error")
        return journal_back(cid)
    kind = f.get("kind") if f.get("kind") in JK else "quest"
    db = get_db()
    tid = db.execute("INSERT INTO journal_threads (campaign_id, kind, title, body, status, author_id, as_name, created_at,"
                     " updated_by, updated_at) VALUES (?, ?, ?, ?, 'open', ?, ?, ?, ?, ?)",
                     (cid, kind, title, f.get("body", "").replace("\r\n", "\n")[:10000], current_user()["id"],
                      author_name(cid), now(), current_user()["id"], now())).lastrowid
    journal_event(cid, f"добавил {JK[kind][0].lower()} «{title}»", tid)
    notify_campaign(cid, f"🚩 Журнал отряда — {author_name(cid)}: {JK[kind][0].lower()} «{title}»", url_for("journal", cid=cid) + f"#t{tid}")
    db.commit()
    return journal_back(cid, f"#t{tid}")


@app.route("/journal/<int:tid>", methods=["POST"])
@login_required
def journal_thread(tid):
    """Правка записи: текст, статус, закрепление; удаление (игрок — запрос Мастеру)."""
    t = get_thread(tid)
    cid, f, db, admin = t["campaign_id"], request.form, get_db(), is_admin()
    action = f.get("action", "edit")
    if action == "edit":
        title = " ".join(f.get("title", "").split())[:200] or t["title"]
        kind = f.get("kind") if f.get("kind") in JK else t["kind"]
        db.execute("UPDATE journal_threads SET title = ?, kind = ?, body = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                   (title, kind, f.get("body", "").replace("\r\n", "\n")[:10000], current_user()["id"], now(), tid))
        journal_event(cid, f"изменил «{title}»", tid)
    elif action == "status" and f.get("status") in JS:
        db.execute("UPDATE journal_threads SET status = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                   (f.get("status"), current_user()["id"], now(), tid))
        journal_event(cid, f"«{t['title']}» → {JS[f.get('status')].lower()}", tid)
        if f.get("status") == "done" and t["status"] != "done":     # печать-штамп «Выполнено» у всего стола
            fx_event(cid, "journal-done", title=t["title"], kind=JK[t["kind"]][0])
        faction_quest(t, f.get("status"))           # «Кому это важно?» — Мастеру (turntables/faction_deeds.py)
    elif action == "track":
        # Закрепить у себя; у кого ничего не закреплено — закрепится само; остальным — уведомление «Закрепить и мне»
        me = current_user()["id"]
        db.execute("INSERT INTO journal_tracks (campaign_id, user_id, thread_id, created_at) VALUES (?, ?, ?, ?)"
                   " ON CONFLICT(campaign_id, user_id) DO UPDATE SET thread_id = excluded.thread_id, created_at = excluded.created_at",
                   (cid, me, tid, now()))
        others = {p["id"] for p in campaign_players(cid)} | {r[0] for r in db.execute("SELECT id FROM users WHERE is_admin = 1")}
        for u in others - {me}:
            db.execute("INSERT OR IGNORE INTO journal_tracks (campaign_id, user_id, thread_id, created_at) VALUES (?, ?, ?, ?)",
                       (cid, u, tid, now()))
        notify_campaign(cid, f"📌 {author_name(cid)} закрепил «{t['title']}»", url_for("party", cid=cid) + "#journal")
    elif action == "untrack":
        db.execute("DELETE FROM journal_tracks WHERE campaign_id = ? AND user_id = ?", (cid, current_user()["id"]))
    elif action == "pin":
        db.execute("UPDATE journal_threads SET pinned = 1 - pinned WHERE id = ?", (tid,))
        journal_event(cid, f"{'открепил' if t['pinned'] else 'закрепил'} «{t['title']}»", tid)
    elif action == "delete":
        if admin:
            db.execute("DELETE FROM journal_threads WHERE id = ?", (tid,))
            journal_event(cid, f"удалил «{t['title']}»")
        else:
            db.execute("UPDATE journal_threads SET delete_req = ? WHERE id = ?", (current_user()["id"], tid))
            journal_event(cid, f"просит удалить «{t['title']}» — ждёт Мастера", tid)
            notify_admins(f"{author_name(cid)} просит удалить из журнала «{t['title']}»", url_for("journal", cid=cid, status="all") + f"#t{tid}", cid)
    elif action in ("keep", "unrequest") and t["delete_req"] and (admin or t["delete_req"] == current_user()["id"]):
        db.execute("UPDATE journal_threads SET delete_req = NULL WHERE id = ?", (tid,))
        journal_event(cid, f"{'оставил' if action == 'keep' else 'передумал удалять'} «{t['title']}»", tid)
    db.commit()
    return journal_back(cid, "" if action in ("track", "untrack") or (action == "delete" and admin) else f"#t{tid}")


@app.route("/journal/<int:tid>/note", methods=["POST"])
@login_required
def journal_note_new(tid):
    t = get_thread(tid)
    text = request.form.get("text", "").replace("\r\n", "\n").strip()[:5000]
    if text:
        kind = request.form.get("kind") if request.form.get("kind") in JNK else "note"
        private = 0 if request.form.get("public") else 1          # по умолчанию — только автор и Мастер
        get_db().execute("INSERT INTO journal_notes (thread_id, kind, text, author_id, as_name, created_at, updated_by, updated_at, private)"
                         " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (tid, kind, text, current_user()["id"], author_name(t["campaign_id"]),
                                                                 now(), current_user()["id"], now(), private))
        if not private:
            get_db().execute("UPDATE journal_threads SET updated_at = ? WHERE id = ?", (now(), tid))
            notify_campaign(t["campaign_id"], f"🚩 {author_name(t['campaign_id'])} — {JNK[kind][0].lower()} к «{t['title']}»: {' '.join(text.split())[:60]}",
                            url_for("journal", cid=t["campaign_id"]) + f"#t{tid}")
        journal_event(t["campaign_id"], f"{JNK[kind][0].lower()}{' (тайно)' if private else ''} к «{t['title']}»: "
                      f"{' '.join(text.split())[:80]}", tid, private_to=current_user()["id"] if private else None)
        get_db().commit()
    return journal_back(t["campaign_id"], f"#t{tid}")


@app.route("/journal/note/<int:nid>", methods=["POST"])
@login_required
def journal_note(nid):
    n = get_db().execute("SELECT * FROM journal_notes WHERE id = ?", (nid,)).fetchone()
    if n is None:
        abort(404)
    t = get_thread(n["thread_id"])
    if not can_see_jnote(n):
        abort(403)
    cid, f, db, admin = t["campaign_id"], request.form, get_db(), is_admin()
    action = f.get("action", "edit")
    secret = current_user()["id"] if n["private"] else None
    if action == "visibility" and (admin or n["author_id"] == current_user()["id"]):
        db.execute("UPDATE journal_notes SET private = ? WHERE id = ?", (0 if n["private"] else 1, nid))
        journal_event(cid, f"{'открыл всем' if n['private'] else 'скрыл'} запись в «{t['title']}»", t["id"],
                      private_to=None if n["private"] else n["author_id"])
    elif action == "edit":
        text = f.get("text", "").replace("\r\n", "\n").strip()[:5000]
        kind = f.get("kind") if f.get("kind") in JNK else n["kind"]
        if text:
            db.execute("UPDATE journal_notes SET text = ?, kind = ?, updated_by = ?, updated_at = ? WHERE id = ?",
                       (text, kind, current_user()["id"], now(), nid))
            journal_event(cid, f"поправил запись ({JNK[kind][0].lower()}) в «{t['title']}»", t["id"], private_to=secret and n["author_id"])
    elif action == "delete":
        if admin:
            db.execute("DELETE FROM journal_notes WHERE id = ?", (nid,))
            journal_event(cid, f"удалил запись в «{t['title']}»", t["id"], private_to=secret and n["author_id"])
        elif n["private"]:          # свою тайную заметку автор удаляет сам — её всё равно никто, кроме Мастера, не видел
            db.execute("DELETE FROM journal_notes WHERE id = ?", (nid,))
            journal_event(cid, f"удалил свою тайную запись в «{t['title']}»", t["id"], private_to=n["author_id"])
        else:
            db.execute("UPDATE journal_notes SET delete_req = ? WHERE id = ?", (current_user()["id"], nid))
            journal_event(cid, f"просит удалить запись в «{t['title']}» — ждёт Мастера", t["id"])
            notify_admins(f"{author_name(cid)} просит удалить запись в журнале («{t['title']}»)",
                          url_for("journal", cid=cid, status="all") + f"#n{nid}", cid)
    elif action in ("keep", "unrequest") and n["delete_req"] and (admin or n["delete_req"] == current_user()["id"]):
        db.execute("UPDATE journal_notes SET delete_req = NULL WHERE id = ?", (nid,))
    db.commit()
    return journal_back(cid, f"#t{t['id']}")


def journal_summary(cid):
    """Для вкладки «Отряд»: открытые записи и сколько ждёт решения Мастера."""
    db = get_db()
    open_rows = db.execute("SELECT id, kind, title, pinned FROM journal_threads WHERE campaign_id = ? AND status = 'open'"
                           " ORDER BY pinned DESC, updated_at DESC", (cid,)).fetchall()
    pending = db.execute("SELECT (SELECT COUNT(*) FROM journal_threads WHERE campaign_id = ? AND delete_req IS NOT NULL)"
                         " + (SELECT COUNT(*) FROM journal_notes n JOIN journal_threads t ON t.id = n.thread_id"
                         " WHERE t.campaign_id = ? AND n.delete_req IS NOT NULL)", (cid, cid)).fetchone()[0]
    me = current_user()
    mine = db.execute("SELECT t.* FROM journal_tracks k JOIN journal_threads t ON t.id = k.thread_id"
                      " WHERE k.campaign_id = ? AND k.user_id = ? AND t.status = 'open'", (cid, me["id"])).fetchone() if me else None
    focus = mine or (db.execute("SELECT * FROM journal_threads WHERE campaign_id = ? AND status = 'open'"
                                " ORDER BY updated_at DESC LIMIT 1", (cid,)).fetchone() if open_rows else None)
    if focus:
        text = " ".join(re.sub(r"[#*_>`\[\]]", "", focus["body"] or "").split())
        focus = dict(focus, icon=JK[focus["kind"]][1], kind_name=JK[focus["kind"]][0],
                     excerpt=(text[:160] + "…") if len(text) > 160 else text)
    nudge = None
    if me:
        r = db.execute("SELECT k.user_id, k.created_at, t.id AS thread_id, t.title FROM journal_tracks k"
                       " JOIN journal_threads t ON t.id = k.thread_id WHERE k.campaign_id = ? AND k.user_id != ? AND t.status = 'open'"
                       " AND k.created_at >= ? ORDER BY k.created_at DESC LIMIT 1",
                       (cid, me["id"], (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S"))).fetchone()
        if r and (not mine or mine["id"] != r["thread_id"]):
            nudge = dict(r, who=author_name(cid, r["user_id"]))
    return {"open": [dict(r, icon=JK[r["kind"]][1], kind_name=JK[r["kind"]][0]) for r in open_rows], "pending": pending,
            "total": db.execute("SELECT COUNT(*) FROM journal_threads WHERE campaign_id = ?", (cid,)).fetchone()[0],
            "focus": focus, "focus_mine": bool(mine), "nudge": nudge}


# --------------------------------------------------------------------------
# Личные заметки: к НПС, статье, сессии, герою, материалу, добыче… Видят автор и Мастер.
# --------------------------------------------------------------------------
NOTE_KINDS = {"npc": "НПС", "article": "Статья вики", "session": "Сессия", "character": "Герой", "handout": "Материал",
              "loot": "Добыча", "quest": "Журнал", "campaign": "Кампания", "ref": "Справочник"}


def note_target(kind, tid):
    """(название, ссылка, кампания) цели заметки — или None, если её нет или она скрыта от пользователя."""
    db = get_db()
    if kind == "npc":
        r = db.execute("SELECT * FROM npcs WHERE id = ?", (tid,)).fetchone()
        return (npc_display(r) if not is_admin() else r["name"], url_for("npc_view", nid=tid), r["campaign_id"]) if r and (is_admin() or r["listed"]) else None
    if kind == "article":
        r = db.execute("SELECT * FROM articles a WHERE id = ?" + visible_filter(), (tid,)).fetchone()
        return (r["title"], url_for("article", title=r["title"]), None) if r else None
    if kind == "session":
        r = db.execute("SELECT * FROM sessions WHERE id = ?", (tid,)).fetchone()
        return (session_zero.session_name(r["number"]) + (f": {r['title']}" if r["title"] else ""), url_for("index"), r["campaign_id"]) if r else None
    if kind == "character":
        r = db.execute("SELECT * FROM characters WHERE id = ?", (tid,)).fetchone()
        return (r["name"], url_for("character_view", cid=tid), r["campaign_id"]) if r and hero_known(r) else None      # загадка: hero_veil.py
    if kind == "handout":
        r = db.execute("SELECT * FROM handouts WHERE id = ?", (tid,)).fetchone()
        return (r["title"], url_for("party", cid=r["campaign_id"]) + "#handouts", r["campaign_id"]) \
            if r and (is_admin() or handout_received(r, current_user()["id"])) else None
    if kind == "loot":
        r = db.execute("SELECT * FROM loot WHERE id = ?", (tid,)).fetchone()
        return (r["name"], url_for("party", cid=r["campaign_id"]) + "#loot", r["campaign_id"]) if r else None
    if kind == "quest":
        r = db.execute("SELECT * FROM journal_threads WHERE id = ?", (tid,)).fetchone()
        return (r["title"], url_for("journal", cid=r["campaign_id"], status="all") + f"#t{tid}", r["campaign_id"]) if r else None
    if kind == "campaign":
        r = db.execute("SELECT * FROM campaigns WHERE id = ?", (tid,)).fetchone()
        return (campaign_title(r), url_for("index"), r["id"]) if r else None
    if kind == "ref":                  # карточка справочника или бестиария: turntables/ref_marks.py
        return ref_note_target(tid)
    return None


def my_note(kind, tid):
    """Для шаблона: свой текст заметки и (Мастеру) заметки игроков к этому же."""
    if not current_user() or kind not in NOTE_KINDS:
        return {"text": "", "others": []}
    db = get_db()
    me = db.execute("SELECT text FROM notes WHERE user_id = ? AND target_kind = ? AND target_id = ?",
                    (current_user()["id"], kind, tid)).fetchone()
    others = db.execute("SELECT n.text, n.updated_at, u.username FROM notes n JOIN users u ON u.id = n.user_id"
                        " WHERE n.target_kind = ? AND n.target_id = ? AND n.user_id != ? AND n.text != ''"
                        " ORDER BY u.username", (kind, tid, current_user()["id"])).fetchall() if is_admin() else []
    return {"text": me["text"] if me else "", "others": others}


app.jinja_env.globals["my_note"] = my_note


@app.route("/notes/save", methods=["POST"])
@login_required
def note_save():
    kind, tid = request.form.get("kind"), request.form.get("id", "")
    if kind not in NOTE_KINDS or not tid.isdigit():
        abort(400)
    target = note_target(kind, int(tid))
    if target is None or (target[2] is not None and not can_see_campaign(target[2])):
        abort(403)
    text = request.form.get("text", "").replace("\r\n", "\n")[:10000]
    get_db().execute("INSERT INTO notes (user_id, target_kind, target_id, text, updated_at) VALUES (?, ?, ?, ?, ?)"
                     " ON CONFLICT(user_id, target_kind, target_id) DO UPDATE SET text = excluded.text,"
                     " updated_at = excluded.updated_at", (current_user()["id"], kind, int(tid), text, now()))
    get_db().commit()
    return {"ok": True, "saved": now()[11:16]}


@app.route("/notes")
@login_required
def notes_page():
    """Мои заметки (Мастеру — заметки всех игроков, с фильтром по игроку)."""
    db = get_db()
    admin = is_admin()
    who = request.args.get("user", type=int)
    sql = "SELECT n.*, u.username FROM notes n JOIN users u ON u.id = n.user_id WHERE n.text != ''"
    args = []
    if not admin:
        sql += " AND n.user_id = ?"
        args.append(current_user()["id"])
    elif who:
        sql += " AND n.user_id = ?"
        args.append(who)
    groups = {}
    for n in db.execute(sql + " ORDER BY n.updated_at DESC", args):
        t = note_target(n["target_kind"], n["target_id"])
        if t is None:
            continue
        groups.setdefault(NOTE_KINDS[n["target_kind"]], []).append(dict(n, title=t[0], url=t[1]))
    users = db.execute("SELECT DISTINCT u.id, u.username FROM notes n JOIN users u ON u.id = n.user_id"
                       " WHERE n.text != '' ORDER BY u.username COLLATE NOCASE").fetchall() if admin else []
    return render_template("notes.html", groups=groups, users=users, who=who)


# --------------------------------------------------------------------------
# Общая добыча отряда: предметы и деньги. Мастер добавляет и раздаёт; игроки забирают сами,
# если им разрешено вносить данные. Деньги делятся поровну, остаток — разменивается или остаётся в добыче.
# --------------------------------------------------------------------------
COIN_VALUE = {"pp": 1000, "gp": 100, "ep": 50, "sp": 10, "cp": 1}
COIN_CHANGE = {"pp": ("gp", 10), "gp": ("sp", 10), "ep": ("sp", 5), "sp": ("cp", 10)}   # размен остатка


def split_coins(pool, n, exchange=False):
    """Делит деньги добычи на n героев. Возвращает (доли — список по героям, остаток в добыче, способ).

    Без размена (exchange=False) делятся только те монеты, что есть: если их можно разложить так, чтобы всем
    досталось поровну по стоимости (пусть и разными монетами), — способ "value"; иначе каждому одинаково
    монет каждого вида, сколько делится, — способ "same". Что не делится — остаётся в добыче.
    С разменом (exchange=True — есть торговец или меняла) остаток каждого вида разменивается мелкими монетами."""
    have = {k: max(0, int(pool.get(k, 0) or 0)) for k, _ in COINS}
    order = [k for k, _ in COINS]          # от крупных к мелким
    same, rest = {}, dict(have)
    for k in order:
        same[k], rest[k] = divmod(rest[k], n)
        if exchange and rest[k] and k in COIN_CHANGE:
            to, factor = COIN_CHANGE[k]
            rest[to] += rest[k] * factor
            rest[k] = 0
    if exchange:
        return [dict(same) for _ in range(n)], rest, "exchange"
    value_same = sum(same[k] * COIN_VALUE[k] for k in order)
    total = sum(have[k] * COIN_VALUE[k] for k in order)
    # больше, чем по одинаковым монетам, можно дать не больше чем на сумму номиналов — перебор короткий
    for v in range(total // n, value_same, -1):
        left, shares = dict(have), []
        for _ in range(n):
            need, share = v, {k: 0 for k in order}
            for k in order:
                take = min(left[k], need // COIN_VALUE[k])
                share[k], left[k], need = take, left[k] - take, need - take * COIN_VALUE[k]
            if need:
                break
            shares.append(share)
        else:
            return shares, left, "value"
    return [dict(same) for _ in range(n)], rest, "same"


def coins_value_text(v):
    """Стоимость в медяках — по-людски: 2 зм 5 см."""
    gp, v = divmod(v, 100)
    sp, cp = divmod(v, 10)
    return coins_text({"gp": gp, "sp": sp, "cp": cp})


def split_plan(cid, ids, exchange):
    """Что получит каждый при «Разделить поровну» — для предпросмотра и для самого дележа."""
    chars = {ch["id"]: ch for ch in load_characters("c.campaign_id = ?", (cid,))}
    to = [chars[i] for i in ids if i in chars]
    pool = loot_coins(cid)
    if not to or not any(pool.values()):
        return None
    shares, rest, way = split_coins(pool, len(to), exchange)
    value = sum(shares[0][k] * COIN_VALUE[k] for k, _ in COINS)
    return {"to": to, "pool": pool, "shares": shares, "rest": rest, "way": way, "value": value}


def split_text(p):
    if p["way"] == "value" and len({coins_text(s) for s in p["shares"]}) > 1:
        return (f"поровну по {coins_value_text(p['value'])} — "
                + ", ".join(f"{ch['name']} {coins_text(s)}" for ch, s in zip(p["to"], p["shares"])))
    return f"каждому {coins_text(p['shares'][0])}"


@app.route("/campaign/<int:cid>/loot/split")
@login_required
def loot_split_preview(cid):
    c = get_campaign(cid)
    if not can_take_loot(c) or (not is_admin() and cid not in member_campaign_ids()):
        abort(403)
    p = split_plan(cid, [int(x) for x in request.args.getlist("chid") if x.isdigit()], bool(request.args.get("exchange")))
    if p is None:
        return {"ok": False, "text": "Отметьте, между кем делить."}
    if not p["value"]:
        return {"ok": False, "text": f"Этими монетами поровну на {len(p['to'])} не поделить: " +
                ("разменяйте их у торговца или отдайте кому-то одному." if p["way"] != "exchange" else "их слишком мало.")}
    return {"ok": True, "way": p["way"], "rows": [{"name": ch["name"], "coins": coins_text(s)} for ch, s in zip(p["to"], p["shares"])],
            "value": coins_value_text(p["value"]), "rest": coins_text(p["rest"]) if any(p["rest"].values()) else ""}


def coins_text(c):
    return " ".join(f"{c[k]} {label}" for k, label in COINS if c.get(k)) or "0"


def loot_coins(cid):
    row = get_db().execute("SELECT data FROM loot_coins WHERE campaign_id = ?", (cid,)).fetchone()
    raw = json.loads(row["data"]) if row else {}
    return {k: max(0, int(raw.get(k, 0) or 0)) for k, _ in COINS}


def loot_raw(cid):
    """Всё, что хранится при деньгах добычи: монеты и счёт «кто сколько получил» (got — в медных)."""
    row = get_db().execute("SELECT data FROM loot_coins WHERE campaign_id = ?", (cid,)).fetchone()
    return json.loads(row["data"]) if row else {}


def save_loot_coins(cid, coins, got=None):
    raw = loot_raw(cid)
    raw.update({k: coins.get(k, 0) for k, _ in COINS})
    if got is not None:
        raw["got"] = got
    get_db().execute("INSERT INTO loot_coins (campaign_id, data) VALUES (?, ?) ON CONFLICT(campaign_id)"
                     " DO UPDATE SET data = excluded.data", (cid, json.dumps(raw)))


def coins_cp(c):
    return sum(int(c.get(k, 0) or 0) * COIN_VALUE[k] for k, _ in COINS)


def loot_got(cid):
    return {int(k): int(v) for k, v in (loot_raw(cid).get("got") or {}).items()}


def loot_got_add(cid, chid, cp):
    if cp:
        got = loot_got(cid)
        got[chid] = got.get(chid, 0) + cp
        save_loot_coins(cid, loot_coins(cid), {str(k): v for k, v in got.items()})


def can_take_loot(c):
    return is_admin() or players_can_act(c)


def loot_items(cid):
    out = []
    for r in get_db().execute("SELECT * FROM loot WHERE campaign_id = ? ORDER BY id", (cid,)):
        it = dict(r)
        it["data"] = json.loads(r["data"] or "{}")
        if not is_admin():
            it["data"] = item_public_data(it["data"])
        it["summary"] = inventory.summary(it)
        it["kind_name"] = inventory.KIND_NAMES.get(r["kind"], "")
        out.append(it)
    return out


def loot_back(cid):
    back = request.form.get("back") or ""        # «Выдать герою» из карточки справочника — обратно к карточке
    if back.startswith("/ref/magic/"):
        return redirect(back)
    return redirect(url_for("party", cid=cid) + "#loot")


def deal_pool(cid):
    return {"items": [{k: r[k] for k in ("id", "name", "qty")} for r in
                      get_db().execute("SELECT id, name, qty FROM loot WHERE campaign_id = ? ORDER BY id", (cid,))],
            "coins": loot_coins(cid)}


def deal_open(cid):
    """Начать ведомость или сбросить её после изменения общего сундука."""
    db = get_db()
    row = db.execute("SELECT revision, data FROM loot_deals WHERE campaign_id = ?", (cid,)).fetchone()
    chars = [ch["id"] for ch in load_characters("c.campaign_id = ?", (cid,), everyone=True)
             if ch["status"] == "alive" and ch["owner_id"]]
    pool = deal_pool(cid)
    data = {"id": secrets.token_hex(16), "pool": pool, "coin_pool": dict(pool["coins"]), "exchanged": False,
            "participants": [], "declined": [], "items": {}, "coins": {}, "agreed": []}
    if row:
        previous = json.loads(row["data"])
        data.update(id=previous["id"], participants=[x for x in previous["participants"] if x in chars],
                    declined=previous.get("declined", []))
    db.execute("INSERT INTO loot_deals (campaign_id, revision, data) VALUES (?, ?, ?) "
               "ON CONFLICT(campaign_id) DO UPDATE SET revision=excluded.revision, data=excluded.data",
               (cid, (row["revision"] + 1) if row else 1, json.dumps(data, ensure_ascii=False)))
    bump(cid)


def deal_payload(cid):
    row = get_db().execute("SELECT * FROM loot_deals WHERE campaign_id = ?", (cid,)).fetchone()
    if not row:
        return None
    data = json.loads(row["data"])
    chars = [ch for ch in load_characters("c.campaign_id = ?", (cid,), everyone=True) if ch["status"] == "alive" and ch["owner_id"]]
    pics = {r["id"]: item_pic(json.loads(r["data"] or "{}")) for r in get_db().execute("SELECT id, data FROM loot WHERE campaign_id = ?", (cid,))}
    return {"cid": cid, "revision": row["revision"], "pics": {k: v for k, v in pics.items() if v}, "data": data,     # тайный герой в ведомости есть, но без имени
            "chars": [{"id": ch["id"], "name": hero_veil.NAME if ch["unknown"] else ch["name"], "mine": ch["owner_id"] == current_user()["id"]}
                      for ch in chars], "admin": is_admin(), "coins": COINS}


@app.route("/campaign/<int:cid>/loot/deal", methods=["POST"])
@login_required
def loot_deal_action(cid):
    c, db = get_campaign(cid), get_db()
    if not can_take_loot(c) or (not is_admin() and cid not in member_campaign_ids()):
        abort(403)
    try:
        payload = json.loads(request.form.get("payload", "{}"))
    except ValueError:
        abort(400)
    if not isinstance(payload, dict):
        abort(400)
    db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT * FROM loot_deals WHERE campaign_id = ?", (cid,)).fetchone()
    if payload.get("action") == "start":
        if row:
            return {"ok": False, "error": "Раздел добычи уже идёт."}, 409
        pool = deal_pool(cid)
        if not pool["items"] and not any(pool["coins"].values()):
            return {"ok": False, "error": "Сундук пока пуст."}, 400
        mine = [ch["id"] for ch in load_characters("c.campaign_id = ?", (cid,))
                if ch["status"] == "alive" and ch["owner_id"] == current_user()["id"]]
        if not mine and not is_admin():
            abort(403)
        deal_open(cid)
        data = json.loads(db.execute("SELECT data FROM loot_deals WHERE campaign_id=?", (cid,)).fetchone()["data"])
        data["participants"] = mine
        db.execute("UPDATE loot_deals SET data=? WHERE campaign_id=?", (json.dumps(data, ensure_ascii=False), cid))
        db.commit()
        return {"ok": True, "complete": False}
    if not row:
        return {"ok": False, "error": "Делёж уже завершён."}, 409
    data = json.loads(row["data"])
    if data["pool"] != deal_pool(cid):
        deal_open(cid)
        db.commit()
        return {"ok": False, "error": "Сундук изменился: ведомость и согласия обновлены."}, 409
    if payload.get("revision") != row["revision"] or payload.get("deal_id") != data.get("id"):
        return {"ok": False, "error": "Ведомость изменилась, проверьте новую версию."}, 409
    chars = {ch["id"]: ch for ch in load_characters("c.campaign_id = ?", (cid,), everyone=True)
             if ch["status"] == "alive" and ch["owner_id"]}
    action = payload.get("action")
    if action in ("edit", "equal") and not is_admin() and not any(
            chars[ch]["owner_id"] == current_user()["id"] for ch in data["participants"] if ch in chars):
        abort(403)
    if action in ("join", "decline"):
        mine = {ch for ch in chars if chars[ch]["owner_id"] == current_user()["id"]}
        if not mine:
            abort(403)
        participants = set(data["participants"])
        declined = set(data.get("declined", []))
        if action == "join":
            participants.update(mine)
            declined.difference_update(mine)
        else:
            participants.difference_update(mine)
            declined.update(mine)
        data.update(participants=sorted(participants), declined=sorted(declined), agreed=[])
        for chid in mine:
            data["coins"].pop(str(chid), None)
            for allocations in data["items"].values():
                allocations.pop(str(chid), None)
    elif action == "edit":
        try:
            participants = sorted(data["participants"])
            if sorted(set(int(x) for x in payload["participants"])) != participants:
                raise ValueError()
            if not participants or any(x not in chars for x in participants):
                raise ValueError()
            items, coins = {}, {}
            for it in data["pool"]["items"]:
                allocations = payload.get("items", {}).get(str(it["id"]), {})
                values = {str(ch): int(allocations.get(str(ch), 0)) for ch in participants}
                if any(v < 0 for v in values.values()) or sum(values.values()) > it["qty"]:
                    raise ValueError()
                items[str(it["id"])] = values
            for ch in participants:
                values = payload.get("coins", {}).get(str(ch), {})
                coins[str(ch)] = {k: int(values.get(k, 0)) for k, _ in COINS}
                if any(v < 0 for v in coins[str(ch)].values()):
                    raise ValueError()
            if any(sum(coins[str(ch)][k] for ch in participants) > data["coin_pool"][k] for k, _ in COINS):
                raise ValueError()
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
            return {"ok": False, "error": "Проверьте участников и количества: нельзя распределить больше, чем есть в сундуке."}, 400
        proposal = {"participants": participants, "items": items, "coins": coins}
        if any(data.get(k) != v for k, v in proposal.items()):
            data.update(proposal, agreed=[])
    elif action == "equal":
        participants = data["participants"]
        if not participants or any(ch not in chars for ch in participants):
            return {"ok": False, "error": "Выберите участников."}, 400
        exchange = bool(payload.get("exchange"))
        shares, rest, _ = split_coins(data["coin_pool"], len(participants), exchange)
        data["coin_pool"] = {k: rest[k] + sum(share[k] for share in shares) for k, _ in COINS}
        data["exchanged"] = data["exchanged"] or exchange
        data["coins"] = {str(ch): share for ch, share in zip(participants, shares)}
        data["agreed"] = []
    elif action == "agree":
        try:
            chid = int(payload.get("character"))
        except (ValueError, TypeError):
            abort(400)
        if chid not in data["participants"] or chid not in chars or chars[chid]["owner_id"] != current_user()["id"]:
            abort(403)
        if chid not in data["agreed"]:
            data["agreed"].append(chid)
    elif action == "force" and is_admin():
        pass
    else:
        abort(403)
    complete = action == "force" or (action == "agree" and data["participants"] and
                                      set(data["participants"]) == set(data["agreed"]))
    if complete:
        if any(ch not in chars for ch in data["participants"]):
            return {"ok": False, "error": "Состав героев изменился; обновите предложение."}, 409
        snap, lines, heroes = Snapshot(), [], []     # heroes — кто что получил: для сцены дележа (static/fx-deal.js)
        snap._add(f"lootc:{cid}", loot_raw(cid))
        pool, got_cp = dict(data["coin_pool"]), {}
        for ch_id in data["participants"]:
            ch = chars[ch_id]
            share = data["coins"].get(str(ch_id), {})
            got = {"n": ch["name"], "img": url_for("portrait_file", name=ch["portrait"]) if ch["portrait"] else "", "coins": "", "items": [],
                   "o": ch["owner_id"]}          # владелец: игроку /live отдаёт его долю отдельно (fx_rows, mine), сам номер не уходит
            heroes.append(got)
            if any(share.values()):
                snap.char(ch_id)
                state = load_char_state(ch_id)
                state["coins"] = {k: state["coins"].get(k, 0) + share.get(k, 0) for k, _ in COINS}
                save_char_state(ch_id, state)
                for k, _ in COINS:
                    pool[k] -= share.get(k, 0)
                got_cp[ch_id] = coins_cp(share)
                lines.append(f"{ch['name']}: {coins_text(share)}")
                got["coins"] = coins_text(share)
            for lid, allocations in data["items"].items():
                qty = allocations.get(str(ch_id), 0)
                if not qty:
                    continue
                item = db.execute("SELECT * FROM loot WHERE id=? AND campaign_id=?", (int(lid), cid)).fetchone()
                if not item or item["qty"] < qty:
                    raise ValueError("Добыча изменилась")
                snap.row("loot", item["id"])
                item_data = json.loads(item["data"] or "{}")
                if item_data.get("srd") in inventory.WEAPONS:
                    item_data["proficient"] = inventory.proficient_with(item_data["srd"], ch["calc"])
                sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind='pc' AND owner_id=?", (ch_id,)).fetchone()[0] or 0) + 1
                iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                                 (ch_id, item["name"], item["kind"], qty, item["weight"], json.dumps(item_data, ensure_ascii=False), sort, now())).lastrowid
                snap._add(f"item:{iid}", None)
                if item["qty"] == qty:
                    db.execute("DELETE FROM loot WHERE id=?", (item["id"],))
                else:
                    db.execute("UPDATE loot SET qty=qty-? WHERE id=?", (qty, item["id"]))
                lines.append(f"{ch['name']}: «{item['name']}» ×{qty}")
                got["items"].append({"n": item["name"], "q": qty, "r": loot_cards.rank_of(item["kind"], item_data), "p": item_pic(item_data)})      # имя в добыче — видимое
        save_loot_coins(cid, pool)
        for ch_id, cp in got_cp.items():
            loot_got_add(cid, ch_id, cp)
        db.execute("DELETE FROM loot_deals WHERE campaign_id=?", (cid,))
        log_event(cid, ["Добыча распределена" + (" принудительно Мастером" if action == "force" else "") + (" (с разменом)" if data["exchanged"] else "") + ": " + ("; ".join(lines) or "ничего не выдано")], kind="item", undo=snap.dump())
        total = {k: sum(int(data["coins"].get(str(x), {}).get(k, 0) or 0) for x in data["participants"]) for k, _ in COINS}
        fx_event(cid, "loot-distributed", sub="; ".join(lines) or "Всё осталось в общем сундуке", heroes=heroes,
                 forced=action == "force", exchanged=bool(data["exchanged"]), total_coins=coins_text(total) if any(total.values()) else "")
    else:
        db.execute("UPDATE loot_deals SET revision=revision+1, data=? WHERE campaign_id=?", (json.dumps(data, ensure_ascii=False), cid))
        bump(cid)
    db.commit()
    return {"ok": True, "complete": bool(complete)}


def loot_rows_from_form(f):
    """Строки формы «В общую добычу» / «Выдать герою» → [(name, kind, qty, weight, data)]; справочник подставляет поля сам."""
    out = []
    for r in f.getlist("row") or [""]:
        p = f"r{r}_" if r else ""
        g = lambda k, p=p: f.get(p + k)  # noqa: E731
        if not " ".join((g("name") or "").split()):
            continue
        cat = inventory.catalog_form(g("name"))
        own = MultiDict({k: g(k) or "" for k in ("name", "kind", "qty", "weight", "notes", "magic")})
        name, kind, qty, weight, data = inventory.clean_item(MultiDict(cat) if cat else own)
        if cat:     # своё количество, описание и магия поверх справочника; вес — если указан свой
            qty = inventory._int(g("qty"), qty, 1, 9999)
            data["notes"] = (g("notes") or data.get("notes") or "")[:1200]
            if g("magic"):
                data["magic"] = True
        shown = " ".join((g("unid_name") or "").split())[:100]
        if g("unid") or shown:           # неопознанный: видимое название, свойства — у Мастера
            data.update(unid=True, true_name=name, true_notes=data.get("notes", ""), true_srd=data.get("srd", ""), true_effect=data.get("effect", ""))
            data.update(notes="", srd="", effect="")
            items_plus.veil(data)
            name = shown or "Странный предмет"
        if g("cursed"):
            data["cursed"] = True
        if loot_cards.clean_rarity(g("rarity")):      # редкость для сцены сундука (turntables/loot_cards.py); не выбрана — ключа нет
            data["rarity"] = g("rarity")
        item_pic_take(g, data)
        out.append((name, kind, qty, weight, data))
    return out


@app.route("/campaign/<int:cid>/loot", methods=["POST"])
@login_required
def loot_action(cid):
    """Добыча: add / remove (Мастер), take / give (забрать себе или отдать герою), coins (Мастер), split (поделить деньги)."""
    c = get_campaign(cid)
    f, db, admin = request.form, get_db(), is_admin()
    action = f.get("action")
    if action in ("take", "give", "split") and db.execute(
            "SELECT 1 FROM loot_deals WHERE campaign_id=?", (cid,)).fetchone():
        flash("Идёт совместный раздел добычи. Откройте ведомость, чтобы получить свою долю.", "error")
        return loot_back(cid)
    snap = Snapshot()
    lines, whose = [], {}                # whose — кому видна запись: выданное герою мимо сундука видят он и Мастер
    chars = {ch["id"]: ch for ch in load_characters("c.campaign_id = ?", (cid,))}
    if action == "gift" and admin:
        # Мастер выдаёт предметы и деньги сразу одному герою, минуя общий сундук.
        ch = chars.get(int_field("chid", 0, 0, 10**9))
        if ch is None:
            flash("Выберите героя, которому выдать.", "error")
            return loot_back(cid)
        given = []
        for name, kind, qty, weight, data in loot_rows_from_form(f):
            if data.get("srd") in inventory.WEAPONS:
                data["proficient"] = inventory.proficient_with(data["srd"], ch["calc"])
            snap.char(ch["id"])
            sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
            iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at)"
                             " VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)",
                             (ch["id"], name, kind, max(1, qty), weight, json.dumps(data, ensure_ascii=False), sort, now())).lastrowid
            snap._add(f"item:{iid}", None)
            given.append(f"«{name}»" + (f" ×{qty}" if qty > 1 else ""))
        share = {k: max(0, int_field(f"c_{k}", 0, 0, 10**7)) for k, _ in COINS}
        if any(share.values()):
            snap.char(ch["id"])
            st = load_char_state(ch["id"])
            st["coins"] = {k: st["coins"].get(k, 0) + share[k] for k, _ in COINS}
            save_char_state(ch["id"], st)
            given.append(coins_text(share))
        if not given:
            flash("Укажите, что выдать: хотя бы один предмет или деньги.", "error")
            return loot_back(cid)
        lines.append(f"Мастер выдаёт {ch['name']}: " + ", ".join(given))
        whose = hero_only(ch)
        notify_owner(ch, "выдано: " + ", ".join(given) + packs_mod.hint(given), url_for("character_view", cid=ch["id"]) + "#inventory")
        flash(f"{ch['name']} получает: " + ", ".join(given), "ok")
    elif action == "add" and admin:
        added, found = [], loot_rows_from_form(f)
        for name, kind, qty, weight, data in found:
            lid = db.execute("INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                             (cid, name, kind, max(1, qty), weight, json.dumps(data, ensure_ascii=False), now())).lastrowid
            snap._add(f"row:loot:{lid}", None)
            added.append(f"«{name}»" + (f" ×{qty}" if qty > 1 else ""))
        delta, coins, gained = [], loot_coins(cid), {}
        for k, label in COINS:
            v = int_field(f"c_{k}", 0, -10**7, 10**7)
            if v:
                coins[k] = max(0, coins[k] + v)
                delta.append(f"{'+' if v > 0 else '−'}{abs(v)} {label}")
                if v > 0:
                    gained[k] = v
        if delta:
            snap._add(f"lootc:{cid}", loot_raw(cid))
            save_loot_coins(cid, coins)
        if not added and not delta:
            flash("Укажите, что нашли: хотя бы один предмет или деньги.", "error")
            return loot_back(cid)
        what = ", ".join(added + [d for d in delta if d.startswith("+")])
        lines.append("В общую добычу: " + ", ".join(added + delta))
        # раскрытие по картам (turntables/loot_cards.py): монеты — тоже карта («Кошель с монетами»); одна карта — сундук с одной картой
        if what and not loot_cards_scene(cid, found, what, gained, f):
            fx_event(cid, "loot", sub=what, **loot_card_one(found, gained))
    elif action == "remove" and admin:
        row = db.execute("SELECT * FROM loot WHERE id = ? AND campaign_id = ?", (int_field("lid", 0, 0, 10**9), cid)).fetchone()
        if row:
            snap.row("loot", row["id"])
            db.execute("DELETE FROM loot WHERE id = ?", (row["id"],))
            lines.append(f"Из общей добычи убрано «{row['name']}»")
    elif action in ("take", "give"):
        if not can_take_loot(c):
            abort(403)
        row = db.execute("SELECT * FROM loot WHERE id = ? AND campaign_id = ?", (int_field("lid", 0, 0, 10**9), cid)).fetchone()
        ch = chars.get(int_field("chid", 0, 0, 10**9))
        if row is None or ch is None:
            return loot_back(cid)
        if not admin and ch["owner_id"] != current_user()["id"]:
            abort(403)
        n = max(1, min(row["qty"], int_field("qty", row["qty"], 1, 9999)))
        snap.row("loot", row["id"])
        data = json.loads(row["data"] or "{}")
        if data.get("srd") in inventory.WEAPONS:
            data["proficient"] = inventory.proficient_with(data["srd"], ch["calc"])
        sort = (db.execute("SELECT MAX(sort) FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (ch["id"],)).fetchone()[0] or 0) + 1
        iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at)"
                         " VALUES ('pc', ?, ?, ?, ?, ?, ?, ?, ?)", (ch["id"], row["name"], row["kind"], n, row["weight"],
                                                                     json.dumps(data, ensure_ascii=False), sort, now())).lastrowid
        snap._add(f"item:{iid}", None)
        if n >= row["qty"]:
            db.execute("DELETE FROM loot WHERE id = ?", (row["id"],))
        else:
            db.execute("UPDATE loot SET qty = qty - ? WHERE id = ?", (n, row["id"]))
        lines.append(f"{ch['name']} {'забирает' if ch['owner_id'] == current_user()['id'] or not admin else 'получает'} из добычи «{row['name']}»"
                     + (f" ×{n}" if n > 1 else ""))
        notify_owner(ch, f"из общей добычи: «{row['name']}»" + (f" ×{n}" if n > 1 else "") + packs_mod.hint([row["name"]]),
                     url_for("character_view", cid=ch["id"]) + "#inventory")
        if packs_mod.contents_of(data) and ch["owner_id"] == current_user()["id"]:
            flash(f"«{row['name']}» у {ch['name']} в сумке: нажмите «Распаковать», чтобы разложить вещи.", "ok")
    elif action == "coins" and admin:
        snap._add(f"lootc:{cid}", loot_raw(cid))
        coins, delta, purse = loot_coins(cid), [], {}
        for k, label in COINS:
            v = int_field(f"c_{k}", 0, -10**7, 10**7)
            if v:
                coins[k] = max(0, coins[k] + v)
                delta.append(f"{'+' if v > 0 else '−'}{abs(v)} {label}")
                if v > 0:
                    purse[k] = v
        if delta:
            save_loot_coins(cid, coins)
            gained = [d for d in delta if d.startswith("+")]
            if gained:
                fx_event(cid, "loot", sub=", ".join(gained), **loot_card_one([], purse))
            lines.append("Деньги в общей добыче: " + ", ".join(delta) + f" → {coins_text(coins)}")
    elif action == "got-reset" and admin:
        snap._add(f"lootc:{cid}", loot_raw(cid))
        save_loot_coins(cid, loot_coins(cid), {})
        lines.append("Счёт «кто сколько получил из добычи» обнулён")
    elif action == "split":
        if not can_take_loot(c) or (not admin and cid not in member_campaign_ids()):          # чужой аккаунт деньги кампании не делит
            abort(403)
        p = split_plan(cid, [int(x) for x in dict.fromkeys(f.getlist("chid")) if x.isdigit()], bool(f.get("exchange")))
        if p is None:
            flash("Отметьте, между кем делить. В добыче должны быть деньги.", "error")
            return loot_back(cid)
        if not p["value"]:
            flash(f"Этими монетами поровну на {len(p['to'])} не поделить. Разменяйте их у торговца или отдайте кому-то одному.", "error")
            return loot_back(cid)
        snap._add(f"lootc:{cid}", loot_raw(cid))
        save_loot_coins(cid, p["rest"])
        for ch, share in zip(p["to"], p["shares"]):
            loot_got_add(cid, ch["id"], coins_cp(share))
            snap.char(ch["id"])
            st = load_char_state(ch["id"])
            st["coins"] = {k: st["coins"].get(k, 0) + share[k] for k, _ in COINS}
            save_char_state(ch["id"], st)
            notify_owner(ch, f"доля из общей добычи: {coins_text(share)}", url_for("character_view", cid=ch["id"]) + "#inventory")
        lines.append(f"Деньги из добычи поделены на {len(p['to'])}" + (" (с разменом у торговца)" if p["way"] == "exchange" else "")
                     + f": {split_text(p)}" + (f"; в добыче осталось {coins_text(p['rest'])}" if any(p["rest"].values()) else ""))
    else:
        abort(403)
    if lines:
        if db.execute("SELECT 1 FROM loot_deals WHERE campaign_id=?", (cid,)).fetchone():
            deal_open(cid)
        log_event(cid, lines, kind="item", undo=snap.dump(), **whose)
        db.commit()
    return loot_back(cid)


# --------------------------------------------------------------------------
# Подсказки «?» у заголовков: что здесь можно сделать. Текст для Мастера и для игрока (если отличается).
# --------------------------------------------------------------------------
HELP = {
    "breakables": {"gm": "Числа по материалу и размеру, Руководство Мастера, с. 246–247. Порог урона подобрал сайт.\n"
                         "Игроки видят название и слово о прочности. КД и хиты им откроете вы.\n"
                         "Чтобы ударить самому, впишите урон на карточке.\n"
                         "Герой чинит и укрепляет кнопкой «Инструмент», вы разрешаете на карточке или в «На решение».",
                   "pl": "Выберите предмет целью в окне «Действие». Чем ниже полоска, тем ближе он к поломке."},
    "night_watch": {"gm": "Если ночью начнётся бой, сайт напомнит вам, кто не спал. Игроки отметку не видят."},
    "lodging": {"gm": "Цена за сутки с героя, Книга игрока, глава 5.\n"
                      "Одна ночь оплачивается один раз. Отмена отдыха вернёт монеты."},
    "downtime": {"gm": "Книга игрока, глава 8, и «Руководство Занатара», глава 2.\n"
                       "До «Завершить простой» в листах ничего не меняется.\n"
                       "Не поселение? Отметьте «Жизнь бесплатно»."},
    "downtime_life": {"pl": "Книга игрока, глава 5: цена за день, с едой и жильём.\n"
                            "Дни можно разделить: пять скромно, три богато."},
    "downtime_secret": {"pl": "Отряд и телевизор увидят «по своим делам». Мастер видит всё.\nПомочь с тайным ремеслом никто не сможет."},
    "downtime_foes": {"gm": "Бросьте 2к10 отдельно для каждой проверки и впишите суммы. Постоянную часть сложности сайт прибавит сам."},
    "night_sleep": {"gm": "Спящий без сознания: атаки по нему с преимуществом, попадание вблизи — критическое.\n"
                          "Просыпается от урона или если его растолкают действием."},
    "hero": {"pl": Markup("Хиты: впишите число и <b>«− Урон»</b>, <b>«+ Лечение»</b> или <b>«Врем.»</b> (временные).\n"
                          "Ячейки: нажмите ту, что потратили.\n"
                          "Состояния: <b>«Изменить состояния»</b>.\n"
                          "<b>«Действие»</b>: атака, заклинание, предмет.\n"
                          "<b>«Компактно»</b>: только нужное в бою.\n"
                          "Если кнопок нет, данные сейчас вносит Мастер: бросайте за столом и называйте результат.")},
    "boss": {"gm": "Порог: босс держится на нём, вы решаете, пустить ли сцену. Удар через два порога сработает на каждом по очереди.\n"
                   "Фаза может ждать не хитов, а раунда боя или гибели союзника. Подмога встаёт рядом с боссом, инициативу ей бросаете вы.\n"
                   "Пустое поле оставляет прежнее значение. «Отменить» возвращает прежний облик, числа и хиты.\n"
                   "Игроки и телевизор узнают о фазе, только когда она началась. «Повержен» убивает сразу, мимо фаз.\n"
                   "Полосу на телевизоре скрывает и огрубляет меню «⋯» в строке босса: шаг 5, 10 или 15 %."},
    "combat": {"gm": "Нажмите «Начать бой» и отметьте героев, НПС и врагов (врагов добавляет «+ Враги»). Инициативу впишите в окне или в таблице.\n"
                     "Хиты: «−7» снимает, «+5» лечит, просто число ставит точное значение. Урон сначала снимает временные хиты "
                     "и сохраняется в листах героев. У того, кто держит концентрацию, появится напоминание о проверке.\n"
                     "«Следующий ход» снимает эффекты «до конца хода», считает раунды и создаёт броски хода: спасброски от смерти и повторные спасброски.",
               "pl": "Кубики настоящие: инициативу и броски хода вы бросаете сами и вписываете в окна.\n"
                     "В свой ход вы увидите карточку «Ваш ход!» с подсказками.\n"
                     "Атаку или заклинание записывает «⚡ Действие», если Мастер разрешил вносить данные.\n"
                     "Как показывать хиты врагов, решает Мастер: никак, шкалой или числами."},
    "members": {"gm": "Нажмите на плитку героя или НПС-спутника, чтобы открыть трекер и действие.\n"
                      "Красная полоса: герой ранен. Пульсирует: без сознания.\n"
                      "«+ Персонаж» создаёт героя без игрока.",
                "pl": "Нажмите на плитку товарища, чтобы увидеть его хиты, состояния и концентрацию. "
                      "Остальное о чужом герое видят только его игрок и Мастер."},
    "scene": {"gm": "Переключатель у НПС: нигде / в сцене / в отряде.\n"
                    "Игроки видят только поля, открытые галочками 👁 в быстрой правке.\n"
                    "Нажмите на НПС, чтобы открыть хиты, состояния, действие и правку.",
              "pl": "НПС, которых отряд сейчас видит. Известно только то, что открыл Мастер, остальное скрыто за «???».\n"
                    "На странице НПС можно оставить себе заметку."},
    "journal": {"pl": "Задания, вопросы, зацепки и цели. Писать и править их может каждый, в любое время.\n"
                      "Заметки под записями по умолчанию тайные: их видите только вы и Мастер. "
                      "Галочка «Показать всему отряду» открывает заметку всем.\n"
                      "Общую запись можно удалить только с согласия Мастера.",
                "gm": "Задания, вопросы, зацепки и цели. Пишут все.\n"
                      "Тайные заметки игроков видят только автор и вы.\n"
                      "Если игрок просит удалить запись, вам приходит уведомление, а у записи появляются кнопки «Удалить» и «Оставить»."},
    "loot": {"gm": "Предмет из справочника в «+ В добычу» заполнится сам. «Отдать» кладёт вещь в инвентарь героя.\n"
                   "Игроки забирают добычу сами, если включено «Игроки сами вносят данные».\n"
                   "«Разделить поровну» делит только те монеты, что лежат в добыче. Если рядом есть торговец, отметьте размен в окне дележа.",
             "pl": "Найденное отрядом. Если Мастер разрешил вносить данные, «Забрать» кладёт вещь в ваш инвентарь, "
                   "а «Разделить поровну» делит деньги. Что не делится, остаётся в добыче."},
    "handouts": {"gm": "Материал может быть картинкой, видео, звуком или запиской.\n"
                       "«▶ Показать» открывает его всем или выбранным игрокам: на N секунд или пока вы не закроете, с отсчётом или без.\n"
                       "Потом материал лежит в разделе своей сессии, а пересматривать его игроки могут по вашим правилам.",
                 "pl": "Карты, письма и картинки, которые показал Мастер. Открыть их снова можно через «Посмотреть», "
                       "если Мастер разрешил пересмотр. Сколько раз и на сколько секунд, написано рядом."},
    "log": {"gm": "Всё, что происходит в игре: действия, урон, отдых, бой.\n"
                  "«↶ Отменить» в панели Мастера отменяет последнее действие.\n"
                  "На странице «весь лог» есть фильтры, вставка заметок, выгрузка в .txt и черновик рекапа.\n"
                  "Переключатель «Игроки видят лог» открывает лог игрокам.",
            "pl": "Что происходило в игре. Последнее своё действие можно отменить кнопкой «↶»."},
    "action": {"pl": "Выберите вкладку, потом чем и по кому. Впишите, что выпало на кубиках: прибавки сайт сложит сам, "
                     "он же спишет ячейки, ресурсы и предметы.\n"
                     "«↻ Как в прошлый раз» повторяет прошлое действие.\n"
                     "«Добавить» внизу — всё необязательное: состояние на цели, второй вид урона, защита цели, трата, подпись в лог.\n"
                     "«?» рядом с приёмом — правило коротко, под ним весь текст."},
    "sheet": {"pl": "Нажмите на число с пунктиром, чтобы увидеть, из чего оно сложилось.\n"
                    "Нажмите на характеристику, спасбросок или навык, чтобы открыть окно проверки с преимуществом и помехой."},
    "home": {"pl": "Карточка «+» — создать героя (есть «Случайный персонаж»). «Сюжет» — рекапы сессий, материалы и ваши заметки к ним. "
                   "«Журнал отряда» — задания и зацепки.",
             "gm": "Панель Мастера: «Начать сессию», «Отряд и бой», «Добыча», «Настройки» кампании; завершить кампанию — в меню «⋯». «Сюжет» — рекапы; после сессии сайт предложит черновик из лога. "
                   "Игроков в кампанию добавляют в «Участниках»."},
    "race": {"pl": "Какую расу можно взять, зависит от того, как часто она встречается в мире.\n\n"
                   "Основные (человек, эльф, дварф, гном): берите свободно.\n\n"
                   "Необычные: нужна немного углублённая предыстория (откуда герой, почему он такой, как к нему относятся).\n\n"
                   "Более редкие: то же, а ещё понимание особенностей расы, того, насколько она встречается в мире, и её отношений с другими расами; проработанные личность и портрет.\n\n"
                   "Очень редкие: полностью проработанная предыстория; понимание расы и её взаимодействия с другими; сильные и слабые стороны, которые вы продумали сами; "
                   "полное погружение в отыгрыш героя этой расы; проработанные личность и портрет. Возможно, понадобится дополнительное обсуждение с Мастером.",
             "gm": "Допуск к расе зависит от её редкости.\n"
                   "Основные: свободно.\n"
                   "Необычные: немного углублённая предыстория.\n"
                   "Более редкие: ещё и понимание особенностей расы, её встречаемости в мире и отношений с другими расами, проработанные личность и портрет.\n"
                   "Очень редкие: полностью проработанная предыстория, понимание расы и её взаимодействия с другими, самостоятельно продуманные "
                   "сильные и слабые стороны, полное погружение в отыгрыш, личность и портрет. Возможно, понадобится отдельный разговор с вами.\n"
                   "Героя согласуете вы."},
    "wiki": {"pl": "Статьи о мире по разделам. Серые ссылки ведут на статьи, которые ещё не написаны или скрыты. "
                   "Искать можно через поиск в верхней строке.\n"
                   "Доски — схемы из карточек и стрелок: их двигают и приближают, а можно читать «Списком».\n"
                   "У таблиц бывает несколько листов — они на вкладках над таблицей, а широкую таблицу прокручивают вбок.",
             "gm": "Скрытые статьи видны только вам.\n"
                   "Внутри статьи только вам видны куски в %%…%% и блоки > [!secret].\n"
                   "Статьи из Obsidian загружаются через «Импорт и публикация», доски (.canvas) — вместе с ними.\n"
                   "Новую доску делает кнопка «Новая доска». Тайное в её карточках игроки тоже не видят.\n"
                   "Таблицы Excel (.xlsx), CSV и таблицы Sheet Plus тоже приходят с импортом, а по одной — кнопкой «Новая таблица». "
                   "Базы Obsidian (.base) — таблицы статей по их свойствам — тоже, а новую делает «Новая база». "
                   "Скрытые в Excel листы, строки и столбцы видите только вы. Кусок таблицы вставляют в статью так: ![[Цены#Лист1|A1:C5]]."},
    "publish": {"gm": "Загрузите папку или zip хранилища Obsidian: все статьи, доски и таблицы придут скрытыми.\n"
                      "Или один раз укажите папку хранилища: сайт сам заметит изменения и спросит, что взять.\n"
                      "Отметьте нужные и нажмите «Опубликовать».\n"
                      "Кнопка с глазом у статьи показывает, как её видят игроки: так можно проверить, что тайное скрыто."},
    "notes": {"pl": "Ваши заметки ко всему на сайте. Их пишут в блоке «Мои заметки» на страницах НПС, статей, сессий, героев и других. "
                    "Видите их вы и Мастер.",
              "gm": "Заметки игроков. Игроки знают, что вы их видите."},
}


def help_q(key):
    """Значок «?» с подсказкой (по нажатию)."""
    h = HELP.get(key) or {}
    text = (h.get("gm") if is_admin() else None) or h.get("pl") or h.get("gm") or ""
    if not text:
        return ""
    return Markup('<span class="help-wrap"><button type="button" class="help-q" aria-label="Подсказка" aria-expanded="false">?</button>'
                  '<span class="help-pop" role="note" hidden>{}</span></span>').format(text)


app.jinja_env.globals["help_q"] = help_q


# --------------------------------------------------------------------------
# Тайный чат: игроки пишут друг другу и Мастеру от лица персонажей; Мастер видит всё
# --------------------------------------------------------------------------
def chat_people(cid):
    """Кто есть в кампании: {user_id: {"name": от чьего лица, "sub": ник, "admin": bool}}."""
    db = get_db()
    users = {r["id"]: r for r in db.execute("SELECT id, username, is_admin FROM users WHERE role != 'spectator'")}
    ids = {r[0] for r in db.execute("SELECT user_id FROM campaign_members WHERE campaign_id = ?", (cid,))}
    chars = {}
    for r in db.execute("SELECT owner_id, name, status, veiled, joined FROM characters WHERE campaign_id = ? AND owner_id IS NOT NULL"
                        " ORDER BY status != 'alive', id", (cid,)):
        ids.add(r["owner_id"])
        # тайный герой (загадка) в чате игрока не называет: имена собеседников видны всем и остаются в переписке
        if r["status"] != "dead" and not r["veiled"] and r["joined"]:
            chars.setdefault(r["owner_id"], []).append(r["name"])
    ids |= {u for u, r in users.items() if r["is_admin"]}
    admins = [u for u in ids if u in users and users[u]["is_admin"]]
    out = {}
    for u in ids:
        if u not in users:
            continue
        r = users[u]
        if r["is_admin"]:
            out[u] = {"id": u, "name": "Мастер" if len(admins) == 1 or r["username"] == "Мастер" else f"Мастер ({r['username']})", "sub": r["username"], "admin": True}
        else:
            out[u] = {"id": u, "name": " / ".join(chars.get(u, [])) or r["username"], "sub": r["username"], "admin": False}
    return out


def chat_my_chars(cid, uid):
    """От лица каких героев игрок может писать в этой кампании."""
    # от лица тайного героя (загадка) писать нельзя: подпись сообщения видят все
    return [{"id": r["id"], "name": r["name"]} for r in get_db().execute(
        "SELECT id, name FROM characters WHERE campaign_id = ? AND owner_id = ? AND status != 'dead' AND veiled = 0 AND joined = 1"
        " ORDER BY id", (cid, uid))]


def chat_campaign():
    cid = request.values.get("cid", type=int)
    if cid:
        c = get_campaign(cid)
    else:
        c = preferred_campaign()
        if c is None:
            abort(404)
    if not is_admin() and current_user()["id"] not in chat_people(c["id"]):
        abort(403)
    return c


def chat_visible(cid):
    """Чаты кампании, которые видит пользователь: свои; Мастер — все."""
    db = get_db()
    uid = current_user()["id"]
    # свои переписки (Мастер — все); «удалённая у себя» возвращается только с новым сообщением; закреплённые — сверху
    return db.execute(
        "SELECT c.*, COALESCE(m.pinned, 0) AS pinned, COALESCE(m.hidden_at, '') AS hidden_at FROM chats c"
        " LEFT JOIN chat_members m ON m.chat_id = c.id AND m.user_id = ?"
        " WHERE c.campaign_id = ? AND (? OR m.user_id IS NOT NULL)"
        " AND (m.hidden_at IS NULL OR m.hidden_at = '' OR EXISTS (SELECT 1 FROM chat_messages x WHERE x.chat_id = c.id AND x.created_at > m.hidden_at))"
        " ORDER BY COALESCE(m.pinned, 0) DESC, c.updated_at DESC, c.id DESC", (uid, cid, 1 if is_admin() else 0)).fetchall()


def chat_unread_total(uid):
    db = get_db()
    if is_admin():
        where, params = "1 = 1", ()
    else:
        where, params = "c.id IN (SELECT chat_id FROM chat_members WHERE user_id = ?)", (uid,)
    row = db.execute(
        "SELECT COUNT(*) FROM chat_messages msg JOIN chats c ON c.id = msg.chat_id"
        " LEFT JOIN chat_reads r ON r.chat_id = c.id AND r.user_id = ?"
        f" WHERE {where} AND msg.user_id IS NOT ? AND msg.id > COALESCE(r.last_id, 0)", (uid, *params, uid)).fetchone()
    return row[0]


@app.route("/chat/api", methods=["GET", "POST"])
@login_required
def chat_api():
    c = chat_campaign()
    cid, uid, db = c["id"], current_user()["id"], get_db()
    people = chat_people(cid)
    err = None
    open_id = request.values.get("chat", type=int)
    if request.method == "POST":
        text = (request.form.get("text") or "").strip()[:1200]
        act = request.form.get("action")
        if act in ("pin", "hide", "unhide"):
            target = request.form.get("chat", type=int)
            if target and db.execute("SELECT 1 FROM chat_members WHERE chat_id = ? AND user_id = ?", (target, uid)).fetchone():
                if act == "pin":
                    db.execute("UPDATE chat_members SET pinned = ? WHERE chat_id = ? AND user_id = ?",
                               (1 if request.form.get("value") == "1" else 0, target, uid))
                elif act == "hide":
                    db.execute("UPDATE chat_members SET hidden_at = ? WHERE chat_id = ? AND user_id = ?", (now(), target, uid))
                    last_msg = db.execute("SELECT MAX(id) FROM chat_messages WHERE chat_id = ?", (target,)).fetchone()[0] or 0
                    db.execute("INSERT INTO chat_reads (chat_id, user_id, last_id) VALUES (?, ?, ?) ON CONFLICT(chat_id, user_id)"
                               " DO UPDATE SET last_id = excluded.last_id", (target, uid, last_msg))
                else:
                    db.execute("UPDATE chat_members SET hidden_at = '' WHERE chat_id = ? AND user_id = ?", (target, uid))
            open_id = None
        elif act == "new":
            members = {int(x) for x in request.form.getlist("to") if x.isdigit() and int(x) in people} - {uid}
            if "gm" in request.form.getlist("to"):
                members |= {u for u, p in people.items() if p["admin"]}
            members.discard(uid)
            if not members:
                err = "Выберите, кому написать."
            elif not text:
                err = "Напишите сообщение."
            else:
                members.add(uid)
                title = " ".join((request.form.get("title") or "").split())[:75]
                open_id = None
                if not title:      # тот же состав без названия — продолжаем старую переписку
                    for ch_ in db.execute("SELECT id FROM chats WHERE campaign_id = ? AND title = ''", (cid,)):
                        if {r[0] for r in db.execute("SELECT user_id FROM chat_members WHERE chat_id = ?", (ch_["id"],))} == members:
                            open_id = ch_["id"]
                            break
                if open_id is None:
                    open_id = db.execute("INSERT INTO chats (campaign_id, title, created_by, created_at, updated_at)"
                                         " VALUES (?, ?, ?, ?, ?)", (cid, title, uid, now(), now())).lastrowid
                    db.executemany("INSERT INTO chat_members (chat_id, user_id) VALUES (?, ?)", [(open_id, m) for m in members])
        if not err and open_id:
            if not db.execute("SELECT 1 FROM chat_members WHERE chat_id = ? AND user_id = ?", (open_id, uid)).fetchone():
                abort(403)
            if not text:
                err = "Пустое сообщение."
            else:
                mine = chat_my_chars(cid, uid)
                as_char = next((ch_["name"] for ch_ in mine if str(ch_["id"]) == request.form.get("as")), None)
                if is_admin():
                    as_name = "Мастер"
                else:
                    as_name = as_char or (mine[0]["name"] if mine else current_user()["username"])
                db.execute("INSERT INTO chat_messages (chat_id, user_id, as_name, text, created_at) VALUES (?, ?, ?, ?, ?)",
                           (open_id, uid, as_name, text, now()))
                db.execute("UPDATE chats SET updated_at = ? WHERE id = ?", (now(), open_id))
        db.commit()
    visible = chat_visible(cid)
    vis_ids = {r["id"] for r in visible}
    if open_id and open_id not in vis_ids:
        abort(403)
    chats = []
    for r in visible:
        mem = [m[0] for m in db.execute("SELECT user_id FROM chat_members WHERE chat_id = ?", (r["id"],))]
        last = db.execute("SELECT * FROM chat_messages WHERE chat_id = ? ORDER BY id DESC LIMIT 1", (r["id"],)).fetchone()
        rd = db.execute("SELECT last_id FROM chat_reads WHERE chat_id = ? AND user_id = ?", (r["id"], uid)).fetchone()
        unread = db.execute("SELECT COUNT(*) FROM chat_messages WHERE chat_id = ? AND id > ? AND user_id IS NOT ?",
                            (r["id"], rd[0] if rd else 0, uid)).fetchone()[0]
        others = [people[m]["name"] if m in people else "—" for m in mem if m != uid]
        chats.append({"id": r["id"], "title": r["title"] or ", ".join(others) or "—",
                      "members": ", ".join(people[m]["name"] if m in people else "—" for m in mem),
                      "member": uid in mem, "unread": unread, "pinned": bool(r["pinned"]),
                      "last": (last["as_name"] + ": " + last["text"][:80]) if last else "", "at": r["updated_at"][11:16]})
    messages, can_write = [], False
    if open_id:
        can_write = bool(db.execute("SELECT 1 FROM chat_members WHERE chat_id = ? AND user_id = ?", (open_id, uid)).fetchone())
        hid = next((r["hidden_at"] for r in visible if r["id"] == open_id), "")
        rows = db.execute("SELECT m.*, u.username FROM chat_messages m LEFT JOIN users u ON u.id = m.user_id"
                          " WHERE m.chat_id = ? AND m.created_at > ? ORDER BY m.id", (open_id, hid)).fetchall()
        members_ = [m[0] for m in db.execute("SELECT user_id FROM chat_members WHERE chat_id = ?", (open_id,))]
        reads_ = {r[0]: r[1] for r in db.execute("SELECT user_id, last_id FROM chat_reads WHERE chat_id = ?", (open_id,))}
        others_ = [m for m in members_ if m != uid]
        def seen_by(mid):
            return [people[m]["name"] if m in people else "—" for m in others_ if reads_.get(m, 0) >= mid]
        messages = [{"id": m["id"], "mine": m["user_id"] == uid, "name": m["as_name"], "sub": m["username"] or "",
                     "text": m["text"], "at": m["created_at"][5:16].replace("-", "."),
                     **({"seen": seen_by(m["id"]), "others": len(others_)} if m["user_id"] == uid else {})} for m in rows]
        if rows:
            db.execute("INSERT INTO chat_reads (chat_id, user_id, last_id) VALUES (?, ?, ?) ON CONFLICT(chat_id, user_id)"
                       " DO UPDATE SET last_id = excluded.last_id", (open_id, uid, rows[-1]["id"]))
            db.commit()
    return {"campaign": {"id": cid, "title": campaign_title(c)}, "admin": is_admin(), "error": err, "chat": open_id,
            "people": [p for u, p in sorted(people.items(), key=lambda x: (not x[1]["admin"], x[1]["name"])) if u != uid],
            "chats": chats, "messages": messages, "can_write": can_write, "unread": chat_unread_total(uid),
            "as": [] if is_admin() else chat_my_chars(cid, uid)}


def combatant_info(db, row):
    """(имя, сторона, ключ) участника боя для итогов: сторона party — герои и НПС-спутники, enemy — враги."""
    if row is None:
        return "", "", ""
    if row["kind"] == "pc":
        r = db.execute("SELECT name FROM characters WHERE id = ?", (row["ref_id"],)).fetchone()
        return (r["name"] if r else row["name"]), "party", f"pc:{row['ref_id']}"
    if row["kind"] == "npc":
        r = db.execute("SELECT * FROM npcs WHERE id = ?", (row["ref_id"],)).fetchone()
        return (npc_display(r) if r else row["name"]), "party", f"npc:{row['ref_id']}"
    return row["name"], "enemy", f"en:{row['id']}"


def key_side(key):
    return "enemy" if key.startswith("en:") else "party"


def combat_stat(cid, cb, turn_cb, actor_name, actor_key, tkey, t_name, st, ctx, effect, amount, crit, defeated, dtype, label):
    """Записывает действие боя для итогов. Только запись: на ход боя не влияет. Возвращает id записи (для log_id)."""
    try:
        db = get_db()
        t_hp = tracker.current_hp(st, ctx)
        t_max = getattr(ctx, "hp_max", None)
        turn_name, turn_side, _k = combatant_info(db, db.execute("SELECT * FROM combatants WHERE id = ?", (turn_cb,)).fetchone()) if turn_cb else ("", "", "")
        turn_name = VEILED if _k and veiled(cid, _k) else turn_name          # чей ход — тоже без имени, пока фишка спрятана
        return db.execute("INSERT INTO combat_events (campaign_id, combat_id, round, turn_name, turn_side, actor, actor_side, target, target_key,"
                   " target_side, effect, amount, crit, defeated, dtype, label, hp_after, hp_max, created_at)"
                   " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (cid, cb["id"], cb["round"], turn_name, turn_side, actor_name, key_side(actor_key) if actor_key else "",
                    t_name, tkey, key_side(tkey), effect, int(amount), int(bool(crit)), int(bool(defeated)), dtype[:30], (label or "")[:60],
                    t_hp, t_max, now())).lastrowid
    except Exception:         # итоги — приятное дополнение: ошибка записи не должна ломать бой
        app.logger.exception("combat_stat")


def finish_combat_report(cid, cb):
    """Вызывается перед удалением боя: запоминает участников и длительность."""
    try:
        db = get_db()
        parts, hid = [], hidden_combatants(cid)
        for r in db.execute("SELECT * FROM combatants WHERE combat_id = ?", (cb["id"],)).fetchall():
            name, side, key = combatant_info(db, r)
            parts.append({"key": key, "name": name, "side": side, "hp_max": r["hp_max"] if r["kind"] == "enemy" else None})
            if veiled(cid, key, hid):          # так и остался спрятан на поле: игрокам в итогах не назван
                parts[-1]["veiled"] = True
        ses = running_session(cid)
        db.execute("INSERT INTO combat_reports (campaign_id, combat_id, session_number, started_at, ended_at, rounds, parts)"
                   " VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(combat_id) DO UPDATE SET ended_at = excluded.ended_at,"
                   " rounds = excluded.rounds, parts = excluded.parts",
                   (cid, cb["id"], ses["number"] if ses else None, cb["started_at"] if "started_at" in cb.keys() else "", now(), cb["round"], json.dumps(parts, ensure_ascii=False)))
        rid = db.execute("SELECT id FROM combat_reports WHERE combat_id = ?", (cb["id"],)).fetchone()[0]
        if db.execute("SELECT 1 FROM combat_events e LEFT JOIN log_entries l ON l.id = e.log_id"
                      " WHERE e.combat_id = ? AND COALESCE(l.undone, 0) = 0", (cb["id"],)).fetchone():
            learner = db.execute("SELECT sandbox_user FROM campaigns WHERE id = ?", (cid,)).fetchone()[0]
            # учебный бой касается только того, кто учится: Мастеру об учёбе игрока не сообщаем
            for uid_ in {learner} if learner else \
                    {r[0] for r in db.execute("SELECT user_id FROM campaign_members WHERE campaign_id = ?", (cid,))} | \
                    {r[0] for r in db.execute("SELECT id FROM users WHERE is_admin = 1")}:
                db.execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)",
                           (uid_, "Итоги боя готовы. Нажмите, чтобы посмотреть", url_for("combat_report", rid=rid), now()))
    except Exception:
        app.logger.exception("finish_combat_report")


def combat_report_data(rid):
    """Данные итогов боя для страницы. Игрокам хиты врагов показываются только так, как разрешил Мастер."""
    db = get_db()
    rep = db.execute("SELECT * FROM combat_reports WHERE id = ?", (rid,)).fetchone()
    if rep is None:
        return None
    cid = rep["campaign_id"]
    hide = (not is_admin()) and campaign_rules(cid)["enemy_hp"] != "numbers"
    blind = hide and campaign_rules(cid)["enemy_hp"] == "hidden"          # «никак»: у удара по врагу нет и шкалы — урон игрок знает, процент выдал бы хиты
    parts = [p for p in json.loads(rep["parts"] or "[]") if is_admin() or not p.get("veiled")]
    evs = db.execute("SELECT e.* FROM combat_events e LEFT JOIN log_entries l ON l.id = e.log_id"       # отменённые (log_id) — не в счёт
                     " WHERE e.combat_id = ? AND COALESCE(l.undone, 0) = 0 ORDER BY e.id", (rep["combat_id"],)).fetchall()
    rounds_n = max([rep["rounds"]] + [e["round"] for e in evs])
    pct = {p["key"]: 100.0 for p in parts}
    side_of = {p["key"]: p["side"] for p in parts}
    rounds = []
    peak = 1
    for r in range(1, rounds_n + 1):
        turns, order = [], []
        dealt = {"party": 0, "enemy": 0}
        healed = 0
        crits = kills = 0
        for e in [e for e in evs if e["round"] == r]:
            side_of.setdefault(e["target_key"], e["target_side"])
            if e["hp_after"] is not None and e["hp_max"]:
                pct[e["target_key"]] = max(0.0, min(100.0, 100.0 * e["hp_after"] / e["hp_max"]))
            elif e["target_key"].startswith("en:"):
                mx = next((p["hp_max"] for p in parts if p["key"] == e["target_key"]), None)
                if mx and e["hp_after"] is not None:
                    pct[e["target_key"]] = max(0.0, min(100.0, 100.0 * e["hp_after"] / mx))
            if e["effect"] == "damage":
                dealt[e["actor_side"] or "party"] += e["amount"]
            elif e["effect"] == "heal":
                healed += e["amount"]
            crits += e["crit"]
            kills += e["defeated"]
            tk = (e["turn_name"], e["turn_side"])
            if tk not in order:
                order.append(tk)
                turns.append({"who": e["turn_name"] or "—", "side": e["turn_side"], "events": []})
            secret = hide and e["target_side"] == "enemy"
            turns[order.index(tk)]["events"].append({
                "actor": e["actor"], "target": e["target"], "effect": e["effect"], "crit": bool(e["crit"]), "defeated": bool(e["defeated"]),
                "label": e["label"], "dtype": e["dtype"], "amount": None if secret else e["amount"], "secret": secret,
                "after": round(100.0 * e["hp_after"] / e["hp_max"]) if (e["hp_after"] is not None and e["hp_max"]) and not (blind and e["target_side"] == "enemy") else None,
                "side": e["target_side"]})
        party_p = [v for k, v in pct.items() if side_of.get(k, "party") == "party"]
        enemy_p = [v for k, v in pct.items() if side_of.get(k) == "enemy"]
        rounds.append({"n": r, "party": round(sum(party_p) / len(party_p), 1) if party_p else 100.0,
                       "enemy": round(sum(enemy_p) / len(enemy_p), 1) if enemy_p else 100.0,
                       "dealt_party": dealt["party"], "dealt_enemy": dealt["enemy"], "healed": healed, "crits": crits, "kills": kills, "turns": turns})
        peak = max(peak, dealt["party"], dealt["enemy"])
    for r in rounds:           # доли для столбиков: без чисел у скрытых врагов
        r["rel_party"] = round(r["dealt_party"] / peak, 3)
        r["rel_enemy"] = round(r["dealt_enemy"] / peak, 3)
        if hide:
            r["dealt_party"] = None          # урон отряда по врагам раскрыл бы их хиты
        for t in r["turns"]:
            t["n"] = len(t["events"])
    W, H, P = 680, 250, 40
    step = (W - 2 * P) / max(1, len(rounds))
    base, bar_max = H - P, (H - 2 * P) * 0.45
    ypct = lambda v: P + (H - 2 * P) * (1 - v / 100.0)
    cols, party_pts, enemy_pts = [], [f"{P},{P}"], [f"{P},{P}"]
    for i, r in enumerate(rounds):
        cx = P + step * (i + 0.5)
        party_pts.append(f"{cx:.1f},{ypct(r['party']):.1f}")
        enemy_pts.append(f"{cx:.1f},{ypct(r['enemy']):.1f}")
        cols.append({"n": r["n"], "x": round(P + step * i, 1), "w": round(step, 1), "cx": round(cx, 1), "bw": round(min(24.0, step * 0.3), 1),
                     "bp": round(r["rel_party"] * bar_max, 1), "be": round(r["rel_enemy"] * bar_max, 1),
                     "yp": round(ypct(r["party"]), 1), "ye": round(ypct(r["enemy"]), 1)})
    chart = {"W": W, "H": H, "P": P, "base": base, "cols": cols, "party": " ".join(party_pts), "enemy": " ".join(enemy_pts),
             "has_enemy": any(p["side"] == "enemy" for p in parts)}
    return {"rep": rep, "rounds": rounds, "parts": parts, "hide": hide, "campaign_id": cid, "chart": chart,
            "totals": {"rounds": rounds_n, "crits": sum(r["crits"] for r in rounds), "kills": sum(r["kills"] for r in rounds),
                       "taken": sum(r["dealt_enemy"] for r in rounds), "events": len(evs)}}


@app.route("/combat-report/<int:rid>")
@login_required
def combat_report(rid):
    data = combat_report_data(rid)
    if data is None:
        abort(404)
    if not can_see_campaign(data["campaign_id"]):
        abort(403)
    c = get_campaign(data["campaign_id"])
    return render_template("combat_report.html", c=c, **data)


@app.route("/campaign/<int:cid>/combats")
@login_required
def combat_reports(cid):
    c = get_campaign(cid)
    if not can_see_campaign(cid):
        abort(403)
    rows = get_db().execute("SELECT r.*, (SELECT COUNT(*) FROM combat_events e LEFT JOIN log_entries l ON l.id = e.log_id"
                            " WHERE e.combat_id = r.combat_id AND COALESCE(l.undone, 0) = 0) AS n FROM combat_reports r"
                            " WHERE r.campaign_id = ? AND r.combat_id NOT IN (SELECT id FROM combats) ORDER BY r.id DESC", (cid,)).fetchall()
    return render_template("combat_reports.html", c=c, rows=rows)


MOODS = [(1, "😞", "Не зашло"), (2, "😕", "Так себе"), (3, "😐", "Нормально"), (4, "🙂", "Хорошо"), (5, "🤩", "Отлично!")]


def mood_emoji(avg):
    return MOODS[max(0, min(4, int(round(avg)) - 1))][1]


@app.route("/session/<int:sid>/rate", methods=["GET", "POST"])
@login_required
def session_rate(sid):
    """Игрок оценивает сессию: настроение 1–5 и пара слов. Мастеру результат виден с именами."""
    db, uid = get_db(), current_user()["id"]
    ses = db.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
    if ses is None or ses["status"] == "planned":
        abort(404)
    cid = ses["campaign_id"]
    c = get_campaign(cid)
    if not can_see_campaign(cid):
        abort(403)
    if is_admin():
        return redirect(url_for("session_ratings", cid=cid))
    mine = db.execute("SELECT * FROM session_ratings WHERE session_id = ? AND user_id = ?", (sid, uid)).fetchone()
    if request.method == "POST":
        mood = request.form.get("mood", type=int)
        comment = (request.form.get("comment") or "").strip()[:600]
        if mood not in {m[0] for m in MOODS}:
            flash("Выберите, как прошла сессия.", "error")
        else:
            db.execute("INSERT INTO session_ratings (session_id, user_id, mood, comment, created_at) VALUES (?, ?, ?, ?, ?)"
                       " ON CONFLICT(session_id, user_id) DO UPDATE SET mood = excluded.mood, comment = excluded.comment,"
                       " created_at = excluded.created_at", (sid, uid, mood, comment, now()))
            db.commit()
            flash("Спасибо! Оценка отправлена Мастеру.", "ok")
            return redirect(url_for("party", cid=cid))
    return render_template("session_rate.html", c=c, ses=ses, moods=MOODS, mine=mine,
                           picked=request.form.get("mood", type=int) or (mine["mood"] if mine else None),
                           comment=request.form.get("comment") if request.method == "POST" else (mine["comment"] if mine else ""))


@app.route("/campaign/<int:cid>/ratings")
@login_required
@admin_required
def session_ratings(cid):
    """Мастеру: настроение по сессиям (линия) и кто что написал."""
    db = get_db()
    c = get_campaign(cid)
    owners = {r[0]: r[1] for r in db.execute(
        "SELECT owner_id, GROUP_CONCAT(name, ', ') FROM characters WHERE campaign_id = ? AND owner_id IS NOT NULL GROUP BY owner_id", (cid,))}
    players = db.execute("SELECT COUNT(*) FROM campaign_members m JOIN users u ON u.id = m.user_id WHERE m.campaign_id = ? AND u.is_admin = 0", (cid,)).fetchone()[0]
    rows = []
    for s in db.execute("SELECT * FROM sessions WHERE campaign_id = ? AND status != 'planned' ORDER BY number, id", (cid,)):
        rs = [{"mood": r["mood"], "emoji": MOODS[r["mood"] - 1][1], "word": MOODS[r["mood"] - 1][2], "comment": r["comment"], "at": r["created_at"],
               "who": r["username"] + (f" ({owners[r['user_id']]})" if owners.get(r["user_id"]) else "")}
              for r in db.execute("SELECT r.*, u.username FROM session_ratings r JOIN users u ON u.id = r.user_id WHERE r.session_id = ? ORDER BY r.id", (s["id"],))]
        avg = sum(r["mood"] for r in rs) / len(rs) if rs else None
        rows.append({"id": s["id"], "number": s["number"], "title": s["title"], "date": s["date"] or (s["started_at"] or "")[:10], "ratings": rs,
                     "avg": avg, "emoji": mood_emoji(avg) if avg else ""})
    rated = [r for r in rows if r["avg"] is not None]
    W, H, P = 640, 220, 34
    pts = []
    for i, r in enumerate(rated):
        x = P + (W - 2 * P) * (i / (len(rated) - 1) if len(rated) > 1 else 0.5)
        y = P + (H - 2 * P) * (5 - r["avg"]) / 4
        pts.append({"x": round(x, 1), "y": round(y, 1), "avg": round(r["avg"], 1), "n": r["number"], "emoji": r["emoji"]})
    return render_template("session_ratings.html", c=c, rows=list(reversed(rows)), pts=pts, W=W, H=H, P=P, moods=MOODS, players=players,
                           poly=" ".join(f"{p['x']},{p['y']}" for p in pts))


@app.post("/campaign/<int:cid>/break")
@admin_required
def break_action(cid):
    """Перерыв: начать, добавить или убрать минуты, закончить. Время — по часам сервера."""
    get_campaign(cid)
    db, f = get_db(), request.form
    ses = running_session(cid)
    action, error = f.get("action", ""), None
    if ses is None:
        error = "Перерыв можно объявить только во время сессии. Сначала начните её."
    elif action == "start":
        mins = f.get("minutes", type=int) or 15
        if not 1 <= mins <= 180:
            error = "Перерыв может длиться от 1 до 180 минут."
        else:
            note = " ".join(f.get("note", "").split())[:100]
            start, until = datetime.now(), datetime.now() + timedelta(minutes=mins)
            hold = 0
            cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
            tm = turn_timer(cb) if cb else None
            if f.get("stop_timer") and tm and not tm["paused"]:
                db.execute("UPDATE combats SET turn_hold = ? WHERE id = ?", (tm["left"], cb["id"]))
                hold = 1
            db.execute("UPDATE sessions SET break_started = ?, break_until = ?, break_note = ?, break_hold = ? WHERE id = ?",
                       (start.strftime("%Y-%m-%d %H:%M:%S"), until.strftime("%Y-%m-%d %H:%M:%S"), note, hold, ses["id"]))
            db.execute("DELETE FROM break_ready WHERE session_id = ?", (ses["id"],))
            log_event(cid, f"☕ Перерыв {mins} мин. — до {until.strftime('%H:%M')}" + (f": {note}" if note else ""), kind="session")
            bump(cid)
    elif not ses["break_until"]:
        error = "Перерыв уже закончился."
    elif action == "add":
        delta = f.get("delta", type=int) or 0
        until = _parse_ts(ses["break_until"]) + timedelta(minutes=max(-30, min(60, delta)))
        until = max(until, datetime.now() + timedelta(seconds=30))
        db.execute("UPDATE sessions SET break_until = ? WHERE id = ?", (until.strftime("%Y-%m-%d %H:%M:%S"), ses["id"]))
        bump(cid)
    elif action == "until":            # своё время конца: «до 20:40»
        try:
            hh, mm = (int(x) for x in f.get("until", "").split(":"))
            until = datetime.now().replace(hour=hh, minute=mm, second=0, microsecond=0)
            if until <= datetime.now():
                until += timedelta(days=1)          # «до 00:35», заданное в 23:55, — это уже завтра
        except ValueError:
            until = None
        if until is None or until <= datetime.now() or until - datetime.now() > timedelta(hours=3):
            error = "Укажите время в ближайшие три часа, например 20:40."
        else:
            db.execute("UPDATE sessions SET break_until = ? WHERE id = ?", (until.strftime("%Y-%m-%d %H:%M:%S"), ses["id"]))
            bump(cid)
    elif action == "end":
        _break_end(cid, ses, early=True)
    else:
        error = "Неизвестная команда."
    db.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return ({"ok": False, "error": error}, 400) if error else {"ok": True, "brk": session_break(cid)}
    if error:
        flash(error, "error")
    return redirect(safe_next(f.get("next")) if f.get("next") else url_for("party", cid=cid))


@app.post("/campaign/<int:cid>/break/ready")
@login_required
def break_ready(cid):
    """«Я вернулся»: отметка игрока — портрет его героя у костра на телевизоре загорается, у Мастера — галочка."""
    get_campaign(cid)
    ses = running_session(cid)
    if ses is None or not ses["break_until"]:
        return {"ok": False}, 400
    db, uid = get_db(), current_user()["id"]
    if request.form.get("ready", "1") == "1":
        db.execute("INSERT OR IGNORE INTO break_ready (session_id, user_id) VALUES (?, ?)", (ses["id"], uid))
    else:
        db.execute("DELETE FROM break_ready WHERE session_id = ? AND user_id = ?", (ses["id"], uid))
    db.commit()
    return {"ok": True, "brk": session_break(cid, uid)}


@app.route("/live")
@login_required
def live():
    """Опрос раз в 1–2 секунды: версии кампаний, проверки концентрации, чей ход."""
    db = get_db()
    admin, uid = is_admin(), current_user()["id"]
    PUSH_SEEN[uid] = time.time()        # вкладка видна (скрытая не опрашивает) — push «Ваш ход!» не нужен
    if time.time() - LAST_SEEN_SAVED.get(uid, 0) > 60:     # «был на сайте …» — в базу не чаще раза в минуту
        LAST_SEEN_SAVED[uid] = time.time()
        db.execute("UPDATE users SET last_seen = ? WHERE id = ?", (now(), uid))
        db.commit()
    if admin:
        camps = db.execute("SELECT id, live_version, players_act FROM campaigns WHERE sandbox_user IS NULL OR sandbox_user = ?",
                           (uid,)).fetchall()
    else:
        camps = db.execute("SELECT DISTINCT c.id, c.live_version, c.players_act FROM campaigns c"
                           " JOIN characters ch ON ch.campaign_id = c.id WHERE ch.owner_id = ?", (uid,)).fetchall()
    out = {"v": {str(c["id"]): c["live_version"] for c in camps}, "checks": [], "turns": [],
           "prompts": [], "inis": [], "combat_start": [], "ini_wait": [], "rest": [], "chat_unread": chat_unread_total(uid),
           "common_sound_only": tv_common_sound_only()}
    out['ac'] = {}
    requested_ac = list(dict.fromkeys(int(x) for x in request.args.get('ac','').split(',') if x.isdigit()))[:20]
    if requested_ac:
        for ch in load_characters('c.id IN (' + ','.join('?' for _ in requested_ac) + ')', tuple(requested_ac)):
            if sees_all(ch): out['ac'][f"pc-{ch['id']}"] = character_ac(ch)
    out["loot_deals"] = []
    combats = {}                    # кампания → бой глазами этого человека: порядок ходов для сцены
    for c in camps:
        cid = c["id"]
        deal = deal_payload(cid)
        if deal:
            deal["can_edit"] = admin or (bool(c["players_act"]) and running_session(cid) is not None)
            out["loot_deals"].append(deal)
        running = running_session(cid) is not None
        player_enter = bool(c["players_act"]) and running
        chars = None
        for row in db.execute("SELECT cs.character_id, cs.data FROM character_state cs JOIN characters ch"
                              " ON ch.id = cs.character_id WHERE ch.campaign_id = ?", (cid,)):
            st = json.loads(row["data"])
            if not st.get("conc_check") and not st.get("shock"):
                continue
            chars = chars or {x["id"]: x for x in load_characters("c.campaign_id = ?", (cid,))}
            ch = chars.get(row["character_id"])
            if not ch or not (admin or ch["owner_id"] == uid):
                continue
            con, near = con_bonus_of(ch), auras.hint(ch, "con")
            hurt = wound_live(cid, f"pc:{ch['id']}", ch["name"], st, admin or player_enter, con)
            if hurt:                    # массивный урон: сначала потрясение, концентрация — после него (turntables/wounds.py)
                out["checks"].append(dict(hurt, hero_id=ch["id"]))
                continue
            out["checks"].append({
                "key": f"pc-{ch['id']}-{st.get('conc_check_id', 0)}", "cid": cid, "name": ch["name"],
                "dc": st["conc_check"], "bonus": con, "hint": near, "spell": (st.get("conc") or {}).get("spell", ""),
                "adv": conc_advantage(ch["calc"]), "can_enter": admin or player_enter, "hero_id": ch["id"],
                "url": url_for("character_track", cid=ch["id"]), "mode": "track"})
        out["checks"] += injury_live(cid, uid, admin, player_enter, request.args.get("act", ""))      # длительные травмы: по очереди после потрясения и концентрации
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if admin:
            for row in db.execute("SELECT n.id, n.name, s.data FROM npc_state s JOIN npcs n ON n.id = s.npc_id"
                                  " WHERE n.campaign_id = ?", (cid,)):
                st = json.loads(row["data"])
                hurt = wound_live(cid, f"npc:{row['id']}", row["name"], st, True)
                side = pal_by_key(f"npc:{row['id']}", cid) if st.get("conc_check") else None
                if hurt:
                    out["checks"].append(hurt)
                elif st.get("conc_check"):
                    out["checks"].append({
                        "key": f"npc-{row['id']}-{st.get('conc_check_id', 0)}", "cid": cid, "name": row["name"],
                        "dc": st["conc_check"], "bonus": pal_save(side, "con") if side else None, "hint": auras.hint(auras.mate(cid, f"npc:{row['id']}"), "con"), "spell": (st.get("conc") or {}).get("spell", ""),
                        "adv": False, "can_enter": True, "who": f"npc:{row['id']}", "url": url_for("npc_track", nid=row["id"]), "mode": "track"})
            if cb:
                for r in db.execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy'", (cb["id"],)):
                    st = json.loads(r["state"] or "{}")
                    hurt = wound_live(cid, f"en:{r['id']}", r["name"], st, True)
                    if hurt:
                        out["checks"].append(hurt)
                    elif st.get("conc_check"):
                        out["checks"].append({
                            "key": f"en-{r['id']}-{st.get('conc_check_id', 0)}", "cid": cid, "name": r["name"],
                            "dc": st["conc_check"], "bonus": save_bonus_of(r, {}, "con"), "hint": auras.hint(auras.mate(cid, f"en:{r['id']}"), "con"), "spell": (st.get("conc") or {}).get("spell", ""),
                            "adv": False, "can_enter": True, "who": f"en:{r['id']}", "url": url_for("combat", cid=cid), "mode": "combat",
                            "target": r["id"]})
        else:
            out["checks"] += pal_checks(cid, uid, player_enter)           # концентрация и потрясение напарника — тому, кто его ведёт
        if cb:
            cs = combat_state(cid)
            cur = cs["current"] if cs else None
            if cur:
                group = cs.get("group") or [cur]            # хоумрул «ходят вместе»: своя сторона подряд по инициативе
                my = next((e for e in group if e.get("mine") and not e.get("turn_done")), None) or \
                    next((e for e in group if e.get("mine")), None)          # свой герой или спутник; у кого два героя — ещё не закончивший
                my = band_face(cs, my)          # отряд: следующий, кто ещё не бил
                mine = my is not None and not my.get("turn_done") and not my.get("surprised")     # застигнутый пропускает ход
                me = my or cur
                # панель «Мой ход» видна весь бой: свой герой (не в свой ход — тусклая отметка «не ваш ход», реакция тратится и в чужие ходы)
                # только тому, кто может действовать: игрокам без права вносить данные панель отвечала бы отказом 403
                pe = (my if my is not None and my.get("can_act") else None) or \
                    next((e for e in cs["entries"] if e.get("mine") and e.get("can_act") and not e.get("fallen")), None)
                pstate = ("turn" if mine else "skip" if my is not None and my.get("surprised") else
                          "done" if my is not None and my.get("turn_done") else "wait") if pe else None
                out["turns"].append({"cid": cid, "name": me.get("band_name") or me["name"], "mine": mine, "round": cs["round"],
                                     "p_actor": pe.get("akey") if pe else None, "p_name": (pe.get("band_name") or pe["name"]) if pe else None, "p_state": pstate,
                                     "p_cb": pe["id"] if pe else None, "p_url": url_for("turn_panel", cid=cid) if pe else None,
                                     "key": f"{cb['id']}-{cs['round']}-{cs['turn']}", "timer": cs["timer"],
                                     "hints": (cur.get("hints_start") or []) + (cur.get("hints_end") or []) if mine and me is cur else [],
                                     "with": band_names(group, me),
                                     "actor": me.get("akey") if mine else None, "cb": me["id"] if mine else None,
                                     "can_end": bool(mine and cs.get("players_act")), "end_url": url_for("turn_end", cid=cid),
                                     "panel_url": url_for("turn_panel", cid=cid) if mine else None,
                                     "url": url_for("party", cid=cid) + "#combat"})
            ent = {e["id"]: e for e in cs["entries"]} if cs else {}
            crow = {r["id"]: r for r in db.execute("SELECT * FROM combatants WHERE combat_id = ?", (cb["id"],))}
            cchars = {x["id"]: x for x in load_characters("c.campaign_id = ?", (cid,))}
            for p in (cs["prompts"] if cs else []):
                e = ent.get(p["cb"])
                if p["type"] == "poison" or not e or not (admin or e.get("mine")):      # окна яда — ниже, poison_live
                    continue
                item = {"key": f"pr-{p['id']}", "cid": cid, "pid": p["id"], "type": p["type"], "name": p["name"],
                        "text": p["text"], "can_enter": p["can_enter"], "url": url_for("combat_prompt", cid=cid)}
                if p["type"] == "contest":          # «Захват» или «Толчок»: бросок цели (common_actions.py)
                    item.update(url=url_for("contest_answer", cid=cid), kind=p.get("kind"), actor_name=p.get("actor_name"),   # итог нападающего окну не нужен
                                skills=contest_bonuses(cid, p.get("target", "")))      # свои бонусы цели: ячейка «Бонус» и строка итога
                    item.update(disarm_live(cid, p) if p.get("kind") == "disarm" else stunt_live(p))
                if p["type"] == "cleave":           # «Рассечение»: кому остаток урона (cleave.py)
                    if not p["can_enter"]:
                        continue
                    item.update(cleave_live(cid, p))
                if p["type"] == "markhit":          # «Пометка»: помеченный уходит — удар вслед (marking.py)
                    if not p["can_enter"]:
                        continue
                    item.update(mark_live(cid, p))
                if p["type"] in ("contest", "death") and p["cb"] in crow and crow[p["cb"]]["kind"] == "pc":
                    item["hero_id"] = crow[p["cb"]]["ref_id"]        # «Везунчик» и «Удачливый» в окне (1.35)
                if p["type"] in ("contest", "save", "death") and p["cb"] in crow:
                    item["who"] = row_key(crow[p["cb"]])             # чьё «Знамение» подставлять (turntables/portents.py)
                if p["type"] == "save" and p["cb"] in crow:
                    if crow[p["cb"]]["kind"] == "pc":
                        item["hero_id"] = crow[p["cb"]]["ref_id"]
                    item.update(dc=p["dc"], ab=tracker.SAVE_ABILITIES.get(p["ab"], ""),
                                cond=p.get("mark") or dnd_data.CONDITIONS_BY_ID.get(p.get("cond"), {}).get("name", ""), vs=p.get("vs", ""),
                                bonus=save_bonus_of(crow[p["cb"]], cchars, p["ab"]), hint=auras.hint(auras.mate(cid, row_key(crow[p["cb"]])), p["ab"]))
                elif p["type"] == "death" and p["cb"] in crow:
                    r = crow[p["cb"]]
                    dsb = death_save_bonus(cchars[r["ref_id"]], cchars.values()) if r["kind"] == "pc" else pal_death_bonus(cid, r["ref_id"])
                    item.update(
                        bonus=dsb["bonus"], parts=dsb["parts"], off=dsb["off"],
                        successes=e["death"]["s"], failures=e["death"]["f"],
                        required=bool(not admin and e.get("mine") and cur and cur["id"] == e["id"]),
                    )
                out["prompts"].append(item)
            missing = cs["waiting_ini"] if cs else []
            if admin and missing:
                out["inis"].append({"key": f"ini-gm-{cb['id']}", "cid": cid, "gm": True, "url": url_for("combat_initiative", cid=cid),
                                    "rows": [{"id": e["id"], "name": e["name"], "bonus": e.get("ini_bonus") or "",
                                              "kind": e["kind"]} for e in missing]})
            elif not admin:
                for e in missing:
                    if e.get("mine"):
                        out["inis"].append({"key": f"ini-{e['id']}", "cid": cid, "gm": False, "name": e["name"], "hero_id": e.get("char_id"),
                                            "id": e["id"], "bonus": e.get("ini_bonus") or "+0", "can_enter": e["can_ini"],
                                            "url": url_for("combat_initiative", cid=cid)})
            try:
                age = (datetime.now() - datetime.strptime(cb["started_at"], "%Y-%m-%d %H:%M:%S")).total_seconds()
            except (ValueError, TypeError, IndexError):
                age = None
            if age is not None and age >= 180 and cb["round"] == 1:          # бой начался в перерыв — заставка сразу после него
                ses_b = running_session(cid)
                ended = _parse_ts(ses_b["break_ended"]) if ses_b and "break_ended" in ses_b.keys() and ses_b["break_ended"] else None
                if ended and (datetime.now() - ended).total_seconds() < 60 and ended >= datetime.strptime(cb["started_at"], "%Y-%m-%d %H:%M:%S"):
                    age = 0
            if age is not None and age < 180 and cb["round"] == 1 and not break_active(cid) and (admin or any(e.get("mine") for e in ent.values())
                                                                      or cid in member_campaign_ids(uid)):
                out["combat_start"].append(dict(combat_start_data(cs), cid=cid))
            if cs:
                combats[cid] = cs
                wait = ini_wait(cs)          # «Бой!» висит, пока все не впишут инициативу (static/fx-table.js)
                if wait:
                    out["ini_wait"].append(wait)
    for rd in db.execute("SELECT d.rest_id, d.character_id, ch.name, ch.owner_id FROM rest_dice d JOIN rests r ON r.id = d.rest_id"
                         " JOIN characters ch ON ch.id = d.character_id WHERE r.status = 'open' AND d.done = 0"):
        if rd["owner_id"] == uid:
            out.setdefault("notices", []).append({
                "key": f"rest-{rd['rest_id']}-{rd['character_id']}", "icon": "☕", "title": "Короткий отдых",
                "text": f"{rd['name']}: можно потратить кости хитов и восстановить хиты.",
                "url": url_for("rest_dice", rid=rd["rest_id"], chid=rd["character_id"]), "button": "Открыть"})
    if not admin:
        out.setdefault("notices", []).extend(downtime_notices(uid))       # простой: выбрать занятия, бросить кости (turntables/downtime.py)
    for lu in db.execute("SELECT l.id, l.from_level, l.target, l.character_id, ch.name, ch.owner_id FROM levelups l JOIN characters ch"
                         " ON ch.id = l.character_id WHERE " + LEVELUP_LIVE):
        if lu["owner_id"] == uid and lu["target"]:       # герой догоняет стартовый уровень: одно окно на всю цепочку, без заставки
            out.setdefault("notices", []).append({
                "key": f"lu-to-{lu['character_id']}-{lu['target']}", "icon": "⬆", "title": f"Повышение до {lu['target']} уровня",
                "text": f"{lu['name']}: {lu['from_level']} → {lu['target']}. Кампания начинается с {lu['target']} уровня.",
                "url": url_for("levelup", lid=lu["id"]), "button": "Открыть"})
        elif lu["owner_id"] == uid:
            out.setdefault("notices", []).append({
                "key": f"lu-{lu['id']}", "icon": "⬆", "title": "Новый уровень!",
                "fx": {"name": lu["name"], "from": lu["from_level"], "to": lu["from_level"] + 1},
                "text": f"Мастер повысил уровень: {lu['name']}, {lu['from_level']} → {lu['from_level'] + 1}.",
                "url": url_for("levelup", lid=lu["id"]), "button": "Открыть"})
    if not admin:
        my_cids = sorted({c["id"] for c in camps} | member_campaign_ids(uid))
        if my_cids:
            for s in db.execute(
                    "SELECT s.id, s.number FROM sessions s JOIN campaigns c ON c.id = s.campaign_id WHERE s.status = 'finished'"
                    " AND c.sandbox_user IS NULL AND s.finished_at >= datetime('now', 'localtime', '-3 days')"
                    " AND s.campaign_id IN (%s) AND NOT EXISTS (SELECT 1 FROM session_ratings r WHERE r.session_id = s.id AND r.user_id = ?)"
                    " ORDER BY s.id DESC LIMIT 1" % ",".join("?" * len(my_cids)), [*my_cids, uid]):
                out.setdefault("notices", []).append({
                    "key": f"rate-{s['id']}", "icon": "⭐", "title": f"Как прошла сессия {s['number']}?",
                    "text": "Оцените вечер одним касанием. Мастеру важно знать, как вам игралось.",
                    "url": url_for("session_rate", sid=s["id"]), "button": "Оценить"})
    seen_cids = sorted({c["id"] for c in camps} | (set() if admin else member_campaign_ids(uid)))
    out["fx"] = fx_rows(db.execute(
        "SELECT * FROM fx_events WHERE created_at >= datetime('now', 'localtime', ?) AND kind NOT LIKE 'tv-%%'"
        " AND campaign_id IN (%s)"
        % ",".join("?" * len(seen_cids)) + FX_MOMENT_SQL + " ORDER BY id", [f"-{FX_TTL} seconds"] + seen_cids).fetchall(), admin, combats, uid=uid) if seen_cids else []
    if admin:          # день пути Мастер ведёт в своём окне: сцена «Отряд в пути» — столу, а не ему
        out["fx"] = [e for e in out["fx"] if not (e.get("data") or {}).get("road")]
    out["rest"] = rest_live(seen_cids, uid, admin)                    # короткий отдых: кто ещё тратит кости хитов
    out["intro"] = intro_live(seen_cids, "gm" if admin else "pl")      # вступление сессии: static/intro.js
    out["factions"] = factions_live(seen_cids)                       # плашка «Отношение изменилось»: turntables/factions.py, static/factions-tv.js
    out["calm"] = calm_live(seen_cids)                               # «Тихая сессия»: turntables/calm.py, static/calm.js
    out["music"] = music_payload("gm" if admin else "pl")             # фоновая музыка: turntables/music.py, static/music.js
    out["handout"] = None if admin else live_handout(uid, sorted({c["id"] for c in camps} | member_campaign_ids(uid)))
    if admin:
        out["boss"] = boss_live(seen_cids)          # босс на пороге фазы: карточка Мастеру (turntables/boss_phases.py, static/boss-phases.js)
    out["hero_cards"] = hero_cards_live(seen_cids, uid, admin)        # раскрытый герой: карточка на весь экран (static/hero-reveal.js)
    out["message"] = None if admin else live_message(uid, sorted({c["id"] for c in camps} | member_campaign_ids(uid)))
    out["rolls"] = [] if admin else live_rolls(uid)
    if not admin:
        out["prompts"] += group_saves_live(uid)        # спасброски по области: окно у героя-цели
        out["prompts"] += reactions_live(uid)          # «Использовать реакцию?» / «Контрзаклинание?»
        out["prompts"] += wild_live(uid)               # волна дикой магии: к20, на 1 — к100
        out["prompts"] += item_prompts_live(uid)       # предметы: восстановление зарядов, разрушение, сбор боеприпасов
        out["prompts"] += hero_notices_live(uid)       # карточки «Недугов»: яд подействовал, болезнь прошла
    out["prompts"] += poison_live(uid, admin, seen_cids)          # спасброски от яда: за врагов — Мастеру, за героя — его игроку
    if not admin:
        rest_day_live(uid, out)                    # «Что дал отдых»: своё окно утром (turntables/rest_day.py, static/rest-day.js)
    out["toasts"] = []
    for t in db.execute("SELECT * FROM toasts WHERE user_id = ? AND dismissed = 0 ORDER BY id", (uid,)):
        left = TOAST_TTL - (datetime.now() - datetime.strptime(t["created_at"], "%Y-%m-%d %H:%M:%S")).total_seconds()
        if left > 0:
            out["toasts"].append({"id": t["id"], "text": t["text"], "url": t["url"], "left": int(left)})
    out["boons"] = boons_live(uid)          # дары, которые герой ещё не видел: сцена (turntables/boons.py, static/boon-scene.js)
    out["torn"] = torn_live(seen_cids, uid, admin)                # «Карта по кускам»: новый обрывок и собранная карта (turntables/torn_map.py, static/torn.js)
    out["contracts"] = contracts_live(seen_cids, uid, admin)      # договоры: лист на подпись и сцены (turntables/contracts.py, static/contracts.js)
    out["brk"] = [b for b in (session_break(c, uid) for c in sorted({c["id"] for c in camps} | (set() if admin else member_campaign_ids(uid)))) if b]
    out["brk_nudge"] = break_nudges() if admin else []
    out["vote"] = party_vote_live(seen_cids, uid, admin)      # голосование отряда: turntables/party_vote.py, static/vote.js
    out["books"] = books_live(seen_cids, uid, admin)          # книги: номер правки и кто читает — turntables/books.py, static/books.js
    out["rulings"] = rulings_mod.live(admin)       # «Не по правилам»: счётчик ⚠ и тост пачкой (static/rulings.js)
    out["csrf"] = csrf_token()
    return out


@app.route("/campaign/<int:cid>/combat/econ", methods=["POST"])
@login_required
def combat_econ(cid):
    """Игрок отмечает потраченное действие, бонусное действие или реакцию своего героя — в любой момент боя,
    в том числе в чужой ход (реакция: атака по возможности, «Щит»…). Мастер делает то же в своей таблице боя."""
    c = get_campaign(cid)
    db = get_db()
    cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    slot = request.form.get("slot")
    row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (int_field("cb", 0, 0, 10**9), cb["id"])).fetchone() if cb else None
    if row is None or slot not in dict((k, n) for k, _, n in ECON):
        abort(404)
    owner = db.execute("SELECT owner_id FROM characters WHERE id = ?", (row["ref_id"],)).fetchone() if row["kind"] == "pc" else None
    if row["kind"] == "npc" and not is_admin():          # напарник: отмечает игрок, который его ведёт
        who = subject_by_key(f"npc:{row['ref_id']}", cid, Snapshot())
        if not can_act_key(f"npc:{row['ref_id']}", c) or not who or tracker.current_hp(who[0], who[1]) == 0:
            abort(403)
    elif not is_admin():
        if not (owner and owner["owner_id"] == current_user()["id"] and players_can_act(c)):
            abort(403)
        ch = get_character(row["ref_id"])
        if tracker.current_hp(load_char_state(ch["id"]), char_ctx(ch)) == 0:
            abort(403, "Персонаж без сознания и не может действовать.")
    econ = json.loads(row["econ"] or "{}")
    if slot == "reaction" and not econ.get(slot) and not is_admin():
        ban = reaction_ban(row_key(row))
        if ban:
            flash(f"Реакций сейчас нет: {ban}.", "error")
            return {"ok": False} if request.headers.get("X-Requested-With") == "fetch" else redirect(url_for("party", cid=cid) + "#combat")
    econ[slot] = not econ.get(slot)
    db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
    if slot == "reaction" and econ[slot]:
        if veiled(cid, row_key(row)):          # спрятан на поле: о его реакции знает только Мастер
            log_event(cid, f"{row['name']} тратит реакцию", kind="combat", gm_only=True)
        else:          # НПС — под тем именем, под которым его знают игроки
            name = db.execute("SELECT name FROM characters WHERE id = ?", (row["ref_id"],)).fetchone()["name"] if owner else veiled_name(cid, row_key(row), row["name"])
            log_event(cid, f"{name} тратит реакцию", kind="combat")
    else:
        bump(cid)
    db.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return {"ok": True}
    return redirect(url_for("party", cid=cid) + "#combat")


@app.route("/lab/")
@app.route("/lab/<path:name>")
@login_required
def animation_lab(name="index.html"):
    """Лаборатория анимаций (animation-lab/): те же static/fx.js и fx.css, что и в игре, на вымышленных данных."""
    prefs = ui_prefs()
    lab_ui = {"theme": prefs["theme"], "theme_base": prefs["theme_base"],
              "custom": prefs["custom"], "custom_on_accent": prefs.get("custom_on_accent"), "custom_scheme": prefs.get("custom_scheme"),
              "csrf": csrf_token(), "themes": prefs["themes"], "style": prefs["style"], "font": prefs["font"], "scale": prefs["scale"],
              "font_roles_css": prefs["font_roles_css"], "font_extra": prefs["font_extra"],
              "style_css": asset("styles/" + prefs["style"] + ".css"), "font_css": asset("fonts/style-" + prefs["style"] + ".css")}
    if name == "themes.html":
        # на этой странице шрифты ролей подключает сам шаблон (_font_roles.html), лаборатории их дублировать не надо
        return render_template("lab_appearance.html", lab_ui=dict(lab_ui, font_roles_css="", font_extra=[]), custom_colors=CUSTOM_COLORS)
    folder = os.path.join(BASE_DIR, "animation-lab")
    if name.endswith(".html") and "/" not in name and "\\" not in name and os.path.isfile(os.path.join(folder, name)):
        # Ссылки ../static/… получают версию, как на сайте: иначе service worker вечно отдаёт старый файл.
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            html = f.read()
        if name == "ritual.html":
            # участники репетиции: свои имена человека (у Мастера — задуманные им), недостающие — случайные
            lab_ui = dict(lab_ui, ritual_names=ritual_live.sample_names(get_db(), current_user(), 8))
            # этапы комнаты ожидания — главы настоящего туториала, как их покажет телевизор
            lab_ui = dict(lab_ui, ritual_path=ritual_live.lab_path(TUTORIAL_PLAYER))
        if name == "ritual.html" and current_user()["is_admin"]:
            # репетиция ритуала у Мастера: его начерченные знаки (их выбирают и для настоящего сбора) и ссылка на черчение
            lab_ui = dict(lab_ui, ritual_signs=ritual_live.drawn_signs(get_db()), ritual_admin=url_for("ritual_admin"))
        if name == "zero.html":
            # репетиция нулевой сессии: классы и расы — как на странице записок игрока (планшет репетиции, свои записки)
            lab_ui = dict(lab_ui, zero_options=zero_flow.options())
        config = json.dumps(lab_ui, ensure_ascii=False).replace("</", r"<\/")
        html = html.replace('<script src="chrome.js"></script>',
                            '<script>window.LAB_UI = ' + config + ';</script><script src="chrome.js"></script>', 1)
        html = re.sub(r'(["\'])\.\./static/([^"\'?#]+)\1', lambda m: m.group(1) + asset(m.group(2)) + m.group(1), html)
        resp = app.response_class(html, mimetype="text/html")
    else:
        resp = send_from_directory(folder, name)
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/toast/<int:tid>/dismiss", methods=["POST"])
@login_required
def toast_dismiss(tid):
    db = get_db()
    db.execute("UPDATE toasts SET dismissed = 1 WHERE id = ? AND user_id = ?", (tid, current_user()["id"]))
    # заодно убираем давно истёкшие
    db.execute("DELETE FROM toasts WHERE created_at < datetime('now', 'localtime', '-1 day')")
    db.commit()
    return {"ok": True}


def add_enemy_group(db, combat_id, get, pos):
    """Добавляет в бой группу врагов из полей окна «+ Враги». get(поле) — чтение формы (request.form.get
    или словарь из очереди врагов при начале боя). Возвращает (сколько добавлено, строка для лога, строка для Мастера)."""
    def num(v):
        try:
            return int(str(v).strip())
        except (TypeError, ValueError):
            return None

    mon = bestiary.get(get("enemy_ref") or "", db)
    typed = " ".join((get("enemy_name") or "").split())[:75]
    picked = " ".join((get("enemy_pick") or "").replace("★", "").split())[:75]
    if mon is None and (picked or typed):      # название без выбора из списка — ищем точное совпадение
        want = bestiary.fold(picked or typed)
        mon = next((bestiary.get(p["ref"], db) for p in bestiary.picker(db)
                    if bestiary.fold(p["name"]) == want), None)
    if mon and typed.lower() == mon["name"].lower():
        typed = ""
    name = typed or (bestiary.table_name(mon) if mon else picked) or "Враг"
    n = max(1, min(20, num(get("enemy_count")) or 1))
    std = mon["hp"] if mon else None
    custom = get("hp_mode") == "custom" or not mon
    hps = []
    for i in range(n):
        v = num(get(f"enemy_hp_{i + 1}")) if custom else None
        if custom and v is None:
            v = num(get("enemy_hp"))
        hps.append(v if v is not None and v > 0 else std)
    ref = bestiary.ref_of(mon) if mon else ""
    for i in range(n):
        eid = db.execute("INSERT INTO combatants (combat_id, kind, name, hp, hp_max, position, monster, ac)"
                         " VALUES (?, 'enemy', ?, ?, ?, ?, ?, ?)",
                         (combat_id, f"{name} {i + 1}" if n > 1 else name, hps[i], hps[i], pos + i, ref,
                          mon["ac"] if mon else None)).lastrowid
        bossy = boss_attach(eid, get("enemy_boss"), ref, n == 1)          # «Фазы босса» (turntables/boss_phases.py)
    gm = None
    if mon:
        gm = (f"{typed or mon['name']}: хиты " + ", ".join(str(h) if h is not None else "?" for h in hps)
              + (" (стандартные)" if not custom else " (свои)") + f", КД {mon['ac']}")
    if bossy:
        gm = f"{gm}. {bossy}" if gm else bossy
    return n, f"В бой вступает: {name}" + (f" ×{n}" if n > 1 else ""), gm


@app.route("/campaign/<int:cid>/combat", methods=["GET", "POST"])
@login_required
def combat(cid):
    c = my_campaign(cid)
    if request.method == "GET":   # фрагмент для автообновления у игроков
        return render_template("_combat.html", c=c, combat=combat_state(cid),
                               **conds_for(cid))
    if not is_admin():
        abort(403)
    db = get_db()
    if not db.in_transaction:                # до чтения: удар игрока в ту же секунду не потеряется
        db.execute("BEGIN IMMEDIATE")
    action = request.form.get("action", "save")
    cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    snap = Snapshot().combat(cid)

    def to_int(v):
        try:
            return int(str(v).strip())
        except (TypeError, ValueError):
            return None

    if action == "start" and cb is None:
        pc_ids = {int(x) for x in request.form.getlist("pc") if x.isdigit()}
        npc_ids = {int(x) for x in request.form.getlist("npc") if x.isdigit()}
        pcs = [ch for ch in load_characters("c.campaign_id = ?", (cid,)) if ch["id"] in pc_ids]
        npcs = [r for r in db.execute("SELECT * FROM npcs WHERE campaign_id = ? ORDER BY name COLLATE NOCASE",
                                      (cid,)).fetchall() if r["id"] in npc_ids]
        try:     # враги, набранные в окне начала боя (очередь собирает live.js)
            enemies = [e for e in json.loads(request.form.get("enemies") or "[]") if isinstance(e, dict)][:20]
        except ValueError:
            enemies = []
        if not pcs and not npcs and not enemies:
            flash("Отметьте хотя бы одного участника боя.", "error")
            return redirect(url_for("party", cid=cid) + "#combat")
        limit = to_int(request.form.get("turn_limit"))
        cb_id = db.execute("INSERT INTO combats (campaign_id, updated_at, started_at, turn_limit, turn_started) VALUES (?, ?, ?, ?, ?)",
                           (cid, now(), now(), limit if limit in TURN_LIMITS else 0, now())).lastrowid
        pos = 0
        for ch in pcs:   # хиты персонажей живут в самом персонаже (трекер), а не в бою
            db.execute("INSERT INTO combatants (combat_id, kind, ref_id, name, position)"
                       " VALUES (?, 'pc', ?, ?, ?)", (cb_id, ch["id"], ch["name"], pos))
            pos += 1
        for n in npcs:
            hp = to_int(json.loads(n["data"] or "{}").get("hp"))
            db.execute("INSERT INTO combatants (combat_id, kind, ref_id, name, hp, hp_max, position)"
                       " VALUES (?, 'npc', ?, ?, ?, ?, ?)", (cb_id, n["id"], n["name"], hp, hp, pos))
            pos += 1
        pub_notes, gm_notes = [], []
        for e in enemies:
            added, pub, gm = add_enemy_group(db, cb_id, lambda k, e=e: None if e.get(k) is None else str(e[k]), pos)
            pos += added
            pub_notes.append(pub)
            if gm:
                gm_notes.append(gm)
        nameless = [n["name"] for n in npcs if npc_display(n) != n["name"]]      # игроки не знают имени: в общую строку не идёт, как при бое с поля
        names = [ch["name"] for ch in pcs] + [n["name"] for n in npcs if n["name"] not in nameless]
        if nameless:
            gm_notes.append("В бою с начала: " + ", ".join(nameless) + (" — игроки этого имени не знают" if len(nameless) == 1 else " — игроки этих имён не знают"))
        surprised = combat_start_hook(cid, cb_id, request.form, enemies)       # застигнутые врасплох, логово
        pal_join(cid, cb_id, request.form.get("pals_turn"))                    # напарники «сразу после своего игрока»
        if surprised:
            pub_notes.append("Застигнуты врасплох: " + ", ".join(surprised))
        log_event(cid, ["⚔ Бой начат" + (": " + ", ".join(names) if names else "")] + pub_notes,
                  kind="combat", undo=snap.dump())
        if gm_notes:
            log_event(cid, gm_notes, kind="combat", gm_only=True)
        db.commit()
        return redirect(url_for("party", cid=cid) + "#combat")
    if cb is None:
        return redirect(url_for("party", cid=cid))
    if action == "end":
        end_combat_ac(cid, snap)
        ended = combat_end_data(cid, cb)        # плашки сцены «Бой окончен»: пока бой ещё есть
        award = combat_end_hook(cid, cb)        # режим опыта «начисление»: «Раздать опыт» побеждённых
        items_after_combat(cid, cb)             # «Подобрать половину боеприпасов»
        finish_combat_report(cid, cb)
        clock = combat_time(cid, cb, snap)      # часы мира идут вперёд на длину боя (turntables/clock_effects.py)
        db.execute("DELETE FROM combats WHERE id = ?", (cb["id"],))
        log_event(cid, [f"⚔ Бой завершён (раундов: {cb['round']})"] + ground_left(cid, cb) + clock, kind="combat", undo=snap.dump())
        fx_event(cid, "combat-end", **ended)
        db.commit()
        flash("Бой завершён.", "ok")
        if award:
            return redirect(url_for("xp_give", cid=cid))
        return redirect(url_for("party", cid=cid))

    # сохранение инициативы и хитов — только полей, которые Мастер изменил сам (turntables/table_seen.py).
    # В поле хитов: «-7» — урон, «+5» — лечение, «12» — точное значение.
    # Урон идёт через трекер: временные хиты, проверка концентрации, 0 хитов — всё по правилам.
    chars = {c["id"]: c for c in load_characters("c.campaign_id = ?", (cid,))}
    npc_names = {r["id"]: r["name"] for r in db.execute("SELECT id, name FROM npcs WHERE campaign_id = ?", (cid,))}
    rows = db.execute("SELECT * FROM combatants WHERE combat_id = ?", (cb["id"],)).fetchall()
    pc_notes, gm_notes = [], []
    ini_changes, waited, ini_first = [], ini_missing(cb["id"]), []
    seen = table_seen.Seen(request.form)
    late = action in ("next", "prev") and seen.turn_passed(cb, combat_order(cb["id"]))
    if late:          # ход уже сменился (игрок закончил его сам): второй раз не передаём, следующего не пропускаем
        action = "save"
    for r in rows:
        if not seen.has(r["id"]):   # строки не было в отправленной форме — не трогаем
            continue
        ini_raw = seen.changed("ini", r["id"])
        new_ini = to_int(ini_raw) if ini_raw is not None else r["initiative"]
        if new_ini != r["initiative"]:
            disp = r["name"] if r["kind"] != "npc" else npc_names.get(r["ref_id"], r["name"])
            if r["kind"] == "pc" and r["ref_id"] in chars:
                disp = chars[r["ref_id"]]["name"]
            ini_changes.append(f"{disp} {new_ini if new_ini is not None else '—'}")
            if r["kind"] == "pc" and r["initiative"] is None:
                ini_first.append(r["ref_id"])
            db.execute("UPDATE combatants SET initiative = ? WHERE id = ?", (new_ini, r["id"]))
        max_raw = seen.changed("hpmax", r["id"]) if r["kind"] != "pc" else None
        if max_raw is not None:
            hp_max = to_int(max_raw)
            if hp_max != r["hp_max"]:
                db.execute("UPDATE combatants SET hp_max = ? WHERE id = ?", (hp_max, r["id"]))
                r = db.execute("SELECT * FROM combatants WHERE id = ?", (r["id"],)).fetchone()
        subj = combatant_subject(r, chars, npc_names, snap)
        if not subj:
            continue
        st, ctx, save, gm = subj
        hp_raw = seen.changed("hp", r["id"])
        touched = hp_raw is not None
        hp_raw = (hp_raw or "").replace("−", "-")
        notes = gm_notes if gm else pc_notes
        val = to_int(hp_raw)
        if hp_raw[:1] == "-" and val is not None:
            tracker.apply(st, ctx, _OpForm(op="damage", n=-val), notes)
        elif hp_raw[:1] == "+" and val is not None:
            tracker.apply(st, ctx, _OpForm(op="heal", n=val), notes)
        elif val is not None and val != tracker.current_hp(st, ctx):
            tracker.apply(st, ctx, _OpForm(op="set_hp", n=val), notes)
        elif touched and hp_raw == "" and r["kind"] != "pc":
            st["hp"] = None
        if touched or max_raw is not None:
            save()
        if r["kind"] != "pc":
            check_defeat(db, cb, r["id"], st, ctx, -val if hp_raw[:1] == "-" and val is not None else None)

    band_ini(cb, request.form, ini_changes)          # одна инициатива на отряд (turntables/boon_band.py)

    def subject_by_id(combatant_id):
        r = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (combatant_id, cb["id"])).fetchone()
        return combatant_subject(r, chars, npc_names, snap) if r else None

    if action.startswith(("fx:", "conc_ok:", "conc_fail:")):
        name, _, target = action.partition(":")
        subj = subject_by_id(to_int(target))
        if subj:
            st, ctx, save, gm = subj
            notes = gm_notes if gm else pc_notes
            if name == "fx":
                fx = table_seen.SeenEffects(request.form)       # пишем только то, что Мастер изменил в окне
                tracker.set_effects(st, ctx, fx.conds(st), fx.exhaustion(st), notes)
                st["temp"] = fx.temp(st)
                conc = fx.conc(st)
                spell, conc_rounds = conc or ("", None)
                if conc is None:
                    pass
                elif spell and (not st["conc"] or st["conc"]["spell"] != spell):
                    tracker.start_concentration(st, ctx, spell, conc_rounds, notes)
                elif spell and st["conc"]:
                    st["conc"]["rounds"] = conc_rounds
                    if st["conc"]["rounds"] and st["conc"]["rounds"] > (st["conc"].get("of") or 0):
                        st["conc"]["of"] = st["conc"]["rounds"]
                elif not spell and st["conc"]:
                    notes.append(f"{ctx.name}: концентрация на «{st['conc']['spell']}» завершена.")
                    st["conc"], st["conc_check"] = None, None
            else:
                tracker.apply(st, ctx, _OpForm(op=name, roll=request.form.get("roll"), total=request.form.get("total")), notes)
            save()
    turn, rnd = cb["turn"], cb["round"]
    count = db.execute("SELECT COUNT(*) FROM combatants WHERE combat_id = ?", (cb["id"],)).fetchone()[0]
    pos = (db.execute("SELECT MAX(position) FROM combatants WHERE combat_id = ?", (cb["id"],)).fetchone()[0] or 0) + 1
    prompts = combat_prompts(cb)
    if action == "save" and ini_changes:
        queue_first_turn(prompts, cb, rows, chars, npc_names)
    if action == "next" and count:          # конец хода (всей группы героев), поверженные пропускаются (turn_panel.py)
        turn, rnd = turn_advance(cb, turn, rnd, prompts, chars, npc_names, snap, pc_notes, gm_notes)
    elif action == "prev" and count:
        turn, rnd = step_turn(combat_order(cb["id"]), min(turn, count - 1), rnd, -1, lambda: None)
    elif action == "auto_defeat":
        on = 1 if request.form.get("auto_defeat") else 0
        db.execute("UPDATE combats SET auto_defeat = ? WHERE id = ?", (on, cb["id"]))
        gm_notes.append("Автоматическое добивание " + ("включено" if on else "выключено"))
    elif action.startswith("defeat:"):          # Мастер отмечает павшим вручную (финал — запасной вариант «когти»)
        row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (to_int(action[7:]), cb["id"])).fetchone()
        if row and row["kind"] != "pc" and defeated_info(row) is None:
            subj = combatant_subject(row, chars, npc_names, snap)
            if subj:
                st, ctx, save, gm = subj
                if ctx.gate:
                    ctx.gate.die()          # Мастер объявил врага павшим: фазы больше не держат
                tracker.apply(st, ctx, _OpForm(op="set_hp", n=0), gm_notes)
                save()
            mark_defeated(db, row, None, None)
            gm_notes.append(f"{npc_names.get(row['ref_id'], row['name']) if row['kind'] == 'npc' else row['name']} повержен")
    elif action.startswith("revive:"):          # «Вернуть в бой»: хиты вернуть, метку снять
        row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (to_int(action[7:]), cb["id"])).fetchone()
        if row and defeated_info(row) is not None:
            hp = max(1, to_int(request.form.get(f"rv_{row['id']}")) or 1)
            db.execute("UPDATE combatants SET defeated = '' WHERE id = ?", (row["id"],))
            subj = combatant_subject(db.execute("SELECT * FROM combatants WHERE id = ?", (row["id"],)).fetchone(), chars, npc_names, snap)
            if subj:
                st, ctx, save, gm = subj
                tracker.apply(st, ctx, _OpForm(op="set_hp", n=hp), gm_notes)
                save()
            gm_notes.append(f"{npc_names.get(row['ref_id'], row['name']) if row['kind'] == 'npc' else row['name']} возвращается в бой ({hp} хитов)")
    elif action == "timer_set":
        lim = to_int(request.form.get("turn_limit"))
        lim = lim if lim in TURN_LIMITS else 0
        db.execute("UPDATE combats SET turn_limit = ?, turn_started = ?, turn_hold = -1 WHERE id = ?", (lim, now(), cb["id"]))
        gm_notes.append(f"Таймер хода: {lim} с" if lim else "Таймер хода выключен")
    elif action == "timer_reset":
        db.execute("UPDATE combats SET turn_started = ?, turn_hold = -1 WHERE id = ?", (now(), cb["id"]))
    elif action == "timer_pause":
        tm = turn_timer(cb)
        if tm and tm["paused"]:       # продолжить с остатка
            back = datetime.now() - timedelta(seconds=tm["limit"] - tm["left"])
            db.execute("UPDATE combats SET turn_started = ?, turn_hold = -1 WHERE id = ?", (back.strftime("%Y-%m-%d %H:%M:%S"), cb["id"]))
        elif tm:
            db.execute("UPDATE combats SET turn_hold = ? WHERE id = ?", (tm["left"], cb["id"]))
    elif action.startswith("econ:"):
        _, cbid, slot = action.split(":")
        row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (to_int(cbid), cb["id"])).fetchone()
        if row and slot in dict((k, n) for k, _, n in ECON):
            econ = json.loads(row["econ"] or "{}")
            econ[slot] = not econ.get(slot)
            db.execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
    elif action.startswith("remove:"):
        gone = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (to_int(action[7:]), cb["id"])).fetchone()
        if gone:
            disp = chars[gone["ref_id"]]["name"] if gone["kind"] == "pc" and gone["ref_id"] in chars else \
                npc_names.get(gone["ref_id"], gone["name"]) if gone["kind"] == "npc" else gone["name"]
            (gm_notes if gone["kind"] != "pc" else pc_notes).append(f"{disp} выходит из боя")
        db.execute("DELETE FROM combatants WHERE id = ? AND combat_id = ?", (to_int(action[7:]), cb["id"]))
    elif action == "add_ref":
        kind, _, ref = request.form.get("ref", "").partition(":")
        ref = to_int(ref)
        if kind == "pc":
            ch = chars.get(ref)
            if ch:
                db.execute("INSERT INTO combatants (combat_id, kind, ref_id, name, position)"
                           " VALUES (?, 'pc', ?, ?, ?)", (cb["id"], ch["id"], ch["name"], pos))
                pc_notes.append(f"{ch['name']} вступает в бой")
                turn = band_join(cid, turn)          # отряд, который ждал его вне боя (turntables/boon_band.py)
        elif kind == "npc":
            n = db.execute("SELECT * FROM npcs WHERE id = ? AND campaign_id = ?", (ref, cid)).fetchone()
            if n:
                hp = to_int(json.loads(n["data"] or "{}").get("hp"))
                db.execute("INSERT INTO combatants (combat_id, kind, ref_id, name, hp, hp_max, position)"
                           " VALUES (?, 'npc', ?, ?, ?, ?, ?)", (cb["id"], n["id"], n["name"], hp, hp, pos))
                gm_notes.append(f"{n['name']} (НПС) вступает в бой")
                pal_join(cid, cb["id"])
    elif action == "add_enemy":
        _, pub, gm = add_enemy_group(db, cb["id"], request.form.get, pos)
        pc_notes.append(pub)
        if gm:
            gm_notes.append(gm)
    alive = {r[0] for r in db.execute("SELECT id FROM combatants WHERE combat_id = ?", (cb["id"],))}
    prompts = [p for p in prompts if p["cb"] in alive]
    db.execute("UPDATE combats SET turn = ?, round = ?, updated_at = ?, events = ? WHERE id = ?",
               (turn, rnd, now(), json.dumps(with_hurt_saves(prompts), ensure_ascii=False), cb["id"]))
    if action in ("next", "prev"):       # у нового хода таймер идёт заново
        db.execute("UPDATE combats SET turn_started = ?, turn_hold = -1 WHERE id = ?", (now(), cb["id"]))
    if ini_changes:
        pal_follow(cb["id"])
        ini_done(cid, cb, waited)
        pc_notes.insert(0, "Инициатива: " + ", ".join(ini_changes))
        subclass_triggers.rolled_initiative(ini_first, chars, snap, pc_notes)          # «Второй шанс» снова готов
    if action in ("next", "prev"):
        cs = combat_state(cid)
        who = cs["current"]["name"] if cs and cs["current"] else "—"
        if cs and cs["current"] and cs["current"].get("hidden"):
            who = "Кто-то"            # спрятанный участник: игроки не узнают, чей ход
        pc_notes.insert(0, (f"— Раунд {rnd} — " if rnd != cb["round"] else "") + f"Ход: {who}")
    undo = snap.dump()
    if pc_notes:
        log_event(cid, pc_notes, kind="combat", undo=undo)
        undo = None
    if gm_notes:
        log_event(cid, gm_notes, kind="combat", gm_only=True, undo=undo)
    bump(cid)
    db.commit()
    if late:
        cs = combat_state(cid)
        names = cs.get("acting_names") or [e["name"] for e in cs["acting"]]
        note = f"Ход уже сменился: сейчас ходит {names[0]}{f' и ещё {len(names) - 1}' if len(names) > 1 else ''}." if names else "Ход уже сменился."
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True, "note": note}
        flash(note, "info")
    return redirect(url_for("party", cid=cid) + "#combat")


def combat_back(cid):
    if request.headers.get("X-Requested-With") == "fetch":
        return {"ok": True}
    return redirect(url_for("party", cid=cid) + "#combat")


@app.route("/campaign/<int:cid>/combat/initiative", methods=["POST"])
@login_required
def combat_initiative(cid):
    """Инициатива: Мастер — любым участникам (поля ini_<id>), игрок — своему герою, если ему разрешено вносить данные."""
    c = get_campaign(cid)
    db = get_db()
    cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    if cb is None:
        return combat_back(cid)
    rows = {r["id"]: r for r in db.execute("SELECT * FROM combatants WHERE combat_id = ?", (cb["id"],))}
    chars = {ch["id"]: ch for ch in load_characters("c.campaign_id = ?", (cid,))}
    npc_rows = {r["id"]: r for r in db.execute("SELECT * FROM npcs WHERE campaign_id = ?", (cid,))}
    snap = Snapshot().combat(cid)
    changes, waited, first = [], ini_missing(cb["id"]), []
    hid, unseen = hidden_combatants(cid), []         # спрятанные на поле: их инициатива — отдельной строкой только Мастеру
    for key, raw in request.form.items():
        if not key.startswith("ini_") or not key[4:].isdigit():
            continue
        r = rows.get(int(key[4:]))
        try:
            v = max(-20, min(60, int(str(raw).strip().replace("−", "-"))))
        except ValueError:
            continue
        if r is None:
            continue
        if not can_roll_for(r, c, chars):
            abort(403)
        if v == r["initiative"]:
            continue
        if r["kind"] == "pc" and r["initiative"] is None:
            first.append(r["ref_id"])
        db.execute("UPDATE combatants SET initiative = ? WHERE id = ?", (v, r["id"]))
        name = chars[r["ref_id"]]["name"] if r["kind"] == "pc" and r["ref_id"] in chars else \
            npc_display(npc_rows[r["ref_id"]]) if r["kind"] == "npc" and r["ref_id"] in npc_rows else r["name"]
        roll = (request.form.get(f"roll_{r['id']}") or "").strip()
        if r["id"] in hid and r["kind"] == "npc" and r["ref_id"] in npc_rows:
            name = npc_rows[r["ref_id"]]["name"]
        (unseen if r["id"] in hid else changes).append(f"{name} {v}" + (f" (к20: {roll})" if roll.isdigit() else ""))
    if changes or unseen:
        pal_follow(cb["id"])                 # напарник «сразу после своего игрока» — с той же инициативой
        prompts = combat_prompts(cb)
        npc_names = {nid: r["name"] for nid, r in npc_rows.items()}
        queue_first_turn(prompts, cb, rows.values(), chars, npc_names)
        db.execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps(prompts, ensure_ascii=False), cb["id"]))
        back = []
        subclass_triggers.rolled_initiative(first, chars, snap, back)          # «Второй шанс» снова готов
        if changes:
            log_event(cid, ["Инициатива: " + ", ".join(changes)] + back, kind="combat", undo=snap.dump())
        if unseen:
            log_event(cid, ["Инициатива спрятанных: " + ", ".join(unseen)] + ([] if changes else back), kind="combat", gm_only=True,
                      undo=None if changes else snap.dump())
        ini_done(cid, cb, waited)            # вписал последний — всем порядок ходов
        db.commit()
    return combat_back(cid)


@app.route("/campaign/<int:cid>/combat/prompt", methods=["POST"])
@login_required
def combat_prompt(cid):
    """Ответ на ждущий бросок: спасбросок от смерти (выпавшее на к20) или повторный спасбросок (выдержал/провалил)."""
    db = get_db()
    # Игрок и Мастер могут прислать ответ одновременно. Второй увидит уже снятый запрос.
    db.execute("BEGIN IMMEDIATE")
    c = get_campaign(cid)
    cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    prompts = combat_prompts(cb) if cb else []
    p = next((x for x in prompts if x["id"] == request.form.get("pid")), None)
    if p is None:          # уже ответили (например, Мастер с другого устройства)
        return combat_back(cid)
    row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (p["cb"], cb["id"])).fetchone()
    chars = {ch["id"]: ch for ch in load_characters("c.campaign_id = ?", (cid,))}
    npc_names = {r["id"]: r["name"] for r in db.execute("SELECT id, name FROM npcs WHERE campaign_id = ?", (cid,))}
    if row is not None and not can_roll_for(row, c, chars):
        abort(403)
    snap = Snapshot().combat(cid)
    notes, gm, held = [], True, None
    subj = combatant_subject(row, chars, npc_names, snap) if row is not None else None
    result = request.form.get("result")
    if subj and result != "skip":
        st, ctx, save, gm = subj
        if p["type"] == "death":
            if tracker.turn_hints(st, ctx, "start")["death"]:
                roll = request.form.get("roll", type=int)
                if roll is None or not 1 <= roll <= 20:
                    abort(400, "Укажите число от 1 до 20.")
                bonus = request.form.get("bonus", type=int)
                if bonus is None:
                    bonus = (death_save_bonus(chars[row["ref_id"]], chars.values()) if row["kind"] == "pc" else pal_death_bonus(cid, row["ref_id"]))["bonus"]
                tracker.apply(st, ctx, _OpForm(op="death_roll", roll=roll, bonus=bonus), notes)
        elif p.get("cond") in dnd_data.CONDITIONS_BY_ID:
            cname = dnd_data.CONDITIONS_BY_ID[p["cond"]]["name"]
            what = f"{ctx.name}: спасбросок {tracker.SAVE_ABILITIES.get(p['ab'], '')} Сл {p['dc']}"
            tracker.mark_roll(st, "save", request.form.get("roll"), result == "ok")
            sick = contagion.trying(st, p["cond"])
            if sick:                                 # «Заражение»: счёт до трёх (turntables/contagion.py)
                contagion.save(st, ctx, sick, result == "ok", what, notes, ill_proof(chars[row["ref_id"]]) if row["kind"] == "pc" else "")
            elif result == "ok":
                held = next((x.get("conc") for x in st["conditions"] if x["key"] == p["cond"]), None)          # кто держал это состояние концентрацией
                tracker.set_effects(st, ctx, [(x["key"], x["rounds"]) for x in st["conditions"] if x["key"] != p["cond"]],
                                    None, [])
                poison_saved(st, p["cond"])          # от того же яда уходят и остальные состояния
                notes.append(f"{what} выдержан{tracker.check_str(request.form)} — «{cname}» снято.")
            else:
                notes.append(f"{what} провален{tracker.check_str(request.form)} — «{cname}» остаётся.")
        elif str(p.get("cond") or "").startswith("mark:"):          # метка умения со спасброском в конце хода: «Глиф кровопотери»
            m = next((x for x in st.get("marks") or [] if x["id"] == p["cond"][5:]), None)
            if m:
                tracker.mark_roll(st, "save", request.form.get("roll"), result == "ok")
                if result == "ok":
                    subclass_mech.off(st, m.get("src"), {m.get("sp")})
                notes.append(f"{ctx.name}: спасбросок {tracker.SAVE_ABILITIES.get(p['ab'], '')} Сл {p['dc']} {'выдержан' if result == 'ok' else 'провален'}"
                             f"{tracker.check_str(request.form)} — «{p.get('mark', '')}» {'больше не действует' if result == 'ok' else 'действует дальше'}.")
        save()
    elif result == "skip" and not is_admin():
        abort(403)
    over = conc_holds.freed(cid, held, snap) if held else None          # заклинание больше никого не держит — концентрация кончилась
    prompts = [x for x in prompts if x["id"] != p["id"]]
    db.execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps(prompts, ensure_ascii=False), cb["id"]))
    if notes:
        log_event(cid, notes, kind="combat", gm_only=gm, undo=snap.dump())
    else:
        bump(cid)
    if over:
        log_event(cid, over[0], kind="combat", gm_only=over[1])
    db.commit()
    return combat_back(cid)


# --------------------------------------------------------------------------
# Бестиарий (только Мастер): монстры SRD и свои враги
# --------------------------------------------------------------------------
@app.route("/bestiary")
@admin_required
def bestiary_list():
    a = request.args
    # На странице — все существа; не подходящие под фильтр из адреса скрыты, дальше фильтрует скрипт без перезагрузки
    customs, srd = bestiary.search(get_db())
    f_customs, f_srd = bestiary.search(get_db(), a.get("q", ""), a.get("type", ""), a.get("cr_min", ""), a.get("cr_max", ""),
                                        a.get("book", ""))
    shown = {("my", m["id"]) for m in f_customs} | {("srd", m["id"]) for m in f_srd}
    return render_template("bestiary.html", customs=customs, srd=srd, shown=shown, n_customs=len(f_customs),
                           n_srd=len(f_srd), args=a, types=bestiary.TYPE_FILTER, total=len(bestiary.SRD),
                           books=bestiary.books(), book_short=bestiary.monster_books.SHORT, source=bestiary.SOURCE, cr_steps=bestiary.CR_STEPS)


@app.route("/bestiary/picker")
@admin_required
def bestiary_picker():
    return {"monsters": bestiary.picker(get_db())}


@app.route("/spell/<sid>")
@login_required
def spell_view(sid):
    """Страница заклинания справочника: параметры, полное описание со ссылками на другие заклинания."""
    sp = dnd_data.SPELLS_BY_ID.get(sid)
    if sp is None:
        abort(404)
    classes = [c["name"] for c in dnd_data.CLASSES if c["id"] in sp["classes"] and not c.get("off")]
    camp = preferred_campaign() if sp.get("hb") else None
    return render_template("spell.html", sp=sp, classes=classes, hb=homebrew_spells.card(sp, rules_of(camp) if camp else None))


@app.route("/bestiary/m/<ref>")
@login_required
def bestiary_view(ref):
    if not current_user()["is_admin"]:      # игрок пришёл по ссылке из описания заклинания: бестиарий — только Мастеру,
        own = companion_heroes(ref)         # кроме существ, которых призывает или берёт в спутники его собственный герой
        if own:
            return render_template("bestiary_companion.html", sb=dict(bestiary.statblock(bestiary.SRD_BY_ID[ref[4:]]), ref=None), heroes=own)
        return render_template("bestiary_locked.html", m=bestiary.get(ref, get_db()) if ref.startswith("srd:") else None), 403
    if ref.startswith("ph:") and not request.args.get("frag"):          # босс после смены фазы: отдельной страницы у него нет
        return boss_home(ref)
    m = bestiary.get(ref, get_db())
    if m is None:
        abort(404)
    sb = bestiary.statblock(m)
    if request.args.get("frag"):
        return render_template("_statblock.html", sb=sb, frag=True)
    # «Добавить в бой» (10.18): в текущую кампанию Мастера — в идущий бой или в окно начала боя («Отряд» с врагом в очереди)
    from turntables.monsters_plus import passive_perception
    camp, fight = preferred_campaign(), None
    if camp:
        fight = {"party": url_for("party", cid=camp["id"]), "name": campaign_title(camp),
                 "stage": url_for("stage", cid=camp["id"], scene="foe", who=ref),
                 "boss": boss_link(camp["id"], ref),
                 "combat": bool(get_db().execute("SELECT 1 FROM combats WHERE campaign_id = ?", (camp["id"],)).fetchone()),
                 "pick": m["name"] + (" ★" if m.get("my") else "")}
    tpls = [dragon_templates.TEMPLATES[t] for t in dragon_templates.eligible(m)]
    example = next((t for t in dragon_templates.TEMPLATES.values() if m.get("id") == t["example"] and not m.get("my")), None)
    return render_template("bestiary_view.html", sb=sb, fight=fight, pp=passive_perception(m), tpls=tpls, example=example, pal_ok=pal_can(m))


@app.route("/bestiary/template/<tid>")
@admin_required
def bestiary_template(tid):
    """Шаблон дракона: правила, пример из книги и драконы, к которым он применяется (кнопка — форма своего врага)."""
    t = dragon_templates.TEMPLATES.get(tid)
    if t is None:
        abort(404)
    return render_template("bestiary_template.html", t=t, example=bestiary.SRD_BY_ID.get(t["example"]),
                           dragons=dragon_templates.dragons(tid, bestiary.SRD),
                           others=[x for x in dragon_templates.TEMPLATES.values() if x["id"] != tid])


@app.route("/bestiary/new", defaults={"mid": None}, methods=["GET", "POST"])
@app.route("/bestiary/my/<int:mid>/edit", methods=["GET", "POST"])
@admin_required
def bestiary_edit(mid):
    db = get_db()
    row = db.execute("SELECT * FROM monsters WHERE id = ?", (mid,)).fetchone() if mid else None
    if mid and row is None:
        abort(404)
    if request.method == "POST":
        name, data = bestiary.clean_custom(request.form)
        if not name:
            flash("Укажите название.", "error")
            return render_template("bestiary_edit.html", row=row, v=dict(bestiary.form_values(data), name=""),
                                   sizes=bestiary.SIZES)
        if row:
            db.execute("UPDATE monsters SET name = ?, data = ?, updated_at = ? WHERE id = ?",
                       (name, json.dumps(data, ensure_ascii=False), now(), mid))
        else:
            mid = db.execute("INSERT INTO monsters (name, data, created_at, updated_at) VALUES (?, ?, ?, ?)",
                             (name, json.dumps(data, ensure_ascii=False), now(), now())).lastrowid
        db.commit()
        flash(f"Враг «{name}» сохранён.", "ok")
        return redirect(url_for("bestiary_view", ref=f"my:{mid}"))
    if row:
        v = bestiary.form_values(bestiary.custom_from_row(row))
    elif request.args.get("from"):
        src = bestiary.get(request.args["from"], db)
        if src is None:
            abort(404)
        tpl = request.args.get("tpl", "")
        if tpl:                         # шаблон драколича или теневого дракона (turntables/dragon_templates.py)
            if tpl not in dragon_templates.eligible(src):
                abort(404)
            src = dragon_templates.apply(src, tpl)
        v = bestiary.form_values(src)
        v["name"] = src["name"] if tpl else src["name"] + " (свой)"
    else:
        v = bestiary.form_values({})
    return render_template("bestiary_edit.html", row=row, v=v, sizes=bestiary.SIZES)


@app.route("/bestiary/my/<int:mid>/delete", methods=["POST"])
@admin_required
def bestiary_delete(mid):
    db = get_db()
    row = db.execute("SELECT name FROM monsters WHERE id = ?", (mid,)).fetchone()
    if row:
        db.execute("DELETE FROM monsters WHERE id = ?", (mid,))
        db.commit()
        flash(f"Враг «{row['name']}» удалён. Уже идущие бои это не затронет.", "ok")
    return redirect(url_for("bestiary_list"))


@app.route("/campaign/<int:cid>/status", methods=["POST"])
@admin_required
def campaign_status(cid):
    c = get_campaign(cid)
    new = "current" if c["status"] == "finished" else "finished"
    get_db().execute("UPDATE campaigns SET status = ? WHERE id = ?", (new, cid))
    get_db().commit()
    flash(f"Кампания «{c['name']}» " + ("завершена." if new == "finished" else "снова текущая."), "ok")
    return redirect(url_for("index"))


@app.route("/npc/new", defaults={"nid": None}, methods=["GET", "POST"])
@app.route("/npc/<int:nid>/edit", methods=["GET", "POST"])
@admin_required
def npc_edit(nid):
    db = get_db()
    row = get_npc(nid) if nid else None
    campaigns = all_campaigns()
    if request.method == "POST":
        name = " ".join(request.form.get("name", "").split())[:100]
        cid = int_field("campaign_id", 0, 0, 10**9)
        if not any(c["id"] == cid for c in campaigns):
            abort(400)
        data = npc_form_fields(json.loads(row["data"] or "{}") if row else {}, whole=True)
        data["gm_notes"] = request.form.get("gm_notes", "")[:NPC_TEXT_MAX]
        revealed = [k for k in NPC_REVEALABLE if request.form.get("show_" + k)]
        listed = int(bool(request.form.get("listed")))
        place = request.form.get("place", "none")
        companion, in_scene = int(place == "party"), int(place == "scene")
        if not name:
            flash("Укажите имя НПС (игроки его не увидят, пока вы не откроете).", "error")
        else:
            blob, rev = json.dumps(data, ensure_ascii=False), json.dumps(revealed)
            if row:
                db.execute("UPDATE npcs SET campaign_id=?, name=?, data=?, revealed=?, listed=?, companion=?, in_scene=?,"
                           " updated_at=? WHERE id=?", (cid, name, blob, rev, listed, companion, in_scene, now(), row["id"]))
                new_id = row["id"]
            else:
                new_id = db.execute("INSERT INTO npcs (campaign_id, name, data, revealed, listed, companion, in_scene,"
                                    " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                    (cid, name, blob, rev, listed, companion, in_scene, now(), now())).lastrowid
            pal_resync(new_id)
            bump(cid)
            db.commit()
            if request.form.get("portrait_delete") and row:
                db.execute("UPDATE npcs SET portrait = '', portrait_mask = -1 WHERE id = ?", (new_id,))
                db.commit()
                remove_portrait_file(row["portrait"])
            f = request.files.get("portrait")
            crop = crop_from_form(request.form)
            if f and f.filename:
                err = save_portrait(new_id, f, table="npcs", prefix="npc-", crop=crop)
            else:
                err = save_portrait(new_id, None, table="npcs", prefix="npc-", crop=crop) if crop and row and row["portrait"] \
                    and not request.form.get("portrait_delete") else None
            pm = request.form.get("portrait_mask", "")
            if not err and pm.isdecimal() and portrait_mask_ok(int(pm)):       # форма края — только вместе с портретом
                db.execute("UPDATE npcs SET portrait_mask = ? WHERE id = ? AND portrait != ''", (int(pm), new_id))
                bump(cid)
                db.commit()
            flash(("НПС сохранён, но портрет не загружен: " + err) if err else "НПС сохранён.", "error" if err else "ok")
            return redirect(safe_next(request.args.get("next")) if request.args.get("next") else url_for("npc_view", nid=new_id))
        form = dict(data, name=name, campaign_id=cid, revealed=revealed, listed=listed, place=place,
                    portrait=row["portrait"] if row else "")
    elif row:
        form = dict(json.loads(row["data"] or "{}"), name=row["name"], campaign_id=row["campaign_id"],
                    revealed=json.loads(row["revealed"] or "[]"), listed=row["listed"], place=npc_place(row),
                    portrait=row["portrait"])
    else:
        cid = request.args.get("campaign", type=int)
        if not any(c["id"] == cid for c in campaigns):
            pc = preferred_campaign()
            cid = pc["id"] if pc else 0
        form = {"campaign_id": cid, "revealed": [], "listed": 1, "place": "none", "portrait": ""}
    return render_template("npc_edit.html", row=row, form=form, fields=NPC_FIELDS, campaigns=campaigns, places=NPC_PLACES, npc_suggest=npc_suggest(),
                           portrait_mb=PORTRAIT_MAX_BYTES // (1024 * 1024))


@app.route("/npcs")
@admin_required
def npc_list():
    """Все НПС всех кампаний — рабочий список Мастера."""
    q = request.args.get("q", "").strip()
    only = request.args.get("campaign", type=int)
    # На странице — все НПС; не подходящие под фильтр из адреса скрыты, дальше фильтрует скрипт без перезагрузки
    groups, shown = [], set()
    for c in all_campaigns():
        npcs = load_npcs(c["id"])
        groups.append({"campaign": c, "npcs": npcs})
        if not only or c["id"] == only:
            shown |= {n["id"] for n in npcs if not q or q.casefold() in " ".join(
                str(x or "") for x in (n["name"], n["f"]["race"]["value"], n["f"]["occupation"]["value"])).casefold()}
    return render_template("npcs.html", groups=groups, shown=shown, q=q, only=only, campaigns=all_campaigns())


@app.route("/npc/<int:nid>")
@login_required
def npc_view(nid):
    row = get_npc(nid)
    npc = npc_info(row)
    return render_template("npc_view.html", npc=npc, c=get_campaign(row["campaign_id"]),
                           notes_html=render_content(npc["gm_notes"]) if npc["gm_notes"] else None)


@app.route("/npc/<int:nid>/delete", methods=["POST"])
@admin_required
def npc_delete(nid):
    row = get_npc(nid)
    db = get_db()
    pal_gone(row)            # вопрос Мастеру о его уровне больше не ждёт
    db.execute("DELETE FROM combatants WHERE kind = 'npc' AND ref_id = ?", (nid,))
    db.execute("DELETE FROM npcs WHERE id = ?", (nid,))
    db.commit()
    remove_portrait_file(row["portrait"])
    flash(f"НПС «{row['name']}» удалён.", "ok")
    return redirect(url_for("npc_list"))


# --------------------------------------------------------------------------
# Картинки
# --------------------------------------------------------------------------
@app.route("/images", methods=["GET", "POST"])
@admin_required
def images():
    if request.method == "POST":
        f = request.files.get("file")
        if not f or not f.filename:
            flash("Выберите файл.", "error")
        else:
            ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
            f.stream.seek(0, os.SEEK_END)
            too_big = f.stream.tell() > UPLOAD_MAX_BYTES
            f.stream.seek(0)
            if ext in MEDIA_EXT:
                f.stream.seek(0, os.SEEK_END)
                too_big = f.stream.tell() > MEDIA_MAX_BYTES
                f.stream.seek(0)
            if ext not in ALLOWED_IMAGE_EXT and ext not in MEDIA_EXT:
                flash("Можно загружать картинки (" + ", ".join(sorted(ALLOWED_IMAGE_EXT)) + "), PDF, звук и видео ("
                      + ", ".join(e for e in MEDIA_EXT if e != "pdf") + ").", "error")
            elif too_big:
                limit = MEDIA_MAX_BYTES if ext in MEDIA_EXT else UPLOAD_MAX_BYTES
                flash(f"Файл слишком большой: максимум {limit // (1024 * 1024)} МБ.", "error")
            else:
                base = secure_filename(f.filename.rsplit(".", 1)[0]) or "file"
                name = f"{uuid.uuid4().hex[:8]}-{base[:40]}.{ext}"
                f.save(os.path.join(UPLOAD_DIR, name))
                flash(f"{'Файл' if ext in MEDIA_EXT else 'Картинка'} загружен{'' if ext in MEDIA_EXT else 'а'}. "
                      "Скопируйте код и вставьте в статью.", "ok")
                return redirect(url_for("images", new=name))
    files = sorted(os.listdir(UPLOAD_DIR),
                   key=lambda n: os.path.getmtime(os.path.join(UPLOAD_DIR, n)), reverse=True)
    files = [{"name": n, "kind": MEDIA_EXT.get(n.rsplit(".", 1)[-1].lower(), "image")} for n in files
             if n.rsplit(".", 1)[-1].lower() in ALLOWED_IMAGE_EXT or n.rsplit(".", 1)[-1].lower() in MEDIA_EXT]
    return render_template("images.html", files=files, new=request.args.get("new"), image_mb=UPLOAD_MAX_BYTES // 2 ** 20,
                           media_mb=MEDIA_MAX_BYTES // 2 ** 20)


@app.route("/images/delete/<name>", methods=["POST"])
@admin_required
def image_delete(name):
    path = os.path.join(UPLOAD_DIR, secure_filename(name))
    if os.path.isfile(path):
        os.remove(path)
        flash("Файл удалён.", "ok")
    return redirect(url_for("images"))


@app.route("/uploads/<path:name>")
@login_required
def uploaded(name):
    mime = MEDIA_MIME.get(name.rsplit(".", 1)[-1].lower())       # звук и видео — с перемоткой (Range), PDF — в окне
    return send_from_directory(UPLOAD_DIR, name, mimetype=mime) if mime else send_from_directory(UPLOAD_DIR, name)


# --------------------------------------------------------------------------
# Режим наблюдателя: экран на телевизоре и пульт Мастера.
# Наблюдатель ничего не меняет и видит только то, что известно всем игрокам сразу.
# Страницы телевизора строятся «глазами игрока» (g.tv_view — даже у Мастера в предпросмотре),
# а все остальные страницы сайта для наблюдателя закрыты (spectator_fence).
# --------------------------------------------------------------------------
TV_PAGES = {"party": "Отряд", "campaigns": "Кампании", "recap": "Рекап сессии", "wiki": "Статья вики", "show": "Показ", "map": "Карта",
            "ref": "Справочник"}
TV_ZOOM = (60, 180)
TV_BACK_AFTER = 5 * 60      # секунд: с другой страницы телевизор сам возвращается на «Отряд», если пультом ничего не трогали
TV_CODE_TTL = 15 * 60       # секунд действует одноразовый код входа
TV_CODE_ABC = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TV_LOG_LINES = 14
# что наблюдателю можно открыть; остальное — перенаправление на экран телевизора (POST — 403)
TV_OPEN_ENDPOINTS = {"static", "login", "logout", "manifest", "service_worker", "offline", "vtt_tile",
                     "portrait_file", "uploaded", "tv", "tv_frame", "tv_state", "tv_theme", "tv_handout_file", "tv_key", "map_file",
                     "map_alive",          # вода и туман «живой карты»: обработчик сам сверяет, что эта карта сейчас на экране
                     "vtt_state", "vtt_vision", "vtt_video", "vtt_reach"}


@app.before_request
def spectator_fence():
    if request.endpoint in TV_OPEN_ENDPOINTS or not is_spectator():
        return None
    if request.method == "GET":
        return redirect(url_for("tv"))
    abort(403)


def tv_allowed():
    if not (is_spectator() or is_admin()):
        abort(403)
    g.tv_view = True          # дальше is_admin() — False: всё строится так, как видят игроки


def tv_new_code(uid):
    db = get_db()
    db.execute("DELETE FROM tv_keys WHERE expires_at < ? OR user_id = ?", (now(), uid))
    while True:
        code = "".join(secrets.choice(TV_CODE_ABC) for _ in range(6))
        if not db.execute("SELECT 1 FROM tv_keys WHERE code = ?", (code,)).fetchone():
            break
    db.execute("INSERT INTO tv_keys (code, user_id, expires_at) VALUES (?, ?, datetime('now', 'localtime', ?))",
               (code, uid, f"+{TV_CODE_TTL} seconds"))
    return code


def site_url():
    """Адрес сайта для телевизора, телефонов и QR-кодов (без «/» в конце). Сайт открыт на этом же компьютере
    (127.0.0.1, localhost) — подставляется адрес компьютера в домашней сети: иначе ТВ открывал бы сам себя (turntables/site_addr.py)."""
    return site_addr.share_url(request.host_url)


app.jinja_env.globals["site_url"] = site_url


@app.route("/tv/k", defaults={"code": ""})
@app.route("/tv/k/<code>")
def tv_key(code):
    """Вход наблюдателя без пароля: одноразовый код из «Участников»."""
    code = re.sub(r"[^A-Z0-9]", "", (code or request.args.get("code", "")).upper())
    if not code:
        return render_template("tv_key.html", code="")
    db = get_db()
    row = db.execute("SELECT k.user_id, u.session_epoch FROM tv_keys k JOIN users u ON u.id = k.user_id WHERE k.code = ? AND k.expires_at >= ?"
                     " AND u.role = 'spectator' AND u.is_admin = 0", (code, now())).fetchone()
    db.execute("DELETE FROM tv_keys WHERE code = ? OR expires_at < ?", (code, now()))
    db.commit()
    if row is None:
        flash("Код не подошёл или устарел. Мастер может выдать новый: «Участники» → «Код для ТВ».", "error")
        return render_template("tv_key.html", code=code), 400
    start_session(row["user_id"], row["session_epoch"])
    session.permanent = True
    return redirect(url_for("tv"))


def tv_campaigns():
    return get_db().execute("SELECT * FROM campaigns WHERE sandbox_user IS NULL"
                            " ORDER BY status = 'finished', number DESC, id DESC").fetchall()


def tv_common_sound_only():
    row = get_db().execute("SELECT common_sound_only FROM tv_screen WHERE id = 1").fetchone()
    return bool(row and row[0])


def tv_screen_row():
    db = get_db()
    row = db.execute("SELECT * FROM tv_screen WHERE id = 1").fetchone()
    if row is None:
        db.execute("INSERT OR IGNORE INTO tv_screen (id, updated_at) VALUES (1, ?)", (now(),))
        row = db.execute("SELECT * FROM tv_screen WHERE id = 1").fetchone()
    return dict(row)


def tv_screen_set(**kw):
    tv_screen_row()
    if "nav" not in kw:
        kw["nav"] = ""
    get_db().execute("UPDATE tv_screen SET " + ", ".join(f"{k} = ?" for k in kw) + ", seq = seq + 1, updated_at = ? WHERE id = 1",
                     (*kw.values(), now()))


def tv_screen():
    """Что сейчас на телевизоре: кампания (если не выбрана — текущая), страница, масштаб, прокрутка.
    Раскладки нет: вид «Отряда» телевизор выбирает сам — спокойно, НПС в сцене, погоня или бой (templates/_tv_body.html)."""
    scr = tv_screen_row()
    camps = tv_campaigns()
    if not any(c["id"] == scr["campaign_id"] for c in camps):
        scr["campaign_id"] = next((c["id"] for c in camps if c["status"] == "current"), camps[0]["id"] if camps else None)
    if scr["page"] not in TV_PAGES:
        scr["page"] = "party"
    if scr["page"] not in ("party", "show", "map", "book"):
        ts = _parse_ts(scr["updated_at"])
        if ts is None or (datetime.now() - ts).total_seconds() > TV_BACK_AFTER:
            tv_screen_set(page="party", arg="", scroll=0)
            scr.update(page="party", arg="", scroll=0, seq=scr["seq"] + 1)
    scr["key"] = f"{scr['campaign_id']}|{scr['page']}|{scr['arg']}"
    return scr


def tv_screen_public(scr):
    out = {k: scr[k] for k in ("seq", "key", "page", "arg", "zoom", "scroll", "campaign_id", "common_sound_only", "nav")}
    out["look"] = tv_look(scr)
    return out


# Заставка перерыва и простоя на телевизоре: выбирает Мастер на пульте; сцены — static/tv-scenes.js и scenes-savers.js.
# «mix» — сюжеты сменяются сами в случайном порядке, это по умолчанию; картинки для пульта — static/img/savers/<id>.webp
TV_SAVERS = (("mix", "Сменяются сами"), ("whale", "Небесный кит"), ("drake", "Спящий хребет"), ("castle", "Замок на скале"), ("caravan", "Караван"),
             ("deep", "Затонувший город"), ("isles", "Парящие острова"), ("gate", "Врата между мирами"), ("eye", "Луна, которая смотрит"),
             ("fire", "Костёр"), ("scenes", "Ночные сцены"), ("winter", "Зимние сцены"))


def tv_look(scr):
    """Стиль и тема телевизора: выбирает Мастер на пульте, у всех экранов ТВ они одни;
    шрифт — основной шрифт стиля. Пусто или устарело — «Сукно и свечи» и его первая тема."""
    style = STYLES_BY_ID.get(scr.get("style") or "") or STYLES_BY_ID[DEFAULT_STYLE]
    theme = style_theme(style, scr.get("theme") or "")
    saver = scr.get("saver") if scr.get("saver") in dict(TV_SAVERS) else "mix"
    return {"style": style["id"], "theme": theme["id"], "font": style["fonts"][0][0], "scheme": theme["scheme"], "bg": theme["c"][0], "saver": saver,
            "css": asset("styles/" + style["id"] + ".css"), "fonts": asset("fonts/style-" + style["id"] + ".css"),
            "themes": [{"id": t["id"], "name": t["name"], "scheme": t["scheme"], "bg": t["c"][0], "accent": t["c"][2]} for t in style["themes"]]}


def tv_ui(scr):
    """Настройки оформления для страницы ТВ: стиль и тема — экрана, а не учётной записи наблюдателя."""
    look = tv_look(scr)
    style = STYLES_BY_ID[look["style"]]
    meta = style_theme(style, look["theme"])
    ui = dict(ui_prefs())
    ui.update(style=look["style"], style_meta=style, themes=style["themes"], style_fonts=style["fonts"], theme=look["theme"],
              theme_base=look["theme"], theme_meta=meta, theme_bg=meta["c"][0], font=look["font"],
              font_roles={}, font_roles_css="", font_extra=[], custom=None)
    ui.pop("custom_on_accent", None)
    return ui


def tv_hero(ch):
    t = tracker_view(ch)
    beast = lyc_tv(ch["id"]) or ()          # облик ликантропа: силуэт, хиты свои
    return {"id": ch["id"], "name": ch["name"], "portrait": ch["portrait"], "portrait_mask": ch.get("portrait_mask", -1), "race_name": ch["race_name"],
            "class_name": multiclass.tight(ch["class_name"]), "many": bool(ch["calc"].get("classes")), "level": ch["calc"]["level"], "owner": ch["owner"],
            "status": ch["status"], "status_name": ch["status_name"],
            "hp": t["hp"], "hp_max": t["hp_max"], "temp": t["temp"], "pct": t["pct"], "down": t["down"],
            "death": t["death"] if t["down"] else None, "conditions": t["conditions"], "exhaustion": t["exhaustion"],
            "conc": t["conc"], "roll": t["roll"], "hit": t["hit"], "form": (t.get("form") or {}).get("name") or (beast[0] if beast else None),
            "form_glyph": shapes_glyph((t.get("form") or {}).get("ref")) if t.get("form") else beast[1] if beast else "",
            "form_end": t["form_end"], "form_end_age": t["form_end_age"], "marks": tv_marks([m for m in t["marks"] if not beast or not str(m.get("short") or "").startswith("Облик: ")]),
            "dodge": any(m["k"] == "dodge" for m in t["marks"])}


def tv_companion(r):
    """НПС в отряде — на ТВ такая же карточка, как у героя; подпись — открытые раса и род занятий: «Гоблин, проводник · спутник»."""
    n, t = npc_info(r), tracker_view(npc=r)
    shown = "hp" in n["revealed"]         # хиты НПС — только если Мастер открыл поле «Хиты»
    who = ", ".join(v for v in (n["f"]["race"]["value"], n["f"]["occupation"]["value"]) if v)
    word = "напарник" if t["pal"] else "спутник"
    return {"id": r["id"], "name": n["name"] or "???", "portrait": n["portrait"], "portrait_shown": True, "portrait_mask": n["portrait_mask"], "hp_shown": shown,
            "sub": f"{who} · {word}" if who else word.capitalize(),
            "hp": t["hp"] if shown else None, "hp_max": t["hp_max"] if shown else None, "temp": t["temp"] if shown else 0,
            "pct": t["pct"] if shown else 100, "down": t["down"], "death": t["death"] if t["down"] else None, "status": "", "level": "",
            "conditions": t["conditions"], "exhaustion": t["exhaustion"], "conc": t["conc"], "roll": t["roll"], "hit": t["hit"],
            "marks": tv_marks(t["marks"]),
            "dodge": any(m["k"] == "dodge" for m in t["marks"])}


def tv_marks(marks):
    """Чипы меток для телевизора: только короткие и только те, что видны всем (экран открыт под учёткой Мастера)."""
    return [dict(m, label=m["short"], left="") if m.get("aff") else m for m in marks or [] if m.get("short") and not m.get("prv")]


def tv_combat(cid):
    """Бой глазами игрока: хиты врагов и НПС скрыты, концентрация — только у героев."""
    cs = combat_state(cid)
    if not cs:
        return None
    rows = []
    for i, it in enumerate(cs["entries"]):
        vis = it["hp_visible"]
        rows.append({"id": it["id"], "kind": it["kind"], "name": it["name"], "portrait": it["portrait"], "mask": it.get("mask", -1),
                     "char_id": it["char_id"], "initiative": it["initiative"], "current": bool(it.get("now")),
                     "hp_visible": vis, "hp": it["hp"] if vis else None, "hp_max": it["hp_max"] if vis else None,
                     "hp_pct": it.get("hp_pct"), "hp_word": it.get("hp_word", ""), "ac_pub": it.get("ac_pub"),
                     "temp": it["temp"] if vis else 0, "conds": it["conds"], "exhaustion": it["exhaustion"],
                     "conc": it["conc"] if it["details_visible"] else None, "death": it["death"], "roll": it.get("roll"), "hit": it.get("hit"),
                     "fallen": it.get("fallen"), "final": it.get("final"), "knocked": bool(it.get("fallen")) and (it.get("defeated") or {}).get("k") == "ko",
                     "marks": tv_marks(it.get("marks")),
                     "dodge": any(m["k"] == "dodge" for m in it.get("marks") or [])})
    cur = next((r for r in rows if r["current"]), None)
    return {"id": cs["row"]["id"], "round": cs["round"], "game_time": cs["game_time"], "rows": rows,
            "current": cur if cur and cur["initiative"] is not None else None,
            "acting": [r for r in rows if r["current"] and r["initiative"] is not None],
            "waiting": [it["name"] for it in cs["waiting_ini"]], "timer": cs["timer"]}


def tv_log(cid):
    """Текущие строки видны сразу; архив содержит только публичные строки начатой сессии."""
    ses = running_session(cid)
    if not ses:
        return {"recent": [], "older": []}
    rows = get_db().execute(
        "SELECT id, ts, kind, text, undone FROM log_entries WHERE campaign_id = ? AND session_number = ?"
        " AND ts >= ? AND gm_only = 0 AND private_to IS NULL ORDER BY ts DESC, id DESC",
        (cid, ses["number"], ses["started_at"])).fetchall()
    cutoff = (datetime.now() - timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
    recent = [dict(r) for r in rows if r["ts"] >= cutoff]
    older = [dict(r) for r in rows if r["ts"] < cutoff]
    return {"recent": recent, "older": older}


def tv_show(cid):
    """Материал, показанный сейчас всем игрокам кампании (показанное части отряда на телевизор не попадает)."""
    players = {p["id"] for p in campaign_players(cid)}
    if not players:
        return None
    for s in active_shows(cid):
        if players <= set(s["audience"]):
            h = get_db().execute("SELECT * FROM handouts WHERE id = ?", (s["handout_id"],)).fetchone()
            return {"key": f"show-{s['id']}", "hid": h["id"], "title": h["title"], "kind": h["kind"],
                    "left": s["left"], "total": s["seconds"], "countdown": bool(s["countdown"]),
                    "html": str(render_content(h["body"])) if h["body"].strip() else "",
                    "src": url_for("tv_handout_file", hid=h["id"], v=h["file"]) if h["file"] else ""}
    return None


def tv_party(cid):
    db = get_db()
    chars = [ch for ch in load_characters("c.campaign_id = ?", (cid,)) if ch["status"] != "left"]
    npc_rows = db.execute("SELECT * FROM npcs WHERE campaign_id = ? AND listed = 1 ORDER BY name COLLATE NOCASE", (cid,)).fetchall()
    loot = loot_items(cid)
    money = loot_coins(cid)
    return {"heroes": [tv_hero(ch) for ch in chars], "mystery": hero_unknown(cid),
            "companions": [tv_companion(r) for r in npc_rows if r["companion"]],
            "scene": [npc_info(r) for r in npc_rows if r["in_scene"] and not r["companion"]],
            "combat": tv_combat(cid), "log": tv_log(cid),
            "journal": journal_summary(cid)["open"][:8],
            "loot": loot[:8], "loot_more": max(0, len(loot) - 8),
            "loot_money": coins_text(money) if any(money.values()) else ""}


def tv_article_html(content):
    """Статья для телевизора: ссылки вики — просто выделенный текст (на экране по ним не ходят)."""
    html = str(render_content(content, article=True))
    return Markup(re.sub(r'<a class="(wikilink[^"]*)" href="[^"]*">(.*?)</a>', r'<span class="\1">\2</span>', html))


def tv_context(scr):
    cid = scr["campaign_id"]
    db = get_db()
    c = db.execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone() if cid else None
    ctx = {"c": c, "scr": scr, "page": scr["page"], "ses": running_session(cid) if c else None}
    if c is None:
        return ctx
    if scr["page"] == "campaigns":
        camps = []
        for k in tv_campaigns():
            sessions = [{"row": s, "html": render_content(s["recap"])} for s in db.execute(
                "SELECT * FROM sessions WHERE campaign_id = ? AND recap != '' ORDER BY number", (k["id"],))]
            camps.append({"row": k, "title": campaign_title(k), "sessions": sessions,
                          "summary_html": render_content(k["summary"]) if k["summary"].strip() else None})
        ctx["camps"] = camps
    elif scr["page"] == "recap":
        s = db.execute("SELECT * FROM sessions WHERE campaign_id = ? AND number = ? ORDER BY id LIMIT 1",
                       (cid, int(scr["arg"]) if scr["arg"].isdigit() else -1)).fetchone()
        ctx["recap"] = {"row": s, "html": render_content(s["recap"]) if s["recap"].strip() else None,
                        "npcs_html": render_content(s["npcs"]) if s["npcs"].strip() else None} if s else None
    elif scr["page"] == "ref":
        ctx["ref"] = ref_tv_card(scr["arg"], cid)
    elif scr["page"] == "wiki":
        art = get_article(scr["arg"]) if scr["arg"] else None
        if art and art["kind"] == boards.KIND:          # доска — глазами игроков, во весь экран (static/board.js)
            ctx["art"] = {"title": art["title"], "category": art["category"], "html": "", "board": boards.tv_payload(art)}
        elif art and art["kind"] == sheets.KIND:        # таблица — глазами игроков: без скрытых листов, строк и столбцов
            ctx["art"] = sheets.tv_ctx(art)
        elif art and art["kind"] == bases.KIND:         # база — глазами игроков: только открытые статьи
            ctx["art"] = bases.tv_ctx(art)
        else:
            ctx["art"] = {"title": art["title"], "category": art["category"], "html": tv_article_html(art["content"])} if art else None
    elif scr["page"] == "map":
        m = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (int(scr["arg"]) if scr["arg"].isdigit() else -1,)).fetchone()
        if m is not None and m["kind"] == "field":
            ctx["vfield"] = vtt_tv_field(m)        # поле: состояние глазами отряда, дальше обновляется само (static/vtt.js)
            ctx["cmap"] = None
        else:
            ctx["cmap"] = map_payload(m) if m else None
            if m is not None:
                ctx["cmap"]["live"] = map_live(m)          # волны, облака и дым поверх карты (static/worldmap/live.js)
        ctx["clock"] = world_clock(get_campaign(m["campaign_id"])) if m else None
    else:
        ctx.update(tv_party(cid))
    if scr["page"] != "party":
        # снимки героев без разметки: гибель и воскрешение на весь экран телевизор показывает с любой страницы
        ctx["heroes_fx"] = [tv_hero(ch) for ch in load_characters("c.campaign_id = ?", (cid,)) if ch["status"] != "left"]
    return ctx


@app.route("/tv")
@login_required
def tv():
    """Экран на телевизоре. Наблюдатель попадает сюда со всех страниц; Мастер может открыть как предпросмотр."""
    tv_allowed()
    scr = tv_screen()
    ctx = tv_context(scr)
    get_db().commit()
    nav_id = get_db().execute("SELECT COALESCE(MAX(id), 0) FROM tv_nav_commands").fetchone()[0]
    ui = tv_ui(scr)
    return render_template("tv.html", **ctx, screen=tv_screen_public(scr), nav_id=nav_id, ui=ui, themes=ui["themes"])


@app.route("/tv/frame")
@login_required
def tv_frame():
    """Содержимое экрана для живого обновления (без перезагрузки страницы)."""
    tv_allowed()
    scr = tv_screen()
    ctx = tv_context(scr)
    get_db().commit()
    return {"key": scr["key"], "html": render_template("_tv_body.html", **ctx)}


@app.post("/tv/theme")
@login_required
def tv_theme():
    """Тема с кнопки «Тема» на самом телевизоре (её нажимают стрелками с пульта): тема экрана ТВ в пределах его стиля."""
    if not (is_spectator() or is_admin()):
        abort(403)
    theme = request.form.get("theme", "")
    scr = tv_screen_row()
    style = STYLES_BY_ID[tv_look(scr)["style"]]
    if theme not in {t["id"] for t in style["themes"]}:
        abort(400)
    get_db().execute("UPDATE tv_screen SET style = ?, theme = ? WHERE id = 1", (style["id"], theme))
    get_db().commit()
    return {"ok": True, "look": tv_look(dict(scr, style=style["id"], theme=theme))}


@app.route("/tv/state")
@login_required
def tv_state():
    """Опрос телевизора раз в 1,5 с: версия кампании, что показать (пульт), общие анимации, материал для всех."""
    tv_allowed()
    db = get_db()
    scr = tv_screen()
    cid = scr["campaign_id"]
    out = {"screen": tv_screen_public(scr), "v": None, "fx": [], "combat_start": [], "ini_wait": [], "rest": [], "handout": None, "turn": None,
           "log_minute": datetime.now().strftime("%Y-%m-%d %H:%M")}
    out["nav_commands"] = [dict(r) for r in db.execute(
        "SELECT id, direction FROM tv_nav_commands ORDER BY id DESC LIMIT 50").fetchall()[::-1]]
    c = db.execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone() if cid else None
    if c is not None:
        out["v"] = c["live_version"]
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        cs = combat_state(cid) if cb and cb["round"] == 1 else None
        out["fx"] = fx_rows(db.execute(
            "SELECT * FROM fx_events WHERE campaign_id = ? AND created_at >= datetime('now', 'localtime', ?)" + FX_MOMENT_SQL + " ORDER BY id",
            (cid, f"-{FX_TTL} seconds")).fetchall(), False, {cid: cs} if cs else {}, tv=True)
        out["rest"] = rest_live([cid])
        wait = ini_wait(cs, tv=True)
        if wait:
            out["ini_wait"].append(wait)
        if cb and cs:
            started = _parse_ts(cb["started_at"])
            if started and (datetime.now() - started).total_seconds() < 180 and cb["round"] == 1:
                out["combat_start"].append(combat_start_data(cs, tv=True))
                on_field = scr["page"] == "map" and cb["map_id"] and scr["arg"] == str(cb["map_id"])     # поле боя и есть стол боя
                if scr["page"] != "party" and not on_field and (scr["updated_at"] or "") < cb["started_at"]:
                    # начался бой — телевизор сам возвращается к отряду (если пультом не переключили уже во время боя)
                    tv_screen_set(page="party", arg="", scroll=0)
                    scr = tv_screen()
                    out["screen"] = tv_screen_public(scr)
        out["handout"] = tv_show(cid)
        out["intro"] = intro_live([cid], "tv")
        if scr["page"] == "show":
            h = db.execute("SELECT * FROM handouts WHERE id = ? AND campaign_id = ?", (scr["arg"], cid)).fetchone()
            out["handout"] = {"key": f"tv-show-{h['id']}", "hid": h["id"], "title": h["title"], "kind": h["kind"],
                              "left": None, "html": str(render_content(h["body"])),
                              "src": url_for("tv_handout_file", hid=h["id"]) if h["file"] else ""} if h else None
    out["brk"] = session_break(cid) if cid else None     # перерыв: экран у костра (static/break.js)
    out["book"] = books_tv(cid) if scr["page"] == "book" and cid else None      # книга: листает Мастер (static/books-tv.js)
    out["vote"] = party_vote_payload(cid) if cid else None      # голосование отряда: столбики (static/vote.js)
    out["calm"] = calm_on(cid)              # «Тихая сессия»: без звуков и сцен (static/calm.js)
    out["sky"] = sky_now(c) if c is not None and scr["page"] in ("party", "map") else None      # погода кампании (turntables/sky.py, static/tv-weather.js)
    out["music"] = music_payload("tv")       # фоновая музыка: turntables/music.py, static/music.js
    out["zero"] = zero_tv(c)                 # нулевая сессия: сцена записок (turntables/zero_flow.py, static/zero-scene.js)
    out["contract"] = contracts_tv(cid) if c is not None and scr["page"] in ("party", "map") and not cb else None      # договор: лист и печать (static/contracts-tv.js)
    out["boon"] = boons_tv(cid) if c is not None else None      # дар герою: общая сцена (static/boon-scene.js)
    out["torn"] = torn_tv_state(cid) if c is not None and scr["page"] in ("party", "map") and not cb else None      # «Карта по кускам»: стол и сборка (static/torn-tv.js)
    out["downtime"] = downtime_tv(cid) if c is not None and scr["page"] == "party" and not cb else None      # простой: город, броски, итог (static/downtime-tv.js)
    out["shop"] = shop_tv(cid) if c is not None and scr["page"] == "party" and not cb else None      # витрина лавки (static/shop-tv.js)
    out["tavern"] = tavern_tv(cid) if c is not None and scr["page"] == "party" and not cb else None      # игры в таверне: стол (static/tavern-games-tv.js)
    out["auction"] = auction_tv(cid) if c is not None and scr["page"] == "party" and not cb else None      # зал торгов (static/auction-tv.js)
    out["stage"] = stage_live(cid) if c is not None else None      # «Сцены за столом» (turntables/stage.py, static/tv-stage.js)
    out["factions"] = factions_tv(cid) if c is not None else None      # плашка фракции (static/factions-tv.js)
    out["cards"] = hero_cards_tv(c)          # карточки героев: отряд после нулевой сессии, новый герой, раскрытие (static/hero-cards.js)
    out["boss"] = boss_bar(cid) if cb else []          # полоса босса: доля без чисел (turntables/boss_phases.py, static/boss-tv.js)
    db.commit()
    return out


@app.route("/tv/handout/<int:hid>/file")
@login_required
def tv_handout_file(hid):
    """Файл материала для телевизора — только пока он показан всем игрокам."""
    h = get_db().execute("SELECT * FROM handouts WHERE id = ?", (hid,)).fetchone()
    if h is None or not h["file"]:
        abort(404)
    tv_allowed()
    show = tv_show(h["campaign_id"])
    scr = tv_screen()
    selected = scr["page"] == "show" and scr["arg"] == str(hid) and scr["campaign_id"] == h["campaign_id"]
    if not selected and (not show or show["hid"] != hid):
        abort(403)
    resp = send_from_directory(HANDOUT_DIR, h["file"], conditional=True)
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


@app.route("/tv/remote", methods=["GET", "POST"])
@admin_required
def tv_remote():
    """Пульт Мастера: что показать на телевизоре (страница, статья, рекап), масштаб, прокрутка."""
    db = get_db()
    scr = tv_screen()
    if request.method == "POST":
        f, error = request.form, None
        action = f.get("action", "")
        if action == "page":
            page, arg = f.get("page", ""), " ".join(f.get("arg", "").split())
            if page not in TV_PAGES:
                error = "Неизвестная страница."
            elif page == "recap" and not arg.isdigit():
                error = "Выберите сессию."
            elif page == "show":
                if not db.execute("SELECT 1 FROM handouts WHERE id = ? AND campaign_id = ?", (arg, scr["campaign_id"])).fetchone():
                    error = "Выберите материал этой кампании."
            elif page == "map":
                if not db.execute("SELECT 1 FROM campaign_maps WHERE id = ? AND campaign_id = ?", (arg, scr["campaign_id"])).fetchone():
                    error = "Выберите карту этой кампании."
            elif page == "wiki":
                row = db.execute("SELECT title, is_secret FROM articles WHERE title_key = ?", (key_of(arg),)).fetchone()
                if row is None:
                    error = f"Статьи «{arg}» нет." if arg else "Выберите статью."
                elif row["is_secret"]:
                    error = f"Статья «{row['title']}» скрыта от игроков, поэтому на телевизоре её не показать. Сначала опубликуйте её."
                else:
                    arg = row["title"]
            elif page == "book":
                error = "Книгу на телевизор отправляют из раздела «Книги»."
            elif page == "ref" and ref_tv_card(arg, scr["campaign_id"]) is None:      # запись справочника: «раздел/id» (кнопка в справочнике)
                error = "Такой записи справочника нет."
            if not error:
                tv_screen_set(page=page, arg=arg if page in ("recap", "wiki", "show", "map", "ref") else "", scroll=0)
        elif action == "sound":
            tv_screen_set(common_sound_only=1 if f.get("enabled") == "1" else 0)
        elif action == "blackout":        # «Затемнить ТВ»: чёрный экран «Пауза», пока Мастер меняет поле
            tv_screen_set(blackout=1 if f.get("on") == "1" else 0)
        elif action == "campaign":
            cid = f.get("campaign_id", type=int)
            if any(c["id"] == cid for c in tv_campaigns()):
                tv_screen_set(campaign_id=cid, page="party", arg="", scroll=0)
        elif action == "look":            # стиль и тема телевизора (9.5.7); новый стиль — с его первой темой
            style = STYLES_BY_ID.get(f.get("style") or tv_look(scr)["style"])
            themes = [t["id"] for t in style["themes"]] if style else []
            theme = f.get("theme") or ""
            if not style:
                error = "Неизвестный стиль."
            elif theme not in themes and not f.get("style"):
                error = "Неизвестная тема."
            else:
                tv_screen_set(style=style["id"], theme=theme if theme in themes else themes[0])
        elif action == "saver":           # заставка перерыва и простоя: одна выбранная или все по очереди
            if f.get("saver") in dict(TV_SAVERS):
                tv_screen_set(saver=f.get("saver"))
            else:
                error = "Неизвестная заставка."
        elif action == "zoom":
            step = {"in": 10, "out": -10}.get(f.get("dir"))
            tv_screen_set(zoom=max(TV_ZOOM[0], min(TV_ZOOM[1], scr["zoom"] + step)) if step else 100)
        elif action == "scroll":
            tv_screen_set(scroll={"down": scr["scroll"] + 1, "up": max(0, scr["scroll"] - 1)}.get(f.get("dir"), 0))
        elif action == "nav" and f.get("dir") in ("up", "down", "left", "right", "press"):
            tv_screen_set(nav=f.get("dir"))
            db.execute("INSERT INTO tv_nav_commands (direction) VALUES (?)", (f.get("dir"),))
            db.execute("DELETE FROM tv_nav_commands WHERE id < (SELECT COALESCE(MAX(id), 0) - 100 FROM tv_nav_commands)")
        else:
            error = "Неизвестная команда."
        db.commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return ({"ok": False, "error": error} if error else {"ok": True, "screen": tv_screen_public(tv_screen())}), 400 if error else 200
        if error:
            flash(error, "error")
        elif f.get("next"):
            flash("Показано на телевизоре.", "ok")
        return redirect(safe_next(f.get("next")) if f.get("next") else url_for("tv_remote"))
    cid = scr["campaign_id"]
    db.commit()
    return render_template(
        "tv_remote.html", scr=scr, pages=TV_PAGES, zoom_range=TV_ZOOM, look=tv_look(scr), savers=TV_SAVERS,
        handouts=db.execute("SELECT id, title FROM handouts WHERE campaign_id = ? ORDER BY title", (cid,)).fetchall(),
        maps=db.execute("SELECT id, title, kind FROM campaign_maps WHERE campaign_id = ? ORDER BY kind DESC, title COLLATE NOCASE", (cid,)).fetchall(),
        camps=tv_campaigns(), back_after=TV_BACK_AFTER // 60,
        sessions=db.execute("SELECT number, title, recap != '' AS has_recap FROM sessions WHERE campaign_id = ? ORDER BY number DESC",
                            (cid,)).fetchall() if cid else [],
        articles=[r[0] for r in db.execute("SELECT title FROM articles WHERE is_secret = 0 ORDER BY title COLLATE NOCASE")],
        spectators=db.execute("SELECT id, username, login FROM users WHERE role = 'spectator' AND is_admin = 0 ORDER BY username").fetchall())


# --------------------------------------------------------------------------
# Админка
# --------------------------------------------------------------------------
ART_DIR = os.path.join(DATA_DIR, "art")
ART_JSON = os.path.join(ART_DIR, "art.json")
ART_KINDS = {"races": "Расы", "classes": "Классы"}


def art_load():
    try:
        with open(ART_JSON, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def art_save(data):
    os.makedirs(ART_DIR, exist_ok=True)
    tmp = ART_JSON + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, ART_JSON)


def art_default_url(kind, key):
    """Картинка, положенная в static/img/<kind>/<key>.jpg (запасной вариант без загрузки через сайт)."""
    if os.path.isfile(os.path.join(BASE_DIR, "static", "img", kind, secure_filename(key) + ".jpg")):
        return url_for("static", filename=f"img/{kind}/{secure_filename(key)}.jpg")
    return ""


@app.route("/art/map.json")
@login_required
def art_map():
    out = {}
    for kind, items in art_load().items():
        for key, e in items.items():
            url = url_for("art_file", name=e["file"]) if e.get("file") else art_default_url(kind, key)
            out.setdefault(kind, {})[key] = {"url": url, "x": e.get("x", 0), "y": e.get("y", 0), "s": e.get("s", 1)}
    for kind in ART_KINDS:      # картинка, положенная файлом в static/img/<kind>/, без настройки на сайте
        try:
            names = os.listdir(os.path.join(BASE_DIR, "static", "img", kind))
        except OSError:
            names = []
        for n in names:
            key = n[:-4] if n.endswith(".jpg") else ""
            if key and key not in out.get(kind, {}):
                out.setdefault(kind, {})[key] = {"url": url_for("static", filename=f"img/{kind}/{n}"), "x": 0, "y": 0, "s": 1}
    races = out.get("races", {})
    races.update({r["id"]: races[r["of"]] for r in dnd_data.RACES if r.get("of") in races})      # вариант расы — с картинкой основной
    return jsonify(out)


@app.route("/art/file/<name>")
@login_required
def art_file(name):
    return send_from_directory(ART_DIR, secure_filename(name))


def art_mask_class(key):
    """Клякса края у плитки расы или класса — та же, что даёт maskOf в templates/character_edit.html.
    Там счёт идёт в числах JS (double), здесь — в тех же float, поэтому результат совпадает при любой длине id."""
    h = 7.0
    for ch in str(key):
        h = h * 31 + ord(ch)
    return f"mk-{int(h % 48)}"


def race_card_summary(r):
    """Строка под названием расы на плитке конструктора: как asiText(...) + скорость в templates/character_edit.html."""
    short = {a["id"]: a["short"] for a in dnd_data.ABILITIES}
    parts = [f"{'+' if v > 0 else ''}{v} {short[k]}" for k, v in (r.get("asi") or {}).items()]
    rule = r.get("asi_choice")
    if rule and rule.get("variants"):
        parts.append("+2/+1 или +1/+1/+1 к разным характеристикам на выбор")
    elif rule and rule.get("amounts"):
        parts.append(" и ".join(f"+{n}" for n in rule["amounts"]) + " к разным характеристикам на выбор")
    elif rule:
        parts.append(f"+{rule['amount']} к " + ("одной характеристике" if rule["count"] == 1 else f"{rule['count']} характеристикам")
                     + " на выбор" + (f" (кроме {', '.join(short[e] for e in rule['exclude'])})" if rule.get("exclude") else ""))
    return (", ".join(parts) or "—") + f" · {speeds.of_race(r)}"


def class_card_meta(c):
    """Строки под названием класса на плитке конструктора: как meta и summary у #pk-class в templates/character_edit.html."""
    ab = {a["id"]: a["name"] for a in dnd_data.ABILITIES}
    return (f"к{c['hit_die']} · {c['primary']}",
            "Магия: " + ab[c["spellcasting"]] if c.get("spellcasting") else "Без заклинаний от класса")


def art_entry_json(kind, key, e):
    """Картинка расы или класса после загрузки или сброса — для редактора (static/art-editor.js)."""
    url = url_for("art_file", name=e["file"]) if e and e.get("file") else art_default_url(kind, key)
    return {"ok": True, "url": url, "x": e.get("x", 0) if e else 0, "y": e.get("y", 0) if e else 0,
            "s": e.get("s", 1) if e else 1, "custom": bool(e and e.get("file"))}


@app.route("/admin/art", methods=["GET", "POST"])
@admin_required
def admin_art():
    kind = request.values.get("kind", "races")
    if kind not in ART_KINDS:
        abort(404)
    src = [r for r in dnd_data.RACES if not r.get("of")] if kind == "races" else dnd_data.CLASSES      # вариант расы — с картинкой основной
    ids = {r["id"]: r["name"] for r in src}
    if request.method == "POST":
        key = request.form.get("key", "")
        if key not in ids:
            abort(400)
        data = art_load()
        e = data.setdefault(kind, {}).setdefault(key, {"file": "", "x": 0, "y": 0, "s": 1})
        action = request.form.get("action")
        try:
            if action == "pos":
                e["x"] = max(-250.0, min(250.0, float(request.form.get("x", 0))))     # при сильном приближении край картинки дальше 100 %
                e["y"] = max(-250.0, min(250.0, float(request.form.get("y", 0))))
                e["s"] = max(0.2, min(4.0, float(request.form.get("s", 1))))
            elif action == "upload":
                from PIL import ImageOps
                f = request.files.get("file")
                img = ImageOps.exif_transpose(pic_safe.open_image(f.stream, (1600, 1600)))
                img = img.convert("RGBA" if "A" in img.getbands() or img.mode == "P" else "RGB")
                img.thumbnail((1600, 1600))
                os.makedirs(ART_DIR, exist_ok=True)
                name = f"{kind}-{secure_filename(key)}-{secrets.token_hex(4)}.webp"
                img.save(os.path.join(ART_DIR, name), "WEBP", quality=88)
                if e.get("file"):
                    try:
                        os.remove(os.path.join(ART_DIR, secure_filename(e["file"])))
                    except OSError:
                        pass
                e.update(file=name, x=0, y=0, s=1)
            elif action == "reset":
                if e.get("file"):
                    try:
                        os.remove(os.path.join(ART_DIR, secure_filename(e["file"])))
                    except OSError:
                        pass
                data[kind].pop(key, None)
        except pic_safe.TooBig as e:
            return jsonify(error=str(e)), 400
        except Exception:
            return jsonify(error="Не удалось сохранить: нужна картинка JPG, PNG, WebP или GIF."), 400
        art_save(data)
        if action in ("upload", "reset"):
            return jsonify(art_entry_json(kind, key, data[kind].get(key)))
        return jsonify(ok=True)
    cur = art_load().get(kind, {})
    items = []
    for r in src:      # порядок и группы — как у выбора расы и класса в конструкторе героя
        rid, e = r["id"], cur.get(r["id"])
        url = (url_for("art_file", name=e["file"]) if e and e.get("file") else art_default_url(kind, rid))
        meta, summary = (r.get("en", ""), race_card_summary(r)) if kind == "races" else class_card_meta(r)
        items.append({"id": rid, "name": r["name"], "meta": meta, "summary": summary,
                      "group": dnd_data.RARITY.get(r.get("rarity"), "") if kind == "races" else "", "mask": art_mask_class(rid), "url": url,
                      "x": e.get("x", 0) if e else 0, "y": e.get("y", 0) if e else 0, "s": e.get("s", 1) if e else 1,
                      "custom": bool(e and e.get("file"))})
    return render_template("admin_art.html", items=items, kind=kind, kinds=ART_KINDS)


@app.route("/admin", methods=["GET", "POST"])
@admin_required
def admin():
    db = get_db()
    if request.method == "POST" and request.form.get("action") == "world_name":
        name = request.form.get("world_name", "").strip()
        error = world_name_error(name)
        if error:
            flash(error, "error")
        else:
            db.execute("INSERT INTO world_settings (id, name) VALUES (1, ?)"
                       " ON CONFLICT(id) DO UPDATE SET name = excluded.name", (name,))
            db.commit()
            flash("Название мира сохранено.", "ok")
        return redirect(url_for("admin", _anchor="world-name"))
    if request.method == "POST" and request.form.get("action") == "create":
        username = request.form.get("username", "").strip()
        login_name = request.form.get("login", "").strip() or accounts.free_login(db, username)
        password = request.form.get("password", "")
        role_admin = int(request.form.get("role") == "admin")
        role = "spectator" if request.form.get("role") == "spectator" else ""
        error = account_error(username, login_name, password)
        if error:
            flash_field(error[1], error[0])
            return render_template("admin.html", users=admin_users(), invite=bool(INVITE_CODE),
                                   new_user={"username": username, "login": request.form.get("login", "").strip(), "role": request.form.get("role")},
                                   campaigns=real_campaigns(), members=all_members(), backups=list_backups(),
                                   backup_keep=BACKUP_KEEP, console=admin_console())
        new_uid = db.execute("INSERT INTO users (username, login, password_hash, is_admin, role, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                             (username, login_name, generate_password_hash(password), role_admin, role, now())).lastrowid
        camps = [c for c in real_campaigns() if str(c["id"]) in request.form.getlist("camp")] if not role else []
        db.executemany("INSERT OR IGNORE INTO campaign_members (campaign_id, user_id) VALUES (?, ?)", [(c["id"], new_uid) for c in camps])
        db.commit()
        if "camp" in request.form or request.form.get("step") == "invite":
            # карточка-приглашение: логин и пароль — текстом, QR — ссылка входа с логином
            card = {"username": username, "login": login_name, "password": password, "site": site_url(),
                    "role": "Наблюдатель (ТВ)" if role else ("Мастер" if role_admin else "Игрок"),
                    "campaigns": [campaign_title(c) for c in camps], "url": site_url() + url_for("login", u=login_name)}
            return render_template("admin.html", users=admin_users(), invite=bool(INVITE_CODE), new_user={},
                                   campaigns=real_campaigns(), members=all_members(), backups=list_backups(),
                                   backup_keep=BACKUP_KEEP, console=admin_console(), invite_card=card)
        if role:
            flash(f"Наблюдатель «{username}» создан, логин: {login_name}. На телевизоре войдите под ним или нажмите «Код для ТВ» в таблице ниже.", "ok")
        else:
            flash(f"Аккаунт «{username}» создан ({'Мастер' if role_admin else 'Игрок'}). "
                  f"Передайте логин и пароль владельцу аккаунта.", "ok")
        return redirect(url_for("admin"))
    if request.method == "POST" and request.form.get("action") == "members":
        pairs = set()
        for v in request.form.getlist("m"):
            try:
                cid, uid = (int(x) for x in v.split(":"))
                pairs.add((cid, uid))
            except ValueError:
                pass
        spectators = {r[0] for r in db.execute("SELECT id FROM users WHERE role = 'spectator'")}
        db.execute("DELETE FROM campaign_members")
        db.executemany("INSERT OR IGNORE INTO campaign_members (campaign_id, user_id) VALUES (?, ?)",
                       sorted(p for p in pairs if p[1] not in spectators))
        db.commit()
        flash("Состав кампаний сохранён.", "ok")
        return redirect(url_for("admin") + "#members")
    if request.method == "POST" and request.form.get("action") == "member_toggle":
        uid, cid = request.form.get("uid", type=int), request.form.get("cid", type=int)
        spectator = db.execute("SELECT 1 FROM users WHERE id = ? AND role = 'spectator'", (uid,)).fetchone()
        if not uid or not any(c["id"] == cid for c in real_campaigns()) or spectator:
            abort(400)
        if request.form.get("on") == "1":
            db.execute("INSERT OR IGNORE INTO campaign_members (campaign_id, user_id) VALUES (?, ?)", (cid, uid))
        else:
            db.execute("DELETE FROM campaign_members WHERE campaign_id = ? AND user_id = ?", (cid, uid))
        db.commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True}
        return redirect(url_for("admin") + "#adm-users")
    if request.method == "POST" and request.form.get("action") == "delete_selected":
        selected = set(request.form.getlist("selected_uid", type=int))
        if current_user()["id"] in selected:
            abort(400, "Свой аккаунт удалить нельзя.")
        db.execute("BEGIN IMMEDIATE")
        if any(ritual_live.in_open_run(db, uid) for uid in selected):
            db.rollback()
            flash("Среди выбранных есть участники открытого ритуала. Сначала закройте сбор.", "error")
        else:
            count = sum(ritual_live.delete_account(db, uid) for uid in selected)
            db.commit()
            flash(f"Удалено участников: {count}.", "ok")
        return redirect(url_for("admin", _anchor="all-users"))
    if request.method == "POST":
        uid = int(request.form.get("uid", 0))
        action = request.form.get("action")
        target = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if uid == current_user()["id"]:
            flash("Нельзя менять собственные права или удалять себя.", "error")
        elif target is None:
            abort(404)
        elif action == "toggle_admin" and target["role"] == "spectator":
            flash("Наблюдателя нельзя сделать Мастером. Для этого создайте обычный аккаунт.", "error")
        elif action == "tv_code":
            if target["role"] != "spectator":
                abort(400, "Код для телевизора бывает только у наблюдателя.")
            code = tv_new_code(uid)
            flash(f"Код для телевизора: {code}. На телевизоре откройте {site_url()}/tv/k/{code} "
                  f"(или «Вход для телевизора» на странице входа и введите код). Действует {TV_CODE_TTL // 60} минут, один раз.", "ok")
        elif action == "toggle_admin":
            db.execute("UPDATE users SET is_admin = 1 - is_admin WHERE id = ?", (uid,))
            flash("Права обновлены.", "ok")
        elif action == "delete":
            db.execute("BEGIN IMMEDIATE")
            if ritual_live.in_open_run(db, uid):
                flash("Сначала закройте ритуал этого участника.", "error")
            else:
                ritual_live.delete_account(db, uid)
                flash("Пользователь удалён (его статьи остались).", "ok")
        elif action == "reset_password":
            new_pw = secrets.token_urlsafe(6)
            accounts.new_password(db, uid, generate_password_hash(new_pw))        # заодно закрывает все его входы
            flash(f"Новый временный пароль: {new_pw} — для «{target['username']}», логин: {target['login']}.", "ok")
        db.commit()
        return redirect(url_for("admin"))
    return render_template("admin.html", users=admin_users(), invite=bool(INVITE_CODE), new_user={},
                           campaigns=real_campaigns(), members=all_members(), backups=list_backups(), backup_keep=BACKUP_KEEP,
                           console=admin_console())


def all_members():
    return {(r[0], r[1]) for r in get_db().execute("SELECT campaign_id, user_id FROM campaign_members")}


LAST_SEEN_SAVED = {}


@app.template_filter("ago")
def ago_filter(ts):
    """«только что», «5 мин назад», «3 ч назад», «вчера в 21:05», «12.11.2026» — для «был на сайте»."""
    t = _parse_ts(ts or "")
    if not t:
        return "ещё не заходил"
    sec = (datetime.now() - t).total_seconds()
    if sec < 120:
        return "только что"
    if sec < 3600:
        return f"{int(sec // 60)} мин назад"
    if t.date() == datetime.now().date():
        return f"{int(sec // 3600)} ч назад"
    if t.date() == (datetime.now() - timedelta(days=1)).date():
        return "вчера в " + t.strftime("%H:%M")
    return t.strftime("%d.%m.%Y")


def admin_console():
    """Сводка для «Обзора» пульта Мастера: кто сейчас на сайте (опрос за последние 3 минуты),
    подключён ли телевизор и что на нём."""
    t = time.time()
    online = {uid for uid, seen in PUSH_SEEN.items() if t - seen < 180}
    specs = {r[0] for r in get_db().execute("SELECT id FROM users WHERE role = 'spectator'")}
    scr = tv_screen_row()
    heroes = {}
    for ch in get_db().execute("SELECT id, name, portrait, owner_id FROM characters WHERE owner_id IS NOT NULL AND status != 'dead' ORDER BY name"):
        heroes.setdefault(ch["owner_id"], []).append(dict(ch))
    return {"online": online, "tv_online": bool(online & specs), "tv_page": TV_PAGES.get(scr["page"], "Отряд"), "heroes": heroes}


# --------------------------------------------------------------------------
# Резервные копии: копия базы при каждом начале сессии, вручную и полный архив папки data/
# --------------------------------------------------------------------------
BACKUP_NAME_RE = re.compile(r"(auto|manual)-\d{8}-\d{6}(-[\w-]{0,40})?\.db")


def backup_db(reason="", auto=True):
    """Согласованная копия базы (sqlite backup — безопасно и во время записи) в data/backups.
    Автоматических копий хранится BACKUP_KEEP, ручные не удаляются. Возвращает имя файла или None."""
    try:
        os.makedirs(BACKUP_DIR, exist_ok=True)
        slug = re.sub(r"[^\w-]+", "-", reason.strip().lower(), flags=re.UNICODE).strip("-")[:40]
        name = ("auto-" if auto else "manual-") + datetime.now().strftime("%Y%m%d-%H%M%S") + (f"-{slug}" if slug else "") + ".db"
        db_copies.save(DB_PATH, os.path.join(BACKUP_DIR, name))
        autos = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("auto-") and f.endswith(".db")
                       and db_copies.whole(os.path.join(BACKUP_DIR, f)))          # негодные места среди двадцати не занимают
        for old in autos[:-BACKUP_KEEP]:
            os.remove(os.path.join(BACKUP_DIR, old))
        return name
    except (OSError, sqlite3.Error) as e:      # копия не должна мешать игре
        app.logger.warning("Не удалось сделать копию базы: %s", e)
        if has_request_context():
            g.backup_why = db_copies.why(e)
            if auto:           # копию делал сайт, а не Мастер: сам он о сбое не узнал бы
                notify_admins(f"Копия базы не сохранилась: {g.backup_why}. Пока её нет, вернуться к этому моменту нельзя: сделайте копию вручную.",
                              url_for("admin") + "#backup")
        return None


def backup_when_text(ts):
    """«сегодня в 19:02», «вчера в 21:05», «12.11.2026 в 19:02» — для ленты копий."""
    t = _parse_ts(ts)
    if not t:
        return ts
    if t.date() == datetime.now().date():
        return "сегодня в " + t.strftime("%H:%M")
    if t.date() == (datetime.now() - timedelta(days=1)).date():
        return "вчера в " + t.strftime("%H:%M")
    return t.strftime("%d.%m.%Y в %H:%M")


def list_backups():
    if not os.path.isdir(BACKUP_DIR):
        return []
    out = []
    for f in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if BACKUP_NAME_RE.fullmatch(f):
            p = os.path.join(BACKUP_DIR, f)
            st = os.stat(p)
            m = re.match(r"(auto|manual)-(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)\d\d-?(.*)\.db", f)
            when = f"{m.group(4)}.{m.group(3)}.{m.group(2)} {m.group(5)}:{m.group(6)}"
            ts = f"{m.group(2)}-{m.group(3)}-{m.group(4)} {m.group(5)}:{m.group(6)}:00"
            size = st.st_size
            out.append({"name": f, "auto": m.group(1) == "auto", "size": size, "when": when, "ok": db_copies.whole(p),
                        "when_text": backup_when_text(ts), "reason": m.group(7).replace("-", " "),
                        "size_text": (f"{size / 1048576:.1f} МБ" if size >= 1048576 else f"{max(1, round(size / 1024))} КБ").replace(".", ",")})
    return out


def backup_path(name):
    if not BACKUP_NAME_RE.fullmatch(name or "") or not os.path.isfile(os.path.join(BACKUP_DIR, name)):
        abort(404)
    return os.path.join(BACKUP_DIR, name)


@app.route("/admin/backup", methods=["POST"])
@admin_required
def backup_action():
    action = request.form.get("action")
    if action == "make":
        name = backup_db(request.form.get("reason", "") or "вручную", auto=False)
        flash(f"Копия базы сохранена: {name}." if name else f"Не удалось сохранить копию: {g.backup_why}.",
              "ok" if name else "error")
    elif action == "delete":
        os.remove(backup_path(request.form.get("name")))
        flash("Копия удалена.", "ok")
    elif action == "restore":
        path = backup_path(request.form.get("name"))
        if not db_copies.whole(path, deep=True):
            flash("Эта копия повреждена, восстановить из неё нельзя. База осталась прежней.", "error")
            return redirect(url_for("admin") + "#backup")
        before = backup_db("перед восстановлением", auto=False)
        if not before:
            flash(f"Восстановление отменено: не удалось сохранить текущее состояние, {g.backup_why}.", "error")
            return redirect(url_for("admin") + "#backup")
        db = g.pop("db", None)
        if db is not None:
            db.close()
        try:
            with closing(sqlite3.connect(path)) as src, closing(sqlite3.connect(DB_PATH)) as dst, dst:
                src.backup(dst)
        except sqlite3.Error as e:
            app.logger.warning("Не удалось восстановить базу из копии: %s", e)
            flash(f"Восстановить не удалось: {db_copies.why(e)}. База осталась прежней.", "error")
            return redirect(url_for("admin") + "#backup")
        init_db()        # копия могла быть сделана старой версией сайта — добавим новые таблицы и колонки
        flash(f"База восстановлена из копии {request.form.get('name')}. Текущее состояние до восстановления "
              f"сохранено как {before}, к нему можно вернуться.", "ok")
    return redirect(url_for("admin") + "#backup")


@app.route("/admin/backup/<name>")
@admin_required
def backup_download(name):
    return send_file(backup_path(name), as_attachment=True, download_name=name)


@app.route("/admin/backup.zip")
@admin_required
def backup_zip():
    """Полный архив: база (согласованная копия) и все файлы Мастера из папки data/ (turntables/db_copies.py)."""
    tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    tmp.close()
    try:
        db_copies.pack(DB_PATH, DATA_DIR, tmp.name)
    except (OSError, sqlite3.Error) as e:
        app.logger.warning("Не удалось собрать полный архив: %s", e)
        flash(f"Архив не собрался: {db_copies.why(e)}.", "error")
        return redirect(url_for("admin") + "#backup")

    @after_this_request
    def _cleanup(resp):
        resp.call_on_close(lambda: os.path.exists(tmp.name) and os.remove(tmp.name))
        return resp
    return send_file(tmp.name, as_attachment=True,
                     download_name=datetime.now().strftime("turntables-backup-%Y-%m-%d-%H%M.zip"))


def admin_users():
    return get_db().execute(
        "SELECT u.*, (SELECT COUNT(*) FROM revisions r WHERE r.edited_by = u.id)"
        " + (SELECT COUNT(*) FROM character_revisions r WHERE r.edited_by = u.id) AS edits,"
        " (SELECT COUNT(*) FROM characters c WHERE c.owner_id = u.id) AS chars"
        " FROM users u ORDER BY CASE WHEN u.is_admin = 1 THEN 0"
        " WHEN u.role = 'spectator' THEN 1 ELSE 2 END, u.id").fetchall()


@app.errorhandler(403)
def forbidden(e):
    why = getattr(e, "description", None)          # отказ с пояснением: abort(403, "Персонаж без сознания и не может действовать.")
    stock = "You don't have the permission to access the requested resource"
    own_words = isinstance(why, str) and why and not why.startswith(stock)
    return render_template("error.html", code=403, message=why if own_words else "Сюда вам нельзя."), 403


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, message="Страница не найдена."), 404


@app.errorhandler(400)
def bad_request(e):
    return render_template("error.html", code=400, message=e.description), 400


@app.errorhandler(413)
def too_large(_e):
    return render_template("error.html", code=413, message="Файл слишком большой."), 413


@app.route("/api/player/session", methods=["GET", "POST"])
def player_api_session():
    """Начало сессии для нативного клиента; используются обычные cookie и CSRF сайта."""
    if request.method == "POST":
        user, pause = sign_in(request.form.get("username", ""), request.form.get("password", ""))
        if pause:
            return {"error": login_guard.text(pause), "retry_after": pause}, 429, {"Retry-After": str(pause)}
        if not user:
            return {"error": "Неверный логин или пароль."}, 401
        if user["is_admin"] or is_spectator(user):
            return {"error": "Это приложение предназначено для аккаунта игрока."}, 403
        if ritual_live.in_open_run(get_db(), user["id"]):       # сбор проходит на сайте: звезда зажигается там
            return {"error": ritual_live.NATIVE_NOTE, "ritual": True}, 409
        start_session(user["id"], user["session_epoch"])
        session.permanent = True
        g.user = user
    user = current_user()
    if user and (user["is_admin"] or is_spectator(user)):
        return {"error": "Это приложение предназначено для аккаунта игрока."}, 403
    return {"csrf": csrf_token(), "username": user["username"] if user else None}


def player_api_user():
    user = current_user()
    return user if user and not user["is_admin"] and not is_spectator(user) else None


@app.route("/api/player/campaigns")
def player_api_campaigns():
    if not player_api_user():
        return {"error": "Войдите как игрок."}, 401
    preferred = preferred_campaign()
    return {"preferred": preferred["id"] if preferred else None,
            "campaigns": [{"id": c["id"], "title": campaign_title(c), "status": c["status"]}
                          for c in all_campaigns()]}


@app.route("/api/player/campaigns/<int:cid>/party")
def player_api_party(cid):
    user = player_api_user()
    if not user:
        return {"error": "Войдите как игрок."}, 401
    c = my_campaign(cid)
    chars = load_characters("c.campaign_id = ?", (cid,))
    heroes = []
    for ch in chars:
        tv = tracker_view(ch, editable=can_act_char(ch, c))
        # Явный список общедоступных полей: tracker_view содержит личные ресурсы и ячейки.
        hero = {"id": ch["id"], "name": ch["name"], "owner": ch["owner"],
                       "mine": ch["owner_id"] == user["id"], "editable": can_act_char(ch, c), "race": ch["race_name"],
                       "class": ch["class_name"], "level": tv["level"], "status": ch["status"],
                       "classes": [{"name": p["cls"]["name"], "level": p["level"]} for p in multiclass.parts(ch["calc"]) if p.get("cls")],
                       "hp": tv["hp"], "hp_max": tv["hp_max"], "conditions": [
                           {"name": condition["name"], "rounds": condition["rounds"]}
                           for condition in tv["conditions"]],
                       "exhaustion": tv["exhaustion"],
                       "concentration": tv["conc"]["spell"] if tv["conc"] else None}
        if ch["owner_id"] == user["id"]:
            hero["personal"] = {"ac": tv["ac_result"]["value"], "temp": tv["temp"], "death": tv["death"],
                                "conc_check": tv["conc_check"], "con_save": tv["con_save"],
                                "inspiration": tv["inspiration"], "slots": tv["slots"],
                                "resources": [{"name": r["name"], "cur": r["cur"], "max": r["max"]}
                                              for r in tv["resources"]]}
        heroes.append(hero)
    return {"campaign": campaign_title(c), "heroes": heroes}


@app.route("/api/player/characters/<int:cid>/hp", methods=["POST"])
def player_api_hp(cid):
    if not player_api_user():
        return {"error": "Войдите как игрок."}, 401
    ch = get_character(cid)
    if not can_act_char(ch):
        return {"error": "Сейчас нельзя изменить этого героя."}, 403
    if request.form.get("op") not in ("damage", "heal", "temp"):
        return {"error": "Неизвестное действие."}, 400
    amount = request.form.get("n", "")
    if len(amount) > 3 or not amount.isascii() or not amount.isdigit() or not 0 <= int(amount) <= 999:
        return {"error": "Введите число от 0 до 999."}, 400
    character_track(cid)  # Общие правила, журнал и проверка прав сайта.
    return {"ok": True}


@app.route("/api/player/characters/<int:cid>/tracker", methods=["POST"])
def player_api_tracker(cid):
    if not player_api_user():
        return {"error": "Войдите как игрок."}, 401
    ch = get_character(cid)
    if not can_act_char(ch):
        return {"error": "Сейчас нельзя изменить этого героя."}, 403
    op = request.form.get("op")
    if op == "slot":
        level, idx = request.form.get("level", ""), request.form.get("idx", "")
        if len(level) != 1 or level not in "123456789" or not idx.isascii() or not idx.isdigit() or len(idx) > 2:
            return {"error": "Неверная ячейка."}, 400
        slots = tracker_view(ch)["slots"]
        if int(level) > len(slots) or int(idx) >= slots[int(level) - 1]["max"]:
            return {"error": "Такой ячейки нет."}, 400
    elif op == "res_set":
        idx, cur = request.form.get("idx", ""), request.form.get("cur", "")
        if not (idx.isascii() and idx.isdigit() and len(idx) <= 2 and
                cur.isascii() and cur.isdigit() and len(cur) <= 3):
            return {"error": "Неверное значение ресурса."}, 400
        resources = tracker_view(ch)["resources"]
        i, value = int(idx), int(cur)
        if i >= len(resources) or value > resources[i]["max"]:
            return {"error": "Такого значения ресурса нет."}, 400
        resource = resources[i]
        if (request.form.get("name") != resource["name"] or
                request.form.get("before") != str(resource["cur"])):
            return {"error": "Ресурс изменился. Обновите данные и повторите действие."}, 409
        if abs(value - resource["cur"]) != 1:
            return {"error": "Значение можно изменить только на единицу."}, 400
    elif op != "inspiration":
        return {"error": "Неизвестное действие."}, 400
    character_track(cid)
    return {"ok": True}


from turntables import player_api
player_api.register(app, globals())

RESTART_EXIT_CODE = 75       # с этим кодом сайт выходит по кнопке «Перезапустить сайт»; tools/start.ps1 запускает его снова
app.jinja_env.globals["RESTART_BY_BUTTON"] = os.environ.get("DND_ALLOW_RESTART") == "1"   # кнопка видна, только когда сайт запущен окном запуска


@app.route("/admin/restart", methods=["POST"])
@admin_required
def admin_restart():
    """Перезапуск сайта кнопкой Мастера: сайт выходит с кодом RESTART_EXIT_CODE, а окно запуска (tools/start.ps1)
    запускает его снова, а если Мастер нажал «Обновить» (turntables/site_update.py) — сперва ставит новую версию.
    Без окна запуска (python app.py) кнопки нет."""
    if os.environ.get("DND_ALLOW_RESTART") != "1":
        return {"ok": False, "error": "Перезапуск кнопкой работает, когда сайт запущен через Turntables.exe или «Запустить.bat»."}, 400
    threading.Timer(1.0, os._exit, args=(RESTART_EXIT_CODE,)).start()
    return {"ok": True}


import sys
from turntables import ritual_live
ritual_seat, ritual_login_arrival = ritual_live.install(sys.modules[__name__])
from turntables import campaign_sign
campaign_sign.install(sys.modules[__name__])  # знак кампании на сайте: /campaign/<id>/sign, camp_sign() и brand_sign() в шаблонах
from turntables import models3d
models3d.install(sys.modules[__name__])      # 3D-галерея: /models
from turntables import vtt
vtt.install(sys.modules[__name__])           # поле (виртуальный стол): /map/<id>/state, /token, …
travel_mod.install(sys.modules[__name__])    # путешествие по карте мира: /map/<id>/travel, /map/<id>/scale
from turntables import chapter
chapter.install(sys.modules[__name__])       # «Новая глава» — сцена начала и конца сессии: /campaign/<id>/session/chapter-preview
from turntables import session_zero
from turntables import zero_flow
from turntables import hero_veil
session_zero.install(sys.modules[__name__])  # нулевая сессия: пролог, настройки блока «Нулевая сессия»
zero_flow.install(sys.modules[__name__])     # нулевая сессия: записки, замок класса и расы, страница игрока
from turntables import hero_cards
hero_cards.install(sys.modules[__name__])    # карточки героев на телевизоре и раскрытие героя столу
hero_veil.install(sys.modules[__name__])     # загадка: неизвестный герой вместо нераскрытого, «Показать столу»
from turntables import items_plus
from turntables import loot_cards
loot_cards.install(sys.modules[__name__])    # сундук с несколькими предметами — раскрытие по картам: /fx/chest
from turntables import session_prep
session_prep.install(sys.modules[__name__])  # подготовка сессии и вступление: /campaign/<id>/prep, /session-file/<id>
from turntables import music
music.install(sys.modules[__name__])         # плеер фоновой музыки Мастера: /music, /music/control, /music/state
from turntables import random_tables
random_tables.install(sys.modules[__name__])  # таблицы случайностей: /tables, /campaign/<id>/tables
from turntables import updates as updates_mod
updates_mod.install(sys.modules[__name__])   # обновления: /updates и окно «Что нового» после обновления
from turntables import site_update
site_update.install(sys.modules[__name__])   # обновление с сайта: проверка раз в 3,5 минуты, «!» на кнопке перезапуска, /admin/update/*
from turntables import combat_plus
combat_plus.install(sys.modules[__name__])   # бой и правила: окно броска атаки, крит, причины ▲/▼
from turntables import subclass_mech
subclass_mech.install(sys.modules[__name__])   # облики и стойки подклассов из данных умений
from turntables import spell_burst
spell_burst.install(sys.modules[__name__])   # «Ледяной кинжал»: удар по одной цели и взрыв по всем рядом
from turntables import subclass_triggers
subclass_triggers.install(sys.modules[__name__])   # триггеры событий подклассов: ход, 0 хитов, заклинания
from turntables import fx_moments
fx_moments.install(sys.modules[__name__])    # сцены больших моментов: натуральные 20 и 1 — /fx/natural
from turntables import fx_table
fx_table.install(sys.modules[__name__])      # сцены с данными: «Бой!» и порядок ходов, итоги боя, привал, путь по карте
from turntables import lycanthropy
lycanthropy.scenes(sys.modules[__name__])    # сцена превращения: хозяину героя своя
rulings_mod.install(sys.modules[__name__])   # «Не по правилам» — решает Мастер: /rulings, очередь, хоумрулы
from turntables import reference as reference_mod
reference_mod.install(sys.modules[__name__])  # справочник-каталог и ширма Мастера: /ref, /ref/<раздел>/<id>
from turntables import briefs
briefs.install(sys.modules[__name__])         # пересказы умений и правки Мастера: /brief
from turntables import lss_skills
lss_skills.install(sys.modules[__name__])     # раздел умений для LSS и печатного листа: /character/<id>/skills
from turntables import action_win  # noqa: E402
action_win.install(sys.modules[__name__])     # окно «Действие»: плитки вместо списков, вся сумка, тексты под «?» — /campaign/<id>/action/about
from turntables import print_export
from turntables import tokens as tokens_mod
tokens_mod.install(sys.modules[__name__])     # токенатор: свой кадр фишки героя и НПС для поля — /token/<pc|npc>/<id>
from turntables import media as media_mod
media_mod.install(sys.modules[__name__])      # фото к статьям справочника и вики: альбом, видно игрокам, фишка существа на поле — /media/…
from turntables import item_pics
item_pics.install(sys.modules[__name__])      # картинка вещи: значок из набора или своя — /item-pic, /item-pic/set
print_export.install(sys.modules[__name__])   # печать карточек, заклинаний героя (9 на A4), статблоков; экспорт героя для Foundry VTT и Long Story Short
from turntables import lss_import
lss_import.install(sys.modules[__name__])     # загрузка героя из файла Long Story Short: /character/import-lss
from turntables import lss_update
lss_update.install(sys.modules[__name__])     # свежий файл LSS в уже созданного героя: /character/<id>/update-lss
from turntables import campaign_stats
campaign_stats.install(sys.modules[__name__])  # статистика кампании и сессии: /campaign/<id>/stats
from turntables import generators
generators.install(sys.modules[__name__])      # генераторы Мастера: /campaign/<id>/generators
from turntables import party_vote
party_vote.install(sys.modules[__name__])    # голосование отряда: /campaign/<id>/vote, /campaign/<id>/vote/cast
from turntables import sketchpad
sketchpad.install(sys.modules[__name__])     # листок для рисования: /campaign/<id>/sketches, /sketch/<id>
from turntables import calendars as calendars_mod
calendars_mod.install(sys.modules[__name__])  # календари мира: /calendars, редактор /calendars/<id>, выбор календаря кампании
from turntables import learn
learn.install(sys.modules[__name__])         # обучение: главы по механикам и полный туториал — /learn, /tutorial/…
spell_effects.install(sys.modules[__name__])  # заклинания, которые сайт применяет сам: после боя, облика и часов мира
from turntables import own_spells
own_spells.install(sys.modules[__name__])     # свои заклинания Мастера (/spells/my): в общем списке заклинаний
conc_holds.install(sys.modules[__name__])     # состояние держится, пока держится концентрация того, кто его наложил
from turntables import homebrew
homebrew.install(sys.modules[__name__])       # своё и правки справочника: расы, предыстории, черты, вещи, языки — /ref/<раздел>/new, …/<id>/edit
from turntables import class_forge
class_forge.install(sys.modules[__name__])    # мастерская классов: свои классы и подклассы Мастера — /ref/forge; после homebrew, он пересобирает наборы вариантов
from turntables import own_all
own_all.install(sys.modules[__name__])        # своё Мастера: одни названия кнопок и форм
from turntables import full_texts
full_texts.install(sys.modules[__name__])     # полные тексты правил, поправленные карандашом: поверх справочника, после homebrew и own_spells
from turntables import rule_nums
rule_nums.install(sys.modules[__name__])      # числа правил: темп, погоня, простой, свет — раздел настроек и окно на ширме /screen/nums
from turntables import rules_screen, screen_edit, screen_own, screen_traps
screen_edit.install(sys.modules[__name__])    # правки Мастера на ширме: карандаш у кусков текста, «Что изменено» — /screen/text
from turntables import print_edit as print_edit_mod
print_edit_mod.install(sys.modules[__name__])     # правка прямо на печатном листе: /character/<id>/print/edit
from turntables import hero_gifts
hero_gifts.install(sys.modules[__name__])     # «Дать или убрать» у одного героя: сопротивление, заклинание расы, боевой стиль
from turntables import boards
boards.install(sys.modules[__name__])         # доски вики — холсты Obsidian: показ в /wiki/<название>, /board/new, /board/edit/…
from turntables import sheets
sheets.install(sys.modules[__name__])         # таблицы вики — Excel, CSV, Sheet Plus: показ в /wiki/<название>, /sheet/new, /sheet/edit/…
from turntables import bases
bases.install(sys.modules[__name__])
from turntables import tags as wtags
wtags.install(sys.modules[__name__])          # метки вики: #метка в тексте и tags: в шапке — /articles?tag=…, /tags, облако          # базы вики — «Базы» Obsidian (.base): показ в /wiki/<название>, /base/new, /base/edit/…
from turntables import graph as wgraph
wgraph.install(sys.modules[__name__])          # граф статей вики на главной вики: /wiki-graph.json + static/wiki-graph.js
from turntables import packs as packs_mod
packs_mod.install(sys.modules[__name__])       # наборы снаряжения: «Распаковать», «Разложить в сундуке», «Вернуть набор»
from turntables import clock_effects
from turntables import speed_effects
clock_effects.install(sys.modules[__name__])   # одни часы для всех сроков: время в мире съедает эффекты КД, состояния, концентрацию
speed_effects.install(sys.modules[__name__])   # скорость на время: «Полёт», «Паук», зелья, крылья и сапоги
from turntables import spell_marks_homebrew

spell_marks_homebrew.install(sys.modules[__name__])   # homebrew-заклинания: что они делают сами
from turntables import afflictions
afflictions.install_clock(sys.modules[__name__])     # «Недуги»: сроки болезней и ядов по тем же часам
from turntables import lodging
lodging.install(sys.modules[__name__])         # ночлег в поселении: строка в окне долгого отдыха, уровни и цены
from turntables import medkit
medkit.install(sys.modules[__name__])          # хоумрул «Кости хитов — только с набором целителя»: заряды набора на коротком отдыхе
from turntables import books as books_mod
books_mod.install(sys.modules[__name__])       # книги для игроков: /campaign/<id>/books, читалка, полки, книга на телевизоре
from turntables import calm, gm_tools
calm.install(sys.modules[__name__])            # «Тихая сессия»: /campaign/<id>/calm
gm_tools.install(sys.modules[__name__])        # вид панели «За ширмой Мастера»: /campaign/<id>/gm-tools
from turntables import rest_choices as _rest_choices
_rest_choices.install(sys.modules[__name__])        # что герой выбирает заново после отдыха: строки окна «Что дал отдых»
from turntables import rest_day
rest_day.install(sys.modules[__name__])        # «Что дал отдых»: своё окно игрока утром — /rest-day/<id>
from turntables import rest_night
rest_night.install(sys.modules[__name__])      # долгий отдых в два шага: «Завершить», «Отдых прерван», «Кто на страже» — /rest/<id>/stop
from turntables import tool_uses
tool_uses.install(sys.modules[__name__])       # инструменты: окно на листе, просьбы Мастера, справочник — /tools/<инструмент>
from turntables import vault_watch
vault_watch.install(sys.modules[__name__])     # слежение за папкой Obsidian: /wiki/publish/obsidian, плашка у Мастера
level_start.install(sys.modules[__name__])     # «Повысить до стартового»: /character/<id>/to-start
from turntables import downtime
auras.install(sys.modules[__name__])
sidekicks.install(sys.modules[__name__])       # напарники: /npc/<id>/pal, окно «Сделать напарником», бой, отдых
downtime.install(sys.modules[__name__])        # простой между приключениями: /campaign/<id>/downtime
from turntables import shop as shop_mod
shop_mod.install(sys.modules[__name__])        # лавка торговца: /campaign/<id>/shops, /shop/<id>, витрина на телевизоре
from turntables import auction as auction_mod
auction_mod.install(sys.modules[__name__])     # аукцион: /campaign/<id>/auctions, /auction/<id>, зал на телевизоре
sky_mod.install(sys.modules[__name__])         # погода кампании для телевизора; дальше её дополняет дорога
journey_mod.install(sys.modules[__name__])     # дорога по дням: маршрут, день пути, «До ближайшего события» — /map/<id>/journey
from turntables import boons
boons.install(sys.modules[__name__])           # дары: /campaign/<id>/boons, раздел «Дары» на листе, сцена на телевизоре
from turntables import boon_duty
boon_duty.install(sys.modules[__name__])       # дары: стабилизация в начале хода и напоминания Мастеру на ширме
from turntables import contracts as contracts_mod
contracts_mod.install(sys.modules[__name__])   # договоры: /campaign/<id>/contracts, /contract/<id>, печать на телевизоре
from turntables import veils
veils.install(sys.modules[__name__])          # «Скрыть название от игроков»: карты, поля, книги
from turntables import torn_map as torn_mod
torn_mod.install(sys.modules[__name__])        # «Карта по кускам»: /campaign/<id>/torn, /torn/<id>, стол на телевизоре
from turntables import breakables
breakables.install(sys.modules[__name__])      # разрушаемые предметы: /campaign/<id>/breakable, /map/<id>/tough
from turntables import break_tools
break_tools.install(sys.modules[__name__])     # инструменты у предмета: снос построек, слабое место — /campaign/<id>/thing/<ключ>/tools
food_mod.install(sys.modules[__name__])        # еда и голод: котёл отряда, вода, порча — /campaign/<id>/food
food_tavern.install(sys.modules[__name__])     # меню таверны: /campaign/<id>/taverns, /tavern/<id>
from turntables import tavern_games
tavern_games.install(sys.modules[__name__])    # игры в таверне: /campaign/<id>/table, стол на телевизоре
from turntables import tool_works
tool_works.install(sys.modules[__name__])      # ремесло за отдых: еда повара, алхимия, стрелы — /rest/<id>/<герой>/work
stage_mod.install(sys.modules[__name__])       # «Сцены за столом» на телевизоре: /campaign/<id>/stage
from turntables import map_extra, map_fog, map_fonts, map_labels, map_dive, map_links, map_marks, own_fonts, pic_import, plan_map, town_event, town_focus, town_life, town_look, town_map, town_talk, world_map
world_map.install(sys.modules[__name__])       # нарисованные карты: редактор /campaign/<id>/world/new, /map/<id>/draw
map_fog.install(sys.modules[__name__])         # туман на карте мира: /map/<id>/veil, картинка для игроков
from turntables import faction_debts, faction_deeds, faction_lands, faction_letters, faction_plans, faction_ranks, faction_session, faction_trade, factions as factions_mod
factions_mod.install(sys.modules[__name__])    # фракции: /campaign/<id>/factions, /faction/<id>, герб /crest/…, плашка на телевизоре
faction_deeds.install(sys.modules[__name__])   # «Кому это важно?» после дела, боя и договора
faction_plans.install(sys.modules[__name__])   # планы фракций и «Прошла неделя»
faction_ranks.install(sys.modules[__name__])   # новое звание героя: сцена с гербом
faction_debts.install(sys.modules[__name__])   # долги и услуги
faction_session.install(sys.modules[__name__])   # что изменилось за сессию
faction_trade.install(sys.modules[__name__])     # ступень в лавке и в договоре
faction_letters.install(sys.modules[__name__])   # письмо от фракции: герб на печати
faction_lands.install(sys.modules[__name__])     # владения на картах: /map/<id>/land, /map/<id>/lands.png
from turntables import faction_realms
faction_realms.install(sys.modules[__name__])    # страны нарисованной карты и фракции: /campaign/<id>/world/realm
from turntables import group_patron
group_patron.install(sys.modules[__name__])      # покровитель отряда: /campaign/<id>/patrons, /patron/<id>/edit
map_marks.install(sys.modules[__name__])       # метки игроков на карте мира: /map/<id>/marks
boss_phases.install(sys.modules[__name__])     # «Фазы босса»: пороги, смена облика — /campaign/<id>/boss
boss_more.install(sys.modules[__name__])       # картинка босса, подмога, смена по раунду и гибели союзника, фазы в итогах боя
from turntables import boon_band
boon_band.install(sys.modules[__name__])       # «Воины Валгаллы»: отряд духов, «Удар отряда» — /band/<id>/strike
map_extra.install(sys.modules[__name__])       # копия, обрывок и печать карты мира: /map/<id>/copy, /scrap, /print
pic_import.install(sys.modules[__name__])      # PSD, TIFF и BMP картой или полем: /maps/convert
own_fonts.install(sys.modules[__name__])       # свои шрифты: /fonts/own, data/fonts
map_fonts.install(sys.modules[__name__])       # шрифты для карт: /fonts/maps
map_labels.install(sys.modules[__name__])      # надписи поверх карты: /map/<id>/labels
map_links.install(sys.modules[__name__])       # регионы, другое время и слои карты мира: /map/<id>/link
town_map.install(sys.modules[__name__])        # города и деревни: редактор /campaign/<id>/town/new, /map/<id>/town
map_dive.install(sys.modules[__name__])        # вход в место с карты мира: /map/<id>/dive/<место>
town_look.install(sys.modules[__name__])       # город днём, вечером и ночью: картинка по часам мира
town_life.install(sys.modules[__name__])       # город живёт: путь по улицам, /map/<id>/life
town_focus.install(sys.modules[__name__])      # подлёт к дому на телевизоре: /map/<id>/focus
town_event.install(sys.modules[__name__])      # беда и праздник в городе: /map/<id>/event
town_talk.install(sys.modules[__name__])       # слухи жильцов и связи между домами: /map/<id>/talk
from turntables import reach
reach.install(sys.modules[__name__])           # куда дойдём за день, два и три: /map/<id>/reach
from turntables import woes
woes.install(sys.modules[__name__])            # война, чума, голод, мятеж и потоп на карте мира: /map/<id>/woe
init_db()

if __name__ == "__main__":
    host = os.environ.get("DND_HOST", "127.0.0.1")
    port = int(os.environ.get("DND_PORT", "5000"))
    ssl = None
    if HTTPS:
        try:
            from turntables import tls
            crt, key, _ca = tls.ensure(TLS_DIR, SITE_NAME)
            ssl = (crt, key)
            names, ips = tls.local_addresses()
            print(" * HTTPS включён. Адреса: " + ", ".join(f"https://{a}:{port}" for a in ips if a != "127.0.0.1"))
            print(f" * Сертификат для телефонов: https://<адрес>:{port}/ca.crt (см. README → HTTPS)")
        except ImportError:
            print(" ! Для HTTPS нужен пакет cryptography: pip install -r requirements.txt. Запускаю по HTTP.")
            app.config["SESSION_COOKIE_SECURE"] = False
    print(f" * Вики запущена: {'https' if ssl else 'http'}://localhost:{port}")
    app.run(host=host, port=port, debug=bool(os.environ.get("DND_DEBUG")), ssl_context=ssl)
