"""Поле: спасброски от области — списком рядом с картой. Урон вписан один раз, укрытие от точки взрыва сайт прибавляет сам, мгновенная область
после «Применить» исчезает, длящаяся остаётся зоной; герой бросает у себя; без заклинателя — ловушка или обвал; список видит только Мастер."""
from vtt_util import *
import seed  # noqa: F401
from urllib.parse import parse_qs, urlparse

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
d = json.loads(q("SELECT data FROM characters WHERE id = ?", (elara,))[0]["data"]); d.update(level=5, spell_ids=["fireball", "cloud-of-daggers"], prepared_ids=["fireball", "cloud-of-daggers"])
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), elara))
mid = new_field(gm, cid, "Зал", w=1400, h=980, name="Зал 20x14.png", publish=True)
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
AOE, SAVES = f"/map/{mid}/aoe", f"/map/{mid}/saves"
(h1,) = add(gm, mid, [["pc", torin]], *C(12, 6))
(h2,) = add(gm, mid, [["pc", elara]], *C(1, 6))
(g1,) = add(gm, mid, [["mon", "srd:goblin"]], *C(9, 5))
(g2,) = add(gm, mid, [["mon", "srd:goblin"]], *C(13, 6))
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, g1, g2]))
G1, G2 = (f"en:{r['id']}" for r in q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id"))
T, E = f"pc:{torin}", f"pc:{elara}"
aoes = lambda c=gm: {o["id"]: o for o in state(c, mid).get_json()["aoes"]}  # noqa: E731
html = lambda: gm.get(SAVES).get_data(as_text=True)  # noqa: E731
hp = lambda k: q("SELECT hp FROM combatants WHERE id = ?", (k.split(":")[1],))[0]["hp"]  # noqa: E731


def last():
    r = q("SELECT * FROM group_saves ORDER BY id DESC")[0]
    return r["id"], r["status"], json.loads(r["data"])


ok(state(gm, mid).get_json()["gs"] == [] and html().strip() == "", "спасбросков нет — списка нет")

# ---------- «Огненный шар»: из области в «Действие» и обратно списком ----------
sid = J(gm, AOE, action="add", sp="fireball", t="sphere", x="700", y="420", size="20", actor=E)["id"]
url = J(gm, AOE, action="apply", id=sid)["url"]
qs = parse_qs(urlparse(url).query)
ok(qs["aoe"] == [str(sid)] and f'name="aoe" value="{sid}"' in gm.get(url).get_data(as_text=True), "окно «Действие» помнит, из какой области открыто")
r = gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": E, "type": "spell", "src_spell": "fireball", "src_sel": "src-spell=fireball", "slot": "3", "econ": "action", "effect": "damage",
            "amount": "28", "dtype": "огонь", "target": qs["t"][0].split(","), "gs_on": "1", "gs_ab": "dex", "gs_dc": "14", "gs_half": "1", "aoe": str(sid), "next": qs["next"][0]})
gid, st, data = last()
ok(st == "open" and data["area"] == sid and {x_["key"] for x_ in data["rows"]} == {T, G1, G2}, "спасброски созданы: Торин и два гоблина")
rows = {x_["key"]: x_ for x_ in data["rows"]}
ok(rows[G2]["cover"] == 2 and rows[G1]["cover"] == 0, "за Торином укрытие ½: гоблину +2 к спасброску Ловкости сам сайт")
ok(state(gm, mid).get_json()["gs"] == [gid] and "gs" not in state(pl, mid).get_json(), "Мастеру поле сообщает о списке, игроку нет")
h = html()
ok("28 огнём" in h and "Сл 14" in h and h.count("data-vg-roll") == 3 and "укрытие +2" in h, "список: урон один на всех, три поля для к20, укрытие подписано")
ok(sid in aoes(), "пока бросают, область на поле")

# ---------- броски ----------
ask = lambda: next(p for p in pl.get("/live").get_json()["prompts"] if p.get("type") == "gsave")  # noqa: E731
b0 = ask()["bonus"]
P(gm, f"/gsave/{gid}/gm", action="cover", row=T, cover="2")
ok(ask()["bonus"] == b0 + 2 and "укрытие +2" in ask()["label"], "у игрока в окне броска бонус уже с укрытием")
P(gm, f"/gsave/{gid}/gm", action="cover", row=T, cover="0")
P(pl, f"/gsave/{gid}/roll", row=T, d1="20")
P(gm, f"/gsave/{gid}/roll", row=G1, d1="2")
P(gm, f"/gsave/{gid}/roll", row=G2, d1="10")
rows = {x_["key"]: x_ for x_ in last()[2]["rows"]}
ok(rows[T]["ok"] and not rows[G1]["ok"] and rows[G2]["ok"], "Торин бросил у себя; гоблину с укрытием 10 + 2 + 2 = 14 хватило")
ok("data-vg-roll" not in html(), "все бросили — полей не осталось")
P(gm, f"/gsave/{gid}/gm", action="apply")
ok(last()[1] == "applied" and hp(G1) == 0 and hp(G2) == 0 and sid not in aoes(), "«Применить»: 28 и 14 урона, область «Огненного шара» исчезла")
ok(J(gm, f"/map/{mid}/undo")["ok"] and sid in aoes(), "отмена на поле возвращает область")
J(gm, AOE, action="del", id=sid)

# ---------- длящееся заклинание остаётся зоной ----------
pid = J(pl2, AOE, action="add", sp="cloud-of-daggers", t="cube", x="840", y="420", size="5")["id"]
ok(aoes()[pid].get("proposed") and not aoes()[pid].get("zone"), "игрок предложил «Облако кинжалов»")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": E, "type": "spell", "src_spell": "cloud-of-daggers", "src_sel": "src-spell=cloud-of-daggers", "slot": "2", "econ": "action", "effect": "damage",
        "amount": "4", "dtype": "рубящий", "target": [T], "aoe": str(pid), "next": qs["next"][0]})
ok(not aoes()[pid].get("proposed") and aoes()[pid].get("zone") is not None, "применено — предложенная область стала зоной")
J(gm, AOE, action="del", id=pid)

# ---------- без заклинателя: обвал ----------
bid = J(gm, AOE, action="add", t="sphere", x="840", y="420", size="10", name="Обвал")["id"]
ok(P(gm, SAVES, id=bid, ab="dex", dc="", dice="2к10", dt="bludg").status_code == 400 and P(gm, SAVES, id=bid, ab="dex", dc="13", dice="много", dt="bludg").status_code == 400, "без Сл или с непонятным уроном не просит")
ok(P(pl, SAVES, id=bid, ab="dex", dc="13").status_code == 403 and pl.get(SAVES).status_code == 403, "игрок не просит и списка не видит")
j = J(gm, SAVES, id=bid, ab="dex", dc="13", dice="2d10", dt="bludg", half="1")
gid, st, data = last()
ok(j["ok"] and st == "open" and data["label"] == "Обвал" and data["need"] == [{"dice": "2к10", "dt": "bludg"}] and "2к10" in html(), "«Обвал»: спасбросок Ловкости Сл 13, урон 2к10 впишет Мастер")
P(gm, f"/gsave/{gid}/gm", action="all_fail")
P(gm, f"/gsave/{gid}/gm", action="fail", row=T)
r = P(gm, f"/gsave/{gid}/gm", action="apply")
ok(r.status_code == 400 and "урон" in r.get_json()["error"], "урон не вписан — «Применить» просит число")
ok(J(gm, f"/gsave/{gid}/gm", action="apply", need_0="11")["ok"] and last()[1] == "applied" and bid not in aoes(), "вписан — применён, область убрана")
eid = J(gm, AOE, action="add", t="sphere", x="70", y="910", size="5")["id"]
ok(P(gm, SAVES, id=eid, ab="dex", dc="13").status_code == 409, "в области никого — просить не у кого")

# ---------- отмена спасбросков область не трогает ----------
sid = J(gm, AOE, action="add", t="sphere", x="840", y="420", size="10", name="Взрыв")["id"]
J(gm, SAVES, id=sid, ab="con", dc="12"); gid = last()[0]
P(gm, f"/gsave/{gid}/gm", action="cancel")
ok(sid in aoes() and html().strip() == "", "отменили — списка нет, область на месте")

# ---------- спутник погиб — его фишка уходит с поля ----------
J(gm, AOE, action="del", id=sid)
cb = q("SELECT id FROM combats ORDER BY id DESC")[0]["id"]
rid = x("INSERT INTO combatants (combat_id, kind, name, initiative, hp, hp_max, position, monster, ac, extra) VALUES (?, 'enemy', 'Ворон (спутник Элара)', 5, 1, 1, 9, 'srd:raven', 12, ?)",
        (cb, json.dumps({"owner": E, "owner_name": "Элара"}, ensure_ascii=False)))
(rav,) = add(gm, mid, [["cb", rid]], *C(5, 5))
tok = lambda: {t["id"] for t in state(gm, mid).get_json()["tokens"]}  # noqa: E731
ok(rav in tok(), "ворон на поле")
x("UPDATE combatants SET hp = 0 WHERE id = ?", (rid,))
gm.get(f"/campaign/{cid}/party")
ok(rav not in tok() and not q("SELECT 1 FROM combatants WHERE id = ?", (rid,)), "хиты кончились — ворон исчез из боя и с поля")
ok(J(gm, f"/map/{mid}/undo")["ok"] and rav in tok(), "отмена на поле возвращает фишку")
print("ALL OK")
