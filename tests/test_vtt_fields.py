"""Поле (виртуальный стол): библиотека полей — загрузка, лимиты, экранные копии, пустое поле, копия, папки, показ, сетка, сброс, удаление."""
import os

from vtt_util import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]

ok(P(pl, f"/campaign/{cid}/fields", mode="empty").status_code == 403, "создавать поля может только Мастер")
mid = new_field(gm, cid, "Склеп")
m = q("SELECT * FROM campaign_maps WHERE id = ?", (mid,))[0]
ok((m["kind"], m["w"], m["h"], m["published"], m["grid_type"], m["grid_ft"]) == ("field", 700, 490, 0, "square", 5),
   "поле создано из картинки: скрыто, квадратная сетка 5 фт.")
files = json.loads(m["files"])
ok(os.path.isfile(os.path.join(A.MAP_DIR, files["thumb"])) and "s2048" not in files, "миниатюра готова сразу; маленькой картинке экранные копии не нужны")
ok(json.loads(m["settings"]).get("grid_aligned") is False, "сетка новой картинки помечена «не выровнена»")

big = new_field(gm, cid, "Большая карта", 5000, 3000)
bf = json.loads(q("SELECT files FROM campaign_maps WHERE id = ?", (big,))[0]["files"])
ok(all(os.path.isfile(os.path.join(A.MAP_DIR, bf[k])) for k in ("s4096", "s2048", "thumb")), "большой картинке сделаны экранные копии 4096 и 2048 px")
r = gm.get(f"/map/{big}/file?v=screen2048")
ok(r.status_code == 200 and r.mimetype == "image/webp" and len(r.data) < len(gm.get(f"/map/{big}/file").data) * 4, "телефон получает экранную копию WebP")
from PIL import Image
ok(max(Image.open(io.BytesIO(r.data)).size) == 2048, "экранная копия — 2048 px по длинной стороне")
ok(gm.get(f"/map/{mid}/file?v=screen2048").mimetype == "image/png", "нет копии — отдаётся оригинал")

hint = new_field(gm, cid, "По названию", 700, 490, name="Склеп 10x7.png")
h = q("SELECT grid_px, settings FROM campaign_maps WHERE id = ?", (hint,))[0]
ok(h["grid_px"] == 70 and json.loads(h["settings"])["grid_aligned"], "«10x7» в названии файла задаёт клетку 70 px")

n = len(q("SELECT id FROM campaign_maps"))
r = gm.post(f"/campaign/{cid}/fields", data={"csrf_token": gm.t, "file": (io.BytesIO(b"nope"), "m.png")}, content_type="multipart/form-data", headers=FETCH)
ok(r.status_code == 400 and "прочитать картинку" in r.get_json()["error"] and len(q("SELECT id FROM campaign_maps")) == n, "не картинка отклоняется")
r = gm.post(f"/campaign/{cid}/fields", data={"csrf_token": gm.t, "file": (png(), "m.txt")}, content_type="multipart/form-data", headers=FETCH)
ok(r.status_code == 400, "файл не того вида отклоняется")
keep = A.vtt.MAX_BYTES
A.vtt.MAX_BYTES = 500
r = gm.post(f"/campaign/{cid}/fields", data={"csrf_token": gm.t, "file": (png(), "m.png")}, content_type="multipart/form-data", headers=FETCH)
A.vtt.MAX_BYTES = keep
ok(r.status_code == 400 and "больше 40 МБ" in r.get_json()["error"], "слишком большой файл — понятная ошибка")
ok(A.vtt.check_image(png(20000, 10).getvalue()) is not None, "картинка длиннее 16 384 px отклоняется")

j = J(gm, f"/campaign/{cid}/fields", mode="empty", cols="12", rows="8", pattern="grass", folder="Глава 2")
e = q("SELECT * FROM campaign_maps WHERE id = ?", (j["id"],))[0]
ok((e["w"], e["h"], e["grid_px"], e["folder"]) == (840, 560, 70, "Глава 2") and json.loads(e["settings"])["grid_aligned"],
   "пустое поле 12 × 8 клеток: сетка готова, папка задана")
ok(P(gm, f"/campaign/{cid}/fields", mode="empty", cols="2", rows="8").status_code == 400, "слишком маленькое пустое поле не создаётся")

# ---------- правка: название, папка, сетка, показ игрокам ----------
rev0 = m["rev"]
J(gm, f"/map/{mid}/edit", action="rename", title="Склеп, 1 этаж")
J(gm, f"/map/{mid}/edit", action="folder", folder="Логово культа")
j = J(gm, f"/map/{mid}/edit", action="grid", px="50", ox="60", oy="5", ft="5", show_tv="0")
m = q("SELECT * FROM campaign_maps WHERE id = ?", (mid,))[0]
ok((m["title"], m["folder"], m["grid_px"], m["grid_ox"], m["grid_oy"]) == ("Склеп, 1 этаж", "Логово культа", 50, 10, 5),
   "название, папка и сетка сохранены; сдвиг сетки приведён к одной клетке")
ok(m["rev"] > rev0 and j["data"]["field"]["aligned"] and j["data"]["field"]["grid_show"] == {"gm": True, "pl": True, "tv": False},
   "правка поля поднимает ревизию; сетку можно спрятать отдельно для ТВ")
ok(P(gm, f"/map/{mid}/edit", action="grid", px="1").status_code == 400, "клетка в 1 px не принимается")

ok(state(pl, mid).status_code == 404 and pl.get(f"/map/{mid}/file").status_code == 404, "неопубликованное поле игроку недоступно")
ok([f["id"] for f in pl.get(f"/campaign/{cid}/fields").get_json()["fields"]] == [], "в библиотеке игрока скрытых полей нет")
P(gm, f"/map/{mid}/edit", action="publish", on="1")
ok(state(pl, mid).status_code == 200 and [f["title"] for f in pl.get(f"/campaign/{cid}/fields").get_json()["fields"]] == ["Склеп, 1 этаж"],
   "показанное поле игрок видит — и только его")
ok(any("открыл поле" in e["text"] for e in q("SELECT text FROM log_entries")), "показ поля попадает в лог")
ok(pl.get(f"/map/{mid}/state").get_json()["field"]["grid"]["show"] is True and "published" not in pl.get(f"/map/{mid}/state").get_json()["field"],
   "игроку сетка показана; служебных полей Мастера в ответе нет")
lib = gm.get(f"/campaign/{cid}/fields").get_json()["fields"]
ok(len(lib) == 4 and [f["folder"] for f in lib][:1] == [""] and any(f["published"] for f in lib), "Мастер видит все поля с папками и отметками")

# ---------- копия, сброс, удаление ----------
ids = add(gm, mid, [["pc", torin], ["mon", "srd:goblin", 2]])
j = J(gm, f"/map/{mid}/edit", action="duplicate", tokens="1")
dup = q("SELECT * FROM campaign_maps ORDER BY id DESC LIMIT 1")[0]
dt = q("SELECT actor, name, label FROM vtt_tokens WHERE map_id = ? ORDER BY id", (dup["id"],))
ok(dup["title"] == "Склеп, 1 этаж (копия)" and dup["grid_px"] == 50 and dup["file"] != m["file"] and not dup["published"],
   "копия поля: своя картинка, та же сетка, скрыта")
ok([t["label"] for t in dt] == ["1", "2"] and all(t["actor"] == "mon:srd:goblin" for t in dt), "в копию переходят существа; герой остаётся на своём поле")
j = J(gm, f"/map/{mid}/edit", action="reset")
ok(not q("SELECT 1 FROM vtt_tokens WHERE map_id = ?", (mid,)) and j["data"]["undo"], "сброс убирает все фишки")
J(gm, f"/map/{mid}/undo")
ok(len(q("SELECT 1 FROM vtt_tokens WHERE map_id = ?", (mid,))) == 3, "сброс отменяется отменой поля")

P(gm, f"/map/{mid}/tv", action="show")
x("INSERT INTO combats (campaign_id, updated_at, map_id) VALUES (?, ?, ?)", (cid, A.now(), mid))
path = os.path.join(A.MAP_DIR, m["file"])
ok(os.path.isfile(path), "файл поля на месте")
j = J(gm, f"/map/{mid}/edit", action="delete")
ok(j["ok"] and not q("SELECT 1 FROM campaign_maps WHERE id = ?", (mid,)) and not q("SELECT 1 FROM vtt_tokens WHERE map_id = ?", (mid,))
   and not q("SELECT 1 FROM vtt_ops WHERE map_id = ?", (mid,)), "удаление поля убирает фишки и историю")
ok(not os.path.exists(path) and not os.path.exists(os.path.splitext(path)[0]), "файлы поля удалены")
ok(q("SELECT page FROM tv_screen")[0]["page"] == "party" and q("SELECT map_id FROM combats")[0]["map_id"] is None,
   "удалённое поле снято с ТВ и отвязано от боя")
print("ALL OK")
