"""Ритуал сбора из окна «Начать сессию»: отметка «Начать с ритуала сбора» видна, только если ритуал подготовлен;
с ней сессия не начинается сразу — Мастер попадает на пульт, а сессия начинается сама, когда отряд собран: копия базы,
запись в журнал, «Новая глава» с тем, что вписано в окне. Без отметки сессия начинается как раньше, ритуал ждёт."""
import json
import re

from common import A, client, ok, q, x

gm = client("master", admin=True)
names = ["Анна", "Борис", "Вера", "Глеб"]
players = {n: client(n, password=f"pass-{i}-xyz") for i, n in enumerate(names)}
uids = {n: q("SELECT id FROM users WHERE username=?", (n,))[0]["id"] for n in names}
cid = q("SELECT id FROM campaigns")[0]["id"]
x("INSERT INTO sessions (campaign_id, number, title, updated_at, status) VALUES (?, 1, 'Начало', ?, 'finished')", (cid, A.now()))
for u in uids.values():
    x("INSERT OR IGNORE INTO campaign_members(campaign_id, user_id) VALUES (?, ?)", (cid, u))
PARTY = f"/campaign/{cid}/party"

page = gm.get(PARTY).text
ok("Начать с ритуала сбора" not in page, "без подготовленного ритуала отметки нет")

r = gm.post(f"/campaign/{cid}/prep", data={"csrf_token": gm.t, "ritual": "1"})
sid = int(re.search(r"/session/(\d+)/prep", r.location).group(1))
r = gm.post("/admin/ritual", data=dict(action="prepare", csrf_token=gm.t, cid=cid, sid=sid, back="/", setup_form="1",
                                       player=[str(u) for u in uids.values()]))
assert r.status_code == 302, r.status_code
rid = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]

page = gm.get(PARTY).text
box = re.search(r'<input[^>]*name="ritual"[^>]*>', page)
ok(box and "checked" in box.group(0) and "Начать с ритуала сбора" in page, "ритуал подготовлен — отметка в окне включена")


def tick():
    x("UPDATE ritual_run SET finale=0 WHERE phase!='done'")
    return gm.get("/ritual/state").json


backups = len(A.list_backups())
r = gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action="start", ritual="1", number="2", chapter_for="2",
                                                       title="Тропа под корнями", epigraph="Ранее: карта маяка"))
ok(r.status_code == 302 and r.location.endswith("/admin/ritual"), "с отметкой — Мастер на пульте сбора")
run = q("SELECT * FROM ritual_run WHERE id=?", (rid,))[0]
ok(run["phase"] == "gather" and json.loads(run["start"])["title"] == "Тропа под корнями", "сбор начался, окно «Начать сессию» запомнено")
ok(not q("SELECT 1 FROM sessions WHERE campaign_id=? AND status='running'", (cid,)), "сама сессия ещё не идёт")
ok(len(A.list_backups()) == backups, "копия базы — не сейчас, а когда отряд собран")
ok("csrf" not in run["start"], "лишнее из формы не хранится")

for n, c in players.items():
    c.post("/ritual", data=dict(action="touch", csrf_token=c.t))
for _ in range(4):
    state = tick()
ok(state["phase"] == "done", "все коснулись звёзд — без новичков комната сразу ведёт к финалу, сбор окончен")
ses = q("SELECT * FROM sessions WHERE id=?", (sid,))[0]
ok(ses["status"] == "running" and ses["number"] == 2 and ses["title"] == "Тропа под корнями", "отряд собран — сессия идёт, название из окна")
ok(len(A.list_backups()) == backups + 1, "копия базы перед сессией")
log = [e["text"] for e in q("SELECT text FROM log_entries WHERE campaign_id=? AND kind='session'", (cid,))]
ok(any(t.startswith("▶") and "2" in t for t in log), "запись в журнал о начале")
ok("Ранее: карта маяка" in (ses["chapter"] or ""), "«Новая глава» с эпиграфом из окна")
ok(players["Анна"].get("/ritual/state").json["go"] == PARTY, "игроки идут в «Отряд»")

# --- без отметки: сессия начинается сразу, подготовленный ритуал ждёт
gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action="stop"))
r = gm.post(f"/campaign/{cid}/prep", data={"csrf_token": gm.t, "ritual": "1"})
sid3 = int(re.search(r"/session/(\d+)/prep", r.location).group(1))
gm.post("/admin/ritual", data=dict(action="prepare", csrf_token=gm.t, cid=cid, sid=sid3, back="/", setup_form="1",
                                   player=[str(u) for u in uids.values()]))
r = gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action="start", number="3"))
ok(q("SELECT status FROM sessions WHERE id=?", (sid3,))[0]["status"] == "running", "без отметки сессия начинается сразу")
ok(q("SELECT phase FROM ritual_run WHERE phase!='done'")[0]["phase"] == "draft", "ритуал остаётся подготовленным")
gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action="stop"))

# --- ритуал для сессии, начатый с пульта, тоже начинает её, когда отряд собран
rid = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
x("UPDATE sessions SET status='planned' WHERE id=?", (sid3,))
gm.post("/admin/ritual", data=dict(action="start", csrf_token=gm.t, rid=rid))
for n, c in players.items():
    c.post("/ritual", data=dict(action="touch", csrf_token=c.t))
for _ in range(4):
    tick()
ok(q("SELECT status FROM sessions WHERE id=?", (sid3,))[0]["status"] == "running", "сбор с пульта тоже начинает подготовленную сессию")
print("ALL OK")
