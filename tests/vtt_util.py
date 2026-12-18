"""Общее для проверок поля (test_vtt_*.py): картинка, создание поля, запросы «как из браузера», вход телевизора."""
import io
import json

from PIL import Image

from common import *

FETCH = {"X-Requested-With": "fetch"}


def png(w=700, h=490, color=(60, 80, 60)):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, "PNG")
    buf.seek(0)
    return buf


def P(c, url, **data):
    """POST с CSRF и заголовком fetch; возвращает ответ."""
    return c.post(url, data=dict(data, csrf_token=c.t), headers=FETCH)


def J(c, url, **data):
    return P(c, url, **data).get_json()


def new_field(gm, cid, title="Склеп", w=700, h=490, name="m.png", publish=False, fog=False):
    """Поле из картинки. Новое поле начинается под ручным туманом; для проверок без тумана (fog=False) он выключается."""
    r = gm.post(f"/campaign/{cid}/fields", data={"csrf_token": gm.t, "title": title, "file": (png(w, h), name)},
                content_type="multipart/form-data", headers=FETCH)
    j = r.get_json()
    assert r.status_code == 200 and j["ok"], r.get_data(as_text=True)[:300]
    if not fog:
        assert J(gm, f"/map/{j['id']}/fog", action="mode", mode="none")["ok"]
    if publish:
        P(gm, f"/map/{j['id']}/edit", action="publish", on="1")
    return j["id"]


def add(gm, mid, items, x=175, y=175, **kw):
    """Ставит фишки; возвращает их номера."""
    j = J(gm, f"/map/{mid}/token", action="add", items=json.dumps(items), x=str(x), y=str(y), **kw)
    assert j["ok"], j
    return j["ids"]


def state(c, mid, **args):
    return c.get(f"/map/{mid}/state", query_string=args)


def tokens(c, mid, **args):
    return {t["id"]: t for t in state(c, mid, **args).get_json()["tokens"]}


def tv_client(gm, name="tvfield"):
    gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": name, "password": "secret12", "role": "spectator"})
    tv = A.app.test_client()
    tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": name, "password": "secret12"})
    tv.t = tok(tv.get("/tv").get_data(as_text=True))
    return tv


def text_of(resp):
    """Ответ JSON текстом с русскими буквами (в самом ответе они записаны кодами) — чтобы искать утечки по словам."""
    return json.dumps(resp.get_json(), ensure_ascii=False)


def poll(s):
    """Параметры следующего опроса по прошлому ответу: ревизии поля, кампании, указок, вида ТВ, фигур и линеек."""
    return dict(since=s["rev"], lv=s["lv"], pg=s["pg"], ts=s["tv"]["seq"], sr=s["sr"], rl=s["rl"], fg=s["fg"])
