"""3D-галерея: загрузка .glb Мастером, видимость игрокам, привязка к НПС / существу / статье, замена и удаление."""
import io
import json
import math
import os
import struct
import sys

from common import *
import seed  # noqa: F401


def d20_glb():
    """Настоящий glTF Binary: икосаэдр (d20) с плоскими гранями и золотым материалом."""
    t = (1 + 5 ** .5) / 2
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
         (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    pos, nor = [], []
    for a, b, c in f:
        A, B, C = (v[i] for i in (a, b, c))
        u = [B[k] - A[k] for k in range(3)]
        w = [C[k] - A[k] for k in range(3)]
        n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
        ln = math.sqrt(sum(x * x for x in n))
        for P in (A, B, C):
            pos += [x * .5 for x in P]
            nor += [x / ln for x in n]
    bp, bn = struct.pack(f"<{len(pos)}f", *pos), struct.pack(f"<{len(nor)}f", *nor)
    binary = bp + bn
    count = len(pos) // 3
    gl = {"asset": {"version": "2.0", "generator": "turntables-test"}, "scene": 0, "scenes": [{"nodes": [0]}],
          "nodes": [{"mesh": 0, "name": "d20"}],
          "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "material": 0}]}],
          "materials": [{"name": "gold", "pbrMetallicRoughness": {"baseColorFactor": [1, .78, .34, 1], "metallicFactor": 1, "roughnessFactor": .28}}],
          "buffers": [{"byteLength": len(binary)}],
          "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(bp)}, {"buffer": 0, "byteOffset": len(bp), "byteLength": len(bn)}],
          "accessors": [{"bufferView": 0, "componentType": 5126, "count": count, "type": "VEC3",
                         "min": [min(pos[i::3]) for i in range(3)], "max": [max(pos[i::3]) for i in range(3)]},
                        {"bufferView": 1, "componentType": 5126, "count": count, "type": "VEC3"}]}
    js = json.dumps(gl).encode()
    js += b" " * (-len(js) % 4)
    binary += b"\0" * (-len(binary) % 4)
    body = struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(binary), b"BIN\0") + binary
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body


if len(sys.argv) > 1:                      # python tests/test_models3d.py путь.glb — сохранить пример модели
    with open(sys.argv[1], "wb") as out:
        out.write(d20_glb())
    sys.exit(0)

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
GLB = d20_glb()


def up(c, data, url="/models/new", blob=GLB, name="d20.glb"):
    d = dict(data, csrf_token=c.t)
    if blob is not None:
        d["file"] = (io.BytesIO(blob), name)
    return c.post(url, data=d, content_type="multipart/form-data")


# пустая галерея
ok("Пока на полках пусто" in pl.get("/models").get_data(as_text=True), "пустая галерея — подсказка")
ok("Файл → Экспорт → glTF 2.0" in gm.get("/models").get_data(as_text=True), "Мастеру — как выгрузить из Blender")
ok(pl.get("/models/new").status_code == 403, "игрок модели не загружает")

# не тот файл
r = up(gm, {"title": "Подделка"}, blob=b"PK\x03\x04 not a model", name="fake.glb")
ok(r.status_code == 200 and "Нужен файл .glb" in r.get_data(as_text=True) and not q("SELECT * FROM models3d"), "не glTF — отказ")
r = up(gm, {"title": "Без файла"}, blob=None)
ok("Выберите файл модели" in r.get_data(as_text=True), "новая модель без файла — отказ")

# привязка к НПС
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
nid = x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, created_at, updated_at) VALUES (?, 'Барон Грей', '{}', '[\"name\"]', 1, ?, ?)",
        (cid, "2026-11-10 10:00:00", "2026-11-10 10:00:00"))
r = up(gm, {"title": "Кубик судьбы", "description": "Падает **всегда** на 20. %%Проклят.%%", "visible": "1", "stage": "ember",
            "spin": "12", "link": f"npc:{nid}"})
ok(r.status_code == 302, "модель загружена")
m = q("SELECT * FROM models3d")[0]
ok(m["link_kind"] == "npc" and m["link_ref"] == str(nid) and m["stage"] == "ember" and m["size"] == len(GLB), "сохранены привязка, сцена и размер")
ok(os.path.isfile(os.path.join(A.DATA_DIR, "models", m["file"])), "файл лежит в data/models")

g = pl.get("/models").get_data(as_text=True)
ok("Кубик судьбы" in g and "НПС · Барон Грей" in g and "model-viewer.min.js" in g, "игрок видит модель и привязку в галерее")
v = pl.get(f"/models/{m['id']}").get_data(as_text=True)
ok("<strong>всегда</strong>" in v and "Проклят" not in v, "описание — разметкой вики, тайное скрыто от игрока")
ok("Проклят" in gm.get(f"/models/{m['id']}").get_data(as_text=True), "Мастер видит тайное")
ok('auto-rotate rotation-per-second="12deg"' in v and "camera-controls" in v, "витрина вращается и крутится мышкой")
fr = pl.get(f"/models/{m['id']}/file")
ok(fr.status_code == 200 and fr.data == GLB and fr.mimetype == "model/gltf-binary", "файл модели отдаётся игроку")
fr.close()
ok("Кубик судьбы" in pl.get(f"/npc/{nid}").get_data(as_text=True), "модель — на странице НПС")

# скрыть от игроков
r = up(gm, {"title": "Кубик судьбы", "stage": "void", "spin": "0", "link": f"npc:{nid}"}, url=f"/models/{m['id']}/edit", blob=None)
ok(r.status_code == 302 and q("SELECT visible, spin FROM models3d")[0] == {"visible": 0, "spin": 0}, "скрыта и не вращается")
ok("Кубик судьбы" not in pl.get("/models").get_data(as_text=True), "скрытую игрок не видит в галерее")
ok(pl.get(f"/models/{m['id']}").status_code == 404 and pl.get(f"/models/{m['id']}/file").status_code == 404, "и не открывает")
ok("Кубик судьбы" not in pl.get(f"/npc/{nid}").get_data(as_text=True), "и на странице НПС её нет")
ok("скрыта от игроков" in gm.get("/models").get_data(as_text=True), "Мастер видит пометку")

# замена файла: старый удаляется, адрес меняется
old = m["file"]
r = up(gm, {"title": "Кубик судьбы", "visible": "1", "stage": "void", "spin": "24", "link": ""}, url=f"/models/{m['id']}/edit")
m2 = q("SELECT * FROM models3d")[0]
ok(m2["file"] != old and not os.path.isfile(os.path.join(A.DATA_DIR, "models", old)), "файл заменён, старый удалён")
ok(m2["link_kind"] == "" and "Кубик судьбы" not in gm.get(f"/npc/{nid}").get_data(as_text=True), "привязка снята")

# привязка к существу бестиария и к статье
ref = "srd:" + A.bestiary.SRD[0]["id"]
up(gm, {"title": "Миниатюра", "visible": "1", "stage": "night", "spin": "6", "link": f"monster:{ref}"})
ok("Миниатюра" in gm.get(f"/bestiary/m/{ref}").get_data(as_text=True), "модель — на странице существа")
gm.post("/edit/Посох", data={"csrf_token": gm.t, "title": "Посох", "category": "", "content": "Древний посох."})
aid = q("SELECT id FROM articles WHERE title='Посох'")[0]["id"]
up(gm, {"title": "Посох архимага", "visible": "1", "stage": "frost", "spin": "12", "link": f"article:{aid}"})
ok("Посох архимага" in pl.get("/wiki/Посох").get_data(as_text=True), "модель — в статье вики")
ok("Привязать 3D-модель" in gm.get(f"/npc/{nid}").get_data(as_text=True), "Мастеру — ссылка привязать модель")
ok("Привязать 3D-модель" not in pl.get("/wiki/Посох").get_data(as_text=True), "игроку — нет")
form = gm.get(f"/models/new?link=npc:{nid}&title=Барон").get_data(as_text=True)
ok(f'value="npc:{nid}" selected' in form and 'value="Барон"' in form, "из страницы НПС форма приходит с привязкой")

# удаление
mid = q("SELECT id, file FROM models3d WHERE title='Посох архимага'")[0]
r = gm.post(f"/models/{mid['id']}/delete", data={"csrf_token": gm.t})
ok(r.status_code == 302 and not q("SELECT 1 FROM models3d WHERE id=?", (mid["id"],))
   and not os.path.isfile(os.path.join(A.DATA_DIR, "models", mid["file"])), "модель и файл удалены")
ok(pl.post(f"/models/{m['id']}/delete", data={"csrf_token": pl.t}).status_code == 403, "игрок не удаляет")

# витрина: навигация между моделями
v = gm.get(f"/models/{m['id']}").get_data(as_text=True)
ok("m3-next" in v and "из 2" in v, "стрелки между моделями")
print("ALL OK")
