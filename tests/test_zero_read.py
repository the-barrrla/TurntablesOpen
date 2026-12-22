"""Нулевая сессия, окно «Подробнее» на странице игрока (static/zero-read.js): у каждого класса и расы из записок есть
полная запись справочника, страница подключает окно и стили справочника, чтение ничего не пишет и не выдаёт выбор."""
import json
import os
import re

from common import *
import seed  # noqa: F401
from turntables import zero_flow as Z

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("DELETE FROM characters WHERE campaign_id = ?", (cid,))
x("DELETE FROM campaign_members WHERE campaign_id = ?", (cid,))
x("UPDATE campaigns SET zero = ? WHERE id = ?", (json.dumps({"prologue": True, "class_repeat": False, "race_repeat": False,
                                                              "mystery": True, "room": "masks"}), cid))
NAMES = ("Ярослава", "Доброгнев")
P = {n: client(n) for n in NAMES}
UID = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
for n in NAMES:
    x("INSERT INTO campaign_members VALUES (?, ?)", (cid, UID[n]))
URL = f"/campaign/{cid}/zero"
r = gm.post(URL + "/gm", data=dict(csrf_token=gm.t, action="start"))
ok(r.status_code == 200, "Мастер открыл записки")

# ---------- страница игрока ----------
page = P["Ярослава"].get(URL).get_data(as_text=True)
ok('src="/static/zero-read.js' in page and page.index("zero-read.js") < page.index("zero-player.js"),
   "страница записок подключает окно «Подробнее» раньше своего скрипта")
ok('data-ref-classes="/ref/classes"' in page and 'data-ref-races="/ref/races"' in page,
   "окно знает, где в справочнике классы и расы")
ok("reference.css" in page and "homebrew.css" in page, "у записи справочника в окне — его стили и метки правок Мастера")

# ---------- запись справочника о каждом варианте записки ----------
opts = Z.options()
missing = []
for kind, sec in (("class", "classes"), ("race", "races")):
    for it in opts[kind]:
        resp = P["Ярослава"].get(f"/ref/{sec}/{it['id']}?frag=1")
        html = resp.get_data(as_text=True)
        if resp.status_code != 200 or 'class="ref-rec' not in html or it["name"] not in html:
            missing.append(f"{sec}/{it['id']}")
ok(not missing, f"у всех {len(opts['class'])} классов и {len(opts['race'])} рас из записок есть запись справочника" +
   (f" (нет: {', '.join(missing)})" if missing else ""))
rogue = P["Ярослава"].get("/ref/classes/rogue?frag=1").get_data(as_text=True)
ok("Таблица уровней" in rogue and "ref-feat" in rogue and "ref-sub" in rogue, "у класса — таблица уровней, умения и подклассы")
elf = P["Ярослава"].get("/ref/races/elf?frag=1").get_data(as_text=True)
ok("Черты расы" in elf and "ref-sub" in elf, "у расы — черты и подрасы")
ok("<html" not in rogue and "topbar" not in rogue, "запись приходит без страницы вокруг: её можно вставить в окно")

# ---------- чтение ничего не пишет и не выдаёт ----------
before = {t: q(f"SELECT COUNT(*) AS n FROM {t}")[0]["n"] for t in ("zero_slip", "ref_marks")}
for it in opts["class"][:5]:
    P["Доброгнев"].get(f"/ref/classes/{it['id']}?frag=1")
after = {t: q(f"SELECT COUNT(*) AS n FROM {t}")[0]["n"] for t in ("zero_slip", "ref_marks")}
ok(before == after, "листание справочника не оставляет следов: ни записки, ни закладки")
gm_state = gm.get(URL + "/state").get_data(as_text=True)
ok(not any(n in gm_state for n in NAMES) and "rogue" not in gm_state, "Мастер не узнаёт, кто что читал")

# ---------- окно: листание, выбор, одна кнопка для всех на столе ----------
js, pl = read("static/zero-read.js"), read("static/zero-player.js")
ok("'?frag=1'" in js and "root.dataset.refClasses" in js and "root.dataset.refRaces" in js, "окно берёт запись из справочника по адресу со страницы")
ok("ArrowLeft" in js and "ArrowRight" in js and "touchend" in js and "flip(" in js, "листать — стрелками, клавишами и смахиванием")
ok(".table-wrap" in js, "смахивание и стрелки не мешают прокручивать широкую таблицу уровней")
ok("[at(-1), at(1)].forEach(x => load(" in js, "соседние записи подгружаются заранее")
ok("gloss:scan" in js, "термины в записи — те же подсказки глоссария")
ok(re.search(r"view === 'table' \? \(state\.me && state\.me\.need \? 'pick' : 'deny'\)", pl) is not None and "onDeny" in pl,
   "пока записки на столе, «Выбрать» у всех одна: кто не выбирает заново, слышит то же, что от «Записка на столе»")
ok("'занято'" in js and "aria-disabled" in js, "занятое на столе выбрать нельзя: окно говорит почему")
ok("data-act=\"read\"" in pl and "Листать ${KIND[kind].many}" in pl and "Подробнее" in pl,
   "окно открывается из полосы выбора («Подробнее», «Листать классы») и из чаши")
ok("fetch(" not in pl.split("function openRead")[1].split("function choose")[0], "открытие окна ничего не отправляет на сервер")
print("ALL OK")
