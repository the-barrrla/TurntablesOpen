"""Краткие пересказы умений (turntables/briefs.py): есть у каждого умения, числа героя подставляются, правка Мастера
действует везде и у всех, «Сбросить» возвращает готовый текст, игроку правка закрыта."""
import re
from common import *
import seed
from turntables import briefs, classes_data as CD, dnd_data as D

pl, gm = client("pl"), seed.gm

# --- пересказ есть у всего, скобки разбираются, после подстановки их не остаётся ---
with A.app.app_context():
    reg = briefs.registry()
    ok(len(reg) > 2000, f"пересказы на всё: классы, расы, черты, варианты, предыстории ({len(reg)})")
    left = [k for k in reg if "{" in (briefs.text(k) or "") or "}" in (briefs.text(k) or "")]
    ok(not left, f"в справочнике скобок не видно ({left[:3]})")
    empty = [k for k in reg if k.startswith("c:") and not briefs.text(k)]
    ok(not empty, f"у каждого умения класса есть пересказ ({empty[:3]})")
    bad = []
    for c in D.CLASSES:
        for s in [None] + [x["id"] for x in c["subclasses"]]:
            for lvl in (3, 20):
                calc = D.compute({"class": c["id"], "subclass": s, "race": "human", "subrace": "standard", "level": lvl,
                                  "abilities_base": {a: 14 for a in D.ABILITY_IDS}})
                nums = briefs.numbers(calc)
                bad += [(c["id"], s, f[1]) for f in CD.features_up_to(c["id"], s, lvl)
                        if re.search(r"[{}]|None", briefs.text(briefs.key_class(c["id"], s if f in (CD.SUBFEATURES.get((c["id"], s)) or []) else None, f[0], f[1]), nums) or "")]
    ok(not bad, f"числа подставляются на 3 и 20 уровне у всех классов и подклассов ({bad[:3]})")

# --- правка Мастера ---
bard = seed.char("Певец", seed.uid["pl"], {"class": "bard", "subclass": "eloquence", "race": "tiefling", "level": 5,
                                           "abilities_base": {"str": 10, "dex": 14, "con": 12, "int": 10, "wis": 10, "cha": 16}})
key = briefs.key_class("bard", None, 1, "Вдохновение барда")
j = gm.get("/brief", query_string={"key": key, "char": bard}).get_json()
ok(j["name"] == "Вдохновение барда" and "к8" in j["text"] and "{кость вдохновения}" in j["tpl"] and not j["edited"], f"окно правки: слова в скобках и числа героя ({j['text']})")
ok({"t": "кость вдохновения", "v": "к8"} in j["tokens"] and not any(t["t"] == "кость превосходства" for t in j["tokens"]),
   "кнопки «Вставить число героя» — только то, что у героя есть")
ok(gm.post("/brief/preview", data={"csrf_token": gm.t, "key": key, "char": bard, "text": "Проба {кость вдохновения}"}).get_json()["text"] == "Проба к8", "предпросмотр")
ok(pl.get("/brief", query_string={"key": key}).status_code == 403 and pl.post("/brief", data={"csrf_token": pl.t, "key": key, "text": "взлом"}).status_code == 403,
   "игроку правка закрыта")
ok(gm.post("/brief", data={"csrf_token": gm.t, "key": key, "char": bard, "text": "Дать {кость вдохновения} другу."}).get_json()["text"] == "Дать к8 другу.", "правка сохраняется")
for who, url, what in ((pl, f"/character/{bard}", "лист героя"), (pl, f"/character/{bard}/skills", "страница «Умения»"), (pl, f"/character/{bard}/print", "печатный лист")):
    ok("Дать к8 другу." in who.get(url).get_data(as_text=True), f"правка видна: {what}")
ok("Дать" in gm.get("/ref/classes/bard").get_data(as_text=True), "правка видна: справочник")
page = pl.get(f"/character/{bard}").get_data(as_text=True)
ok("data-brief-edit" not in page and "briefs.js" not in page, "у игрока карандаша нет")
ok(f'data-brief-edit="{key}"' in gm.get(f"/character/{bard}").get_data(as_text=True), "у Мастера карандаш есть")
race = gm.get("/ref/races/tiefling").get_data(as_text=True)
ok("Кратко:" in race and "Кратко:" not in pl.get("/ref/races/tiefling").get_data(as_text=True), "пересказы расы в справочнике — только Мастеру")
r = gm.post("/brief", data={"csrf_token": gm.t, "key": key, "text": ""}).get_json()
ok(not r["edited"] and q("SELECT COUNT(*) n FROM brief_edits WHERE text != ''")[0]["n"] == 0 and "Дать к8" not in pl.get(f"/character/{bard}").get_data(as_text=True), "пустой текст возвращает готовый")
ok(gm.get("/brief", query_string={"key": "c:нет:1:Нет"}).status_code == 404, "незнакомый ключ — 404")
print("ALL OK")
