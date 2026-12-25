"""Общее для проверок города: маленький город руками, отправка и чтение; для браузера — сайт на своём порту, вкладки, город из генератора."""
import gzip
import io
import json
import logging
import threading

from werkzeug.serving import make_server

from vtt_util import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, cid = f"http://127.0.0.1:{srv.server_port}", seed.cid
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
errors = []


def box(x, y, w=20, h=14):
    return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]


def town(**more):
    t = {"v": 1, "W": 800, "H": 500, "size": "village", "seed": 7, "o": {"folk": "dwarf"}, "ground": [], "blocks": [{"p": [[90, 90], [300, 90], [300, 300], [90, 300]], "k": "poor"}], "wards": [],
         "water": [{"k": "river", "p": [[0, 400], [800, 420]], "w": 30}], "roads": [{"k": "main", "p": [[0, 200], [800, 210]], "w": 13}], "walls": [],
         "b": [{"i": 1, "p": box(100, 100), "k": "house"}, {"i": 2, "p": box(200, 100), "k": "tavern"}, {"i": 3, "p": box(300, 100), "k": "house"}], "fields": [], "trees": [], "props": [], "names": []}
    t.update(more)
    return t


def send(c, url, t, **f):
    data = {"csrf_token": c.t, **{k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for k, v in f.items()}}
    raw = t if isinstance(t, bytes) else gzip.compress(json.dumps(t, ensure_ascii=False).encode())
    return c.post(url, data={**data, "town": (io.BytesIO(raw), "t.town")}, headers=FETCH, content_type="multipart/form-data")


def read(c, mid):
    r = c.get(f"/map/{mid}/town.json")
    return json.loads(gzip.decompress(r.data)), r


def do(c, url, **f):
    return c.post(url, data={"csrf_token": c.t, **f}, headers=FETCH)


def tab(b, user, w, h, touch=False, reduced=True, scale=1):
    p = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce" if reduced else "no-preference", device_scale_factor=scale, has_touch=touch).new_page()
    p.set_default_timeout(20000)
    p.on("pageerror", lambda e: errors.append(f"{user}: {e} {(e.stack or '')[:300]}"))
    p.goto(BASE + "/login")
    p.fill("input[name=username]", user)
    p.fill("input[name=password]", "secret12")
    p.press("input[name=password]", "Enter")
    p.wait_for_load_state("networkidle")
    return p


def build(p, title="Белоград", size="town", seed_=77, style="color", people=True, publish=True, **o):
    """Построить город генератором сайта и сохранить его. Возвращает номер карты."""
    p.goto(BASE + f"/campaign/{cid}/calendar")
    for n in ("town.js", "gen.js"):
        p.add_script_tag(url=BASE + "/static/townmap/" + n)
    w = p.evaluate("o => TOWN.make(o)", {"size": size, "seed": seed_, "water": "river", "wall": 1, **o})
    kinds = p.evaluate("TOWN.KINDS")
    places, k = [], 0
    if people:
        items = [b for b in w["b"] if b["k"] not in ("house", "barn", "ruin", "store")][:60] + [b for b in w["b"] if b["k"] == "house"][:25]
        got = gm.post(f"/campaign/{cid}/town/folk", data={"csrf_token": gm.t, "items": json.dumps([{"k": b["k"], "d": b.get("g") or ""} for b in items])}, headers=FETCH).get_json()["houses"]
        for b, g in zip(items, got):
            k -= 1
            x, y = (sum(q[i] for q in b["p"]) / len(b["p"]) for i in (0, 1))
            home = b["k"] == "house"
            places.append({"id": k, "x": x / w["W"], "y": y / w["H"], "title": kinds["house"][0] if home else g["title"], "kind": "poi", "hidden": int(home), "spot": b["i"], "house": b["k"],
                           "people": [{"id": -1, "name": q["name"], "who": q["who"], "hidden": 1} for q in g["people"]]})
    r = gm.post(f"/campaign/{cid}/town", data={"csrf_token": gm.t, "title": title, "style": style, "places": json.dumps(places), "town": (io.BytesIO(gzip.compress(json.dumps(w).encode())), "t.town")},
                headers=FETCH, content_type="multipart/form-data").get_json()
    if publish:
        gm.post(f"/map/{r['mid']}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
    return r["mid"]


def city(p, mid):
    """Открыть город на экране «Карта» и дождаться, когда браузер Мастера нарисует картинку."""
    p.goto(BASE + f"/campaign/{cid}/map?m={mid}")
    p.wait_for_function("window.CampMap && window.CMLife && CampMap.data().town && !CampMap.data().town.stale && CMTown.town()", timeout=30000)


def spot(p, js):
    """Дом (выражение от w) → точка экрана, куда нажать."""
    return p.evaluate("async js => { const w = await CMTown.town(), b = (0, eval)('w => ' + js)(w), r = CampMap.world.getBoundingClientRect(), m = TOWN.center(b.p); return [r.left + m[0] / w.W * r.width, r.top + m[1] / w.H * r.height]; }", js)
