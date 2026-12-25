"""Для проверок скрытых названий: маленький город и его отправка, без своего сервера (town_util поднимает порт при импорте)."""
import gzip
import io
import json

FETCH = {"X-Requested-With": "fetch"}


def box(x, y, w=20, h=14):
    return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]


def town():
    return {"v": 1, "W": 800, "H": 500, "size": "village", "seed": 7, "o": {"folk": "dwarf"}, "ground": [], "wards": [], "walls": [], "fields": [], "trees": [], "props": [], "names": [],
            "blocks": [{"p": [[90, 90], [300, 90], [300, 300], [90, 300]], "k": "poor"}], "water": [{"k": "river", "p": [[0, 400], [800, 420]], "w": 30}],
            "roads": [{"k": "main", "p": [[0, 200], [800, 210]], "w": 13}],
            "b": [{"i": 1, "p": box(100, 100), "k": "house"}, {"i": 2, "p": box(200, 100), "k": "tavern"}, {"i": 3, "p": box(300, 100), "k": "house"}]}


def send(c, url, t, **f):
    data = {"csrf_token": c.t, **{k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for k, v in f.items()}}
    raw = gzip.compress(json.dumps(t, ensure_ascii=False).encode())
    return c.post(url, data={**data, "town": (io.BytesIO(raw), "t.town")}, headers=FETCH, content_type="multipart/form-data")
