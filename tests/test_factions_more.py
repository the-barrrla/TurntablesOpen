"""Фракции, вторая часть (turntables/faction_*.py): «Кому это важно?», планы и недели, лавки и договоры, звания, долги, владения на карте,
итоги сессии, письма с печатью. Тайное ищется в ответах сервера игроку и телевизору."""
import json
import re
from common import *  # noqa: F401,F403
import seed
from vtt_util import tv_client

gm, cid = seed.gm, seed.cid
pl, pl2, tv = client("pl", create=False), client("pl2", create=False), tv_client(gm)
hid = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
FETCH = {"X-Requested-With": "fetch"}


def send(url, good=True, c=None, **data):
    c = c or gm
    r = c.post(url, data={"csrf_token": c.t, **data}, headers=FETCH)
    j = r.get_json() if r.is_json else {}
    ok(bool(j.get("ok")) is good, f"{data.get('action')}: {r.status_code} {j.get('error') or j.get('text')}")
    return j


def all_(good=True, **data):
    return send(f"/campaign/{cid}/factions/edit", good, **data)


def ed(fid, good=True, **data):
    return send(f"/faction/{fid}/edit", good, **data)


def new(name, preset=""):
    return int(all_(action="new", name=name, preset=preset)["url"].rsplit("/", 1)[1])


def text(r):
    raw = r.get_data(as_text=True)
    return json.dumps(r.get_json(), ensure_ascii=False) if r.is_json else re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), raw)          # tojson на странице прячет русские слова


def leaks(word, c=None, urls=()):
    """Где игрок или телевизор встретят слово."""
    c = c or pl
    base = ["/tv/state", "/tv"] if c is tv else [f"/campaign/{cid}/factions", f"/campaign/{cid}/party", "/live", "/", f"/campaign/{cid}/log", *(f"/faction/{r['id']}" for r in q("SELECT id FROM factions"))]
    return [u for u in [*base, *urls] if word in text(c.get(u))]


def score(fid):
    with A.app.test_request_context():
        return A.fac.book(cid)[fid].score


def asks():
    return q("SELECT * FROM faction_asks WHERE campaign_id = ? ORDER BY id", (cid,))


# ================= «Кому это важно?» =================
def thread(title, kind="quest"):
    return x("INSERT INTO journal_threads (campaign_id, title, kind, created_at, updated_at) VALUES (?, ?, ?, ?, ?)", (cid, title, kind, A.now(), A.now()))


t0 = thread("Без фракций")
gm.post(f"/journal/{t0}", data={"csrf_token": gm.t, "action": "status", "status": "done"})
ok(not asks(), "фракций нет: вопросов нет")
g1, g2, g3 = new("Стража", "guard"), new("Гильдия", "thieves"), new("Культ", "cult")
ed(g1, action="known", v="1")
ed(g2, action="known", v="1")
all_(action="link", a=g1, b=g2, kind="war", shown="1")

t9 = thread("Кто убил мельника?", "question")
gm.post(f"/journal/{t9}", data={"csrf_token": gm.t, "action": "status", "status": "done"})
ok(not asks(), "ответ на вопрос из журнала — не дело")
t1 = thread("Вернуть печать")
pl.post(f"/journal/{t1}", data={"csrf_token": pl.t, "action": "status", "status": "done"})
ok(len(asks()) == 1 and asks()[0]["why"] == "Выполнено: Вернуть печать", "игрок закрыл дело: Мастеру вопрос с причиной")
ok(q("SELECT 1 FROM toasts t JOIN users u ON u.id = t.user_id WHERE u.is_admin = 1 AND t.text LIKE 'Кому это важно?%'"), "и уведомление")
ok(not q("SELECT 1 FROM toasts t JOIN users u ON u.id = t.user_id WHERE u.is_admin = 0 AND t.text LIKE 'Кому это важно?%'"), "игрокам уведомления нет")
ok(not leaks("Кому это важно"), "у игроков вопроса нет")
gm.post(f"/journal/{t1}", data={"csrf_token": gm.t, "action": "status", "status": "done"})
ok(len(asks()) == 1, "тот же статус ещё раз: вопрос один")
gm.post(f"/journal/{t1}", data={"csrf_token": gm.t, "action": "status", "status": "open"})
ok(not asks(), "дело снова открыто: вопрос снят")
gm.post(f"/journal/{t1}", data={"csrf_token": gm.t, "action": "status", "status": "failed"})
ok(asks()[0]["title"] == "Провалено: Вернуть печать", "провал — тоже повод")
aid = asks()[0]["id"]
all_(False, action="deed", ask=aid, why="x", show="all")
ok(pl.post(f"/campaign/{cid}/factions/edit", data={"csrf_token": pl.t, "action": "deed", "ask": aid, f"d{g1}": "2"}, headers=FETCH).status_code in (302, 403, 404) and asks(), "игрок не отвечает")
all_(action="deed", ask=aid, why="Печать вернули", show="all", **{f"d{g1}": "2", f"d{g2}": "-1", f"d{g3}": "0"})
ok((score(g1), score(g2), score(g3)) == (2, -1, 0) and not asks(), "ответ записан, вопрос закрыт")
ok("Кому ещё это важно" not in text(gm.get(f"/campaign/{cid}/factions")), "о тех, кого Мастер отметил сам, второй раз не спрашивают")
all_(False, action="deed", ask=aid, **{f"d{g1}": "2"})

ed(g3, action="set", name="Культ", ranks="Фанатик")


def fight(*names):
    j = {"csrf_token": gm.t, "action": "start", "pc": [hid["Торин"]], "enemies": json.dumps([{"enemy_name": n, "enemy_count": "1", "enemy_hp": "9"} for n in names], ensure_ascii=False)}
    gm.post(f"/campaign/{cid}/combat", data=j)
    ok(q("SELECT 1 FROM combats WHERE campaign_id = ?", (cid,)), "бой идёт")
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})


fight("Волк")
ok(not asks(), "бой с волком фракциям не важен")
fight("Стражник 2", "Фанатик", "Волк")
r = asks()
ok(len(r) == 1 and json.loads(r[0]["hint"]) == {str(g1): -1, str(g3): -1} and "Волк" not in r[0]["title"], f"бой со стражником и фанатиком: {[dict(z) for z in r]}")
all_(action="nobody", ask=r[0]["id"])
ok(not asks() and score(g1) == 2, "«Никому»: ничего не изменилось")

# ================= планы и недели =================
def plan(title):
    return q("SELECT * FROM faction_plans WHERE title = ?", (title,))[0]


def undo():
    gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})


def stage():
    return text(tv.get(f"/tv/state?cid={cid}"))


ed(g3, False, action="plan", title="Вскрыть печать", what="Мёртвые вышли", size="4", shown="1")
ed(g3, action="plan", title="Вскрыть печать", what="Мёртвые вышли", size="4")
ed(g3, False, action="plan", title=" ", size="4")
ed(g1, action="plan", title="Очистить доки", what="Порт под замком", size="6", shown="1")
p3, p1 = plan("Вскрыть печать")["id"], plan("Очистить доки")["id"]
ed(g3, action="plan_step", plan=p3, v="1")
ok(plan("Вскрыть печать")["filled"] == 1 and not leaks("Вскрыть печать") and not leaks("Вскрыть печать", tv), "скрытый план: ни игрокам, ни на телевизор")
ed(g1, action="plan_step", plan=p1, v="1")
ok(leaks("Очистить доки") and "1 из 6" in text(pl.get(f"/faction/{g1}")), "открытый план игроки видят")
ok(not leaks("Порт под замком") and not leaks("Порт под замком", tv), "чем кончится — тайна, пока круг не полон")
ed(g3, False, action="plan_shown", plan=p3)
ed(g1, False, action="plan_step", plan=p3, v="1")
undo()
ok(plan("Очистить доки")["filled"] == 0 and "1 из 6" not in text(pl.get(f"/faction/{g1}")), "«Отменить» возвращает и круг, и запись")
W = 7 * 24 * 60
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (W * 5 + 10, cid))


def pass_days(n):
    old = q("SELECT world_time w FROM campaigns WHERE id = ?", (cid,))[0]["w"]
    x("UPDATE campaigns SET world_time = ? WHERE id = ?", (old + n * 1440, cid))
    with A.app.test_request_context():
        A.world_time_moved(cid, old, old + n * 1440)
        A.clock_passed(cid, old, old + n * 1440)
        A.get_db().commit()


pass_days(3)
ok(not asks(), "три дня: вопроса нет")
pass_days(5)
ok([(r["key"], r["title"]) for r in asks()] == [("week", "Прошла неделя")], "неделя: один вопрос, хотя часы зовут дважды")
pass_days(14)
ok(asks()[0]["title"] == "Прошло недель: 3" and len(asks()) == 1, "недели без ответа складываются")
all_(action="week", ask=asks()[0]["id"], **{f"p{p1}": "2", f"p{p3}": "0"})
ok(not asks() and plan("Очистить доки")["filled"] == 2 and plan("Вскрыть печать")["filled"] == 1, "продвинулся тот, кого отметил Мастер")
ed(g3, action="plan_step", plan=p3, v="1")
ed(g3, action="plan_step", plan=p3, v="1")
ed(g3, action="plan_step", plan=p3, v="1")
ok(plan("Вскрыть печать")["status"] == "done" and not q("SELECT 1 FROM tv_stage WHERE kind = 'doom'") and not leaks("Мёртвые", tv), "скрытый круг замкнулся: сцены нет")
ed(g3, False, action="plan_tv", plan=p3)
all_(action="week", **{f"p{p1}": "3"})
all_(action="week", **{f"p{p1}": "3"})
ok(plan("Очистить доки")["status"] == "done" and "Порт под замком" in stage(), "открытый круг замкнулся: сцена на телевизоре")
ok("Порт под замком" in text(pl.get(f"/faction/{g1}")), "и конец плана на странице фракции")
ed(g1, action="plan_gone", plan=p1)
ok("Порт под замком" not in text(pl.get(f"/faction/{g1}")), "убранного плана нет")

# ================= новое звание =================
def member(fid, chid):
    return q("SELECT * FROM faction_members WHERE faction_id = ? AND kind = 'pc' AND ref_id = ?", (fid, chid))[0]


T = hid["Торин"]
ed(g1, action="member", who=f"pc:{T}", rank="Рекрут", shown="1")
ed(g3, action="member", who=f"pc:{T}", rank="Посвящённый")
m1, m3 = member(g1, T)["id"], member(g3, T)["id"]
ed(g1, False, action="promote", member=m1, rank="Рекрут")
ed(g1, action="promote", member=m1, rank="Сержант", gives="Может звать патруль", tv="1")
ok(member(g1, T)["rank"] == "Сержант" and "Сержант" in stage() and '"kind": "rank"' in stage(), "сцена с новым званием на телевизоре")
ok("Может звать патруль" in text(pl.get(f"/faction/{g1}")), "игрок героя видит, что даёт звание")
ok("Сержант" in text(pl2.get(f"/faction/{g1}")) and "Может звать патруль" not in text(pl2.get(f"/faction/{g1}")), "остальные видят звание, но не то, что оно даёт")
ok("Может звать патруль" not in stage(), "и на телевизоре этого нет")
undo()
ok(member(g1, T)["rank"] == "Рекрут", "«Отменить» возвращает прежнее звание")
x("DELETE FROM tv_stage")
ed(g3, action="promote", member=m3, rank="Голос", gives="Слышит шёпот", tv="1")
ok("Голос" not in stage() and not leaks("Слышит шёпот", pl2) and not leaks("Культ", pl2) and not leaks("Культ", tv), "тайный член: ни сцены, ни следа у других")
ok(leaks("Новое звание: Голос") and leaks("Слышит шёпот"), "его игрок узнаёт")
ed(g1, False, action="promote", member=m3, rank="Капитан")

# ================= долги и услуги =================
def debt(what):
    return q("SELECT * FROM faction_debts WHERE what = ?", (what,))[0]


ed(g3, False, action="debt", what="Одна тайна", side="they", shown="1")
ed(g3, action="debt", what="Одна тайна", side="they")
ed(g2, action="debt", what="Укрыть на ночь", side="they", shown="1")
ed(g2, action="debt", what="Сто золотых", side="we", shown="1")
d2, d3, dw = debt("Укрыть на ночь")["id"], debt("Одна тайна")["id"], debt("Сто золотых")["id"]
ok(leaks("Укрыть на ночь") and not leaks("Одна тайна") and not leaks("Одна тайна", tv), "открытый долг игроки видят, скрытый нет")
for fid, did, why in ((g3, d3, "скрытый"), (g2, dw, "свой"), (g1, d2, "чужой фракции")):
    ok(pl.post(f"/faction/{fid}/debt/{did}", data={"csrf_token": pl.t}, headers=FETCH).status_code == 404, f"просить вернуть {why} долг нельзя")
ok(gm.post(f"/faction/{g2}/debt/{d2}", data={"csrf_token": gm.t}, headers=FETCH).status_code == 404, "Мастер сам у себя не просит")
send(f"/faction/{g2}/debt/{d2}", c=pl, note="Нас ищут")
send(f"/faction/{g2}/debt/{d2}", False, c=pl2, note="Ещё раз")
ok(debt("Укрыть на ночь")["note"] == "Нас ищут" and "Нас ищут" in text(gm.get(f"/campaign/{cid}/factions")), "просьба у Мастера")
ok(not leaks("Нас ищут", pl2), "зачем, видит только Мастер")
ed(g2, action="debt_later", debt=d2)
ok(debt("Укрыть на ночь")["asked"] == "" and leaks("Укрыть на ночь"), "«Не сейчас»: долг остался")
ed(g2, action="debt_done", debt=d2)
ok("Долг закрыт: Укрыть на ночь" in text(pl.get(f"/faction/{g2}")) and debt("Укрыть на ночь")["status"] == "done", "исполнен и записан в «Что было»")
undo()
ok(debt("Укрыть на ночь")["status"] == "open", "«Отменить» возвращает долг")

# ================= что изменилось за сессию =================
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
ed(g1, action="change", delta="4", why="Спасли порт", show="all")
ed(g2, action="change", delta="-1", why="Сдали тайник", show="none")
ed(g3, action="change", delta="5", why="Молчали", show="all")
n = q("SELECT session_number n FROM faction_events ORDER BY id DESC LIMIT 1")[0]["n"]
ok(n is not None, f"события привязаны к сессии {n}")
with A.app.test_request_context():
    got = {r[0]: r[1] for r in A.faction_credits(cid, n)[0]["rows"]}
ok(list(got) == ["Стража"] and "→" in got["Стража"], f"в титрах только открытое: {got}")
home = text(pl.get("/"))
ok('class="fcm"' in home and "Культ" not in text(pl2.get("/")), "итоги сессии на главной: у чужих тайной фракции нет")

# ================= лавка и договор =================
sid = x("INSERT INTO shops (campaign_id, title, status, created_at, opened_at) VALUES (?, 'Арсенал', 'open', ?, ?)", (cid, A.now(), A.now()))


def shop(c=gm, **data):
    if data:
        return c.post(f"/shop/{sid}/edit", data={"csrf_token": c.t, **data}, headers=FETCH)
    return text(c.get(f"/shop/{sid}"))


def markup():
    return q("SELECT markup FROM shops WHERE id = ?", (sid,))[0]["markup"]


shop(action="faction", v=g1)
ok("Совет: скидка 10%" in shop() and "Поставить −10%" in shop() and markup() == 0, "сайт подсказал скидку, цены не тронул")
ok("Стража: Дружба" in shop(pl) and "скидка" not in shop(pl), "игроки видят, чья лавка, без числа")
shop(action="markup", v="-10")
ok("так и стоит" in shop() and markup() == -10, "Мастер поставил")
shop(action="faction", v=g3)
ok("Культ" in shop() and "Культ" not in shop(pl2), "лавка неизвестной фракции: чужой игрок не знает, чья она")
shop(action="faction", v="999")
ok(q("SELECT faction_id f FROM shops WHERE id = ?", (sid,))[0]["f"] is None, "чужой фракции не бывает")
ok(pl.post(f"/shop/{sid}/edit", data={"csrf_token": pl.t, "action": "faction", "v": g1}, headers=FETCH).status_code in (302, 403, 404), "игрок лавку не меняет")

with A.app.test_request_context():
    base = {"campaign_id": cid, "title": "Охрана порта", "id": 7, "secret": 0}
    A.faction_contract(dict(base, party="  стража "), "broken")
    A.faction_contract(dict(base, id=8, party="Мельник"), "broken")
    A.faction_contract(dict(base, id=9, party="Гильдия", secret=1), "done")
    A.faction_contract(dict(base, id=10, party="Гильдия"), "void")
    A.get_db().commit()
got = {r["key"]: r for r in asks() if r["kind"] == "contract"}
ok(set(got) == {"contract:7", "contract:9"} and json.loads(got["contract:7"]["hint"]) == {str(g1): -2} and got["contract:9"]["show"] == "none", f"договор с фракцией спрашивает, с мельником нет: {list(got)}")
c1 = gm.post(f"/campaign/{cid}/contracts", data={"csrf_token": gm.t, "preset": "devil"}).headers.get("Location", "")
ok("ctr-sides" in text(gm.get(c1)) and "Стража" in text(gm.get(c1)), "в форме договора подсказаны фракции")

# ================= письмо с печатью =================
uid = q("SELECT id FROM users WHERE username = 'pl'")[0]["id"]


def letter(**data):
    x("UPDATE gm_message_to SET read_at = ? WHERE read_at = ''", (A.now(),))
    gm.post(f"/campaign/{cid}/messages", data={"csrf_token": gm.t, "to_0": [uid], "body_0": "Приходите до рассвета.", "style": "letter", "sign_mode": "faction", **data})
    return pl.get("/live").get_json().get("message") or q("SELECT * FROM gm_messages ORDER BY id DESC LIMIT 1")[0]


m = letter(faction=g1)
ok(m["sign"] == "Стража" and "/crest/" in (m.get("seal") or ""), f"письмо подписано фракцией, герб на печати: {m.get('seal')}")
ok("Письмо: " in text(gm.get(f"/faction/{g1}")) and "Письмо: " not in text(pl.get(f"/faction/{g1}")), "в истории фракции письмо видит только Мастер")
pl.post(f"/message/{q('SELECT MAX(id) i FROM gm_messages')[0]['i']}/read", data={"csrf_token": pl.t})
ok(q("SELECT name FROM items ORDER BY id DESC LIMIT 1")[0]["name"] == "Письмо: Стража", "письмо легло в инвентарь")
ok("/crest/" in text(pl.get("/messages")) and "msg-by" in text(pl.get("/messages")), "герб и в архиве игрока")
m = letter(sign_mode="gm", faction=g1)
ok(m["sign"] == "Мастер" and not m.get("seal"), "подпись «Мастер»: печать обычная")
m = letter(faction="999")
ok(m["sign"] == "" and not m.get("seal"), "чужая фракция не подставляется")
x("UPDATE factions SET mask_name = 'Купцы' WHERE id = ?", (g3,))
with A.app.test_request_context():
    f3 = A.fac.faction_of(g3)
    A.fac.add_event(f3, "mask", "x", show="none"); A.get_db().commit()
m = letter(faction=g3)
ok(m["sign"] == "Купцы" and "Культ" not in json.dumps(m, ensure_ascii=False), "фракция под маской: в письме только ложное имя")
ok("Письмо от фракции" in text(gm.get(f"/faction/{g1}")) and 'value="faction" checked' in text(gm.get(f"/campaign/{cid}/messages?faction={g1}")), "со страницы фракции — сразу письмо от неё")

print("ALL OK")
