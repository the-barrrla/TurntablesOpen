"""Общее для проверок планов (static/plan): построить план настоящим кодом браузера через node и отправить его на сайт."""
import gzip
import io
import json
import os
import subprocess

from PIL import Image

from vtt_util import FETCH

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = r"""
global.window = global; const fs = require('fs'), path = require('path'), R = process.argv[1];
for (const n of ['../townmap/town', '../townmap/gen', 'plan', 'gen', 'things', 'draw', 'land', 'wild', 'house', 'ship', 'castle', 'sewer']) { const p = path.join(R, n + '.js'); if (fs.existsSync(p)) (0, eval)(fs.readFileSync(p, 'utf8')); }
const plan = (0, eval)(fs.readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify({plan, fields: plan.floors.map(f => PLAN.field(f, plan))}));
"""


def make(expr):
    """Выражение вроде «PLAN.dungeon({seed: 3})» → (план, выгрузка этажей)."""
    r = subprocess.run(["node", "-e", JS, os.path.join(ROOT, "static", "plan")], input=expr.encode(), capture_output=True)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[:800]
    d = json.loads(r.stdout.decode("utf-8"))
    return d["plan"], d["fields"]


def town(expr):
    """Город из настоящего генератора: «TOWN.make({size: 'town', seed: 3})» → данные города."""
    js = JS.split("const plan =")[0] + "process.stdout.write(JSON.stringify((0, eval)(fs.readFileSync(0, 'utf8'))));"
    r = subprocess.run(["node", "-e", js, os.path.join(ROOT, "static", "plan")], input=expr.encode(), capture_output=True)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[:800]
    return json.loads(r.stdout.decode("utf-8"))


def pic(f, k=20, color=(70, 66, 60)):
    buf = io.BytesIO()
    Image.new("RGB", (f["W"] * k, f["H"] * k), color).save(buf, "WEBP", quality=40)
    buf.seek(0)
    return buf


def send(c, url, plan, fields, k=20, pics=None, **f):
    data = {"csrf_token": c.t, "fields": json.dumps(fields), "plan": (io.BytesIO(gzip.compress(json.dumps(plan, ensure_ascii=False).encode())), "p.plan"), **f}
    for n, q in enumerate(fields):
        if pics is None or n in pics:
            data[f"pic{n}"] = (pic(q, k), f"{n}.webp")
    return c.post(url, data=data, headers=FETCH, content_type="multipart/form-data")
