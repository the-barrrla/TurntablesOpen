"""Адрес возврата (next, back) — только путь этого сайта. «/<таб>/чужой.сайт» после входа уводил на чужой сайт:
табуляция пропадает при сборке заголовка Location, остаётся «//чужой.сайт»."""
from common import *
import seed  # noqa: F401
from turntables import rulings

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = seed.cid


def login_to(raw):
    """Вход с ?next=raw (как в адресе, уже закодировано) → куда ведёт ответ."""
    c = A.app.test_client()
    t = tok(c.get("/login").get_data(as_text=True))
    r = c.post("/login?next=" + raw, data={"csrf_token": t, "username": "pl", "password": "secret12"})
    return r.status_code, r.headers.get("Location")


for raw, want in (("/wiki", "/wiki"), (f"/campaign/{cid}/party%3Fchar%3D1%23loot", f"/campaign/{cid}/party?char=1#loot")):
    code, loc = login_to(raw)
    ok(code == 302 and loc == want, f"свой адрес после входа остаётся: {raw} → {loc}")
for raw in ("/%09/evil.example/x", "/%09%09/evil.example", "/%0A/evil.example", "/%0D/evil.example", "/%0D%0A/evil.example", "/%5Cevil.example",
            "/%5C%5Cevil.example", "/%09%5Cevil.example", "/%00/evil.example", "//evil.example", "https://evil.example/x", "evil.example", "/%7F/evil.example"):
    code, loc = login_to(raw)
    ok(code == 302 and loc == "/", f"чужой или испорченный адрес после входа — на главную: {raw} → {code} {loc}")

# сама проверка
for good in ("/", "/wiki", "/campaign/3/party?char=7#loot", "/ref/magic/кольцо защиты", "/a b"):
    ok(A.own_path(good), f"свой путь: {good!r}")
for bad in ("", None, "wiki", "//evil.example", "/\t/evil.example", "/\n/evil.example", "/\r/evil.example", "/\\evil.example", "/\\\\evil.example", "/\x00/x",
            "/\x7f/x", "https://evil.example", "javascript:alert(1)", 5):
    ok(not A.own_path(bad), f"не свой путь: {bad!r}")

# те же правила у «На решение» и у остальных форм с полем next
with A.app.test_request_context("/", method="POST", data={"next": "/\t/evil.example"}):
    ok(rulings.safe_next("/запас") == "/запас", "«На решение»: адрес с табуляцией — запасной")
with A.app.test_request_context("/", method="POST", data={"next": "/campaign/1/party"}):
    ok(rulings.safe_next("/запас") == "/campaign/1/party", "«На решение»: свой адрес остаётся")
for url, field in ((f"/campaign/{cid}/calendar/event", "next"), (f"/campaign/{cid}/time", "next"), ("/wiki/publish", "back")):
    r = gm.post(url, data={"csrf_token": gm.t, field: "/\t/evil.example", "action": "none"})
    loc = r.headers.get("Location") or ""
    ok(r.status_code == 302 and not loc.startswith("//") and "evil" not in loc, f"{url}: поле {field} с табуляцией не уводит на чужой сайт — {r.status_code} {loc}")
    r = gm.post(url, data={"csrf_token": gm.t, field: "/wiki?x=1", "action": "none"})
    ok(r.headers.get("Location") == "/wiki?x=1", f"{url}: свой адрес в поле {field} остаётся — {r.headers.get('Location')}")
print("ALL OK")
