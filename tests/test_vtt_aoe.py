"""Поле, фаза 6: области заклинаний — задетые клетки по трём правилам («Огненный шар» — 52 клетки), стены не пропускают
область, «огибает углы», кто задет (Мастеру — все, игроку — видимые), союзники и укрытие от точки начала, предложения
игроков и «Мастер применяет», «Открыть действие» с отмеченными целями, зоны (вход, концентрация), права."""
from vtt_util import *
import seed  # noqa: F401
from turntables import vtt_geom as G

sq = {"type": "square", "px": 70.0, "py": 70.0, "ox": 0.0, "oy": 0.0, "ft": 5}
fb = {"t": "sphere", "x": 700, "y": 700, "size": 20}
ok([len(G.aoe_cells(sq, fb, r)) for r in ("half", "center", "any")] == [52, 52, 60], "«Огненный шар» 20 футов на пересечении: 52 клетки по правилу половины, 52 — по центру, 60 — по «любой части»")
ok(len(G.aoe_cells(sq, {"t": "cube", "x": 700, "y": 735, "size": 15, "a": 0})) == 9 and len(G.aoe_cells(sq, {"t": "line", "x": 700, "y": 735, "size": 60, "w": 5, "a": 0})) == 12,
   "куб 15 футов от середины стороны клетки — 9 клеток; линия 60 × 5 по ряду — 12")
cone = G.aoe_cells(sq, {"t": "cone", "x": 700, "y": 700, "size": 30, "a": 0})
ok(all(c[0] >= 10 for c in cone) and max(c[0] for c in cone) == 15 and (15, 7) in cone and (15, 12) in cone and (11, 9) in cone and (11, 8) not in cone, "конус 30 футов: расширяется от вершины, конец плоский")
ok(G.aoe_cells(dict(sq, type="hex_pointy"), fb) == [], "на гексах клетки областей не считаются (задетые — по центрам фишек)")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # игрок pl
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # игрок pl2
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Зал", w=1400, h=980, name="Зал 20x14.png", publish=True)          # клетка 70 px
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
AOE, TOK, WALL = f"/map/{mid}/aoe", f"/map/{mid}/token", f"/map/{mid}/wall"
(h1,) = add(gm, mid, [["pc", torin]], *C(2, 6))
(h2,) = add(gm, mid, [["pc", elara]], *C(9, 6))
(g1,) = add(gm, mid, [["mon", "srd:goblin"]], *C(8, 5))
(g2,) = add(gm, mid, [["mon", "srd:goblin"]], *C(12, 4))
(g3,) = add(gm, mid, [["mon", "srd:goblin"]], *C(9, 4), hidden="1")
J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, g1, g2, g3]))


def aoes(c):
    return {o["id"]: o for o in state(c, mid).get_json()["aoes"]}


def hits(c, i):
    return {h["name"]: h for h in J(c, AOE, action="targets", id=i)["hits"]}


# ---------- Мастер ставит область ----------
j = J(gm, AOE, action="add", t="sphere", x="700", y="420", size="20", name="Огненный шар", color="fire", actor=f"pc:{torin}")
fid = j["id"]
o = aoes(gm)[fid]
ok(j["ok"] and len(o["cells"]) == 52 and o["s"] == {"t": "sphere", "size": 20, "w": 5, "a": 0, "x": 700.0, "y": 420.0} and o["actor"] == f"pc:{torin}" and o["who"] == "Мастер", "Мастер поставил сферу 20 футов: 52 задетые клетки")
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")
ok(len(aoes(pl)[fid]["cells"]) == 52 and "actor" not in aoes(pl)[fid] and fid in aoes(tv), "область видят игроки и телевизор")
hg, hp = hits(gm, fid), hits(pl, fid)
ok(len(hg) == 4 and any(v.get("hidden") for v in hg.values()) and hg["Элара"]["ally"] is True and not next(v for k, v in hg.items() if k.startswith("Гоблин"))["ally"],
   "Мастеру — все задетые, включая спрятанного гоблина; Элара отмечена союзником заклинателя")
ok(len(hp) == 3 and not any(v.get("hidden") for v in hp.values()) and "hidden" not in json.dumps(list(hp.values())), "игроку — только видимые: спрятанного гоблина в списке нет")
ok(P(tv, AOE, action="add", t="sphere", x="100", y="100", size="10").status_code in (302, 403), "телевизор области не ставит")

# ---------- стены, «огибает углы», укрытие ----------
(w,) = J(gm, WALL, action="add", segs=json.dumps([[770, 0, 770, 980]]))["ids"]
ok(not any(c[0] >= 11 for c in aoes(gm)[fid]["cells"]) and len(hits(gm, fid)) == 3, "стена не пропускает область: клетки и гоблин за ней больше не задеты (пересчитано само)")
door = next(z for z in J(gm, WALL, action="door_here", id=w, x="770", y=str(C(0, 6)[1]))["data"]["walls"] if z["k"] == "door")
J(gm, WALL, action="door", id=door["id"], state="open")
cells = [tuple(c) for c in aoes(gm)[fid]["cells"]]
ok((11, 6) in cells and (12, 4) not in cells, "дверь открыта: в проём область проходит по прямой, за угол — нет")
J(gm, AOE, action="edit", id=fid, wrap="1")
cells = [tuple(c) for c in aoes(gm)[fid]["cells"]]
ok((12, 4) in cells and len(hits(gm, fid)) == 4 and aoes(gm)[fid]["wrap"] is True, "«огибает углы»: огонь растекается за дверь — гоблин за стеной задет")
J(gm, WALL, action="door", id=door["id"], state="closed")
ok(not any(c[0] >= 11 for c in aoes(gm)[fid]["cells"]), "дверь закрыта — за стену не растекается и «огибающая»")
J(gm, WALL, action="clear")
J(gm, AOE, action="edit", id=fid, wrap="0")
J(gm, WALL, action="add", segs=json.dumps([[770, 210, 770, 420]]), kind="low")          # низкая преграда между точкой начала и гоблином (12, 4)
gname = next(k for k, v in hits(gm, fid).items() if v["id"] == g2)
ok(hits(gm, fid)[gname].get("cover") == {"level": 1, "name": "½", "ac": 2} and "cover" not in hits(gm, fid)["Элара"], "укрытие от точки начала: гоблин за низкой преградой — ½ (+2 к спасброску Ловкости)")
J(gm, WALL, action="clear")

# ---------- «Открыть действие» ----------
j = J(gm, AOE, action="apply", id=fid)
keys = j["url"].split("t=")[1].split("&")[0].replace("%3A", ":").replace("%2C", ",").split(",")
ok(j["ok"] and j["targets"] == 4 and f"actor=pc:{torin}&" in j["url"] and "ty=spell" in j["url"] and f"pc:{elara}" in keys and sum(1 for k in keys if k.startswith("en:")) == 3,
   "«Открыть действие»: форма «⚡ Действие» заклинателя с четырьмя отмеченными целями (и спрятанным гоблином)")
r = gm.get(j["url"])
ok(r.status_code == 200 and "URLSearchParams" in r.get_data(as_text=True), "форма открывается и отмечает цели из адреса")
(free,) = [J(gm, AOE, action="add", t="cone", x="140", y="840", size="15", a="0")["id"]]
r = P(gm, AOE, action="apply", id=free)
ok(r.status_code == 409 and r.get_json()["code"] == "actor" and J(gm, AOE, action="apply", id=free, actor=f"pc:{elara}")["ok"], "без заклинателя «Открыть действие» просит выделить фишку; с выделенной — открывает")
J(gm, AOE, action="del", id=free)

# ---------- игрок предлагает, Мастер применяет ----------
j = J(pl, AOE, action="add", t="cone", x="210", y="455", size="15", a="0", name="Огненные руки")
pid = j["id"]
o = aoes(pl)[pid]
ok(j["ok"] and o["proposed"] is True and o["mine"] is True and o["who"] == "Торин" and aoes(pl2)[pid].get("mine") is None and aoes(gm)[pid]["actor"] == f"pc:{torin}", "игрок предложил область: её видят все, заклинатель — его герой")
ok(P(pl, AOE, action="apply", id=pid).status_code == 403 and P(pl2, AOE, action="del", id=pid).status_code == 403 and P(pl2, AOE, action="edit", id=pid, size="30").status_code == 403,
   "применяет только Мастер; чужое предложение игрок не трогает")
ok(J(pl, AOE, action="edit", id=pid, a="45", size="30")["ok"] and aoes(gm)[pid]["s"]["a"] == 45 and aoes(gm)[pid]["s"]["size"] == 30, "своё предложение игрок поворачивает и меняет")
p2 = J(pl, AOE, action="add", t="line", x="210", y="455", size="60", a="0")["id"]
ok(pid not in aoes(gm) and p2 in aoes(gm), "новое предложение игрока заменяет прежнее")
ok(J(gm, AOE, action="edit", id=p2, accept="1")["ok"] and "proposed" not in aoes(pl)[p2], "Мастер принял — область больше не «предложение»")
ok(P(pl, AOE, action="del", id=p2).status_code == 403, "принятую область игрок уже не убирает")
J(gm, AOE, action="del", id=p2)
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"aoe_players": False}), cid))
ok(P(pl, AOE, action="add", t="sphere", x="300", y="300", size="10").get_json()["code"] == "gm_only", "настройка «Игроки предлагают области» выключена — ставит Мастер")
x("UPDATE campaigns SET vtt = ?, players_act = 0 WHERE id = ?", (json.dumps({"aoe_rule": "any"}), cid))
ok(P(pl, AOE, action="add", t="sphere", x="300", y="300", size="10").get_json()["code"] == "frozen", "игроки не вносят данные — области ставит Мастер")
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
big = J(gm, AOE, action="add", t="sphere", x="700", y="700", size="20")["id"]
ok(len(aoes(gm)[big]["cells"]) == 60 and state(pl, mid).get_json()["field"]["rules"]["aoe"] == "any", "правило кампании «любая часть клетки»: та же сфера — 60 клеток")
J(gm, AOE, action="del", id=big)
x("UPDATE campaigns SET vtt = '{}' WHERE id = ?", (cid,))

# ---------- зона ----------
ok(J(gm, AOE, action="edit", id=fid, zone="1", text="4к4 рубящего при входе")["ok"] and aoes(gm)[fid]["zone"] == {"text": "4к4 рубящего при входе"} and aoes(pl)[fid]["zone"] == {}, "область оставлена зоной: подсказку о ней видит только Мастер")
t = tokens(gm, mid)[h1]
j = J(gm, TOK, action="move", ids=json.dumps([h1]), to=json.dumps({h1: C(7, 6)}), base=str(t["rev"]))
ok(any("вошёл в зону «Огненный шар», 10 фт. внутри: 4к4 рубящего при входе" in h for h in j["move"].get("hints", [])), "фишка вошла в зону: Мастеру — подсказка с футами внутри и текстом зоны")
J(gm, f"/map/{mid}/undo")
J(gm, AOE, action="edit", id=fid, zone="1", conc="1")
ok(fid in aoes(gm), "зона «пока концентрация»: пока заклинатель не сосредоточен, просто стоит")
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "conc_start", "spell": "Огненный шар", "rounds": "10"})
ok(fid in aoes(gm), "заклинатель концентрируется — зона на месте")
s0 = state(gm, mid).get_json()
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "conc_end"})
s1 = state(gm, mid, **poll(s0)).get_json()
ok(fid not in {o_["id"] for o_ in s1["aoes"]} and any("концентрация прервана" in a_ for a_ in s1.get("alerts", [])), "концентрация прервана — зона исчезла сама, Мастеру — сообщение")

# ---------- отмена ----------
k = J(gm, AOE, action="add", t="cube", x="700", y="735", size="15", a="0")["id"]
ok(len(aoes(gm)[k]["cells"]) == 9 and J(gm, AOE, action="del", id=k)["ok"] and k not in aoes(gm) and J(gm, f"/map/{mid}/undo")["ok"] and k in aoes(gm), "куб 15 футов — 9 клеток; убрал, отменил — вернулся")

# ---------- заклинание у области: числа из таблицы, зона держится концентрацией на нём ----------
data = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
SPL = ["fireball", "cloud-of-daggers", "burning-hands", "mage-armor", "fly"]
data.update({"class": "wizard", "level": 7, "spell_ids": SPL, "prepared_ids": SPL})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(data, ensure_ascii=False), elara))
book = {s["id"]: s for s in gm.get(f"{AOE}/spells?actor=pc:{elara}").get_json()["spells"]}
ok(set(book) == {"fireball", "cloud-of-daggers", "burning-hands"}, "у заклинателя — только заклинания с областью")
ok((book["fireball"]["t"], book["fireball"]["size"], book["fireball"]["color"], book["fireball"]["lasts"]) == ("sphere", 20, "fire", False)
   and "8к6 огнём" in book["fireball"]["line"] and "половина" in book["fireball"]["line"] and book["burning-hands"]["me"], "форма, размер, цвет и урон — из таблицы чисел")
mine = pl2.get(f"{AOE}/spells?actor=pc:{torin}").get_json()
ok(mine["actor"] == f"pc:{elara}" and len(mine["spells"]) == 3 and not gm.get(f"{AOE}/spells?actor=").get_json()["spells"], "игрок получает книгу своего героя, а не чужую")
now_ = set(aoes(gm))
J(gm, AOE, action="add", t="cube", x=700, y=700, size=5, sp="cloud-of-daggers", actor=f"pc:{elara}")
(cid_,) = set(aoes(gm)) - now_
o = aoes(gm)[cid_]
ok(o["name"] == "Облако кинжалов" and o["zone"]["conc"] and "4к4" in o["zone"]["text"] and aoes(pl)[cid_]["zone"] == {}, "длящееся заклинание само остаётся зоной «пока концентрация»")
ok(J(gm, AOE, action="edit", id=cid_, zone="1", text="режет")["ok"] and aoes(gm)[cid_]["zone"] == {"text": "режет", "conc": True}, "правка подсказки концентрацию не снимает")
ok("pick=src-spell%3Dcloud-of-daggers" in J(gm, AOE, action="apply", id=cid_)["url"], "«Открыть действие» — сразу с этим заклинанием")
conc = lambda sp: gm.post(f"/character/{elara}/track", data={"csrf_token": gm.t, "op": "conc_start", "spell": sp, "rounds": "10"})
conc("Облако кинжалов")
ok(cid_ in aoes(gm), "концентрация началась — зона на месте")
conc("Полёт")
ok(cid_ not in aoes(gm), "концентрация перешла на другое заклинание — зоны нет")
J(gm, AOE, action="add", t="sphere", x=700, y=700, size=20, sp="fireball", actor=f"pc:{elara}")
ok("zone" not in next(o for o in aoes(gm).values() if o.get("sp") == "fireball"), "мгновенное заклинание зоной не остаётся")
r = J(pl2, AOE, action="add", t="cube", x=700, y=700, size=5, sp="cloud-of-daggers")
o = aoes(gm)[r["id"]]
ok(o["proposed"] and "zone" not in o and J(gm, AOE, action="edit", id=r["id"], accept="1")["ok"] and aoes(gm)[r["id"]]["zone"]["conc"], "предложение игрока становится зоной, когда Мастер его принял")
print("ALL OK")
