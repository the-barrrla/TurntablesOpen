"""Архетипы homebrew в настройке книг кампании (turntables/book_rules.py): по умолчанию выключены, включаются книгой, по одному
и всей группой; герой с выключенным архетипом ничего не теряет. И «Плут: Тень» с «Вестником несчастья» в бою."""
import json
import os
import re
import sys

from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import book_rules as B
from turntables import dnd_data as D
from turntables import homebrew_archetypes as HA
from turntables import subclasses_data as S_
seed.free_sheets()

gm, pl, cid = seed.gm, client("pl", create=False), seed.cid
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
ALL = [s["id"] for b in B.hb_page() for s in b["subs"]]
SGEH = [s["id"] for b in B.hb_page() if b["id"] == "hb-sgeh" for s in b["subs"]]
stored = lambda: json.loads(q("SELECT books_off FROM campaigns WHERE id = ?", (cid,))[0]["books_off"] or "{}")      # noqa: E731
text = lambda r: r.get_data(as_text=True)      # noqa: E731


def rules():
    with A.app.test_request_context():
        return A.campaign_rules(cid)


def save(on, shown=None, **more):
    p = B.page()
    items = {k: [i["id"] for i in p["rb_items"] if i["kind"] == k] for k in ("race", "sub", "bg", "feat")}
    books = [b["id"] for k in ("rb_books", "rb_fan") for b in p[k]]
    form = {"csrf_token": gm.t, "name": "Тест", "status": "current", "number": "1", "method": ["standard", "manual"], "feat_on": ["1", "4"], "tce_optional": "1",
            "book_rules": "1", "rb_book_shown": " ".join(books), "rb_book": books, "rb_hb_shown": " ".join(ALL if shown is None else shown), "rb_hb": list(on)}
    for k, ids in items.items():
        form.update({f"rb_{k}_shown": " ".join(ids), f"rb_{k}": ids})
    assert gm.post(f"/campaign/{cid}/edit", data=dict(form, **more)).status_code == 302
    A._PROBLEM_CACHE.clear()


def put(**data):
    base = {"race": "human", "subrace": "standard", "background": "sage", "abilities_base": {"str": 10, "dex": 16, "con": 13, "int": 12, "wis": 12, "cha": 16}}
    x("UPDATE characters SET data = ?, updated_at = ? WHERE id = ?", (json.dumps(dict(base, **data)), A.now() + str(data), hero))
    A._PROBLEM_CACHE.clear()


# ---------------------------------------------------------------- переключатели
ok(rules()["subs_banned"] == set(ALL) and not rules()["subs_closed"], f"по умолчанию все {len(ALL)} архетипов выключены, а книжные подклассы открыты")
ok("под запретом" not in text(gm.get("/")) and B.notes(rules()) == "", "выключенные по умолчанию не считаются запретами Мастера")
page = text(gm.get(f"/campaign/{cid}/edit"))
ok(page.count('name="rb_hb" value') == len(ALL) and page.count("data-hb-book") >= len(B.hb_page()) and 'id="rb-hb-all"' in page,
   "настройка: каждая книга, каждый архетип и кнопка на всю группу")
ok(not re.search(r'name="rb_hb" value="[^"]*" checked', page) and "Дикая карта" in page, "и всё снято")
save([])
ok(q("SELECT books_off FROM campaigns WHERE id = ?", (cid,))[0]["books_off"] == "", "сохранили без перемен — в базе пусто")
save(["rogue/shadow"])
ok(stored()["hb"] == ["rogue/shadow"] and "rogue/shadow" not in rules()["subs_banned"] and "rogue/whisper" in rules()["subs_banned"], "включён один архетип")
ok("Архетипов homebrew: 1" in text(gm.get("/")) and "Плут: Тень" in B.notes(rules()), "панель Мастера и ширма называют включённое")
save(SGEH)
ok(stored()["hb"] == ["hb-sgeh"] and not set(SGEH) & rules()["subs_banned"], "все архетипы книги — книга хранится целиком")
save(ALL)
ok(set(stored()["hb"]) == {b["id"] for b in B.hb_page()} and not rules()["subs_banned"], "вся группа включена")
save([i for i in ALL if i != "rogue/shadow"])
ok("hb-sgeh" not in stored()["hb"] and rules()["subs_banned"] == {"rogue/shadow"}, "сняли один — остальные из книги остались")
save([], shown=["rogue/whisper"])
ok("rogue/whisper" in rules()["subs_banned"] and "rogue/wild_card" not in rules()["subs_banned"], "чего на странице не было, не меняется")
x("UPDATE campaigns SET books_off = ? WHERE id = ?", (json.dumps({"hb": ["hb-later"], "v": 2}), cid))
save([])
ok(stored()["hb"] == ["hb-later"], "книга, которой сейчас нет на сайте, из настройки не пропадает")
save(["rogue/shadow"])

# ---------------------------------------------------------------- конструктор, повышение, готовый герой
page = text(pl.get("/character/new"))
ok('"rogue/whisper"' in page and "subs_banned" in page, "конструктор знает, что выключено")
x("UPDATE campaigns SET start_level = 3 WHERE id = ?", (cid,))
new = {"race": "human", "subrace": "standard", "class": "rogue", "background": "sage", "abilities_base": {"str": 8, "dex": 15, "con": 13, "int": 12, "wis": 10, "cha": 14}, "ability_method": "standard"}
n = len(q("SELECT id FROM characters"))
post = lambda d: pl.post("/character/new", data={"csrf_token": pl.t, "name": "Проба", "campaign_id": cid, "data": json.dumps(d)})      # noqa: E731
r = post(dict(new, subclass="whisper"))
ok(len(q("SELECT id FROM characters")) == n and "Мастер выключил этот подкласс" in text(r), "выключенный архетип прямым запросом не проходит")
r = post(dict(new, subclass="shadow"))
ok(len(q("SELECT id FROM characters")) == n + 1, "включённый — герой создан")
put(**{"class": "rogue", "level": 2})
with A.app.test_request_context():
    A.session["uid"] = 1
    opts = {o["id"] for o in A.levelup_plan(A.get_character(hero))["sub_options"]}
ok("shadow" in opts and "whisper" not in opts and "thief" in opts, "повышение предлагает книжные и включённые")
put(**{"class": "rogue", "level": 9, "subclass": "whisper"})
with A.app.test_request_context():
    A.session["uid"] = 1
    ch = A.get_character(hero)
    bad = [p[0] if isinstance(p, (tuple, list)) else str(p) for p in A.character_problems(ch)]
    ok(ch["calc"]["subclass"]["name"] == "Шепчущий" and any("подкласс выключен Мастером: Шепчущий" in b for b in map(str, bad)), "у героя выключенный архетип остаётся, лист о нём говорит")
ok("Путь тени" in text(gm.get(f"/character/{hero}")), "и умения на листе работают")

# ---------------------------------------------------------------- бой
save(ALL)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
put(**{"class": "rogue", "level": 13, "subclass": "misfortune", "choices": {"hb_misfortune": ["unlucky", "coward", "sleepy", "drain"]}})
gun = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Короткий лук', 'weapon', 1, 2, ?, 0, ?)",
        (hero, json.dumps({"equipped": True, "srd": "shortbow", "damage": "1к6", "dtype": "колющий", "proficient": True}, ensure_ascii=False), A.now()))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [hero], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - i) for i, r in enumerate(rows)}, csrf_token=gm.t))
g1 = next(r["id"] for r in rows if r["kind"] == "enemy")
ME, GOB = f"pc:{hero}", f"en:{g1}"
st = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (hero,))[0]["data"] or "{}")      # noqa: E731
gst = lambda: json.loads(q("SELECT state FROM combatants WHERE id=?", (g1,))[0]["state"] or "{}")      # noqa: E731
left = lambda key: next(r_["cur"] for r_ in st()["resources"] if r_.get("key") == key)      # noqa: E731


def feature(name, key, econ, **kw):
    return pl.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl.t, "actor": ME, "type": "feature", "src_sel": f"src-feature={name}", "desc": name,
                                                         "econ": econ, "effect": "none", "mech_key": key}, **kw))


feature("Дурной глаз", "evil_eye", "bonus", gs_on="1", gs_ab="cha", gs_dc="16", target=[GOB])
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
for act in ("all_fail", "apply"):
    gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": act})
ok(any(m["t"] == "Дурной глаз" and m["rounds"] == 10 for m in gst()["marks"]), "Дурной глаз: провал спасброска ХАР — метка на минуту")
feature("Вестник неудач", "hex_unlucky", "free", target=[GOB])
hexed = next((m for m in gst()["marks"] if m.get("sp") == "hex_unlucky"), None)
ok(hexed and hexed["die"] == "к4" and hexed["neg"] == 1 and left("jinx") == 3, f"Проклятие неудачи: −к4 на цели, 2 единицы сглаза из 5 потрачены: {hexed}")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
feature("Вестник неудач", "hex_coward", "action", target=[GOB], cond="frightened", cond_dur="rounds", cond_rounds="10")      # как подставляет окно
ok(any(c["key"] == "frightened" for c in gst()["conditions"]) and left("jinx") == 1, "Проклятие трусости: испуг, ещё 2 единицы")

put(**{"class": "rogue", "level": 13, "subclass": "shadow"})
info = pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": ME, "target": GOB, "src": f"src-weapon={gun}", "d1": "19"}).get_json()
adds = {a["name"]: a for a in info["addons"]}
ok({"Зловещее проклятие: сбить с ног", "Зловещее проклятие: опутать", "Зловещее проклятие: ослепить"} <= set(adds), f"Тень: три варианта «Зловещего проклятия» после попадания: {sorted(adds)}")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
feature("Скольжение тени", "shadow_glide", "bonus", target=[ME])
glide = next((m for m in st()["marks"] if m.get("sp") == "shadow_glide"), None)
ok(glide and glide["rounds"] == 600 and glide["rf"] == "adv:sk:stealth", f"Скольжение тени: метка на час (с 9 уровня), Скрытность с преимуществом: {glide}")
# у каждого умения сказано, кто его считает: сайт, другое умение, никто (правило без чисел) или игрок — «просто текст» не проходит
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import homebrew_lists as HL      # noqa: E402
rows = [(f"{c}/{s['id']}", f[1], HL.tier(c, s["id"], f[1], dict(f[3], _slots=bool(s.get("caster")) and f[1] == "Использование заклинаний"))) for c in HA.PAGES for s in S_.SUBCLASSES[c] if s.get("hb") for f in s["features"]]
mute = [r[:2] for r in rows if not r[2]]
ok(not mute, f"нет умений без механики и без объяснения: {mute}")
said = {(k, n) for d in (HL.INSIDE, HL.PLAIN) for k, v in d.items() for n in v}
ok(said == {r[:2] for r in rows if r[2] in ("inside", "plain")}, f"в списках нет лишнего: {said - {r[:2] for r in rows if r[2] in ('inside', 'plain')}}")
print("ALL OK")
