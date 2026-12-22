"""«Рассечение» на поле: остаток урона предлагается только тем, до кого атакующий достаёт (5 фт., оружие с досягаемостью — 10),
без спрятанных фишек для игрока, с укрытием второй цели."""
from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
x("UPDATE campaigns SET combat_rules = ?, players_act = 1 WHERE id = ?", ('{"cleave": true}', cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})


def weapon(name, props):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'weapon', 1, 1, ?, 0, ?)",
             (torin, name, json.dumps({"equipped": True, "proficient": True, "damage": "1к10", "dtype": "колющий", "props": props}, ensure_ascii=False), A.now()))


sword, pike = weapon("Меч", []), weapon("Пика", ["reach"])
mid = new_field(gm, cid, "Арена", w=1400, h=980, name="Арена 20x14.png", publish=True)          # клетка 70 px
C = lambda cx, cy: {"x": cx * 70 + 35, "y": cy * 70 + 35}  # noqa: E731
(h,) = add(gm, mid, [["pc", torin]], **C(4, 5))
cells = {"рядом": (5, 5), "наискосок": (5, 6), "за клетку": (6, 4), "далеко": (12, 5), "засада": (3, 5)}
tok = {n: add(gm, mid, [["mon", "srd:goblin"]], **C(*c))[0] for n, c in cells.items()}
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([tok["засада"]]), hidden="1")
ok(J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h] + list(tok.values())))["ok"], "бой на поле начат")
key = {n: q("SELECT actor FROM vtt_tokens WHERE id=?", (t,))[0]["actor"] for n, t in tok.items()}
rows = q("SELECT * FROM combatants")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": "20" if r["kind"] == "pc" else "10" for r in rows}, csrf_token=gm.t))


def strike(c, w):
    x("UPDATE combatants SET hp=7, state='{}', defeated='' WHERE kind='enemy'")
    x("UPDATE combats SET events='[]'")
    ok(c.post(f"/campaign/{cid}/action", data={"csrf_token": c.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": f"src-weapon={w}", "econ": "free",
                                               "effect": "damage", "dtype": "колющий", "amount": "12", "crit": "", "target": key["рядом"]}).status_code == 302, "удар")
    p = [p for p in c.get("/live").get_json()["prompts"] if p["type"] == "cleave"]
    return p[0] if p else None


def who(p):
    return {t["key"]: t["ft"] for t in p["targets"]}


p = strike(pl, sword)
ok(p["left"] == 5 and who(p) == {key["наискосок"]: 5}, "меч: только тот, кто в 5 футах; дальних и спрятанного игрок не видит")
r = pl.post(f"/campaign/{cid}/cleave", data={"csrf_token": pl.t, "pid": p["pid"], "target": key["далеко"], "total": "25"}, headers=FETCH)
ok(r.status_code == 409, "до дальнего остаток не дотянуть и прямым запросом")
r = pl.post(f"/campaign/{cid}/cleave", data={"csrf_token": pl.t, "pid": p["pid"], "target": key["засада"], "total": "25"}, headers=FETCH)
ok(r.status_code == 409, "и до спрятанного")
r = pl.post(f"/campaign/{cid}/cleave", data={"csrf_token": pl.t, "pid": p["pid"], "target": key["наискосок"], "total": "25"}, headers=FETCH).get_json()
ok(r["ok"] and r["hit"] and q("SELECT hp FROM combatants WHERE id=?", (key["наискосок"][3:],))[0]["hp"] == 2, "сосед получил остаток")
ok(who(strike(pl, pike)) == {key["наискосок"]: 5, key["за клетку"]: 10}, "пика достаёт на 10 футов")
ok(set(who(strike(gm, sword))) == {key["наискосок"], key["засада"]}, "Мастер видит и спрятанного")
print("ALL OK")
