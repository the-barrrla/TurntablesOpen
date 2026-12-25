"""Раздел 23, 1.3: погоня без поля — дорожка на «Отряде», рывки, осложнения, «Попробовать скрыться», итог в лог."""
import json

from common import *
import seed  # noqa: F401

from turntables import party_chase as PC

ok(PC.free_dashes(2) == 5 and PC.free_dashes(-4) == 0, "бесплатных рывков 3 + модификатор Телосложения, не меньше 0")
rows, gone = PC.lost_by(15, [{"name": "Волк", "pp": 13}, {"name": "Гоблин", "pp": 9}, {"name": "Выбыл", "pp": 30, "out": True}])
ok(gone and [r[0] for r in rows] == ["Волк", "Гоблин"], "Скрытность 15 против 13 и 9 — потеряли все (выбывший не в счёт)")
rows, gone = PC.lost_by(12, [{"name": "Волк", "pp": 13}, {"name": "Гоблин", "pp": 9}])
ok(not gone and [r[2] for r in rows] == [False, True], "Скрытность 12 — волк видит, гоблин потерял")

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
chase = lambda: json.loads((q("SELECT data FROM chases WHERE campaign_id=?", (cid,)) or [{"data": "null"}])[0]["data"])
last_log = lambda: q("SELECT text FROM log_entries ORDER BY id DESC")[0]["text"]

party = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Начать погоню" in party, "у Мастера на «Отряде» — «Начать погоню»")
ok("Начать погоню" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "у игрока такой кнопки нет")

r = gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "start", "pc": str(torin), f"side_pc_{torin}": "quarry",
                                             "foe_name": ["Гоблин", "", ""], "foe_count": ["2", "1", "1"], "foe_side": ["pursuer", "pursuer", "pursuer"],
                                             "gap": "40", "terrain": "wild"})
ok(r.status_code == 302, "погоня начата")
d = chase()
tor = next(x for x in d["runners"] if x["key"] == f"pc:{torin}")
gobs = [x for x in d["runners"] if x["side"] == "pursuer"]
ok(len(gobs) == 2 and gobs[0]["name"] == "Гоблин 1" and tor["pos"] == 40 and all(g["pos"] == 0 for g in gobs), "Торин убегает с форой 40 фт., два гоблина гонятся")
with A.app.test_request_context():
    tcon = next(x["score"] for x in A.load_characters("c.id = ?", (torin,))[0]["calc"]["abilities"] if x["id"] == "con")
ok(tor["free"] == PC.free_dashes(A.dnd_data.mod(tcon)), "у Торина бесплатных рывков 3 + модификатор Телосложения")
ok("Погоня: Торин убегает от Гоблин 1, Гоблин 2 (фора 40 фт.)" in last_log(), "в логе — кто от кого убегает")

page = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("chase-lane" in page and "Погоня" in page and "Дикая местность" in page, "у игрока — дорожка погони")
ok("Бесплатных рывков" in page and "Ход " not in page.split("chase-card")[1].split("</div>\n</div>")[0] if "chase-card" in page else False,
   "игрок видит свои рывки, но без кнопок Мастера")
tv = gm.get("/tv").get_data(as_text=True)
ok("chase-lane" in tv, "дорожка и на телевизоре")

# ход и рывок
gid = gobs[0]["id"]
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "move", "id": str(gid)})
ok(next(x for x in chase()["runners"] if x["id"] == gid)["pos"] == gobs[0]["speed"], "«Ход» — на скорость гоблина")
# конец хода — у Мастера подсказка «Осложнение: попросите к20» (1.3); «без осложнения» её убирает
ok(chase()["ask"]["id"] == gid and "Конец хода: <b>Гоблин 1</b>" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True),
   "после хода гоблина — «Осложнение: попросите к20»")
ok("Конец хода" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "игроку подсказка не видна")
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "noask", "id": str(gid)})
ok(not chase().get("ask"), "«без осложнения» — подсказка убрана")
tid = tor["id"]
for _ in range(tor["free"]):
    gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "dash", "id": str(tid)})
t2 = next(x for x in chase()["runners"] if x["id"] == tid)
ok(t2["dashes"] == tor["free"] and t2["pos"] == 40 + tor["free"] * tor["speed"] * 2, "рывки — двойная скорость, считаются")
r = gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "dash", "id": str(tid)}, follow_redirects=True)
ok("окно проверки Телосложения Сл 10" in r.get_data(as_text=True), "рывок сверх бесплатных — у игрока сразу окно проверки Телосложения")
rq = q("SELECT * FROM roll_requests ORDER BY id DESC")[0]
ok(rq["label"] == "Проверка: Телосложение" and rq["dc"] == 10 and json.loads(rq["meta"]).get("chase_exh") == tid, "просьба о проверке Телосложения Сл 10")
ok(any(x["label"] == "Проверка: Телосложение" for x in pl.get("/live").get_json()["rolls"]), "у игрока окно «Мастер просит бросок»")
ok(next(x for x in chase()["runners"] if x["id"] == tid).get("con_wait") and "ждём проверку Телосложения" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True),
   "в строке — «ждём проверку Телосложения»")
pl.post(f"/roll/{rq['id']}/{torin}", data={"csrf_token": pl.t, "die1": "1"})
t2 = next(x for x in chase()["runners"] if x["id"] == tid)
st_t = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])
ok(t2["exh"] == 1 and not t2.get("con_wait") and st_t["exhaustion"] == 1, "провал проверки — истощение сразу и в погоне, и в листе героя")
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "exh", "id": str(tid), "d": "1"})
ok(next(x for x in chase()["runners"] if x["id"] == tid)["exh"] == 2, "«+ истощение» вручную — ещё уровень")
# у существа лишний рывок — к20 проверки Телосложения в строке у Мастера
d0 = chase()
for x_ in d0["runners"]:
    if x_["id"] == gid:
        x_["dashes"] = x_["free"]
x("UPDATE chases SET data=? WHERE campaign_id=?", (json.dumps(d0, ensure_ascii=False), cid))
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "dash", "id": str(gid)})
ok(next(x_ for x_ in chase()["runners"] if x_["id"] == gid).get("con_due") and 'name="con_roll"' in gm.get(f"/campaign/{cid}/party").get_data(as_text=True),
   "лишний рывок гоблина — у Мастера в строке «ТЕЛ Сл 10»")
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "con", "id": str(gid), "con_roll": "1"})
g2 = next(x_ for x_ in chase()["runners"] if x_["id"] == gid)
ok(g2["exh"] == 1 and not g2.get("con_due") and any("проверка Телосложения" in r_["text"] for r_ in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 3")),
   "к20 = 1 — гоблин истощён")

# истощение от погони помнится отдельно: короткий отдых снимает его целиком, обычное — нет
hero_st = lambda: A.load_char_state(torin)
with A.app.test_request_context():
    st_ = hero_st()
    ok(st_["exhaustion"] == 2 and st_["exh_chase"] == 2, "оба уровня — от погони")
    T, ctx_ = A.tracker, A.char_ctx(A.get_character(torin))
    s1, n1 = T.normalize(dict(st_, exhaustion=3)), []
    T.short_rest(s1, ctx_, n1)
    ok(s1["exhaustion"] == 1 and s1["exh_chase"] == 0 and any("после погони прошло (−2)" in x_ for x_ in n1), "короткий отдых: истощение погони прошло, обычный уровень остался")
    T.short_rest(s1, ctx_, n1)
    ok(s1["exhaustion"] == 1, "второй короткий отдых обычное истощение не снимает")
    s2 = T.normalize(dict(st_, exhaustion=4))
    T.long_rest(s2, ctx_, [])
    ok(s2["exhaustion"] == 1, "долгий отдых: −2 от погони и ещё −1 обычный")
    ok(T.normalize(dict(st_, exhaustion=1))["exh_chase"] == 1, "истощение сняли заклинанием — от погони не больше, чем осталось")
    s3 = T.normalize({"exhaustion": 1})
    T.chase_tire(s3, -1)
    ok(s3["exhaustion"] == 1, "отмена в погоне обычное истощение не трогает")

# осложнение: к20 бросает сходивший, достаётся следующему по очереди
def go(id_, act="move", **f):
    return gm.post(f"/campaign/{cid}/chase", data=dict({"csrf_token": gm.t, "action": act, "id": str(id_)}, **f))


g1, g2_ = gobs[0]["id"], gobs[1]["id"]
for i in (g1, tid, g2_):          # очередь этого раунда: гоблин 1, Торин, гоблин 2
    go(i)
go(g1)
H_ = gm.get(f"/campaign/{cid}/party").get_data(as_text=True).split('class="chase-ask"')[1].split("</form>")[0]
ok(f'<option value="{tid}" selected>Торин</option>' in H_ and f'<option value="{g1}"' not in H_, "сходил гоблин 1 — осложнение предлагается Торину: в прошлый раз он ходил следом")
go(g1, "comp", roll="1", open="0")
L_ = chase()["last"]
ok(L_["who"] == "Торин" and L_["by"] == "Гоблин 1" and not chase().get("ask") and "Осложнение, Торин:" in last_log() and "бросок: Гоблин 1" in last_log(), "осложнение досталось следующему, в логе — чей бросок")
go(tid)
go(tid, "comp", roll="1", open="0")
ok(chase()["last"]["who"] == "Гоблин 2", "после Торина — гоблин 2")
go(g2_, "comp", roll="1", open="0", to=str(tid))
ok(chase()["last"]["who"] == "Торин" and chase()["last"]["by"] == "Гоблин 2", "Мастер выбрал другого — досталось ему")
go(g2_, "out")
go(tid, "comp", roll="1", open="0")
ok(chase()["last"]["who"] == "Гоблин 1", "выбывшего очередь пропускает")
go(g2_, "out")
P_ = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("бросок: Торин" in P_ and "chase-ask" not in P_, "игрок видит, кому досталось и чей был бросок")

# спасбросок героя — окно у игрока
roll = next(i + 1 for i, t in enumerate(PC.VC.COMPLICATIONS["wild"]) if PC.AB_RX.search(t))
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "trouble", "id": str(tid), "roll": str(roll), "open": "1"})
ok(chase()["last"]["roll"] == roll and chase()["last"]["who"] == "Торин" and not chase()["last"]["by"] and "спасбросок" in chase()["last"]["text"], "осложнение по к20 записано")
gs = q("SELECT * FROM group_saves WHERE campaign_id=? ORDER BY id DESC", (cid,))
ok(gs and "Осложнение погони: Торин" in gs[0]["data"] and f"pc:{torin}" in gs[0]["data"], "спасбросок осложнения — окном у игрока")
ok(any(p["type"] == "gsave" for p in pl.get("/live").get_json()["prompts"]), "у игрока открылся спасбросок")
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "comp", "id": str(gid), "roll": "15"})
ok(chase()["last"]["text"] == "Без осложнений." and chase()["last"]["who"] == "Гоблин 1" and "к20 15, без осложнений" in last_log(), "11–20 — без осложнений")
# проверка навыка в осложнении — окном у игрока (1.3): из вариантов — лучший бонус героя
roll = next(i + 1 for i, t in enumerate(PC.VC.COMPLICATIONS["wild"]) if PC.check_options(t))
opts, dc = PC.check_options(PC.VC.COMPLICATIONS["wild"][roll - 1])
ok(opts and dc == 10, f"в строке {roll} — проверка с вариантами: {opts}")
ok(PC.check_options("Скользко: спасбросок Ловкости Сл 10; провал — упал ничком.") is None, "спасбросок — не проверка")
ok(PC.check_options("Сила (Атлетика), Ловкость (Акробатика) или Харизма (Запугивание) Сл 15")  is None
   and PC.check_options("Драка: Сила (Атлетика), Ловкость (Акробатика) или Харизма (Запугивание) Сл 15; провал")[0] == [("str", "Атлетика"), ("dex", "Акробатика"), ("cha", "Запугивание")],
   "разбор вариантов «Сила (Атлетика), Ловкость (Акробатика) или Харизма (Запугивание)»")
n0 = len(q("SELECT id FROM roll_requests"))
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "comp", "id": str(gid), "to": str(tid), "roll": str(roll), "open": "1"})
rq = q("SELECT * FROM roll_requests ORDER BY id DESC")[0]
ok(len(q("SELECT id FROM roll_requests")) == n0 + 1 and rq["dc"] == 10 and "Осложнение погони" in rq["note"] and chase()["last"].get("asked"),
   f"проверка осложнения — окном у игрока: {rq['label']}")
r = gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "comp", "id": str(gid), "roll": "25"}, follow_redirects=True)
ok("от 1 до 20" in r.get_data(as_text=True), "к20 вне 1–20 — отказ")

# скрыться
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "hide", "id": str(tid), "stealth": "1"})
ok("все видят его" in last_log() and not next(x for x in chase()["runners"] if x["id"] == tid).get("out"), "Скрытность 1 — все видят")
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "hide", "id": str(tid), "stealth": "30"})
t3 = next(x for x in chase()["runners"] if x["id"] == tid)
ok(t3["out"] and t3["result"] == "escaped" and "ушёл, его потеряли все" in last_log(), "Скрытность 30 — ушёл")

gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "round"})
ok(chase()["round"] == 2, "следующий раунд")
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "terrain", "terrain": "city"})
ok(chase()["terrain"] == "city", "местность сменилась на город")
ok(pl.post(f"/campaign/{cid}/chase", data={"csrf_token": pl.t, "action": "round"}).status_code in (302, 403) and chase()["round"] == 2,
   "игрок погоней не управляет")
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "end"})
ok(chase() is None and "Погоня закончена: ушли: Торин" in last_log(), "«Закончить» — итог в лог, дорожка пропала")
ok("chase-lane" not in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "у игрока дорожки больше нет")
r = gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "start", "pc": str(torin), f"side_pc_{torin}": "quarry"}, follow_redirects=True)
ok("хотя бы один беглец и один преследователь" in r.get_data(as_text=True) and chase() is None, "без преследователей погоня не начинается")

# своё стартовое расстояние у каждого (1.3): пусто — по умолчанию (беглец на форе, преследователь на нуле)
ok('name="pos_pc_' in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "в «Начать погоню» — поле «Старт» у героя")
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "start", "pc": str(torin), f"side_pc_{torin}": "quarry", f"pos_pc_{torin}": "25",
                                        "foe_name": ["Гоблин", "Волк"], "foe_ref": ["", ""], "foe_count": ["1", "1"], "foe_side": ["pursuer", "pursuer"],
                                        "foe_pos": ["", "10"], "gap": "60"})
pos = {x_["name"]: x_["pos"] for x_ in chase()["runners"]}
ok(pos == {"Торин": 25, "Гоблин": 0, "Волк": 10}, f"старт у каждого свой: {pos}")
ok("старт: Торин 25 фт., Гоблин 0 фт., Волк 10 фт." in last_log(), "в логе — где кто стартовал")
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "end"})

# разные скорости: летун бежит или летит — переключатель в строке; у кого скорость одна, выбирать нечего
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "start", "pc": str(torin), f"side_pc_{torin}": "pursuer",
                                        "foe_name": ["Гарпия", "Акула"], "foe_ref": ["srd:harpy", "srd:hunter-shark"], "foe_count": ["1", "1"],
                                        "foe_side": ["quarry", "quarry"], "foe_pos": ["", ""], "gap": "60"})
run = lambda name: next(r_ for r_ in chase()["runners"] if r_["name"].startswith(name))
go = lambda name, **kw: gm.post(f"/campaign/{cid}/chase", data=dict({"csrf_token": gm.t, "id": str(run(name)["id"])}, **kw), follow_redirects=True).get_data(as_text=True)
h, s_ = run("Гарпия"), run("Акула")
ok(h["ways"] == {"walk": 20, "fly": 40} and (h["mode"], h["speed"]) == ("walk", 20), "у гарпии ходьба и полёт, начинает пешком")
ok((s_["mode"], s_["speed"]) == ("swim", 40), "акула не ходит — сразу плывёт")
ok(set(run("Торин")["ways"]) == {"walk"}, "у Торина только ходьба")
page = go("Гарпия", mode="fly")
ok((run("Гарпия")["mode"], run("Гарпия")["speed"]) == ("fly", 40) and "Ход 40" in page and "летая" in page, "полетела: ход теперь 40 футов")
ok(page.count("chase-ways") == 1, "переключатель — только у гарпии")
p0 = run("Гарпия")["pos"]; go("Гарпия", action="dash")
ok(run("Гарпия")["pos"] == p0 + 80, "рывок в полёте — две скорости полёта")
ok("такой скорости нет" in go("Торин", mode="fly") and run("Торин")["mode"] == "walk", "Торин не полетит")
pg = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("летая" in pg and "chase-ways" not in pg and "Ход 40" not in pg, "игрок видит, что гарпия летит, но не её скорость")
print("ALL OK")
