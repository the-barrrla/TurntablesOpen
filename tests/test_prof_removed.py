"""«Дать или убрать у этого героя» — владения и языки: убирается то, что дают раса, класс, предыстория,
черта или умение; выбранное и данное отдельно — сильнее. Сервер и браузер считают одинаково; убранное игроком — вопрос
Мастеру, убранное Мастером — разрешено; прежние замены «Котла Таши» переходят сами; загрузка из LSS спрашивает о том,
чего нет в файле. Пример — фирболг без великаньего языка."""
import html
import json
import os
import re
import subprocess
from common import *  # noqa: F401,F403
import seed
from turntables import dnd_data as D
from turntables import inventory as I
from turntables import lss_import as L
from turntables import proficiencies as P
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

gm, pl = seed.gm, client("pl")
cid = seed.cid

# ---------------------------------------------------------------- что убирается
firb = {"class": "druid", "race": "firbolg", "level": 1, "proficiency_version": 1}
r0 = P.resolve(firb)
ok("language:giant" in r0["owned"] and not r0["removed"], "по правилам у фирболга великаний")
r1 = P.resolve(dict(firb, proficiency_removed=["language:giant"]))
ok("language:giant" not in r1["owned"] and r1["removed"] == {"language:giant": ["Фирболг"]} and "language:elvish" in r1["owned"],
   f"убран только великаний, источник виден ({r1['removed']})")
ok(r0["notes"] and not r1["notes"], "справка «говорите на … языке Великанов» у такого героя не показывается")
ok(P.clean(dict(firb, proficiency_removed=["language:giant", "skill:stealth", "ерунда", 5]))["proficiency_removed"] == ["language:giant"],
   "в листе остаётся только то, что и правда было дано")
ok("proficiency_removed" not in P.clean(dict(firb)) and "proficiency_removed" not in P.clean(dict(firb, race="elf", proficiency_removed=["language:giant"])),
   "пусто или раса сменилась — ключа в листе нет")
r2 = P.resolve(dict(firb, proficiency_removed=["language:giant"], proficiency_ids=["language:giant"]))
ok("language:giant" in r2["owned"] and not r2["removed"], "данное отдельно сильнее убранного")
r3 = P.resolve(dict(firb, proficiency_removed=["language:druidic", "armor:shield", "tool:herbalism-kit", "save:int"]))
ok(set(r3["removed"]) == {"language:druidic", "armor:shield", "tool:herbalism-kit", "save:int"}, "и то, что даёт класс: язык, доспех, инструмент, спасбросок")

# один и тот же навык от двух источников: замена повтора остаётся, даже когда сам навык убран
dup = {"class": "fighter", "race": "half-orc", "background": "gladiator", "level": 1, "proficiency_version": 1}
src2 = next((b["id"] for b in D.BACKGROUNDS if "intimidation" in b.get("skills", [])), None)
dup["background"] = src2
rep_key = f"replace:bg:{src2}:skill:intimidation"
keys = [c["id"] for c in P.resolve(dup)["choices"] if c["id"].startswith("replace:")]
ok(keys, f"повтор навыка расы и предыстории даёт замену ({keys})")
rd = P.resolve(dict(dup, proficiency_choices={keys[0]: ["skill:stealth"]}, proficiency_removed=["skill:intimidation"]))
ok("skill:stealth" in rd["owned"] and "skill:intimidation" not in rd["owned"] and not rd["errors"],
   "убрали повторный навык — выбранный вместо повтора остался")

# ---------------------------------------------------------------- расчёт листа, атака, доспех
elf = {"class": "wizard", "race": "elf", "subrace": "high", "level": 1, "proficiency_version": 1,
       "abilities_base": {"str": 8, "dex": 14, "con": 12, "int": 16, "wis": 13, "cha": 10}}
c0 = D.compute(elf)
c1 = D.compute(dict(elf, proficiency_removed=["skill:perception", "save:wis"]))
sk = lambda c, k: next(s for s in c["skills"] if s["id"] == k)   # noqa: E731
sv = lambda c, k: next(s for s in c["saves"] if s["id"] == k)   # noqa: E731
ok(sk(c0, "perception")["prof"] and not sk(c1, "perception")["prof"] and c1["passive"] == c0["passive"] - 2,
   "навык расы убран: бонус и пассивная внимательность пересчитаны")
ok(sv(c0, "wis")["prof"] and not sv(c1, "wis")["prof"] and sv(c1, "wis")["bonus_n"] == sv(c0, "wis")["bonus_n"] - 2, "спасбросок класса — тоже")
cs = D.compute(dict(elf, proficiency_removed=["weapon:longsword"]))
ok(I.proficient_with("longsword", c0) and not I.proficient_with("longsword", cs) and I.proficient_with("shortsword", cs), "оружие расы — тоже")
sword = {"id": 1, "data": {"srd": "longsword", "damage": "1к8", "proficient": True, "props": []}, "name": "Меч"}
ok(I.weapon_attack(sword, c0)["proficient"] and not I.weapon_attack(sword, cs)["proficient"],
   "меч, который лежал в сумке с отметкой «владею», теперь бьёт без мастерства")
fi = {"class": "fighter", "race": "elf", "subrace": "high", "level": 1, "proficiency_version": 1}
cf = D.compute(dict(fi, proficiency_removed=["weapon:martial"]))
ok(not I.proficient_with("greatsword", cf) and I.proficient_with("longsword", cf) and I.proficient_with("dagger", cf),
   "воину убрали воинское оружие: простое и мечи расы остались")
ok(not I.proficient_with("longsword", D.compute(dict(fi, proficiency_removed=["weapon:longsword"]))), "убранный вид сильнее всей категории")
kn = {"class": "cleric", "subclass": "tempest", "race": "human", "level": 3, "proficiency_version": 1}
ck = D.compute(dict(kn, proficiency_removed=["armor:heavy", "weapon:martial"]))
ok("armor:heavy" in D.compute(kn)["proficiencies"]["owned"] and "armor:heavy" not in ck["proficiencies"]["owned"]
   and not I.proficient_with("greatsword", ck), "данное умением подкласса не возвращается его же числами")

# ---------------------------------------------------------------- прежняя замена «Котла Таши»
old = dict(firb, proficiency_choices={"swap:race:firbolg:language:giant": ["language:sylvan"]})
rc = P.clean(old)
ok(rc["proficiency_removed"] == ["language:giant"] and "language:sylvan" in rc["proficiency_ids"]
   and not any(k.startswith("swap:") for k in rc["proficiency_choices"]), "старая замена стала «убрано одно, дано другое»")
osub = P.clean(dict(elf, proficiency_choices={"swap:sub:elf:high:weapon:longsword": ["weapon:rapier"]}))
ok(osub["proficiency_removed"] == ["weapon:longsword"] and "weapon:rapier" in osub["proficiency_ids"], "у подрасы — тоже")

# ---------------------------------------------------------------- браузер считает так же
cases = [P.migrate(x) for x in (
    dict(firb, proficiency_removed=["language:giant"]), dict(firb, proficiency_removed=["language:giant"], proficiency_ids=["language:giant"]),
    dict(dup, proficiency_removed=["skill:intimidation"], proficiency_choices={keys[0]: ["skill:stealth"]}), old,
    dict(kn, proficiency_removed=["armor:heavy", "weapon:martial", "save:wis"]), dict(elf, proficiency_removed=["skill:perception", "weapon:longsword"]))]
payload = {"def": {"catalog": P.catalog(), "rules": P.rules(), "groups": P.GROUPS}, "cases": cases}
JS = "require('./static/proficiencies.js'); let s=''; process.stdin.on('data',x=>s+=x); process.stdin.on('end',()=>{const d=JSON.parse(s);"


def node(body, data):
    proc = subprocess.run(["node", "-e", JS + body + "});"], input=json.dumps(data), text=True, encoding="utf-8", capture_output=True,
                          cwd=os.path.dirname(A.__file__))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


got_all = node("process.stdout.write(JSON.stringify(d.cases.map(st=>{const p=Proficiencies.create(d.def,st).resolve();"
               "return {owned:p.owned,pending:p.pending,removed:p.removed,selected:p.selected,notes:p.notes};})));", payload)
for case, got in zip(cases, got_all):
    exp = P.resolve(case)
    for k in ("owned", "pending", "removed", "selected", "notes"):
        assert got[k] == exp[k], (k, case, got[k], exp[k])
ok(True, f"браузер и сервер одинаково считают убранное ({len(cases)} листов)")
st = node("const st=d.st,p=Proficiencies.create(d.def,st),o=[];const snap=()=>{p.sync();o.push([st.proficiency_removed.slice(),st.proficiency_ids.slice(),"
          "JSON.stringify(st.proficiency_choices)]);};p.take('language:giant');snap();o.push(p.give('language:elvish'));o.push(p.give('language:sylvan'));snap();"
          "p.take('language:sylvan');snap();o.push(p.give('language:giant'));snap();p.take('skill:nature');snap();process.stdout.write(JSON.stringify(o));",
          {"def": payload["def"], "st": P.migrate(dict(firb, proficiency_choices={"class:druid:skills": ["skill:nature", "skill:medicine"]}))})
ok(st[0][0] == ["language:giant"], "крестик: великаний убран")
ok("уже есть" in st[1] and st[2] == "Дано: Сильван." and st[3][1] == ["language:sylvan"], f"«Дать»: имеющееся не задваивается, новое добавлено ({st[1]}, {st[2]})")
ok(st[4][1] == [] and st[4][0] == ["language:giant"], "крестик у данного отдельно — забирает его, а не «убирает у расы»")
ok("возвращено" in st[5] and st[6][0] == [] and st[6][1] == [], "«Дать» убранное — возвращает его")
ok(json.loads(st[7][2])["class:druid:skills"] == ["skill:medicine"] and st[7][0] == [], "крестик у выбранного — снимает выбор")

# ---------------------------------------------------------------- лист, редактор, вопрос Мастеру
sheet_data = dict(firb, proficiency_ids=["language:sylvan"])
r = pl.post("/character/new", data={"csrf_token": pl.t, "name": "Мох", "campaign_id": cid, "data": json.dumps(sheet_data)})
ok(r.status_code == 302, "герой-фирболг создан")
hid = q("SELECT id FROM characters WHERE name = 'Мох'")[0]["id"]
x("UPDATE characters SET approval = 'approved' WHERE id = ?", (hid,))


def data_of(h):
    return json.loads(q("SELECT data FROM characters WHERE id = ?", (h,))[0]["data"])


def save(c, d, **kw):
    return c.post(f"/character/{hid}/edit", data=dict({"csrf_token": c.t, "name": "Мох", "campaign_id": cid, "data": json.dumps(d)}, **kw))


cut = dict(data_of(hid), proficiency_removed=["language:giant"])
r = save(pl, cut)
page = r.get_data(as_text=True)
ok(r.status_code == 200 and "Убраны владения и языки: Великаний" in page, "игрок убрал — сначала видит предупреждение сам")
r = save(pl, cut, rules_ack="1")
ok(r.status_code == 302 and data_of(hid)["proficiency_removed"] == ["language:giant"], "подтвердил — сохранено")
ok(any("Убраны владения и языки: Великаний" in x_["items"] or "Убраны" in json.dumps(json.loads(x_["items"]), ensure_ascii=False)
       for x_ in q("SELECT items FROM rulings WHERE character_id = ? AND status = 'pending'", (hid,))), "и ушло Мастеру «На решение»")
rul = gm.get("/rulings").get_data(as_text=True)
ok("Убранные владения: + Великаний" in html.unescape(rul), "у Мастера «было → стало» — названием, а не кодом")
view = pl.get(f"/character/{hid}").get_data(as_text=True)
ok("/ref/languages/giant" not in view and "/ref/languages/sylvan" in view, "в листе великаньего нет, сильван есть")
ok("Убрано у этого героя" in view and "У этого героя убрано: <b>Великаний</b>" in view, "и видно, что именно убрано")
ed = pl.get(f"/character/{hid}/edit").get_data(as_text=True)
ok("Дать или убрать у этого героя" in ed and "data-prof-give" in ed and "Таши" not in ed.split('id="prof-own-h"')[1][:1500]
   and "prof-swap" not in ed, "в редакторе — «Дать или убрать», замены «Таши» больше нет")

# Мастер убрал и дал сам — это его решение
x("DELETE FROM rulings WHERE character_id = ?", (hid,))
r = save(gm, dict(data_of(hid), proficiency_removed=["language:giant", "language:elvish"],
                  proficiency_ids=["language:sylvan", "skill:stealth"]), owner_id=str(seed.uid["pl"]))
ok(r.status_code == 302, "Мастер убрал ещё эльфийский и дал Скрытность")
allow = [a["text"] for a in q("SELECT text FROM rule_allowances WHERE character_id = ?", (hid,))]
ok(any("Великаний" in t and "Эльфийский" in t for t in allow) and any("Скрытность" in t for t in allow), f"решение Мастера записано ({allow})")
r = save(pl, dict(data_of(hid), age="30"))
ok(r.status_code == 302 and not q("SELECT 1 FROM rulings WHERE character_id = ? AND status = 'pending'", (hid,)),
   "игрок правит лист дальше — о решённом Мастером не спрашивает")
save(gm, dict(data_of(hid), proficiency_removed=[], proficiency_ids=[]), owner_id=str(seed.uid["pl"]))
ok(not q("SELECT 1 FROM rule_allowances WHERE character_id = ?", (hid,)) and "language:giant" in P.resolve(data_of(hid))["owned"], "Мастер вернул — и разрешения нет")

# ---- игрок возвращает убранное Мастером — вопрос Мастеру (как в «Дать или убрать»: turntables/hero_gifts.py)
back = "Возвращены владения и языки, убранные Мастером: "
own_id = str(seed.uid["pl"])
asks = lambda d_: [i["text"] for i in pl.post(f"/character/{hid}/rules-check", data={"csrf_token": pl.t, "campaign_id": cid, "data": json.dumps(d_)}).get_json()["items"]]  # noqa: E731
pend = lambda: q("SELECT * FROM rulings WHERE character_id = ? AND status = 'pending' ORDER BY id", (hid,))  # noqa: E731
decide = lambda what: gm.post(f"/rulings/{pend()[0]['id']}/decide", data={"csrf_token": gm.t, "action": what})  # noqa: E731
allowed = lambda: sorted(a["text"] for a in q("SELECT text FROM rule_allowances WHERE character_id = ?", (hid,)))  # noqa: E731
save(gm, dict(data_of(hid), proficiency_removed=["language:giant", "language:elvish"]), owner_id=own_id)
ok(sorted(data_of(hid)["proficiency_removed_gm"]) == ["language:elvish", "language:giant"], "сайт помнит, что убрал Мастер")
free = dict(data_of(hid), proficiency_removed=["language:elvish"], proficiency_removed_gm=[])
ok(asks(free) == [back + "Великаний"], f"возврат — вопрос, даже если метку из формы стёрли ({asks(free)})")
ok(asks(dict(data_of(hid), proficiency_ids=["language:giant"])) == [back + "Великаний"], "и «Дать» тот же язык — тоже")
r = save(pl, free)
ok(r.status_code == 200 and back in r.get_data(as_text=True) and "language:giant" in data_of(hid)["proficiency_removed"], "без подтверждения не сохраняется")
save(pl, free, rules_ack="1")
ok(len(pend()) == 1 and data_of(hid)["proficiency_removed"] == ["language:elvish"] and not asks(data_of(hid)), "ушло Мастеру, второй раз не спрашивает")
ok(back + "Великаний" in gm.get("/rulings").get_data(as_text=True), "Мастер видит, что вернули")
save(gm, dict(data_of(hid), notes="о другом"), owner_id=own_id)
ok(len(pend()) == 1 and "language:giant" in data_of(hid)["proficiency_removed_gm"], "Мастер сохранил лист по другому поводу — вопрос не решён молча")
decide("reject")
ok(sorted(data_of(hid)["proficiency_removed"]) == ["language:elvish", "language:giant"] and len(allowed()) == 1 and "Великаний" in allowed()[0]
   and not asks(dict(data_of(hid), age="31")), f"отклонил — снова убрано, и это его решение ({allowed()})")
save(pl, dict(data_of(hid), proficiency_removed=["language:elvish"]), rules_ack="1")
decide("accept")
ok(data_of(hid)["proficiency_removed_gm"] == ["language:elvish"] and "language:giant" in P.resolve(data_of(hid))["owned"]
   and not any(t.startswith(back) for t in allowed()), "разрешил — великаний вернулся, эльфийский остаётся за Мастером")
save(pl, dict(data_of(hid), proficiency_removed=["language:elvish", "language:giant"]), rules_ack="1")
x("UPDATE rulings SET status = 'withdrawn' WHERE status = 'pending'")
r = save(pl, dict(data_of(hid), proficiency_removed=["language:elvish"]))
ok(r.status_code == 302 and not pend(), "своё убранное игрок возвращает без вопроса")
save(pl, dict(data_of(hid), race="human", subrace="", proficiency_removed=[], proficiency_choices={}), rules_ack="1")
x("UPDATE rulings SET status = 'withdrawn' WHERE status = 'pending'")
ok(back + "Эльфийский" in asks(dict(data_of(hid), race="firbolg", proficiency_choices={})), "сменой расы туда и обратно запрет не обойти")
save(gm, dict(data_of(hid), race="firbolg", subrace="", proficiency_removed=[], proficiency_ids=[], proficiency_choices={}), owner_id=own_id)
ok("proficiency_removed_gm" not in data_of(hid) and "language:elvish" in P.resolve(data_of(hid))["owned"], "Мастер вернул сам — следов нет")
who = node("const g={},el=id=>g[id]=g[id]||{};global.document={getElementById:el};d.st.forEach((st,i)=>{Proficiencies.create(d.def,st,i==2).render();});"
           "process.stdout.write(JSON.stringify(d.st.map((st,i)=>{Proficiencies.create(d.def,st,i==2).render();return g['prof-own-lists'].innerHTML+g['proficiency-picker'].innerHTML;})));",
           {"def": payload["def"], "st": [P.migrate(dict(firb, proficiency_removed=cut_, proficiency_removed_gm=["language:giant"])) for cut_ in (["language:giant"], [], ["language:giant"])]})
ok("убрал Мастер" in who[0] and "решит Мастер" in who[1] and "Мастер" not in who[2].replace("с Мастером", ""), "игроку видно, что убрал Мастер и что он решит")

x("UPDATE campaigns SET tce_optional = 0 WHERE id = ?", (cid,))
ok("правила Таши" not in gm.get(f"/character/{hid}").get_data(as_text=True), "переключатель «Таши» на владения не влияет")


# ---------------------------------------------------------------- загрузка из LSS: чего нет в файле
def doc(*paras):
    return {"value": {"data": {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": p}]} for p in paras]}}}


def hero(name, info, *prof):
    d = {"name": {"value": name}, "info": {k: {"value": v} for k, v in info.items()},
         "stats": {a: {"score": 12} for a in ("str", "dex", "con", "int", "wis", "cha")}, "skills": {}, "vitality": {},
         "text": {"prof": doc(*prof)}}
    return json.dumps({"tags": [], "data": json.dumps(d, ensure_ascii=False), "jsonType": "character", "version": "2"}, ensure_ascii=False)


FIRB = {"charClass": "Друид", "level": 1, "race": "Фирболг"}


def absent(*prof):
    return {r_["name"]: r_["drop"] for r_ in L.build(L.read_file(hero("Мох", FIRB, *prof))[0], A.clean_character_data)["report"]["absent"]}


ok(absent("Языки: Общий, Эльфийский, Сильванский") == {"Великаний": True}, "есть другой язык вместо великаньего — предлагается убрать; тайный друидический не спрашивается")
ok(absent("Языки: Общий, Эльфийский, Кобольдский") == {"Великаний": True}, "незнакомый язык — тоже")
ok(absent("Языки: Общий, Эльфийский") == {"Великаний": False}, "взамен ничего нет — по умолчанию остаётся")
ok(absent("Языки: Сильванский") == {"Общий": True, "Эльфийский": False, "Великаний": False}, "убирается не больше, чем есть взамен")
ok(absent("Языки: Общий, Эльфийский, Великаний") == {} and absent("Доспехи: щиты") == {}, "всё на месте или языков в файле нет — вопроса нет")
ok(absent("Инструменты: воровские инструменты")["Набор травника"] is False, "инструмент класса спрашивается, но сам не убирается")


def fields(page_):
    return {html.unescape(m.group(1)): html.unescape(m.group(2)) for m in re.finditer(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', page_)}


def load(c, name, change=None, *prof):
    pg = c.post("/character/import-lss", data={"csrf_token": c.t, "payload": hero(name, FIRB, *prof)}).get_data(as_text=True)
    f = dict(fields(pg), csrf_token=c.t, campaign_id=str(cid), **(change or {}))
    r_ = c.post("/character/import-lss/create", data=f)
    return pg, int(re.search(r"/character/(\d+)", r_.headers["Location"]).group(1))


pg, h1 = load(gm, "Лист", None, "Языки: Общий, Эльфийский, Сильванский")
ok("Есть по правилам, но нет в файле: 1" in pg and "Убрать у героя" in pg, "в предпросмотре — вопрос о великаньем")
d1 = data_of(h1)
own1 = P.resolve(d1)["owned"]
ok(d1["proficiency_removed"] == ["language:giant"] and "language:sylvan" in own1 and "language:giant" not in own1, "герой загружен как в файле")
ok(q("SELECT 1 FROM rule_allowances WHERE character_id = ? AND text LIKE 'Убраны%'", (h1,)), "загружал Мастер — это его решение")
ok(d1["proficiency_removed_gm"] == ["language:giant"], "и вернуть убранное игрок сможет только через него")
pg, h2 = load(pl, "Корень", {"x0": "keep"}, "Языки: Общий, Эльфийский, Сильванский")
ok("proficiency_removed" not in data_of(h2) and "language:giant" in P.resolve(data_of(h2))["owned"], "«Оставить» — великаний у героя")
pg, h3 = load(pl, "Пень", {"x0-k": "language:common", "x0": "drop"}, "Языки: Общий, Эльфийский, Сильванский")
ok("proficiency_removed" not in data_of(h3), "чужое из формы не убирается")

print("ALL OK")
