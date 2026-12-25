"""Общее для проверок нарисованных карт: собрать файл мира, отправить его, отдать готовую картинку."""
import gzip
import io
import json

from PIL import Image

from vtt_util import FETCH
from turntables import world_data as WD


def world(title="Земля", land=lambda i, j: 60 < i < 340 and 40 < j < 210, **head):
    """Файл мира, как его собирает static/worldmap/world.js."""
    import numpy as np
    h = np.full((WD.GH, WD.GW), -.4, "f8")
    for j in range(0, WD.GH):
        for i in range(0, WD.GW):
            if land(i, j):
                h[j, i] = .1
    layers = (h * WD.HK).astype("<i2").tobytes() + bytes(WD.N * 4)
    d = {"v": 1, "gw": WD.GW, "gh": WD.GH, "title": title, "sea": 0, "miles": 640, "seed": 5, "look": {}, "places": [], "roads": [], "rivers": []}
    return WD.join({**d, **head}, layers)


def send(c, url, raw=None, **f):
    return c.post(url, data={"csrf_token": c.t, "world": (io.BytesIO(gzip.compress(raw or world())), "w.tmap"), **{k: v if isinstance(v, str) else json.dumps(v) for k, v in f.items()}},
                  content_type="multipart/form-data", headers=FETCH)


def pic(c, url, sig, season="", color=(20, 80, 120), size=(320, 200)):
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "WEBP")
    b.seek(0)
    return c.post(url, data={"csrf_token": c.t, "sig": sig, "season": season, "file": (b, "map")}, content_type="multipart/form-data", headers=FETCH)


def head(c, url):
    r = c.get(url)
    return WD.split(gzip.decompress(r.data))[0], r
