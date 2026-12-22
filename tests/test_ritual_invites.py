"""Ритуал сбора, приглашения: логины и пароли без похожих символов, прощающий ввод, свитки с QR-кодом входа."""
import re
from common import A, client, ok, q, tok
from turntables import ritual_live as R

gm = client("master", admin=True)
cid = q("SELECT id FROM campaigns")[0]["id"]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


names = ["Федя", "Тоня", "Ева", "Нина", "Рита"]
ok(manage("prepare", cid=cid, names="\n".join(names)).status_code == 302, "приглашения подготовлены")
rid = q("SELECT id FROM ritual_run")[0]["id"]
page = gm.get("/admin/ritual").text
tickets = re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', page, re.S)
safe = set(R.ALPHABET)
ok(len(tickets) == 5 and all(re.fullmatch(r"r-[a-z2-9]{5}", a) and set(a[2:]) <= safe for a, _ in tickets),
   "логин приглашения — r- и пять знаков без похожих букв и цифр")
ok(all(re.fullmatch(r"[a-z2-9]{5}-[a-z2-9]{5}", p) and set(p.replace("-", "")) <= safe for _, p in tickets)
   and not safe & set("ilo01"), "пароль — две пятёрки знаков через чёрточку, без i, l, o, 0, 1")
ok(len({p for _, p in tickets}) == 5 and len({a for a, _ in tickets}) == 5, "логины и пароли не повторяются")
ok(all(f'title="Номер места — он же на свитке">{i}</b>' in page for i in range(1, 6)), "в списке Мастера у мест есть номера")

# свитки: по одному на место, с QR-кодом входа; скрытых имён на них нет
inv = gm.get("/admin/ritual/invites?base=https://table.example.ru/").text
ok(inv.count('<article class="scroll"') == 5 and inv.count('<svg class="qr"') == 5, "пять свитков, на каждом QR-код")
ok(all(a in inv and p in inv for a, p in tickets) and not any(n in inv for n in names), "на свитке логин и пароль, но не скрытое имя")
ok(all(f"https://table.example.ru/login?u={a}" in inv for a, _ in tickets) and "№ 5" in inv, "адрес входа с логином и номер места")
ok("https://" not in gm.get("/admin/ritual/invites?base=192.168.1.5:5000").text.split("<article")[1]
   and "http://192.168.1.5:5000/login?u=" in gm.get("/admin/ritual/invites?base=192.168.1.5:5000").text, "адрес без схемы дополняется http://")
ok(A.app.test_client().get("/admin/ritual/invites").status_code in (302, 403), "свитки видит только Мастер")
pl = client("player")
ok(pl.get("/admin/ritual/invites").status_code == 403, "игроку свитки недоступны")

# настройка свитков: по умолчанию свиток как был, правки Мастера хранятся у сбора и проверяются сервером
import json  # noqa: E402
plain = R.scroll_read("")
ok(all(plain[k] == {"on": True, "text": None} for k in R.SCROLL_TEXTS) and all(plain[k] for k in R.SCROLL_SHOW)
   and plain["picture"] == "part" and plain["boxes"] == [], "без настройки свиток обычный: все части на месте, тексты свои")
ok('data-edit-toggle' in inv and "ritual-scroll-editor.js" in inv and 'id="scroll-setup"' in inv, "на странице свитков есть «Настроить свиток»")
seat_uids = [row["uid"] for row in q("SELECT uid FROM ritual_seat WHERE rid=? ORDER BY uid", (rid,))]
ok(all(f'data-uid="{u}"' in inv for u in seat_uids), "свиток знает своё место — для надписи только на нём")
made = {"title": {"on": True, "text": "  Зов  костра  "}, "lead": {"on": False, "text": None}, "foot": {"text": 5},
        "qr": False, "creds": "нет", "picture": "sign",
        "boxes": [{"id": "a1", "text": "Приходи к восьми\r\nс кружкой", "x": 150, "y": -4, "w": 90, "size": 99, "align": "middle", "bold": True},
                  {"id": "a1", "text": "Только тебе", "seat": seat_uids[1], "italic": "да"},
                  {"text": "Чужое место", "seat": 999999},
                  {"text": "Не место", "seat": True}, "мусор"]}
r = gm.post("/admin/ritual", data=dict(action="scroll", rid=rid, csrf_token=gm.t, scroll=json.dumps(made)))
saved = r.get_json()["scroll"]
ok(r.status_code == 200 and saved["title"] == {"on": True, "text": "Зов костра"} and saved["lead"] == {"on": False, "text": None}
   and saved["foot"] == {"on": True, "text": None}, "тексты: пробелы сжаты, скрытое запомнено, не строка — обычный текст")
ok(saved["qr"] is False and saved["creds"] is True and saved["picture"] == "sign", "переключатели: только явное «нет» прячет часть свитка")
b1, b2 = saved["boxes"][0], saved["boxes"][1] if len(saved["boxes"]) > 1 else {}
ok(len(saved["boxes"]) == 2 and b1["text"] == "Приходи к восьми\nс кружкой" and (b1["x"], b1["y"], b1["size"], b1["align"]) == (95, 0, 40, "left")
   and b1["w"] == 5 and b1["bold"] is True, "своя надпись: строки сохранены, место, ширина и размер в пределах свитка")
ok(b2.get("seat") == seat_uids[1] and b2.get("id") != b1["id"] and b2.get("italic") is False,
   "надпись одного свитка остаётся его; повтор имени получает новое; чужое место и мусор выброшены")
ok(json.loads(q("SELECT scroll FROM ritual_run WHERE id=?", (rid,))[0]["scroll"]) == saved, "настройка хранится у сбора")
page2 = gm.get("/admin/ritual/invites").text
setup = json.loads(re.search(r'<script id="scroll-setup" type="application/json">(.*?)</script>', page2, re.S).group(1))
ok(setup["scroll"] == saved and setup["rid"] == rid and setup["csrf"], "страница свитков получает настройку и всё для сохранения")
ok(gm.post("/admin/ritual", data=dict(action="scroll", rid=rid, csrf_token=gm.t, scroll="{не json")).status_code == 400
   and gm.post("/admin/ritual", data=dict(action="scroll", rid=rid, csrf_token=gm.t, scroll="x" * 70000)).status_code == 400
   and json.loads(q("SELECT scroll FROM ritual_run WHERE id=?", (rid,))[0]["scroll"]) == saved, "испорченная настройка не затирает сохранённую")
ok(gm.post("/admin/ritual", data=dict(action="scroll", rid=rid + 1, csrf_token=gm.t, scroll="{}")).status_code == 409, "чужой сбор не правится")
ok(pl.post("/admin/ritual", data=dict(action="scroll", rid=rid, csrf_token=pl.t, scroll="{}")).status_code == 403, "игроку настройка свитков недоступна")
many = gm.post("/admin/ritual", data=dict(action="scroll", rid=rid, csrf_token=gm.t,
                                          scroll=json.dumps({**saved, "boxes": [{"text": str(i)} for i in range(40)]}))).get_json()["scroll"]
ok(len(many["boxes"]) == R.SCROLL_BOXES and len({b["id"] for b in many["boxes"]}) == R.SCROLL_BOXES, "своих надписей не больше 24, имена разные")
gm.post("/admin/ritual", data=dict(action="scroll", rid=rid, csrf_token=gm.t, scroll=json.dumps(saved)))

# вход: логин уже вписан по ссылке из QR; чёрточку, пробелы и заглавные буквы в пароле прощаем
ok(manage("start", rid=rid).status_code == 302, "ритуал начат")
alias, pw = tickets[0]
c = A.app.test_client()
form = c.get(f"/login?u={alias}").text
ok(f'value="{alias}"' in form and 'autocapitalize="none"' in form, "страница входа открывается с вписанным логином")


def login(username, password):
    c = A.app.test_client()
    r = c.post("/login", data=dict(csrf_token=tok(c.get("/login").text), username=username, password=password), follow_redirects=True)
    return r.request.path


ok(login(alias, pw.replace("-", "x")) == "/login", "неверный пароль не подходит")
ok(login(alias, pw) == "/ritual", "вход с паролем как на свитке")
ok(login(alias.upper(), " " + pw.replace("-", "").upper() + " ") == "/ritual", "заглавными, без чёрточки и с пробелами — тоже вход")
alias2, pw2 = tickets[1]
ok(login(alias2, pw2[:5] + " " + pw2[6:]) == "/ritual", "пробел вместо чёрточки — вход")

# новый пароль от Мастера — того же вида; старый перестаёт подходить
uid = q("SELECT uid FROM ritual_seat WHERE alias=?", (tickets[2][0],))[0]["uid"]
manage("reset", rid=rid, uid=uid)
new = dict(re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([a-z0-9-]+)</code>', gm.get("/admin/ritual").text, re.S))[tickets[2][0]]
ok(new != tickets[2][1] and re.fullmatch(r"[a-z2-9]{5}-[a-z2-9]{5}", new), "новый пароль выдан в том же виде")
ok(login(tickets[2][0], tickets[2][1]) == "/login" and login(tickets[2][0], new) == "/ritual", "старый пароль не подходит, новый — подходит")

# приглашения прежнего формата продолжают работать
old_uid = q("SELECT uid FROM ritual_seat WHERE alias=?", (tickets[3][0],))[0]["uid"]
from common import x  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402
x("UPDATE ritual_invite SET nonce='0123456789abcdef0123456789abcdef' WHERE uid=?", (old_uid,))
shown = dict(re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([A-Za-z0-9_-]+)</code>', gm.get("/admin/ritual").text, re.S))[tickets[3][0]]
x("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(shown), old_uid))
ok(len(shown) == 12 and login(tickets[3][0], shown) == "/ritual" and login(tickets[3][0], shown.lower() + "!") == "/login",
   "приглашение, выданное до смены формата, входит со своим прежним паролем")

# следующий сбор получает свитки, как их настроили в прошлый раз, но без надписей прежних мест
manage("cancel", rid=rid)
manage("prepare", cid=cid, names="Тая\nРома\nВика\nЛёша")
nxt = q("SELECT id, scroll FROM ritual_run ORDER BY id DESC LIMIT 1")[0]
kept = json.loads(nxt["scroll"])
ok(nxt["id"] != rid and kept["title"] == saved["title"] and kept["picture"] == "sign" and kept["qr"] is False
   and [b["text"] for b in kept["boxes"]] == [b1["text"]], "новый сбор: свиток как в прошлый раз, надписи отдельных мест не переходят")
print("ALL OK")
