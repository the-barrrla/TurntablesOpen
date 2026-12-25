"""Смена класса в редакторе героя в настоящем браузере (F-054, «рядом»).
Вместе с классом убираются только выборы прежнего класса: выборы расы, предыстории и черт остаются, сообщение называет
только убранное. На листе после смены класса нет умений прежнего класса из итога давнего повышения.
Запускается отдельно: python tests/browser_class_change.py [порт] [папка для снимков]
"""
import json
import logging
import socket
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from forge_kit import *


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


PORT = int(sys.argv[1]) if len(sys.argv) > 1 else free_port()
OUT = sys.argv[2] if len(sys.argv) > 2 else ""
logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, errors = f"http://127.0.0.1:{PORT}", []
pl = client("pl", create=False)
AB8 = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}
keeper = save("class", klass("Страж маяка", feats=[feat(1, "Свет во тьме"), feat(2, "Ровное пламя")]))
data_of = lambda hid: json.loads(q("SELECT data FROM characters WHERE id = ?", (hid,))[0]["data"])          # noqa: E731

# Торин: дварф-воин 1 уровня с боевым стилем и инструментом дварфа; повышение до 2 — в итоге «Всплеск действий»
dwarf = {"race": "dwarf", "subrace": "hill", "background": "sailor", "alignment": "ng", "ability_method": "standard", "feats": ["tough"], "abilities_base": AB8,
         "class": "fighter", "level": 1, "skills": ["athletics", "perception"], "choices": {"fstyle": ["defense"], "dwarf_tool": ["smith"]},
         "proficiency_choices": {"race:dwarf:tools": ["tool:smiths-tools"]}}
x("UPDATE characters SET data = ?, approval = 'approved' WHERE id = ?", (json.dumps(dwarf, ensure_ascii=False), tor["id"]))
gm.post(f"/campaign/{cid_}/levelup", data={"csrf_token": gm.t, "pc": [tor["id"]]})
lid = q("SELECT id FROM levelups WHERE character_id = ? AND status = 'pending'", (tor["id"],))[0]["id"]
pl.post(f"/levelup/{lid}", data={"csrf_token": pl.t, "hp_mode": "roll", "hp_roll": "4"})
ok(data_of(tor["id"])["level"] == 2, "Торин: воин 2 уровня, повышение записано")
# Элара: высший эльф с заговором расы и чертой «Атлет» (+1 на выбор), черновик игрока
elf = {"race": "elf", "subrace": "high", "background": "sage", "alignment": "ng", "ability_method": "standard", "feats": ["athlete"],
       "abilities_base": {**AB8, "str": 8, "int": 15}, "class": "wizard", "level": 1, "skills": ["arcana", "history"],
       "choices": {"race_cantrip": ["light"], "asi_athlete": ["dex"]}}


def change_class(p, hid):
    """В редакторе героя выбрать «Страж маяка» → текст сообщения об убранном (пусто, если его нет)."""
    p.goto(BASE + f"/character/{hid}/edit")
    p.wait_for_selector("#sec-class .acc-head")
    p.wait_for_timeout(900)
    if p.locator("#sec-class .acc-head").get_attribute("aria-expanded") != "true":
        p.click("#sec-class .acc-head")
    card = p.locator("#pk-class .pk-item, #pk-class [data-id]").filter(has_text="Страж маяка").first
    card.scroll_into_view_if_needed()
    card.click()
    p.wait_for_timeout(400)
    more = p.locator("#pk-class button", has_text="Выбрать")
    if more.count():
        more.first.click()
        p.wait_for_timeout(400)
    return p.evaluate("(() => { const n = document.querySelector('#class-lost'); return n && !n.hidden ? n.textContent.trim() : ''; })()")


def save_hero(p):
    p.locator("button", has_text="Сохранить персонажа").first.click()
    p.wait_for_url(lambda u: "/edit" not in u)


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for user, view, (w, h) in (("gm", "монитор", (1440, 900)), ("pl2", "планшет", (1180, 820)), ("pl2", "телефон", (390, 844))):
        ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block", has_touch=w < 1300, is_mobile=w < 500)
        p = ctx.new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(f"{view}: {e}"))
        p.goto(BASE + "/login")
        p.fill("input[name=username]", user)
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_url(lambda u: "/login" not in u)
        if user == "gm":
            # ---------- Мастер меняет класс согласованному герою ----------
            lost = change_class(p, tor["id"])
            if OUT:
                p.evaluate("document.querySelector('#class-lost').scrollIntoView({block: 'center', behavior: 'instant'})")
                p.screenshot(path=f"{OUT}/class-change-lost-{w}.png")
            ok("Боевой стиль" in lost and "Инструменты дварфа" not in lost, f"{view}: сообщение называет только убранное вместе с классом: {lost!r}")
            save_hero(p)
            d = data_of(tor["id"])
            ok(d["class"] == keeper and d["choices"].get("dwarf_tool") == ["smith"] and "fstyle" not in d["choices"], f"{view}: инструмент дварфа на месте, боевого стиля нет: {d['choices']}")
            p.goto(BASE + f"/character/{tor['id']}")
            p.wait_for_timeout(700)
            text = p.evaluate("(() => { document.querySelectorAll('details').forEach(d => { d.open = true; }); return document.body.innerText; })()")
            if OUT:
                p.screenshot(path=f"{OUT}/class-change-sheet-{w}.png")
            ok("Всплеск действий" not in text and "Ровное пламя" in text, f"{view}: на листе умения нового класса, «Всплеска действий» воина нет")
        else:
            # ---------- игрок меняет класс в своём черновике: заговор расы и «+1» черты остаются ----------
            x("UPDATE characters SET data = ?, approval = 'draft' WHERE id = ?", (json.dumps(elf, ensure_ascii=False), ela["id"]))
            lost = change_class(p, ela["id"])
            ok(not lost, f"{view}: убирать нечего — сообщения нет: {lost!r}")
            ok(not p.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{view}: редактор не шире окна")
            save_hero(p)
            d = data_of(ela["id"])
            ok(d["class"] == keeper and d["choices"].get("race_cantrip") == ["light"] and d["choices"].get("asi_athlete") == ["dex"],
               f"{view}: заговор расы и «+1» черты пережили смену класса: {d['choices']}")
        ctx.close()
    b.close()
ok(not errors, f"ошибок страниц нет: {errors}")
print("ALL OK")
