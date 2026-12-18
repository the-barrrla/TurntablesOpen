"""Листок для рисования: сервер принимает только картинку с холста; листков и их веса
у игрока ограниченное число; листок открывает только автор — ни другой игрок, ни Мастер, ни телевизор; показа Мастеру, «стола» и прикрепления
к журналу нет (убраны 2026-12-11), даже если в старой базе остались их строки; Мастер — свой рисунок в материалы;
рисунки, прикреплённые к журналу раньше, видны в своих заметках."""
import io
import json
import os
import struct
import zlib
from common import *  # noqa
import seed  # noqa: F401
from turntables import sketchpad as SP

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
out = client("stranger")          # пользователь без героя и не в кампании
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
FOLDER = os.path.join(DATA, "sketches")
FETCH = {"X-Requested-With": "fetch"}


def chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def png(w=120, h=160, color=6, depth=8, interlace=0, extra=b"", fill=200, rows=None):
    """Настоящий PNG нужного размера; extra — лишние блоки перед данными, rows — сколько строк пикселей положить на самом деле."""
    per = SP.PNG_CHANNELS[color] * depth // 8
    raw = b"".join(b"\x00" + bytes([fill]) * (w * per) for _ in range(h if rows is None else rows))
    return (SP.PNG_SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, color, 0, 0, interlace)) + extra
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def save(c, data=None, sid=None, name="sheet.png"):
    form = {"csrf_token": c.t, "image": (io.BytesIO(png() if data is None else data), name)}
    if sid:
        form["id"] = str(sid)
    return c.post(f"/campaign/{cid}/sketches", data=form, content_type="multipart/form-data", headers=FETCH)


def act(c, sid, action, **kw):
    return c.post(f"/sketch/{sid}", data=dict({"csrf_token": c.t, "action": action}, **kw), headers=FETCH)


def text_of(resp):
    return json.dumps(resp.get_json(), ensure_ascii=False)


def live(c):
    """Что опрос /live говорит о листках: ключа больше нет совсем."""
    return c.get("/live").get_json().get("sketch", "нет ключа")


def fetch(c, url):
    """(код ответа, содержимое). Ответ закрывается сразу: иначе файл остаётся занятым и на Windows его не удалить."""
    r = c.get(url)
    try:
        return r.status_code, r.get_data()
    finally:
        r.close()


def code(c, url):
    return fetch(c, url)[0]


def files():
    return sorted(os.listdir(FOLDER)) if os.path.isdir(FOLDER) else []


# --- проверка картинки: только PNG с холста ---
good = png()
data, w, h, err = SP.clean_png(good)
ok(data == good and (w, h) == (120, 160) and not err, "обычный PNG с холста принимается как есть")
ok(SP.clean_png(png(color=2))[0] is not None, "PNG без прозрачности — тоже")
note = chunk(b"tEXt", b"Comment\x00secret words")
data, w, h, err = SP.clean_png(png(extra=note))
ok(data is not None and b"secret words" not in data and b"tEXt" not in data and data == good, "подписи и комментарии из файла выбрасываются")
for bad, why in ((b"", "пустой файл"), (b"\xff\xd8\xff\xe0" + b"0" * 200, "JPEG"), (b"<html><script>alert(1)</script></html>", "страница HTML"),
                 (SP.PNG_SIG + b"<script>alert(1)</script>", "подпись PNG и мусор"), (good[:-20], "оборванный файл"),
                 (good[:40] + bytes([good[40] ^ 255]) + good[41:], "испорченная контрольная сумма"),
                 (png(w=SP.MAX_SIDE + 1), "слишком широкий"), (png(h=SP.MIN_SIDE - 1), "слишком маленький"),
                 (png(interlace=1), "чересстрочный"), (png(depth=16), "16 бит на канал"),
                 (png(rows=161), "данных больше, чем заявлено («бомба»)"), (png(rows=159), "данных меньше, чем заявлено"),
                 (good[:8] + good[33:], "без заголовка"), (good + b"x" * SP.MAX_BYTES, "тяжелее предела")):
    data, w, h, err = SP.clean_png(bad)
    ok(data is None and err, f"не принимается: {why}")
ok("КБ" in SP.clean_png(good + b"x" * SP.MAX_BYTES)[3] and "PNG" in SP.clean_png(b"GIF89a")[3], "ошибка объясняет, что не так")
ok(SP.sheet_limit(False) == SP.MAX_SHEETS and SP.sheet_limit(True) == SP.MAX_SHEETS_GM, "стопка Мастера больше стопки игрока")

# --- кто может пользоваться листком ---
ok(out.get(f"/campaign/{cid}/sketches").status_code == 403 and save(out).status_code == 403, "постороннему листок закрыт")
ok(live(pl) == "нет ключа", "в опросе о листках ничего нет")
r = pl.get(f"/campaign/{cid}/sketches").get_json()
ok(r["ok"] and r["mine"] == [] and "inbox" not in r and "table" not in r and r["limit"] == SP.MAX_SHEETS and r["name"] == "Торин",
   "у игрока пустая стопка и подпись героя; ни «показали вам», ни стола")
uid_pl = q("SELECT id FROM users WHERE username='pl'")[0]["id"]
uid_pl2 = q("SELECT id FROM users WHERE username='pl2'")[0]["id"]
ok(r["uid"] == uid_pl and pl2.get(f"/campaign/{cid}/sketches").get_json()["uid"] == uid_pl2,
   "в списке — номер того, кто вошёл: листочки на общем устройстве не путаются между людьми")

# --- оставить себе ---
r = save(pl, data=b"not a picture")
ok(r.status_code == 400 and "PNG" in r.get_json()["error"] and not files(), "не картинка — отказ, на диск ничего не попало")
r = save(pl, data=png(extra=note))
s1 = r.get_json()["sketch"]
ok(r.status_code == 200 and s1["mine"] and s1["author"] == "Торин" and (s1["w"], s1["h"]) == (120, 160) and "for_gm" not in s1, "игрок сохранил листок")
ok(len(files()) == 1 and b"secret words" not in open(os.path.join(FOLDER, files()[0]), "rb").read(), "файл лежит в папке данных, без лишних блоков")
r = pl.get(s1["src"])
ok(r.status_code == 200 and r.mimetype == "image/png" and r.get_data() == good and "no-store" in r.headers["Cache-Control"], "автор получает свой рисунок")
r.close()
ok(code(pl2, s1["src"]) == 403 and code(gm, s1["src"]) == 403 and code(out, s1["src"]) == 403,
   "другой игрок, Мастер и посторонний чужой листок не открывают")
ok(pl2.get(f"/campaign/{cid}/sketches").get_json()["mine"] == [] and gm.get(f"/campaign/{cid}/sketches").get_json()["mine"] == [],
   "и в чужой стопке его нет")
ok(live(gm) == "нет ключа" and live(pl2) == "нет ключа", "в опросе Мастера и другого игрока о нём ни слова")
first = files()[0]
r = save(pl, data=png(fill=90), sid=s1["id"])
ok(r.get_json()["sketch"]["id"] == s1["id"] and files() != [first] and len(files()) == 1, "повторное сохранение заменяет листок, старый файл убран")
s1 = r.get_json()["sketch"]
ok(save(pl2, sid=s1["id"]).status_code == 403 and len(files()) == 1, "чужой листок не перезаписать")
ok(act(pl2, s1["id"], "delete").status_code == 403 and act(pl2, s1["id"], "material").status_code == 403, "и не выбросить, и не забрать")
ok(q("SELECT COUNT(*) AS n FROM sketches")[0]["n"] == 1, "в базе один листок")

# --- стопка не бесконечна ---
for _ in range(SP.MAX_SHEETS - 1):
    save(pl)
r = save(pl)
ok(r.status_code == 400 and "не помещается" in r.get_json()["error"] and q("SELECT COUNT(*) AS n FROM sketches")[0]["n"] == SP.MAX_SHEETS,
   f"больше {SP.MAX_SHEETS} листков у игрока не бывает")
ok(save(pl, sid=s1["id"]).status_code == 200, "но дорисовать свой листок можно и при полной стопке")
ok(save(pl2).status_code == 200, "у другого игрока своя стопка")
gone = [act(pl, row["id"], "delete").status_code for row in q("SELECT id FROM sketches WHERE user_id = ? AND id != ?", (uid["pl"], s1["id"]))]
ok(gone == [200] * (SP.MAX_SHEETS - 1) and q("SELECT COUNT(*) AS n FROM sketches WHERE user_id = ?", (uid["pl"],))[0]["n"] == 1 and len(files()) == 2,
   "выброшенные листки убраны и из базы, и с диска")
s2 = q("SELECT id FROM sketches WHERE user_id = ?", (uid["pl2"],))[0]

# --- показа Мастеру и стола нет ---
for what in ("gm", "seen", "table", "journal"):
    ok(act(pl, s1["id"], what).status_code == 403 and act(gm, s1["id"], what).status_code == 403, f"действия «{what}» больше нет")
ok(code(gm, s1["src"]) == 403 and q("SELECT for_gm FROM sketches WHERE id = ?", (s1["id"],))[0]["for_gm"] == 0, "Мастер чужой листок не открывает")
ok(pl.post(f"/campaign/{cid}/sketch-table", data={"csrf_token": pl.t}, headers=FETCH).status_code == 404
   and code(pl, "/sketch/table/1/file") == 404 and code(pl, "/tv/sketch/1/file") == 404, "адресов стола больше нет")
# в старой базе мог остаться показанный листок и рисунок на столе — они никуда не утекают
x("UPDATE sketches SET for_gm = 1, gm_seen = 0 WHERE id = ?", (s1["id"],))
tfile = q("SELECT file FROM sketches WHERE id = ?", (s2["id"],))[0]["file"]
x("INSERT INTO sketch_table (campaign_id, user_id, author, file, w, h, placed_at) VALUES (?, ?, 'Элара', ?, 120, 160, '2026-12-01 10:00:00')",
  (cid, uid["pl2"], tfile))
ok(code(gm, s1["src"]) == 403 and live(gm) == "нет ключа" and live(pl) == "нет ключа"
   and "inbox" not in gm.get(f"/campaign/{cid}/sketches").get_json(), "старый «показ Мастеру» Мастеру ничего не открывает")

# --- телевизор ---
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvuser", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "tvuser", "password": "secret12"})
tv.t = tok(tv.get("/tv").get_data(as_text=True))
ok(tv.get("/tv/state").get_json()["handout"] is None, "старый «рисунок на столе» телевизор не показывает")
ok(code(tv, s1["src"]) == 302 and tv.get(f"/campaign/{cid}/sketches").status_code == 302 and save(tv).status_code == 403,
   "листки телевизору закрыты")
x("DELETE FROM sketch_table")
x("UPDATE sketches SET for_gm = 0")

# --- Мастер: свой рисунок — в материалы ---
ok(act(pl, s1["id"], "material").status_code == 403, "игрок рисунок в материалы не превращает")
ok(act(gm, s1["id"], "material").status_code == 403, "чужой рисунок Мастер в материалы не забирает")
sg = save(gm).get_json()["sketch"]
ok(sg["author"] == "Мастер" and code(gm, sg["src"]) == 200 and code(pl, sg["src"]) == 403, "у Мастера своя стопка, игрокам она закрыта")
r = act(gm, sg["id"], "material")
h = q("SELECT * FROM handouts WHERE kind = 'image'")
ok(r.status_code == 200 and len(h) == 1 and h[0]["title"] == "Рисунок — Мастер" and h[0]["campaign_id"] == cid, "Мастер сохранил свой рисунок в материалы")
ok(os.path.isfile(os.path.join(DATA, "handouts", h[0]["file"])) and code(gm, f"/handout/{h[0]['id']}/file") == 200, "файл материала на месте")
ok(code(pl2, f"/handout/{h[0]['id']}/file") == 403, "игрокам он откроется, только когда Мастер его покажет")
act(gm, sg["id"], "delete")

# --- рисунки, прикреплённые к журналу раньше: остаются видны тем, кому видна заметка ---
pl.post(f"/campaign/{cid}/journal/new", data={"csrf_token": pl.t, "kind": "quest", "title": "Найти барона"})
tid = q("SELECT id FROM journal_threads")[0]["id"]
ok("threads" not in pl.get(f"/campaign/{cid}/sketches").get_json(), "листок записей журнала больше не знает")
ok(act(pl, s1["id"], "journal", thread=str(tid)).status_code == 403 and not q("SELECT 1 FROM sketch_journal"), "прикрепить к журналу нельзя")
notes_made = []
for private, fname in ((1, "a" * 32 + ".png"), (0, "b" * 32 + ".png")):
    open(os.path.join(FOLDER, fname), "wb").write(good)
    aid = x("INSERT INTO sketch_journal (campaign_id, user_id, file, created_at) VALUES (?, ?, ?, '2026-12-01 10:00:00')", (cid, uid["pl"], fname))
    nid = x("INSERT INTO journal_notes (thread_id, kind, text, author_id, as_name, created_at, updated_by, updated_at, private)"
            " VALUES (?, 'note', ?, ?, 'Торин', '2026-12-01 10:00:00', ?, '2026-12-01 10:00:00', ?)",
            (tid, f"![Рисунок](/journal/sketch/{aid}.png)", uid["pl"], uid["pl"], private))
    x("UPDATE sketch_journal SET note_id = ? WHERE id = ?", (nid, aid))
    notes_made.append((aid, nid, fname))
att = q("SELECT * FROM sketch_journal WHERE id = ?", (notes_made[0][0],))[0]
src, src2 = f"/journal/sketch/{notes_made[0][0]}.png", f"/journal/sketch/{notes_made[1][0]}.png"
att2 = {"file": notes_made[1][2], "note_id": notes_made[1][1]}
ok(code(pl, src) == 200 and code(gm, src) == 200 and code(pl2, src) == 403 and code(out, src) == 403, "старый тайный рисунок: автор и Мастер видят, другие — нет")
ok(code(pl2, src2) == 200 and code(out, src2) == 403, "старый открытый рисунок видит отряд, посторонний — нет")
act(pl, s1["id"], "delete")
gm.post(f"/journal/note/{att2['note_id']}", data={"csrf_token": gm.t, "action": "delete"})
ok(not q("SELECT 1 FROM journal_notes WHERE id = ?", (att2["note_id"],)) and code(pl2, src2) == 403, "заметку удалили — картинка больше не отдаётся")

# --- уборка файлов без строк при запуске ---
orphan = os.path.join(FOLDER, "0" * 32 + ".png")
open(orphan, "wb").write(good)
keep = set(files()) - {os.path.basename(orphan), att2["file"]}      # рисунок удалённой заметки тоже уйдёт
with A.app.app_context():
    import sqlite3
    db = sqlite3.connect(A.DB_PATH)
    SP.upgrade(db, DATA)
    db.close()
ok(not os.path.exists(orphan) and set(files()) == {r["file"] for t in ("sketches", "sketch_table", "sketch_journal") for r in q(f"SELECT file FROM {t}")}
   and keep == set(files()), "при запуске файлы без строк убираются, нужные остаются")
ok(att2["file"] not in files() and [r["id"] for r in q("SELECT id FROM sketch_journal")] == [att["id"]] and code(pl, src) == 200,
   "рисунок удалённой заметки убран вместе с файлом, рисунок живой заметки остался")
print("ALL OK")
