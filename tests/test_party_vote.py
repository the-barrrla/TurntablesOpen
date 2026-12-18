"""Голосование отряда: Мастер задаёт вопрос и варианты, игроки голосуют по одному разу и могут
передумать, счёт виден всем, имена — только при открытом голосовании; закрытие пишет итог в лог, отмена — ничего;
состояние уходит игрокам (/live) и телевизору (/tv/state)."""
from common import *  # noqa
import seed  # noqa: F401
import json
from datetime import datetime, timedelta
from turntables import party_vote as PV

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
out = client("stranger")          # пользователь без героя и не в кампании
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
url, cast = f"/campaign/{cid}/vote", f"/campaign/{cid}/vote/cast"
FETCH = {"X-Requested-With": "fetch"}


def start(c=gm, **kw):
    data = {"csrf_token": c.t, "action": "start", "q": "Куда идём?", "opt": ["В лес", "В город", "Назад"]}
    data.update(kw)
    return c.post(url, data=data, headers=FETCH)


def text_of(resp):
    return json.dumps(resp.get_json(), ensure_ascii=False)


def last_log():
    return q("SELECT text, kind FROM log_entries ORDER BY id DESC LIMIT 1")[0]


# --- чистые функции ---
ok(PV.clean_options(["  В  лес ", "в лес", "", "В город"]) == ["В лес", "В город"], "варианты: без пустых и повторов, пробелы сжаты")
ok(len(PV.clean_options([str(i) for i in range(9)])) == 6, "вариантов не больше шести")
ok(PV.tally(3, {1: 0, 2: 0, 3: 2, 4: 7}) == [2, 0, 1], "подсчёт: голос за несуществующий вариант не считается")
ok(PV.winners([2, 0, 1]) == [0] and PV.winners([2, 2, 0]) == [0, 1] and PV.winners([0, 0]) == [], "победитель, ничья, никто")
ok("выбрано «В лес» — 2 голоса из 3" in PV.result_text("Куда?", ["В лес", "В город"], [2, 1]), "итог: победитель и счёт")
ok("ничья — «А» и «Б», по 1 голосу" in PV.result_text("Куда?", ["А", "Б"], [1, 1]), "итог: ничья")
ok(PV.result_text("Куда?", ["А", "Б"], [0, 0]).endswith("никто не проголосовал."), "итог: никто не голосовал")
ok("(Торин)" in PV.result_text("Куда?", ["А", "Б"], [1, 0], {0: ["Торин"]}), "итог открытого голосования — с именами")

# --- кто может запускать ---
ok(pl.get("/live").get_json()["vote"] == [], "без голосования в опросе пусто")
ok(start(pl).status_code in (302, 403), "игрок голосование не запускает")
ok(q("SELECT COUNT(*) AS n FROM party_votes")[0]["n"] == 0, "и запись не появилась")
r = start(q="")
ok(r.status_code == 400 and "вопрос" in r.get_json()["error"], "без вопроса — ошибка")
r = start(opt=["В лес", "в лес", ""])
ok(r.status_code == 400 and "два" in r.get_json()["error"], "нужно два разных варианта")
ok(pl.post(cast, data={"csrf_token": pl.t, "option": "0"}).status_code == 400, "пока голосования нет, голос не принимается")

# --- тайное голосование: счёт виден, имена — нет ---
r = start()
v = r.get_json()["vote"]
ok(r.status_code == 200 and v["status"] == "open" and v["q"] == "Куда идём?" and [o["t"] for o in v["options"]] == ["В лес", "В город", "Назад"],
   "Мастер запустил голосование")
ok(v["admin"] and v["voters"] == 2 and v["total"] == 0 and v["waiting"] == ["Торин", "Элара"] and not v["all_in"], "Мастер видит, от кого ждём голос")
ok(start().status_code == 400, "второе голосование поверх идущего не начать")
ok(q("SELECT COUNT(*) AS n FROM log_entries WHERE text LIKE 'Голосование%'")[0]["n"] == 0, "запуск в лог не пишется")

mine = pl.get("/live").get_json()["vote"]
ok(len(mine) == 1 and mine[0]["cid"] == cid and mine[0]["mine"] is None and mine[0]["can_vote"], "игрок получает голосование в опросе")
ok("waiting" not in mine[0] and "voted" not in mine[0], "игроку не видно, кто ещё думает")
ok(out.get("/live").get_json()["vote"] == [], "посторонний голосование не видит")
ok(out.post(cast, data={"csrf_token": out.t, "option": "0"}).status_code == 403, "посторонний не голосует")
ok(gm.post(cast, data={"csrf_token": gm.t, "option": "0"}).status_code == 403, "Мастер не голосует")
ok(pl.post(cast, data={"csrf_token": pl.t, "option": "9"}).status_code == 400, "несуществующий вариант отклонён")

r = pl.post(cast, data={"csrf_token": pl.t, "option": "0"})
v = r.get_json()["vote"]
ok(r.status_code == 200 and v["mine"] == 0 and v["options"][0]["n"] == 1 and v["total"] == 1, "голос игрока учтён")
r = pl.post(cast, data={"csrf_token": pl.t, "option": "1"})
v = r.get_json()["vote"]
ok(v["mine"] == 1 and [o["n"] for o in v["options"]] == [0, 1, 0] and v["total"] == 1, "голос можно поменять — он остаётся один")
other = pl2.get("/live").get_json()["vote"][0]
ok(other["mine"] is None and [o["n"] for o in other["options"]] == [0, 1, 0], "другой игрок видит счёт, но не свой голос")
ok("Торин" not in text_of(pl2.get("/live")), "тайное: имён голосовавших у игроков нет")
gv = gm.get("/live").get_json()["vote"][0]
ok(gv["voted"] == ["Торин"] and gv["waiting"] == ["Элара"], "Мастер видит, кто проголосовал, а кто думает")
ok(all(o["who"] == [] for o in gv["options"]), "но не видит, кто за что (тайное)")

tv_html = gm.get("/tv").get_data(as_text=True)
ok("vote.js" in tv_html and "vote.css" in tv_html, "ТВ подключает экран голосования")
tv = gm.get("/tv/state").get_json()["vote"]
ok(tv["q"] == "Куда идём?" and [o["n"] for o in tv["options"]] == [0, 1, 0] and tv["voters"] == 2, "столбики — в опросе телевизора")
ok("mine" not in tv and "waiting" not in tv and "Торин" not in json.dumps(tv, ensure_ascii=False), "телевизору — только вопрос и счёт")

pl2.post(cast, data={"csrf_token": pl2.t, "option": "1"})
ok(gm.get("/live").get_json()["vote"][0]["all_in"], "все проголосовали — Мастеру подсказка")

# --- закрытие: итог в лог и на экраны ---
ok(pl.post(url, data={"csrf_token": pl.t, "action": "close"}).status_code in (302, 403), "игрок голосование не закрывает")
r = gm.post(url, data={"csrf_token": gm.t, "action": "close"}, headers=FETCH)
v = r.get_json()["vote"]
ok(r.status_code == 200 and v["status"] == "closed" and v["win"] == [1] and not v["tie"], "закрыто: победил второй вариант")
log = last_log()
ok(log["text"] == "Голосование отряда «Куда идём?»: выбрано «В город» — 2 голоса из 2." and log["kind"] == "scene", "итог записан в лог")
res = pl.get("/live").get_json()["vote"][0]
ok(res["status"] == "closed" and res["win"] == [1] and res["can_vote"] is False and res["left"] > 0, "итог приходит игроку")
ok(gm.get("/tv/state").get_json()["vote"]["win"] == [1], "и телевизору")
ok(pl.post(cast, data={"csrf_token": pl.t, "option": "0"}).status_code == 400, "после закрытия голос не принимается")
ok(gm.post(url, data={"csrf_token": gm.t, "action": "close"}, headers=FETCH).status_code == 400, "дважды не закрыть")
x("UPDATE party_votes SET closed_at = ?", ((datetime.now() - timedelta(seconds=PV.SHOW_RESULT + 5)).strftime(PV.TS),))
ok(pl.get("/live").get_json()["vote"] == [] and gm.get("/tv/state").get_json()["vote"] is None, "через полминуты итог с экранов уходит")

# --- открытое голосование: имена под вариантами; ничья ---
r = start(q="Кого спасаем?", opt=["Купца", "Стражника"], names="1")
ok(r.get_json()["vote"]["names"] is True, "открытое голосование")
pl.post(cast, data={"csrf_token": pl.t, "option": "0"})
pl2.post(cast, data={"csrf_token": pl2.t, "option": "1"})
seen = pl2.get("/live").get_json()["vote"][0]
ok(seen["options"][0]["who"] == ["Торин"] and seen["options"][1]["who"] == ["Элара"], "открытое: игроки видят, кто за что")
ok(gm.get("/tv/state").get_json()["vote"]["options"][0]["who"] == ["Торин"], "и телевизор")
v = gm.post(url, data={"csrf_token": gm.t, "action": "close"}, headers=FETCH).get_json()["vote"]
ok(v["tie"] and v["win"] == [0, 1], "ничья: победителя нет")
ok(last_log()["text"] == "Голосование отряда «Кого спасаем?»: ничья — «Купца» и «Стражника», по 1 голосу. Решает Мастер.", "ничья — в логе")
x("UPDATE party_votes SET closed_at = ?", ((datetime.now() - timedelta(seconds=PV.SHOW_RESULT + 5)).strftime(PV.TS),))

# --- отмена: без следа ---
n_log = q("SELECT COUNT(*) AS n FROM log_entries")[0]["n"]
start(q="Отменим?", opt=["Да", "Нет"])
pl.post(cast, data={"csrf_token": pl.t, "option": "0"})
r = gm.post(url, data={"csrf_token": gm.t, "action": "cancel"}, headers=FETCH)
ok(r.status_code == 200 and r.get_json()["vote"] is None, "Мастер отменил голосование")
ok(pl.get("/live").get_json()["vote"] == [] and gm.get("/tv/state").get_json()["vote"] is None, "оно пропало у игроков и с телевизора")
ok(q("SELECT COUNT(*) AS n FROM log_entries")[0]["n"] == n_log, "отмена в лог не пишется")
ok(q("SELECT status FROM party_votes ORDER BY id DESC LIMIT 1")[0]["status"] == "cancelled", "запись помечена отменённой")

# --- никто не проголосовал; голосует только игрок кампании со своим героем или приглашением ---
start(q="Тишина?", opt=["Да", "Нет"])
gm.post(url, data={"csrf_token": gm.t, "action": "close"}, headers=FETCH)
ok(last_log()["text"] == "Голосование отряда «Тишина?»: никто не проголосовал.", "пустое голосование — так и записано")

# --- страница «Отряд»: кнопка только у Мастера ---
ok('data-vote-new="%d"' % cid in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "у Мастера на «Отряде» кнопка «Голосование»")
page = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("data-vote-new" not in page and "vote.js" in page and "vote.css" in page, "у игрока кнопки нет, но окно голосования подключено")
print("ALL OK")
