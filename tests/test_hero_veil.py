"""Загадка (turntables/hero_veil.py): пока Мастер не показал героя столу, остальные игроки и телевизор не узнают о нём
ничего — ни имени, ни расы и класса, ни портрета, ни того, кто им играет. Проверяется каждая дорога к герою: «Отряд»,
страницы и портрет по прямым адресам, поиск, приложение, живые обновления, экран, лог, уведомления, сцены на весь экран,
чат, голосования, ведомость дележа, заметки. У каждой проверки утечки есть пара: владелец и Мастер героя видят.
Ответы JSON разбираются (get_json), русские слова в сыром тексте закодированы \\uXXXX."""
import json
import os

from common import *
import seed  # noqa: F401

gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("DELETE FROM characters WHERE campaign_id = ?", (cid,))
x("DELETE FROM campaign_members WHERE campaign_id = ?", (cid,))


def rules(**changes):
    z = dict({"prologue": True, "class_repeat": True, "race_repeat": True, "mystery": True, "room": "masks"}, **changes)
    x("UPDATE campaigns SET zero = ? WHERE id = ?", (json.dumps(z), cid))


rules()
NAMES = ("Ярослава", "Доброгнев", "Светозар")
P = {n: client(n) for n in NAMES}
ID = {n: q("SELECT id FROM users WHERE username = ?", (n,))[0]["id"] for n in NAMES}
for n in NAMES:
    x("INSERT INTO campaign_members VALUES (?, ?)", (cid, ID[n]))
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Экран", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()          # client() из common.py берёт CSRF со страницы аккаунта — наблюдателю она закрыта
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "Экран", "password": "secret12"})
A.problems_of = lambda ch: []       # чек готовности здесь не проверяется: герои условные

HERO, TALE, FILE = "Велимудра Затаённая", "Выросла в Чернолесской обители", "veil-secret-a.webp"
SECRETS = (HERO, "Велимудра", "Затаённая", "Чернолесской", FILE, "veil-secret-a")
for name in (FILE, FILE[:-5] + ".orig.webp"):
    with open(os.path.join(A.PORTRAIT_DIR, name), "wb") as f:
        f.write(b"RIFF\x00\x00\x00\x00WEBPVP8 ")


def post(who, path, **data):
    c = gm if who == "gm" else P[who]
    return c.post(path, data=dict(csrf_token=c.t, **data))


def hero(who, title, owner=None, **sheet):
    data = dict({"level": 1, "class": "wizard", "race": "elf", "subrace": "wood"}, **sheet)
    extra = {"owner_id": ID[owner]} if owner else {}
    r = post(who, "/character/new", name=title, campaign_id=cid, data=json.dumps(data, ensure_ascii=False), **extra)
    assert r.status_code == 302, (who, title, r.status_code)
    return q("SELECT id FROM characters WHERE name = ? ORDER BY id DESC", (title,))[0]["id"]


def approval(who, hid, action):
    r = post(who, f"/character/{hid}/approval", action=action)
    assert r.status_code == 302, (who, action, r.status_code)


def text(c, path):
    """Страница или JSON целиком, раскодированные: что бы ни пришло, имя героя в нём должно читаться как есть."""
    r = c.get(path)
    body = r.get_data(as_text=True)
    r.close()
    if r.is_json:
        body = json.dumps(r.get_json(), ensure_ascii=False)
    return r.status_code, body


def clean(body):
    return not any(s in body for s in SECRETS)


def flags(hid):
    r = q("SELECT veiled, joined FROM characters WHERE id = ?", (hid,))[0]
    return r["veiled"], r["joined"]


class As:
    """Вызов функций сайта от имени пользователя (или телевизора) — там, где у функции нет своей страницы."""
    def __init__(self, name, tv_view=False):
        self.name, self.tv_view = name, tv_view

    def __enter__(self):
        self.ctx = A.app.test_request_context()
        self.ctx.push()
        A.g.user = A.get_db().execute("SELECT * FROM users WHERE username = ?", (self.name,)).fetchone()
        if self.tv_view:
            A.g.tv_view = True
        return self

    def __exit__(self, *exc):
        A.get_db().commit()
        self.ctx.pop()


# ---------- герой ещё не согласован: для остальных его нет вовсе ----------
ha = hero("Ярослава", HERO, backstory=TALE)
x("UPDATE characters SET portrait = ? WHERE id = ?", (FILE, ha))
ok(flags(ha) == (1, 0), "новый герой игрока в кампании с загадкой — тайный и ещё не в отряде")
code, page = text(P["Доброгнев"], f"/campaign/{cid}/party")
ok(code == 200 and clean(page) and 'class="member-tile mystery"' not in page, "до согласования другой игрок не видит в «Отряде» ни героя, ни «?»")
ok(HERO in text(P["Ярослава"], f"/campaign/{cid}/party")[1] and HERO in text(gm, f"/campaign/{cid}/party")[1], "владелец и Мастер героя видят")
approval("Ярослава", ha, "submit")
approval("gm", ha, "approve")
ok(flags(ha) == (1, 1), "Мастер согласовал: герой вошёл в отряд и остался загадкой")
ok(q("SELECT kind, face FROM hero_show WHERE character_id = ?", (ha,)) == [{"kind": "join", "face": "veiled"}], "экрану оставлено событие: в отряд встала карточка с «?»")

# ---------- «Отряд»: безымянный «?» ----------
code, page = text(P["Доброгнев"], f"/campaign/{cid}/party")
tile = page.split('class="member-tile mystery"', 1)[1].split("mt-sub", 1)[0]
ok(clean(page) and page.count('class="member-tile mystery"') == 1 and "Неизвестный герой" in tile, "другой игрок видит в «Отряде» одного «Неизвестного героя»")
ok("Ярослава" not in tile and f'"{ha}"' not in tile and f"-{ha}\"" not in tile and A.hero_veil.NAME in tile, "у «?» нет ни игрока, ни номера героя")
mine = text(P["Ярослава"], f"/campaign/{cid}/party")[1]
ok(HERO in mine and 'class="member-tile mystery"' not in mine, "свой герой у владельца — обычный, не «?»")
ok(text(gm, f"/campaign/{cid}/party")[1].count('class="member-tile mystery"') == 0, "Мастеру «?» не нужны: он видит героев")

# ---------- прямые адреса героя ----------
PAGES = ("", "/print", "/history", "/edit", "/prepare", "/roll-extras", "/shape")
for tail in PAGES:       # лист и печать — «нет такого героя»; страницы только для Мастера отказывают ещё раньше
    code, body = text(P["Доброгнев"], f"/character/{ha}{tail}")
    ok(code in ((404,) if tail in ("", "/print") else (302, 403, 404)) and clean(body), f"чужой тайный герой по адресу /character/N{tail or ''} закрыт")
ok(text(P["Ярослава"], f"/character/{ha}")[0] == 200 and text(gm, f"/character/{ha}")[0] == 200 and text(P["Ярослава"], f"/character/{ha}/print")[0] == 200,
   "владельцу и Мастеру лист открыт")
for path, data in ((f"/character/{ha}/track", {"op": "damage", "n": "1"}), (f"/character/{ha}/status", {"status": "dead"}),
                   (f"/character/{ha}/items", {"action": "add", "name": "Нож"}), (f"/character/{ha}/coins", {"gp": "1"}),
                   (f"/character/{ha}/portrait", {"action": "delete"}), (f"/character/{ha}/check", {"skill": "stealth"})):
    r = post("Доброгнев", path, **data)
    ok(r.status_code in (403, 404) and clean(r.get_data(as_text=True)), f"менять чужого тайного героя нельзя: {path.rsplit('/', 1)[1]}")
ok(q("SELECT status, portrait FROM characters WHERE id = ?", (ha,)) == [{"status": "alive", "portrait": FILE}], "и герой остался цел")

# ---------- портрет ----------
for name in (FILE, FILE[:-5] + ".orig.webp"):
    r = P["Доброгнев"].get(f"/portraits/{name}")
    ok(r.status_code == 404, f"портрет тайного героя по прямой ссылке другому игроку не отдаётся ({name[-9:]})")
    for c in (P["Ярослава"], gm):
        r = c.get(f"/portraits/{name}")
        ok(r.status_code == 200, "владельцу и Мастеру портрет отдаётся")
        r.close()
with open(os.path.join(A.PORTRAIT_DIR, f"draft-{ID['Ярослава']}.orig.webp"), "wb") as f:
    f.write(b"RIFF\x00\x00\x00\x00WEBPVP8 ")
ok(P["Доброгнев"].get(f"/portraits/draft-{ID['Ярослава']}.orig.webp").status_code == 404, "портрет чужого черновика по угаданному адресу не отдаётся")
r = P["Ярослава"].get(f"/portraits/draft-{ID['Ярослава']}.orig.webp")
ok(r.status_code == 200, "свой черновик — отдаётся")
r.close()

# ---------- поиск, приложение, живые обновления ----------
for path in ("/search?q=Велимудра", "/search?q=Чернолесской"):       # сам запрос страница повторяет в строке поиска — ищем находку
    code, body = text(P["Доброгнев"], path)
    ok(code == 200 and HERO not in body and TALE not in body and f"/character/{ha}" not in body, f"поиск «{path.split('=')[1]}» другому игроку героя не находит")
for path in ("/search/suggest?q=Вели", f"/api/player/campaigns/{cid}/party", "/live", "/", "/characters/my",
             f"/campaign/{cid}/stats", f"/campaign/{cid}/journal", "/notes", "/chat/api"):
    code, body = text(P["Доброгнев"], path)
    ok(code in (200, 404) and clean(body), f"другой игрок: {path.split('?')[0]} героя не выдаёт")
ok(f"/character/{ha}" in text(P["Ярослава"], "/search?q=Велимудра")[1] and f"/character/{ha}" in text(gm, "/search?q=Чернолесской")[1],
   "владелец и Мастер героя находят поиском (находка подсвечена, поэтому сверяем ссылку)")
api = P["Ярослава"].get(f"/api/player/campaigns/{cid}/party").get_json()
ok([h["name"] for h in api["heroes"]] == [HERO] and P["Доброгнев"].get(f"/api/player/campaigns/{cid}/party").get_json()["heroes"] == [],
   "приложение: владелец видит своего героя, другой игрок — никого")

# ---------- телевизор ----------
for path in ("/tv", "/tv/frame", "/tv/state"):
    code, body = text(tv, path)
    ok(code == 200 and clean(body) and "Ярослава" not in body, f"экран {path}: ни героя, ни игрока")
frame = tv.get("/tv/frame").get_json()["html"]
ok(frame.count("tv-veiled") == 1 and "Неизвестный герой" in frame and f"tv-pc-{ha}" not in frame, "на экране в отряде стоит один безымянный «?»")
code, body = text(gm, "/tv/frame")
ok(clean(body) and "tv-veiled" in body, "предпросмотр экрана у Мастера показывает то же, что видит стол")

# ---------- лог, уведомления, сцены на весь экран ----------
post("gm", f"/character/{ha}/track", op="damage", n="2")
rows = q("SELECT text, gm_only, private_to FROM log_entries WHERE campaign_id = ? AND text LIKE ?", (cid, f"%{HERO}%"))
ok(rows and all(r["gm_only"] or r["private_to"] == ID["Ярослава"] for r in rows), "строка лога о тайном герое — только владельцу и Мастеру")
with As("gm"):
    A.log_event(cid, [f"{HERO} находит ключ", "Отряд идёт дальше", f"{HERO} и Тихомир Безымянный спорят"])
    A.notify_campaign(cid, f"{HERO} открывает дверь", "")
    A.notify_campaign(cid, "Отряд открывает дверь", "")
    A.fx_event(cid, "rest-done", rid=1, heroes=[{"name": HERO, "av": f"/portraits/{FILE}", "hp0": 3, "hp1": 7}, {"name": "Открытый", "hp0": 1, "hp1": 2}],
               gm={"note": HERO})
    A.fx_event(cid, "tv-nat20", who=HERO, what="Скрытность")
ok(q("SELECT private_to, gm_only FROM log_entries WHERE text = 'Отряд идёт дальше'") == [{"private_to": None, "gm_only": 0}], "строка без героя видна всем, как раньше")
for path in (f"/campaign/{cid}/party", "/live", "/tv/state", "/tv/frame"):
    for c in (P["Доброгнев"], tv):
        ok(clean(text(c, path)[1]), f"лог, уведомления и сцены героя не называют: {path}")
toasts = lambda n: [r["text"] for r in q("SELECT text FROM toasts WHERE user_id = ?", (ID[n],))]
ok(not any(HERO in t for t in toasts("Доброгнев")) and any("Отряд открывает дверь" in t for t in toasts("Доброгнев")),
   "уведомление о тайном герое другому игроку не приходит, обычное — приходит")
ok(any(HERO in t for t in toasts("Ярослава")), "владельцу уведомление о его герое приходит")
fx = {r["kind"]: json.loads(r["data"]) for r in q("SELECT kind, data FROM fx_events WHERE campaign_id = ?", (cid,))}
ok([h["name"] for h in fx["rest-done"]["heroes"]] == ["Открытый"] and fx["rest-done"]["gm"] == {"note": HERO},
   "итог отдыха хранится без тайного героя; заметка для Мастера не тронута")
ok(fx["tv-nat20"] == {"who": A.hero_veil.NAME, "what": "Скрытность"}, "натуральная 20 на экране — у «Неизвестного героя»")
ok(HERO in text(P["Ярослава"], f"/campaign/{cid}/party")[1], "владелец строки лога о своём герое видит")

# ---------- подписи, чат, голосования, ведомость, заметки ----------
with As("Доброгнев"):
    ok(A.author_name(cid, ID["Ярослава"]) == "Ярослава", "запись игрока с тайным героем подписана ником, а не героем")
    ok(A.chat_people(cid)[ID["Ярослава"]]["name"] == "Ярослава" and A.chat_my_chars(cid, ID["Ярослава"]) == [], "в чате тайного героя нет: ни в именах, ни «от лица»")
    ok(next(p for p in A.campaign_players(cid) if p["id"] == ID["Ярослава"])["chars"] == [], "список игроков кампании тайного героя не называет")
    ok(A.character_info(A.get_db().execute("SELECT * FROM characters WHERE id = ?", (ha,)).fetchone())["name"] == A.hero_veil.NAME,
       "строка героя, прочитанная мимо общего списка, — пустая заглушка")
    ok(A.hero_named(cid, f"Слово «{HERO.lower()}» в тексте") == {ID["Ярослава"]} and A.hero_named(cid, "Велимудрая сова") == set(), "имя ищется целым словом, без учёта регистра")
with As("Ярослава"):
    ok(next(p for p in A.campaign_players(cid) if p["id"] == ID["Ярослава"])["chars"] == [HERO], "а владельцу — называет")
r = post("Доброгнев", "/notes/save", kind="character", id=str(ha), text="кто это")
ok(r.status_code == 403, "заметку «о герое» к чужому тайному герою не завести (иначе сайт назвал бы его в списке заметок)")
ok(post("Ярослава", "/notes/save", kind="character", id=str(ha), text="мой герой").status_code == 200, "к своему — можно")

# ---------- раскрытие ----------
with As("gm"):
    ok(A.hero_reveal(ha) is not None and A.hero_reveal(ha) is None, "Мастер показывает героя столу один раз")
ok(flags(ha) == (0, 1) and [r["kind"] for r in q("SELECT kind FROM hero_show WHERE character_id = ? ORDER BY id", (ha,))] == ["join", "reveal"], "герой раскрыт, событие записано")
code, page = text(P["Доброгнев"], f"/campaign/{cid}/party")
ok(HERO in page and 'class="member-tile mystery"' not in page and text(P["Доброгнев"], f"/character/{ha}")[0] == 200, "теперь его видят все: «Отряд» и лист")
ok(HERO in text(tv, "/tv/frame")[1] and "tv-veiled" not in text(tv, "/tv/frame")[1], "и экран")
r = P["Доброгнев"].get(f"/portraits/{FILE}")
ok(r.status_code == 200, "портрет раскрытого героя отдаётся")
r.close()

# ---------- бой раскрывает участников ----------
hb = hero("Доброгнев", "Громобой Потаённый")
hc = hero("Светозар", "Тихомир Безымянный")
for who, hid in (("Доброгнев", hb), ("Светозар", hc)):
    approval(who, hid, "submit")
    approval("gm", hid, "approve")
ok(flags(hb) == (1, 1) and flags(hc) == (1, 1) and text(P["Ярослава"], f"/campaign/{cid}/party")[1].count('class="member-tile mystery"') == 2, "два новых героя — два «?»")
keys = lambda body: sorted(part.split('"', 1)[0] for part in body.split('data-veil="')[1:])
on_tv = keys(tv.get("/tv/frame").get_json()["html"])
ok(keys(text(P["Ярослава"], f"/campaign/{cid}/party")[1]) == on_tv and len(set(on_tv)) == 2 and all(k[0] == "v" and len(k) == 13 for k in on_tv),
   "ключи «?» одинаковы на планшете и экране; это случайные метки, а не номера героев")
post("gm", f"/campaign/{cid}/session/start")
r = post("gm", f"/campaign/{cid}/combat", action="start", pc=str(hb))
ok(flags(hb) == (0, 1) and flags(hc) == (1, 1), "бой начался: участник раскрыт, оставшийся в стороне — нет")
ok(q("SELECT kind, face FROM hero_show WHERE character_id = ? ORDER BY id", (hb,))[-1] == {"kind": "fight", "face": "open"}, "раскрытие боем записано событием")
body = text(P["Ярослава"], f"/campaign/{cid}/party")[1]
ok("Громобой Потаённый" in body and "Тихомир" not in body and body.count('class="member-tile mystery"') == 1, "участника боя видят все, второй герой остаётся «?»")

# ---------- герои открыты; героя игроку создаёт Мастер ----------
rules(mystery=False)
x("DELETE FROM characters WHERE id = ?", (hc,))
hd = hero("Светозар", "Ясномысл Открытый")
ok(flags(hd) == (0, 0) and "Ясномысл" not in text(P["Ярослава"], f"/campaign/{cid}/party")[1], "герои открыты: до согласования нового героя остальные всё равно не видят")
approval("Светозар", hd, "submit")
approval("gm", hd, "approve")
ok(flags(hd) == (0, 1) and "Ясномысл Открытый" in text(P["Ярослава"], f"/campaign/{cid}/party")[1], "согласован — сразу виден всем")
ok(q("SELECT kind, face FROM hero_show WHERE character_id = ?", (hd,)) == [{"kind": "join", "face": "open"}], "и на экран летит карточка с самим героем")
rules(mystery=True)
x("DELETE FROM characters WHERE id = ?", (hd,))
he = hero("gm", "Мастеров Подарок", owner="Светозар")
ok(flags(he) == (1, 1) and q("SELECT kind, face FROM hero_show WHERE character_id = ?", (he,)) == [{"kind": "join", "face": "veiled"}],
   "героя игроку создал Мастер: он сразу в отряде и тоже загадка")
hf = hero("gm", "Проводник Без Игрока")
ok(flags(hf) == (0, 1) and "Проводник Без Игрока" in text(P["Ярослава"], f"/campaign/{cid}/party")[1], "герой без игрока тайной не бывает")
print("ALL OK")
