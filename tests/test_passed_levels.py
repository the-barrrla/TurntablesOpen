"""Старт не с 1 уровня: повышения характеристик и хиты за пройденные уровни (turntables/passed_levels.py, static/passed-levels.js)."""
import json
import os
import shutil
import subprocess
from common import *
import seed
from turntables import dnd_data as D
from turntables import explain, lss_update, passed_levels as P, print_export

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}


def camp(**kw):
    for k, v in kw.items():
        x(f"UPDATE campaigns SET {k} = ? WHERE id = ?", (v, cid))
    A._PROBLEM_CACHE.clear()


def sheet(**kw):
    return {"race": "human", "subrace": "standard", "class": "fighter", "subclass": "champion", "background": "soldier", "level": 8,
            "abilities_base": BASE, "asi_picks": {}, **kw}


def row(name):
    return q("SELECT * FROM characters WHERE name = ?", (name,))[0]


def data_of(name):
    return json.loads(row(name)["data"])


def make(name, who=pl, code=302, **kw):
    r = who.post("/character/new", data={"csrf_token": who.t, "name": name, "campaign_id": cid, "data": json.dumps(sheet(**kw))})
    ok(r.status_code == code, f"герой «{name}» {'сохранён' if code == 302 else 'не сохранён'} ({r.status_code})")
    return data_of(name) if code == 302 else None


def hero(name):
    return A.load_characters("c.name = ?", (name,), everyone=True)[0]


def problems(name):
    A._PROBLEM_CACHE.clear()
    with A.app.test_request_context():
        A.g.user = None
        return [(p["level"], p["text"]) for p in A.character_problems(hero(name))]


def calc(name):
    with A.app.test_request_context():
        A.g.user = None
        return hero(name)["calc"]


def score(c, ab):
    return next(a["score"] for a in c["abilities"] if a["id"] == ab)


# ---------- уровни повышений ----------
key = lambda **kw: [r["key"] for r in P.slots(sheet(**kw))]
ok(key() == ["fighter:4", "fighter:6", "fighter:8"], "воин 8 уровня: повышения на 4, 6 и 8")
ok(key(**{"class": "rogue", "level": 10}) == ["rogue:4", "rogue:8", "rogue:10"], "плут 10 уровня: 4, 8 и 10")
mc = {"class_path": ["fighter"] * 4 + ["rogue"] * 4, "subclasses": {"fighter": "champion", "rogue": "thief"}}
ok(key(**mc) == ["fighter:4", "rogue:4"], "воин 4 / плут 4: по одному у каждого класса, а не за 8 уровней героя")
ok([r["hero"] for r in P.slots(sheet(**mc))] == [4, 8], "и известно, на каком уровне героя это было")
ok(key(**{"class": "wizard", "level": 3}) == [], "до 4 уровня повышений нет")

# ---------- герой 8 уровня ----------
camp(start_level=8, hp_mode="choice", multiclass="free")
picks = {"fighter:4": {"m": "2", "a": ["str"]}, "fighter:6": {"m": "11", "a": ["str", "con"]}, "fighter:8": {"m": "feat", "f": "alert"}}
d = make("Восьмой", asi_picks=picks, abilities_extra={"str": 3, "con": 1}, feats=["lucky", "alert"], hp_rolls={"2": 7, "3": 10, "8": 99})
ok(d["asi_picks"] == picks and d["abilities_extra"]["str"] == 3, "выбор за каждый уровень записан")
ok(d["hp_rolls"] == {"2": 7, "3": 10, "8": 10}, "бросок не больше кости класса: 99 на к10 — это 10")
c = calc("Восьмой")
ok(score(c, "str") == 19 and score(c, "con") == 15, f"итог характеристик: 15 + 1 раса + 3, 13 + 1 + 1 ({score(c, 'str')}, {score(c, 'con')})")
ok(c["hp"] == 10 + 7 + 10 + 6 * 4 + 10 + 2 * 8, f"хиты: 10 за 1 уровень, вписанное, остальное по среднему ({c['hp']})")
ok(not [t for _, t in problems("Восьмой") if "Повышение" in t or "Хиты" in t or "Черт" in t], "в проверке листа про уровни вопросов нет")
with A.app.test_request_context():
    A.g.user = None
    why = json.dumps(explain.char(hero("Восьмой")), ensure_ascii=False)
ok("Повышение: воин, 4 уровень" in why and "вписано вручную" not in why, "разбор Силы называет уровни, а не «вписано вручную»")

d = make("Недобрал", asi_picks={"fighter:4": {"m": "2", "a": ["str"]}, "fighter:6": {"m": "11", "a": ["dex"]}}, abilities_extra={"str": 2, "dex": 1})
got = problems("Недобрал")
ok(("error", "Повышение характеристик не выбрано: 6 и 8 уровни") in got, "невыбранное и выбранное наполовину — в проверке листа")
r = pl.post(f"/character/{row('Недобрал')['id']}/approval", data={"csrf_token": pl.t, "action": "submit"}, follow_redirects=True)
r.close()
ok(row("Недобрал")["approval"] == "draft", "на согласование такой герой не уходит")
d = make("Мульти", **mc, asi_picks={"rogue:4": {"m": "2", "a": ["dex"]}}, abilities_extra={"dex": 2}, hp_rolls={"3": 10, "6": 10})
ok(d["hp_rolls"] == {"3": 10, "6": 8}, "у мультикласса кость своя на каждом уровне: на 6 уровне рос плут — к8")
ok(any(t.startswith("Повышение характеристик не выбрано: воин 4") for _, t in problems("Мульти")), "и в проверке назван класс")

# черты: место за уровень и бесплатные — отдельно
off = {"fighter:4": {"m": "2", "a": ["str"]}, "fighter:6": {"m": "2", "a": ["str"]}, "fighter:8": {"m": "2", "a": ["dex"]}}
make("Лишняя", asi_picks=off, abilities_extra={"str": 4, "dex": 2}, feats=["lucky", "alert"])
ok(any("Черт" in t for _, t in problems("Лишняя")), "все уровни ушли в характеристики — второй черте (сверх бесплатной) взяться неоткуда")
ok(D.feat_slots(sheet(asi_picks=off))["asi"] == [] and D.feat_slots(sheet())["asi"] == [4, 6, 8], "место под черту даёт только неистраченный уровень")

# ---------- смена класса и уровня ----------
clean = lambda d: A.clean_character_data(d)
with A.app.app_context():
    base = clean(sheet(asi_picks=picks, abilities_extra={"str": 3, "con": 1}, feats=["alert", "lucky"]))
    low = clean(dict(base, level=5))
    ok(low["asi_picks"] == {"fighter:4": picks["fighter:4"]} and low["abilities_extra"]["str"] == 2 and low["abilities_extra"]["con"] == 0,
       "уровень понизили: прибавки ушедших уровней сняты")
    ok(low["feats"] == ["lucky"], "и черта ушедшего уровня тоже, а своя осталась")
    ok(clean(low) == low, "повторное сохранение ничего не меняет")
    wiz = clean(dict(base, **{"class": "wizard", "subclass": ""}))
    ok(wiz["asi_picks"] == {} and wiz["abilities_extra"]["str"] == 0, "сменили класс — его повышения не остались")
    lost = clean(dict(base, feats=["lucky"]))
    ok("fighter:8" not in lost["asi_picks"], "черту убрали — уровень снова ждёт выбора")
    bad = clean(sheet(asi_picks={"fighter:4": {"m": "2", "a": ["zzz"]}, "fighter:6": {"m": "feat", "f": "нет такой"}, "fighter:8": 5, "x": None}))
    ok(bad["asi_picks"] == {}, "чужие значения отброшены")

    # старые герои: ключа нет — всё учтено раньше, ничего не требуют и не прибавляют
    was = sheet(abilities_extra={"str": 4}, feats=["alert"])
    was.pop("asi_picks")
    old = clean(was)
    ok(old["asi_picks"] == {k: {"m": "old"} for k in ("fighter:4", "fighter:6", "fighter:8")} and old["abilities_extra"]["str"] == 4, "старый герой: числа прежние, уровни учтены раньше")
    ok(not P.open_slots(old) and not P.open_slots(was), "долгов у него нет")
    # обновление из LSS
    up = P.adopt(clean(dict(old, level=12)), old)
    ok(up["asi_picks"].get("fighter:12") == {"m": "old"}, "уровень вырос в файле LSS: что взято, уже в числах файла")
    owed = clean(sheet())
    ok(not P.adopt(clean(dict(owed)), owed)["asi_picks"], "а невыбранное до обновления остаётся невыбранным")

# ---------- повышение уровня после создания ничего не удваивает ----------
x("UPDATE characters SET approval='approved' WHERE name='Восьмой'")
hid = row("Восьмой")["id"]
x("UPDATE characters SET data=json_set(data, '$.level', 11, '$.choices', json(?)) WHERE id=?", ('{"fstyle": ["defense", "dueling"]}', hid))
gm.post(f"/campaign/{cid}/levelup", data={"csrf_token": gm.t, "pc": [hid]})
lid = q("SELECT id FROM levelups WHERE character_id=? ORDER BY id DESC", (hid,))[0]["id"]
r = pl.post(f"/levelup/{lid}", data={"csrf_token": pl.t, "hp_mode": "avg", "asi_mode": "plus2", "a1": "con"})
d = data_of("Восьмой")
ok(d["level"] == 12, f"герой поднялся до 12 ({r.status_code})")
ok(d["asi_picks"].get("fighter:12") == {"m": "2", "a": ["con"]} and d["abilities_extra"] == {"str": 3, "dex": 0, "con": 3, "int": 0, "wis": 0, "cha": 0},
   "повышение записало свой уровень и прибавило один раз")
with A.app.app_context():
    again = clean(d)
ok(again["abilities_extra"] == d["abilities_extra"] and again["asi_picks"] == d["asi_picks"], "сохранение листа после повышения числа не трогает")

# старый герой без ключа: повышение не превращает прошлые уровни в долги
seed.char("Старый", seed.uid["pl"], {"class": "fighter", "subclass": "champion", "level": 5, "abilities_extra": {"str": 2}, "choices": {"fstyle": ["defense"]}})
x("UPDATE characters SET approval='approved' WHERE name='Старый'")
sid = row("Старый")["id"]
gm.post(f"/campaign/{cid}/levelup", data={"csrf_token": gm.t, "pc": [sid]})
lid = q("SELECT id FROM levelups WHERE character_id=? ORDER BY id DESC", (sid,))[0]["id"]
pl.post(f"/levelup/{lid}", data={"csrf_token": pl.t, "hp_mode": "avg", "asi_mode": "plus11", "a1": "con", "a2": "dex"})
d = data_of("Старый")
ok(d["asi_picks"] == {"fighter:4": {"m": "old"}, "fighter:6": {"m": "11", "a": ["con", "dex"]}}, "старый герой: 4 уровень учтён раньше, 6 записан")

# ---------- печать и файл LSS ----------
with A.app.test_request_context():
    A.g.user = None
    ch = hero("Восьмой")
    ok(score(ch["calc"], "con") == 17, "Телосложение 13 + 1 + 1 + 2")
page = pl.get(f"/character/{hid}/print").get_data(as_text=True)
ok("17" in page, "печатный лист открывается с новыми числами")
r = pl.get(f"/character/{hid}/export/lss")
body = json.loads(r.get_data(as_text=True))
r.close()
body = body[0] if isinstance(body, list) else body
inner = json.loads(body["data"]) if isinstance(body.get("data"), str) else body.get("data") or body
ok(inner["stats"]["con"]["score"] == 17 and inner["stats"]["str"]["score"] == 19, "в файле LSS те же характеристики")

# ---------- хиты: правило кампании ----------
camp(hp_mode="roll")
make("Бросает", asi_picks=off, abilities_extra={"str": 4, "dex": 2}, hp_rolls={"2": 5, "5": 6})
ok(("error", "Хиты: не вписано, что выпало за уровни 3–4, 6–8") in problems("Бросает"), "«только бросок»: пустые уровни названы")
make("Своё число", asi_picks=off, abilities_extra={"str": 4, "dex": 2}, hp_max="70")
ok(not [t for _, t in problems("Своё число") if "Хиты" in t], "вписанный целиком максимум броски заменяет")
x("UPDATE characters SET approval='approved' WHERE name='Бросает'")
ok(not [t for _, t in problems("Бросает") if "Хиты" in t], "у согласованного героя за прошлые броски не спрашивают")
camp(hp_mode="avg")
d = make("Средний", asi_picks=off, abilities_extra={"str": 4, "dex": 2}, hp_rolls={"2": 10})
ok(d["hp_rolls"] == {}, "«только среднее»: бросок игрока не записан")
make("Мастерский", who=gm, asi_picks=off, abilities_extra={"str": 4, "dex": 2}, hp_rolls={"2": 10})
ok(data_of("Мастерский")["hp_rolls"] == {"2": 10}, "Мастера правило не держит")

# ---------- 1 уровень — как раньше ----------
camp(start_level=1, hp_mode="roll")
d = make("Первый", level=1, subclass="", asi_picks={})
ok(d["asi_picks"] == {} and d["hp_rolls"] == {} and calc("Первый")["hp"] == 12, "1 уровень: ни повышений, ни бросков, хиты 10 + 2")
ok(not [t for _, t in problems("Первый") if "Повышение" in t or "Хиты" in t], "и проверка про уровни молчит")
# старый клиент (без раздела) в кампании с 8 уровня: сохраняется, и невыбранного с него не спрашивают
camp(start_level=8, hp_mode="choice", multiclass="free")
body = sheet(level=1, subclass="")
body.pop("asi_picks")
pl.post("/character/new", data={"csrf_token": pl.t, "name": "Старая вкладка", "campaign_id": cid, "data": json.dumps(body)})
ok(data_of("Старая вкладка")["level"] == 8, "уровень подогнан под кампанию")

# ---------- страница ----------
page = pl.get("/character/new").get_data(as_text=True)
ok('id="sec-past"' in page and "passed-levels.js" in page and "passed-levels.css" in page, "раздел «Пройденные уровни» есть в конструкторе")
ok('"hp_mode": "choice"' in page or '"hp_mode":"choice"' in page, "конструктор знает правило хитов кампании")

# ---------- логика в браузере (node) ----------
node = shutil.which("node")
if node:
    js = r"""
const fs = require('fs'); global.window = global;
global.document = {createElement: () => ({}), querySelector: () => null, activeElement: null};
const src = fs.readFileSync(process.argv[1], 'utf8'); (0, eval)(src);
const C = {fighter: {name: 'Воин', hit_die: 10}, rogue: {name: 'Плут', hit_die: 8}}, asi = {fighter: [4,6,8,12,14,16,19], rogue: [4,8,10,12,16,19]};
const AB = ['str','dex','con','int','wis','cha'].map(id => ({id, name: id, short: id}));
const make = (path, st, over) => { st = Object.assign({abilities_base: {str:15,dex:14,con:13,int:12,wis:10,cha:8}, abilities_extra: {str:0,dex:0,con:0,int:0,wis:0,cha:0}, feats: [], choices: {}, hp_rolls: {}, asi_picks: {}}, st);
  const o = Object.assign({AB, C, F: {alert: {name: 'Бдительный'}}, asiOf: id => asi[id], path: () => path, off: () => new Set(), scores: () => Object.fromEntries(AB.map(a => [a.id, st.abilities_base[a.id] + st.abilities_extra[a.id]])), cap: () => 20,
    hp: () => ({mode: 'choice', con: 1, per: 0, own: '', fixed: false}), half: () => [], more: () => [], host: {}, multi: () => new Set(path).size > 1, ic: () => '', esc: s => s, fmt: n => '' + n, admin: false, locked: false, edit: false, changed() {}, light() {}, go() {}}, over || {});
  const PL = PassedLevels.create(st, o); PL.sync(); return [st, PL]; };
const out = {};
{ const [st, PL] = make(Array(8).fill('fighter')); out.rows = PL.rows().map(r => r.key); out.need = PL.summary().need;
  PL.fill(['str','con','dex','wis','int','cha']); out.fill = st.asi_picks; out.extra = Object.assign({}, st.abilities_extra); out.after = PL.summary().ok; const was = st.abilities_extra.str; out.manual = PL.manual('str');
  PL.setManual('str', 2); out.manual2 = [PL.manual('str'), st.abilities_extra.str - was]; }
{ const [st, PL] = make(Array(8).fill('fighter'), {asi_picks: {'fighter:4': {m: '2', a: ['str']}, 'fighter:8': {m: 'feat', f: 'alert'}}, abilities_extra: {str:2,dex:0,con:0,int:0,wis:0,cha:0}, feats: ['alert']});
  out.feats = [PL.feats(), PL.loose()]; PL.drop('fighter:8'); out.dropped = [st.feats, 'fighter:8' in st.asi_picks]; }
{ const path = Array(4).fill('fighter').concat(Array(4).fill('rogue')); const [st, PL] = make(path); out.mc = [PL.rows().map(r => r.key), PL.hpSum()]; st.hp_rolls = {2: 9, 6: 3}; out.mc2 = PL.hpSum(); }
{ const [st, PL] = make(['fighter']); out.one = [PL.rows().length, PL.summary().need, PL.hpSum()]; }
{ const [st, PL] = make(Array(4).fill('fighter'), {}, {hp: () => ({mode: 'roll', con: 1, per: 0, own: '', fixed: false})}); PL.fill(['str','con','dex','wis','int','cha']); const v = Object.values(st.hp_rolls); out.roll = [v.length, v.every(n => n >= 1 && n <= 10)]; }
console.log(JSON.stringify(out));
"""
    p = subprocess.run([node, "-e", js, os.path.join(ROOT, "static", "passed-levels.js")], capture_output=True, text=True, encoding="utf-8")
    ok(p.returncode == 0, "passed-levels.js выполняется" + p.stderr[-600:])
    o = json.loads(p.stdout)
    ok(o["rows"] == ["fighter:4", "fighter:6", "fighter:8"] and o["need"], "браузер считает те же уровни")
    ok(o["after"] and len(o["fill"]) == 3 and sum(o["extra"].values()) == 6, "случайные повышения заполняют всё: +6 на три уровня")
    ok(o["manual"] == 0 and o["manual2"] == [2, 2], "«Прочее» — отдельно от уровней")
    ok(o["feats"] == [["alert"], []] and o["dropped"] == [[], False], "черта уровня снимается вместе с выбором")
    ok(o["mc"] == [["fighter:4", "rogue:4"], 10 + 6 * 3 + 5 * 4 + 8] and o["mc2"] == o["mc"][1] + 3 - 2, "мультикласс: свои уровни и своя кость")
    ok(o["one"] == [0, False, 11], "1 уровень: ничего не спрашивает")
    ok(o["roll"] == [3, True], "«только бросок»: случайный герой бросает кости в пределах к10")
print("ALL OK")
