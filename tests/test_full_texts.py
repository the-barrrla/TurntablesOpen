"""Полные тексты правил карандашом (turntables/full_texts.py): правка из одного листа видна в справочнике, у всех героев,
при создании героя и на печати; «Сбросить» возвращает справочный текст; правила сайт считает по-прежнему."""
import json
from common import *
import seed
from werkzeug.datastructures import MultiDict
from turntables import briefs, classes_data as CD, class_options as CO, dnd_data as D, full_texts as FT, inventory as I
from turntables import reference_texts as RT
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

gm, pl, pl2 = seed.gm, client("pl"), client("pl2")
AB = {"str": 14, "dex": 14, "con": 12, "int": 14, "wis": 10, "cha": 16}
gm.get("/")

# --- у каждой записи пересказов есть полный текст, и справочное значение равно ему ---
with A.app.app_context():
    bad = [k for k in briefs.registry() if not FT.fields(k) or FT.fields(k)[0]["default"] != FT.fields(k)[0]["value"]]
    ok(not bad, f"полный текст найден у всех {len(briefs.registry())} записей ({bad[:3]})")
    ok([f["id"] for f in FT.fields("p:fireball")] == ["summary", "time", "range", "components", "material", "duration", "full", "higher"] and FT.fields("n:" + next(iter(CD.INFUSIONS_BY_ID))), "у заклинаний и инфузий — свои поля")

bard = seed.char("Певец", seed.uid["pl"], {"class": "bard", "subclass": "eloquence", "race": "tiefling", "level": 5, "background": "entertainer",
                                           "feats": ["war_caster"], "abilities_base": AB, "spell_ids": ["healing-word"]})
bard2 = seed.char("Певица", seed.uid["pl2"], {"class": "bard", "subclass": "eloquence", "race": "tiefling", "level": 5, "background": "entertainer",
                                              "feats": ["war_caster"], "abilities_base": AB, "spell_ids": ["healing-word"]})
inf = next(iter(CD.INFUSIONS_BY_ID))
art = seed.char("Мастеровой", seed.uid["pl"], {"class": "artificer", "race": "human", "subrace": "standard", "level": 5, "abilities_base": AB, "infusions": [inf]})
bm = seed.char("Рубака", seed.uid["pl"], {"class": "fighter", "subclass": "battlemaster", "race": "human", "subrace": "standard", "level": 5,
                                          "abilities_base": AB, "choices": {"maneuver": ["riposte"]}})


def page(c, url):
    r = c.get(url)
    t = r.get_data(as_text=True)
    r.close()
    if "json" in r.content_type:
        t = json.dumps(json.loads(t), ensure_ascii=False)
    return t


def edit(key, status=200, c=gm, **fields):
    r = c.post("/brief", data=dict({"csrf_token": c.t, "key": key}, **fields))
    ok(r.status_code == status, f"правка «{key}»: ответ {r.status_code}")
    return r.get_json() if status == 200 else None


tief = next(r for r in D.RACES if r["id"] == "tiefling")
trait = next(t for t in tief["traits"] if t[0] == "Адское сопротивление")
tkey = briefs.key_trait(*trait[:2])
sheet, sheet2 = f"/character/{bard}", f"/character/{bard2}"
WHERE = {        # ключ → где текст обязан стать новым
    "c:bard:1:Вдохновение барда": (sheet, sheet2, "/ref/classes/bard"),
    "s:bard/eloquence:3:Златоуст": (sheet, sheet2, "/ref/classes/bard"),
    tkey: (sheet, sheet2, "/ref/races/tiefling", "/character/new"),
    "f:war_caster": (sheet, sheet2, "/ref/feats/war_caster", "/character/new"),
    "b:entertainer": (sheet, sheet2, "/ref/backgrounds/entertainer", "/character/new"),
    "o:maneuver/riposte": (f"/character/{bm}", "/character/new"),
    f"n:{inf}": (f"/character/{art}", f"/ref/options/infusion/{inf}"),
    "p:healing-word": (sheet, sheet2, "/ref/spells/healing-word", "/spell/healing-word", "/static/spells.json"),
}
with A.app.app_context():
    before = {k: FT.get(k) for k in WHERE}
for n, (key, urls) in enumerate(WHERE.items()):
    mark = f"Проверочный текст номер {n}-й."
    ok(edit(key, full=mark)["full"], f"{key}: полный текст принят")
    ok(edit(key, full=mark)["full"] is False, f"{key}: то же самое ещё раз — не правка")
    miss = [u for u in urls if mark not in page(gm, u)]
    ok(not miss, f"{key}: новый текст везде ({miss})")
    j = gm.get("/brief", query_string={"key": key}).get_json()
    f = next(x for x in j["fields"] if x["id"] == "full")
    ok(f["value"] == mark and f["default"] == before[key], f"{key}: в окне новый текст, «Сбросить» помнит справочный")
ok("Проверочный текст номер 0-й" in page(pl2, sheet2), "игрок видит правку у своего героя")
ok("Проверочный текст номер 7-й" in page(pl, "/static/spells.json"), "и при выборе заклинаний")

# --- пометка «Изменено Мастером» — везде, где правка ---
for url, n in ((f"/ref/spells/healing-word", 1), ("/ref/options/maneuver/riposte", 1)):
    t = page(pl, url)
    ok("Изменено Мастером</span>" in t and "описание" in t.split("Изменено Мастером</span>")[1][:80], f"{url}: пометка над записью, видна и игроку")
t = page(gm, "/ref/classes/bard")
ok(t.count('hb-mark-edit">изменено') == 4 and 'data-id="bard" aria-current="true"' in t, f"класс: в списке, у умения, у подкласса и его умения ({t.count('hb-mark-edit')})")
ok("hb:edit" in t and 'hb-mark-edit' in page(gm, "/ref/spells"), "в списке есть и фильтр «Изменено Мастером»")
ok(page(gm, sheet).count("brf-pen is-changed") == 6, f"в листе героя карандаши поправленных выделены ({page(gm, sheet).count('brf-pen is-changed')})")
ok("brf-pen" not in page(pl, sheet), "игроку карандашей нет")

# --- особенность расы: пересказ и галочки героя остаются при ней ---
with A.app.app_context():
    now = next(t for t in next(r for r in D.RACES if r["id"] == "tiefling")["traits"] if t[0] == "Адское сопротивление")
    ok(briefs.raw_key(*now[:2]) != tkey and briefs.key_trait(*now[:2]) == tkey, "у поправленной особенности прежний ключ")
edit(tkey, text="Огонь вполсилы.")
ok("Огонь вполсилы." in page(pl, f"/character/{bard}/print"), "краткий пересказ у поправленной особенности — на печати")
edit(tkey, full="Второй раз поправили.")
ok("Огонь вполсилы." in page(pl, f"/character/{bard}/print") and "Второй раз поправили." in page(pl, sheet), "вторая правка полного текста пересказ не сбивает")
ok("hb-tag-edit" in page(gm, "/ref/races/tiefling"), "в справочнике у расы пометка «Изменено Мастером»")

# --- правила считаются по справочному тексту ---
name, text, meta = (*next(f for f in CD.FEATURES["bard"] if f[1] == "Вдохновение барда"), None)[1:4]
ok(CD.activation(name, text, meta) == CD.activation(name, before["c:bard:1:Вдохновение барда"], meta) and CD.activation(name, text, meta) != CD.activation(name, "Просто текст.", meta),
   "«бонусное действие» осталось, хотя в новом тексте о нём ни слова")
ok(RT.original("Проверочный текст номер 0-й.") == before["c:bard:1:Вдохновение барда"], "справочный текст под рукой у правил")

# --- игроку нельзя; пустое и лишнее ---
edit("c:bard:1:Вдохновение барда", 403, pl, full="взлом")
edit("c:bard:1:Нет такого", 404, full="что-то")
ok(edit("p:healing-word", summary="Лечит словом.")["full"] and "Лечит словом." in page(gm, "/ref/spells/healing-word"), "краткая строка заклинания")

# --- время, дистанция, компоненты, длительность: данные, действуют и в игре ---
SP = D.SPELLS_BY_ID
W = "p:healing-word"
ok(edit(W, time="бонусное  действие")["full"] is False and SP["healing-word"]["time"] == "1 бонусное действие", "«бонусное действие» — то же, что в книге")
edit(W, time="реакция, когда падает союзник", range="30 футов", components="м, В", material="слеза феи", duration="концентрация, вплоть до 10 минут")
s = SP["healing-word"]
ok((s["time"], s["range"], s["components"], s["material"], s["duration"], s["concentration"]) ==
   ("1 реакция, когда падает союзник", "30 фт.", "В, М", "слеза феи", "Концентрация, вплоть до 10 минут", True), "записано как в книге, концентрация включилась")
t = page(gm, "/ref/spells/healing-word")
ok("слеза феи" in t and "время, дистанция, компоненты, материал, длительность, описание" in t and "концентрация</p>" in t, "в карточке и в пометке")
li = page(gm, "/ref/spells").split('data-id="healing-word"')[0].rsplit("data-f=", 1)[1]
ok(all(x in li for x in ("time:reaction", "rng:r30", "dur:hour", "cmp:m", "flag:conc", "hb:edit")), "фильтры справочника")
j = next(x for x in json.loads(page(pl, "/static/spells.json"))["spells"] if x["id"] == "healing-word")
ok(j["time"].startswith("1 реакция") and j["concentration"] is True and j["material"] == "слеза феи", "при создании героя")
ok("1 реакция, когда падает союзник" in page(pl, sheet) and RT.original("30 фт.") == "30 фт.", "в листе героя; за справочный текст правил дистанция не считается")
for url, d in (("session/live", {"action": "start", "number": "1"}), ("players-act", {}), ("combat", {"action": "start", "pc": [bard]})):
    gm.post(f"/campaign/{seed.cid}/{url}", data=dict(d, csrf_token=gm.t))
turn = lambda: {k: [s["name"] for s in v] for k, v in pl.get(f"/campaign/{seed.cid}/turn/panel?actor=pc:{bard}").get_json()["groups"].items()}    # noqa: E731
ok("Лечащее слово" in turn()["reaction"] and "Лечащее слово" not in turn()["bonus"], "«Мой ход»: заклинание среди реакций")
sp = next(x for x in json.JSONDecoder().raw_decode(gm.get(f"/campaign/{seed.cid}/action?actor=pc:{bard}").get_data(as_text=True).split("SP = ")[1])[0] if x["id"] == "healing-word")
ok(sp["conc"] is True and sp["rounds"] == 100 and sp["time"].startswith("1 реакция"), "окно «Действие»: концентрация на 10 минут, реакцией")
edit(W, components="В, С")
f = {x["id"]: x for x in gm.get("/brief", query_string={"key": W}).get_json()["fields"]}
ok(SP["healing-word"]["material"] == "" and f["components"]["type"] == "comps" and "1 действие" in f["time"]["hints"], "без «М» материала нет")
edit("p:fireball", components="—")
f = {x["id"]: x for x in gm.get("/brief", query_string={"key": "p:fireball"}).get_json()["fields"]}
ok(SP["fireball"]["material"] == "" and f["material"]["default"] and SP["fireball"]["components"] == "—", "совсем без компонентов; книжный материал окно помнит")
edit("p:fireball", components="")
ok(SP["fireball"]["material"] == f["material"]["default"] and SP["fireball"]["components"] == "В, С, М", "вернули компоненты — вернулся и материал")
edit(W, time="", range="", components="", material="", duration="")
ok((s["time"], s["range"], s["components"], s["material"], s["duration"], s["concentration"]) ==
   ("1 бонусное действие", "60 фт.", "В", "", "Мгновенная", False), "«Сбросить» — всё как в книге")
ok("Лечащее слово" in turn()["bonus"] and "Лечащее слово" not in turn()["reaction"], "и в «Мой ход» — снова бонусное действие")

# --- «Сбросить»: пустой текст возвращает справочный, следов не остаётся ---
for key in WHERE:
    edit(key, full="", **({"summary": ""} if key.startswith("p:") else {}))
    with A.app.app_context():
        ok(FT.get(key) == before[key], f"{key}: снова справочный текст")
edit(tkey, text="")
for url, key in (("/ref/races/tiefling", tkey), ("/ref/feats/war_caster", "f:war_caster"), ("/ref/backgrounds/entertainer", "b:entertainer")):
    ok("hb-tag-edit" not in page(pl, url) and "hb-mark-edit" not in page(pl, url), f"{url}: без правок пометки нет")
    edit(key, text="Коротко и ясно.")
    t = page(pl, url)
    ok("Изменено Мастером</span> <span class=\"hb-note\">кратко" in t and t.count("hb-mark-edit") >= 1, f"{url}: поправлен только пересказ — пометка и над записью, и в списке")
    edit(key, text="")
ok(not q("SELECT 1 FROM text_edits WHERE text != ''") and not q("SELECT 1 FROM ref_edits WHERE data != '{}'"), "после сброса правок в базе нет")
ok("hb-mark-edit" not in page(gm, "/ref/classes/bard") and "brf-pen is-changed" not in page(gm, sheet), "и пометок не осталось")
ok("Проверочный текст" not in page(gm, "/ref/classes/bard") and "Проверочный текст" not in page(gm, "/character/new"), "и на страницах тоже")

# --- своё заклинание Мастера правится в нём самом ---
sid = x("INSERT INTO own_spells (data, status, created_at, updated_at) VALUES (?, 'ready', ?, ?)",
        (json.dumps({"name": "Песнь прилива", "level": 1, "school": "Воплощение", "desc": "Вода поёт.", "time": "1 действие", "range": "30 футов",
                     "components": "В", "duration": "Мгновенная", "classes": ["bard"]}, ensure_ascii=False), A.now(), A.now()))
ok("Вода поёт." in page(gm, f"/ref/spells/own-{sid}"), "своё заклинание в справочнике")
edit(f"p:own-{sid}", full="Вода поёт громче.")
edit(f"p:own-{sid}", components="С", duration="Концентрация, вплоть до 1 минуты", time="1 минута")
t = page(gm, f"/ref/spells/own-{sid}")
own = D.SPELLS_BY_ID[f"own-{sid}"]
ok((own["components"], own["concentration"], own["time"]) == ("С", True, "1 минута") and "Изменено Мастером" not in t, "у своего — тоже, без пометки")
ok("Вода поёт громче." in page(gm, f"/ref/spells/own-{sid}") and "громче" in q("SELECT data FROM own_spells WHERE id = ?", (sid,))[0]["data"], "поправлено в нём самом")

# --- вещь: справочник, все герои, добыча; своё название и своя заметка не меняются ---
def give(cid, what, **kw):
    nm, kind, qty, w, data = I.clean_item(MultiDict(dict(I.catalog_form(what), **kw)))
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, 1, ?)",
             (cid, nm, kind, qty, w, json.dumps(data, ensure_ascii=False), A.now()))


a, b, own = give(bard, "Факел"), give(bard2, "Факел"), give(bard2, "Факел", name="Факел деда", notes="Дедов.")
row = lambda i: (lambda r: (r["name"], json.loads(r["data"])["notes"]))(q("SELECT name, data FROM items WHERE id = ?", (i,))[0])       # noqa: E731
torch = I.GEAR["torch"]["desc"]
r = gm.post(f"/character/{bard}/print/edit", data={"csrf_token": gm.t, "what": f"item:{a}", "name": "Смоляной факел", "desc": "Коптит и светит."})
ok(r.get_json()["ok"] and row(a) == ("Смоляной факел", "Коптит и светит.") and row(b) == row(a), f"вещь поправлена у всех ({row(b)})")
ok(row(own) == ("Факел деда", "Дедов."), "своё название и своя заметка другого героя целы")
ok(I.GEAR["torch"]["name"] == "Смоляной факел" and "Коптит и светит." in page(gm, "/ref/gear/torch"), "и в справочнике")
r = gm.post(f"/character/{bard}/print/edit", data={"csrf_token": gm.t, "what": f"item:{a}", "name": "Кинжал"})
ok(r.status_code == 400 and r.get_json()["error"] and row(a)[0] == "Смоляной факел", "занятое название — понятный отказ, ничего не изменилось")
gm.post(f"/character/{bard}/print/edit", data={"csrf_token": gm.t, "what": f"item:{a}", "desc": " "})
ok(row(a) == ("Смоляной факел", torch) == row(b) and I.GEAR["torch"]["desc"] == torch, "стёртое описание — снова справочное, а не пустое у всех")
gm.post("/ref/gear/torch/reset", data={"csrf_token": gm.t})
ok(row(a) == ("Факел", torch) == row(b), "«Сбросить» в справочнике возвращает и вещи героев")
form = dict(I.catalog_form("Факел"), name="Головня", notes="Тлеет.", qty="2", csrf_token=gm.t, action="save")
gm.post(f"/item/{a}", data=form)
ok(row(a) == ("Головня", "Тлеет.") and row(b) == ("Факел", torch), "лист героя без отметки «у всех» — только этот герой")
gm.post(f"/item/{b}", data=dict(form, name="Факел", notes="", for_all="1"))
ok(I.GEAR["torch"]["desc"] == torch and row(b) == ("Факел", ""), "стёртая заметка в листе героя справочник не очищает")
gm.post(f"/item/{b}", data=dict(form, name="Факел", notes=torch))
gm.post(f"/item/{b}", data=dict(form, for_all="1"))
ok(I.GEAR["torch"]["name"] == "Головня" and row(own)[0] == "Факел деда", "с отметкой — и справочник")
pl2.post(f"/item/{b}", data=dict(form, name="Лучина", for_all="1", csrf_token=pl2.t))
ok(I.GEAR["torch"]["name"] == "Головня" and row(b)[0] == "Лучина", "игрок меняет только своё, даже если подставит отметку")
gm.post("/ref/gear/torch/reset", data={"csrf_token": gm.t})
print("ALL OK")
