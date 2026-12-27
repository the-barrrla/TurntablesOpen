"""Сторож дизайн-системы: в стилях не появляются новые «сырые» значения.

Считает то же, что tools/css_audit.py: размеры шрифта в rem/px вместо var(--fs-*), радиусы в px вместо var(--r-*),
:hover вне @media (hover: hover), запасные цвета у токенов темы var(--accent, #…) в файлах, которые грузятся с tokens.css.
Остаток ниже — осознанные исключения (крупные заголовки, clamp() на ТВ и во вступлении, печать, файлы без токенов,
combat-plus.css — его переводит другая работа). Новое правило пишите на токенах; если исключение правда нужно —
поднимите число здесь и объясните в комментарии."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import css_audit  # noqa: E402

errors = []


def ok(cond, msg):
    print(("OK   " if cond else "FAIL ") + msg)
    if not cond:
        errors.append(msg)


# (размеры шрифта, радиусы, :hover вне hover) — потолок на файл; файлов нет в списке — значит 0
ALLOWED = {
    "break.css": (8, 0, 0),           # экран перерыва на ТВ: clamp() под экран
    "calendar.css": (1, 1, 0),        # крупные часы мира, круглая отметка дня
    "campmap.css": (0, 1, 0),
    "charwin.css": (1, 0, 0),         # крупный значок на «листе-превью»
    "combat-plus.css": (0, 1, 0),     # дорожка погони: скругление по её высоте
    "shop-tv.css": (10, 1, 0),        # витрина лавки на ТВ: сцена 1920×1080, как у простоя
    "auction-tv.css": (27, 0, 0),     # зал аукциона на ТВ: сцена 1920×1080
    "downtime-tv.css": (21, 3, 0),    # простой на ТВ: сцена нарисована в поле 1920×1080 и растягивается целиком
    "tavern-games-tv.css": (22, 1, 0),       # игры в таверне на ТВ: сцена 1920×1080, как у лавки
    "tavern-tv-more.css": (12, 4, 0),        # продолжение той же сцены: карты, доски, дорожка
    "feedback.css": (1, 0, 0),        # «404» на странице ошибки
    "forms.css": (3, 1, 1),           # подключён и на страницах ритуала без tokens.css
    "fx-strike.css": (0, 1, 0),       # каменные обломки прежних финалов: угол 2px
    "fx-cards.css": (1, 0, 0),        # число на рисунке к20 — в единицах самого рисунка
    "fx.css": (17, 0, 0),             # цифры урона и заставки — крупнее шкалы
    "intro.css": (6, 0, 0),           # сцена вступления: clamp() под экран
    "party-layout.css": (1, 0, 0),
    "ritual-player.css": (4, 0, 0),   # без tokens.css
    "ritual.css": (5, 0, 0),          # созвездие на ТВ: размеры под экран
    "ritual-rooms.css": (1, 0, 0),    # комнаты ожидания на ТВ: одна основа под экран, остальное в em
    "mapprint.css": (4, 1, 0),        # печать карты: отдельная страница без tokens.css, на листе — pt
    "sheet-print.css": (8, 3, 0),     # печать: pt и своя палитра, без tokens.css
    "screens.css": (3, 2, 0),         # крупные заголовки (4–5 rem), clamp() имени мира
    "tv.css": (1, 0, 0),              # ТВ: clamp() под экран
    "vote.css": (7, 0, 0),            # столбики голосования на ТВ: clamp() под экран
    "vtt.css": (3, 0, 0),
}
NO_TOKENS = {"forms.css", "limits.css", "mapprint.css", "ritual-player.css", "sheet-print.css"}   # грузятся и там, где tokens.css нет
# !important (шаг 5.3): потолок на файл. Оставшиеся — reduced-motion, печать, скрытие состояний и случаи, где у правила
# есть настоящий соперник (подчёркивание ссылок в .wiki, свойства элементов по умолчанию, стили из скриптов) —
# снять их без смены вида нельзя. Новых не добавлять.
IMPORTANT = {"audioplayer.css": 2, "campmap.css": 1, "charwin.css": 2, "chat-ui.css": 2, "combat-plus.css": 1, "combatstats.css": 2, "downtime.css": 1, "downtime-tv.css": 2,
             "feedback.css": 7, "forms.css": 6, "fx-cards.css": 8, "fx-final.css": 1, "fx.css": 12, "intro.css": 3, "layers.css": 1, "motion.css": 8,
             "music.css": 9, "party-layout.css": 5, "ritual-player.css": 3, "ritual.css": 10, "search.css": 6, "sheet-print.css": 1,
             "base.css": 3, "screens.css": 22, "tv.css": 1, "vtt.css": 10}
tokens = open(os.path.join(ROOT, "static", "tokens.css"), encoding="utf-8").read()
GLOBAL = set(re.findall(r"(?<![\w-])(--[\w-]+)\s*:", tokens))

for name in sorted(os.listdir(os.path.join(ROOT, "static"))):
    if not name.endswith(".css") or name in css_audit.SKIP:
        continue
    path = os.path.join(ROOT, "static", name)
    r, s = css_audit.audit(path)
    fs, rad, hov = ALLOWED.get(name, (0, 0, 0))
    ok(r["fs_raw"] <= fs, f"{name}: размеры шрифта не на токенах — {r['fs_raw']} (можно {fs})")
    ok(r["rad_raw"] <= rad, f"{name}: радиусы не на токенах — {r['rad_raw']} (можно {rad})")
    ok(r["hover_raw"] <= hov, f"{name}: :hover вне @media (hover: hover) — {r['hover_raw']} (можно {hov})")
    ok(r["important"] <= IMPORTANT.get(name, 0), f"{name}: !important — {r['important']} (можно {IMPORTANT.get(name, 0)})")
    if name not in NO_TOKENS:
        bad = [v for v in re.findall(r"var\((--[\w-]+),\s*(?:#|rgb)", s) if v in GLOBAL]
        ok(not bad, f"{name}: нет запасных цветов у токенов темы ({', '.join(sorted(set(bad))[:5])})")

# Число шрифтом заголовков — ровными цифрами: у Playfair Display, Alegreya, Cormorant и Georgia 3, 4, 5, 7 и 9 иначе
# свисают под строку, а 0, 1 и 2 ростом со строчную букву (так съехали числа сцены «Бой окончен»).
for name in sorted(os.listdir(os.path.join(ROOT, "static"))):
    if name.endswith(".css"):
        css = re.sub(r"/\*.*?\*/", "", open(os.path.join(ROOT, "static", name), encoding="utf-8").read(), flags=re.S)
        bad = [" ".join(sel.split()) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
               if "--font-head" in body and "tabular-nums" in body and "lining-nums" not in body]
        ok(not bad, f"{name}: числа шрифтом заголовков — с lining-nums ({', '.join(bad[:5])})")

print("ALL OK" if not errors else f"FAILED: {len(errors)}")
sys.exit(1 if errors else 0)
