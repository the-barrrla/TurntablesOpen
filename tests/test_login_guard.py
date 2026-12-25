"""Предел попыток входа: после пяти неверных паролей подряд — пауза, и она растёт. Раньше пароль (и код приглашения)
можно было подбирать без счёта: 30 неверных подряд, 31-й верный — вошёл."""
from common import *
import seed  # noqa: F401
from turntables import login_guard as G

T = [1000.0]
G.clock = lambda: T[0]          # время двигает проверка, а не часы


def fresh():
    G._fails.clear()
    T[0] += 10000


def site(login, password, addr=None, peer=None):
    """Вход на сайте новым браузером → (код ответа, текст страницы, вошёл ли)."""
    c = A.app.test_client()
    base = {"REMOTE_ADDR": peer} if peer else {}
    t = tok(c.get("/login", environ_base=base).get_data(as_text=True))
    r = c.post("/login", data={"csrf_token": t, "username": login, "password": password}, environ_base=base,
               headers={"X-Forwarded-For": addr} if addr else {})
    with c.session_transaction() as s:
        return r.status_code, r.get_data(as_text=True), "uid" in s


def native(login, password):
    """Вход из приложения игрока → (код ответа, ответ)."""
    c = A.app.test_client()
    r = c.post("/api/player/session", data={"csrf_token": c.get("/api/player/session").json["csrf"], "username": login, "password": password})
    return r.status_code, r.get_json(), r.headers.get("Retry-After")


# --- четыре ошибки прощаются, пятая назначает паузу ---
fresh()
for n in range(1, 5):
    code, page, inside = site("pl", f"не-тот-{n}")
    ok(code == 200 and "Неверный логин или пароль." in page and not inside, f"ошибка {n}: обычный отказ, без паузы")
code, page, inside = site("pl", "secret12")
ok(code == 302 and inside, "после четырёх ошибок верный пароль входит")
for n in range(1, 5):
    site("pl", f"не-тот-{n}")
code, page, inside = site("pl", "secret12")
ok(code == 302 and inside, "верный вход обнулил счёт: ещё четыре ошибки снова прощены")

fresh()
for n in range(1, 5):
    site("pl", f"не-тот-{n}")
code, page, inside = site("pl", "не-тот-5")
ok(code == 429 and "Слишком много неверных попыток. Попробуйте снова через 30 с." in page and not inside, f"пятая ошибка подряд — пауза 30 с: {code}")
code, page, inside = site("pl", "secret12")
ok(code == 429 and not inside and "Слишком много неверных попыток" in page, f"во время паузы не входит и верный пароль: {code}")
ok("Неверный логин или пароль" not in page, "во время паузы пароль не проверяется: о нём ни слова")
T[0] += 20
code, page, inside = site("pl", "secret12")
ok(code == 429 and "через 10 с." in page, f"попытка во время паузы её не продлила: через 20 с осталось 10 — {code}")
T[0] += 11
code, page, inside = site("pl", "secret12")
ok(code == 302 and inside, "пауза прошла — верный пароль входит")

# --- пауза растёт ---
fresh()
for n in range(5):
    site("pl", f"не-тот-{n}")
want = [60, 120, 240, 480, 900, 900]
for step, sec in enumerate(want):
    T[0] += 901
    code, page, inside = site("pl", "снова-не-тот")
    shown = f"{sec} с." if sec < 90 else f"{sec // 60} мин."
    ok(code == 429 and f"через {shown}" in page, f"ошибка {6 + step}: пауза {shown} — {re.search(r'Попробуйте снова через [^<]+', page).group(0) if 'Попробуйте' in page else code}")
T[0] += G.FORGET + 1
code, page, inside = site("pl", "и-опять-не-тот")
ok(code == 200 and "Неверный логин или пароль." in page, "час без ошибок — счёт забыт")

# --- пауза — только этому логину с этого адреса ---
fresh()
for n in range(5):
    site("pl", f"не-тот-{n}")
ok(site("pl", "secret12")[0] == 429, "логин pl на паузе")
ok(site("PL ", "secret12")[0] == 429, "тот же логин другими буквами — та же пауза")
ok(site("pl2", "secret12")[0] == 302, "сосед за тем же столом входит как обычно")
ok(site("pl", "secret12", addr="203.0.113.9")[0] == 302, "хозяин аккаунта с другого адреса входит: чужие ошибки его не запирают")

# --- адрес: за Caddy настоящий адрес — последний в X-Forwarded-For; чужому заголовку веры нет ---
with A.app.test_request_context("/", environ_base={"REMOTE_ADDR": "127.0.0.1"}, headers={"X-Forwarded-For": "10.9.9.9, 203.0.113.9"}):
    ok(A.client_addr() == "203.0.113.9", "за Caddy берётся последний адрес из X-Forwarded-For")
with A.app.test_request_context("/", environ_base={"REMOTE_ADDR": "198.51.100.7"}, headers={"X-Forwarded-For": "203.0.113.9"}):
    ok(A.client_addr() == "198.51.100.7", "заголовок от постороннего соседа не учитывается")
with A.app.test_request_context("/", environ_base={"REMOTE_ADDR": "192.168.1.20"}):
    ok(A.client_addr() == "192.168.1.20", "без Caddy — адрес соединения")
fresh()
for n in range(5):
    site("pl", f"не-тот-{n}", addr=f"203.0.113.{n}", peer="198.51.100.7")
ok(site("pl", "secret12", addr="203.0.113.77", peer="198.51.100.7")[0] == 429, "подставной заголовок паузу не обходит")

# --- перебор по разным логинам с одного адреса ---
fresh()
for n in range(G.FREE_ADDR - 1):
    code, page, inside = site(f"нет-такого-{n}", "пароль")
    ok(code == 200, f"логин {n + 1}: обычный отказ") if n in (0, G.FREE_ADDR - 2) else None
code, page, inside = site("нет-такого-ещё", "пароль")
ok(code == 429, f"двадцатая ошибка с одного адреса — пауза адресу: {code}")
ok(site("pl", "secret12")[0] == 429, "во время паузы адреса не входит никто с этого адреса")
ok(site("pl", "secret12", addr="203.0.113.9")[0] == 302, "с другого адреса вход открыт")
T[0] += 31
ok(site("pl", "secret12")[0] == 302, "пауза адреса прошла")

# --- приложение игрока: тот же счёт, что у сайта ---
fresh()
for n in range(1, 5):
    code, body, _ = native("pl", f"не-тот-{n}")
    ok(code == 401, f"приложение, ошибка {n}: 401") if n in (1, 4) else None
code, body, retry = native("pl", "не-тот-5")
ok(code == 429 and body["retry_after"] == 30 and retry == "30" and "Слишком много неверных попыток" in body["error"], f"приложение: пятая ошибка — пауза: {code} {body}")
ok(native("pl", "secret12")[0] == 429, "приложение: во время паузы не входит и верный пароль")
ok(site("pl", "secret12")[0] == 429, "счёт общий: на сайте этот логин тоже на паузе")
T[0] += 31
code, body, _ = native("pl", "secret12")
ok(code == 200 and body["username"], f"приложение: после паузы входит — {code}")

# пароль Мастера через приложение не подобрать: раньше 403 «для аккаунта игрока» выдавал верный пароль без счёта попыток
fresh()
for n in range(5):
    native("gm", f"не-тот-{n}")
code, body, _ = native("gm", "secret12")
ok(code == 429, f"пароль Мастера через приложение: после пяти ошибок — пауза, а не «для аккаунта игрока»: {code}")
T[0] += 31
ok(native("gm", "secret12")[0] == 403, "после паузы ответ прежний: приложение — для игрока")

# --- код приглашения ---
fresh()
A.INVITE_CODE = "тайный-код"


def join(name, code):
    c = A.app.test_client()
    t = tok(c.get("/register").get_data(as_text=True))
    r = c.post("/register", data={"csrf_token": t, "username": name, "login": name, "password": "secret12", "password2": "secret12", "invite": code})
    return r.status_code, r.get_data(as_text=True)


for n in range(1, 5):
    code, page = join(f"Гость{n}", f"мимо-{n}")
    ok(code == 200 and "Неверный код приглашения." in page, f"код приглашения, ошибка {n}: обычный отказ") if n in (1, 4) else None
code, page = join("Гость5", "мимо-5")
ok("Слишком много неверных попыток. Попробуйте снова через 30 с." in page, "пятый неверный код подряд — пауза")
code, page = join("Гость6", "тайный-код")
ok(code == 200 and "Слишком много неверных попыток" in page and not q("SELECT 1 FROM users WHERE username = 'Гость6'"), "во время паузы не проходит и верный код")
ok(site("pl", "secret12")[0] == 302, "пауза кода приглашения входу по паролю не мешает")
T[0] += 31
code, page = join("Гость7", "тайный-код")
ok(code == 302 and q("SELECT 1 FROM users WHERE username = 'Гость7'"), f"после паузы верный код принят: {code}")
A.INVITE_CODE = ""

# --- память не растёт без конца ---
fresh()
for n in range(G.KEEP + 500):
    G.fail([("login", f"кто-то-{n}", f"203.0.{n // 250}.{n % 250}")])
    T[0] += 0.01
ok(len(G._fails) <= G.KEEP, f"записей в памяти не больше {G.KEEP}: {len(G._fails)}")
fresh()
for n in range(5):
    site("pl", f"не-тот-{n}")
for n in range(G.KEEP + 500):
    G.fail([("login", f"кто-то-{n}", f"203.0.{n // 250}.{n % 250}")])
ok(site("pl", "secret12")[0] == 429, "поток чужих ошибок не вытесняет идущую паузу")
print("ALL OK")
