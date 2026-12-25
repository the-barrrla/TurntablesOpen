"""Архетипы homebrew и отдых: у каждого героя долгий и короткий отдых проходят, а выборы, которые меняют после отдыха, пишутся на лист."""
import json

from common import *
import seed  # noqa: F401
from turntables import dnd_data as D, inventory as I, subclasses_data as S

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
T = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
AB = {"str": 16, "dex": 14, "con": 14, "int": 16, "wis": 16, "cha": 16}
for name in ("Длинный меч", "Короткий лук", "Мушкет", "Кольчуга", "Щит"):
    f = I.catalog_form(name)
    if f:
        from werkzeug.datastructures import MultiDict
        n, k, qty, w, dt = I.clean_item(MultiDict([(a_, y) for a_, v in f.items() for y in (v if isinstance(v, list) else [v])]))
        x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, 0, '')", (T, n, k, qty or 1, w, json.dumps(dt, ensure_ascii=False)))
seen, done = [], {"rest": 0, "rows": 0, "put": 0}


def post(c, url, fetch=True, **data):
    return c.post(url, data={"csrf_token": c.t, **data}, headers={"X-Requested-With": "fetch"} if fetch else {})


def hero(cls, sub, lvl):
    """Герой с заполненными выборами: в каждом наборе — первые варианты из тех, что предложит сайт."""
    d = A.clean_character_data({"race": "human", "class": cls, "subclass": sub, "level": lvl, "abilities_base": AB, "abilities_extra": {}, "skills": ["insight", "religion"]})
    for _ in range(3):
        calc = D.compute(d)
        for s, slot in (calc.get("slots") or {}).items():
            got = (d.get("choices") or {}).get(s) or []
            if len(got) < (slot["n"] or 0):
                more = [o["id"] for o in A.pick_options(s, slot, calc, d) if o["id"] not in got][:slot["n"] - len(got)]
                d["choices"] = dict(d.get("choices") or {}, **{s: got + more})
        d = A.clean_character_data(d)
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), T))
    x("DELETE FROM character_state WHERE character_id=?", (T,))
    x("UPDATE rest_days SET status='done'")
    return D.compute(d)


def rest(who, kind, watch):
    r = post(gm, f"/campaign/{cid}/rest", False, kind=kind, pc=[str(T)], night="calm")
    if kind == "short":
        post(gm, f"/rest/{q('SELECT MAX(id) i FROM rests')[0]['i']}/close")
    done["rest"] += 1
    if r.status_code != 302:
        return seen.append(f"{who}: отдых — код {r.status_code}")
    day = next((r for r in pl.get("/live").get_json()["rest_days"] if r["short"] == (kind == "short")), None)
    for row in (day["todo"] + day["more"] if day else []):
        if row.get("id") not in watch or row.get("k") != "form" and not row.get("opts"):
            continue
        done["rows"] += 1
        for part in ([p["id"] for p in row["parts"]] if row.get("k") == "form" else [""]):
            opts = pl.get(day["url"] + "/list", query_string={"row": row["id"], "part": part}).get_json()["opts"] if row.get("k") == "form" else row["opts"]
            if not opts:
                seen.append(f"{who} «{row.get('n')}»: выбирать не из чего")
                continue
            want = str(opts[-1]["id"])
            r = post(pl, day["url"], do="set", row=row["id"], part=part, v=want)
            now = json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"]).get("choices", {}).get(row["id"])
            done["put"] += 1
            if r.status_code != 200 or watch[row["id"]] == "set" and want not in (now or []):
                seen.append(f"{who} «{row.get('n')}»: {want} не записалось, код {r.status_code}, на листе {now}")


from turntables import class_options as CO      # noqa: E402

AGAIN = {k for k, s in CO.OPTIONS.items() if s.get("again")}
met = set()
for cls, subs in S.SUBCLASSES.items():
    for sub in (s for s in subs if s.get("hb")):
        for lvl in (min(f[0] for f in sub["features"]), 20):
            calc = hero(cls, sub["id"], lvl)
            watch = {**{s: "set" for s in calc.get("slots") or {} if s in AGAIN}, **{t["key"]: "tag" for t in calc["fx"].get("tags") or []}}
            met |= set(watch) & AGAIN
            for kind in ("long", "short"):
                rest(f"{cls}/{sub['name']} {lvl} ({kind})", kind, watch)
for line in seen:
    print("  ✗", line)
print(f"отдыхов {done['rest']}, строк выбора {done['rows']}, записано выборов {done['put']}")
ok(not seen, "отдых проходит у каждого архетипа, выбор после отдыха пишется на лист")
ok(met >= {k for k in AGAIN if k.startswith("hb_")}, f"проверен каждый набор, который меняют после отдыха: не встретились {sorted({k for k in AGAIN if k.startswith('hb_')} - met)}")
# смена, которую даёт умение постарше: до его уровня окно отдыха её не предлагает
for cls, sub, key, lvl in (("bard", "adventurers", "hb_adventurer", 14), ("fighter", "renegade", "hb_gun_minor", 15), ("fighter", "living_crucible", "hb_mixture", 18)):
    seen_at = {}
    for lv in (lvl - 1, lvl):
        hero(cls, sub, lv)
        post(gm, f"/campaign/{cid}/rest", False, kind="long", pc=[str(T)], night="calm")
        day = next((r for r in pl.get("/live").get_json()["rest_days"] if not r["short"]), None)
        seen_at[lv] = any(r.get("id") == key for r in (day["todo"] + day["more"] if day else []))
    ok(seen_at == {lvl - 1: False, lvl: True}, f"{key}: смена после отдыха — с {lvl} уровня: {seen_at}")
print("ALL OK")
