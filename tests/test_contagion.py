"""«Заражение» (turntables/contagion.py): отравление, счёт спасбросков до трёх, болезнь на 7 дней и чем она лечится."""
import json

from common import *
import seed  # noqa: F401
import app as A
from turntables import contagion as C, marks as M, tracker as T

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
F = {"X-Requested-With": "fetch"}
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": 1, "hp_mode": "avg"}, {"enemy_pick": "Зомби", "enemy_count": 1, "hp_mode": "avg"}])})
rows = q("SELECT * FROM combatants ORDER BY id")
for n, r in enumerate(rows):
    x("UPDATE combatants SET initiative = ? WHERE id = ?", (20 - n, r["id"]))
gob, zom = [r["id"] for r in rows if r["kind"] == "enemy"]
hero = next(r["id"] for r in rows if r["kind"] == "pc")
x("UPDATE combatants SET hp = 60, hp_max = 60 WHERE kind = 'enemy'")
en = lambda i: T.normalize(json.loads(q("SELECT state FROM combatants WHERE id = ?", (i,))[0]["state"] or "{}"))
pc = lambda: T.normalize(json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (torin,))[0]["data"]))
conds = lambda st: {c["key"] for c in st["conditions"]}
mark = lambda st, sp="contagion": next((m for m in st["marks"] if m.get("sp") == sp), None)
last = lambda n=3: " | ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,)))


def cast(spell, to, by=f"en:{zom}", **kw):
    d = {"csrf_token": gm.t, "actor": by, "type": "spell", "src_sel": f"src-spell={spell}", "desc": spell, "econ": "", "effect": "none", "amount": "", "target": to}
    ok(gm.post(f"/campaign/{cid}/action", data=dict(d, **kw)).status_code == 302, f"{spell} записано")


def turn():
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})


def answer(res, tries=4):
    """Крутит ходы, пока не спросят спасбросок, и отвечает."""
    for _ in range(tries):
        p = next((p for p in json.loads(q("SELECT events FROM combats")[0]["events"] or "[]") if p["type"] == "save"), None)
        if p:
            text = A.prompt_text(p)
            gm.post(f"/campaign/{cid}/combat/prompt", data={"csrf_token": gm.t, "pid": p["id"], "result": res, "roll": "5", "total": "7"})
            return text
        turn()
    raise AssertionError("спасбросок не спросили")


EN = f"en:{gob}"
page = gm.get(f"/campaign/{cid}/action?actor=en:{zom}").get_data(as_text=True)
ok('name="contagion"' in page and "Слепотуха" in page and "Склизкая смерть" in page and '"ills": true' in page, "в окне действия шесть болезней на выбор")

# ---------- три провала ----------
cast("contagion", EN, contagion="flesh", cond_save_dc="15")
st = en(gob)
ok(conds(st) == {"poisoned"} and mark(st, "contagion-try")["t"].startswith("Заражение — успехов 0, провалов 0"), f"цель отравлена, счёт начат: {st['marks']}")
text = answer("fail")
ok("«Заражение»: успехов 0, провалов 0" in text and "Сл 15" in text, f"спасбросок говорит, что считается: {text}")
answer("ok")
answer("fail")
ok(conds(en(gob)) == {"poisoned"} and "успехов 1, провалов 2" in last(), f"счёт идёт {last(1)}")
answer("fail")
st = en(gob)
ok(not conds(st) and mark(st) and not mark(st, "contagion-try") and mark(st)["t"].startswith("Гниение плоти"), f"третий провал: отравление ушло, болезнь осталась {st['marks']}")
ok(mark(st)["mins"] == 7 * 1440, "срок — 7 дней")
with A.app.test_request_context():
    d = A.target_damage(cid, EN, [{"n": 7, "dt": "slash", "dts": ["slash"], "ru": "рубящий"}], False)
ok(d["total"] == 14 and d["mod"] == "v", f"«Гниение плоти»: уязвимость ко всему урону {d}")
cast("lesser-restoration", EN, restore="disease")
ok(not en(gob)["marks"] and "болезнь снята" in last(), "«Малое восстановление» снимает её и с существа")

# ---------- три успеха и снятое отравление ----------
cast("contagion", EN, contagion="slimy", cond_save_dc="15")
for _ in range(3):
    answer("ok")
ok(not en(gob)["conditions"] and not en(gob)["marks"] and "закончилось" in last(), "три успеха — всё прошло")
cast("contagion", EN, contagion="slimy", cond_save_dc="15")
cast("lesser-restoration", EN, restore="poisoned")
ok(not en(gob)["conditions"] and not en(gob)["marks"], "сняли отравление — считать больше нечего")

# ---------- нежить не травится ----------
cast("contagion", f"en:{zom}", by=EN, contagion="slimy", cond_save_dc="15")
ok(not conds(en(zom)) and not en(zom)["marks"] and "иммунитет" in last(), f"зомби к отравлению невосприимчив {last(1)}")

# ---------- «Склизкая смерть»: урон ошеломляет до конца своего хода ----------
cast("contagion", EN, contagion="slimy", cond_save_dc="15")
for _ in range(3):
    answer("fail")
for _ in range(3):          # ход зомби: бьют не в ход гоблина
    c = q("SELECT turn FROM combats")[0]["turn"]
    if [r["id"] for r in sorted(q("SELECT * FROM combatants"), key=lambda r: -r["initiative"])][c] == zom:
        break
    turn()
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{zom}", "type": "other", "desc": "удар", "econ": "", "effect": "damage", "amount": "4", "target": EN})
ok(conds(en(gob)) == {"stunned"}, f"урон ошеломил: {en(gob)['conditions']}")
seen = []
for _ in range(4):
    turn()
    order = [r["id"] for r in sorted(q("SELECT * FROM combatants"), key=lambda r: -r["initiative"])]
    seen.append((order[q("SELECT turn FROM combats")[0]["turn"]] == gob, "stunned" in conds(en(gob))))
i = next(k for k, s in enumerate(seen) if s[0])
ok(all(s[1] for s in seen[:i + 1]) and not seen[i + 1][1], f"держится весь его ход и кончается вместе с ним: {seen}")

# ---------- герой ----------
HK = f"pc:{torin}"
cast("contagion", HK, contagion="blinding", cond_save_dc="15")
for _ in range(3):
    answer("fail")
st = pc()
ok(conds(st) == {"blinded"} and mark(st)["cnd"] == "blinded", f"«Слепотуха»: слепота держится на болезни {st['conditions']}")
adv, dis = M.roll_flags(st["marks"], "sv:wis")
ok(dis == ["Слепотуха"] and not M.roll_flags(st["marks"], "sv:con")[1], "помеха — только на Мудрость")
w = gm.get(f"/campaign/{cid}/afflictions?view=now", headers=F).get_data(as_text=True)
ok("Слепотуха" in w, "в «Недугах» Мастера она есть")
m = mark(st)
gm.post(f"/campaign/{cid}/afflictions/cure", data={"csrf_token": gm.t, "item": f"mark:{torin}:{m['id']}", "tv": "1"}, headers=F)
ok(not conds(pc()) and not mark(pc()), "«Вылечить» снимает и слепоту")
ok(M.attack_flags([{"k": "spell", "t": "Грязевая лихорадка — …", "rf": C.ILLS["filth"][2]["rf"]}], True, False, "str") == [("dis", "Грязевая лихорадка")]
   and not M.attack_flags([{"k": "spell", "rf": C.ILLS["filth"][2]["rf"]}], True, False, "dex"), "помеха на атаки — только от Силы")

# ---------- «Наложение рук» и «Полное исцеление» ----------
cast("contagion", HK, contagion="blinding", cond_save_dc="15")
cast("heal", HK, effect="heal", amount="70")
ok(not conds(pc()) and not mark(pc(), "contagion-try") and "Заражение" not in " ".join(m["t"] for m in pc()["marks"]), "«Полное исцеление» обрывает и начатое «Заражение»")
print("ALL OK")
