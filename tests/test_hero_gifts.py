"""«Дать или убрать» у одного героя: сопротивление, заклинание расы, боевой стиль (turntables/hero_gifts.py)."""
import json
import os
import subprocess

from common import *
import seed  # noqa: F401
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

from turntables import class_options, classes_data, combat_rules as CR, dnd_data as D, hero_gifts as H, inventory as I

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
owner = q("SELECT owner_id FROM characters WHERE id=?", (torin,))[0]["owner_id"]
sheet = lambda: json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])  # noqa: E731
state = lambda: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (torin,)) or [{"data": "{}"}])[0]["data"])  # noqa: E731
allow = lambda: [r["text"] for r in q("SELECT text FROM rule_allowances WHERE character_id=?", (torin,)) if "Убрано у" in r["text"]]  # noqa: E731
pend = lambda: q("SELECT * FROM rulings WHERE status='pending' ORDER BY id")  # noqa: E731
last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]  # noqa: E731


def save(c, data, **kw):
    return c.post(f"/character/{torin}/edit", data=dict({"csrf_token": c.t, "name": "Торин", "campaign_id": cid, "owner_id": owner,
                                                         "data": json.dumps(data, ensure_ascii=False)}, **kw))


AB = {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}
tief = {"race": "tiefling", "class": "fighter", "level": 5, "subclass": "champion", "abilities_base": AB, "choices": {"fstyle": ["archery"]}}
rogue = {"race": "human", "class": "rogue", "level": 5, "subclass": "thief", "abilities_base": AB, "choices": {"fstyle": ["defense"]}}
hit = lambda c, dt: CR.apply_damage([{"n": 10, "dt": dt}], CR.pc_defenses(c))["total"]  # noqa: E731
names = lambda c: [s["name"] for s in c["spells"]]  # noqa: E731
keys = lambda d: [r[0] for r in D.resource_presets(d, D.compute(d))]  # noqa: E731

# ---- расчёт: убрать
c0, off = D.compute(tief), dict(tief, hero_removed=["resist:огонь", "spell:darkness", "spell:hellish-rebuke", "style"])
c1 = D.compute(off)
ok(hit(c0, "fire") == 5 and hit(c1, "fire") == 10, "сопротивление огню тифлинга убрано: 10 урона остаются 10")
ok("Тьма" in names(c0) and names(c1) == ["Чудотворство"], f"заклинания расы убраны, остальные на месте ({names(c1)})")
ok("infernal_darkness" in keys(tief) and not {"infernal_darkness", "infernal_rebuke"} & set(keys(off)), "и счётчики этих заклинаний")
ok(c0["slots"]["fstyle"]["n"] == 1 and "fstyle" not in c1["slots"], "места боевого стиля нет")
ok(c0["race"] is D.RACES_BY_ID["tiefling"] and D.compute(tief)["fx"]["resist"] == c0["fx"]["resist"], "раса и другие герои не изменились")

# ---- расчёт: дать
armor = [{"id": 1, "name": "Кожаный доспех", "kind": "armor", "equipped": 1, "qty": 1, "data": {}}]
on = dict(rogue, hero_given=["resist:холод", "spell:misty-step:cha", "spell:fire-bolt:int", "style"])
c2 = D.compute(on)
ok(hit(D.compute(rogue), "cold") == 10 and hit(c2, "cold") == 5, "плуту дано сопротивление холоду: 10 → 5")
sp = {s["name"]: s for s in c2["spells"]}
ok([w["id"] for w in sp["Туманный шаг"]["ways"]] == ["res:gift_misty-step"] and [w["id"] for w in sp["Огненный снаряд"]["ways"]] == ["free"],
   "заклинание — своим счётчиком, заговор — сколько угодно")
ok(("gift_misty-step", "Дар Мастера: Туманный шаг", 1, "long") in D.resource_presets(on, c2), "счётчик: раз за долгий отдых")
ok("fstyle" not in D.compute(rogue)["slots"] and c2["slots"]["fstyle"]["n"] == 1 and c2["chosen"].get("fstyle") == ["defense"], "плуту дано место стиля")
two = D.compute(dict(tief, subclass="battle_master", choices={"fstyle": ["archery", "defense"]}, hero_given=["style"]))
ok(two["slots"]["fstyle"]["n"] == 2 and two["chosen"]["fstyle"] == ["archery", "defense"], "воину — второе место")
swap = D.compute(dict(tief, choices={"fstyle": ["blind"]}, hero_removed=["style"], hero_given=["style"]))
ok(swap["slots"]["fstyle"]["n"] == 1 and swap["chosen"]["fstyle"] == ["blind"], "своё убрано, дано другое — место одно")
for name in H.TO:
    c = D.compute(dict(rogue, hero_given=["resist:" + name]))
    dt = next(k for k, v in CR.DTYPE_RU.items() if v == name)
    ok(hit(c, dt) == 5, f"сопротивление «{name}» делит урон пополам")
ok(H.nums(c2, "fire-bolt") == {"ability": "Интеллект", "dc": 12, "attack": "+4"}, f"Сл и атака — от выбранной характеристики ({H.nums(c2, 'fire-bolt')})")
ok(D.compute(dict(rogue, hero_removed=["resist:огонь", "style", 5, None], hero_given=["resist:пар", "spell:nope:int", "spell:fireball:str", "x", {}]))["gifts"]
   == {"removed": [], "returned": [], "given": [], "off_res": [], "style_off": False}, "чужое и мусор не действуют")

# ---- каждая вещь каждой расы убирается сама и не задевает соседних
n = 0
for r in D.RACES:
    for s in r.get("subraces") or [None]:
        hero = {"race": r["id"], "subrace": s and s["id"], "class": "fighter", "level": 5, "abilities_base": AB}
        full, had = D.compute(hero), set(keys(hero))
        for it in H.racial(r, s):
            n += 1
            d = dict(hero, hero_removed=[it["id"]])
            c = D.compute(d)
            gone = [x_["id"] for x_ in c["gifts"]["removed"]]
            ok(gone == [it["id"]] and len(full["spells"]) - len(c["spells"]) <= 1 and not (set(keys(d)) - had), f"{r['name']}: убрано только «{it['name']}»")
            if it["kind"] == "resist":
                ok(not any(x_.startswith(it["name"] + " (") for x_ in c["fx"].get("resist") or []), f"{r['name']}: сопротивления «{it['name']}» нет")
            elif it["lvl"] <= 5 and it["id"][6:] in D.SPELLS_BY_ID:
                ok(it["name"] in names(full) and it["name"] not in names(c), f"{r['name']}: заклинания «{it['name']}» нет")
ok(n > 40, f"проверено у всех рас: {n}")

# ---- редактор и сервер считают одинаково
rows = {c["id"]: {sid: [p for f in classes_data.features_up_to(c["id"], sid or None, 20) if H.is_style(f) for p in f[3]["picks"] if p["set"] == "fstyle"]
                  for sid in [""] + [s["id"] for s in c["subclasses"]]} for c in D.CLASSES}
ok(sum(map(len, rows["fighter"].values())) > 1 and not any(rows["wizard"].values()), "у воина стиль есть, у волшебника — нет")
js = """require('./static/hero-gifts.js'); const d = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
global.document = {getElementById: () => null}; const st = {race: 'tiefling', subrace: '', choices: {fstyle: ['archery']}}, g = HeroGifts.create(d.def, st, true); g.setSpells(d.spells);
g.take('style', 1); g.take('spell:darkness', 1); out.cut = [...st.hero_removed]; out.picked = [...(st.choices.fstyle || [])];
out.race = g.raceRows([{always: {1: ['thaumaturgy'], 5: ['darkness']}}, {set: 'race_cantrip'}]); out.cls = g.classRows([{set: 'fstyle'}, {set: 'maneuvers'}]);
g.back('style'); out.back = [...st.choices.fstyle];
out.say = [g.give('resist', ''), g.give('resist', 'холод'), g.give('resist', 'холод'), g.give('resist', 'огонь'), g.give('spell', 'туманный ШАГ', 'cha'),
  g.give('spell', 'Туманный шаг', 'int'), g.give('spell', 'Нет такого', 'int'), g.give('spell', 'Тьма', 'cha'), g.give('style', 'archery'), g.give('style', 'defense')];
out.given = [...st.hero_given]; out.removed = [...st.hero_removed]; out.style = [...st.choices.fstyle]; out.rows = g.rows(); out.sum = g.summary();
g.render([], ''); g.take('style', 0); out.wiz = g.summary().text; g.back('style');
g.drop('style', 1); out.after = [...st.choices.fstyle];
const lists = {}; global.document = {getElementById: () => ({querySelector: s => lists[s] = lists[s] || {}})};
const small = (removed, gm) => { const g2 = HeroGifts.create(d.def, {race: 'tiefling', subrace: '', choices: {}, hero_removed: removed, hero_removed_gm: ['resist:огонь']}, gm);
  try { g2.render([], ''); } catch (e) { /* поле «Сл и атака» в проверке не нужно */ } return /<small>(.*?)<.small>/.exec(lists['[data-gft-list="resist"]'].innerHTML)[1]; };
out.who = [small(['resist:огонь'], false), small([], false), small(['resist:огонь'], true)]; process.stdout.write(JSON.stringify(out));"""
p = subprocess.run(["node", "-e", js], input=json.dumps({"def": H.client(), "spells": [{k: s[k] for k in ("id", "name", "en", "level")} for s in D.SPELLS]}),
                   text=True, encoding="utf-8", capture_output=True, cwd=os.path.dirname(A.__file__))
ok(p.returncode == 0, "скрипт редактора отработал" + p.stderr)
o = json.loads(p.stdout)
ok(o["cut"] == ["style", "spell:darkness"] and o["picked"] == [] and o["back"] == ["archery"], "убрать стиль и вернуть — выбранный стиль на месте")
ok(o["race"] == [{"always": {"1": ["thaumaturgy"], "5": []}}, {"set": "race_cantrip"}] and o["cls"] == [{"set": "maneuvers"}], "редактор убирает те же строки")
ok(o["given"] == ["resist:холод", "spell:misty-step:int", "style"] and o["removed"] == [], f"дано без повторов; данное заново убранное — возвращено ({o['given']})")
ok("Выберите" in o["say"][0] and "уже есть" in o["say"][2] and "уже есть" in o["say"][3] and "нет" in o["say"][6] and "Возвращено" in o["say"][7]
   and "уже есть" in o["say"][8], f"ответы под полем ({o['say']})")
ok(o["style"] == ["archery", "defense"] and o["after"] == ["archery"] and o["sum"] == {"text": "дано: 3", "filled": True}, "забрали место — ушёл и лишний стиль")
ok(o["who"] == ["Тифлинг, убрал Мастер", "Тифлинг, решит Мастер", "Тифлинг, убрано"], f"кто убрал — видно игроку ({o['who']})")
ok(o["wiz"] == "дано: 3", "у класса без стиля убранный стиль не считается")
ok([x_["id"] for x_ in D.compute(dict(tief, hero_given=o["given"]))["gifts"]["given"]] == o["given"], "сервер понимает записанное редактором")

# ---- Мастер: сразу решено, видно в листе
save(gm, dict(sheet(), **tief))
pl.get(f"/character/{torin}")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
r = save(gm, dict(sheet(), hero_removed=["resist:огонь", "spell:darkness", "style"], hero_given=["resist:холод", "spell:fireball:wis"]))
d = sheet()
ok(r.status_code == 302 and d["hero_removed"] == ["resist:огонь", "spell:darkness", "style"] and d["hero_given"] == ["resist:холод", "spell:fireball:wis"],
   "Мастер: оба списка сохранены")
ok(allow() == ["Убрано у этого героя: сопротивление огню, «Тьма», боевой стиль"] and not pend(), f"убранное Мастером уже разрешено ({allow()})")
v = gm.get(f"/character/{torin}").get_data(as_text=True)
ok("сопротивление огню, «Тьма»</b>" in v and v.count("У этого героя убрано") == 2, "лист: что убрано — у расы и у класса")
ok("дар Мастера (Мудрость, Сл 11, атака +3)" in v and "Дар Мастера: Огненный шар" in v, "лист: данное заклинание со своими Сл и атакой и счётчиком")
pr = gm.get(f"/character/{torin}/print").get_data(as_text=True)
ok("<b>Убрано</b> сопротивление огню" in pr and ">Дары Мастера</h4>" in pr and "<b>Сопротивление холоду</b>" in pr and "<b>Огненный шар</b> Заклинание" in pr,
   "печать: что убрано и что дано")
hist = v[v.find("История приобретений"):]
ok("Второе дыхание" in hist[:4000] and "Боевой стиль, " not in hist[:4000], "история уровней — без убранного стиля")


def levelup(cut):
    """Чемпион 9 → 10 уровня: страница повышения («Дополнительный боевой стиль»)."""
    was = q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"]
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(dict(json.loads(was), level=9, hero_removed=cut), ensure_ascii=False), torin))
    lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, 9, ?)", (cid, torin, A.now()))
    page = gm.get(f"/levelup/{lid}").get_data(as_text=True)
    x("DELETE FROM levelups WHERE id=?", (lid,))
    x("UPDATE characters SET data=? WHERE id=?", (was, torin))
    return page.lower()


ok("боевой стиль" in levelup([]) and "боевой стиль" not in levelup(["style"]), "повышение уровня: убранный стиль снова не предлагается")

# ---- бой: заклинание тратит свой счётчик, Сл — от выбранной характеристики
act = {"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "spell", "src_sel": "src-spell=fireball", "desc": "Огненный шар", "econ": "action",
       "cast_way": "res:gift_fireball", "effect": "damage", "amount": "20", "dtype": "огонь", "gs_on": "1", "gs_ab": "dex", "gs_half": "1", "target": [f"en:{gob}"]}
r = pl.post(f"/campaign/{cid}/action", data=act)
gs = q("SELECT data FROM group_saves ORDER BY id DESC")
ok(gs and json.loads(gs[0]["data"])["dc"] == 11, f"«Огненный шар» воина: Сл 11 от Мудрости ({gs and json.loads(gs[0]['data'])['dc']}; {last()})")
cur = {r_.get("key"): r_["cur"] for r_ in state()["resources"]}
ok(cur["gift_fireball"] == 0, "счётчик потрачен")
ok("Сл и атака считаются от Мудрости" in pl.get(f"/campaign/{cid}/party?char={torin}").get_data(as_text=True), "трекер: у счётчика — пояснение")
hm = pl.get(f"/campaign/{cid}/action?actor=pc:{torin}&ty=spell").get_data(as_text=True)
ok('"gift": {"ability"' in hm or '"gift":{"ability"' in hm, "окно «Действие» знает Сл и атаку данного заклинания")

# ---- игрок: убрать — вопрос Мастеру; дать себе нельзя
d = sheet()
r = save(pl, dict(d, hero_given=["resist:яд", "style"], hero_removed=d["hero_removed"]))
ok(r.status_code == 302 and sheet()["hero_given"] == ["resist:холод", "spell:fireball:wis"], "игрок не может дать себе ничего — список Мастера цел")
save(gm, dict(sheet(), hero_removed=["resist:огонь"]))
ok(allow() == ["Убрано у этого героя: сопротивление огню"], "новое решение Мастера заменило прежнее")
r = save(pl, dict(sheet(), hero_removed=["resist:огонь", "spell:darkness"]))
pg = r.get_data(as_text=True)
ok(r.status_code == 200 and "Убрано у этого героя: сопротивление огню, «Тьма»" in pg and 'name="rules_ack"' in pg, "игрок убирает — «Не по правилам»")
r = save(pl, dict(sheet(), hero_removed=["resist:огонь", "spell:darkness"]), rules_ack="1")
ok(r.status_code == 302 and len(pend()) == 1 and "«Тьма»" in pend()[0]["items"], "и это ушло Мастеру на решение")
html = gm.get("/rulings").get_data(as_text=True)
ok("Убрано у этого героя: сопротивление огню, «Тьма»" in html, "Мастер видит, что именно")
gm.post(f"/rulings/{pend()[0]['id']}/decide", data={"csrf_token": gm.t, "action": "reject"})
ok(sheet().get("hero_removed") == ["resist:огонь"], f"Мастер отклонил — «Тьма» вернулась ({sheet().get('hero_removed')})")

# ---- игрок возвращает убранное Мастером — тоже вопрос; своё убранное возвращает сам
back = "Возвращено убранное Мастером: сопротивление огню"
check = lambda d_: pl.post(f"/character/{torin}/rules-check", data={"csrf_token": pl.t, "campaign_id": cid, "data": json.dumps(d_, ensure_ascii=False)}).get_json()  # noqa: E731
seen = lambda: H.returned_problem(sheet(), D.compute(sheet()), H.LOCKED) == back  # noqa: E731
decide = lambda what: gm.post(f"/rulings/{pend()[0]['id']}/decide", data={"csrf_token": gm.t, "action": what})  # noqa: E731
save(gm, dict(sheet(), hero_removed=["resist:огонь"]))
ok(sheet()["hero_removed_gm"] == ["resist:огонь"], "сайт помнит, что это убрал Мастер")
free = dict(sheet(), hero_removed=[], hero_removed_gm=[])
ok([i["text"] for i in check(free)["items"]] == [back], f"проверка перед сохранением видит возврат, даже если метку из формы стёрли ({check(free)})")
r = save(pl, free)
ok(r.status_code == 200 and back in r.get_data(as_text=True) and sheet()["hero_removed"] == ["resist:огонь"], "без подтверждения не сохраняется")
save(pl, free, rules_ack="1")
ok(len(pend()) == 1 and back in pend()[0]["items"] and "hero_removed" not in sheet() and sheet()["hero_removed_gm"] == ["resist:огонь"], "возврат ушёл Мастеру")
ok(back in gm.get("/rulings").get_data(as_text=True) and not check(sheet())["items"], "Мастер видит вопрос, второй раз сайт не спрашивает")
save(gm, dict(sheet(), notes="правка Мастера о другом"))
ok(len(pend()) == 1 and sheet().get("hero_removed_gm") == ["resist:огонь"], "Мастер сохранил лист по другому поводу — вопрос не решён молча")
decide("reject")
ok(sheet().get("hero_removed") == ["resist:огонь"] and not pend() and not seen() and allow() == ["Убрано у этого героя: сопротивление огню"],
   f"отклонил — снова убрано, и это его решение ({sheet().get('hero_removed')}, {allow()})")
save(pl, dict(sheet(), hero_removed=[]), rules_ack="1")
decide("accept")
ok("hero_removed" not in sheet() and "hero_removed_gm" not in sheet() and not seen() and not pend(), "разрешил — возвращено, следов нет")
ok(not q("SELECT 1 FROM rule_allowances WHERE character_id=? AND text LIKE 'Возвращено%'", (torin,)), "и разрешение не копится")
save(gm, dict(sheet(), hero_removed=["resist:огонь"]))
ok([i["text"] for i in check(dict(sheet(), hero_removed=[]))["items"]] == [back], "Мастер убрал снова — возврат снова спрашивается")
save(pl, dict(sheet(), race="human", hero_removed=[]), rules_ack="1")
ok([i["text"] for i in check(dict(sheet(), race="tiefling"))["items"]] == [back], "сменой расы туда и обратно запрет не обойти")
x("UPDATE rulings SET status='withdrawn' WHERE status='pending'")
save(gm, dict(sheet(), race="tiefling", hero_removed=["resist:огонь"]))
save(pl, dict(sheet(), hero_removed=["resist:огонь", "spell:darkness"]), rules_ack="1")
decide("accept")
r = save(pl, dict(sheet(), hero_removed=["resist:огонь"]))
ok(r.status_code == 302 and not pend() and sheet()["hero_removed"] == ["resist:огонь"], "своё убранное игрок возвращает без вопроса")

# режим «ждать решения»: лист не меняется, пока Мастер не примет
x("UPDATE campaigns SET rulings_mode='b:b:free' WHERE id=?", (cid,))
save(pl, dict(sheet(), hero_removed=[]), rules_ack="1")
ok(len(pend()) == 1 and sheet()["hero_removed"] == ["resist:огонь"], "режим «ждать»: пока всё как было")
decide("accept")
ok("hero_removed" not in sheet() and "hero_removed_gm" not in sheet() and not seen(), "принял — возвращено")
x("UPDATE campaigns SET rulings_mode='a:a:free' WHERE id=?", (cid,))
x("DELETE FROM rule_allowances WHERE character_id=?", (torin,))

# ---- игрок создаёт героя: вписать себе подарок в форму нельзя
r = pl.post("/character/new", data={"csrf_token": pl.t, "name": "Хитрец", "campaign_id": cid, "data": json.dumps(dict(
    tief, level=1, subclass=None, hero_given=["resist:яд", "style"], hero_removed=["resist:огонь"], hero_removed_gm=["style"]), ensure_ascii=False)})
new = json.loads(q("SELECT data FROM characters WHERE name='Хитрец'")[0]["data"])
ok(r.status_code == 302 and "hero_given" not in new and "hero_removed_gm" not in new and new["hero_removed"] == ["resist:огонь"], "новый герой игрока: подарков нет, убранное видно Мастеру")

# ---- забрали: счётчик ушёл из листа
save(gm, dict(sheet(), hero_removed=[], hero_given=[]))
ok(not any(str(r_.get("key") or "").startswith("gift_") for r_ in state()["resources"]) and "hero_given" not in sheet() and not allow(), "забрано и возвращено — следов нет")

# ---- редактор
ed, ep = (c.get(f"/character/{torin}/edit").get_data(as_text=True) for c in (gm, pl))
ok('id="sec-gifts"' in ed and ed.count("data-gft-give=") == 3 and "hero-gifts.js" in ed, "в редакторе раздел «Дать или убрать»")
ok('id="sec-gifts"' in ep and "data-gft-give=" not in ep and "дать может только он" in ep, "у игрока — без «Дать»")

print("ALL OK")
