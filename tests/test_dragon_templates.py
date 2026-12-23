"""Шаблоны драконов (turntables/dragon_templates.py): к кому применяются, переделка сходится с примерами Monster Manual
(синий драколич, молодой красный теневой дракон), страница шаблона, кнопка у дракона и сохранение своего врага."""
import json
import re

from common import *  # noqa: F401,F403
import seed  # noqa: F401

from turntables import bestiary as B
from turntables import combat_rules as CR
from turntables import dragon_templates as T

S = B.SRD_BY_ID
items = lambda v: sorted(T._items(v))  # noqa: E731

# ---------- к кому ----------
ok(T.eligible(S["adult-red-dragon"]) == ["dracolich", "shadow"] and T.eligible(S["ancient-topaz-dragon"]) == ["dracolich", "shadow"],
   "взрослый и древний истинный дракон — оба шаблона")
ok(T.eligible(S["young-red-dragon"]) == ["shadow"] and T.eligible(S["red-dragon-wyrmling"]) == ["shadow"] and T.eligible(S["red-greatwyrm"]) == ["shadow"],
   "молодой, вирмлинг и великий вирм — только теневой")
ok(not any(T.eligible(S[i]) for i in ("adult-blue-dracolich", "young-red-shadow-dragon", "wyvern", "pseudodragon", "dragon-turtle", "faerie-dragon-red")),
   "готовые драколич и теневой дракон, виверна, псевдодракон, черепаха, волшебный дракончик — без шаблонов")

# ---------- драколич сходится с примером книги ----------
d, ex = T.apply(S["adult-blue-dragon"], "dracolich"), S["adult-blue-dracolich"]
ok(d["name"] == ex["name"] and d["type_key"] == "undead" and d["type"] == "нежить", f"драколич: {d['name']}, нежить")
ok(items(d["res"]) == items(ex["res"]) and items(d["imm"]) == items(ex["imm"]) and items(d["cimm"]) == items(ex["cimm"]),
   "драколич: сопротивления и иммунитеты — как у примера")
ok({"Сопротивление магии", "Необычная природа"} <= {t["n"] for t in d["traits"]}, "драколич: сопротивление магии и необычная природа")
ok(not any(t["n"].startswith("Амфибия") for t in T.apply(S["adult-black-dragon"], "dracolich")["traits"]), "драколич теряет «Амфибию»")
ok(d["hp"] == S["adult-blue-dragon"]["hp"] and d["cr"] == S["adult-blue-dragon"]["cr"] and S["adult-blue-dragon"]["type_key"] == "dragon",
   "числа и опасность — от дракона, исходная запись не тронута")

# ---------- теневой дракон сходится с примером ----------
s, ex = T.apply(S["young-red-dragon"], "shadow"), S["young-red-shadow-dragon"]
ok(s["name"] == ex["name"] and items(s["res"]) == items(ex["res"]) and s["skills"] == ex["skills"], f"теневой: {s['name']}, некротика, Скрытность {s['skills']}")
ok({"Живая тень", "Скрытность в тени", "Чувствительность к солнечному свету"} <= {t["n"] for t in s["traits"]}, "теневой: три особенности")
act = {a["n"]: a["d"] for a in s["actions"]}
bite, breath = CR.parse_monster_attack(act["Укус"]), CR.parse_monster_save(act["Теневое дыхание (перезарядка 5–6)"])
ok("огн" not in act["Укус"] and "некротической" in act["Укус"] and bite, f"укус: некротика, атака читается — {bite}")
ok(breath and breath["dc"] == 17 and "тень" in act["Теневое дыхание (перезарядка 5–6)"], f"дыхание: некротика и тень, спасбросок читается — {breath}")
bronze = {a["n"]: a["d"] for a in T.apply(S["adult-bronze-dragon"], "shadow")["actions"]}
ok("Теневое дыхание" in bronze and "некротической" in bronze["Теневое дыхание"] and "тень" not in bronze["Отталкивающее дыхание"],
   "бронзовый: молния стала теневым дыханием, отталкивающее не тронуто")
ok(T.apply(S["red-dragon-wyrmling"], "shadow")["name"] == "Вирмлинг красного теневого дракона"
   and T.apply(S["red-greatwyrm"], "shadow")["name"] == "Великий красный теневой вирм", "названия вирмлинга и великого вирма")

# ---------- страницы ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
text = lambda r: r.get_data(as_text=True)  # noqa: E731
page = text(gm.get("/bestiary"))
ok("/bestiary/template/dracolich" in page and "/bestiary/template/shadow" in page, "в бестиарии ссылки на шаблоны")
tp = text(gm.get("/bestiary/template/dracolich"))
ok("Взрослый красный дракон" in tp and "Молодой красный дракон" not in tp and "tpl=dracolich" in tp and "adult-blue-dracolich" in tp,
   "страница драколича: взрослые драконы, пример из книги")
ok(gm.get("/bestiary/template/nope").status_code == 404 and pl.get("/bestiary/template/shadow").status_code in (302, 403), "чужой шаблон — 404, игроку закрыто")
card = text(gm.get("/bestiary/m/srd:adult-red-dragon"))
ok("Сделать драколичем" in card and "Сделать теневым драконом" in card, "у взрослого красного — обе кнопки")
ok("Сделать драколичем" not in text(gm.get("/bestiary/m/srd:young-red-dragon")) and "Шаблон «Драколич»" in text(gm.get("/bestiary/m/srd:adult-blue-dracolich")),
   "у молодого — нет драколича; у примера — ссылка на шаблон")
ok(gm.get("/bestiary/new?from=srd:young-red-dragon&tpl=dracolich").status_code == 404, "неподходящий шаблон — 404")
form = text(gm.get("/bestiary/new?from=srd:adult-red-dragon&tpl=dracolich"))
ok('value="Взрослый красный драколич"' in form and "Сопротивление магии" in form and "нежить" in form, "форма: драколич уже заполнен")

# ---------- сохранить своего и взять в бой ----------
f = {k: v for k, v in B.form_values(T.apply(S["adult-red-dragon"], "shadow")).items() if k != "ab"}
f.update({f"ab{i}": v for i, v in enumerate(S["adult-red-dragon"]["ab"])}, csrf_token=gm.t)
r = gm.post("/bestiary/new", data=f)
row = q("SELECT id, name, data FROM monsters ORDER BY id DESC LIMIT 1")[0]
d = json.loads(row["data"])
ok(r.status_code == 302 and row["name"] == "Взрослый красный теневой дракон" and "некротическая энергия" in str(d["res"])
   and any(a["n"].startswith("Теневое дыхание") for a in d["actions"]), "свой теневой дракон сохранён")
cid = seed.cid
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [],
                                         "enemies": json.dumps([{"enemy_pick": row["name"] + " ★", "enemy_count": "1", "hp_mode": "std"}], ensure_ascii=False)})
got = q("SELECT name, hp_max FROM combatants WHERE name LIKE '%теневой%'")
ok(got and got[0]["hp_max"] == S["adult-red-dragon"]["hp"], f"он в бою со своими хитами: {got}")
ok(re.search(r"Теневое дыхание", text(gm.get(f"/bestiary/m/my:{row['id']}"))), "карточка своего: теневое дыхание")
print("ALL OK")
