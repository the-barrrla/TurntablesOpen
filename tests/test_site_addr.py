"""Адрес сайта для телевизора и телефонов: если Мастер открыл сайт на этом же компьютере (127.0.0.1, localhost), код для ТВ,
приглашение с QR и подсказка пульта дают адрес компьютера в домашней сети, а не 127.0.0.1 (на ТВ он ведёт в сам ТВ)."""
import os

from common import *  # noqa: F401,F403
from turntables import site_addr as S

os.environ.pop("DND_HOST", None)

# ---------- сам выбор адреса ----------
ok(S.is_local("127.0.0.1") and S.is_local("localhost") and S.is_local("[::1]") and S.is_local("127.0.1.1") and S.is_local("0.0.0.0")
   and not S.is_local("192.168.1.5") and not S.is_local("table.example.ru"), "адреса «этот компьютер»: 127.x, localhost, ::1")
ok(S.listens_local_only("127.0.0.1") and S.listens_local_only("localhost") and not S.listens_local_only("0.0.0.0") and not S.listens_local_only(""),
   "сайт только для этого компьютера — DND_HOST=127.0.0.1; 0.0.0.0 — вся сеть")
S.candidates, real = (lambda: ["172.24.80.1", "10.8.0.2", "192.168.1.23", "127.0.0.1"]), S.candidates
S._cache["at"] = -S.TTL
ok(S.lan_ip() == "192.168.1.23", "из адресов компьютера берётся домашний Wi-Fi, а не VPN (10.x) и не виртуальная сеть (172.x)")
S.candidates = lambda: ["10.0.0.7", "172.20.0.1"]
S._cache["at"] = -S.TTL
ok(S.lan_ip() == "10.0.0.7", "нет 192.168.x — берётся 10.x")
S.candidates = lambda: ["127.0.0.1", "100.101.1.2"]
S._cache["at"] = -S.TTL
ok(S.lan_ip() is None and S.share_url("http://127.0.0.1:5000/") == "http://127.0.0.1:5000", "сети нет — адрес остаётся как есть")
S.candidates = lambda: ["192.168.1.23"]
S._cache["at"] = -S.TTL
ok(S.share_url("http://127.0.0.1:5000/") == "http://192.168.1.23:5000" and S.share_url("https://localhost:5000/") == "https://192.168.1.23:5000"
   and S.share_url("http://localhost/") == "http://192.168.1.23", "127.0.0.1 и localhost → адрес в сети с тем же портом и схемой")
ok(S.share_url("https://table.example.ru/") == "https://table.example.ru" and S.share_url("http://192.168.1.5:5000/") == "http://192.168.1.5:5000",
   "домен и адрес в сети не меняются")
ok(S.share_url("http://127.0.0.1:8080/", listen="127.0.0.1") == "http://127.0.0.1:8080", "сайт слушает только этот компьютер — адрес не подменяется")
r = real()
ok(isinstance(r, list) and all(isinstance(a, str) for a in r), "настоящие адреса компьютера читаются без ошибок: " + ", ".join(r))

# ---------- на сайте (тестовый клиент заходит как localhost) ----------
gm = client("gm", admin=True)
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tv", "password": "secret12", "role": "spectator"})
tvid = q("SELECT id FROM users WHERE username = 'tv'")[0]["id"]
r = gm.post("/admin", data={"csrf_token": gm.t, "action": "tv_code", "uid": tvid}, follow_redirects=True)
code = q("SELECT code FROM tv_keys WHERE user_id = ?", (tvid,))[0]["code"]
ok(f"http://192.168.1.23/tv/k/{code}" in r.text and "localhost/tv/k" not in r.text, "код для ТВ: адрес компьютера в сети, а не localhost")
r = gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "step": "invite", "username": "Саша", "login": "sova", "password": "secret12", "role": "player"})
ok("<dd>http://192.168.1.23</dd>" in r.text and 'data-url="http://192.168.1.23/login?u=sova"' in r.text, "приглашение с QR: сайт и ссылка входа — по адресу в сети")
ok("<code>http://192.168.1.23/tv/k</code>" in gm.get("/tv/remote").text, "пульт ТВ: «введите код на странице …» — адрес в сети")
os.environ["DND_HOST"] = "127.0.0.1"
r = gm.post("/admin", data={"csrf_token": gm.t, "action": "tv_code", "uid": tvid}, follow_redirects=True)
ok("http://localhost/tv/k/" in r.text, "сайт только для этого компьютера — адрес как в браузере Мастера")
os.environ.pop("DND_HOST")
print("ALL OK")
