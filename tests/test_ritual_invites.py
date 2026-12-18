"""Ритуал сбора, приглашения: логины и пароли без похожих символов, прощающий ввод, свитки с QR-кодом входа."""
import re
from common import A, client, ok, q, tok
from turntables import ritual_live as R

gm = client("master", admin=True)
cid = q("SELECT id FROM campaigns")[0]["id"]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


names = ["Федя", "Тоня", "Зоя", "Нина", "Рита"]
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
print("ALL OK")
