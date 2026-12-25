"""Договор (turntables/contracts.py): путь листа, подпись, мелкий шрифт, тайна, срок, отмена."""
import json

from common import *
import seed
from vtt_util import tv_client

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl"), client("pl2")
pl3 = client("pl3")
x("INSERT OR IGNORE INTO campaign_members VALUES (?, (SELECT id FROM users WHERE username='pl3'))", (cid,))
out = client("stranger")
tv = tv_client(gm, "tvshow")
x("INSERT OR IGNORE INTO campaign_members VALUES (?, (SELECT id FROM users WHERE username='tvshow'))", (cid,))
H = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
INK = [[100, 150, 30, 300, 80, 40, 500, 220, 25], [600, 100, 30, 800, 200, 30]]
TRAP, CHECK = "Смерть подписавшего договор не прекращает", "Услугу нельзя отклонить"


def text(r):
    j = r.get_json(silent=True)
    return json.dumps(j, ensure_ascii=False) if j is not None else r.get_data(as_text=True)


def do(c, ct, act, code=200, **body):
    r = c.post(f"/contract/{ct}/act", data={"csrf_token": c.t, "act": act, "body": json.dumps(body, ensure_ascii=False)}, headers={"X-Requested-With": "fetch"})
    assert r.status_code == code, (act, r.status_code, text(r)[:300])
    return r.get_json(silent=True)


def new(preset="devil"):
    r = gm.post(f"/campaign/{cid}/contracts", data={"csrf_token": gm.t, "preset": preset})
    return int(r.headers["Location"].rsplit("/", 1)[1])


def see(c, ct):
    r = c.get(f"/contract/{ct}/data")
    return r.get_json() if r.status_code == 200 else None


def fields(ct, **kw):
    s = see(gm, ct)
    f = {k: s[k] for k in ("title", "party", "intro", "look", "gives", "takes", "fine", "breach", "term_kind", "term_days", "term_text", "secret", "tv", "buy_price", "buy_text")}
    return dict(f, heroes=[r["hero"] for r in s["signers"]], **{}) | kw


def sig(c, ct):
    return next(s for s in see(c, ct)["signers"] if s.get("me"))["id"]


def live(c):
    return c.get("/live").get_json()


def ver():
    return q("SELECT live_version FROM campaigns WHERE id = ?", (cid,))[0]["live_version"]


# ---------- черновик виден только Мастеру ----------
d = new()
for c, who in ((pl, "игрок"), (out, "чужой"), (tv, "телевизор")):
    ok(c.get(f"/contract/{d}").status_code != 200 and see(c, d) is None, f"черновика для остальных нет: {who}")
ok("Договор крови" not in text(pl.get(f"/campaign/{cid}/contracts")) and "Договор крови" in text(gm.get(f"/campaign/{cid}/contracts")), "черновик в списке только у Мастера")
do(gm, d, "open", 409)
s = do(gm, d, "save", fields=fields(d, heroes=[H["Торин"], H["Элара"]], title="Договор крови Торина"))["sheet"]
ok(s["title"] == "Договор крови Торина" and len(s["signers"]) == 2 and s["rev"] == 0, "форма сохранилась")
do(pl, d, "open", 404)

# ---------- на столе ----------
do(gm, d, "open")
s1 = see(pl, d)
ok(s1["status"] == "open" and s1["dim"] is True and s1["fine"] == [], "подписант видит вязь, но не строки")
for c, who in ((pl, "подписант"), (pl2, "подписант"), (pl3, "отряд")):
    for url in (f"/contract/{d}/data", f"/contract/{d}", "/live", f"/campaign/{cid}/party", f"/campaign/{cid}/contracts"):
        t = text(c.get(url))
        ok(TRAP not in t and CHECK not in t and "Анализ, Сл 15" not in t, f"скрытые строки не утекли: {who} {url}")
s3 = see(pl3, d)
ok("dim" not in s3 and "peek" not in json.dumps(s3) and not any(k in x for x in s3["signers"] for k in ("asks", "note", "hero")), "отряду о мелком шрифте и просьбах ничего")
ok(see(out, d) is None and pl3.post(f"/contract/{d}/act", data={"csrf_token": pl3.t, "act": "sign", "body": json.dumps({"signer": s3["signers"][0]["id"], "rev": 1, "ink": INK})}).status_code == 403, "за чужого героя не подписать")
row = next(r for r in live(pl)["contracts"] if r["id"] == d)
ok(row["mine"] and row["wait"] and row["ev"]["kind"] == "open", f"планшет подписанта узнаёт о листе: {row}")
ok(not next(r for r in live(pl3)["contracts"] if r["id"] == d).get("mine"), "у остальных окно не всплывёт")
ok("ждёт подписи" in text(pl.get(f"/campaign/{cid}/party")), "на «Отряде» строка «ждёт подписи»")

# ---------- мелкий шрифт: рассмотреть ----------
a1, a2 = sig(pl, d), sig(pl2, d)
do(pl, d, "peek", signer=a1)
ok(live(gm)["contracts"][0]["n"] == 1, "Мастер видит просьбу рассмотреть")
do(pl, d, "peek_yes", 403, signer=a1)
do(gm, d, "peek_no", signer=a1)
ok(sig(pl, d) and next(s for s in see(pl, d)["signers"] if s.get("me"))["peek"] == 2, "не поддаётся")
do(pl, d, "peek", signer=a1)
chk = next(f["id"] for f in see(gm, d)["fine"] if f["mode"] == "check")
do(gm, d, "peek_yes", signer=a1, ids=[chk])
ok([f["t"][:10] for f in see(pl, d)["fine"]] == [CHECK[:10]] and see(pl, d)["dim"], "разобрал одну строку, вязь осталась: строк больше")
ok(see(pl2, d)["fine"] == [] and see(pl3, d)["fine"] == [], "остальные разобранной строки не видят")
ok("hint" not in text(pl.get(f"/contract/{d}/data")) and '"check"' not in text(pl.get(f"/contract/{d}/data")), "ни подсказки Мастера, ни вида строки")

# ---------- подпись ----------
for bad in ([], [[1, 2]], [[1, 2, 3]], "ой", [[1, 2, "x"]], [[0, 0, 10, 5, 5, 10]], [[0, 0, 9, 900, 0, 9]] * 61, [[float("1e9"), 0, 1, 0, 0, 1]], [[True, 1, 1]]):
    do(pl, d, "sign", 409, signer=a1, rev=1, ink=bad)
do(pl, d, "sign", signer=a1, rev=1, ink=INK)
v = see(gm, d)["v"]
do(pl, d, "sign", signer=a1, rev=1, ink=INK)
ok(see(gm, d)["v"] == v, "повторная отправка той же подписи ничего не меняет")
ok(see(pl, d)["signers"][0]["ink"] == see(pl3, d)["signers"][0]["ink"] == see(gm, d)["signers"][0]["ink"] == INK, "росчерк у всех одинаковый")
do(gm, d, "seal", 409)
do(pl2, d, "ask", 409, signer=a2, rev=1, items=[], note="")
do(pl2, d, "ask", signer=a2, rev=1, items=["breach", "f5", "нет"], note="Без души")
asked = next(s for s in see(gm, d)["signers"] if s["id"] == a2)
ok(asked["asks"] == ["breach"] and asked["note"] == "Без души", f"просьба дошла, скрытую строку отметить нельзя: {asked}")
ok("Без души" not in text(pl.get(f"/contract/{d}/data")) and "Без души" not in text(pl3.get(f"/contract/{d}/data")), "просьбу видят только автор и Мастер")

# ---------- правка на столе снимает подписи ----------
f = fields(d, breach="Год службы без платы")
do(gm, d, "save", fields=f)
s = see(pl, d)
ok(s["rev"] == 2 and all(x["state"] == "wait" and not x["ink"] for x in s["signers"]) and s["chg"] == ["breach"], f"новая редакция: подписи сняты, изменённое отмечено {s['chg']}")
do(pl, d, "sign", 409, signer=a1, rev=1, ink=INK)
ok(len(see(pl, d)["fine"]) == 1, "разобранная строка осталась разобранной")
f = fields(d); f["fine"][1]["t"] = "Смерть договор только продлевает."
do(gm, d, "save", fields=f)
s = see(pl, d)
ok(s["rev"] == 3 and s["dimchg"] and "продлевает" not in text(pl.get(f"/contract/{d}/data")) and "dimchg" not in see(pl3, d), "скрытую строку поправили — подписанту видна только пометка")
f = fields(d); f["gives"] = f["gives"][:1]
do(gm, d, "save", fields=f)
ok(see(pl, d)["cut"] == ["Сила, о которой просили вслух"] and "dimchg" not in see(pl, d), "убранная строка перечёркнута")
rev = see(gm, d)["rev"]
do(gm, d, "save", fields=fields(d, tv=False))
ok(see(gm, d)["rev"] == rev, "галочки текст не меняют")
do(gm, d, "save", fields=fields(d, tv=True))

# ---------- скрепить ----------
do(pl, d, "sign", signer=a1, rev=rev, ink=INK)
do(pl2, d, "refuse", signer=a2, rev=rev)
do(gm, d, "seal")
s = see(pl, d)
ok(s["status"] == "signed" and [x["name"] for x in s["signers"]] == ["Торин"], "отказавшийся в договор не попал")
do(pl, d, "sign", signer=a1, rev=rev, ink=INK)
do(pl, d, "unsign", 409, signer=a1)
do(gm, d, "save", 409, fields=f)
ok(any(r.get("ev", {}).get("kind") == "seal" for r in live(pl)["contracts"]), "своя сцена печати у подписанта")
t = tv.get("/tv/state").get_json()["contract"]
ok(t["kind"] == "seal", f"печать на телевизоре: {t}")
sh = tv.get("/tv/contract")
ok(sh.get_json()["signers"][0]["ink"] == INK and "dim" not in sh.get_json() and "Услугу" not in text(sh) and "продлевает" not in text(sh), "телевизор: подпись есть, о мелком шрифте ни слова")
ok("Договор крови Торина" in text(pl.get(f"/character/{H['Торин']}")), "договор на листе героя")
ok("Договор крови Торина" not in text(pl2.get(f"/character/{H['Торин']}")), "чужой лист договоров не показывает")

# ---------- пункты, мелкий шрифт сработал, отмена ----------
gid, trap = see(gm, d)["gives"][0]["id"], see(gm, d)["fine"][1]["id"]
do(gm, d, "item", item=gid, v="done")
ok(see(pl, d)["gives"][0]["st"] == "done", "«исполнено» видно подписавшему")
n = len(q("SELECT id FROM log_entries WHERE gm_only = 0"))
do(gm, d, "item", item=trap, v="broken")
ok(len(q("SELECT id FROM log_entries WHERE gm_only = 0")) == n, "отметка скрытой строки в общий лог не попала")
do(gm, d, "fire", item=trap)
s = see(pl3, d)
ok(s["fine"][0]["fired"] and "продлевает" in s["fine"][0]["t"], "сработавшую строку видят все")
undo = q("SELECT id FROM log_entries WHERE undo IS NOT NULL ORDER BY id DESC LIMIT 1")[0]["id"]


def back():
    r = gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
    assert r.status_code in (200, 302), r.status_code


back()
ok(see(pl3, d)["fine"] == [], "«Отменить» снова прячет строку")
do(gm, d, "broken")
ok(see(pl, d)["status"] == "broken" and tv.get("/tv/state").get_json()["contract"]["kind"] == "broken", "нарушен: сцена расплаты")
back()
ok(see(pl, d)["status"] == "signed" and tv.get("/tv/state").get_json()["contract"] is None, "«Отменить» вернуло договор, сцена ушла")
back(); back(); back()
s = see(gm, d)
ok(s["status"] == "open" and [x["state"] for x in s["signers"]] == ["signed", "refused"] and s["signers"][0]["ink"] == INK, f"«Отменить» скрепление: подписи и отказ на месте {s['status']}")

# ---------- тайный договор ----------
v0, n0 = ver(), len(q("SELECT id FROM toasts WHERE user_id = (SELECT id FROM users WHERE username='pl2')"))
k = new("patron")
do(gm, k, "save", fields=fields(k, title="Шёпот луны", heroes=[H["Торин"]], secret=True, tv=True))
do(gm, k, "open")
do(pl, k, "sign", signer=sig(pl, k), rev=1, ink=INK)
do(gm, k, "seal")
do(gm, k, "item", item=see(gm, k)["gives"][0]["id"], v="done")
ok(ver() == v0, "версия кампании от тайного договора не растёт")
for c, who in ((pl2, "игрок"), (pl3, "игрок без героя"), (tv, "телевизор"), (out, "чужой")):
    for url in ("/live", f"/campaign/{cid}/party", f"/campaign/{cid}/contracts", f"/character/{H['Торин']}", f"/campaign/{cid}/log", "/tv/state", "/tv/frame", "/tv/contract", "/account"):
        ok("Шёпот луны" not in text(c.get(url)), f"тайный договор не выдаёт себя: {who} {url}")
    ok(c.get(f"/contract/{k}").status_code == c.get(f"/contract/{k}/data").status_code == c.get("/contract/99999").status_code != 200, f"адреса тайного договора нет: {who}")
    ok(all(r["id"] != k for r in (live(c) or {}).get("contracts") or []), f"в опросе его нет: {who}")
ok(len(q("SELECT id FROM toasts WHERE user_id = (SELECT id FROM users WHERE username='pl2')")) == n0, "и уведомлений нет")
ok(see(pl, k)["status"] == "signed" and "Шёпот луны" in text(pl.get(f"/campaign/{cid}/contracts")), "подписавший его читает")
do(gm, k, "tv", 409, v=1)
do(gm, k, "reveal")
ok(see(pl2, k)["title"] == "Шёпот луны", "Мастер раскрыл договор отряду")

# ---------- тайный герой в открытом договоре ----------
x("UPDATE characters SET veiled = 1 WHERE id = ?", (H["Элара"],))
z = new("guild")
do(gm, z, "save", fields=fields(z, title="Грамота", heroes=[H["Торин"], H["Элара"]]))
do(gm, z, "open")
do(pl2, z, "sign", signer=sig(pl2, z), rev=1, ink=INK)
s = see(pl, z)["signers"][1]
ok(s["name"] == "Неизвестный герой" and s["ink"] == [] and s["state"] == "signed" and "Элара" not in text(pl.get(f"/contract/{z}/data")), "загадка подписана как «Неизвестный герой»")
ok("Элара" not in text(tv.get("/tv/contract")), "и на телевизоре")
x("UPDATE characters SET veiled = 0 WHERE id = ?", (H["Элара"],))
do(gm, z, "withdraw")
ok(see(pl, z) is None and see(gm, z)["signers"][1]["state"] == "wait", "убрали со стола — у игроков листа нет")
do(gm, z, "remove")
ok(see(gm, z) is None, "убран")
back()
ok(see(gm, z)["status"] == "draft", "«Отменить» вернуло убранный")

# ---------- срок по часам мира ----------
h = new("hire")
do(gm, h, "save", fields=fields(h, heroes=[H["Торин"]], term_days=3))
do(gm, h, "open"); do(pl, h, "sign", signer=sig(pl, h), rev=1, ink=INK); do(gm, h, "seal")
ok("заведёте часы" in see(gm, h)["left"]["t"] and "left" not in see(pl, h), "часов нет: срок ждёт")


def clock(old, new_):
    with A.app.test_request_context():
        db = A.get_db()
        A.world_time_moved(cid, old, new_)
        db.execute("UPDATE campaigns SET world_time = ? WHERE id = ?", (new_, cid))
        db.commit()


T = 500 * 1440 + 600
clock(None, T)
ok(q("SELECT due FROM contracts WHERE id = ?", (h,))[0]["due"] == T + 3 * 1440 and see(pl, h)["left"]["t"] == "осталось 3 дня", f"часы завели — срок пошёл {see(pl, h).get('left')}")
clock(T, T + 2 * 1440)
ok(q("SELECT text, gm_only FROM log_entries ORDER BY id DESC LIMIT 1")[0] == {"text": "Договор «Договор найма»: остался день", "gm_only": 1}, "за день напомнили одному Мастеру")
clock(T + 2 * 1440, T + 3 * 1440)
ok(see(gm, h)["left"]["over"] and see(gm, h)["status"] == "signed" and any(r["id"] == h and r["n"] for r in live(gm)["contracts"]), "срок вышел: ждёт Мастера, сам не нарушен")
do(gm, h, "fields", 400)

# ---------- договор предлагает игрок ----------
def offer(c, hero, code=302, **kw):
    r = c.post(f"/campaign/{cid}/contracts", data={"csrf_token": c.t, "wish": "1", "hero": hero, **kw})
    assert r.status_code == code, r.status_code
    return int(r.headers["Location"].rsplit("/", 1)[1]) if code == 302 else None


offer(pl, H["Элара"], 403)
offer(pl3, H["Торин"], 403)
ok(pl.post(f"/campaign/{cid}/contracts", data={"csrf_token": pl.t, "preset": "devil", "hero": H["Торин"]}).status_code == 403, "за чужого героя предложить нельзя, заготовки Мастера игроку закрыты")
v0 = ver()
w = offer(pl, H["Торин"])
mine = {"title": "Проезд за карту", "party": "Капитан Вейн", "look": "sea", "gives": [{"t": "Место на корабле"}], "takes": [{"t": "Карта рифов"}], "fine": [{"t": "ОБХОД", "mode": "open"}],
        "term_kind": "none", "buy_price": "50 зм", "buy_text": "", "heroes": [H["Элара"]], "secret": False, "tv": True}
do(pl, w, "send", 409)
s = do(pl, w, "save", fields=mine)["sheet"]
ok(s["role"] == "author" and s["status"] == "idea" and s["title"] == "Проезд за карту" and s["fine"] == [] and [x["name"] for x in s["signers"]] == ["Торин"] and s["buy"] == "50 зм", f"игрок пишет: мелкий шрифт и чужих подписантов не добавить {s['signers']}")
PAGES = ("/live", f"/campaign/{cid}/party", f"/campaign/{cid}/contracts", f"/character/{H['Торин']}", f"/campaign/{cid}/log", "/tv/state", "/account")


def silent(clients, ct, word):
    return all(word not in text(c.get(u)) for c in clients for u in PAGES) and all(see(c, ct) is None and c.get(f"/contract/{ct}/print").status_code != 200 and all(r["id"] != ct for r in (live(c) or {}).get("contracts") or []) for c in clients)


ok(silent((gm, pl2, pl3, tv, out), w, "Проезд за карту"), "до отправки договор видит только автор")
do(pl, w, "open", 403); do(pl, w, "seal", 403)
do(pl, w, "send", fields=dict(mine, takes=[{"t": "Карта рифов и год службы"}]))
ok(see(pl, w)["status"] == "wish" and next(r for r in live(gm)["contracts"] if r["id"] == w)["n"] == 1 and see(gm, w)["wish"] == "Торин", "отправлен: у Мастера в списке ждёт ответа")
ok(silent((pl2, pl3, tv, out), w, "Проезд за карту") and ver() == v0, "остальные о предложении не знают, версия кампании не растёт")
do(pl, w, "save", 409, fields=mine)
do(pl, w, "take")
ok(see(pl, w)["status"] == "idea" and see(gm, w) is None, "забрал назад: у Мастера его нет")
do(pl, w, "send")
do(gm, w, "remove", 409)
f = fields(w, heroes=[H["Торин"], H["Элара"]], breach="Высадят на рифах", fine=[{"t": "Капитан служит НЕКРОМАНТУ", "mode": "check", "hint": "Проницательность"}])
f["takes"] = [{"id": f["takes"][0]["id"], "t": "Карта рифов"}]
do(gm, w, "save", fields=f)
for u in (f"/contract/{w}/data", f"/contract/{w}", f"/contract/{w}/print", *PAGES):
    t = text(pl.get(u))
    ok("НЕКРОМАНТ" not in t and "Высадят" not in t, f"правок Мастера автор до стола не видит: {u}")
s = see(pl, w)
ok("dim" not in s and s["takes"][0]["t"] == "Карта рифов и год службы" and len(s["signers"]) == 1, "у автора на экране то, что он отправил")
do(pl, w, "take", 409); do(pl, w, "drop", 409)
do(gm, w, "decline", note="Капитану нужен кристалл")
s = see(pl, w)
ok(s["status"] == "idea" and s["reply"] == "Капитану нужен кристалл" and s["takes"][0]["t"] == "Карта рифов и год службы" and not s["breach"] and "НЕКРОМАНТ" not in str(q("SELECT data FROM contracts WHERE id = ?", (w,))[0]), "вернулся с ответом, без правок и тайных строк Мастера")
ok("Капитану нужен" in text(pl.get(f"/campaign/{cid}/contracts")) and silent((pl2, pl3, tv, out), w, "Проезд за карту") and see(gm, w) is None, "ответ в списке у автора, больше ни у кого")
do(pl, w, "send")
f = fields(w, heroes=[H["Торин"]], fine=[{"t": "Капитан служит НЕКРОМАНТУ", "mode": "check"}]); f["takes"] = [{"id": f["takes"][0]["id"], "t": "Карта рифов и ворон"}]
do(gm, w, "open", fields=f)
s = see(pl, w)
ok(s["status"] == "open" and s["role"] == "signer" and s["takes"][0].get("chg") and not s["gives"][0].get("chg") and s["dim"] and s["dimchg"] and "НЕКРОМАНТ" not in text(pl.get(f"/contract/{w}/data")), "на столе: изменённое Мастером помечено, тайная строка — вязью")
do(gm, w, "withdraw")
ok(see(pl, w)["status"] == "wish" and see(pl, w)["takes"][0]["t"] == "Карта рифов и год службы" and see(pl2, w) is None, "убрали со стола: автор снова видит своё предложение")
do(gm, w, "open")
do(pl, w, "sign", signer=sig(pl, w), rev=see(pl, w)["rev"], ink=INK); do(gm, w, "seal")
for i in range(5):
    last = offer(pl, H["Торин"])
r = pl.post(f"/campaign/{cid}/contracts", data={"csrf_token": pl.t, "wish": "1", "hero": H["Торин"]})
ok(r.headers["Location"].endswith("/contracts"), "больше пяти незаконченных предложений не завести")
do(pl, last, "drop")
ok(see(pl, last) is None, "своё предложение можно убрать")

# ---------- выкуп ----------
import turntables.money as M  # noqa: E402


def purse(name, coins=None):
    with A.app.test_request_context():
        st = A.load_char_state(H[name])
        if coins is not None:
            st["coins"] = {**st["coins"], "pp": 0, "ep": 0, "sp": 0, "cp": 0, "gp": coins}
            A.save_char_state(H[name], st); A.get_db().commit()
        return M.total(st["coins"])


purse("Торин", 40)
me = sig(pl, w)
do(pl2, w, "buy", 403, signer=me)
ok("Не хватает 10 зм" in do(pl, w, "buy", 409, signer=me)["error"], "денег мало — просьба не уходит")
purse("Торин", 70)
do(pl, w, "buy", signer=me)
s = see(gm, w)
ok(s["signers"][0]["buy"] and s["signers"][0]["cash"] == "70 зм" and next(r for r in live(gm)["contracts"] if r["id"] == w)["n"] == 1 and purse("Торин") == 7000, "Мастер видит просьбу, деньги ещё у героя")
ok("cash" not in text(pl3.get(f"/contract/{w}/data")) and "70 зм" not in text(pl3.get(f"/contract/{w}/data")), "чужой кошелёк отряду не виден")
do(pl, w, "bought", 403, signer=me)
do(gm, w, "buy_no")
ok(not see(pl, w)["signers"][0]["buy"] and see(pl, w)["status"] == "signed", "не принят: договор в силе")
do(gm, w, "price", buy_price="60 зм", buy_text="ворон на свободе")
ok(see(pl, w)["buy"] == "60 зм и ворон на свободе" and see(pl, w)["buylate"], "цену изменили после подписания, на листе пометка")
do(gm, w, "price", 409, buy_price="много")
do(pl, w, "buy", signer=me)
purse("Торин", 10)
do(gm, w, "bought", 409, signer=me)
ok(see(gm, w)["status"] == "signed" and purse("Торин") == 1000, "деньги уже потратил: ничего не списано")
purse("Торин", 70)
do(gm, w, "bought", signer=me)
ok(see(pl, w)["status"] == "bought" and purse("Торин") == 1000 and tv.get("/tv/state").get_json()["contract"]["kind"] == "bought", "выкуплен: 60 зм списаны, сцена на телевизоре")
ok(any(r.get("ev", {}).get("kind") == "bought" for r in live(pl)["contracts"]), "и у подписавшего")
do(gm, w, "bought", 409, signer=me)
back()
ok(see(pl, w)["status"] == "signed" and purse("Торин") == 7000, "«Отменить» вернуло и договор, и деньги")
do(gm, w, "bought", signer=0)
ok(see(pl, w)["status"] == "bought" and purse("Торин") == 7000, "«Без списания»: кошелёк не тронут")
z2 = new("guild")
do(gm, z2, "open", fields=fields(z2, title="ТИХИЙ ВЫКУП", heroes=[H["Торин"]], secret=True, buy_price="5 зм"))
do(pl, z2, "sign", signer=sig(pl, z2), rev=1, ink=INK); do(gm, z2, "seal")
v0 = ver()
do(pl, z2, "buy", signer=sig(pl, z2)); do(gm, z2, "bought", signer=sig(pl, z2))
ok(ver() == v0 and silent((pl2, pl3, tv, out), z2, "ТИХИЙ ВЫКУП"), "выкуп тайного договора отряд не замечает")

# ---------- печать на бумагу ----------
pr = new("devil")
do(gm, pr, "open", fields=fields(pr, heroes=[H["Торин"]]))
t = pl.get(f"/contract/{pr}/print").get_data(as_text=True)
ok(json.dumps(TRAP)[1:-1] not in t and TRAP not in t and "Весь, с тайными" not in t, "в печати у игрока тайных строк нет даже в данных")
t = gm.get(f"/contract/{pr}/print").get_data(as_text=True)
j = json.loads(t.split('id="cpr-data">')[1].split("</script>")[0])
ok(TRAP not in json.dumps(j["player"], ensure_ascii=False) and j["player"]["dim"] and TRAP in json.dumps(j["full"], ensure_ascii=False), "у Мастера два листа: как у игрока и полный")
ok(out.get(f"/contract/{pr}/print").status_code != 200, "чужому печати нет")

# ---------- тематики: у каждой есть цвета, рисунок, раздел и заготовка ----------
import os  # noqa: E402
from turntables import contracts_data as CD  # noqa: E402
_r = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_css, _js = ("".join(open(os.path.join(_r, "static", f + x), encoding="utf-8").read() for f in ("contract-paper", "contract-looks")) for x in (".css", ".js"))
_keys = [x[0] for x in CD.LOOKS]
ok(len(_keys) == len(set(_keys)) == 30 and not [k for k in _keys if f".lk-{k} {{ --cp:" not in _css or f"    {k}: {{ink: [" not in _js], f"тематик {len(_keys)}, у каждой свои цвета и рисунок")
ok(sorted(k for _, ks in CD.T.GROUPS for k in ks) == sorted(_keys) and sorted(p["look"] for p in CD.PRESETS) == sorted(_keys), "каждая тематика стоит в одном разделе и имеет заготовку")
_page = gm.get(f"/campaign/{cid}/contracts").get_data(as_text=True)
ok(all(f'value="{p["key"]}"' in _page for p in CD.PRESETS + (CD.BLANK,)) and all(f"<h3>{n}</h3>" in _page for n, _ in CD.T.GROUPS), "все заготовки на странице, по разделам")
for _p in CD.T.PRESETS:
    _s = see(gm, new(_p["key"]))
    assert _s["look"] == _p["look"] and _s["title"] == _p["title"] and len(_s["gives"]) == len(_p["gives"]) and len(_s["fine"]) == len(_p["fine"]), _p["key"]
ok(True, "заготовка каждой тематики открывается со своими условиями")

# ---------- мусор в форме ----------
bad = new("blank")
do(gm, bad, "save", fields={"gives": [{"t": "а" * 999}, "x", {"id": "<b>", "t": " "}] + [{"t": str(i)} for i in range(20)], "look": "zzz", "fine": [{"t": "тест", "mode": "?"}], "heroes": [H["Торин"], 777, "x"]})
s = see(gm, bad)
ok(len(s["gives"][0]["t"]) == 240 and len(s["gives"]) <= 8 and s["look"] == "guild" and s["fine"][0]["mode"] == "open" and len(s["signers"]) == 1 and s["title"] == "Договор", "форма чистит чужой ввод")
do(gm, bad, "save", 409, fields={"term_kind": "days", "term_days": 0})
do(gm, bad, "copy")
print("ALL OK")
