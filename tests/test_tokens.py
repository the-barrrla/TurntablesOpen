"""Токенатор: свой кадр фишки героя и НПС для поля."""
import io
import json
import os
from common import *
import seed  # noqa: F401
from PIL import Image
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]
F = {"X-Requested-With": "fetch"}


def png(w=400, h=600):
    im = Image.new("RGB", (w, h), (200, 30, 30))     # нижняя половина — синяя: по ней видно, какой кадр вырезан
    im.paste((30, 30, 200), (0, h // 2, w, h))
    b = io.BytesIO(); im.save(b, "PNG"); b.seek(0)
    return b


def token(c, kind, rid, **form):
    return c.post(f"/token/{kind}/{rid}", data=dict(csrf_token=c.t, **form), headers=F)


# ---------- без портрета фишки нет ----------
r = token(pl, "pc", torin, crop_x="0", crop_y="0", crop_s="1")
ok(r.status_code == 400 and "портрет" in r.get_json()["error"], "без портрета — просьба загрузить портрет")

# ---------- портрет: фишка по нему, пока своей нет ----------
pl.post(f"/character/{torin}/portrait", data={"csrf_token": pl.t, "portrait": (png(), "p.png")}, content_type="multipart/form-data")
portrait = q("SELECT portrait FROM characters WHERE id = ?", (torin,))[0]["portrait"]
ok(portrait.endswith(".webp"), "портрет загружен")
with A.app.test_request_context():
    ok(A.token_url("pc", torin, portrait) == f"/portraits/{portrait}", "своей фишки нет — на поле кадр портрета")
V = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("data-token-edit" not in V and "token-edit.js" not in V, "на листе героя кнопки фишки нет — фишка правится только на поле (Мастер, 20.12)")

# ---------- свой кадр: нижняя (синяя) половина ----------
ok(token(pl2, "pc", torin, crop_x="0", crop_y=".5", crop_s=".9").status_code == 403, "чужой игрок фишку не правит")
for bad in ({"crop_x": "a"}, {"crop_x": "0", "crop_y": "0", "crop_s": "0"}, {"crop_x": "0", "crop_y": "0", "crop_s": "2"}):
    ok(token(pl, "pc", torin, **bad).status_code == 400, f"плохой кадр отклонён: {bad}")
r = token(pl, "pc", torin, crop_x="0", crop_y=".55", crop_s=".95")
j = r.get_json()
ok(r.status_code == 200 and j["ok"] and j["own"] and ".tok" in j["img"], "фишка сохранена")
row = q("SELECT * FROM tokens WHERE kind = 'pc' AND ref_id = ?", (torin,))[0]
path = os.path.join(A.PORTRAIT_DIR, row["file"])
im = Image.open(path)
ok(im.size == (256, 256) and im.convert("RGB").getpixel((128, 128))[2] > 150, "картинка фишки 256 × 256 из нижней (синей) части")
ok(q("SELECT portrait_crop FROM characters WHERE id = ?", (torin,))[0]["portrait_crop"] != row["crop"], "кадр портрета не изменился")
with A.app.test_request_context():
    ok(A.token_url("pc", torin, portrait).endswith(row["file"]), "на поле — своя фишка")
ok(pl.get(f"/portraits/{row['file']}").status_code == 200, "картинка фишки отдаётся")
for rr in (pl.get(f"/portraits/{row['file']}"),):
    rr.close()

# ---------- поле: фишка героя в данных VTT ----------
import vtt_util as VU
mid = VU.new_field(gm, cid, "Склеп", name="Склеп 10x7.png", publish=True)
VU.add(gm, mid, [["pc", torin]], x=175, y=175)
x("UPDATE campaigns SET live_version = live_version + 1 WHERE id = ?", (cid,))
def tok_of(c, key):
    st = c.get(f"/map/{mid}/state").get_json()
    return next((t for t in st["tokens"] if t.get("key") == key), None), st
for c in (gm, pl):
    t, st = tok_of(c, f"pc:{torin}")
    ok(row["file"] in json.dumps(st, ensure_ascii=False), "в состоянии поля — картинка фишки" + (" (Мастер)" if c is gm else " (игрок)"))
    ok(t and t.get("tok") and t["tok"]["url"] == f"/token/pc/{torin}" and t["tok"]["own"] and t["tok"]["src"].startswith("/portraits/"),
       "«Кадр фишки» на поле: " + ("Мастеру" if c is gm else "владельцу героя"))
t, _ = tok_of(pl2, f"pc:{torin}")
ok(t is not None and "tok" not in t, "чужому игроку на поле «Кадра фишки» нет")
ok("token-edit.js" in pl.get(f"/campaign/{cid}/map", query_string={"f": mid}).get_data(as_text=True), "окно кадра фишки подключено на поле")

# ---------- повторная правка: старая картинка убрана ----------
old = row["file"]
token(pl, "pc", torin, crop_x=".1", crop_y=".1", crop_s=".5")
new = q("SELECT file FROM tokens WHERE kind = 'pc' AND ref_id = ?", (torin,))[0]["file"]
ok(new != old and not os.path.exists(os.path.join(A.PORTRAIT_DIR, old)), "новая фишка — старая картинка удалена")
ok(token(gm, "pc", torin, crop_x="0", crop_y="0", crop_s="1").status_code == 200, "Мастер тоже правит фишку героя")

# ---------- «Как на портрете» ----------
r = token(pl, "pc", torin, action="reset")
ok(r.get_json()["own"] is False and not q("SELECT 1 FROM tokens WHERE kind = 'pc' AND ref_id = ?", (torin,)), "сброс — снова по портрету")

# ---------- новый портрет: прежняя фишка не подходит ----------
token(pl, "pc", torin, crop_x="0", crop_y="0", crop_s=".5")
pl.post(f"/character/{torin}/portrait", data={"csrf_token": pl.t, "portrait": (png(300, 300), "p2.png")}, content_type="multipart/form-data")
p2 = q("SELECT portrait FROM characters WHERE id = ?", (torin,))[0]["portrait"]
with A.app.test_request_context():
    ok(p2 != portrait and A.token_url("pc", torin, p2) == f"/portraits/{p2}", "после нового портрета — фишка по новому портрету")

# ---------- НПС: фишку правит Мастер ----------
x("INSERT INTO npcs (campaign_id, name, created_at, updated_at) VALUES (?, 'Трактирщик', '2026-12-20', '2026-12-20')", (cid,))
nid = q("SELECT id FROM npcs WHERE name = 'Трактирщик'")[0]["id"]
im = Image.new("RGB", (64, 64), (0, 200, 0)); name = f"npc{nid}-abcdef12.webp"
im.save(os.path.join(A.PORTRAIT_DIR, name), "WEBP")
x("UPDATE npcs SET portrait = ? WHERE id = ?", (name, nid))
ok(token(pl, "npc", nid, crop_x="0", crop_y="0", crop_s="1").status_code == 403, "игрок фишку НПС не правит")
r = token(gm, "npc", nid, crop_x="0", crop_y="0", crop_s="1")
ok(r.status_code == 200 and r.get_json()["own"], "Мастер сделал фишку НПС")
ok("data-token-edit" not in gm.get(f"/npc/{nid}/edit").get_data(as_text=True), "в правке НПС кнопки фишки нет — она на поле")
VU.add(gm, mid, [["npc", nid]], x=245, y=175)
x("UPDATE campaigns SET live_version = live_version + 1 WHERE id = ?", (cid,))
t, _ = tok_of(gm, f"npc:{nid}")
ok(t and t.get("tok") and t["tok"]["url"] == f"/token/npc/{nid}", "у НПС на поле «Кадр фишки» — Мастеру")
t, _ = tok_of(pl, f"npc:{nid}")
ok(t is None or "tok" not in t, "игроку у НПС «Кадра фишки» нет")
ok(token(gm, "zzz", nid).status_code == 404, "неизвестный вид — 404")
print("ALL OK")
