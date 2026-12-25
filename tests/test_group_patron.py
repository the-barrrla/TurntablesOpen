"""Покровитель отряда (turntables/group_patron.py): заготовки, жалованье и отмена, поручения, смена покровителя, тайное, права.
Тайное ищется в раскодированных ответах сервера игроку и телевизору; рядом проверка, что у Мастера это слово есть."""
import html
import json
import re
from common import *  # noqa: F401,F403
import seed
from vtt_util import tv_client
from turntables import crests, group_patron_data as D

gm, cid = seed.gm, seed.cid
pl, pl2, tv = client("pl", create=False), client("pl2", create=False), tv_client(gm)
hid = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters WHERE campaign_id = ? AND owner_id IS NOT NULL AND status = 'alive'", (cid,))}
FETCH, DAY = {"X-Requested-With": "fetch"}, 1440


def send(url, good=True, c=None, **data):
    c = c or gm
    r = c.post(url, data={"csrf_token": c.t, **data}, headers=FETCH)
    j = r.get_json() if r.is_json else {}
    ok(bool(j.get("ok")) is good, f"{data.get('action') or url}: {r.status_code} {j.get('error') or j.get('text')}")
    return j


def new(good=True, **data):
    j = send(f"/campaign/{cid}/patrons/new", good, **data)
    return q("SELECT MAX(id) i FROM group_patrons")[0]["i"] if good else j


def ed(pid, act, good=True, **data):
    return send(f"/patron/{pid}/edit", good, action=act, **data)


def row(pid):
    return q("SELECT * FROM group_patrons WHERE id = ?", (pid,))[0]


def text(r):
    raw = r.get_data(as_text=True)
    return json.dumps(r.get_json(), ensure_ascii=False) if r.is_json else re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), raw)


def leaks(word, c=None):
    c = c or pl
    base = ["/tv/state", "/tv"] if c is tv else [f"/campaign/{cid}/patrons", f"/campaign/{cid}/patrons?as=player", f"/campaign/{cid}/party", "/live", "/", f"/campaign/{cid}/log", f"/campaign/{cid}/journal?status=all", f"/campaign/{cid}/factions"]
    return [u for u in base if word in text(c.get(u))]


def gm_page():
    return text(gm.get(f"/campaign/{cid}/patrons"))


def coins(name):
    with A.app.test_request_context():
        c = A.load_char_state(hid[name])["coins"]
        return sum(c.get(k, 0) * v for k, v in (("pp", 1000), ("gp", 100), ("ep", 50), ("sp", 10), ("cp", 1)))


def loot():
    with A.app.test_request_context():
        c = A.loot_coins(cid)
        return sum(c.get(k, 0) * v for k, v in (("pp", 1000), ("gp", 100), ("ep", 50), ("sp", 10), ("cp", 1)))


def clock(days):
    """Сдвинуть часы мира так, как это делает сайт."""
    with A.app.test_request_context():
        db = A.get_db()
        old = db.execute("SELECT world_time FROM campaigns WHERE id = ?", (cid,)).fetchone()["world_time"]
        t = (old if old is not None else 100 * DAY) + int(days * DAY)
        db.execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (t, cid))
        A.world_time_moved(cid, old, t)
        db.commit()


def undo():
    gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})


def told(word):
    return sum(word in json.dumps(dict(r), ensure_ascii=False, default=str) for r in q("SELECT * FROM toasts"))


def status(tid, st):
    with A.app.test_request_context():
        db = A.get_db()
        t = db.execute("SELECT * FROM journal_threads WHERE id = ?", (tid,)).fetchone()
        db.execute("UPDATE journal_threads SET status = ? WHERE id = ?", (st, tid))
        A.faction_quest(t, st)
        db.commit()


# ================= заготовки =================
for k, v in D.KINDS.items():
    ok(crests.clean(v["crest"]) and v["gives"] and v["wants"] and v["voices"] and v["jobs"], f"заготовка {k} заполнена, герб настоящий")
    ok(all(p in D.PERKS for p, _ in v["gives"]) and v["pay"][2] in D.SIDES, f"заготовка {k}: виды благ и плата известны")
ok("Покровитель отряда" not in text(pl.get(f"/campaign/{cid}/party")), "нет покровителя — у игроков на «Отряде» всё как раньше")
ok(pl.get(f"/campaign/{cid}/patrons").status_code == 200 and "пока нет покровителя" in text(pl.get(f"/campaign/{cid}/patrons")), "у игрока пустая страница")
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (100 * DAY, cid))
new(False, preset="noble", name="")
count = q("SELECT COUNT(*) n FROM group_patrons")[0]["n"]
gone = [new(preset=k, name=f"Проба {k}") for k in D.KINDS]
ok(len(gone) == len(D.KINDS) and "Проба ruler" in gm_page(), "каждая заготовка создаётся")
ok(not leaks("Проба"), "новый покровитель игрокам не виден")
for p in gone:
    ed(p, "gone")
ok("Проба ruler" not in gm_page(), "убранных на странице нет")

# ================= права =================
P = new(preset="noble", name="Граф Ольдвин")
for c in (pl, pl2):
    ok(c.post(f"/patron/{P}/edit", data={"csrf_token": c.t, "action": "join"}, headers=FETCH).status_code in (302, 403, 404), "игрок правит покровителя: нельзя")
    ok(c.post(f"/campaign/{cid}/patrons/new", data={"csrf_token": c.t, "name": "Мой"}, headers=FETCH).status_code in (302, 403, 404), "игрок создаёт покровителя: нельзя")
ok(row(P)["status"] == "offer", "покровитель не изменился")
alien = client("gpt_stranger")
ok(alien.get(f"/campaign/{cid}/patrons").status_code in (302, 403, 404), "чужому игроку страница закрыта")
other = x("INSERT INTO campaigns (name, created_at) VALUES ('Чужая', ?)", (A.now(),))
nx = x("INSERT INTO npcs (campaign_id, name, created_at, updated_at) VALUES (?, 'Чужой НПС', ?, ?)", (other, A.now(), A.now()))
new(False, who=f"npc:{nx}")
ed(P, "card", False, name="Граф Ольдвин", contact_npc=nx)
send(f"/patron/{P}/edit", False, action="выдумка")

# ================= ложное имя, тайная цель, скрытое =================
SECRET, HID = "Погубить короля чужими руками", "Тайник под часовней"
ed(P, "card", name="Граф Ольдвин", alias="Господин в сером", wants="Тишины", secret=SECRET, contact_name="Ленц", contact_role="Слуга")
ed(P, "perk", k="home", t=HID)
ed(P, "join", shown="1", tv="1")
for word in ("Ольдвин", SECRET, HID, "Аристократ"):
    ok(word in gm_page(), f"Мастер видит: {word}")
    ok(not leaks(word) and not leaks(word, tv), f"игрок и телевизор не видят: {word} {leaks(word)} {leaks(word, tv)}")
ok(not any("Ольдвин" in json.dumps(dict(r), ensure_ascii=False, default=str) for r in q("SELECT text FROM log_entries WHERE gm_only = 0")), "в общем журнале настоящего имени нет")
page = text(pl.get(f"/campaign/{cid}/party"))
ok(all(w in page for w in ("Господин в сером", "Тишины", "Ленц", "7 зм каждому")), "игрок видит карточку: имя, чего ждёт, связной, плата")
st = tv.get("/tv/state").get_json()["stage"]
ok(st and st["kind"] == "patron" and st["data"]["way"] == "in" and st["data"]["name"] == "Господин в сером", f"телевизор показывает сцену: {st and st['data']}")
ok(set(st["data"]) <= {"way", "name", "crest", "colors", "secs"}, "в сцене только видимое отряду")
ed(P, "secret")
ok(leaks(SECRET), "раскрытую цель отряд видит")
undo()
ok(not leaks(SECRET) and not row(P)["secret_open"], "«Отменить» снова прячет цель")
ed(P, "name")
ok("Граф Ольдвин" in text(pl.get(f"/campaign/{cid}/party")), "имя открыто")
undo()
ok("Ольдвин" not in text(pl.get(f"/campaign/{cid}/party")), "«Отменить» вернул ложное имя")

# ================= жалованье =================
ok(not row(P)["pay_told"], "срок ещё не настал")
n0 = told("пора раздать жалованье")
clock(7)
ok(told("пора раздать жалованье") == n0 + 1 and "Пора раздать жалованье" in gm_page(), "через неделю напоминание")
clock(1)
ok(told("пора раздать жалованье") == n0 + 1, "второй раз о том же не напоминает")
a0, b0 = coins("Торин"), coins("Элара")
ed(P, "pay", False, n=1)
ed(P, "pay", n=1, hero=[hid["Торин"], hid["Элара"]])
ok((coins("Торин") - a0, coins("Элара") - b0) == (700, 700), "каждому по 7 зм")
ok("Пора раздать жалованье" not in gm_page(), "напоминание закрыто")
undo()
ok((coins("Торин"), coins("Элара")) == (a0, b0) and "Пора раздать жалованье" in gm_page(), "«Отменить» вернул и деньги, и срок")
clock(13)
ok("прошло 3 срока" in gm_page(), "три срока сразу")
ed(P, "pay", n=3, hero=[hid["Торин"]])
ok(coins("Торин") - a0 == 2100 and coins("Элара") == b0, "за три срока, только отмеченному")
clock(-21)
clock(21)
ok("Пора раздать жалованье" not in gm_page(), "часы назад и вперёд: дважды за те же дни не просит")
clock(7)
ed(P, "skip")
ok("Пора раздать жалованье" not in gm_page() and coins("Торин") - a0 == 2100, "пропуск без денег")
ed(P, "pay_set", sum=5, unit="sp", days=1, side="party")
l0 = loot()
ed(P, "pay", n=2)
ok(loot() - l0 == 100, "плата в общую добычу")
undo()
ok(loot() == l0, "общая добыча вернулась")
ed(P, "pay_set", sum=l0 // 100 + 5, unit="gp", days=30, side="we")
ed(P, "pay", False, n=1)
ed(P, "pay_set", False, sum=-1, unit="gp", days=30)
ed(P, "pay_set", False, sum=1, unit="gp", days=0)
ed(P, "pay_set", sum=0, unit="gp", days=7, side="each")
ok("Не платит" in gm_page(), "без жалованья")

# ================= поручения =================
ed(P, "task", False, title="")
ed(P, "task", title="Привезти письмо", cond="Печать цела", days=5, sum=50, unit="gp", contract="1")
t = q("SELECT * FROM group_patron_tasks WHERE patron_id = ?", (P,))[0]
j = q("SELECT * FROM journal_threads WHERE id = ?", (t["thread_id"],))[0]
ok(j["kind"] == "quest" and j["status"] == "open" and "Господин в сером" in j["body"] and "Ольдвин" not in j["body"], "поручение — задание журнала, имя ложное")
ct = q("SELECT * FROM contracts WHERE id = ?", (t["contract_id"],))[0]
ok(ct["status"] == "draft" and "Ольдвин" not in json.dumps(dict(ct), ensure_ascii=False) and gm.get(f"/contract/{ct['id']}").status_code == 200, "черновик договора открывается")
page = text(pl.get(f"/campaign/{cid}/party"))
ok("Привезти письмо" in page and "осталось 5 дней" in page, "игрок видит поручение и срок")
n0 = told("срок вышел")
clock(5)
ok(told("срок вышел") == n0 + 1 and "Срок вышел: Привезти письмо" in gm_page(), "срок вышел: напоминание Мастеру")
status(t["thread_id"], "done")
ok("Выполнено: Привезти письмо" in gm_page() and "Что ответит покровитель" not in text(pl.get(f"/campaign/{cid}/party")), "ответа ждут от Мастера")
l0 = loot()
ed(P, "settle", task=t["id"], delta=1, give="1", why="Привезли в срок", show="all")
ok(loot() - l0 == 5000, "награда в общей добыче")
ok(q("SELECT SUM(delta) s FROM group_patron_events WHERE patron_id = ? AND kind = 'trust'", (P,))[0]["s"] == 1, "доверие +1")
ed(P, "settle", False, task=t["id"], delta=1)
undo()
undo()
ok(loot() == l0 and "Выполнено: Привезти письмо" in gm_page(), "две отмены: доверие и награда")
status(t["thread_id"], "open")
status(t["thread_id"], "failed")
ed(P, "settle", task=t["id"], delta=-2, why="Письмо у стражи", show="none")
ok("Письмо у стражи" in gm_page() and not leaks("Письмо у стражи"), "скрытая причина у Мастера")
x("DELETE FROM journal_threads WHERE id = ?", (t["thread_id"],))
ok(gm.get(f"/campaign/{cid}/patrons").status_code == 200 and pl.get(f"/campaign/{cid}/party").status_code == 200, "задание удалили из журнала: страницы живы")
while q("SELECT COALESCE(SUM(delta), 0) s FROM group_patron_events WHERE patron_id = ? AND kind = 'trust'", (P,))[0]["s"] < 10:
    ed(P, "trust", delta=3, why="Помощь", show="all")
ed(P, "trust", False, delta=3)

# ================= фракция: одна шкала, данные через pub() =================
def fac(name, preset=""):
    r = gm.post(f"/campaign/{cid}/factions/edit", data={"csrf_token": gm.t, "action": "new", "name": name, "preset": preset}, headers=FETCH)
    return int(r.get_json()["url"].rsplit("/", 1)[1])


def score(f):
    with A.app.test_request_context():
        return A.fac.book(cid)[f].score


f = fac("Дом Вейл", "trade")
F = new(who=f"faction:{f}", preset="guild")
new(False, who=f"faction:{f}")
ed(F, "join", shown="1", tv="1")
ok("Дом Вейл" in gm_page() and not leaks("Дом Вейл") and not leaks("Дом Вейл", tv), f"фракции отряд не знает: {leaks('Дом Вейл')}")
ok("Неизвестный покровитель" in text(pl.get(f"/campaign/{cid}/party")), "у игрока покровитель без имени")
gm.post(f"/faction/{f}/edit", data={"csrf_token": gm.t, "action": "known", "v": "1"}, headers=FETCH)
ok("Дом Вейл" in text(pl.get(f"/campaign/{cid}/party")), "фракция открыта: имя видно")
ed(F, "trust", delta=2, why="Караван дошёл", show="all")
ok(score(f) == 2 and not q("SELECT 1 FROM group_patron_events WHERE patron_id = ? AND kind = 'trust'", (F,)), "доверие фракции — её отношение, второй шкалы нет")
ed(F, "task", title="Проводить обоз", against=P)
t = q("SELECT * FROM group_patron_tasks WHERE patron_id = ?", (F,))[0]
ok(t["against"] == f"[{P}]" and not leaks("не понравится"), "против кого поручение, знает Мастер")
status(t["thread_id"], "done")
ask = q("SELECT * FROM faction_asks WHERE key = ?", (f"quest:{t['thread_id']}",))
ok(len(ask) == 1 and json.loads(ask[0]["hint"]) == {str(f): 1}, "вопрос во фракциях один, совет подставлен")
s0 = score(f)
ed(F, "settle", task=t["id"], delta=1, delta2=-1, why="Обоз дошёл", show="all")
ok(score(f) == s0 + 1 and not q("SELECT 1 FROM faction_asks WHERE key = ?", (f"quest:{t['thread_id']}",)), "ответ дан, второго вопроса нет")
ok(q("SELECT delta, show FROM group_patron_events WHERE patron_id = ? AND kind = 'trust' ORDER BY id DESC", (P,))[0]["delta"] == -1, "другой покровитель недоволен")

# ================= вражда и недовольные =================
def trusts(pid):
    return [(r["delta"], r["show"]) for r in q("SELECT delta, show FROM group_patron_events WHERE patron_id = ? AND kind = 'trust' ORDER BY id", (pid,))]


def foes(tid):
    return json.loads(q("SELECT against FROM group_patron_tasks WHERE id = ?", (tid,))[0]["against"])


def picks(pid, dlg):
    """Что подставит окно: из data-foes кнопки этого покровителя."""
    art = gm_page().split(f'id="p{pid}"', 1)[1].split("</article>", 1)[0]
    return json.loads(html.unescape(re.search(f'data-fcn-fill="{dlg}"[^>]*data-foes="([^"]*)"', art)[1]))


ok(trusts(P)[-1] == (-1, "none"), "недовольный по умолчанию меняется скрытно")
E1, E2 = new(name="Эльмира Соль"), new(name="Старый Рогволд")
for i in (E1, E2):
    ed(i, "join", shown="1")
ed(E1, "card", feuds="1", foe=[P, E2, E1, 9999])
ok(picks(E1, "gpt-task")["on"] == [P, E2] and E1 in picks(P, "gpt-task")["on"] and E1 in picks(E2, "gpt-task")["on"], "вражда взаимна, себя и чужих номеров нет")
ok("Враждует" in gm_page() and not leaks("Враждует") and not leaks("Враждует", tv) and not leaks("data-foes"), "о вражде знает только Мастер")
ed(E1, "card", wants="Тишины")
ok(picks(E1, "gpt-task")["on"] == [P, E2], "сохранение без списка вражду не стирает")
ed(E2, "card", feuds="1", foe=[P])
ok(picks(E1, "gpt-task")["on"] == [P] and picks(P, "gpt-task")["on"] == [E1, E2], "вражду снимает любая из сторон")
ed(E1, "task", title="Вынести архив", against=[P, E2, E1, 9999])
t = q("SELECT * FROM group_patron_tasks WHERE patron_id = ?", (E1,))[0]
ok(foes(t["id"]) == [P, E2], "недовольных может быть несколько, лишние номера отброшены")
ed(E1, "task_foes", task=t["id"])
ok(foes(t["id"]) == [] and "Не понравится: " not in gm_page(), "недовольных убрали у выданного поручения")
ed(E1, "task_foes", task=t["id"], against=[P, E2])
ok("Не понравится: " in gm_page() and not leaks("Не понравится"), "и вернули; игрокам не видно")
ed(P, "task_foes", False, task=t["id"], against=[E2])
r = pl.post(f"/patron/{E1}/edit", data={"csrf_token": pl.t, "action": "task_foes", "task": t["id"]}, headers=FETCH)
ok(r.status_code in (302, 403, 404) and foes(t["id"]) == [P, E2], "игрок недовольных не меняет")
status(t["thread_id"], "done")
before, card = trusts(P), text(pl.get(f"/campaign/{cid}/party"))
ed(E1, "settle", task=t["id"], delta=1, delta2=-1, why="Архив вынесен тихо", show="all", show2="none")
ok(trusts(E1)[-1] == (1, "all") and trusts(P) == before + [(-1, "none")] and trusts(E2)[-1] == (-1, "none"), "первому открыто, недовольным скрытно")
LOG = "SELECT gm_only FROM log_entries WHERE text LIKE 'Старый Рогволд: доверие%' ORDER BY id DESC"
ok([r["gm_only"] for r in q(LOG)] == [1], "скрытая перемена в журнале только у Мастера")
ok("отряд думает" in gm_page() and "отряд думает" not in card, "Мастер видит, что отряд думает иначе")
ed(E1, "task_foes", False, task=t["id"], against=[P])
ed(E1, "task", title="Сжечь мост", against=E2)
t = q("SELECT * FROM group_patron_tasks WHERE patron_id = ? ORDER BY id DESC", (E1,))[0]
status(t["thread_id"], "done")
ed(E1, "settle", task=t["id"], delta=1, delta2=-1, why="", show="all", show2="rel")
ok([r["gm_only"] for r in q(LOG)] == [0, 1] and trusts(E2)[-1] == (-1, "rel"), "по выбору Мастера перемену видно")
x("UPDATE group_patron_tasks SET against = ? WHERE id = ?", (P, t["id"]))
ok(gm.get(f"/campaign/{cid}/patrons").status_code == 200, "старая запись с одним номером читается")

# две фракции: вражда берётся из раздела фракций, одну перемену дважды не предлагают
f2 = fac("Красный Парус")
F2 = new(who=f"faction:{f2}")
ed(F2, "join", shown="1")
ed(F, "card", feuds="1", foe=[F2])
ok(F2 not in picks(F, "gpt-task")["on"] and F2 not in picks(F, "gpt-card")["can"], "вторую отметку о вражде фракций завести нельзя")
x("INSERT INTO faction_links (campaign_id, a, b, kind) VALUES (?, ?, ?, 'war')", (cid, min(f, f2), max(f, f2)))
ok(picks(F, "gpt-task")["on"] == [F2] and F in picks(F2, "gpt-task")["on"], "вражда фракций подставлена")
ed(F, "task", title="Перехватить парус", against=F2)
t = q("SELECT * FROM group_patron_tasks WHERE patron_id = ? ORDER BY id DESC", (F,))[0]
status(t["thread_id"], "done")
s1, s2 = score(f), score(f2)
ed(F, "settle", task=t["id"], delta=1, delta2=-1, why="Дело сделано", show="all", show2="none")
ok((score(f), score(f2)) == (s1 + 1, s2 - 1), "обе фракции сдвинулись по разу")
e = q("SELECT * FROM faction_events WHERE faction_id = ? AND kind = 'change' ORDER BY id DESC", (f2,))[0]
ok(e["show"] == "none" and e["from_id"] and gm.post(f"/faction/{f}/edit", data={"csrf_token": gm.t, "action": "hint", "event": e["from_id"], "to": f2, "v": "yes"}, headers=FETCH).get_json().get("ok") is not True, "подсказка фракций уже закрыта этим ответом")
for i in (E1, E2, F2):
    ed(i, "end", how="left")
    ed(i, "gone")

# ================= НПС =================
n = x("INSERT INTO npcs (campaign_id, name, listed, created_at, updated_at) VALUES (?, 'Морвен Чёрная', 0, ?, ?)", (cid, A.now(), A.now()))
N = new(who=f"npc:{n}", preset="ancient")
ed(N, "card", contact_npc=n, contact_role="Она сама")
ed(N, "join", shown="1")
ok("Морвен" in gm_page() and not leaks("Морвен"), f"скрытый НПС не раскрыт: {leaks('Морвен')}")
ed(N, "card", alias="Голос из колодца", contact_npc=n)
ed(N, "name", False)
ok(row(N)["alias"] == "Голос из колодца", "имя НПС закрыто: ложное имя осталось")
x("UPDATE npcs SET listed = 1, revealed = '[\"name\"]' WHERE id = ?", (n,))
ok("Голос из колодца" in text(pl.get(f"/campaign/{cid}/party")), "ложное имя держится, когда НПС открыт")
x("DELETE FROM npcs WHERE id = ?", (n,))
ok(gm.get(f"/campaign/{cid}/patrons").status_code == 200 and pl.get(f"/campaign/{cid}/party").status_code == 200, "НПС удалён: страницы живы")

# ================= предложения, голосование, смена покровителя =================
O = new(preset="ruler", name="Королева Исольда")
ed(O, "shown", v="1")
ok("Предлагает службу" in text(pl.get(f"/campaign/{cid}/party")), "предложение видно отряду")
ed(O, "task", False, title="Рано")
ed(P, "end", how="broke", delta=-3, why="Бумаги у стражи", tv="1")
ok(row(P)["status"] == "ended" and "Господин в сером" not in text(pl.get(f"/campaign/{cid}/party")), "прежний покровитель ушёл с «Отряда»")
st = tv.get("/tv/state").get_json()["stage"]
ok(st["data"]["way"] == "betray" and not leaks("Ольдвин", tv), "сцена предательства, имя ложное")
undo()
ok(row(P)["status"] == "active", "«Отменить» вернул на службу")
ed(P, "end", how="left")
ed(P, "back")
ok(row(P)["status"] == "offer" and not row(P)["shown"], "прежний снова в предложениях, скрыт")
x("UPDATE campaigns SET calm_since = ? WHERE id = ?", (A.now(), cid))
x("DELETE FROM stage_now") if q("SELECT 1 FROM sqlite_master WHERE name = 'stage_now'") else None
k0 = (tv.get("/tv/state").get_json()["stage"] or {}).get("key")
ed(O, "join", shown="1", tv="1")
ok((tv.get("/tv/state").get_json()["stage"] or {}).get("key") == k0, "«Тихая сессия»: сцены нет")
x("UPDATE campaigns SET calm_since = '' WHERE id = ?", (cid,))

S = new(preset="self", name="Вольный отряд")
ed(S, "join", shown="1")
ed(S, "trust", False, delta=1)
ed(S, "pay_set", sum=1, unit="sp", days=30, side="we")
with A.app.test_request_context():
    A.save_loot_coins(cid, {"gp": 2})
    A.get_db().commit()
ed(S, "pay", n=1)
ok(loot() == 190, "сами себе: расходы из общей добычи")

prev = text(gm.get(f"/campaign/{cid}/patrons?as=player"))
ok("Королева Исольда" in prev and "Ольдвин" not in prev and "data-fcn-do" not in prev, "«Глазами игрока» у Мастера — без тайного и без кнопок")
x("UPDATE campaigns SET world_time = NULL WHERE id = ?", (cid,))
ok(gm.get(f"/campaign/{cid}/patrons").status_code == 200, "без часов мира страница жива")
ed(O, "pay", n=1, hero=[hid["Торин"]])
print("ALL OK")
