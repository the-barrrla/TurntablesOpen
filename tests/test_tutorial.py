"""Туториал: вход, полный проход по главам, пауза, «Пропустить», страница «Обучение» и то, что учёба никого больше не задевает.
Сами главы шаг за шагом — test_learn.py."""
import json
import re
from common import *
import seed
from turntables import learn

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
uid = seed.uid


def html(c, url):
    return c.get(url, follow_redirects=True).get_data(as_text=True)


def state(c, path=""):
    return c.get("/tutorial/state", query_string={"path": path}).get_json()


def send(c, url, **data):
    return c.post(url, data={"csrf_token": c.t, **data})


def step(c, action, key=None, **kw):
    return send(c, "/tutorial/step", action=action, key=key or "", **kw)


def user(name):
    return q("SELECT tutorial_on, tutorial_step, tutorial_seen, learn FROM users WHERE username = ?", (name,))[0]


def worlds(name):
    return q("SELECT * FROM campaigns WHERE sandbox_user = ?", (uid[name],))


def to_outro(name):
    """Ставит человека на последний шаг его главы."""
    info = json.loads(user(name)["learn"])
    ch = next(c for c in (learn.GM if name == "gm" else learn.PLAYER) if c["key"] == info["ch"])
    x("UPDATE users SET tutorial_step = ? WHERE username = ?", (len(learn.steps_of(ch)) - 1, name))


# --- первый вход
h = html(pl, "/")
ok('id="welcome-dlg"' in h and "Полный туториал" in h and 'href="/learn"' in h.split('id="welcome-dlg"')[1], "при первом входе — полный туториал, глава на выбор или самому")
before = {t: q(f"SELECT COUNT(*) n FROM {t}")[0]["n"] for t in ("campaigns", "characters", "items", "npcs", "notes")}
r = send(pl, "/tutorial/start")
sb = worlds("pl")
ok(r.status_code == 302 and len(sb) == 1 and sb[0]["name"] == learn.PLAYER[0]["camp"], "полный туториал начинается с первой главы, в её кампании")
cid = sb[0]["id"]
s = state(pl)
ok(s["on"] and s["kind"] == "intro" and s["run"] == "all" and (s["n"], s["chapters"]) == (1, len(learn.PLAYER)), "сперва — вступление: какая глава и сколько их всего")
ok("<svg" in s["sign"] and s["camp"] == learn.PLAYER[0]["camp"], "на вступлении — знак и название выдуманной кампании")
ok("tutorial.js" in html(pl, "/") and re.search(r'skipAfter: *7\.5', html(pl, "/")), "«Пропустить» появляется через 7,5 секунды")
ok('id="welcome-dlg"' not in html(pl, "/"), "приветствие больше не показывается")

# --- учебный мир виден только своему хозяину
for who, c in (("Мастеру", gm), ("другому игроку", pl2)):
    ok(sb[0]["name"] not in html(c, "/"), f"{who} учебная кампания не видна на главной")
    ok(c.get(f"/campaign/{cid}/party").status_code == 404, f"{who} её «Отряд» недоступен")
ok(sb[0]["name"] in html(pl, "/"), "хозяину — видна")
ok(pl.get("/party").headers["Location"].endswith(f"/campaign/{cid}/party"), "«Отряд» ведёт в учебную кампанию")

# --- пауза и продолжение
step(pl, "next", "start.intro" if s["key"] == "start.intro" else s["key"])
key = state(pl)["key"]
ok(step(pl, "pause").get_json() == {"on": False} and not state(pl)["on"] and worlds("pl"), "пауза: окошка нет, кампания на месте")
h = html(pl, "/learn")
ok("Вы остановились здесь" in h and "Продолжить" in h, "на странице «Обучение» — где остановились")
send(pl, "/tutorial/start", resume=1)
ok(state(pl)["key"] == key and worlds("pl")[0]["id"] == cid, "«Продолжить» возвращает на тот же шаг той же кампании")

# --- шаг с проверкой запросом «Дальше» не пройти, чужой ключ не считается, раньше времени не закончить
st = state(pl)
while st["manual"] or st["kind"] == "intro":
    step(pl, "next", st["key"])
    st = state(pl)
step(pl, "next", st["key"])
ok(state(pl)["key"] == st["key"], "шаг с проверкой ждёт настоящего действия")
step(pl, "next", "fight.ini")
ok(state(pl)["key"] == st["key"] and step(pl, "finish").status_code == 409, "чужой шаг и «Готово» раньше времени не принимаются")

# --- конец главы: следующая глава, другой мир
to_outro("pl")
st = state(pl)
ok(st["kind"] == "outro" and not st["last"] and st["next"] == learn.PLAYER[1]["title"], "в конце главы названа следующая")
go = step(pl, "next", st["key"]).get_json()["go"]
sb = worlds("pl")
ok(len(sb) == 1 and sb[0]["name"] == learn.PLAYER[1]["camp"] and pl.get(go, follow_redirects=True).status_code == 200, "дальше — вторая глава в своей кампании, прежней больше нет")
ok(json.loads(user("pl")["learn"])["done"] == [learn.PLAYER[0]["key"]], "первая глава отмечена пройденной")

# --- пропустить главу и пропустить всё
go = step(pl, "skip", what="chapter").get_json()
ok(go["on"] and worlds("pl")[0]["name"] == learn.PLAYER[2]["camp"] and learn.PLAYER[1]["key"] not in json.loads(user("pl")["learn"])["done"],
   "«Пропустить главу»: следующая глава, а эта пройденной не считается")
out = step(pl, "skip", what="all").get_json()
ok(out == {"on": False, "go": "/learn"} and not worlds("pl") and user("pl")["tutorial_on"] == 0, "«Пропустить» посреди туториала: учебной кампании больше нет")
ok({t: q(f"SELECT COUNT(*) n FROM {t}")[0]["n"] for t in before} == before, "после обучения в базе ничего лишнего не осталось")

# --- продолжить полный туториал с первой непройденной, начать с начала
h = html(pl, "/learn")
ok(f"Продолжить с главы «{learn.PLAYER[1]['title']}»" in h and "С самого начала" in h and f"Пройдено 1 из {len(learn.PLAYER)}" in h, "страница помнит, что пройдено")
send(pl, "/tutorial/start")
ok(worlds("pl")[0]["name"] == learn.PLAYER[1]["camp"], "полный туториал продолжается с первой непройденной главы")
send(pl, "/tutorial/start", restart=1)
ok(worlds("pl")[0]["name"] == learn.PLAYER[0]["camp"] and json.loads(user("pl")["learn"])["done"] == [], "«С самого начала» — снова первая глава")

# --- одна глава со страницы «Обучение»
send(pl, "/tutorial/start", ch="loot")
to_outro("pl")
st = state(pl)
ok(st["run"] == "one" and st["last"] and st["next"] == "", "одна глава на этом и кончается")
ok(step(pl, "finish").get_json() == {"on": False, "go": "/learn"} and not worlds("pl"), "«Готово» возвращает на «Обучение», кампании нет")
ok(json.loads(user("pl")["learn"])["done"] == ["loot"] and 'class="lrn-ch done" data-ch="loot"' in html(pl, "/learn"), "глава отмечена")
ok(send(pl, "/tutorial/start", ch="admin").status_code == 404 and send(pl, "/tutorial/start", ch="нет").status_code == 404 and not worlds("pl"),
   "глав Мастера у игрока нет")

# --- последняя глава полного туториала
x("UPDATE users SET learn = ? WHERE username = 'pl'", (json.dumps({"done": [c["key"] for c in learn.PLAYER[:-1]]}),))
send(pl, "/tutorial/start")
to_outro("pl")
ok(state(pl)["last"] and worlds("pl")[0]["name"] == learn.PLAYER[-1]["camp"], "после последней главы туториал заканчивается")
step(pl, "finish")
ok(f"Пройдено {len(learn.PLAYER)} из {len(learn.PLAYER)}" in html(pl, "/learn") and "Пройти ещё раз" in html(pl, "/learn"), "пройдено всё — можно ещё раз")

# --- на странице «Обучение» есть каждая глава своей роли
for who, c, lst in (("игрока", pl, learn.PLAYER), ("Мастера", gm, learn.GM)):
    h = html(c, "/learn")
    ok([m for m in re.findall(r'data-ch="(\w+)"', h)] == [ch["key"] for ch in lst] and all(ch["camp"] in h for ch in lst), f"страница «Обучение» {who}: все главы, {len(lst)}")

# --- Мастер: своя кампания, игроков не касается, его учёба не мешает чужой
send(gm, "/tutorial/start", ch="rulings")
send(pl, "/tutorial/start", ch="rules")
ok(worlds("gm")[0]["name"] not in html(pl, "/") and worlds("pl")[0]["name"] not in html(gm, "/"), "учебные кампании Мастера и игрока друг другу не видны")
mine = q("SELECT COUNT(*) n FROM rulings WHERE campaign_id = ? AND status = 'pending'", (worlds("gm")[0]["id"],))[0]["n"]
ok(mine and gm.get("/live").get_json()["rulings"]["n"] == mine, "в очереди Мастера — только вопрос из его главы, без чужой учёбы")
cid = worlds("pl")[0]["id"]
x("DELETE FROM combats WHERE campaign_id = ?", (cid,))
x("DELETE FROM toasts WHERE user_id = ?", (uid["pl"],))
x("INSERT INTO combats (campaign_id, updated_at) VALUES (?, ?)", (cid, A.now()))      # учебный бой, где урон точно был
cb = q("SELECT * FROM combats WHERE campaign_id = ?", (cid,))[0]
x("INSERT INTO combat_events (campaign_id, combat_id, effect, amount, created_at) VALUES (?, ?, 'damage', 5, ?)", (cid, cb["id"], A.now()))
with A.app.test_request_context():
    A.finish_combat_report(cid, cb)
    A.get_db().commit()
ok([t["user_id"] for t in q("SELECT user_id FROM toasts WHERE text LIKE 'Итоги боя%'")] == [uid["pl"]], "итоги учебного боя — только тому, кто учится")
ok(not q("SELECT 1 FROM toasts WHERE user_id = ?", (uid["gm"],)), "уведомлений Мастеру от учёбы игрока нет")
step(gm, "skip", what="all")
step(pl, "skip", what="all")
ok(not worlds("gm") and not worlds("pl") and not q("SELECT 1 FROM rulings"), "после выхода вопросы учёбы убраны")

# --- учебную кампанию удалили руками — окошко просто уходит
send(pl, "/tutorial/start", ch="start")
with A.app.app_context():
    A.tutorial_delete(worlds("pl")[0]["id"])
    A.get_db().commit()
ok(state(pl) == {"on": False} and user("pl")["tutorial_on"] == 0 and pl.get("/learn").status_code == 200, "кампании нет — туториал закончен без ошибки")
# старая запись из прежнего туториала (шаг есть, главы нет) тоже не мешает
x("UPDATE users SET tutorial_on = 1, tutorial_step = 17, learn = '' WHERE username = 'pl'")
ok(state(pl) == {"on": False} and pl.get("/").status_code == 200, "недоконченный прежний туториал закрывается сам")
ok("help-q" in html(pl, "/campaign/1/party"), "подсказки «?» на странице остались")
print("ALL OK")
