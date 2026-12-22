"""Загрузка из LSS: «Новое для сайта». Незнакомые раса, язык,
инструмент, вещь и предыстория из файла — в справочник своей записью, «то же, что…» (сайт запомнит название)
или только у героя. Своё игрока «ждёт Мастера»: видят только Мастер и этот игрок, решение — в карточке героя. Образцы — выдуманные герои в формате «Скачать .json» LSS."""
import html
import json
import re
from common import *  # noqa: F401,F403
import seed
from turntables import dnd_data as D
from turntables import homebrew as HB
from turntables import inventory as I
from turntables import lss_import as L
from turntables import proficiencies as P

gm, pl = seed.gm, client("pl")


def doc(*paras):
    return {"value": {"data": {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": p}]} for p in paras]}}}


def hero(name, info, text, weapons=(), speed=None):
    d = {"name": {"value": name}, "info": {k: {"value": v} for k, v in info.items()},
         "stats": {a: {"score": 12} for a in ("str", "dex", "con", "int", "wis", "cha")}, "skills": {},
         "vitality": {"speed": {"value": speed}} if speed else {},
         "weaponsList": [{"name": {"value": w}, "mod": {"value": "+0"}, "dmg": {"value": dmg}} for w, dmg in weapons],
         "text": text}
    return json.dumps({"tags": [], "data": json.dumps(d, ensure_ascii=False), "jsonType": "character", "version": "2"},
                      ensure_ascii=False)


def preview(c, payload):
    r = c.post("/character/import-lss", data={"csrf_token": c.t, "payload": payload})
    return r, r.get_data(as_text=True)


def fields(page):
    """Поля формы создания со страницы предпросмотра: решения по «Новому для сайта» и скрытые поля формы."""
    out = {}
    for m in re.finditer(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', page):
        out[html.unescape(m.group(1))] = html.unescape(m.group(2))
    for m in re.finditer(r'<input id="(u\d+-to)" name="u\d+-to" form="lss-create" value="([^"]*)"', page):
        out[m.group(1)] = html.unescape(m.group(2))
    return out


def create(c, page, **over):
    f = fields(page)
    f.update(over)
    f["csrf_token"] = c.t
    f["campaign_id"] = str(seed.cid)
    return c.post("/character/import-lss/create", data=f)


def row_of(page, kind, name):
    """Номер строки «Нового для сайта» по виду и названию."""
    for m in re.finditer(r'name="u(\d+)-k" value="([^"]+)"', page):
        if html.unescape(m.group(2)) == f"{kind}:{HB.key_of(name)}":
            return m.group(1)
    raise AssertionError(f"нет строки {kind} {name}")


KOBOLD = hero("Хрум", {"charClass": "Плут", "level": 2, "race": "Кобольд", "background": "Чужеземец"},
              {"prof": doc("Языки: Общий, Кобольдский", "Инструменты: музыкальные ложки"),
               "equipment": doc("Кинжал, ложка, расчёска")},
              weapons=[("Кистень-змея", "1к6 колющий")], speed="25 фт.")

# ---------------------------------------------------------------- разбор файла: что незнакомо
with A.app.app_context():
    HB.sync(A.get_db())
res = L.build(L.read_file(KOBOLD)[0], A.clean_character_data)
rep = res["report"]
unk = {(u["kind"], u["name"]) for u in rep["unknown"]}
ok({("race", "Кобольд"), ("language", "Кобольдский"), ("tool", "Музыкальные ложки"), ("item", "Ложка"),
    ("item", "Расчёска"), ("item", "Кистень-змея")} <= unk, f"незнакомое — списком «Нового для сайта» ({unk})")
ok(not any(cat in ("Раса", "Вещь") or "Кобольдский" in t for cat, t in rep["missing"]),
   f"незнакомое не дублируется в «Не нашлось» ({rep['missing']})")
race_u = next(u for u in rep["unknown"] if u["kind"] == "race")
ok(race_u["rec"]["speed"] == 25 and race_u["rec"]["grants"] == {"fixed": [], "choices": []},
   "своя раса из файла: скорость из LSS, языки не угадываются — они у героя")
weap = next(u for u in rep["unknown"] if u["name"] == "Кистень-змея")
ok(weap["rec"]["section"] == "weapons" and weap["rec"]["damage"] == "1к6", f"оружие из LSS — своё оружие с уроном ({weap['rec']})")
ok(not res["data"].get("race"), "до решения Мастера раса не выбрана")

# ---------------------------------------------------------------- предпросмотр у Мастера
r, V = preview(gm, KOBOLD)
ok(r.status_code == 200 and "Новое для сайта: 6" in V and 'data-unk-val="add"' in V and 'id="lss-alias"' in V,
   "предпросмотр: карточка «Новое для сайта» с выбором")
ok(V.count('aria-pressed="true">В справочник') == 6, "по умолчанию — «В справочник»")
ok('form="lss-create"' in V and 'id="lss-create"' in V, "выбор уходит с формой создания")
ok("Выбрать в листе" in V and "Только у героя" in V, "можно не добавлять: раса — в листе, остальное — у героя")
lists = json.loads(html.unescape(re.search(r'<script type="application/json" id="lss-alias">(.*?)</script>', V, re.S).group(1)))
ok({"race", "language", "tool", "item", "background"} <= set(lists) and any(x["v"] == "Тифлинг" for x in lists["race"]),
   "подсказки «То же, что…» по видам")

# ---------------------------------------------------------------- создание: всё в справочник
r = create(gm, V)
ok(r.status_code == 302 and "/character/" in r.headers["Location"], f"герой создан ({r.status_code})")
hid = int(re.search(r"/character/(\d+)", r.headers["Location"]).group(1))
flash_page = gm.get(r.headers["Location"]).get_data(as_text=True)
ok("В справочник добавлено" in flash_page and "раса «Кобольд»" in flash_page, "сообщение: что добавлено в справочник")
rows = {(x["kind"], json.loads(x["data"]).get("name")): x for x in q("SELECT * FROM ref_edits WHERE own = 1")}
ok(("race", "Кобольд") in rows and ("language", "Кобольдский") in rows and ("item", "Музыкальные ложки") in rows
   and ("item", "Ложка") in rows and ("item", "Кистень-змея") in rows, f"свои записи созданы ({list(rows)})")
ok(all(x["status"] == "ready" and "Хрум" in x["note"] for x in rows.values()), "у Мастера — сразу в справочнике, с пометкой, откуда")
race_id = rows[("race", "Кобольд")]["rid"]
lang_id = rows[("language", "Кобольдский")]["rid"]
tool_id = rows[("item", "Музыкальные ложки")]["rid"]
tool_rec = json.loads(rows[("item", "Музыкальные ложки")]["data"])
ok(tool_rec.get("kind") == "tool" and tool_rec.get("tool_group") == "music",
   f"инструмент — вещь вида «Инструменты», музыкальный по названию ({tool_rec})")
ok(P.index()[f"tool:{tool_id}"]["group"] == "Музыкальные" and any(f"tool:{tool_id}" in c["pool"] for c in P.rules()["class:bard"]["choices"]),
   "свой музыкальный инструмент — в выборе барда")
data = json.loads(q("SELECT data FROM characters WHERE id = ?", (hid,))[0]["data"])
ok(data["race"] == race_id, "герой — своей расы")
ok(f"language:{lang_id}" in data.get("proficiency_ids", []), f"язык — владение героя, не текст ({data.get('proficiency_ids')})")
ok(f"tool:{tool_id}" in json.dumps(data.get("proficiency_choices")),
   f"музыкальные ложки закрыли выбор «музыкальный инструмент» Чужеземца ({data.get('proficiency_choices')})")
ok("Кобольдский" not in (data.get("languages") or "") and "ложки" not in (data.get("proficiencies") or ""),
   "текстом ничего не осталось")
items = {i["name"]: json.loads(i["data"]) for i in q("SELECT * FROM items WHERE owner_kind='pc' AND owner_id = ?", (hid,))}
ok(items.get("Ложка", {}).get("srd") == rows[("item", "Ложка")]["rid"] and items.get("Кинжал", {}).get("srd") == "dagger",
   f"вещи — из справочника, в том числе свои ({ {k: v.get('srd') for k, v in items.items()} })")
ok(items.get("Кистень-змея", {}).get("damage") == "1к6", "своё оружие у героя с уроном")
ok(gm.get(f"/character/{hid}").status_code == 200, "лист героя открывается")
R = gm.get(f"/ref/races/{race_id}").get_data(as_text=True)
ok("Кобольд" in R and "Из файла LSS героя «Хрум»" in R, "своя раса — в справочнике, у Мастера видно, откуда")
ok("Кобольдский" in gm.get("/ref/languages").get_data(as_text=True), "свой язык — в разделе «Языки»")

# повторная загрузка того же файла: всё уже знакомо
r, V2 = preview(gm, KOBOLD)
ok("Новое для сайта" not in V2 and "Кобольд" in V2, "второй раз тот же файл — всё нашлось само")
ok(L.match_race("Кобольд")[0]["id"] == race_id, "своя раса находится по названию")

# ---------------------------------------------------------------- «то же, что…» и ошибки
DRAKE = hero("Искра", {"charClass": "Воин", "level": 1, "race": "Фьёрнский тифлинг"},
             {"prof": doc("Языки: Общий, Древнедраконий"), "equipment": doc("Счастливая монетка")})
r, V = preview(gm, DRAKE)
ri, li, ii = row_of(V, "race", "Фьёрнский тифлинг"), row_of(V, "language", "Древнедраконий"), row_of(V, "item", "Счастливая монетка")
ok(re.search(rf'name="u{ri}" value="alias"', V) and re.search(rf'id="u{ri}-to"[^>]*value="Тифлинг"', V),
   "похожая раса — по умолчанию «то же, что» с подставленной")
r = create(gm, V, **{f"u{li}": "alias", f"u{li}-to": "Абракадабра"})
B = r.get_data(as_text=True)
ok(r.status_code == 400 and "На сайте нет «Абракадабра»" in B and 'aria-invalid="true"' in B, "неизвестное «то же, что» — ошибка у поля")
ok(re.search(rf'name="u{li}" value="alias"', B) and not q("SELECT 1 FROM characters WHERE name = 'Искра'"),
   "выбор сохраняется, герой не создан")
r = create(gm, V, **{f"u{li}": "alias", f"u{li}-to": "драконий", f"u{ii}": "keep"})
ok(r.status_code == 302, "«то же, что» без учёта регистра — герой создан")
hid2 = int(re.search(r"/character/(\d+)", r.headers["Location"]).group(1))
d2 = json.loads(q("SELECT data FROM characters WHERE id = ?", (hid2,))[0]["data"])
ok(d2["race"] == "tiefling", "раса — та, что указали")
ok("language:draconic" in d2.get("proficiency_ids", []) or "language:draconic" in json.dumps(d2.get("proficiency_choices")),
   f"язык из файла — справочный «Драконий» ({d2.get('proficiency_ids')})")
ok(q("SELECT rid FROM ref_aliases WHERE kind = 'language'")[0]["rid"] == "draconic", "сайт запомнил «то же, что»")
ok(L.parse_prof(["Языки: Древнедраконий"])[0][0][0]["id"] == "language:draconic", "в следующих файлах — найдётся само")
ok(L.match_race("Фьёрнский тифлинг") == (D.RACES_BY_ID["tiefling"], None, True), "похожая раса после «то же, что» — точно")
it2 = {i["name"]: json.loads(i["data"]) for i in q("SELECT * FROM items WHERE owner_kind='pc' AND owner_id = ?", (hid2,))}
ok("Счастливая монетка" in it2 and not it2["Счастливая монетка"].get("srd")
   and not any(json.loads(x["data"]).get("name") == "Счастливая монетка" for x in q("SELECT data FROM ref_edits")),
   "«Только у героя» — своя вещь героя, в справочник не попала")

# ---------------------------------------------------------------- игрок: своё «ждёт Мастера»
GNOLL = hero("Рык", {"charClass": "Варвар", "level": 1, "race": "Гнолл"}, {"prof": doc("Языки: Гнолльский")})
r, V = preview(pl, GNOLL)
ok("Новое для сайта: 2" in V and "Предложить Мастеру" in V and "видите только вы и он" in V,
   "у игрока — «Предложить Мастеру» с объяснением")
r = create(pl, V)
ok(r.status_code == 302, "герой игрока создан")
hid3 = int(re.search(r"/character/(\d+)", r.headers["Location"]).group(1))
gn = {json.loads(x["data"]).get("name"): x for x in q("SELECT * FROM ref_edits WHERE own = 1 AND status = 'offer'")}
ok({"Гнолл", "Гнолльский"} <= set(gn), f"своё игрока — «ждёт Мастера» ({list(gn)})")
ok(HB.mark("race", gn["Гнолл"]["rid"]) == "offer", "в справочнике — пометка «ждёт Мастера»")
ok(all(gn[n]["for_char"] == hid3 for n in ("Гнолл", "Гнолльский")), "предложения связаны с героем, из чьего файла они")
P1 = pl.get(r.headers["Location"]).get_data(as_text=True)
ok("Ждёт Мастера: " in P1 and "видите только вы и Мастер" in P1, "игрок знает, что это ждёт Мастера")
ok("Новое из файла ждёт Мастера: 2" in P1 and "/ref/offer/" not in P1, "в карточке героя игрок видит список, без кнопок решения")
race_id, lang_id = gn["Гнолл"]["rid"], gn["Гнолльский"]["rid"]
ok(any("Рык" in t["text"] and "ждёт вас" in t["text"] for t in q("SELECT text FROM toasts WHERE user_id = ?", (seed.uid["gm"],))),
   "Мастеру — уведомление")

# другой игрок: нет ни в справочнике, ни в выборах редактора, ни в «то же, что…»
pl2 = client("pl2")
ok(f"/ref/races/{race_id}" not in pl2.get("/ref/races").get_data(as_text=True), "другой игрок не видит расу в справочнике")
ok(pl2.get(f"/ref/races/{race_id}").status_code == 404 and pl2.get(f"/ref/languages/{lang_id}").status_code == 404,
   "и по прямому адресу")
ok('"name":"Гнолл"' not in pl2.get("/character/new").get_data(as_text=True), "в редакторе героя у другого игрока — нет")
ok('"name":"Гнолл"' in pl.get("/character/new").get_data(as_text=True), "у предложившего — есть")
ok(pl.get(f"/ref/races/{race_id}").status_code == 200, "предложивший видит запись")
r, V2 = preview(pl2, hero("Вой", {"charClass": "Варвар", "level": 1, "race": "Гнолл"}, {}))
ok("Новое для сайта" not in V2, "файл другого игрока с той же расой находит ту же запись, что ждёт Мастера")
hid5 = int(re.search(r"/character/(\d+)", create(pl2, V2).headers["Location"]).group(1))
ok(json.loads(q("SELECT data FROM characters WHERE id = ?", (hid5,))[0]["data"])["race"] == race_id, "у его героя — эта раса")
ok("Новое из файла ждёт Мастера: 1" in pl2.get(f"/character/{hid5}").get_data(as_text=True), "и в его карточке — «ждёт Мастера»")
G = gm.get("/ref/races").get_data(as_text=True)
ok(f"/ref/races/{race_id}" in G and "ждёт Мастера" in G, "Мастер видит её с пометкой «ждёт Мастера»")
H = gm.get(f"/character/{hid3}").get_data(as_text=True)
ok("Новое из файла игрока: 2" in H and H.count('value="accept"') == 2 and H.count('value="drop"') == 2,
   "Мастер в карточке героя решает о каждом")


def decide(kind, rid, act, back, to=""):
    return gm.post(f"/ref/offer/{kind}/{rid}", data={"csrf_token": gm.t, "back": back, "act": act, "to": to})


def ids_of(cid):
    d = json.loads(q("SELECT data FROM characters WHERE id = ?", (cid,))[0]["data"])
    return d, d.get("proficiency_ids", []) + [x for v in (d.get("proficiency_choices") or {}).values() for x in v]


r = decide("language", lang_id, "alias", hid3, "Абракадабра")
ok(r.status_code == 302 and q("SELECT 1 FROM ref_edits WHERE rid = ?", (lang_id,)), "неизвестное «то же, что» — ничего не меняет")
r = decide("race", race_id, "accept", hid3)
ok(r.status_code == 302 and q("SELECT status FROM ref_edits WHERE rid = ?", (race_id,))[0]["status"] == "ready",
   "«Принять» — в общий справочник")
ok(pl2.get(f"/ref/races/{race_id}").status_code == 200, "теперь запись видят все")
ok(f"language:{lang_id}" in ids_of(hid3)[1], "до решения у героя — язык из файла")
r = decide("language", lang_id, "alias", hid3, "гоблинский")
d3, ids3 = ids_of(hid3)
ok("language:goblin" in ids3 and f"language:{lang_id}" not in ids3, f"«то же, что» — у героя справочный язык ({ids3})")
ok(not q("SELECT 1 FROM ref_edits WHERE rid = ?", (lang_id,)), "предложение убрано из справочника")
ok(L.parse_prof(["Языки: Гнолльский"])[0][0][0]["id"] == "language:goblin", "сайт запомнил название")
ok(q("SELECT 1 FROM character_revisions WHERE character_id = ? AND note LIKE 'Решение Мастера:%'", (hid3,)), "у героя — версия с решением Мастера")
ok(any("Гоблинский" in t["text"] for t in q("SELECT text FROM toasts WHERE user_id = (SELECT id FROM users WHERE username = 'pl')")),
   "игроку — уведомление о решении")
ok('id="ref-offers"' not in gm.get(f"/character/{hid3}").get_data(as_text=True), "всё решено — блок пропал")

# «Убрать»: инструмент остаётся текстом, вещь — своей вещью героя
SHOR = hero("Шорох", {"charClass": "Плут", "level": 1, "race": "Гнолл"},
            {"prof": doc("Инструменты: костяная дудка"), "equipment": doc("Медный амулет")})
r, V = preview(pl, SHOR)
ti, ii = row_of(V, "tool", "Костяная дудка"), row_of(V, "item", "Медный амулет")
r = create(pl, V, **{f"u{ti}": "add", f"u{ii}": "add"})
hid4 = int(re.search(r"/character/(\d+)", r.headers["Location"]).group(1))
off = {json.loads(x["data"]).get("name"): x["rid"] for x in q("SELECT * FROM ref_edits WHERE status = 'offer' AND for_char = ?", (hid4,))}
ok({"Костяная дудка", "Медный амулет"} <= set(off), f"инструмент и вещь ждут Мастера ({list(off)})")
tid, iid = off["Костяная дудка"], off["Медный амулет"]
eq2 = pl2.get("/static/equipment.json").get_json()
eq1 = pl.get("/static/equipment.json").get_json()
ok(not any(x["id"] in (tid, iid) for x in eq2["gear"]) and {tid, iid} <= {x["id"] for x in eq1["gear"]},
   "в списке снаряжения — только у предложившего")
ok(f"tool:{tid}" in ids_of(hid4)[1], "у героя — инструмент из файла")
r = decide("item", tid, "drop", hid4)
d4, ids4 = ids_of(hid4)
ok(f"tool:{tid}" not in ids4 and "Костяная дудка" in (d4.get("proficiencies") or ""), "«Убрать» инструмент — у героя остался текстом")
r = decide("item", iid, "drop", hid4)
it4 = {i["name"]: json.loads(i["data"]) for i in q("SELECT * FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (hid4,))}
ok("Медный амулет" in it4 and not it4["Медный амулет"].get("srd"), "«Убрать» вещь — осталась у героя своей")
ok(not q("SELECT 1 FROM ref_edits WHERE for_char = ?", (hid4,)) and iid not in I.GEAR and tid not in I.GEAR, "из справочника убрано")
ok("Это уже решено" in gm.post(f"/ref/offer/item/{iid}", data={"csrf_token": gm.t, "back": hid4, "act": "accept"},
                               follow_redirects=True).get_data(as_text=True), "повторное решение — без ошибки")
ok(pl.post(f"/ref/offer/race/{race_id}", data={"csrf_token": pl.t, "act": "drop"}).status_code in (302, 403)
   and q("SELECT 1 FROM ref_edits WHERE rid = ?", (race_id,)), "игрок решать не может")

# ---------------------------------------------------------------- без полей решения (старая форма) — ничего не добавляется
OLD = hero("Старый", {"charClass": "Плут", "level": 1, "race": "Человек"}, {"equipment": doc("Медная пуговица")})
r, V = preview(gm, OLD)
f = {k: v for k, v in fields(V).items() if not k.startswith("u")}
r = gm.post("/character/import-lss/create", data=dict(f, csrf_token=gm.t, campaign_id=str(seed.cid)))
ok(r.status_code == 302 and not any(json.loads(x["data"]).get("name") == "Медная пуговица" for x in q("SELECT data FROM ref_edits")),
   "без решений в форме — как раньше: в справочник ничего")

# ---------------------------------------------------------------- удаление своего — забывает и «то же, что»
with A.app.app_context():
    db = A.get_db()
    HB.set_alias(db, "tool", "Ложечки", tool_id)
    HB.delete(db, "item", tool_id)
    db.commit()
    HB.sync(db)
ok(not q("SELECT 1 FROM ref_aliases WHERE rid = ?", (tool_id,)), "удалённая своя вещь не остаётся в «то же, что»")
ok(f"tool:{tool_id}" not in P.index() and tool_id not in I.GEAR, "и пропадает из справочника")

print("ALL OK")
