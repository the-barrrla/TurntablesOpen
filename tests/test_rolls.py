"""«Мастер просит бросок»: окно у игрока без Сл, ввод выпавшего, итог только у Мастера."""
import json
import re
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]

h = gm.get(f"/campaign/{cid}/rolls").get_data(as_text=True)
ok("Мастер просит бросок" in h and 'value="skill:perception"' in h and "Торин" in h, "у Мастера — страница просьбы о броске")
ok(pl.get(f"/campaign/{cid}/rolls").status_code == 403, "игроку страница закрыта")
party_html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok('data-dialog="roll-dialog"' in party_html and 'id="roll-dialog"' in party_html, "«Бросок» открывает окно в «Отряде»")
panel = gm.get(f"/campaign/{cid}/rolls?panel=1").get_data(as_text=True)
ok('class="roll-ask"' in panel and 'id="roll-results"' in panel and "Торин" in panel, "форма и результаты доступны для окна")

# просьба: Восприятие, Сл 15 — обоим; Элара с преимуществом отдельной просьбой
r = gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "check": "skill:perception", "dc": "15", "adv": "", "note": "Шорох за дверью",
                                            "hero": [torin, elara]})
ok(r.status_code == 302, "просьба отправлена")
rq = q("SELECT * FROM roll_requests ORDER BY id DESC LIMIT 1")[0]
ok(rq["label"] == "Восприятие" and rq["dc"] == 15 and len(q("SELECT * FROM roll_request_to WHERE request_id = ?", (rq["id"],))) == 2,
   "в базе: проверка, Сл и два героя")
bad = gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "check": "skill:nonsense", "hero": [torin]})
ok(len(q("SELECT id FROM roll_requests")) == 1, "неизвестная проверка отклонена")
ok(gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "check": "skill:stealth"}).status_code == 302 and len(q("SELECT id FROM roll_requests")) == 1,
   "без героев ничего не создаётся")

L1, L2, G = pl.get("/live").get_json(), pl2.get("/live").get_json(), gm.get("/live").get_json()
ok(len(L1["rolls"]) == 1 and L1["rolls"][0]["hero"] == "Торин" and L1["rolls"][0]["label"] == "Восприятие", "Торин получает окно")
ok(len(L2["rolls"]) == 1 and L2["rolls"][0]["hero"] == "Элара", "Элара — своё")
ok(G["rolls"] == [], "Мастеру окно не приходит")
ok("dc" not in L1["rolls"][0], "Сл игроку не передаётся")
_r = L1["rolls"][0]
ok(_r["parts"] and sum(v for _, v in _r["parts"]) == _r["bonus_n"] and all(isinstance(n, str) for n, _ in _r["parts"]),
   f"в окне — из чего бонус (сумма частей = бонусу): {_r['parts']}")
ok(q("SELECT delivered_at FROM roll_request_to WHERE character_id = ?", (torin,))[0]["delivered_at"], "открылось — отмечено «доставлено»")

# ответ
url_t = L1["rolls"][0]["url"]
ok(pl2.post(url_t, data={"csrf_token": pl2.t, "die1": "10"}).status_code == 403, "за чужого героя бросить нельзя")
ok(pl.post(url_t, data={"csrf_token": pl.t, "die1": "21"}).status_code == 400 and pl.post(url_t, data={"csrf_token": pl.t, "die1": "0"}).status_code == 400,
   "значение вне 1–20 отклонено")
ok(pl.post(url_t, data={"csrf_token": pl.t, "die1": "14"}).get_json()["ok"], "Торин ввёл 14")
t = q("SELECT * FROM roll_request_to WHERE character_id = ?", (torin,))[0]
ok(t["die1"] == 14 and t["rolled"] == 14, "результат сохранён")
ok(pl.post(url_t, data={"csrf_token": pl.t, "die1": "20"}).status_code == 409, "второй раз ответить нельзя")
ok(pl.get("/live").get_json()["rolls"] == [], "окно у Торина закрылось")
log = q("SELECT text, gm_only FROM log_entries ORDER BY sort DESC LIMIT 1")[0]
bonus = t["bonus"]
ok("Торин" in log["text"] and f"= {14 + bonus}" in log["text"] and log["gm_only"] == 1 and ("успех" in log["text"] or "провал" in log["text"]),
   "в логе — итог и вердикт, только для Мастера")
h = gm.get(f"/campaign/{cid}/rolls").get_data(as_text=True)
ok(str(14 + bonus) in h and "ждём" in h, "Мастер видит итог Торина и ожидание Элары")
player_live = pl.get("/live").get_json()
ok(player_live["rolls"] == [] and log["text"] not in json.dumps(player_live, ensure_ascii=False),
   "игроку не отдаётся закрытый бросок и его запись в логе")
def _keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from _keys(v)
    elif isinstance(o, list):
        for v in o:
            yield from _keys(v)
ok(not {"dc", "rolled", "die1", "die2"} & set(_keys(player_live)),
   "в ответе игроку нет полей Сл и итога броска (проверка по полям, а не по числу)")

# преимущество и помеха
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "check": "save:dex", "adv": "adv", "hero": [elara]})
L2 = pl2.get("/live").get_json()["rolls"]
ok(any(r_["label"] == "Спасбросок: Ловкость" and r_["adv"] == "adv" for r_ in L2), "спасбросок с преимуществом — две кости в окне")
ur = next(r_["url"] for r_ in L2 if r_["adv"] == "adv")
ok(pl2.post(ur, data={"csrf_token": pl2.t, "die1": "5"}).status_code == 400, "при преимуществе нужны обе кости")
pl2.post(ur, data={"csrf_token": pl2.t, "die1": "5", "die2": "17"})
ok(q("SELECT rolled FROM roll_request_to WHERE character_id = ? AND die1 = 5", (elara,))[0]["rolled"] == 17, "преимущество: учтена большая")

# закрыть и удалить
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "check": "init:", "hero": [torin]})
ok(len(pl.get("/live").get_json()["rolls"]) == 1, "просьба об инициативе дошла")
rid = q("SELECT id FROM roll_requests ORDER BY id DESC LIMIT 1")[0]["id"]
ok(pl.post(f"/roll/{rid}/close", data={"csrf_token": pl.t}).status_code == 403, "закрыть может только Мастер")
gm.post(f"/roll/{rid}/close", data={"csrf_token": gm.t})
ok(pl.get("/live").get_json()["rolls"] == [], "после закрытия окно исчезло")
gm.post(f"/roll/{rid}/delete", data={"csrf_token": gm.t})
ok(not q("SELECT 1 FROM roll_requests WHERE id = ?", (rid,)), "просьба удалена")

# режим выбирает игрок: просьба задаёт лишь начальный
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "check": "ability:str", "adv": "", "hero": [torin]})
L = pl.get("/live").get_json()["rolls"]
ok(len(L) == 1 and L[0]["adv"] == "", "по просьбе — обычный бросок")
ok(pl.post(L[0]["url"], data={"csrf_token": pl.t, "mode": "dis", "die1": "9"}).status_code == 400, "выбрана помеха — нужны обе кости")
ok(pl.post(L[0]["url"], data={"csrf_token": pl.t, "mode": "dis", "die1": "9", "die2": "4"}).get_json()["ok"], "игрок бросил с помехой")
t = q("SELECT * FROM roll_request_to WHERE request_id = (SELECT MAX(id) FROM roll_requests)")[0]
ok(t["mode"] == "dis" and t["rolled"] == 4, "учтена меньшая кость, режим сохранён")
ok("(с помехой)" in q("SELECT text FROM log_entries ORDER BY sort DESC LIMIT 1")[0]["text"], "в логе — режим")
ok("с помехой" in gm.get(f"/campaign/{cid}/rolls").get_data(as_text=True), "Мастер видит, что режим сменили")

# значок на карточке героя: ждём / ответ отправлен; видят Мастер и владелец
for r_ in q("SELECT id FROM roll_requests WHERE closed = 0"):
    gm.post(f"/roll/{r_['id']}/close", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "check": "skill:stealth", "dc": "12", "hero": [torin]})
ok("roll-mark wait" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "Мастер видит «ждём бросок»")
ok("roll-mark wait" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "владелец видит «ждём бросок»")
ok("roll-mark" not in pl2.get(f"/campaign/{cid}/party").get_data(as_text=True), "чужой игрок значка не видит")
url_s = pl.get("/live").get_json()["rolls"][0]["url"]
pl.post(url_s, data={"csrf_token": pl.t, "die1": "12"})
for who, cl in (("Мастер", gm), ("владелец", pl)):
    hp = cl.get(f"/campaign/{cid}/party").get_data(as_text=True)
    ok("roll-mark done" in hp and "ответ отправлен" in hp, f"{who} видит «ответ отправлен»")
ok("roll-mark" not in pl2.get(f"/campaign/{cid}/party").get_data(as_text=True), "чужой игрок и ответа не видит")
ok(" 12" not in "".join(re.findall(r'roll-mark[^>]*>[^<]*<[^>]*>[^<]*', pl.get(f"/campaign/{cid}/party").get_data(as_text=True))), "в значке нет результата")
rid2 = q("SELECT id FROM roll_requests ORDER BY id DESC LIMIT 1")[0]["id"]
gm.post(f"/roll/{rid2}/close", data={"csrf_token": gm.t})
ok("roll-mark" not in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "после закрытия значок убран")
r = gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "check": "skill:perception", "hero": [torin]},
            headers={"X-Requested-With": "fetch"})
ok(r.status_code == 200 and r.get_json()["ok"], "просьба из окна отправляется без перехода на страницу")

# несколько проверок сразу + НПС: по просьбе на каждую проверку, итог НПС вписывает Мастер
for r_ in q("SELECT id FROM roll_requests WHERE closed = 0"):
    gm.post(f"/roll/{r_['id']}/close", data={"csrf_token": gm.t})
npc = q("SELECT id FROM npcs ORDER BY id")[0]["id"]
before = len(q("SELECT id FROM roll_requests"))
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "check": ["skill:stealth", "save:dex", "ability:str"], "dc": "13",
                                        "hero": [torin], "npc": [npc]})
new = q("SELECT * FROM roll_requests ORDER BY id DESC LIMIT 3")
ok(len(q("SELECT id FROM roll_requests")) == before + 3 and {r_["label"] for r_ in new} == {"Скрытность", "Спасбросок: Ловкость", "Проверка: Сила"},
   "несколько проверок — по просьбе на каждую")
ok(all(len(q("SELECT * FROM roll_request_npc WHERE request_id = ?", (r_["id"],))) == 1 for r_ in new), "НПС добавлен в каждую просьбу")
ok(len(pl.get("/live").get_json()["rolls"]) == 3, "игрок получает три окна")
panel = gm.get(f"/campaign/{cid}/rolls?panel=1").get_data(as_text=True)
ok("Сейчас бросают" in panel and "Навыки" in panel and "Спасброски" in panel and "Проверки характеристик" in panel
   and "Прошлые просьбы" in panel and 'name="npc"' in panel, "активные просьбы — по разделам; есть НПС и «Прошлые просьбы»")
ok(gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True).count('data-rq-enter') >= 6, "поля ввода у героев и НПС")
rid_n = new[0]["id"]
ok(pl.post(f"/roll/{rid_n}/npc/{npc}", data={"csrf_token": pl.t, "total": "15"}).status_code == 403, "итог НПС вписывает только Мастер")
ok(gm.post(f"/roll/{rid_n}/npc/{npc}", data={"csrf_token": gm.t, "total": "x"}).status_code == 400, "итог НПС — число")
ok(gm.post(f"/roll/{rid_n}/npc/{npc}", data={"csrf_token": gm.t, "total": "15"}).get_json()["ok"], "Мастер вписал итог НПС")
live = gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True)
ok("rq-box done pass" in live, "прошедший бросок подсвечен как успех (15 при Сл 13)")
gm.post(f"/roll/{new[1]['id']}/npc/{npc}", data={"csrf_token": gm.t, "total": "5"})
ok("rq-box done fail" in gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True), "проваленный бросок подсвечен как провал")
ok(gm.post(new[2]["id"] and f"/roll/{new[2]['id']}/{torin}", data={"csrf_token": gm.t, "die1": "10"}).get_json()["ok"], "Мастер может вписать бросок за игрока")
gm.post(f"/roll/{rid_n}/close", data={"csrf_token": gm.t})
live = gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True)
ok(live.split("Прошлые просьбы")[1].count("roll-sent") >= 1, "завершённая просьба ушла в «Прошлые просьбы»")
# у каждой проверки своя Сл
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "check": ["skill:arcana", "skill:history"], "dc:skill:arcana": "11", "dc:skill:history": "17", "hero": [torin]})
dcs = {r_["label"]: r_["dc"] for r_ in q("SELECT label, dc FROM roll_requests ORDER BY id DESC LIMIT 2")}
ok(dcs == {"Магия": 11, "История": 17}, "у каждой проверки своя Сл")
print("ALL OK")
