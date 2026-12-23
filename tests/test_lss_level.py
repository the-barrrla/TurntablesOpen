"""Герой из LSS не того уровня, с которого начинает кампания: выбор до создания, повышение до стартового, понижение. Герои выдуманные."""
import json
import re
from common import *
import seed

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = seed.cid


def lss(name, cls, level, stats, **info):
    d = {"name": {"value": name}, "info": {k: {"value": v} for k, v in {"charClass": cls, "level": level, "race": "Лесной эльф", "background": "Мудрец", **info}.items()},
         "subInfo": {}, "stats": {a: {"score": v} for a, v in stats.items()}, "skills": {}, "vitality": {}, "weaponsList": [], "coins": {}, "text": {}}
    return json.dumps({"tags": [], "disabledBlocks": {}, "spells": {"mode": "cards", "prepared": [], "book": []}, "data": json.dumps(d, ensure_ascii=False),
                       "jsonType": "character", "version": "2"}, ensure_ascii=False)


STATS = {"str": 16, "dex": 14, "con": 14, "int": 10, "wis": 12, "cha": 8}
FIVE = lss("Пробный Пятый", "Воин", 5, STATS, charSubclass="Чемпион")
NINE = lss("Пробный Девятый", "Воин", 9, STATS, charSubclass="Чемпион")
FOUR_ONE = lss("Пробный Двойной", "Воин 4 / Плут 1", 5, STATS)


def camp(level, **kw):
    x("UPDATE campaigns SET start_level = ? WHERE id = ?", (level, cid))
    for k, v in kw.items():
        x(f"UPDATE campaigns SET {k} = ? WHERE id = ?", (v, cid))
    A._PROBLEM_CACHE.clear()


def show(who, payload):
    return who.post("/character/import-lss", data={"csrf_token": who.t, "campaign": cid, "payload": payload}).get_data(as_text=True)


def create(who, payload, **kw):
    r = who.post("/character/import-lss/create", data={"csrf_token": who.t, "campaign_id": cid, "payload": payload, "rk": f"lv{q('SELECT COUNT(*) c FROM characters')[0]['c']}-{len(kw)}", **kw})
    assert r.status_code == 302, (r.status_code, re.findall(r'class="field-err[^>]*>(.*?)</p>', r.get_data(as_text=True), re.S))
    return r, q("SELECT * FROM characters ORDER BY id DESC LIMIT 1")[0]


def data(ch):
    return json.loads(q("SELECT data FROM characters WHERE id = ?", (ch["id"],))[0]["data"])


def waits(ch):
    return q("SELECT * FROM levelups WHERE character_id = ? AND status = 'pending'", (ch["id"],))


def block(html):
    m = re.search(rf'<section class="card lss-unk lss-level"[^>]*data-lss-level="{cid}".*?</section>', html, re.S)
    return m.group(0) if m else ""


# ---------- до создания ----------
camp(8)
b = block(show(pl, FIVE))
ok("Повысить до 8" in b and "Оставить 5" in b and 'value="up"' in b and "5 → 6 → 7 → 8" in b, "герой 5 уровня, кампания с 8: предложено повысить, путь по уровням назван")
b = block(show(pl, NINE))
ok("Понизить до 8" in b and "Оставить 9" in b and 'value="keep"' in b, "герой 9 уровня: по умолчанию остаётся, понизить можно")
ok(not block(show(gm, NINE)) and not block(show(gm, FIVE)), "Мастеру ничего не предлагают: предела у него нет")
camp(5)
ok(not block(show(pl, FIVE)), "уровни совпали — вопроса нет")

# ---------- повысить ----------
camp(8)
r, ch = create(pl, FIVE, **{f"lv{cid}": "up"})
w = waits(ch)
ok(data(ch)["level"] == 5 and ch["approval"] == "draft" and len(w) == 1 and w[0]["target"] == 8 and r.headers["Location"].endswith(f"/levelup/{w[0]['id']}"), "«Повысить»: герой создан как в файле, открыто первое повышение")
# боевой стиль в файле не назван — его спросят на первом же повышении
for n, form in ((6, {"asi_mode": "plus2", "a1": "str", "pick:fstyle": "defense"}), (7, {}), (8, {"asi_mode": "plus11", "a1": "str", "a2": "con"})):
    r = pl.post(f"/levelup/{waits(ch)[0]['id']}", data={"csrf_token": pl.t, "hp_mode": "avg", "rules_ack": "1", **form})
    assert r.status_code == 302, (n, r.status_code)
d = data(ch)
ok(d["level"] == 8 and not waits(ch) and d["asi_picks"]["fighter:4"] == {"m": "old"} and d["asi_picks"]["fighter:8"]["m"] == "11", "прошли до 8: 4 уровень учтён в числах файла, 6 и 8 выбраны")
ok(d["abilities_extra"]["str"] == 3 and d["abilities_extra"]["con"] == 1, "прибавки новых уровней — к числам из файла")

# ---------- оставить ----------
_, ch = create(pl, FIVE, **{f"lv{cid}": "keep"})
page = gm.get(f"/character/{ch['id']}").get_data(as_text=True)
ok(data(ch)["level"] == 5 and not waits(ch) and 'id="level-start"' in page and "Уровень героя ниже стартового" in page, "«Оставить»: 5 уровень, Мастер видит разрыв при согласовании")
_, ch = create(pl, FIVE)
ok(data(ch)["level"] == 5 and not waits(ch), "без ответа (старая страница) уровень из файла не меняется")

# ---------- выше ----------
_, ch = create(pl, NINE, **{f"lv{cid}": "keep"})
ok(data(ch)["level"] == 9 and "Уровень героя выше стартового" in gm.get(f"/character/{ch['id']}").get_data(as_text=True), "выше стартового и «Оставить»: молча не понижен, Мастер видит")
_, ch = create(pl, NINE, **{f"lv{cid}": "down"})
note = q("SELECT note FROM character_revisions WHERE character_id = ?", (ch["id"],))[0]["note"]
ok(data(ch)["level"] == 8 and "9 → 8" in note and "остались" not in note, "«Понизить»: 8 уровень, в истории сказано")
_, ch = create(pl, NINE, **{f"lv{cid}": "up"})
ok(data(ch)["level"] == 9 and not waits(ch), "чужой ответ («повысить» героя выше стартового) ничего не делает")
camp(3)
b = block(show(pl, NINE))
ok("со снятых уровней (3)" in b, "понижение до 3: повышения 4, 6 и 8 уровня уже в числах файла — сказано заранее")
_, ch = create(pl, NINE, **{f"lv{cid}": "down"})
d = data(ch)
ok(d["level"] == 3 and d["asi_picks"] == {} and "остались в числах" in q("SELECT note FROM character_revisions WHERE character_id = ?", (ch["id"],))[0]["note"], "и записано в историю героя")

# ---------- мультикласс и Мастер ----------
camp(6, multiclass="free")
b = block(show(pl, FOUR_ONE))
ok("Повысить до 6" in b, "мультикласс из файла: уровень героя — сумма классов")
_, ch = create(pl, FOUR_ONE, **{f"lv{cid}": "up"})
pl.post(f"/levelup/{waits(ch)[0]['id']}", data={"csrf_token": pl.t, "as": "rogue", "hp_mode": "avg", "pick:fstyle": "defense", "defer_choices": "1", "rules_ack": "1"})
d = data(ch)
ok(d["level"] == 6 and sorted(d["class_path"]) == ["fighter"] * 4 + ["rogue"] * 2 and not waits(ch), "растёт выбранный класс")
_, ch = create(gm, NINE, **{f"lv{cid}": "down"})
ok(data(ch)["level"] == 9 and ch["approval"] == "approved", "Мастер загрузил героя 9 уровня — как в файле, согласован")
print("ALL OK")
