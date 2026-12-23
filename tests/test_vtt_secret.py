"""Поле, фаза 8: скрытое и предметы — ловушка, тайник, улика, рычаг; «кто заметил» по пассивному Восприятию (30 футов и поле
зрения, в сумраке −5, во тьме — никак), тайное послание заметившему, объект только у его игрока, «Показать всем»,
«Проверить сейчас», «Забыть»; ловушка останавливает фишку игрока; рычаг со связями; сундук → «Добыча»; тайная дверь,
которую заметил один герой; прочность двери; засада; права и утечки."""
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # игрок pl
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # игрок pl2
uid2 = q("SELECT owner_id FROM characters WHERE id = ?", (elara,))[0]["owner_id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
mid = new_field(gm, cid, "Гробница", w=2100, h=1400, name="Гробница 30x20.png", publish=True)          # клетка 70 px
C = lambda cx, cy: [cx * 70 + 35, cy * 70 + 35]  # noqa: E731
SEC, TOK, WALL, L = f"/map/{mid}/secret", f"/map/{mid}/token", f"/map/{mid}/wall", f"/map/{mid}/light"
(h1,) = add(gm, mid, [["pc", torin]], *C(2, 2))
(h2,) = add(gm, mid, [["pc", elara]], *C(2, 17))


def put(tid, cell):
    t = tokens(gm, mid)[tid]
    assert J(gm, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*cell)}), free="1", base=str(t["rev"]))["ok"]


def mv(c, tid, cell, path=None):
    t = tokens(gm, mid)[tid]
    return P(c, TOK, action="move", ids=json.dumps([tid]), to=json.dumps({tid: C(*cell)}), path=json.dumps([C(*p) for p in (path or [])]), base=str(t["rev"]))


def new(kind, cells, **kw):
    j = J(gm, SEC, action="add", kind=kind, cells=json.dumps(cells), **kw)
    assert j["ok"], j
    return j["id"]


def sec(c, sid=None):
    rows = {o["id"]: o for o in state(c, mid).get_json()["secrets"]}
    return rows if sid is None else rows.get(sid)


# ---------- пассивное Восприятие героев: «Проверить сейчас» на объекте вдали ----------
probe = new("clue", [[28, 10]], name="Мерка", dc="40")
ok(sec(gm, probe)["seen"] == [] and sec(pl, probe) is None and sec(pl2, probe) is None, "улика вдали: никто ещё не проверялся; игрокам её нет")
ok(J(gm, SEC, action="check", id=probe)["checked"] == 2, "«Проверить сейчас» проверяет всех героев на поле, где бы они ни стояли")
seen = {z["n"]: z for z in sec(gm, probe)["seen"]}
pT, pE = seen["Торин"]["v"], seen["Элара"]["v"]
ok(not seen["Торин"]["ok"] and not seen["Элара"]["ok"] and 8 <= pT <= 25 and 8 <= pE <= 25, f"Сл 40 не заметил никто; пассивное Восприятие: Торин {pT}, Элара {pE}")
ok(P(gm, SEC, action="check", id=probe).status_code == 409, "повторная проверка тех же героев не делается: один раз на героя и объект")

# ---------- кто заметил: 30 футов, только заметивший игрок, тайное послание ----------
trap = new("trap", [[12, 17]], name="Нажимная плита", dc=str(pE), text="Плита чуть выше соседних.", effect="спасбросок ЛОВ Сл 15, 2к10 колющего")
ok(sec(gm, trap)["seen"] == [] and sec(pl2, trap) is None, "ловушка в 50 футах от Элары: проверки ещё нет")
s0 = state(gm, mid).get_json()
put(h2, (7, 17))                    # 25 футов до ловушки
g1 = state(gm, mid, **poll(s0)).get_json()
ok(sec(gm, trap)["seen"] == [{"n": "Элара", "ok": True, "v": pE}], "Элара подошла на 25 футов: пассивное Восприятие против Сл — заметила; Торин далеко и не проверялся")
ok(any("Нажимная плита" in al and "заметили — Элара" in al and "⚠" in al for al in g1.get("alerts", [])), "Мастеру — «Нажимная плита (Сл …): заметили — Элара (…)»")
mine = sec(pl2, trap)
ok(mine is not None and mine.get("mine") is True and mine["text"] == "Плита чуть выше соседних." and mine["cells"] == [[12, 17]] and "dc" not in mine and "effect" not in mine,
   "у игрока Элары ловушка появилась (только у него, с текстом) — без Сл и эффекта")
ok(sec(pl, trap) is None and "Нажимная" not in text_of(state(pl, mid)) and "Плита" not in text_of(state(pl, mid)), "у игрока Торина в ответе сервера ловушки нет")
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")
ok(state(tv, mid).get_json()["secrets"] == [] and "Нажимная" not in text_of(state(tv, mid)), "телевизор не получает замеченное одним героем")
msg = q("SELECT m.body, m.style FROM gm_messages m JOIN gm_message_to t ON t.message_id = m.id WHERE t.user_id = ? ORDER BY m.id DESC", (uid2,))
ok(len(msg) == 1 and msg[0]["body"] == "Элара замечает: Плита чуть выше соседних." and msg[0]["style"] == "whisper", "заметившему — тайное послание с текстом Мастера")
s0 = state(gm, mid).get_json()
hard = new("trap", [[2, 5]], name="Игла", dc=str(pT + 1))          # в 15 футах от Торина: проверка — сразу
put(h1, (2, 3))
g1 = state(gm, mid, **poll(s0)).get_json()
ok(sec(gm, hard)["seen"] == [{"n": "Торин", "ok": False, "v": pT}] and sec(pl, hard) is None and any("не заметили — Торин" in al for al in g1.get("alerts", [])), "Сл на 1 выше пассивного: не заметил; Мастер это видит, игрок — нет")
put(h1, (2, 2))
ok(len(sec(gm, hard)["seen"]) == 1, "вторая проверка того же героя не происходит")

# ---------- показать всем, забыть ----------
ok(J(gm, SEC, action="edit", id=trap, vis="all")["ok"] and sec(pl, trap) is not None and "mine" not in sec(pl, trap) and sec(pl, trap)["text"] == "" and len(state(tv, mid).get_json()["secrets"]) == 1,
   "«Показать всем»: ловушку видят все игроки и телевизор (текст — только заметившему)")
J(gm, SEC, action="edit", id=trap, vis="gm")
ok(J(gm, SEC, action="forget", id=trap)["ok"] and sec(gm, trap)["seen"] == [{"n": "Элара", "ok": True, "v": pE}], "«Забыть» — и герой рядом тут же проверяется заново")
x("DELETE FROM vtt_noticed WHERE obj_id = ?", (trap,))
put(h2, (2, 17))

# ---------- свет: в сумраке −5, во тьме — никак ----------
J(gm, L, action="senses", ids=json.dumps([h2]), darkvision="0")
J(gm, f"/map/{mid}/fog", action="mode", mode="vision")
J(gm, L, action="global", ambient="dim")
dimtrap = new("clue", [[5, 17]], name="Следы", dc=str(pE - 4))
ok(sec(gm, dimtrap)["seen"] == [{"n": "Элара", "ok": False, "v": pE - 5}], "в сумраке: пассивное −5 — не хватило (на свету хватило бы)")
with A.app.test_request_context():
    inv = A.load_characters("c.id = ?", (elara,), everyone=True)[0]["calc"]["passive_investigation"]
runes = new("trap", [[5, 18]], name="Руны", find="inv", dc="1", text="Резьба недавняя.", note="Из стен летят дротики.")
o, mine = sec(gm, runes), sec(pl2, runes)
ok(o["seen"] == [{"n": "Элара", "ok": True, "v": inv}] and o["find"] == "inv" and o["note"] == "Из стен летят дротики.", "«Анализ»: пассивный Анализ, и сумрак ему не мешает")
ok(mine["text"] == "Резьба недавняя." and "note" not in mine and "дротики" not in text_of(state(pl2, mid)), "«Что происходит» игроку не уходит")
J(gm, SEC, action="del", id=runes)
J(gm, L, action="global", ambient="dark")
darktrap = new("clue", [[4, 17]], name="Кровь", dc="5")
ok(sec(gm, darktrap)["seen"] == [], "во тьме без тёмного зрения заметить глазами нельзя — проверки нет")
J(gm, L, action="token", ids=json.dumps([h2]), preset="torch")
ok(sec(gm, darktrap)["seen"] == [{"n": "Элара", "ok": True, "v": pE}], "зажгла факел — увидела и заметила")
J(gm, L, action="token", ids=json.dumps([h2]), off="1")
J(gm, L, action="global", ambient="bright")
J(gm, f"/map/{mid}/fog", action="mode", mode="none")

# ---------- ловушка останавливает фишку игрока ----------
J(gm, SEC, action="del", id=hard)
snare = new("trap", [[6, 2]], name="Яма с кольями", effect="спасбросок ЛОВ Сл 12, 2к10")
s0 = state(gm, mid).get_json()
r = mv(pl, h1, (9, 2))
j = r.get_json()
t1 = tokens(gm, mid)[h1]
ok(r.status_code == 200 and j["move"]["trap"] == "Яма с кольями" and [t1["x"], t1["y"]] == C(6, 2) and j["move"]["ft"] == 20, "игрок шёл на 7 клеток — фишка остановилась на клетке ловушки (20 фт.)")
o = sec(gm, snare)
ok(o["state"] == "sprung" and o["vis"] == "all" and sec(pl2, snare)["state"] == "sprung", "ловушка сработала и стала видна всем")
al = state(gm, mid, **poll(s0)).get_json().get("alerts", [])
ok(any("ловушка «Яма с кольями» сработала: Торин — спасбросок ЛОВ Сл 12, 2к10" in a_ for a_ in al), "Мастеру — «ловушка сработала: Торин — эффект»")
ok(J(gm, f"/map/{mid}/undo")["ok"] and tokens(gm, mid)[h1]["x"] == C(2, 2)[0] and sec(gm, snare)["state"] == "armed" and sec(gm, snare)["vis"] == "gm", "отмена хода возвращает фишку и взводит ловушку снова")
j = mv(gm, h1, (9, 2)).get_json()
ok(any("ловушка «Яма с кольями»" in h for h in j["move"]["hints"]) and sec(gm, snare)["state"] == "armed" and tokens(gm, mid)[h1]["x"] == C(9, 2)[0], "Мастер ведёт фишку сам: подсказка, ловушка не срабатывает")
put(h1, (2, 2))
J(gm, SEC, action="edit", id=snare, stop="0")
r = mv(pl, h1, (9, 2))
ok(tokens(gm, mid)[h1]["x"] == C(9, 2)[0] and r.get_json()["move"]["trap"] and sec(gm, snare)["state"] == "sprung", "«Останавливает фишку» выключено: сработала, но герой дошёл")
put(h1, (2, 2))
ok(J(gm, SEC, action="edit", id=snare, state="off")["ok"] and "trap" not in mv(pl, h1, (9, 2)).get_json()["move"], "разряженная ловушка не срабатывает")
put(h1, (2, 2))

# ---------- рычаг со связями ----------
J(gm, WALL, action="add", segs=json.dumps([[700, 0, 700, 420]]))
w0 = state(gm, mid).get_json()["walls"][0]["id"]
door = next(w for w in J(gm, WALL, action="door_here", id=w0, x="700", y=str(C(0, 2)[1]))["data"]["walls"] if w["k"] == "door")
lamp = J(gm, L, action="add", x=str(C(12, 2)[0]), y=str(C(12, 2)[1]), preset="lamp")["id"]
(gob,) = add(gm, mid, [["mon", "srd:goblin"]], *C(12, 3), hidden="1")
lever = new("lever", [[4, 4]], name="Ржавый рычаг", vis="all")
for kw in (dict(t="door", target=door["id"]), dict(t="light", target=lamp), dict(t="tokens", ids=json.dumps([gob])), dict(t="trap", target=snare, do="arm")):
    assert J(gm, SEC, action="link_add", id=lever, **kw)["ok"], kw
ok([ln["t"] for ln in sec(gm, lever)["links"]] == ["door", "light", "tokens", "trap"] and "links" not in sec(pl, lever), "у рычага четыре связи; игроку связи не уходят")
ok(P(gm, SEC, action="link_add", id=lever, t="door", target="999999").status_code == 409, "связь с несуществующей дверью не добавляется")
r = P(pl, SEC, action="pull", id=lever)
ok(r.status_code == 409 and r.get_json()["code"] == "far", "издалека рычаг не нажать")
put(h1, (3, 4))
j = J(pl, SEC, action="pull", id=lever)
st = state(gm, mid).get_json()
ok(j["ok"] and len(j["words"]) == 4 and next(w for w in st["walls"] if w["id"] == door["id"])["d"] == "open" and st["fog"]["lights"][0]["lit"] is False
   and tokens(gm, mid)[gob]["hidden"] is False and gob in tokens(pl, mid) and sec(gm, snare)["state"] == "armed" and sec(gm, lever)["state"] == "down",
   "игрок нажал рычаг: дверь открылась, лампа погасла, спрятанный гоблин показался, ловушка взведена")
ok(J(gm, f"/map/{mid}/undo")["ok"] and next(w for w in state(gm, mid).get_json()["walls"] if w["id"] == door["id"])["d"] == "closed" and tokens(gm, mid)[gob]["hidden"] is True
   and state(gm, mid).get_json()["fog"]["lights"][0]["lit"] is True, "отмена поля возвращает всё, что сделал рычаг")
ok(J(gm, SEC, action="link_del", id=lever, i="3")["ok"] and len(sec(gm, lever)["links"]) == 3, "связь можно убрать")
J(gm, SEC, action="edit", id=lever, vis="gm")
ok(P(pl, SEC, action="pull", id=lever).status_code == 409 and sec(pl, lever) is None, "скрытый рычаг игрок не видит и нажать не может")
J(gm, f"/map/{mid}/fog", action="mode", mode="manual")
J(gm, f"/map/{mid}/fog", action="room_add", name="Склеп", shape=json.dumps({"t": "rect", "x": 1400, "y": 700, "w": 280, "h": 280}))
room = state(gm, mid).get_json()["fog"]["rooms"][0]["id"]
J(gm, SEC, action="link_add", id=lever, t="room", target=room)
ok(J(gm, SEC, action="pull", id=lever)["ok"] and any(o_["op"] == "show" for o_ in state(pl, mid).get_json()["fog"]["ops"]), "рычаг открыл комнату тумана «Склеп» сразу у игроков")
J(gm, f"/map/{mid}/fog", action="mode", mode="none")

# ---------- сундук → «Добыча» ----------
chest = new("cache", [[4, 6]], name="Окованный сундук", vis="all", locked="1", dc_pick="15", c_gp="50", c_sp="7", items="Зелье лечения ×2\nСтаринный ключ")
ok(sec(gm, chest)["coins"]["gp"] == 50 and sec(gm, chest)["items"] == [["Зелье лечения", 2], ["Старинный ключ", 1]] and "coins" not in sec(pl, chest) and "Зелье" not in text_of(state(pl, mid)),
   "сундук с содержимым: Мастер его видит, игрок — только сам сундук")
put(h1, (3, 6))
s0 = state(gm, mid).get_json()
j = J(pl, SEC, action="open", id=chest)
ok(j["ok"] and j.get("locked") is True and sec(gm, chest)["state"] == "closed" and any("пробует открыть «Окованный сундук» — заперто (Сл взлома 15)" in a_ for a_ in state(gm, mid, **poll(s0)).get_json().get("alerts", [])),
   "запертый сундук: игроку — «Заперто», Мастеру — предупреждение со Сл взлома")
J(gm, SEC, action="edit", id=chest, locked="0")
j = J(pl, SEC, action="open", id=chest)
loot = {r["name"]: r["qty"] for r in q("SELECT name, qty FROM loot WHERE campaign_id = ?", (cid,))}
coins = json.loads(q("SELECT data FROM loot_coins WHERE campaign_id = ?", (cid,))[0]["data"])
ok(j["ok"] and j.get("opened") and loot == {"Зелье лечения": 2, "Старинный ключ": 1} and coins["gp"] == 50 and coins["sp"] == 7, "открыл: предметы и монеты — в общей «Добыче» кампании")
ev = [json.loads(r["data"]) for r in q("SELECT data FROM fx_events WHERE campaign_id = ? AND kind = 'loot-cards' ORDER BY id", (cid,))]
ok(len(ev) == 1 and sorted(i["n"] for i in ev[0]["items"]) == ["Зелье лечения", "Кошель с монетами", "Старинный ключ"] and ev[0]["coins"] == ""
   and ev[0]["by"] == "pc" and ev[0]["pc"] == torin and not q("SELECT 1 FROM fx_events WHERE campaign_id = ? AND kind = 'loot'", (cid,)),
   "тайник на поле — сундук с картами: монеты тоже картой, раскрывает игрок, открывший тайник")
ok(sec(gm, chest)["state"] == "open" and not sec(gm, chest).get("items") and P(pl, SEC, action="open", id=chest).status_code == 409, "сундук открыт и пуст; второй раз не открывается")
ok(any("Торин открывает «Окованный сундук»" in r["text"] for r in q("SELECT text FROM log_entries WHERE campaign_id = ? AND undo != '' ORDER BY id DESC LIMIT 5", (cid,))), "в логе кампании — запись с отменой")

# ---------- тайная дверь, которую заметил один герой ----------
(sd,) = J(gm, WALL, action="add", segs=json.dumps([[350, 1120, 350, 1190]]), kind="secret")["ids"]
ok(J(gm, WALL, action="edit", id=sd, find=str(pE))["ok"] and state(gm, mid).get_json()["walls"][-1]["find"] == pE, "у тайной двери — Сл «заметить»")
put(h2, (3, 16))
d2 = [d for d in state(pl2, mid).get_json()["doors"] if d["id"] == sd]
ok(d2 == [{"id": sd, "s": [350, 1120, 350, 1190], "open": False, "mine": True}] and all(d["id"] != sd for d in state(pl, mid).get_json()["doors"]) and all(d["id"] != sd for d in state(tv, mid).get_json()["doors"]),
   "Элара заметила тайную дверь: значок — только у её игрока")
ok(state(gm, mid).get_json()["wseen"] == {str(sd): [{"n": "Элара", "ok": True, "v": pE}]}, "Мастер видит, кто заметил тайную дверь")
put(h2, (4, 16))
ok(J(pl2, WALL, action="door", id=sd)["door"] == "open" and P(pl, WALL, action="door", id=sd).status_code == 409, "заметивший открывает её; для остальных двери нет")

# ---------- прочность двери ----------
ok(J(gm, WALL, action="edit", id=door["id"], hp="18", ac="15")["ok"], "двери заданы КД 15 и 18 хитов")
J(gm, WALL, action="hit", id=door["id"], dmg="7")
wd = next(w for w in state(gm, mid).get_json()["walls"] if w["id"] == door["id"])
ok((wd["hp"], wd["hpm"], wd["ac"]) == (11, 18, 15) and wd["d"] != "broken", "7 урона: осталось 11 из 18")
J(gm, WALL, action="hit", id=door["id"], dmg="11")
wd = next(w for w in state(gm, mid).get_json()["walls"] if w["id"] == door["id"])
ok(wd["d"] == "broken" and next(d for d in state(pl, mid).get_json()["doors"] if d["id"] == door["id"])["open"] is True, "ещё 11 — дверь сломана: проём открыт")
J(gm, SEC, action="edit", id=snare, state="off")
put(h1, (9, 2))
ok(mv(pl, h1, (10, 2)).status_code == 200 and P(pl, WALL, action="door", id=door["id"]).status_code == 409, "в сломанную дверь проходят; закрыть её нельзя")
(ww,) = J(gm, WALL, action="add", segs=json.dumps([[1400, 0, 1400, 140]]))["ids"]
J(gm, WALL, action="edit", id=ww, hp="5")
ok(J(gm, WALL, action="hit", id=ww, dmg="9")["ok"] and all(w["id"] != ww for w in state(gm, mid).get_json()["walls"]), "стена с 5 хитами после 9 урона проломлена — её больше нет")
ok(P(gm, WALL, action="hit", id=w0, dmg="3").status_code == 409, "по преграде без хитов урон не считается")

# ---------- засада ----------
J(gm, TOK, action="edit", ids=json.dumps([gob]), hidden="1")
j = J(gm, SEC, action="ambush", ids=json.dumps([gob]), stealth="30")
ok(j["ok"] and len(j["report"]["surprised"]) == 2 and j["report"]["noticed"] == [] and "Застигнуты врасплох: " in j["report"]["text"], "засада со Скрытностью 30: оба героя застигнуты врасплох")
j = J(gm, SEC, action="ambush", ids=json.dumps([gob]), stealth="1")
ok(j["report"]["surprised"] == [] and len(j["report"]["noticed"]) == 2, "Скрытность 1: оба заметили")
j = J(gm, SEC, action="ambush", ids=json.dumps([gob]))
ok(1 <= j["report"]["rolls"][0]["d"] <= 20 and j["report"]["rolls"][0]["total"] == j["report"]["rolls"][0]["d"] + 6, "без числа сайт бросает сам: к20 + Скрытность из статблока (гоблин +6)")
ok(P(pl, SEC, action="ambush", ids=json.dumps([gob])).status_code == 403 and P(pl, SEC, action="add", kind="trap", cells="[[1,1]]").status_code == 403
   and P(tv, SEC, action="pull", id=lever).status_code == 403 and P(pl, SEC, action="edit", id=chest, vis="all").status_code == 403, "скрытое ставит и правит только Мастер; телевизор ничего не нажимает")

# ---------- копия поля ----------
j = P(gm, f"/campaign/{cid}/fields", mode="copy", src=mid, title="Копия").get_json()
copy = state(gm, j["id"]).get_json()["secrets"]
ok(len(copy) == len(sec(gm)) and all("links" not in o_ for o_ in copy), "копия поля — со скрытыми объектами (связи рычагов не переносятся)")
print("ALL OK")
