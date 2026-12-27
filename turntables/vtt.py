"""Поле — виртуальный стол на основе карты кампании.

Поле — строка campaign_maps с kind = 'field': картинка, сетка, фишки. Здесь — данные (SCHEMA, upgrade), библиотека полей,
фишки и их связь с героями, НПС, бестиарием и участниками боя, ревизии и дельты для опроса, отмена и история поля,
указки, вид телевизора и бой на поле. Правило безопасности одно: всё, что уходит зрителю, собирает token_view/state
по его роли — спрятанное и закулисье игрокам и телевизору не отправляются вовсе.

Подключение: install(app_module) в конце app.py; SCHEMA и upgrade(db) вызывает init_db.
"""
import io
import json
import math
import os
import random
import re
import shutil
import time
import types
import uuid

from flask import abort, g, redirect, render_template, request, url_for

from . import boons
from . import marks as M
from . import speeds as SP
from . import table_seen
from . import vtt_fog
from . import vtt_geom as G
from . import vtt_aoe
from . import vtt_zones
from . import vtt_table as T
from . import vtt_draw
from . import vtt_prep
from . import vtt_weather
from . import vtt_floors
from . import vtt_chase
from . import plan_map
from . import vtt_api
from . import vtt_tiles
from . import vtt_sound
from . import vtt_video
from . import vtt_play
from . import vtt_secret
from . import vtt_fx as VFX
from . import vtt_high
from . import vtt_many
from . import vtt_mount
from . import vtt_aoo
from . import vtt_saves
from . import vtt_strike
from . import vtt_stunt
from . import vtt_reach
from . import vtt_tactic
from . import vtt_vision
from . import vtt_walls

SCHEMA = """
CREATE TABLE IF NOT EXISTS vtt_tokens (       -- фишки поля; связь с героем, НПС, участником боя — ключом actor, без внешних ключей
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id     INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    actor      TEXT NOT NULL DEFAULT '',      -- pc:12 | npc:3 | en:57 (участник боя) | mon:srd:goblin | obj:…
    monster    TEXT NOT NULL DEFAULT '',      -- ссылка бестиария; остаётся после боя
    name       TEXT NOT NULL DEFAULT '',
    label      TEXT NOT NULL DEFAULT '',      -- номер одинаковых существ: «3»
    side       TEXT NOT NULL DEFAULT 'enemy', -- ally | enemy | neutral
    x          REAL NOT NULL DEFAULT 0,       -- центр, пиксели исходной картинки
    y          REAL NOT NULL DEFAULT 0,
    size       TEXT NOT NULL DEFAULT 'medium',
    w          REAL,
    h          REAL,
    elev       INTEGER NOT NULL DEFAULT 0,
    rot        REAL NOT NULL DEFAULT 0,
    hidden     INTEGER NOT NULL DEFAULT 0,
    locked     INTEGER NOT NULL DEFAULT 0,
    tv_hide    INTEGER NOT NULL DEFAULT 0,
    img        TEXT NOT NULL DEFAULT '',
    style      TEXT NOT NULL DEFAULT 'circle',
    hp         INTEGER,                       -- только у существ вне боя; у героев и участников — из трекера и боя
    hp_max     INTEGER,
    data       TEXT NOT NULL DEFAULT '{}',    -- скорости, чувства, заметка Мастера, отметки
    move       TEXT NOT NULL DEFAULT '{}',
    rev        INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_vtt_tokens_map ON vtt_tokens(map_id);
CREATE INDEX IF NOT EXISTS idx_vtt_tokens_actor ON vtt_tokens(actor);
CREATE TABLE IF NOT EXISTS vtt_ops (          -- операции поля: id — сквозная ревизия; before/after — для отмены и повтора
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id     INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    user_id    INTEGER,
    kind       TEXT NOT NULL,                 -- add | move | edit | del (отменяемые) | field | link | undo | redo
    obj        TEXT NOT NULL DEFAULT '[]',    -- номера затронутых фишек
    before     TEXT NOT NULL DEFAULT '{}',
    after      TEXT NOT NULL DEFAULT '{}',
    label      TEXT NOT NULL DEFAULT '',      -- строка истории: «Торин: перемещение»
    undone     INTEGER NOT NULL DEFAULT 0,    -- 1 — отменена (можно повторить), 2 — отменена насовсем
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_vtt_ops ON vtt_ops(map_id, id);
CREATE TABLE IF NOT EXISTS vtt_pings (        -- указки и «смотрите сюда»; живут 10 секунд
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    map_id     INTEGER NOT NULL REFERENCES campaign_maps(id) ON DELETE CASCADE,
    user_id    INTEGER,
    x          REAL NOT NULL,
    y          REAL NOT NULL,
    kind       TEXT NOT NULL DEFAULT 'ping',  -- ping | look
    who        TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL
);
"""

SIZES = {"tiny": .5, "small": 1, "medium": 1, "large": 2, "huge": 3, "gargantuan": 4}      # сторона пространства в клетках
SIZE_NAMES = {"tiny": "Крошечный", "small": "Маленький", "medium": "Средний", "large": "Большой", "huge": "Огромный",
              "gargantuan": "Громадный"}
SIZE_RU = (("крош", "tiny"), ("мален", "small"), ("средн", "medium"), ("больш", "large"), ("огромн", "huge"), ("громадн", "gargantuan"))
SIDES = {"ally": "Союзник", "enemy": "Враг", "neutral": "Нейтральный"}
VTT_DEFAULTS = dict({"v": 1, "number_on_reveal": True, "tv_on_combat": True, "corpses": "keep"}, **vtt_play.DEFAULTS)
SCHEMA += vtt_play.SCHEMA            # фаза 2: местность, заявки на ход, линейки
SCHEMA += vtt_fog.SCHEMA             # фаза 3: операции ручного тумана
SCHEMA += vtt_walls.SCHEMA           # фаза 4: стены и двери
SCHEMA += vtt_vision.SCHEMA          # фаза 5: источники света и маски видимости
SCHEMA += vtt_secret.SCHEMA          # фаза 8: кто что заметил
SCHEMA += vtt_prep.SCHEMA            # фаза 10: группы врагов
GRID_TYPES = ("square", "hex_flat", "hex_pointy", "none")
PATTERNS = {"stone": ("Камень", (92, 90, 88)), "grass": ("Трава", (74, 104, 62)), "sand": ("Песок", (190, 168, 122)),
            "wood": ("Доски", (120, 88, 58)), "parchment": ("Пергамент", (214, 196, 160)), "dark": ("Тьма", (26, 24, 30))}
MAX_BYTES, MAX_SIDE, MAX_PIXELS = 40 * 1024 * 1024, 16384, 100_000_000
OPS_KEEP, DELTA_MAX, HISTORY = 2000, 500, 50
UNDOABLE = ("add", "move", "edit", "del")
MISS = "Хиты и состояния остались: после этого шага в журнале есть новые записи. Отмените сначала их."
PING_TTL = 10
TOKEN_COLS = ("id", "map_id", "actor", "monster", "name", "label", "side", "x", "y", "size", "w", "h", "elev", "rot", "hidden",
              "locked", "tv_hide", "img", "style", "hp", "hp_max", "data", "move", "rev", "created_at", "updated_at")
FILE_KEYS = {"screen2048": "s2048", "screen4096": "s4096", "thumb": "thumb"}

_cache = {}            # (кампания, роль) → живые данные героев, НПС и участников боя на версию кампании
_last_ping = {}        # пользователь → время последней указки
_tv = {"aspect": 16 / 9}


def upgrade(db):
    """Новые колонки существующих таблиц (вызывается из init_db после создания таблиц)."""
    def cols(table):
        return {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
    have = cols("campaign_maps")
    for col, ddl in (("kind", "TEXT NOT NULL DEFAULT 'world'"),          # world — карта мира, field — поле
                     ("folder", "TEXT NOT NULL DEFAULT ''"),
                     ("grid_type", "TEXT NOT NULL DEFAULT 'square'"),      # square | hex_flat | hex_pointy | none
                     ("grid_px", "REAL"), ("grid_px_y", "REAL"),           # клетка в пикселях картинки
                     ("grid_ox", "REAL NOT NULL DEFAULT 0"), ("grid_oy", "REAL NOT NULL DEFAULT 0"),
                     ("grid_ft", "INTEGER NOT NULL DEFAULT 5"),
                     ("files", "TEXT NOT NULL DEFAULT '{}'"),              # экранные копии и миниатюра
                     ("settings", "TEXT NOT NULL DEFAULT '{}'"),
                     ("prepared", "INTEGER NOT NULL DEFAULT 0"),
                     ("scale_mi", "REAL"),
                     ("rev", "INTEGER NOT NULL DEFAULT 0"),                # ревизия поля — номер последней операции
                     ("vision_rev", "INTEGER NOT NULL DEFAULT 0"),
                     ("updated_at", "TEXT NOT NULL DEFAULT ''")):
        if col not in have:
            db.execute(f"ALTER TABLE campaign_maps ADD COLUMN {col} {ddl}")
    if "vtt" not in cols("campaigns"):
        db.execute("ALTER TABLE campaigns ADD COLUMN vtt TEXT NOT NULL DEFAULT '{}'")       # настройки поля на кампанию
    have = cols("combats")
    if "map_id" not in have:          # поле боя; без внешнего ключа: отмена боя вставляет строку заново, поле могли удалить
        db.execute("ALTER TABLE combats ADD COLUMN map_id INTEGER")
    if "mode" not in have:
        db.execute("ALTER TABLE combats ADD COLUMN mode TEXT NOT NULL DEFAULT 'battle'")
    have = cols("tv_screen")
    for col, ddl in (("view", "TEXT NOT NULL DEFAULT '{}'"), ("calib", "TEXT NOT NULL DEFAULT '{}'"),
                     ("blackout", "INTEGER NOT NULL DEFAULT 0")):
        if col not in have:
            db.execute(f"ALTER TABLE tv_screen ADD COLUMN {col} {ddl}")
    have = cols("vtt_walls")           # фаза 8: Сл «заметить тайную дверь», прочность (КД и хиты) двери или стены
    for col in ("dc_find", "hp", "hp_max", "ac"):
        if col not in have:
            db.execute(f"ALTER TABLE vtt_walls ADD COLUMN {col} INTEGER")
    have = cols("vtt_lights")          # луч фонаря «бычий глаз»: ширина и направление
    for col, ddl in (("cone", "INTEGER"), ("dir", "REAL")):
        if col not in have:
            db.execute(f"ALTER TABLE vtt_lights ADD COLUMN {col} {ddl} NOT NULL DEFAULT 0")


# ---------------------------------------------------------------- разбор строк бестиария и геометрия
def jload(raw, default=None):
    try:
        v = json.loads(raw or "")
    except (TypeError, ValueError):
        return {} if default is None else default
    return v if isinstance(v, type({} if default is None else default)) else ({} if default is None else default)


def size_key(text):
    """«Большой», «Маленький (рост около 3 футов…)» → large, small."""
    t = (text or "").strip().lower()
    return next((k for ru, k in SIZE_RU if t.startswith(ru)), "")


def parse_speed(text):
    """«40 фт., летая 80 фт.» → {walk: 40, fly: 80}."""
    out = {}
    for part in re.split(r"[,;]", text or ""):
        m = re.search(r"(\d+)\s*фт", part)
        if not m:
            continue
        p = part.lower()
        key = "fly" if "лет" in p else "swim" if "плав" in p else "climb" if "лаз" in p else "burrow" if "коп" in p else "walk"
        out.setdefault(key, int(m.group(1)))
    return out


def pal_name(name):
    """«Дух зверя (спутник Лира)» → «Дух зверя»: на поле хозяин назван в карточке фишки, а не в подписи."""
    return re.sub(r"^(Воин) Валгаллы (?=\d)", r"\1 ", re.sub(r" \(спутник [^()]*\)$", "", name or ""))          # отряд стоит вплотную: «Воин 3»


def parse_senses(text):
    """«тёмное зрение 60 фт., пассивное Восприятие 9» → {darkvision: 60}."""
    out = {}
    for part in re.split(r"[,;]", text or ""):
        m = re.search(r"(\d+)\s*фт", part)
        if not m:
            continue
        p = part.lower().replace("ё", "е")
        key = ("darkvision" if "темное" in p else "blindsight" if "слеп" in p else "truesight" if "истин" in p
               else "tremorsense" if "вибрац" in p else "")
        if key:
            out[key] = int(m.group(1))
    return out


def grid_of(m):
    px = m["grid_px"] or 70.0
    return px, (m["grid_px_y"] or px), m["grid_ox"] or 0.0, m["grid_oy"] or 0.0


def snap(m, x, y, size):
    """Центр фишки по правилам размера (turntables/vtt_geom.py: snap): клетки, четверти, пересечения, гексы."""
    px, py, ox, oy = grid_of(m)
    return G.snap({"type": m["grid_type"], "px": px, "py": py, "ox": ox, "oy": oy}, x, y, size)


def formation(n, x, y, step_x, step_y):
    """Места для n фишек «строем» вокруг точки: ряды по ⌈√n⌉."""
    cols = max(1, math.ceil(math.sqrt(n)))
    rows = math.ceil(n / cols)
    return [(x + (i % cols - (cols - 1) / 2) * step_x, y + (i // cols - (rows - 1) / 2) * step_y) for i in range(n)]


def hp_expr(raw, cur, mx):
    """Запись хитов как в бою: «-7» — урон, «+5» — лечение, «12» — точное значение. None — не понято."""
    s = (raw or "").strip().replace("−", "-").replace(" ", "")
    if not re.fullmatch(r"[+-]?\d{1,5}", s):
        return None
    n = int(s)
    v = (cur or 0) + n if s[0] in "+-" else n
    return max(0, min(v, mx) if (mx and s[0] == "+") else v)


# ---------------------------------------------------------------- картинки поля
def check_image(data):
    """Размер и целостность картинки: возвращает текст ошибки или None."""
    from PIL import Image
    if len(data) > MAX_BYTES:
        return "Карта больше 40 МБ, уменьшите картинку."
    try:
        with Image.open(io.BytesIO(data)) as im:
            w, h = im.size
            if w > MAX_SIDE or h > MAX_SIDE or w * h > MAX_PIXELS:
                return "Картинка слишком большая: не больше 16 384 px по стороне и 100 млн пикселей."
            im.verify()
    except Exception:
        return "Не получилось прочитать картинку."
    return None


def make_copies(map_dir, name):
    """Экранные копии (WebP 4096 и 2048 px по длинной стороне, если оригинал больше) и миниатюра 512 px — в папке рядом
    с оригиналом. Возвращает (files, ширина, высота) — размер с учётом поворота из EXIF."""
    from PIL import Image, ImageOps
    base = os.path.splitext(name)[0]
    out_dir = os.path.join(map_dir, base)
    os.makedirs(out_dir, exist_ok=True)
    files = {"v": 1}
    with Image.open(os.path.join(map_dir, name)) as src:
        if getattr(src, "is_animated", False):
            src.seek(0)
        im = ImageOps.exif_transpose(src)
        im = im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB")
        w, h = im.size
        for key, side in (("s4096", 4096), ("s2048", 2048)):
            if max(w, h) > side:
                c = im.copy()
                c.thumbnail((side, side), Image.LANCZOS)
                c.save(os.path.join(out_dir, f"screen-{side}.webp"), "WEBP", quality=85)
                files[key] = f"{base}/screen-{side}.webp"
        t = im.copy()
        t.thumbnail((512, 512), Image.LANCZOS)
        t.save(os.path.join(out_dir, "thumb.webp"), "WEBP", quality=80)
        files["thumb"] = f"{base}/thumb.webp"
    return files, w, h


def blank_image(cols, rows, pattern, cell=70):
    """Фон пустого поля: простой узор из шума (без сетки — её рисует сайт). Возвращает PNG."""
    from PIL import Image, ImageChops, ImageDraw
    w, h = cols * cell, rows * cell
    base = PATTERNS.get(pattern, PATTERNS["stone"])[1]
    rnd = random.Random(f"{pattern}-{cols}-{rows}")
    im = Image.new("RGB", (w, h), base)
    for scale, amount in ((24, 22), (6, 12)):               # крупные пятна и мелкая зернистость
        sw, sh = max(2, w // scale), max(2, h // scale)
        noise = Image.frombytes("L", (sw, sh), bytes(rnd.randrange(128 - amount, 128 + amount) for _ in range(sw * sh)))
        noise = noise.resize((w, h), Image.BICUBIC)
        im = ImageChops.multiply(im, Image.merge("RGB", [noise.point(lambda v: min(255, v * 2))] * 3))
    d = ImageDraw.Draw(im)
    if pattern == "wood":
        dark = tuple(int(v * .72) for v in base)
        for y in range(0, h, cell // 2):
            d.line([(0, y), (w, y)], fill=dark, width=2)
            for x in range(rnd.randrange(cell), w, cell * 3):
                d.line([(x, y), (x, y + cell // 2)], fill=dark, width=2)
    elif pattern == "stone":
        dark = tuple(int(v * .78) for v in base)
        for y in range(0, h, cell):
            d.line([(0, y), (w, y)], fill=dark, width=2)
        for x in range(0, w, cell):
            d.line([(x, 0), (x, h)], fill=dark, width=2)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def name_grid_hint(filename, w, h):
    """«Склеп 30x20.png» — столбцы × ряды в названии файла: размер клетки или None."""
    m = re.search(r"(\d{1,3})\s*[xх×]\s*(\d{1,3})", filename or "", re.I)
    if not m:
        return None
    cols, rows = int(m.group(1)), int(m.group(2))
    if cols < 2 or rows < 2 or abs(w / cols - h / rows) > max(2, w / cols * .08):
        return None
    return w / cols


def picture_grid(path):
    """Сетка, нарисованная на картинке (turntables/vtt_autogrid.py): {"px", "py", "ox", "oy"} или None.
    Это подсказка при загрузке поля: без numpy и OpenCV или при сбое поле просто создаётся без неё."""
    try:
        from . import vtt_autogrid as AG
        g = AG.detect(path)
    except Exception:            # ImportError, битая картинка, нехватка памяти — загрузка поля важнее
        return None
    return {k: g[k] for k in ("px", "py", "ox", "oy")} if g else None


# ================================================================ подключение к приложению
def install(a):
    app, get_db, now = a.app, a.get_db, a.now
    bestiary, tracker = a.bestiary, a.tracker
    K = types.SimpleNamespace(jload=jload)          # общие помощники — для turntables/vtt_play.py (движение, линейки, местность)
    os.makedirs(a.MAP_DIR, exist_ok=True)

    # ---------------- кто смотрит и что ему можно ----------------
    def viewer():
        """gm — Мастер; tv — телевизор и «Глазами игрока» (g.tv_view); pl — игрок."""
        if a.is_admin():
            return "gm"
        if g.get("tv_view") or a.is_spectator():
            return "tv"
        return "pl"

    def on_tv(mid):
        scr = a.tv_screen_row()
        return scr["page"] == "map" and scr["arg"] == str(mid)

    def get_field(mid):
        """Поле, кампания и роль зрителя. Игроку — только показанное, телевизору — только то, что сейчас на ТВ."""
        m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ? AND kind = 'field'", (mid,)).fetchone()
        if m is None:
            abort(404)
        c = a.get_campaign(m["campaign_id"])
        role = viewer()
        if role == "pl" and not a.can_see_campaign(m["campaign_id"]):          # поле чужой кампании постороннему закрыто
            abort(403)
        if role == "tv" and not a.current_user()["is_admin"] and not on_tv(mid):
            abort(403)
        if role == "pl" and not m["published"]:
            abort(404)
        return m if role == "gm" else dict(m, title=a.map_name(m)), c, role

    def gm_field(mid):
        m, c, role = get_field(mid)
        if role != "gm":
            abort(403)
        return m, c

    def vtt_rules(c):
        r = dict(VTT_DEFAULTS, **jload(c["vtt"] if "vtt" in c.keys() else ""))
        return dict(r, aoo=vtt_play.aoo_of(r["aoo"]))

    def portrait(name):
        return url_for("portrait_file", name=name) if name else ""

    # ---------------- живые данные: герои, НПС, участники боя (на версию кампании) ----------------
    def conds_of(views):
        return [{"k": v["id"], "n": v["name"]} for v in views]

    def dodging(st, cid):
        """«Уклонение» (1.5): у фишки — значок щита."""
        return any(m["k"] == "dodge" for m in a.live_marks(st, cid))

    def actors(cid, role):
        """{ключ: {name, img, live, …}} и блок боя глазами роли. Пересчитывается, когда меняется версия кампании."""
        lv = get_db().execute("SELECT live_version FROM campaigns WHERE id = ?", (cid,)).fetchone()[0]
        # Загадка (hero_veil.py): Мастеру — все герои, кто бы ни запросил расчёт; игроку и ТВ — без чужих тайных,
        # поэтому их кэш у каждого свой: общий показал бы одному игроку тайного героя другого.
        me = (a.current_user() or {"id": 0})["id"] if role != "gm" else 0
        # И «глазами Мастера» считает не только Мастер (прицел игрока, атаки по возможности): без отметки, кто считал,
        # Мастеру доставался бы расчёт игрока — без хитов и КД врагов.
        ckey = (cid, role, me, a.is_admin())
        hit = _cache.get(ckey)
        if hit and hit["lv"] == lv and time.time() - hit["at"] < 20:
            return hit
        gm, db, info = role == "gm", get_db(), {}
        for ch in a.load_characters("c.campaign_id = ?", (cid,), everyone=True):
            if not gm and ch["veiled"] and ch["owner_id"] != me:
                continue
            st, ctx, calc = a.load_char_state(ch["id"]), a.char_ctx(ch), ch["calc"]
            hp = tracker.current_hp(st, ctx)
            info[f"pc:{ch['id']}"] = {
                "name": ch["name"], "img": a.token_url("pc", ch["id"], ch["portrait"]), "owner": ch["owner_id"], "status": ch["status"],
                "tok": a.token_info("pc", ch["id"], ch["portrait"], ch.get("portrait_crop") or "") if ch["portrait"] else None,
                "size": size_key((calc.get("race") or {}).get("size")) or "medium",
                "speed": SP.as_dict(calc.get("speeds")) or {"walk": calc.get("speed") or 30}, "senses": dict({"darkvision": calc["darkvision"]} if calc.get("darkvision") else {}, **parse_senses(boons.senses(calc))),
                "auras": a.auras.field(ch, st),
                "live": {"hp": hp, "max": tracker.max_hp(st, ctx), "temp": st["temp"], "conds": conds_of(a.condition_view(st, cid)), "exh": st["exhaustion"],
                         "conc": (st["conc"] or {}).get("spell", ""), "down": hp == 0, "death": st["death"] if hp == 0 else None,
                         "dead": ch["status"] == "dead", "dodge": dodging(st, cid),
                         "fx": VFX.line(hp, tracker.max_hp(st, ctx), st["temp"], conds_of(a.condition_view(st, cid)), st["conc"], st.get("conc_check"), st["death"] if hp == 0 else None,
                                        "dead" if ch["status"] == "dead" else "", st["exhaustion"], st.get("roll"), st.get("hit")),
                         "spd": M.speed_mods(st.get("marks"))}}          # нет ноги — вдвое, хромота −5 (таблицы случайностей)
        for r in db.execute("SELECT * FROM npcs WHERE campaign_id = ?", (cid,)):
            n, st, ctx = a.npc_info(r), a.load_npc_state(r["id"]), a.npc_ctx(r)
            live = {"conds": conds_of(a.condition_view(st, cid)), "exh": st["exhaustion"], "dodge": dodging(st, cid)}
            if (gm or "hp" in n["revealed"]) and ctx.hp_max:      # хиты НПС игрокам — только если Мастер открыл поле «Хиты»
                live.update(hp=tracker.current_hp(st, ctx), max=tracker.max_hp(st, ctx), temp=st["temp"])
            if gm and st["conc"]:
                live["conc"] = st["conc"].get("spell", "")
            pal = a.pal_of(r)
            if pal:                   # напарник: падает без сознания, как герой; ведущему — хиты и концентрация
                hp = tracker.current_hp(st, ctx)
                live.update(down=hp == 0, death=st["death"] if hp == 0 else None, dead=ctx.dead)
                if a.pal_mine(r):
                    live.update(hp=hp, max=tracker.max_hp(st, ctx), temp=st["temp"], conc=(st["conc"] or {}).get("spell", ""))
            live["fx"] = VFX.line(live.get("hp"), live.get("max"), live.get("temp"), live["conds"], live.get("conc"), None, live.get("death"), "dead" if live.get("dead") else "",
                                  st["exhaustion"], hit=st.get("hit"))
            info[f"npc:{r['id']}"] = {"name": n["name"] or "???", "img": a.token_url("npc", r["id"], r["portrait"]), "live": live,
                                      "tok": a.token_info("npc", r["id"], r["portrait"], r["portrait_crop"]) if gm and r["portrait"] else None}
            if pal:
                info[f"npc:{r['id']}"].update(owner=pal["lead"], pal=True, size=size_key(pal["sb"].get("size")) or "medium", speed=parse_speed(pal["sb"].get("speed")),
                                              senses=parse_senses(pal["sb"].get("senses")))
        combat = None
        cs = a.combat_state(cid)
        if cs:
            order, entries = [], cs["entries"]
            for i, it in enumerate(entries):
                key = it["akey"]
                if it["kind"] == "enemy":
                    live = {"conds": conds_of(it["conds"]), "exh": it["exhaustion"], "dead": bool(it.get("fallen")),
                            "dodge": any(m["k"] == "dodge" for m in it.get("marks") or [])}
                    if it["hp_visible"]:
                        live.update(hp=it["hp"], max=it["hp_max"], temp=it["temp"])
                    elif it.get("hp_pct") is not None:
                        live.update(pct=it["hp_pct"], word=it.get("hp_word", ""))
                    if it.get("conc"):
                        live["conc"] = it["conc"].get("spell", "")
                    live["fx"] = VFX.line(live.get("hp"), live.get("max"), live.get("temp"), live["conds"], live.get("conc"), exh=it["exhaustion"], roll=it.get("roll"), hit=it.get("hit"))
                    info[key] = {"name": it["name"], "img": "", "live": live}
                    a.boss_token(info[key], it["id"], gm)          # босс сменил фазу: скорость, чувства, статблок, картинка
                    if it.get("owner_name"):               # спутник героя: свой, ходит его хозяин
                        info[key].update(name=pal_name(it["name"]), of=it["owner_name"], owner=it.get("owner_uid"), own_sb=it.get("own_sb"))
                elif key in info and it.get("fallen"):
                    info[key]["live"]["dead"] = True
                if key in info and it.get("final"):          # добит только что: финал — на фишке (static/vtt-fx.js)
                    info[key]["live"]["fin"] = it["final"]
                hold = next((x.get("vs") for x in it.get("marks") or [] if x.get("k") == "cling"), "") if key in info else ""
                if hold:
                    info[key]["cling"] = hold          # держится на другом участнике (turntables/vtt_stunt.py)
                if key in info:
                    info[key]["cb"] = it["id"]
                    if gm:
                        info[key].update(ini=it["initiative"], ac=it.get("ac"), cb_max=it["hp_max"])
                row = {"cb": it["id"], "key": key, "name": it["name"], "ini": it["initiative"], "img": portrait(it["portrait"]),
                       "kind": it["kind"], "fallen": bool(it.get("fallen"))}
                if it["kind"] == "enemy" and it.get("owner_name"):
                    row.update(name=pal_name(it["name"]), of=it["owner_name"])
                if gm and it.get("hidden"):
                    row["hidden"] = True
                order.append(row)
            cur = cs["current"]
            nxt = None
            if cur and entries:            # следующий живой с инициативой — «на очереди»
                i = entries.index(cur)
                for step in range(1, len(entries)):
                    cand = entries[(i + step) % len(entries)]
                    if not cand.get("fallen") and cand["initiative"] is not None:
                        nxt = cand["akey"]
                        break
            tm, order = cs["timer"], a.band_strip(order, cur)          # отряд — одна плашка (turntables/boon_band.py)
            combat = {"id": cs["row"]["id"], "map": cs["row"]["map_id"], "round": cs["round"], "order": order,
                      "turn": cur["akey"] if cur and cur["initiative"] is not None and not cs.get("unseen") else None, "next": nxt,
                      "waiting": len(cs["waiting_ini"]),
                      "timer": dict(left=tm["left"], limit=tm["limit"], paused=tm["paused"], at=int(time.time() * 1000)) if tm else None}
            if gm and cur:
                combat["seen"] = table_seen.turn_key(cs["round"], cur["id"])          # чей ход видит Мастер, нажимая «Следующий ход»
        for key in info if role != "tv" and hasattr(a, "speeds_now") else ():
            if key[:3] in ("pc:", "en:") and (gm or key[:3] == "pc:" or info[key].get("owner") == me):
                now_ = a.speeds_now(cid, key)
                if now_ and (now_["go"] or now_["stop"]):
                    info[key]["now"] = now_
        if len(_cache) > 400:
            _cache.clear()
        hit = _cache[ckey] = {"lv": lv, "at": time.time(), "info": info, "combat": combat}
        return hit

    def hidden_combatants(cid):
        """Участники боя, чьи фишки на поле боя спрятаны: игроки и телевизор не видят их в порядке ходов."""
        db = get_db()
        cb = db.execute("SELECT id, map_id FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if cb is None or not cb["map_id"]:
            return set()
        out = set()
        fm = db.execute("SELECT * FROM campaign_maps WHERE id = ?", (cb["map_id"],)).fetchone()
        for t in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ?", (cb["map_id"],)).fetchall():
            if not (t["hidden"] or (fm is not None and K.fog_hides(t, fm))):          # спрятан Мастером или стоит под туманом
                continue
            actor = t["actor"]
            kind, _, ref = actor.partition(":")
            if kind == "en" and ref.isdigit():
                out.add(int(ref))
            elif kind in ("pc", "npc") and ref.isdigit():
                r = db.execute("SELECT id FROM combatants WHERE combat_id = ? AND kind = ? AND ref_id = ?", (cb["id"], kind, int(ref))).fetchone()
                if r:
                    out.add(r["id"])
        return out

    a.hidden_combatants = hidden_combatants
    orig_combat_state = a.combat_state

    def combat_state(cid):
        """Бой с учётом спрятанных фишек: игрокам и ТВ скрытые участники не отдаются, подсветка хода остаётся на предыдущем видимом."""
        cs = orig_combat_state(cid)
        if not cs:
            return cs
        hid = hidden_combatants(cid)
        if not hid:
            return cs
        entries = cs["entries"]
        if a.is_admin():
            for it in entries:
                it["hidden"] = it["id"] in hid
            return cs
        vis = [it for it in entries if it["id"] not in hid]
        cur, j = None, cs["turn"]
        for _ in range(len(entries)):
            if entries[j]["id"] not in hid:
                cur = entries[j]
                break
            j = (j - 1) % len(entries)
        if cur and j != cs["turn"]:            # ходит спрятанный: подсветка — на предыдущем видимом, но его ход уже закончен
            cur["turn_done"] = True
        return dict(cs, entries=vis, turn=vis.index(cur) if cur else 0, current=cur, unseen=bool(cur and j != cs["turn"]),
                    group=[it for it in cs.get("group") or [] if it["id"] not in hid],        # общий ход врагов: спрятанных не выдавать
                    acting=[it for it in cs.get("acting") or [] if it["id"] not in hid],
                    waiting_ini=[it for it in cs["waiting_ini"] if it["id"] not in hid],
                    prompts=[p for p in cs["prompts"] if p.get("cb") not in hid])

    a.combat_state = combat_state

    # ---------------- вид поля и фишек для зрителя ----------------
    def field_view(m, role):
        st, files = jload(m["settings"]), jload(m["files"])
        camp = get_db().execute("SELECT * FROM campaigns WHERE id = ?", (m["campaign_id"],)).fetchone()
        px, py, ox, oy = grid_of(m)
        show = st.get("grid_show") or {}
        v = files.get("thumb", "")[:8]
        d = {"id": m["id"], "title": m["title"] if role == "gm" else a.map_name(m), "w": m["w"], "h": m["h"],
             "grid": {"type": m["grid_type"], "px": px, "py": py, "ox": ox, "oy": oy, "ft": m["grid_ft"],
                      "show": bool(show.get(role, True)), "opacity": st.get("grid_opacity", 25)},
             "src": {"full": url_for("map_file", mid=m["id"], h=v or None),
                     "s2048": url_for("map_file", mid=m["id"], v="screen2048", h=v) if files.get("s2048") else "",
                     "s4096": url_for("map_file", mid=m["id"], v="screen4096", h=v) if files.get("s4096") else "",
                     "thumb": url_for("map_file", mid=m["id"], v="thumb", h=v) if files.get("thumb") else ""},
             "rules": K.play_rules(camp, m), "pause": bool(st.get("pause"))}
        wx = K.weather_view(m, camp, role)        # погода и тонировка дня и ночи (turntables/vtt_weather.py)
        if wx:
            d["weather"] = wx
        chase = K.chase_view(m, role)             # погоня: дорожка с расстояниями (turntables/vtt_chase.py)
        if chase:
            d["chase"] = chase
        K.tiles_view(m, camp, role, d)            # под туманом игроку и ТВ — плитки вместо картинки целиком (turntables/vtt_tiles.py)
        K.video_view(m, role, d)                  # видео-карта (turntables/vtt_video.py)
        if role == "gm":
            d["chase_own"] = K.chase_own(m)       # свои таблицы «Для погони» — в выбор местности
            d.update(veil=a.veil_of("map", m["id"]), published=bool(m["published"]), folder=m["folder"], prepared=bool(m["prepared"]),
                     aligned=bool(st.get("grid_aligned")), grid_auto=bool(st.get("grid_auto")),
                     grid_show={k: bool(show.get(k, True)) for k in ("gm", "pl", "tv")})
        return d

    def token_name(t):
        return (t["name"] + (" " + t["label"] if t["label"] else "")).strip() or "Фишка"

    def visible(t, m, role):
        """Что из фишек уходит игроку и ТВ: не спрятанное, не закулисье, для ТВ — без «не на ТВ»."""
        if role == "gm":
            return True
        if t["hidden"] or not (0 <= t["x"] <= m["w"] and 0 <= t["y"] <= m["h"]):
            return False
        if K.fog_hides(t, m):                     # существо под ручным туманом (герои видны всегда)
            return False
        return not (role == "tv" and t["tv_hide"])

    def token_view(t, m, role, info, rules, uid, play=None):
        actor = t["actor"]
        kind, _, ref = actor.partition(":")
        data = jload(t["data"])
        d = {"id": t["id"], "x": round(t["x"], 2), "y": round(t["y"], 2), "size": t["size"], "cells": t["w"] or SIZES.get(t["size"], 1),
             "side": t["side"], "rot": t["rot"], "elev": t["elev"], "rev": t["rev"], "label": t["label"]}
        if data.get("fell") and t["elev"] > 0:
            d["drop"] = 1                       # падает: видно всем
        i = info.get(actor) if kind in ("pc", "npc", "en") else None
        if i is not None:
            d.update(kind=kind, key=actor, name=i["name"], img=i["img"], live=i["live"])
            if kind == "pc":
                d.update(mine=i["owner"] == uid and role == "pl", char=int(ref))
                if i.get("auras"):
                    d["auras"] = i["auras"]
            if kind == "npc" and role == "pl" and i.get("owner") is not None and i["owner"] == uid:          # напарник: двигает тот, кто ведёт
                d["own"] = True
            if i.get("tok") and (role == "gm" or d.get("mine")):      # «Кадр фишки»: герой — владельцу и Мастеру, НПС — Мастеру
                d["tok"] = i["tok"]
            elif kind == "en":
                d["letter"] = i.get("letter") or t["name"] or i["name"]
                if i.get("of"):
                    d["of"] = i["of"]
                    if role == "pl" and i.get("owner") == uid:          # «own» — можно двигать; «mine» остаётся за самим героем
                        d["own"] = True
        elif kind == "pc":                      # чужой тайный герой (загадка): безымянная фишка без портрета и хитов
            d.update(kind="mon", key=f"t:{t['id']}", name=a.hero_veil.NAME, img="", live={}, letter="?")
        else:                                   # существо вне боя (или участник, которого в бою уже нет): свои хиты
            gm = role == "gm"
            live = {"dead": bool(data.get("dead"))}
            mode = "numbers" if gm else rules["enemy_hp"]
            if t["hp_max"]:
                if mode == "numbers":
                    live.update(hp=t["hp"], max=t["hp_max"], fx=VFX.line(t["hp"], t["hp_max"]))
                elif mode == "bar":
                    pct, word = a.dnd_data.hp_state(t["hp"], t["hp_max"])
                    live.update(pct=pct, word=word)
            d.update(kind="mon", key=f"t:{t['id']}", name=token_name(t), img="", live=live, letter=t["name"])
        if t["monster"] and not d.get("img") and kind != "pc":      # фото существа «Фишка на поле» (turntables/media.py)
            d["img"] = a.media_field_img((i or {}).get("art") or t["monster"], t["id"])
        if role == "gm":
            d.update(hidden=bool(t["hidden"]), locked=bool(t["locked"]), tv_hide=bool(t["tv_hide"]), actor=actor,
                     monster=t["monster"], note=data.get("note", ""), wait=bool(data.get("num_wait")),
                     speed=(i or {}).get("speed") or data.get("speed") or {}, senses=(i or {}).get("senses") or data.get("senses") or {})
            links = {}
            if i is not None:
                d.update(cb=i.get("cb"), ini=i.get("ini"), ac=i.get("ac"), cb_max=i.get("cb_max"))
                links["action"] = url_for("action", cid=m["campaign_id"], actor=actor)
                if kind == "pc":
                    links.update(sheet=url_for("character_view", cid=int(ref)), track=url_for("character_track", cid=int(ref)))
                elif kind == "npc":
                    links.update(sheet=url_for("npc_view", nid=int(ref)), track=url_for("npc_track", nid=int(ref)))
            if t["monster"] or (i or {}).get("own_sb"):
                links["statblock"] = (i or {}).get("own_sb") or url_for("bestiary_view", ref=(i or {}).get("sheet") or t["monster"])
            d["links"] = links
        way = K.way_of(t, m, role)
        if way:
            d["way"] = way
        if play is not None:
            K.token_extra(d, t, role, info, play)          # движение за ход: скорость, потрачено, осталось
        return d

    def tv_block(m, role):
        scr = a.tv_screen_row()
        on = scr["page"] == "map" and scr["arg"] == str(m["id"])
        d = {"on": on, "seq": scr["seq"]}
        if on:
            view = jload(scr["view"])
            d.update(view=view, blackout=bool(scr["blackout"]))
            if role != "pl" and (view.get("mode") == "table" or view.get("calibrate")):
                d["table"] = T.block(jload(scr["calib"]), _tv)        # ТВ на столе: дюйм в пикселях, поля, поворот
        if role == "gm":
            d["aspect"] = _tv["aspect"]
            d["calib"] = T.gm_block(jload(scr["calib"]))
        return d

    def pings_since(mid, last):
        rows = get_db().execute("SELECT * FROM vtt_pings WHERE map_id = ? AND id > ? AND created_at > ? ORDER BY id",
                                (mid, last, time.time() - PING_TTL)).fetchall()
        return [{"id": r["id"], "x": r["x"], "y": r["y"], "kind": r["kind"], "who": r["who"], "c": (r["user_id"] or 0) % 8,
                 "age": round(time.time() - r["created_at"], 2)} for r in rows]

    def last_ping(mid):
        return get_db().execute("SELECT COALESCE(MAX(id), 0) FROM vtt_pings WHERE map_id = ?", (mid,)).fetchone()[0]

    def state(m, c, role, since=None, lv=None, pg=None, args=None):
        """Состояние поля для зрителя: полное (since=None или слишком старое) или дельта с ревизии since."""
        m = K.high_scan(m)                        # кто потерял полёт и падает
        m = K.aoo_scan(m, c)                      # атака по возможности: все ответили — фишка идёт дальше
        m = K.mount_scan(m, c)                    # всадник и скакун: связь, падение, спасбросок «Удержаться в седле»
        m = K.vision_refresh(m, c)                # туман «по зрению»: маски пересчитываются, если что-то изменилось
        m = K.room_scan(m, c)                     # герой вошёл в комнату — туман с неё сошёл целиком
        m = K.secret_scan(m, c)                   # скрытое: кто из героев что заметил (пассивное Восприятие)
        m = K.aoe_scan(m, c)                      # зоны «пока концентрация»: исчезают вместе с ней
        K.vision_note(m)
        db, mid, cid = get_db(), m["id"], m["campaign_id"]
        act = actors(cid, role)
        info, rules, uid = act["info"], a.campaign_rules(cid), a.current_user()["id"]
        play = K.play_context(m)
        out = {"rev": m["rev"], "lv": act["lv"], "now": int(time.time() * 1000), "field": field_view(m, role),
               "tv": tv_block(m, role), "pg": last_ping(mid)}
        floor = jload(m["settings"]).get("ops_floor", 0)
        delta = since is not None and floor <= since <= m["rev"]
        fg = K.fog_stamp(m, role)
        out["fg"] = fg
        fog_new = (args or {}).get("fg") != fg
        if fog_new and role != "gm":          # туман изменился: другой набор видимых фишек — отдаём состояние целиком
            delta = False
        ids = set()
        if delta and since < m["rev"]:
            ops = db.execute("SELECT obj FROM vtt_ops WHERE map_id = ? AND id > ? ORDER BY id LIMIT ?", (mid, since, DELTA_MAX + 1)).fetchall()
            if len(ops) > DELTA_MAX:
                delta = False
            for o in ops:
                ids.update(jload(o["obj"], []))
        if delta:
            rows = db.execute(f"SELECT * FROM vtt_tokens WHERE map_id = ? AND id IN ({','.join('?' * len(ids))})", (mid, *ids)).fetchall() if ids else []
            shown = [t for t in rows if visible(t, m, role)]
            out["tokens"] = [token_view(t, m, role, info, rules, uid, play) for t in shown]
            out["gone"] = sorted(ids - {t["id"] for t in shown})
            if lv != act["lv"]:              # сменилась версия кампании: хиты, состояния и бой — у всех видимых фишек
                out["live"] = {}
                for t in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ?", (mid,)):
                    if visible(t, m, role):
                        out["live"][t["id"]] = token_view(t, m, role, info, rules, uid, play)
                out["combat"] = act["combat"]
        else:
            out["full"] = True
            out["tokens"] = [token_view(t, m, role, info, rules, uid, play)
                             for t in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? ORDER BY id", (mid,)) if visible(t, m, role)]
            out["combat"] = act["combat"]
        out["pings"] = pings_since(mid, pg if pg is not None else out["pg"])
        if fog_new or not delta:
            out["fog"] = K.fog_view(m, role)
        K.play_extras(out, m, c, role, uid, dict(args or {}, _since=since), not delta)
        if role == "gm":
            last = db.execute("SELECT kind, undone FROM vtt_ops WHERE map_id = ? AND kind IN ('add','move','edit','del') AND undone != 2"
                              " ORDER BY id DESC LIMIT 60", (mid,)).fetchall()
            out["undo"] = any(o["undone"] == 0 for o in last)
            out["redo"] = any(o["undone"] == 1 for o in last)
        return out

    # ---------------- операции и ревизии ----------------
    def token_rows(mid, ids):
        if not ids:
            return {}
        rows = get_db().execute(f"SELECT * FROM vtt_tokens WHERE map_id = ? AND id IN ({','.join('?' * len(ids))})", (mid, *ids)).fetchall()
        return {r["id"]: dict(r) for r in rows}

    def write_op(m, kind, ids, before=None, after=None, label=""):
        """Записывает операцию: её номер становится ревизией поля и затронутых фишек. Новая операция закрывает «Повторить»."""
        db, mid = get_db(), m["id"]
        if kind in UNDOABLE:
            db.execute("UPDATE vtt_ops SET undone = 2 WHERE map_id = ? AND undone = 1", (mid,))
        rev = db.execute("INSERT INTO vtt_ops (map_id, user_id, kind, obj, before, after, label, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                         (mid, (a.current_user() or {"id": None})["id"], kind, json.dumps(sorted(ids)), json.dumps(before or {}, ensure_ascii=False),
                          json.dumps(after or {}, ensure_ascii=False), label[:240], now())).lastrowid
        db.execute("UPDATE campaign_maps SET rev = ?, updated_at = ? WHERE id = ?", (rev, now(), mid))
        if ids:
            db.execute(f"UPDATE vtt_tokens SET rev = ?, updated_at = ? WHERE id IN ({','.join('?' * len(ids))})", (rev, now(), *ids))
        for pre, table in (("s", "vtt_shapes"), ("w", "vtt_walls"), ("l", "vtt_lights")):      # фигуры, стены, свет: своя ревизия — клиент понимает, что их нужно перечитать
            sids = [int(str(k)[1:]) for k in list(before or {}) + list(after or {}) if str(k).startswith(pre)]
            if sids:
                db.execute(f"UPDATE {table} SET rev = ? WHERE id IN ({','.join('?' * len(sids))})", (rev, *sids))
        if rev % 100 == 0:          # храним последние OPS_KEEP операций поля; «пол» ревизий — в настройках поля
            old = db.execute("SELECT id FROM vtt_ops WHERE map_id = ? ORDER BY id DESC LIMIT 1 OFFSET ?", (mid, OPS_KEEP)).fetchone()
            if old:
                db.execute("DELETE FROM vtt_ops WHERE map_id = ? AND id <= ?", (mid, old["id"]))
                st = jload(db.execute("SELECT settings FROM campaign_maps WHERE id = ?", (mid,)).fetchone()[0])
                st["ops_floor"] = old["id"]
                db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
        return rev

    def restore_rows(m, rows, way="undo"):
        """Возвращает фишки к сохранённому виду: None — удалить, словарь — вставить или заменить (номер тот же)."""
        db = get_db()
        for tid, row in rows.items():
            if str(tid).startswith("g"):          # хиты и состояния: шаг записан в журнал кампании (vtt_many.py)
                g.vtt_miss = not K.log_restore(m, str(tid), row)
                continue
            if str(tid).startswith("z"):          # просьба о спасброске от зоны: уходит и возвращается вместе с ходом
                K.zone_restore(m, str(tid), way)
                continue
            if str(tid).startswith("f"):          # операция тумана
                K.fog_restore(m, str(tid), row)
                continue
            if str(tid).startswith("w"):          # стена или дверь
                K.wall_restore(m, str(tid), row)
                continue
            if str(tid).startswith("l"):          # источник света
                K.light_restore(m, str(tid), row)
                continue
            if str(tid).startswith("s"):          # фигура поля (местность, комната): вернуть прежнюю или убрать
                if row is None:
                    db.execute("DELETE FROM vtt_shapes WHERE id = ? AND map_id = ?", (int(str(tid)[1:]), m["id"]))
                else:
                    db.execute(f"INSERT OR REPLACE INTO vtt_shapes ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))
                continue
            if row is None:
                db.execute("DELETE FROM vtt_tokens WHERE id = ? AND map_id = ?", (int(tid), m["id"]))
                continue
            if row["actor"].split(":")[0] in ("pc", "npc"):       # одна фишка на героя: пока его не было, могли поставить на другое поле
                db.execute("DELETE FROM vtt_tokens WHERE actor = ? AND id != ? AND map_id IN (SELECT id FROM campaign_maps WHERE campaign_id = ?)",
                           (row["actor"], row["id"], m["campaign_id"]))
            db.execute(f"INSERT OR REPLACE INTO vtt_tokens ({', '.join(TOKEN_COLS)}) VALUES ({', '.join('?' * len(TOKEN_COLS))})",
                       [row.get(k) for k in TOKEN_COLS])

    def pal_gone(cid, key):
        """Спутник исчез из боя (хиты или концентрация кончились) — его фишка уходит с поля; отмена поля её возвращает."""
        for t in get_db().execute("SELECT t.* FROM vtt_tokens t JOIN campaign_maps m ON m.id = t.map_id WHERE t.actor = ? AND m.campaign_id = ?", (key, cid)).fetchall():
            get_db().execute("DELETE FROM vtt_tokens WHERE id = ?", (t["id"],))
            write_op(refresh(t["map_id"]), "del", [t["id"]], {t["id"]: dict(t)}, {t["id"]: None}, f"{pal_name(t['name'])} исчезает")

    a.vtt_pal_gone = pal_gone

    def refresh(mid):
        return get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (mid,)).fetchone()

    def done(m, c, since=None, **extra):
        """Ответ на запись: новая ревизия и дельта для того, кто писал."""
        get_db().commit()
        m = refresh(m["id"])
        c = get_db().execute("SELECT * FROM campaigns WHERE id = ?", (m["campaign_id"],)).fetchone()
        return dict(ok=True, rev=m["rev"], data=state(m, c, viewer(), since=since, lv=None), **extra)

    def fail(msg, code=400, why="bad"):
        return {"ok": False, "code": why, "error": msg}, code

    def fnum(v):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return None
        return x if math.isfinite(x) else None

    def clamp_xy(m, x, y):
        px, py, _, _ = grid_of(m)
        return max(-10 * px, min(m["w"] + 10 * px, x)), max(-10 * py, min(m["h"] + 10 * py, y))

    def in_combat_here(m):
        cb = get_db().execute("SELECT id, map_id FROM combats WHERE campaign_id = ?", (m["campaign_id"],)).fetchone()
        return cb if cb and cb["map_id"] == m["id"] else None

    def next_label(mid, name, skip=()):
        """Следующий номер для существ с тем же именем на поле; одинокой фишке без номера даёт «1»."""
        db = get_db()
        rows = db.execute("SELECT id, label, data FROM vtt_tokens WHERE map_id = ? AND name = ?", (mid, name)).fetchall()
        rows = [r for r in rows if r["id"] not in skip]
        nums = [int(r["label"]) for r in rows if r["label"].isdigit()]
        bare = [r["id"] for r in rows if not r["label"] and not jload(r["data"]).get("num_wait")]
        return max(nums, default=0), bare

    # ---------------- библиотека полей ----------------
    def field_card(m, tv_arg, cb_map):
        files = jload(m["files"])
        n = get_db().execute("SELECT COUNT(*) FROM vtt_tokens WHERE map_id = ?", (m["id"],)).fetchone()[0]
        return {"id": m["id"], "title": a.eyes(m)["title"], "folder": m["folder"], "published": bool(m["published"]), "prepared": bool(m["prepared"]),
                "w": m["w"], "h": m["h"], "tokens": n, "tv": tv_arg == str(m["id"]), "combat": cb_map == m["id"],
                "thumb": url_for("map_file", mid=m["id"], v="thumb", h=files.get("thumb", "")[:8]) if (a.is_admin() or K.fog_mode(m) == "none") else "",
                "video": bool(files.get("video")), "fog": K.fog_mode(m) != "none", "url": url_for("campaign_map", cid=m["campaign_id"], f=m["id"])}

    def library(cid):
        db, admin = get_db(), a.is_admin()
        rows = db.execute("SELECT * FROM campaign_maps WHERE campaign_id = ? AND kind = 'field'" + ("" if admin else " AND published = 1")
                          + " ORDER BY folder COLLATE NOCASE, title COLLATE NOCASE, id", (cid,)).fetchall()
        scr = a.tv_screen_row()
        tv_arg = scr["arg"] if scr["page"] == "map" else ""
        cb = db.execute("SELECT map_id FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        return [field_card(m, tv_arg if admin else "", cb["map_id"] if cb else None) for m in rows]

    def field_for_user(cid):
        """Поле для чипа «Поле» на «Отряде»: поле боя; игроку — показанное поле с его героем; Мастеру — поле на ТВ."""
        db, admin = get_db(), a.is_admin()
        pub = "" if admin else " AND m.published = 1"
        r = db.execute("SELECT m.id FROM combats b JOIN campaign_maps m ON m.id = b.map_id WHERE b.campaign_id = ? AND m.kind = 'field'" + pub, (cid,)).fetchone()
        if r:
            return r["id"]
        if admin:
            scr = a.tv_screen_row()
            r = db.execute("SELECT id FROM campaign_maps WHERE id = ? AND campaign_id = ? AND kind = 'field'",
                           (int(scr["arg"]) if scr["page"] == "map" and scr["arg"].isdigit() else -1, cid)).fetchone()
            return r["id"] if r else None
        r = db.execute("SELECT m.id FROM vtt_tokens t JOIN campaign_maps m ON m.id = t.map_id JOIN characters ch ON t.actor = 'pc:' || ch.id"
                       " WHERE m.campaign_id = ? AND m.published = 1 AND t.hidden = 0 AND ch.owner_id = ? ORDER BY t.updated_at DESC",
                       (cid, a.current_user()["id"])).fetchone()
        return r["id"] if r else None

    app.jinja_env.globals["field_for_user"] = field_for_user

    def save_field(cid, title, data, ext, filename="", aligned=False, grid_px=None, fog="manual", find_grid=False):
        """Сохраняет картинку поля с экранными копиями и создаёт строку поля. Возвращает номер поля.
        find_grid — поискать нарисованную на картинке сетку, если её размер не задан и не следует из названия файла."""
        name = f"{uuid.uuid4().hex}.{'jpg' if ext == 'jpeg' else ext}"
        with open(os.path.join(a.MAP_DIR, name), "wb") as out:
            out.write(data)
        files, w, h = make_copies(a.MAP_DIR, name)
        px = grid_px or name_grid_hint(filename, w, h)
        py, ox, oy = None, 0.0, 0.0
        st = {"v": 1, "grid_aligned": bool(aligned or px), "fog": fog}
        if not px and find_grid:
            found = picture_grid(os.path.join(a.MAP_DIR, name))
            if found:                       # сетка найдена сама: ставим её, но просим Мастера проверить («Сетка найдена по картинке»)
                px, py, ox, oy = found["px"], found["py"], found["ox"], found["oy"]
                st.update(grid_aligned=True, grid_auto=True)
        if not px:
            px = max(20.0, round(max(w, h) / 30))
        db = get_db()
        mid = db.execute("INSERT INTO campaign_maps (campaign_id, title, file, w, h, published, created_at, kind, grid_px, grid_px_y, grid_ox, grid_oy,"
                         " files, settings, updated_at) VALUES (?, ?, ?, ?, ?, 0, ?, 'field', ?, ?, ?, ?, ?, ?, ?)",
                         (cid, title, name, w, h, now(), px, py, ox, oy, json.dumps(files), json.dumps(st), now())).lastrowid
        return mid

    def drop_files(m):
        try:
            os.remove(os.path.join(a.MAP_DIR, m["file"]))
        except OSError:
            pass
        shutil.rmtree(os.path.join(a.MAP_DIR, os.path.splitext(m["file"])[0]), ignore_errors=True)

    a.vtt_drop_files = drop_files       # учебную кампанию убирают вместе с файлами её карт (turntables/learn.py)

    @app.route("/campaign/<int:cid>/fields", methods=["GET", "POST"])
    @a.login_required
    def vtt_fields(cid):
        a.my_campaign(cid)
        if request.method == "GET":
            return {"ok": True, "fields": library(cid)}
        if not a.is_admin():
            abort(403)
        f, db = request.form, get_db()
        mode = f.get("mode", "image")
        title = " ".join((f.get("title") or "").split())[:100]
        summary = ""
        back = url_for("campaign_map", cid=cid, tab="fields")

        def bad(msg):
            if request.headers.get("X-Requested-With") == "fetch":
                return fail(msg)
            a.flash(msg, "error")
            return redirect(back)

        if mode == "empty":
            cols, rows = f.get("cols", type=int) or 30, f.get("rows", type=int) or 20
            if not (5 <= cols <= 100 and 5 <= rows <= 100):
                return bad("Размер пустого поля: от 5 до 100 клеток по каждой стороне.")
            pattern = f.get("pattern") if f.get("pattern") in PATTERNS else "stone"
            mid = save_field(cid, title or f"{PATTERNS[pattern][0]} {cols}×{rows}", blank_image(cols, rows, pattern), "png", aligned=True, grid_px=70.0, fog="none")
        elif mode == "copy":
            src = db.execute("SELECT * FROM campaign_maps WHERE id = ? AND campaign_id = ? AND kind = 'field'", (f.get("src", type=int), cid)).fetchone()
            if src is None:
                return bad("Выберите поле, которое нужно скопировать.")
            mid = copy_field(src, title or src["title"] + " (копия)", with_tokens=f.get("tokens") == "1")
        elif mode == "uvtt":
            up = request.files.get("file")
            ext = up.filename.rsplit(".", 1)[-1].lower() if up and "." in up.filename else ""
            if not up or ext not in vtt_walls.UVTT_EXT:
                return bad("Выберите файл Universal VTT: " + ", ".join("." + e for e in vtt_walls.UVTT_EXT) + ".")
            mid, note, over = K.import_uvtt(cid, title or os.path.splitext(os.path.basename(up.filename))[0][:100] or "Поле", up.read(vtt_walls.MAX_UVTT + 1), up.filename)
            if mid is None:
                return bad(note)
            a.flash(note, "warn" if over else "ok")      # и при загрузке с процентами: следом откроется поле и покажет, что взято из файла;
            summary = note                               # строка с оговорками не гаснет сама — её закрывают
        else:
            up = request.files.get("file")
            if not (up and up.filename):
                up = a.picked_session_file(f, cid, ("image", "video")) or up      # «Из файлов сессий» (session_prep.py)
            ext = up.filename.rsplit(".", 1)[-1].lower() if up and "." in up.filename else ""
            name = title or os.path.splitext(os.path.basename(up.filename))[0][:100] or "Поле"
            if ext in K.video_ext:
                mid, err = K.video_field(cid, name, up, ext)
            else:
                data, ext, err = a.picture_in(up)      # PSD, TIFF и BMP приходят уже картинкой для браузера (turntables/pic_import.py)
                err = err or check_image(data)
                mid = None if err else save_field(cid, name, data, ext, filename=up.filename, find_grid=True)
            if err:
                return bad(err)
        if f.get("folder"):
            db.execute("UPDATE campaign_maps SET folder = ? WHERE id = ?", (" ".join(f.get("folder").split())[:75], mid))
        db.commit()
        url = url_for("campaign_map", cid=cid, f=mid)
        if request.headers.get("X-Requested-With") == "fetch":
            return {"ok": True, "id": mid, "url": url, "note": summary}
        return redirect(url)

    def copy_field(src, title, with_tokens):
        db = get_db()
        ext = src["file"].rsplit(".", 1)[-1]
        with open(os.path.join(a.MAP_DIR, src["file"]), "rb") as fh:
            data = fh.read()
        mid = save_field(src["campaign_id"], title[:100], data, ext, aligned=True, grid_px=src["grid_px"])
        st = jload(src["settings"])
        for k in ("ops_floor", "fog_seq", "fog_pub", "pause", "vis_key", "vis_rev"):
            st.pop(k, None)
        a.veil_copy("map", src["id"], mid)
        K.copy_walls(src["id"], mid)
        K.video_copy(src, mid)
        K.copy_lights(src["id"], mid)
        K.copy_secrets(src["id"], mid)
        for r in db.execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer IN ('zone', 'sound')", (src["id"],)).fetchall():      # местность и звук мест — тоже
            db.execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       (mid, r["layer"], r["shape"], r["geom"], r["props"], r["vis"], now(), now()))
        for r in db.execute("SELECT * FROM vtt_shapes WHERE map_id = ? AND layer = 'room'", (src["id"],)).fetchall():      # комнаты тумана переходят в копию; сам туман — заново закрыт
            db.execute("INSERT INTO vtt_shapes (map_id, layer, shape, geom, props, vis, created_at, updated_at) VALUES (?, 'room', ?, ?, ?, 'gm', ?, ?)",
                       (mid, r["shape"], r["geom"], json.dumps({k: v for k, v in jload(r["props"]).items() if k != "seen"}, ensure_ascii=False), now(), now()))
        db.execute("UPDATE campaign_maps SET folder = ?, grid_type = ?, grid_px = ?, grid_px_y = ?, grid_ox = ?, grid_oy = ?, grid_ft = ?, settings = ?"
                   " WHERE id = ?", (src["folder"], src["grid_type"], src["grid_px"], src["grid_px_y"], src["grid_ox"], src["grid_oy"],
                                    src["grid_ft"], json.dumps(st, ensure_ascii=False), mid))
        if with_tokens:          # герои и НПС остаются на своём поле (у каждого одна фишка); участники боя копируются как существа
            for t in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? ORDER BY id", (src["id"],)).fetchall():
                kind = t["actor"].split(":")[0]
                if kind in ("pc", "npc"):
                    continue
                row = dict(t, map_id=mid, actor=("mon:" + t["monster"]) if t["monster"] else "", rev=0, created_at=now(), updated_at=now())
                row.pop("id")
                db.execute(f"INSERT INTO vtt_tokens ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))
        return mid

    def field_edit(m):
        """Правка поля (вызывается из /map/<mid>/edit для kind = 'field'): название, папка, показ, сетка, копия, сброс, удаление."""
        db, f, mid, cid = get_db(), request.form, m["id"], m["campaign_id"]
        act = f.get("action")
        c = a.get_campaign(cid)
        fetch = request.headers.get("X-Requested-With") == "fetch"
        go = url_for("campaign_map", cid=cid, tab="fields") if f.get("back") == "lib" else url_for("campaign_map", cid=cid, f=mid)
        if act == "rename":
            db.execute("UPDATE campaign_maps SET title = ? WHERE id = ?", (" ".join((f.get("title") or "").split())[:100] or m["title"], mid))
            if a.veil_map_form(m, f) and m["published"]:
                a.log_event(cid, "🗺 Известно название поля: «" + db.execute("SELECT title FROM campaign_maps WHERE id = ?", (mid,)).fetchone()[0] + "»", kind="note")
        elif act == "folder":
            db.execute("UPDATE campaign_maps SET folder = ? WHERE id = ?", (" ".join((f.get("folder") or "").split())[:75], mid))
        elif act == "prepared":
            db.execute("UPDATE campaign_maps SET prepared = ? WHERE id = ?", (1 if f.get("on") == "1" else 0, mid))
        elif act == "pause":             # «Пауза движения»: фишки игроков замирают, Мастер двигает что угодно
            st = jload(m["settings"])
            st["pause"] = 1 if f.get("on") == "1" else 0
            db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
        elif act == "publish":
            on = 1 if f.get("on") == "1" else 0
            db.execute("UPDATE campaign_maps SET published = ? WHERE id = ?", (on, mid))
            if on and not m["published"]:
                a.log_event(cid, f"🗺 Мастер открыл поле «{a.map_name(m)}»", kind="note")
            a.bump(cid)                      # чип «Поле» на «Отряде» появляется и пропадает
        elif act == "tv":
            a.tv_screen_set(campaign_id=cid, page="map", arg=str(mid), scroll=0)
            a.bump(cid)
        elif act == "grid":
            typ = f.get("type") if f.get("type") in GRID_TYPES else m["grid_type"]
            px, py = fnum(f.get("px")), fnum(f.get("py"))
            if px is not None and not (4 <= px <= 2000):
                return fail("Размер клетки: от 4 до 2000 пикселей картинки.")
            px = px or m["grid_px"] or grid_of(m)[0]
            py = py if py and 4 <= py <= 2000 and abs(py - px) > .01 else None
            ox, oy = fnum(f.get("ox")), fnum(f.get("oy"))
            ox = (m["grid_ox"] if ox is None else ox) % px
            oy = (m["grid_oy"] if oy is None else oy) % (py or px)
            ft = f.get("ft", type=int) if f.get("ft", type=int) in (5, 10) else m["grid_ft"]
            st = jload(m["settings"])
            st["grid_aligned"] = True
            st.pop("grid_auto", None)        # сетку сохранили — найденную по картинке Мастер проверил
            show = dict(st.get("grid_show") or {})
            for k in ("gm", "pl", "tv"):
                if f.get("show_" + k) in ("0", "1"):
                    show[k] = f.get("show_" + k) == "1"
            st["grid_show"] = show
            db.execute("UPDATE campaign_maps SET grid_type = ?, grid_px = ?, grid_px_y = ?, grid_ox = ?, grid_oy = ?, grid_ft = ?, settings = ? WHERE id = ?",
                       (typ, px, py, ox, oy, ft, json.dumps(st, ensure_ascii=False), mid))
        elif act == "grid_ok":           # «Верно»: сетку, найденную по картинке при загрузке, Мастер проверил
            st = jload(m["settings"])
            st.pop("grid_auto", None)
            db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
        elif act == "grid_find":         # «Найти на картинке» в мастере выравнивания: только находка, сохраняет сам мастер
            path = os.path.join(a.MAP_DIR, m["file"] or "")
            if not m["file"] or not os.path.isfile(path):
                return fail("Картинки поля нет на диске.", 409, "nofile")
            try:
                from . import vtt_autogrid as AG
                AG._np()
            except ImportError:
                return fail("Для поиска сетки нужны библиотеки numpy и OpenCV: поставьте зависимости сайта из requirements.txt.", 409, "nolib")
            try:
                found = AG.detect(path)
            except Exception:            # битая картинка, нехватка памяти
                return fail("Не получилось прочитать картинку поля.", 409, "badimage")
            if not found:
                return fail("На картинке не видно нарисованной сетки. Выровняйте её по шагам: угол клетки, потом угол через три клетки.",
                            409, "nogrid")
            return {"ok": True, "grid": {k: found[k] for k in ("px", "py", "ox", "oy")}}
        elif act == "duplicate":
            new = copy_field(m, m["title"] + " (копия)", with_tokens=f.get("tokens") == "1")
            db.commit()
            go = go if f.get("back") == "lib" else url_for("campaign_map", cid=cid, f=new)
            return {"ok": True, "url": go} if fetch else redirect(go)
        elif act == "reset":             # убрать все фишки — отменяется отменой поля
            rows = {r["id"]: dict(r) for r in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ?", (mid,))}
            if rows:
                db.execute("DELETE FROM vtt_tokens WHERE map_id = ?", (mid,))
                write_op(m, "del", list(rows), rows, {k: None for k in rows}, f"Поле сброшено, убрано фишек: {len(rows)}")
                a.bump(cid)
            return done(m, c) if fetch else redirect(go)
        elif act == "delete":
            db.execute("UPDATE combats SET map_id = NULL WHERE map_id = ?", (mid,))
            if on_tv(mid):
                a.tv_screen_set(page="party", arg="", scroll=0)
            db.execute("DELETE FROM campaign_maps WHERE id = ?", (mid,))
            K.plan_orphans(cid)
            drop_files(m)
            a.bump(cid)
            db.commit()
            go = url_for("campaign_map", cid=cid, tab="fields")
            return {"ok": True, "url": go} if fetch else redirect(go)
        else:
            return fail("Неизвестное действие.")
        if act != "tv":
            write_op(m, "field", [], label={"rename": "Поле переименовано", "grid": "Сетка изменена"}.get(act, ""))
        return done(m, c) if fetch else (db.commit(), redirect(go))[1]

    a.vtt_field_edit = field_edit

    # ---------------- страницы: поле и библиотека ----------------
    def map_page(c):
        """«Карта» кампании с ?f=<поле> или ?tab=fields (вызывается из campaign_map)."""
        cid = c["id"]
        mid = request.args.get("f", type=int)
        if not mid:
            return render_template("vtt_fields.html", c=c, fields=library(cid), patterns=PATTERNS)
        if request.args.get("as") == "tv" and a.is_admin():
            g.tv_view = True
        m, c, role = get_field(mid)
        if m["campaign_id"] != cid:
            abort(404)
        urls = {k: url_for("vtt_" + k, mid=mid) for k in ("state", "token", "ping", "undo", "redo", "history", "combat", "tv", "palette", "request", "aoo", "ruler", "shape", "fog", "wall", "uvtt", "light", "secret", "aim", "aoe", "saves", "draw", "check", "group", "encounter", "weather", "sound", "travel", "chase", "video", "reach")}
        urls.update(edit=url_for("map_edit", mid=mid), fields=url_for("vtt_fields", cid=cid), library=url_for("campaign_map", cid=cid, tab="fields"),
                    party=url_for("party", cid=cid), combat_form=url_for("combat", cid=cid), page=url_for("campaign_map", cid=cid, f=mid),
                    remote=url_for("tv_remote"), ground=url_for("ground_item", cid=cid), music_lib=url_for("music_lib"), music_upload=url_for("music_upload"))
        data = state(m, c, role)
        g.tv_view = False
        admin = a.is_admin()
        return render_template("vtt_field.html", c=c, m=m, mode="gm" if role == "gm" else "player", data=data, urls=urls, plan=K.plan_bar(m) if role == "gm" else None, up=K.way_up(m),
                               fields=library(cid) if admin else [x for x in library(cid)], sizes=SIZE_NAMES, sides=SIDES, many=vtt_many.META,
                               turn_limits=a.TURN_LIMITS, view_as=request.args.get("as") == "tv" and admin)

    a.vtt_map_page = map_page

    def tv_field(m):
        """Данные поля для экрана телевизора (_tv_body.html): начальное состояние и адрес опроса."""
        c = get_db().execute("SELECT * FROM campaigns WHERE id = ?", (m["campaign_id"],)).fetchone()
        return {"data": state(m, c, "tv"), "urls": {k: url_for("vtt_" + k, mid=m["id"]) for k in ("state", "reach")}}

    a.vtt_tv_field = tv_field

    # ---------------- опрос состояния ----------------
    @app.route("/map/<int:mid>/state")
    @a.login_required
    def vtt_state(mid):
        if request.args.get("as") == "tv" and a.is_admin():
            g.tv_view = True                        # «Глазами игрока»: тот же ответ, что получает телевизор
        m, c, role = get_field(mid)
        if role == "tv" and a.is_spectator():       # настоящий телевизор сообщает форму экрана — для «рамки ТВ» у Мастера
            sw, sh = fnum(request.args.get("sw")), fnum(request.args.get("sh"))
            if sw and sh and .5 < sw / sh < 4:
                _tv["aspect"] = sw / sh
            ww, wh = fnum(request.args.get("ww")), fnum(request.args.get("wh"))      # окно целиком — для калибровки «ТВ на столе»
            if ww and wh and 200 <= ww <= 8000 and 200 <= wh <= 8000:
                _tv.update(w=ww, h=wh)
        since, lv, pg, ts = (request.args.get(k, type=int) for k in ("since", "lv", "pg", "ts"))
        args = {k: request.args.get(k) for k in ("sr", "rl", "fg")}
        if since is not None and since == m["rev"] and lv == c["live_version"]:
            scr = a.tv_screen_row()
            if ts == scr["seq"] and pg == last_ping(mid) and args == dict(K.play_stamps(m), fg=K.fog_stamp(m, role)):
                return "", 204
        return state(m, c, role, since=since, lv=lv, pg=pg, args=args)

    # ---------------- фишки ----------------
    def new_token(m, **kw):
        cols = dict(map_id=m["id"], created_at=now(), updated_at=now(), **kw)
        if not isinstance(cols.get("data", ""), str):
            cols["data"] = json.dumps(cols["data"], ensure_ascii=False)
        return get_db().execute(f"INSERT INTO vtt_tokens ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", list(cols.values())).lastrowid

    def take_actor(m, actor):
        """У героя и НПС одна фишка на все поля кампании: прежняя убирается (на другом поле — отдельной операцией)."""
        db = get_db()
        olds = db.execute("SELECT t.* FROM vtt_tokens t JOIN campaign_maps mm ON mm.id = t.map_id WHERE t.actor = ? AND mm.campaign_id = ?",
                          (actor, m["campaign_id"])).fetchall()
        before = {}
        for t in olds:
            db.execute("DELETE FROM vtt_tokens WHERE id = ?", (t["id"],))
            if t["map_id"] == m["id"]:
                before[t["id"]] = dict(t)
            else:
                other = refresh(t["map_id"])
                write_op(other, "del", [t["id"]], {t["id"]: dict(t)}, {t["id"]: None}, f"{t['name']}: переведён на поле «{m['title']}»")
        return before

    def monster_token(m, ref, x, y, hidden, wait, name=None, actor=None, hp=None, hp_max=None, label="", extra=None):
        mon, ex = bestiary.get(ref, get_db()) if ref else None, extra or {}
        sb = ex.get("sb") or {}                # спутник без записи в бестиарии: размер и скорость — из его статблока
        size = size_key((mon or {}).get("size") or sb.get("meta")) or "medium"
        data = {"v": 1}
        if mon:
            data.update(speed=parse_speed(mon.get("speed")), senses=parse_senses(mon.get("senses")))
        elif parse_speed(sb.get("speed")):
            data["speed"] = parse_speed(sb["speed"])
        if "парит" in str((mon or sb).get("speed") or "").lower():
            data["hover"] = 1
        pal = str(ex.get("owner") or "")
        if pal.startswith("pc:"):
            data["pal"] = pal                  # спутник героя: свой для отряда и виден ему под туманом, как сам герой
        if wait:
            data["num_wait"] = 1
        x, y = snap(m, *clamp_xy(m, x, y), size)
        return new_token(m, actor=actor if actor is not None else ("mon:" + ref if mon else ""), monster=ref if mon else "",
                         name=name or (bestiary.table_name(mon) if mon else "Существо"), label=label, side="ally" if data.get("pal") else "enemy", x=x, y=y, size=size,
                         hidden=1 if hidden else 0, hp=hp if hp is not None else (mon.get("hp") if mon else None),
                         hp_max=hp_max if hp_max is not None else (mon.get("hp") if mon else None), data=data)

    def split_label(name):
        mm = re.fullmatch(r"(.*\S)\s+(\d{1,3})", name or "")
        return (mm.group(1), mm.group(2)) if mm else (name or "", "")

    def add_tokens(m, c, items, x, y, hidden=False, wait=False, at=None):
        """items: [("pc", id) | ("npc", id) | ("mon", ref, count) | ("cb", id участника)]. Ставит фишки строем у точки; at — готовые места [(x, y)]."""
        db, cid = get_db(), m["campaign_id"]
        info = actors(cid, "gm")["info"]
        plan = []
        for it in items:
            if it[0] == "pc" and f"pc:{it[1]}" in info:
                plan.append(("pc", it[1]))
            elif it[0] == "npc" and f"npc:{it[1]}" in info:
                plan.append(("npc", it[1]))
            elif it[0] == "mon" and bestiary.get(it[1], db):
                plan.extend(("mon", it[1]) for _ in range(max(1, min(20, it[2]))))
            elif it[0] == "cb":
                r = db.execute("SELECT b.* FROM combatants b JOIN combats k ON k.id = b.combat_id WHERE b.id = ? AND k.campaign_id = ?", (it[1], cid)).fetchone()
                if r is not None:
                    plan.append(("pc", r["ref_id"]) if r["kind"] == "pc" else ("npc", r["ref_id"]) if r["kind"] == "npc" else ("en", r))
        if not plan:
            return None
        if db.execute("SELECT COUNT(*) FROM vtt_tokens WHERE map_id = ?", (m["id"],)).fetchone()[0] + len(plan) > 300:
            return None
        px, py, _, _ = grid_of(m)
        before, ids, names, extra = {}, [], [], []
        relabel = {}
        for (kind, ref), (tx, ty) in zip(plan, at or formation(len(plan), x, y, px, py)):
            if kind in ("pc", "npc"):
                actor = f"{kind}:{ref}"
                i = info[actor]
                before.update(take_actor(m, actor))
                size = i.get("size", "medium")
                sx, sy = snap(m, *clamp_xy(m, tx, ty), size)
                tid = new_token(m, actor=actor, name=i["name"], side="ally" if kind == "pc" or i.get("pal") else "neutral", x=sx, y=sy, size=size,
                                hidden=1 if hidden else 0, data={"v": 1})
                names.append(i["name"])
            elif kind == "mon":
                mon = bestiary.get(ref, db)
                top, bare = next_label(m["id"], bestiary.table_name(mon), skip=ids)
                n_new = sum(1 for k, r in plan if k == "mon" and r == ref)
                st = relabel.setdefault(ref, {"next": top, "many": n_new > 1 or top > 0 or bool(bare)})
                label = ""
                if st["many"] and not wait:
                    if bare and not top and st["next"] == 0:        # одинокая фишка без номера становится первой
                        before.update(token_rows(m["id"], bare[:1]))
                        db.execute("UPDATE vtt_tokens SET label = '1' WHERE id = ?", (bare[0],))
                        extra.append(bare[0])
                        st["next"] = 1
                    st["next"] += 1
                    label = str(st["next"])
                tid = monster_token(m, ref, tx, ty, hidden, wait and st["many"], label=label)
                names.append(bestiary.table_name(mon))
            else:                     # участник боя без фишки
                r = ref
                before.update(take_actor(m, f"en:{r['id']}"))       # фишка участника с другого поля переезжает сюда
                nm, lb = split_label(pal_name(r["name"]))
                tid = monster_token(m, r["monster"], tx, ty, hidden, False, name=nm, actor=f"en:{r['id']}", hp=r["hp"], hp_max=r["hp_max"], label=lb, extra=jload(r["extra"]))
                names.append(pal_name(r["name"]))
            ids.append(tid)
        after = token_rows(m["id"], ids + extra)
        for k in before:
            after.setdefault(k, None)
        full_before = {k: before.get(k) for k in after}
        uniq = []
        for n in names:
            if n not in uniq:
                uniq.append(n)
        label = ", ".join(f"{n} ×{names.count(n)}" if names.count(n) > 1 else n for n in uniq[:4]) + ("…" if len(uniq) > 4 else "")
        write_op(m, "add", list(after), full_before, after, "Поставлено: " + label)
        if in_combat_here(m) or hidden:
            a.bump(cid)
        return ids

    @app.route("/map/<int:mid>/token", methods=["POST"])
    @a.login_required
    def vtt_token(mid):
        m, c, role = get_field(mid)
        db, f, cid = get_db(), request.form, m["campaign_id"]
        act = f.get("action", "")
        if act in K.PLAY_ACTIONS:          # движение и его действия: Мастер — всегда, игрок — своя фишка по правам (vtt_play.py)
            return K.play(m, c, role, act)
        if act == "enter" and role == "pl":      # игрок ставит фишку своего героя в стартовую зону
            return K.enter(m, c)
        if role != "gm":
            abort(403)
        if act == "reach":                 # досягаемость существа — для атак по возможности и «не достаёт»
            return K.set_reach(m, c)
        since = f.get("since", type=int)
        try:
            ids = [int(i) for i in json.loads(f.get("ids") or "[]")][:300]
        except (ValueError, TypeError):
            return fail("Не удалось прочитать список фишек.")
        if act == "add":
            x, y = fnum(f.get("x")), fnum(f.get("y"))
            if x is None or y is None:
                return fail("Не удалось определить место на поле.")
            try:
                raw = json.loads(f.get("items") or "[]")[:40]
                items = [(str(i[0]), i[1] if i[0] == "mon" else int(i[1]), int(i[2]) if len(i) > 2 else 1) for i in raw]
            except (ValueError, TypeError, IndexError):
                return fail("Не удалось прочитать список фишек.")
            rules = vtt_rules(c)
            wait = f.get("wait") == "1" if f.get("wait") in ("0", "1") else rules["number_on_reveal"]
            made = add_tokens(m, c, items, x, y, hidden=f.get("hidden") == "1", wait=wait and f.get("hidden") == "1")
            if not made:
                return fail("Нечего ставить: выберите героя, НПС или существо (на поле не больше 300 фишек).")
            return done(m, c, since, ids=made)
        rows = token_rows(mid, ids)
        if not rows:
            return fail("Фишка не найдена. Возможно, её уже убрали.", 409, "gone")
        ids = list(rows)
        names = ", ".join(token_name(r) for r in list(rows.values())[:3]) + ("…" if len(rows) > 3 else "")
        if act == "del":
            db.execute(f"DELETE FROM vtt_tokens WHERE map_id = ? AND id IN ({','.join('?' * len(ids))})", (mid, *ids))
            ride = K.aoe_riders(m, ids)          # области, которые ездили с ними
            write_op(m, "del", ids, {**rows, **ride}, dict.fromkeys([*ids, *ride]), f"Убрано: {names}")
            a.bump(cid)
            return done(m, c, since)
        if act == "edit":
            sets, label, bump = {}, "изменено", False
            if f.get("hidden") in ("0", "1"):
                sets["hidden"] = int(f.get("hidden"))
                label, bump = ("спрятано" if sets["hidden"] else "показано"), True
            if f.get("locked") in ("0", "1"):
                sets["locked"] = int(f.get("locked"))
                label = "замок поставлен" if sets["locked"] else "замок снят"
            if f.get("tv_hide") in ("0", "1"):
                sets["tv_hide"] = int(f.get("tv_hide"))
                label = "не на ТВ" if sets["tv_hide"] else "снова на ТВ"
            if f.get("side") in SIDES:
                sets["side"] = f.get("side")
                label = "сторона — " + SIDES[sets["side"]].lower()
            if f.get("size") in SIZES:
                sets["size"] = f.get("size")
                label = "размер — " + SIZE_NAMES[sets["size"]].lower()
            for i, r in rows.items():
                one = dict(sets)
                data = jload(r["data"])
                if "name" in f and r["actor"].split(":")[0] not in ("pc", "npc"):
                    one["name"] = " ".join(f.get("name").split())[:75] or r["name"]
                if "label" in f:
                    one["label"] = re.sub(r"[^\w]", "", f.get("label"))[:4]
                if "note" in f:
                    data["note"] = f.get("note").strip()[:600]
                if f.get("allow") in ("0", "1"):          # «Разрешить ход сейчас»: одно перемещение вне очереди
                    data["allow_once"] = 1 if f.get("allow") == "1" else 0
                    label = "ход вне очереди разрешён" if data["allow_once"] else "ход вне очереди снят"
                if "hp" in f and f.get("hp").strip() != "":
                    v = hp_expr(f.get("hp"), r["hp"], r["hp_max"])
                    if v is None:
                        return fail("Хиты: «-7» снимает, «+5» лечит, просто число ставит точное значение.")
                    one["hp"] = v
                    if r["hp_max"] is None:
                        one["hp_max"] = v
                    data["dead"] = 1 if v == 0 else 0
                    label = f"хиты {r['hp'] if r['hp'] is not None else '—'} → {v}"
                if "hp_max" in f and (f.get("hp_max") or "").strip().isdigit():
                    one["hp_max"] = max(1, min(99999, int(f.get("hp_max"))))
                if "size" in one and data.get("on"):          # верхом: размер — самого всадника, место он занимает скакуна
                    data["on"].update(size=one.pop("size"), w=None)
                if "size" in one:
                    one["x"], one["y"] = snap(m, r["x"], r["y"], one["size"])
                if one.get("hidden") == 0 and data.pop("num_wait", None):       # «номер при появлении»: номер получает показавшийся
                    one["label"] = str(next_label(mid, r["name"], skip=[i])[0] + 1)
                    db.execute("UPDATE vtt_tokens SET label = ? WHERE id = ?", (one["label"], i))
                one["data"] = json.dumps(data, ensure_ascii=False)
                db.execute(f"UPDATE vtt_tokens SET {', '.join(k + ' = ?' for k in one)} WHERE id = ?", (*one.values(), i))
            write_op(m, "edit", ids, rows, token_rows(mid, ids), f"{names}: {label}")
            if bump:
                a.bump(cid)                # спрятанный участник пропадает из порядка ходов у игроков и на ТВ
            return done(m, c, since)
        return fail("Неизвестное действие.")

    @app.route("/map/<int:mid>/palette")
    @a.admin_required
    def vtt_palette(mid):
        """Что можно поставить на поле: герои, НПС, участники боя без фишек, бестиарий."""
        m, c = gm_field(mid)
        db, cid = get_db(), m["campaign_id"]
        info = actors(cid, "gm")["info"]
        placed = {r["actor"]: r["map_id"] for r in db.execute(
            "SELECT t.actor, t.map_id FROM vtt_tokens t JOIN campaign_maps mm ON mm.id = t.map_id WHERE mm.campaign_id = ?", (cid,))}
        heroes = [{"id": int(k[3:]), "name": v["name"], "img": v["img"], "here": placed.get(k) == mid, "else": k in placed and placed[k] != mid}
                  for k, v in info.items() if k.startswith("pc:") and v.get("status") not in ("left", "dead")]
        npcs = [{"id": int(k[4:]), "name": v["name"], "img": v["img"], "here": placed.get(k) == mid, "else": k in placed and placed[k] != mid}
                for k, v in info.items() if k.startswith("npc:")]
        fight = []
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if cb:
            for r in db.execute("SELECT * FROM combatants WHERE combat_id = ? ORDER BY position, id", (cb["id"],)):
                key = f"pc:{r['ref_id']}" if r["kind"] == "pc" else f"npc:{r['ref_id']}" if r["kind"] == "npc" else f"en:{r['id']}"
                if placed.get(key) != mid:
                    fight.append({"id": r["id"], "name": info.get(key, {}).get("name") or r["name"], "kind": r["kind"]})
        customs, srd = bestiary.all_monsters(db)
        mons = [{"ref": bestiary.ref_of(x), "name": x["name"] + (" ★" if x.get("my") else ""), "size": (x.get("size") or "")[:3],
                 "cr": str(x.get("cr", "")), "xp": x.get("xp")} for x in customs + srd]
        return {"ok": True, "heroes": sorted(heroes, key=lambda h: h["name"]), "npcs": sorted(npcs, key=lambda h: h["name"]),
                "combat": fight, "monsters": mons, "combat_elsewhere": bool(cb and cb["map_id"] != mid), "groups": K.groups(cid)}

    # ---------------- отмена, повтор, история ----------------
    def undo_one(m):
        db = get_db()
        o = db.execute("SELECT * FROM vtt_ops WHERE map_id = ? AND kind IN ('add','move','edit','del') AND undone = 0 ORDER BY id DESC LIMIT 1",
                       (m["id"],)).fetchone()
        if o is None:
            return None
        rows = jload(o["before"])
        restore_rows(m, rows)
        db.execute("UPDATE vtt_ops SET undone = 1 WHERE id = ?", (o["id"],))
        write_op(m, "undo", [int(k) for k in rows if str(k).isdigit()], {k: 0 for k in rows if str(k)[:1] in ("s", "w", "l")}, label="Отменено: " + o["label"])
        if any(str(k)[:1] in ("f", "l") for k in rows):
            K.fog_bump(m, True)
        return o

    @app.route("/map/<int:mid>/undo", methods=["POST"])
    @a.login_required
    def vtt_undo(mid):
        m, c, role = get_field(mid)
        if role != "gm":            # игрок отменяет только свой последний шаг, пока после него на поле ничего не менялось
            if role != "pl" or not K.player_can_undo(m, a.current_user()["id"]):
                return fail("Отменить можно только свой последний шаг, пока после него на поле ничего не менялось.", 403, "foreign")
            o = undo_one(m)
            return done(m, c, request.form.get("since", type=int), label=o["label"].split("⚠")[0].rstrip(" ·"), count=1)
        to = request.form.get("to", type=int)
        last, n = None, 0
        while n < HISTORY:
            if to is not None and not get_db().execute(
                    "SELECT 1 FROM vtt_ops WHERE map_id = ? AND id >= ? AND kind IN ('add','move','edit','del') AND undone = 0", (mid, to)).fetchone():
                break
            o = undo_one(m)
            if o is None:
                break
            last, n = o, n + 1
            if to is None:
                break
        if last is None:
            return fail("Отменять нечего.", 409, "empty")
        a.bump(m["campaign_id"])
        return done(m, c, request.form.get("since", type=int), label=last["label"], count=n, warn=MISS if g.get("vtt_miss") else "")

    @app.route("/map/<int:mid>/redo", methods=["POST"])
    @a.admin_required
    def vtt_redo(mid):
        m, c = gm_field(mid)
        db = get_db()
        o = db.execute("SELECT * FROM vtt_ops WHERE map_id = ? AND undone = 1 ORDER BY id LIMIT 1", (mid,)).fetchone()
        if o is None:
            return fail("Повторять нечего.", 409, "empty")
        rows = jload(o["after"])
        restore_rows(m, rows, "redo")
        db.execute("UPDATE vtt_ops SET undone = 0 WHERE id = ?", (o["id"],))
        write_op(m, "redo", [int(k) for k in rows if str(k).isdigit()], {k: 0 for k in rows if str(k)[:1] in ("s", "w", "l")}, label="Повторено: " + o["label"])
        if any(str(k)[:1] in ("f", "l") for k in rows):
            K.fog_bump(m, True)
        a.bump(m["campaign_id"])
        return done(m, c, request.form.get("since", type=int), label=o["label"], warn=MISS if g.get("vtt_miss") else "")

    @app.route("/map/<int:mid>/history")
    @a.admin_required
    def vtt_history(mid):
        gm_field(mid)
        rows = get_db().execute("SELECT o.id, o.label, o.undone, o.created_at, u.username FROM vtt_ops o LEFT JOIN users u ON u.id = o.user_id"
                                " WHERE o.map_id = ? AND o.kind IN ('add','move','edit','del') ORDER BY o.id DESC LIMIT ?", (mid, HISTORY)).fetchall()
        return {"ok": True, "ops": [{"id": r["id"], "label": r["label"], "undone": bool(r["undone"]), "at": r["created_at"][11:16],
                                    "who": r["username"] or ""} for r in rows]}

    # ---------------- указка и «смотрите сюда» ----------------
    @app.route("/map/<int:mid>/ping", methods=["POST"])
    @a.login_required
    def vtt_ping(mid):
        m, c, role = get_field(mid)
        if role == "tv":
            abort(403)
        db, f, u = get_db(), request.form, a.current_user()
        x, y = fnum(f.get("x")), fnum(f.get("y"))
        kind = "look" if f.get("kind") == "look" else "ping"
        if x is None or y is None or not (0 <= x <= m["w"] and 0 <= y <= m["h"]):
            return fail("Указку можно ставить только в пределах поля.")
        if kind == "look" and role != "gm":
            abort(403)
        if time.time() - _last_ping.get(u["id"], 0) < 1:
            return fail("Указку можно ставить не чаще раза в секунду.", 429, "rate")
        _last_ping[u["id"]] = time.time()
        who = "Мастер"
        if role != "gm":
            r = db.execute("SELECT name FROM characters WHERE campaign_id = ? AND owner_id = ? AND status = 'alive' AND veiled = 0 AND joined = 1 ORDER BY id", (c["id"], u["id"])).fetchone()
            who = r["name"] if r else u["username"]
        db.execute("DELETE FROM vtt_pings WHERE created_at < ?", (time.time() - 60,))
        pid = db.execute("INSERT INTO vtt_pings (map_id, user_id, x, y, kind, who, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (mid, u["id"], x, y, kind, who, time.time())).lastrowid
        if kind == "look" and on_tv(mid):         # камера ТВ остаётся там, куда показал Мастер
            view = jload(a.tv_screen_row()["view"])
            view.update(cx=x, cy=y)
            db.execute("UPDATE tv_screen SET view = ?, seq = seq + 1 WHERE id = 1", (json.dumps(view),))
        db.commit()
        return {"ok": True, "id": pid}

    # ---------------- телевизор: показать, убрать, камера, затемнение ----------------
    @app.route("/map/<int:mid>/tv", methods=["POST"])
    @a.admin_required
    def vtt_tv(mid):
        m, c = gm_field(mid)
        db, f = get_db(), request.form
        act = f.get("action")
        scr = a.tv_screen_row()
        view = jload(scr["view"]) if on_tv(mid) else {}
        if act == "show":
            a.tv_screen_set(campaign_id=m["campaign_id"], page="map", arg=str(mid), scroll=0, view=json.dumps(dict({"camera": view.get("camera", "auto")}, **{k: v for k, v in jload(scr["view"]).items() if k in ("mode", "edges")})))
        elif act == "off":
            if on_tv(mid):
                a.tv_screen_set(page="party", arg="", scroll=0, blackout=0)
        elif act == "blackout":
            a.tv_screen_set(blackout=1 if f.get("on") == "1" else 0)
        elif act in ("view", "camera"):
            if not on_tv(mid):
                return fail("Сначала покажите поле на ТВ.", 409, "off")
            if act == "view":
                cx, cy, w, h = (fnum(f.get(k)) for k in ("cx", "cy", "w", "h"))
                if None in (cx, cy, w, h) or w < 10 or h < 10:
                    return fail("Не удалось прочитать область.")
                view.update(cx=cx, cy=cy, w=min(w, m["w"] * 3), h=min(h, m["h"] * 3))
                if f.get("camera") in ("auto", "gm", "fixed"):
                    view["camera"] = f.get("camera")
                elif view.get("camera", "auto") == "auto" and in_combat_here(m):
                    view["camera"] = "gm"                 # Мастер сам показал область — камера больше не уходит за ходом
            elif f.get("camera") in ("auto", "gm", "fixed"):
                view["camera"] = f.get("camera")
            a.tv_screen_set(view=json.dumps(view))
        elif act == "vision":               # чьими глазами смотрит телевизор при тумане «по зрению»: весь отряд или один герой
            if not on_tv(mid):
                return fail("Сначала покажите поле на ТВ.", 409, "off")
            who = f.get("who") or ""
            view["vision"] = who if who.startswith("pc:") and db.execute("SELECT 1 FROM vtt_tokens WHERE map_id = ? AND actor = ?", (mid, who)).fetchone() else "party"
            a.tv_screen_set(view=json.dumps(view))
        elif act in T.ACTIONS:              # ТВ на столе: вид, сдвиг целыми клетками, калибровка (turntables/vtt_table.py)
            if not on_tv(mid):
                return fail("Сначала покажите поле на ТВ.", 409, "off")
            cal = jload(scr["calib"])
            err = T.action(act, f, view, cal, m, _tv, grid_of(m))
            if err:
                return fail(err)
            a.tv_screen_set(view=json.dumps(view, ensure_ascii=False), calib=json.dumps(cal, ensure_ascii=False))
        else:
            return fail("Неизвестное действие.")
        a.bump(m["campaign_id"])
        db.commit()
        return {"ok": True, "tv": tv_block(refresh(mid), "gm")}

    # ---------------- бой на поле ----------------
    def enlist(cid, cb_id, toks, first=0):
        """Фишки становятся участниками боя, начиная с места first. → (герои и НПС, существа на виду, строки Мастеру, связанные фишки)."""
        db, info = get_db(), actors(cid, "gm")["info"]
        names, joins, gm_notes, linked = [], [], [], []
        for pos, t in enumerate(toks, first):
            kind, _, ref = t["actor"].partition(":")
            if kind == "pc" and t["actor"] in info:
                db.execute("INSERT INTO combatants (combat_id, kind, ref_id, name, position) VALUES (?, 'pc', ?, ?, ?)", (cb_id, int(ref), info[t["actor"]]["name"], pos))
                names.append(info[t["actor"]]["name"])
            elif kind == "npc" and t["actor"] in info:
                n = db.execute("SELECT * FROM npcs WHERE id = ?", (int(ref),)).fetchone()
                hp = jload(n["data"]).get("hp")
                hp = int(hp) if str(hp or "").strip().isdigit() else None
                db.execute("INSERT INTO combatants (combat_id, kind, ref_id, name, hp, hp_max, position) VALUES (?, 'npc', ?, ?, ?, ?, ?)",
                           (cb_id, int(ref), n["name"], hp, hp, pos))
                if t["hidden"] or a.npc_display(n) != n["name"]:        # спрятан или игроки не знают имени
                    gm_notes.append(n["name"] + (" (спрятан)" if t["hidden"] else ""))
                else:
                    names.append(n["name"])
            else:
                mon = bestiary.get(t["monster"], db) if t["monster"] else None
                nm = token_name(t)
                eid = db.execute("INSERT INTO combatants (combat_id, kind, name, hp, hp_max, position, monster, ac) VALUES (?, 'enemy', ?, ?, ?, ?, ?, ?)",
                                 (cb_id, nm, t["hp"], t["hp_max"], pos, t["monster"], mon["ac"] if mon else None)).lastrowid
                db.execute("UPDATE vtt_tokens SET actor = ? WHERE id = ?", (f"en:{eid}", t["id"]))
                linked.append(t["id"])
                bossy = a.boss_attach(eid, "", t["monster"], [x["monster"] for x in toks].count(t["monster"]) == 1)
                if bossy:
                    gm_notes.append(bossy)
                if not t["hidden"]:
                    joins.append(nm)
                gm_notes.append(f"{nm}: хиты {t['hp'] if t['hp'] is not None else '?'}" + (f", КД {mon['ac']}" if mon else "") + (" (спрятан)" if t["hidden"] else ""))
        return names, joins, gm_notes, linked

    @app.route("/map/<int:mid>/combat", methods=["POST"])
    @a.admin_required
    def vtt_combat(mid):
        m, c = gm_field(mid)
        db, f, cid = get_db(), request.form, m["campaign_id"]
        act = f.get("action")
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        if act == "start":
            if cb is not None:
                return fail("Бой уже идёт. Закончите его или поставьте на это поле.", 409, "busy")
            try:
                ids = [int(i) for i in json.loads(f.get("ids") or "[]")][:60]
            except (ValueError, TypeError):
                ids = []
            toks = list(token_rows(mid, ids).values())
            order = {"pc": 0, "npc": 1}
            toks.sort(key=lambda t: (order.get(t["actor"].split(":")[0], 2), t["id"]))
            if not toks:
                return fail("Выделите фишки участников боя.")
            snap_ = a.Snapshot().combat(cid)
            limit = f.get("turn_limit", type=int)
            cb_id = db.execute("INSERT INTO combats (campaign_id, updated_at, started_at, turn_limit, turn_started, map_id) VALUES (?, ?, ?, ?, ?, ?)",
                               (cid, now(), now(), limit if limit in a.TURN_LIMITS else 0, now(), mid)).lastrowid
            names, joins, gm_notes, linked = enlist(cid, cb_id, toks)
            a.band_join(cid)
            a.log_event(cid, ["⚔ Бой начат" + (": " + ", ".join(names) if names else "")] + (["В бой вступают: " + ", ".join(joins)] if joins else []),
                        kind="combat", undo=snap_.dump())
            if gm_notes:
                a.log_event(cid, gm_notes, kind="combat", gm_only=True)
            if vtt_rules(c).get("pause_off_on_combat", True):       # начало боя снимает паузу движения
                st = jload(m["settings"])
                if st.get("pause"):
                    st["pause"] = 0
                    db.execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), mid))
            write_op(m, "link", linked, label="Начат бой")
            scr = a.tv_screen_row()
            if vtt_rules(c)["tv_on_combat"] and scr["campaign_id"] in (cid, None) and not on_tv(mid):
                a.tv_screen_set(campaign_id=cid, page="map", arg=str(mid), scroll=0, view=json.dumps({"camera": "auto"}))
            a.bump(cid)
            return done(m, c, f.get("since", type=int))
        if act == "join":                          # выбранные фишки вступают в идущий бой: место в конце, инициативу впишут
            if cb is None:
                return fail("Бой не идёт.", 409, "none")
            try:
                ids = [int(i) for i in json.loads(f.get("ids") or "[]")][:60]
            except (ValueError, TypeError):
                ids = []
            old = db.execute("SELECT * FROM combatants WHERE combat_id = ?", (cb["id"],)).fetchall()
            inside = {f"pc:{r['ref_id']}" if r["kind"] == "pc" else f"npc:{r['ref_id']}" if r["kind"] == "npc" else f"en:{r['id']}" for r in old}
            toks = [t for t in token_rows(mid, ids).values() if t["actor"] not in inside and not t["actor"].startswith("obj:")]
            if not toks:
                return fail("Все выбранные уже в бою.", 409, "state")
            toks.sort(key=lambda t: t["id"])
            snap_ = a.Snapshot().combat(cid)
            names, joins, gm_notes, linked = enlist(cid, cb["id"], toks, max((r["position"] for r in old), default=-1) + 1)
            undo = snap_.dump()
            a.band_join(cid)
            if names or joins:
                a.log_event(cid, "В бой вступают: " + ", ".join(names + joins), kind="combat", undo=undo)
            if gm_notes:
                a.log_event(cid, gm_notes, kind="combat", gm_only=True, undo=None if names or joins else undo)
            write_op(m, "link", linked, label="В бой: " + ", ".join(token_name(t) for t in toks))
            a.bump(cid)
            return done(m, c, f.get("since", type=int), joined=len(toks))
        if act == "place":
            if cb is None:
                return fail("Бой не идёт.", 409, "none")
            x, y = fnum(f.get("x")), fnum(f.get("y"))
            if x is None or y is None:
                x, y = m["w"] / 2, m["h"] / 2
            have = {r["actor"] for r in db.execute("SELECT actor FROM vtt_tokens WHERE map_id = ?", (mid,))}
            items = []
            for r in db.execute("SELECT * FROM combatants WHERE combat_id = ? ORDER BY position, id", (cb["id"],)):
                key = f"pc:{r['ref_id']}" if r["kind"] == "pc" else f"npc:{r['ref_id']}" if r["kind"] == "npc" else f"en:{r['id']}"
                if key not in have:
                    items.append(("cb", r["id"], 1))
            db.execute("UPDATE combats SET map_id = ? WHERE id = ?", (mid, cb["id"]))
            if items:
                add_tokens(m, c, items, x, y)
            else:
                write_op(m, "link", [], label="Бой поставлен на поле")
            a.log_event(cid, f"🗺 Бой идёт на поле «{m['title']}»", kind="combat", gm_only=True)
            a.bump(cid)
            return done(m, c, f.get("since", type=int))
        return fail("Неизвестное действие.")

    orig_finish = a.finish_combat_report

    def finish_combat_report(cid, cb):
        """Перед удалением боя: хиты врагов возвращаются в их фишки (фишки остаются существами на месте, павшие — телами)."""
        try:
            db = get_db()
            touched = {}
            for it in (orig_combat_state(cid) or {"entries": []})["entries"]:
                if it["kind"] != "enemy":
                    continue
                for t in db.execute("SELECT * FROM vtt_tokens WHERE actor = ?", (f"en:{it['id']}",)).fetchall():
                    data = jload(t["data"])
                    data["dead"] = 1 if it.get("fallen") else 0
                    db.execute("UPDATE vtt_tokens SET hp = ?, hp_max = ?, data = ? WHERE id = ?",
                               (it["hp"], it["hp_max"], json.dumps(data, ensure_ascii=False), t["id"]))
                    touched.setdefault(t["map_id"], []).append(t["id"])
            for map_id, ids in touched.items():
                write_op(refresh(map_id), "link", ids, label="Бой завершён")
        except Exception:
            app.logger.exception("vtt: конец боя")
        return orig_finish(cid, cb)

    a.finish_combat_report = finish_combat_report

    K.sizes, K.enlist = SIZES, enlist
    K.get_field, K.gm_field, K.vtt_rules, K.actors, K.visible, K.token_name = get_field, gm_field, vtt_rules, actors, visible, token_name
    K.token_rows, K.write_op, K.done, K.fail, K.clamp_xy = token_rows, write_op, done, fail, clamp_xy
    K.save_field, K.check_image, K.add_tokens = save_field, check_image, add_tokens
    a.vtt_place = add_tokens          # встреча в пути (turntables/journey.py): пустое поле нужного размера и фишки на нём
    a.vtt_size = size_key             # размер существа словом: подмога босса (turntables/boss_more.py)

    def drop_actor(actor):
        """Убрать фишку участника с его поля: подмога босса после «Отменить»."""
        for t in get_db().execute("SELECT * FROM vtt_tokens WHERE actor = ?", (actor,)).fetchall():
            get_db().execute("DELETE FROM vtt_tokens WHERE id = ?", (t["id"],))
            write_op(refresh(t["map_id"]), "del", [t["id"]], {t["id"]: dict(t)}, {t["id"]: None}, f"Убрано: {token_name(t)}")

    a.vtt_drop_actor = drop_actor
    a.vtt_blank_field = lambda cid, title, cols, rows, pattern: save_field(cid, title[:100], blank_image(cols, rows, pattern), "png", aligned=True, grid_px=70.0, fog="none")
    vtt_play.install(a, K)
    vtt_fog.install(a, K)
    vtt_walls.install(a, K)
    vtt_vision.install(a, K)         # после тумана и движения: зрение оборачивает их помощников
    vtt_secret.install(a, K)         # скрытое: ловушки, тайники, улики, рычаги
    vtt_strike.install(a, K)         # чем ударить выбранную фишку — для прицела и карточки
    vtt_high.install(a, K)           # высота фишек, расстояния с ней и падение
    vtt_tactic.install(a, K)         # тактика: укрытие, прицел, атаки по возможности
    vtt_aoe.install(a, K)            # области заклинаний и цели
    vtt_zones.install(a, K)          # зоны: вход, начало и конец хода, срок
    VFX.install(a, K)                # ролики и путь на фишках
    vtt_many.install(a, K)           # урон, лечение и состояния сразу нескольким фишкам
    vtt_aoo.install(a, K)            # атака по возможности: фишка ждёт ответа
    vtt_mount.install(a, K)          # верхом: всадник и скакун ездят вместе
    vtt_stunt.install(a, K)          # манёвры: сквозь врага, толчок сдвигает фишку, держится на большом существе
    vtt_reach.install(a, K)          # куда дойдёт за ход: клетки для планшета и ТВ на столе
    vtt_saves.install(a, K)          # спасброски от области — списком рядом с картой
    vtt_draw.install(a, K)           # рисунки, надписи и метки
    vtt_prep.install(a, K)           # подготовка: «Проверить поле»
    vtt_weather.install(a, K)        # атмосфера: погода, тонировка дня и ночи
    vtt_floors.install(a, K)         # этажи: перевод фишек через зону «Переход»
    plan_map.install(a, K)           # подземелья, пещеры, дома, корабли: поле по плану
    vtt_chase.install(a, K)          # погоня: дорожка, рывки, осложнения
    vtt_tiles.install(a, K)          # защита картинки: игроку и ТВ — только открытые плитки
    vtt_video.install(a, K)          # видео-карты: вода течёт, огонь горит
    vtt_sound.install(a, K)          # звук мест: водопад шумит, когда отряд рядом
    vtt_api.install(a, K)            # запросы поля для приложения игрока: /api/player/…/field
    return a
