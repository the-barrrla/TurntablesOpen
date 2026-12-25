"""«Верхом» на чужом (NS-06): игрок сам садится только на своё и на простое существо; на героя другого игрока, чужого спутника
и НПС сажает Мастер, и такой скакун ходит сам — на своей инициативе, его двигает хозяин, действия ему не урезаны (по книге
разумное существо действует независимо). Ездовое животное слушается всадника и ходит на его инициативе, «пока вы скачете на
нём»: слез — вернулось на свою. Со страницы боя игрок на чужого и на спрятанного не сядет, имя спрятанного никуда не уходит."""
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # игрок pl
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # игрок pl2
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
guard = x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, companion, created_at, updated_at) VALUES (?, 'Борг', '{\"hp\": \"30\", \"ac\": \"13\"}', '[\"name\"]', 1, 1, ?, ?)",
          (cid, A.now(), A.now()))
mid = new_field(gm, cid, "Луг", w=1680, h=1120, name="Луг 24x16.png", publish=True)          # клетка 70 px
TOK = f"/map/{mid}/token"
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
B = lambda cx, cy: [cx * 70, cy * 70]  # noqa: E731  — середина большого существа: угол клетки
(h1,) = add(gm, mid, [["pc", torin]], *C(5, 5))
(h2,) = add(gm, mid, [["pc", elara]], *C(6, 5))
(nt,) = add(gm, mid, [["npc", guard]], *C(5, 6))
(horse,) = add(gm, mid, [["mon", "srd:riding-horse"]], *B(5, 4))
(sneak,) = add(gm, mid, [["mon", "srd:ogre"]], *B(15, 12))
J(gm, TOK, action="edit", ids=json.dumps([horse]), side="neutral")
J(gm, TOK, action="edit", ids=json.dumps([h1]), size="small")              # Торин — полурослик: герой обычного размера ему годится в скакуны
J(gm, TOK, action="edit", ids=json.dumps([sneak]), hidden="1", name="Скрытень-Убийца")
T = lambda c=gm: tokens(c, mid)  # noqa: E731
at = lambda i, c=gm: (T(c)[i]["x"], T(c)[i]["y"])  # noqa: E731


def act(c, action, tid, **kw):
    return J(c, TOK, action=action, ids=json.dumps([tid]), **kw)


def mv(c, tid, to):
    t = T(c)[tid]
    return J(c, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: list(to)}), path="[]", base=str(t["rev"]))


def off(tid):
    s = act(gm, "unseat", tid)["spots"][0]
    assert act(gm, "unseat", tid, x=s[0], y=s[1])["ok"]


# ---------------- поле, вне боя ----------------
r = act(pl, "seat", h1, on=h2)
ok(r["ok"] is False and r["code"] == "ask_gm" and "on" not in T()[h1], f"игрок на героя другого игрока сам не сядет: {r.get('error')}")
r = act(pl, "seat", h1, on=nt)
ok(r["ok"] is False and r["code"] == "ask_gm", "и на НПС Мастера тоже")
ok(act(pl, "seat", h1, on=horse)["ok"] and T(pl)[horse].get("own"), "на лошадь садится сам и правит ею, как раньше")
off(h1)
ok(act(gm, "seat", h1, on=h2)["ok"] and T()[h1].get("on") == h2, "на героя другого игрока сажает Мастер")
ok(T()[h1].get("self") and not T(pl)[h2].get("own") and not T(pl)[h2].get("mine"), "такой скакун ходит сам: игрок всадника им не правит")
ok(mv(pl, h2, C(12, 9))["code"] == "foreign" and mv(pl, h1, C(12, 9))["code"] == "foreign" and at(h2) == tuple(C(6, 5)),
   "игрок всадника не двигает чужого героя ни за его фишку, ни за свою")
ok(mv(pl2, h2, C(7, 5))["ok"] and at(h2) == tuple(C(7, 5)) and at(h1) == at(h2), "хозяин идёт сам, всадник едет с ним")
off(h1)
ok(act(gm, "seat", h1, on=nt)["ok"] and T()[h1].get("self"), "НПС под седлом у Мастера — тоже сам по себе")
off(h1)

# ---------------- поле, бой ----------------
for tid, to in ((h1, C(5, 5)), (h2, C(6, 5))):
    assert J(gm, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: to}), path="[]", base=str(T()[tid]["rev"]), free="1")["ok"]
ok(J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, nt, horse, sneak]))["ok"], "бой на поле: два героя, НПС, лошадь и спрятанный враг")
R = lambda: {r["name"]: r for r in q("SELECT * FROM combatants")}  # noqa: E731
E = lambda n: json.loads(R()[n]["extra"] or "{}")  # noqa: E731
HN = next(n for n in R() if "лошадь" in n.lower())
SN = next(n for n in R() if n not in ("Торин", "Элара", "Борг", HN))
rows = {n: r["id"] for n, r in R().items()}
INI = {"Торин": 10, "Элара": 18, "Борг": 14, HN: 5, SN: 21}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{rows[n]}": str(v) for n, v in INI.items()}, csrf_token=gm.t))
ini = lambda n: R()[n]["initiative"]  # noqa: E731
order = lambda: [r["name"] for r in ask(lambda: A.combat_order(q("SELECT id FROM combats")[0]["id"]))]  # noqa: E731


def ask(fn):
    with A.app.test_request_context():
        return fn()


for _ in range(8):          # ход — Торина: в бою игрок садится только в свой ход
    if ask(lambda: A.combat_order(q("SELECT id FROM combats")[0]["id"])[q("SELECT turn FROM combats")[0]["turn"]]["name"]) == "Торин":
        break
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(act(pl, "seat", h1, on=h2)["code"] == "ask_gm", "в бою игрок на чужого героя тоже не сядет")
ok(act(gm, "seat", h1, on=h2)["ok"], "Мастер сажает Торина на Элару в бою")
ok(ini("Элара") == 18 and E("Элара").get("self") and "after" not in E("Элара") and not ask(lambda: A.steered(E("Элара"))),
   f"Элара под седлом остаётся на своей инициативе и ходит сама: {ini('Элара')} {E('Элара')}")
ok(order().index("Элара") < order().index("Торин"), "порядок ходов прежний: Элара раньше Торина")
act(gm, "saddle", h1, what="self", on="0")
ok(ini("Элара") == 10 and E("Элара")["after"] == rows["Торин"] and ask(lambda: A.steered(E("Элара"))), "Мастер решил иначе — слушается всадника: ходит за ним, на его инициативе")
act(gm, "saddle", h1, what="self", on="1")
ok(ini("Элара") == 18 and "after" not in E("Элара"), "снова сама — вернулась на своё место в порядке ходов")
off(h1)
ok(ini("Элара") == 18 and not {"rider", "self", "after", "ini0"} & set(E("Элара")) and "mount" not in E("Торин"), "слез — у Элары ничего не осталось от седла")
assert J(gm, TOK, action="move", ids=json.dumps([h1]), to=json.dumps({h1: C(5, 5)}), path="[]", base=str(T()[h1]["rev"]), free="1")["ok"]
ok(act(gm, "seat", h1, on=horse)["ok"] and ini(HN) == 10 and E(HN)["after"] == rows["Торин"] and not E(HN).get("self"),
   "лошадь слушается всадника: ходит на его инициативе")
off(h1)
ok(ini(HN) == 5 and not {"rider", "after", "ini0"} & set(E(HN)), f"слез — лошадь вернулась на свою инициативу: {ini(HN)}")

# ---------------- страница боя ----------------
MOUNT = f"/campaign/{cid}/combat/mount"
mount = lambda c, who, on, action="mount": c.post(MOUNT, data={"csrf_token": c.t, "cb": rows[who], "action": action, "mount": on}, headers=FETCH)  # noqa: E731
ok(mount(pl, "Торин", rows["Элара"]).status_code == 403 and ini("Элара") == 18 and "rider" not in E("Элара"), "со страницы боя игрок на чужого героя не сядет, инициатива Элары цела")
ok(mount(pl, "Торин", rows["Борг"]).status_code == 403 and mount(pl, "Торин", rows[HN]).status_code == 403, "ни на НПС Мастера, ни на существо: там сажает Мастер (сам — на поле)")
ok(mount(pl, "Торин", rows[SN]).status_code == mount(pl, "Торин", 999999).status_code == 404 and "mount" not in E("Торин"),
   "спрятанный враг для игрока — как несуществующий")
ok(mount(pl2, "Торин", rows["Элара"]).status_code == 403, "чужого героя верхом не посадить")
page = lambda c, url: c.get(url).get_data(as_text=True)  # noqa: E731
seen = lambda c: page(c, f"/campaign/{cid}/party") + page(c, f"/campaign/{cid}/combat") + text_of(c.get(f"/api/player/campaigns/{cid}/combat")) + " | ".join(  # noqa: E731
    r["text"] for r in q("SELECT text FROM log_entries WHERE campaign_id = ? AND gm_only = 0", (cid,)))
ok(mount(gm, "Торин", rows[SN]).status_code == 200 and E("Торин").get("mount") == rows[SN], "Мастер сажает Торина на спрятанного")
ok("Скрытень" not in seen(pl2) and "Верхом на: Кто-то" in seen(pl2), "игрокам спрятанный скакун не назван ни в метке, ни в логе")
ok(q("SELECT 1 FROM log_entries WHERE gm_only = 1 AND text LIKE '%садится верхом на: Скрытень-Убийца%'"), "Мастеру записано, на кого")
ok(mount(gm, "Элара", rows[SN]).status_code == 200 and "mount" not in E("Элара") and E(SN)["rider"] == rows["Торин"], "под седлом уже занято — второго всадника не будет")
mount(gm, "Торин", "", "dismount")
ok("mount" not in E("Торин") and "rider" not in E(SN) and "Верхом на" not in seen(pl2), "слез — связь и метка сняты")
ok(mount(gm, "Торин", rows["Элара"]).status_code == 200 and E("Элара").get("self") and ini("Элара") == 18, "со страницы боя Мастер сажает на героя — тот ходит сам, на своей инициативе")
state(gm, mid)
ok(T()[h1].get("on") == h2 and T()[h1].get("self") and not T(pl)[h2].get("own"), "поле сошлось со страницей боя: игрок всадника Эларой не правит")
print("ALL OK")
