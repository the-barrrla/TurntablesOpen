"""«Обновить из LSS» (turntables/lss_update.py): свежий файл → разница → меняется только отмеченное. Герои выдуманные."""
import html
import io
import json
import re
from common import *
import seed
from turntables import dnd_data as D
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам


def doc(*paras):
    return {"value": {"data": {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": p}]} for p in paras]}}}


def lss(name="Торин", level=4, race="Дварф", cls="Воин", stats=None, skills=(), text=None, coins=None, hp=None, speed=None):
    d = {"name": {"value": name}, "info": {"charClass": {"value": cls}, "level": {"value": level}, "race": {"value": race}},
         "stats": {a: {"score": v} for a, v in (stats or {}).items()}, "skills": {s: {"isProf": p} for s, p in skills},
         "vitality": {**({"hp-max": {"value": hp}} if hp else {}), **({"speed": {"value": speed}} if speed else {})},
         "coins": {c: {"value": v} for c, v in (coins or {}).items()}, "text": text or {}}
    return {"spells": {}, "data": json.dumps(d, ensure_ascii=False), "jsonType": "character", "version": "2"}


pl, pl2, gm = client("pl"), client("pl2"), seed.gm
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]


def sheet(cid):
    return json.loads(q("SELECT data FROM characters WHERE id = ?", (cid,))[0]["data"])


def item(cid, name, qty=1, kind="gear", **data):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, 1, ?, 0, ?)",
             (cid, name, kind, qty, json.dumps(data, ensure_ascii=False), A.now()))


def bag(cid):
    return {r["name"]: r["qty"] for r in q("SELECT name, qty FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (cid,))}


def look(c, cid, f):
    """(страница разницы, {ключ: отмечено?}, поля формы)"""
    raw = f if isinstance(f, bytes) else json.dumps(f, ensure_ascii=False).encode("utf-8")
    r = c.post(f"/character/{cid}/update-lss", data={"csrf_token": c.t, "file": (io.BytesIO(raw), "x.json")}, content_type="multipart/form-data")
    assert r.status_code == 200, r.status_code
    return parse(c, r.get_data(as_text=True))


def parse(c, page):
    keys = {html.unescape(k): "checked" in tail for k, tail in re.findall(r'name="take" value="([^"]*)"([^>]*)>', page)}
    form = {"csrf_token": c.t}
    for n in ("payload", "seen", "rk"):
        m = re.search(rf'name="{n}" value="([^"]*)"', page)
        form[n] = html.unescape(m.group(1)) if m else ""
    return page, keys, form


def take(c, cid, form, keys, **kw):
    return c.post(f"/character/{cid}/update-lss/apply", data={**form, "take": list(keys), **kw})


# ---------- доступ и файл ----------
ok(A.app.test_client().get(f"/character/{torin}/update-lss").status_code == 302, "без входа — на вход")
ok(pl2.get(f"/character/{torin}/update-lss").status_code == 403 and
   pl2.post(f"/character/{torin}/update-lss/apply", data={"csrf_token": pl2.t}).status_code == 403, "чужого героя не обновить")
ok("Обновить из LSS" in pl.get(f"/character/{torin}").get_data(as_text=True), "кнопка в листе у владельца")
ok("Обновить из LSS" not in pl2.get(f"/character/{torin}").get_data(as_text=True), "у чужого игрока кнопки нет")
r = pl.post(f"/character/{torin}/update-lss", data={"csrf_token": pl.t, "file": (io.BytesIO(b"nope"), "x.json")}, content_type="multipart/form-data")
ok('aria-invalid="true"' in r.get_data(as_text=True), "плохой файл — ошибка у поля")
r = pl.post(f"/character/{torin}/update-lss", data={"csrf_token": pl.t, "file": (io.BytesIO(json.dumps([lss("Другой"), lss()]).encode()), "x.json")},
            content_type="multipart/form-data").get_data(as_text=True)
ok(re.search(r'value="1"\s+checked', r), "несколько героев в файле — выбран тёзка")

# ---------- туда и обратно: своя же выгрузка разницы не даёт ----------
for c, cid, who in ((pl, torin, "воин"), (pl2, elara, "волшебница")):
    page, keys, _ = look(c, cid, c.get(f"/character/{cid}/export/lss").get_data())
    ok(not [k for k, on in keys.items() if on], f"выгрузка сайта, {who}: предлагать нечего ({keys})")

# ---------- разница ----------
item(torin, "Верёвка пеньковая, 50 футов", srd="rope-hempen")
item(torin, "Ломик", 1)
item(torin, "Трофейный клык", 2)
secret = item(torin, "Странное кольцо", 1, "magic", unid=True, true_name="Кольцо тайного имени")
st0 = sheet(torin)
now = {a["id"]: a["score"] for a in D.compute(st0)["abilities"]}
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(dict(st0, notes="Моя заметка на сайте"), ensure_ascii=False), torin))
F = lss(level=4, stats=dict(now, str=now["str"] + 2), skills=[("athletics", 1), ("perception", 1)], hp=41, coins={"gp": 77},
        text={"equipment": doc("Ломик × 3, Факел × 5, Резной посох деда"), "notes-1": doc("Заметка из файла"),
              "ideals": doc("Честь клана."), "prof": doc("Языки: Общий, Дварфийский, Эльфийский")})
page, keys, form = look(pl, torin, F)
on = {k for k, v in keys.items() if v}
ok({"level", "abil:str", "hp", "coins", "skill:athletics", "text:personality.ideals", "prof:language:elvish"} <= on, f"изменившееся отмечено ({sorted(on)})")
ok(not [k for k in keys if k.startswith("abil:") and k != "abil:str"], "совпавшие характеристики не показаны")
ok(any(k.startswith("qty:") for k in on) and sum(k.startswith("item:") for k in on) == 2, "количество и новые вещи отмечены")
gone = [k for k in keys if k.startswith("gone:")]
ok(gone and not set(gone) & on and "Трофейный клык" in page, "чего нет в файле — показано, но не отмечено")
ok(f"gone:{secret}" not in keys and "Кольцо тайного имени" not in page and "Странное кольцо" not in page, "неопознанное не показано и не выдано")
ok(keys.get("text:notes") is False, "текст, который затёр бы написанное на сайте, не отмечен")

# ---------- применение только отмеченного ----------
before = sheet(torin)
r = take(pl, torin, form, [])
ok(r.status_code == 400 and sheet(torin) == before, "ничего не отмечено — ничего не меняется")
r = take(pl, torin, dict(form, seen="old"), on)
ok(r.status_code == 409 and sheet(torin) == before, "героя изменили, пока выбирали, — сначала показать заново")
r = take(pl, torin, {k: v for k, v in form.items() if k != "csrf_token"}, on)
ok(r.status_code == 400 and sheet(torin) == before, "без CSRF — отказ")
r = take(pl, torin, form, {"abil:str", "level"})
if r.status_code == 200:          # «не по правилам» — игрок подтверждает
    r = take(pl, torin, parse(pl, r.get_data(as_text=True))[2], {"abil:str", "level"}, rules_ack="1")
ok(r.status_code == 302, "принято две строки")
d = sheet(torin)
calc = D.compute(d)
ok(calc["level"] == 4 and {a["id"]: a["score"] for a in calc["abilities"]} == dict(now, str=now["str"] + 2), "уровень и итог Силы — как в файле")
ok(d["abilities_base"] == before["abilities_base"], "база характеристик прежняя: прибавка легла в прибавки")
ok(d["notes"] == "Моя заметка на сайте" and not d["personality"].get("ideals") and bag(torin)["Ломик"] == 1, "неотмеченное осталось прежним")
ok(q("SELECT note FROM character_revisions WHERE character_id = ? ORDER BY id DESC", (torin,))[0]["note"] == "Обновлён из Long Story Short", "в истории — откуда правка")

page, keys, form = look(gm, torin, F)
ok("level" not in keys and "abil:str" not in keys, "принятое в разнице больше не показывается")
clyk = next(k for k in keys if k.startswith("gone:") and int(k[5:]) == q("SELECT id FROM items WHERE name = 'Трофейный клык'")[0]["id"])
r = take(gm, torin, form, {k for k, v in keys.items() if v} | {clyk})
ok(r.status_code == 302, "Мастер принимает остальное")
d, b = sheet(torin), bag(torin)
calc = D.compute(d)
ok(b["Ломик"] == 3 and b.get("Факел") == 5 and "Резной посох деда" in b and "Трофейный клык" not in b and b["Странное кольцо"] == 1, f"вещи ({b})")
ok(calc["hp"] == 41 and "Честь клана" in d["personality"]["ideals"] and d["notes"] == "Моя заметка на сайте", "хиты и тексты")
ok("language:elvish" in calc["proficiencies"]["owned"] and next(s for s in calc["skills"] if s["id"] == "athletics")["prof"], "язык и навык")
with A.app.app_context():
    ok(A.load_char_state(torin)["coins"]["gp"] == 77, "монеты")
_, keys, _ = look(gm, torin, F)
ok(not [k for k, v in keys.items() if v], f"повторная загрузка того же файла ничего нового не предлагает ({keys})")

# ---------- убрать навык и заклинание ----------
d = sheet(elara)
two = [s["id"] for s in D.SPELLS if s["level"] == 1 and "wizard" in s["classes"]][:2]
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(dict(d, spell_ids=two, proficiency_ids=["skill:stealth"], proficiency_version=1), ensure_ascii=False), elara))
F2 = lss("Элара", 3, "Эльф", "Волшебник", skills=[("perception", 1)],
         text={"spells-level-1": doc(D.SPELLS_BY_ID[two[0]]["name"])})
_, keys, form = look(gm, elara, F2)
ok(keys.get(f"spell:{two[1]}") is False and f"spell:{two[0]}" not in keys and keys.get("skill:stealth") is False, f"лишнее показано без отметки ({keys})")
take(gm, elara, form, {f"spell:{two[1]}", "skill:stealth"})
calc = D.compute(sheet(elara))
ok(sheet(elara)["spell_ids"] == [two[0]] and not next(s for s in calc["skills"] if s["id"] == "stealth")["prof"], "отмеченное убрано")

# ---------- «не по правилам»: сначала видит игрок, потом решает Мастер ----------
for mode in ("a", "b"):
    x("UPDATE campaigns SET rulings_mode = ? WHERE id = ?", (f"{mode}:{mode}:free", seed.cid))
    with A.app.app_context():
        real = A.rulings_mod.mode_from(q("SELECT rulings_mode FROM campaigns WHERE id = ?", (seed.cid,))[0]["rulings_mode"])
    ok({real["live"], real["idle"]} == {mode} and real["free"], f"режим очереди {mode} ({real})")
    before, coins = sheet(torin), 100 if mode == "a" else 200
    fast = lss(level=4, speed="55" if mode == "a" else "65", coins={"gp": coins})
    page, keys, form = look(pl, torin, fast)
    r = take(pl, torin, form, {"speed", "coins"})
    W = r.get_data(as_text=True)
    ok(r.status_code == 200 and "Не по правилам" in W and "Отправить Мастеру" in W and sheet(torin) == before, f"{mode}: игрок сначала видит сам, лист не тронут")
    n = len(q("SELECT id FROM rulings"))
    r = take(pl, torin, parse(pl, W)[2], {"speed", "coins"}, rules_ack="1")
    ok(r.status_code == 302 and len(q("SELECT id FROM rulings")) == n + 1, f"{mode}: вопрос ушёл Мастеру")
    ok((sheet(torin) == before) == (mode == "b"), f"{mode}: лист " + ("ждёт решения" if mode == "b" else "изменён сразу"))
    with A.app.app_context():
        ok(A.load_char_state(torin)["coins"]["gp"] == coins, f"{mode}: монеты — сразу")

# ---------- герой согласован и закрыт: из файла ничего не применяется само ----------
x("UPDATE campaigns SET rulings_mode = '' WHERE id = ?", (seed.cid,))
x("DELETE FROM rulings")
before, things = sheet(torin), q("SELECT name, qty FROM items WHERE owner_id = ?", (torin,))
page, keys, form = look(pl, torin, lss(level=7, coins={"gp": 9000}, text={"equipment": doc("Корона короля"), "ideals": doc("Власть.")}))
ok("level" not in keys, "уровень из файла закрытому герою не предлагается")
r = take(pl, torin, form, [k for k in keys if k.startswith("item:") or k in ("coins", "text:personality.ideals")], rules_ack="1")
kinds = {r_["kind"] for r_ in q("SELECT kind FROM rulings WHERE status = 'pending'")}
with A.app.app_context():
    ok(r.status_code == 302 and sheet(torin) == before and q("SELECT name, qty FROM items WHERE owner_id = ?", (torin,)) == things
       and A.load_char_state(torin)["coins"]["gp"] == 200 and kinds == {"edit", "item"}, f"лист, вещи и деньги из файла — просьба Мастеру ({kinds})")
seed.free_sheets()

# ---------- имя другое ----------
page, keys, _ = look(gm, elara, lss("Совсем другой", 3, "Эльф", "Волшебник"))
ok(keys.get("name") is False and "Имя в файле другое" in page, "другое имя — предупреждение, само не меняется")

print("ALL OK")
