"""Черновик своего заклинания Мастера и чужое предложение «ждёт Мастера» не читаются по номеру (LK-06). Раньше их закрывали
только страница заклинания и карточка справочника, а печать записи и текст под «?» в окне «Действие» отдавали целиком.
Проверяются все места, где игрок сам подставляет номер: печать, «?», закладка, «Сообщить об ошибке», область на поле,
«Подготовка» заклинания в бою и лист героя, сохранённый с чужим номером. Готовое заклинание и своё предложение видны как раньше."""
import html
import re
from vtt_util import *
import seed  # noqa: F401
from turntables import homebrew as HB

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # игрок pl
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # игрок pl2, волшебница
FORM = {"level": "2", "school": "Воплощение", "time": "1 действие", "range": "60 фт.", "duration": "Мгновенная", "v": "1", "s": "1",
        "save": "dex", "half": "1", "dmg": "6к6", "dt": "fire", "shape": "sphere", "ft": "20", "access": "classes", "classes": ["wizard"]}
SECRET = ("Удар Бездны", "ТАЙНЫЙТЕКСТ", "Искра Торина", "ЗАДУМКАТОРИНА")


def text(r):
    """Ответ текстом, в котором русские слова можно искать: JSON раскодирован, сущности HTML развёрнуты."""
    raw = json.dumps(r.get_json(), ensure_ascii=False) if r.is_json else html.unescape(r.get_data(as_text=True))
    r.close()
    return re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), raw)


def see(c, url, **kw):
    r = c.get(url, **kw)
    t = text(r)
    return r.status_code, [m for m in SECRET if m in t]


r = gm.post("/spells/my/new", data=dict(FORM, csrf_token=gm.t, name="Удар Бездны", desc="ТАЙНЫЙТЕКСТ: этим бьёт финальный босс.", status="draft",
                                          duration="Концентрация, вплоть до 1 минуты", concentration="1"))
ok(r.status_code == 302, "Мастер сохранил черновик")
r = pl.post("/spells/offer/new", data=dict(FORM, csrf_token=pl.t, name="Искра Торина", desc="ЗАДУМКАТОРИНА: искра для своего героя."))
ok(r.status_code == 302, "игрок предложил своё заклинание")
r = gm.post("/spells/my/new", data=dict(FORM, csrf_token=gm.t, name="Ледяной шар", desc="Шар холода взрывается в точке.", status="ready", dt="cold"))
own = {json.loads(w["data"])["name"]: (f"own-{w['id']}", w["status"]) for w in q("SELECT * FROM own_spells ORDER BY id")}
ok({k: v[1] for k, v in own.items()} == {"Удар Бездны": "draft", "Искра Торина": "draft", "Ледяной шар": "ready"}, f"черновик, предложение и готовое: {own}")
DRAFT, OFFER, READY = own["Удар Бездны"][0], own["Искра Торина"][0], own["Ледяной шар"][0]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
ABOUT = f"/campaign/{cid}/action/about?actor=pc:{elara}&kind=spell&id="

# ---------- карточка, печать и «?» ----------
for sid, what in ((DRAFT, "черновик Мастера"), (OFFER, "чужое предложение")):
    for url in (f"/spell/{sid}", f"/ref/spells/{sid}", f"/ref/spells/{sid}?frag=1", f"/ref/spells/{sid}/print", ABOUT + sid):
        got = see(pl2, url, headers=FETCH if "about" in url else {})
        ok(got == (404, []), f"{what}: игроку {url.replace(str(cid), 'N')} закрыт: {got}")
for url in (f"/ref/spells/{READY}/print", ABOUT + READY):
    r = pl2.get(url, headers=FETCH if "about" in url else {})
    ok(r.status_code == 200 and "Ледяной шар" in text(r), f"готовое заклинание игрок читает как раньше: {url.replace(str(cid), 'N')}")
for url in (f"/ref/spells/{DRAFT}/print", ABOUT + DRAFT, f"/ref/spells/{OFFER}/print"):
    got = see(gm, url, headers=FETCH if "about" in url else {})
    ok(got[0] == 200 and got[1], f"Мастер читает и черновик, и предложение: {url.replace(str(cid), 'N')}")

# ---------- закладка и «Сообщить Мастеру об ошибке» ----------
r = pl2.post("/ref/mark", data={"csrf_token": pl2.t, "sec": "spells", "rid": DRAFT, "star": "1"})
ok(r.status_code == 404, f"закладку на черновик игрок не поставит: {r.status_code}")
ok(see(pl2, "/ref/marks")[1] == [], "и в «Моих закладках» его нет")
r = pl2.post("/ref/report", data={"csrf_token": pl2.t, "sec": "spells", "rid": DRAFT, "text": "что это?"}, headers=FETCH)
ok(r.status_code == 404, f"«Сообщить об ошибке» про черновик не уходит: {r.status_code}")
r = pl2.post("/ref/mark", data={"csrf_token": pl2.t, "sec": "spells", "rid": READY, "star": "1"})
ok(r.status_code == 200 and "Ледяной шар" in text(pl2.get("/ref/marks")), "закладка на готовое ставится")
x("UPDATE own_spells SET status = 'draft' WHERE id = ?", (int(READY[4:]),))          # Мастер вернул готовое в черновики
ok("Ледяной шар" not in text(pl2.get("/ref/marks")), "заклинание, которое Мастер вернул в черновики, из закладок игрока пропало")
x("UPDATE own_spells SET status = 'ready' WHERE id = ?", (int(READY[4:]),))
ok("Ледяной шар" in text(pl2.get("/ref/marks")), "снова готово — закладка на месте")

# ---------- область заклинания на поле ----------
mid = new_field(gm, cid, "Зал", w=1400, h=980, name="Зал 20x14.png", publish=True)
add(gm, mid, [["pc", torin], ["pc", elara]], x=175, y=455)
r = P(pl2, f"/map/{mid}/aoe", action="add", t="sphere", x="700", y="420", size="20", sp=DRAFT)
ok(not [m for m in SECRET if m in text(r)] and not [m for m in SECRET if m in text(pl.get(f"/map/{mid}/state", headers=FETCH))],
   "область по номеру черновика его названия игрокам не выдаёт")
r = P(pl2, f"/map/{mid}/aoe", action="add", t="sphere", x="700", y="420", size="20", sp=READY)
ok("Ледяной шар" in text(r), "область готового заклинания подписана его названием")
r = P(gm, f"/map/{mid}/aoe", action="add", t="sphere", x="420", y="420", size="20", sp=DRAFT, actor="")
ok("Удар Бездны" in text(r), "Мастер ставит область своего черновика")

# ---------- «Подготовка» в бою: только заклинание самого героя ----------
r = pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "common", "common": "ready", "econ": "action",
                                              "ready_spell": DRAFT, "ready_when": "враг подойдёт"})
log = " | ".join(e["text"] for e in q("SELECT text FROM log_entries WHERE campaign_id = ? ORDER BY id", (cid,)))
ok("Удар Бездны" not in log, f"«Подготовка» с чужим номером названия черновика в лог не пишет: {r.status_code}")
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (elara,))[0]["data"]) if q("SELECT 1 FROM character_state WHERE character_id = ?", (elara,)) else {}
ok("Удар Бездны" not in json.dumps(st, ensure_ascii=False), "и концентрации на нём у героя нет")

# ---------- «Заклинание» в окне «Действие» с чужим номером ----------
r = pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "spell", "econ": "action", "effect": "none",
                                              "src_sel": f"src-spell={DRAFT}", "desc": "Пробую чужое"})
log = " | ".join(e["text"] for e in q("SELECT text FROM log_entries WHERE campaign_id = ? ORDER BY id", (cid,)))
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (elara,))[0]["data"]) if q("SELECT 1 FROM character_state WHERE character_id = ?", (elara,)) else {}
casts = " | ".join(w["data"] for w in q("SELECT data FROM spell_casts WHERE campaign_id = ?", (cid,))) if q("SELECT name FROM sqlite_master WHERE name = 'spell_casts'") else ""
ok("Удар Бездны" not in log and "Удар Бездны" not in json.dumps(st, ensure_ascii=False) and "Удар Бездны" not in re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), casts),
   f"заклинание с чужим номером названия черновика нигде не оставляет: {r.status_code}")

# ---------- лист героя, сохранённый с чужим номером ----------
def hero():
    return json.loads(q("SELECT data FROM characters WHERE id = ?", (elara,))[0]["data"])


def save(**more):
    form = {"csrf_token": pl2.t, "name": "Элара", "campaign_id": str(cid), "rules_ack": "1", "data": json.dumps(dict(hero(), **more), ensure_ascii=False)}
    return pl2.post(f"/character/{elara}/edit", data=form)


PAGES = (f"/character/{elara}", f"/character/{elara}/spell-cards", f"/character/{elara}/prepare", f"/campaign/{cid}/action?actor=pc:{elara}")
forged = {"spell_ids": list(hero().get("spell_ids") or []) + [DRAFT, OFFER, READY], "prepared_ids": [DRAFT]}
# согласованный герой: правка уходит Мастеру «На решение» — и в ней тоже нет чужих номеров
r = save(**forged)
asked = q("SELECT * FROM rulings WHERE character_id = ? AND kind = 'edit' ORDER BY id DESC", (elara,))
ok(r.status_code == 302 and asked and DRAFT not in asked[0]["after"] and OFFER not in asked[0]["after"] and READY in asked[0]["after"],
   f"согласованный герой: в правке «На решение» черновика и чужого предложения нет, готовое есть: {asked and asked[0]['after']}")
for url in PAGES:
    ok(see(pl2, url)[1] == [], f"на страницах героя тайного нет: {url.replace(str(cid), 'N')}")
r = pl2.post(f"/character/{elara}/rules-check", data={"csrf_token": pl2.t, "campaign_id": str(cid), "data": json.dumps(dict(hero(), **forged), ensure_ascii=False)})
ok(r.status_code == 200 and not [m for m in SECRET if m in text(r)], "проверка листа перед сохранением названий не выдаёт")
# черновик героя (ещё не согласован): лист сохраняется сразу
x("UPDATE rulings SET status = 'withdrawn' WHERE character_id = ?", (elara,))
x("UPDATE characters SET approval = 'draft' WHERE id = ?", (elara,))
r = save(**forged)
after = hero()
ok(r.status_code == 302 and DRAFT not in after.get("spell_ids", []) and OFFER not in after.get("spell_ids", []) and DRAFT not in after.get("prepared_ids", []),
   f"игрок, сохраняя лист, черновик и чужое предложение себе не впишет: {after.get('spell_ids')} {after.get('prepared_ids')}")
ok(READY in after.get("spell_ids", []), "готовое заклинание вписывается как раньше")
for url in PAGES:
    ok(see(pl2, url)[1] == [], f"и после сохранения тайного на страницах героя нет: {url.replace(str(cid), 'N')}")
# заклинание у героя уже было, а Мастер вернул его в черновики: при сохранении листа оно не теряется
x("UPDATE own_spells SET status = 'draft' WHERE id = ?", (int(READY[4:]),))
save()
ok(READY in hero().get("spell_ids", []), "заклинание, которое у героя уже было, при сохранении листа остаётся, даже если Мастер вернул его в черновики")
x("UPDATE own_spells SET status = 'ready' WHERE id = ?", (int(READY[4:]),))
x("UPDATE characters SET approval = 'approved' WHERE id = ?", (elara,))

# ---------- файл LSS: номер в квадратных скобках черновик не подставит ----------
from turntables import lss_import as LI  # noqa: E402

gm.get("/spells/my")          # список заклинаний сервера сверяется с базой на каждом запросе
ok(LI.find_spell(f"Что-то своё [{DRAFT}]") is None and LI.find_spell(f"Чужая задумка [{OFFER}]") is None,
   "файл LSS с номером черновика в скобках заклинание герою не подставит")
ok((LI.find_spell(f"Ледяной шар [{READY}]") or {}).get("id") == READY, "готовое своё заклинание файл по номеру находит")

# ---------- предложения в справочник «ждёт Мастера»: печать — как карточка ----------
with A.app.test_request_context():
    db = A.get_db()
    made = {}
    for kind, raw in (("feat", {"name": "Черта Торина", "text": "ТАЙНАЯЧЕРТА: задумка героя."}), ("race", {"name": "Народ Торина", "text": "ТАЙНАЯРАСА."}),
                      ("background", {"name": "Прошлое Торина", "text": "ТАЙНОЕПРОШЛОЕ."}), ("language", {"name": "Язык Торина"})):
        made[kind] = HB.add_new(db, kind, raw, seed.uid["pl"], "offer", "Из файла LSS героя «Торин»")[0]          # так делает загрузка героя из LSS
    db.commit()
SEC = {"feat": "feats", "race": "races", "background": "backgrounds", "language": "languages"}
for kind, rid in made.items():
    name = {"feat": "Черта Торина", "race": "Народ Торина", "background": "Прошлое Торина", "language": "Язык Торина"}[kind]
    for url in (f"/ref/{SEC[kind]}/{rid}", f"/ref/{SEC[kind]}/{rid}/print"):
        r = pl2.get(url)
        ok(r.status_code == 404 and name not in text(r), f"чужое предложение ({kind}) другому игроку закрыто: {url} {r.status_code}")
        r = pl.get(url)
        ok(r.status_code == 200 and name in text(r), f"автор своё предложение видит: {url}")
        r = gm.get(url)
        ok(r.status_code == 200 and name in text(r), f"Мастер видит: {url}")
print("ALL OK")
