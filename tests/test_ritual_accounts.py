"""Ритуал сбора с игроками, у которых уже есть аккаунт: место принадлежит сбору, а не человеку (на сбор можно прийти
сколько угодно раз), аккаунт игрока сайт никогда не удаляет и не меняет, свиток печатается только новичкам."""
import re
import sqlite3

from common import A, client, ok, q, x
from werkzeug.security import check_password_hash
from turntables import ritual_live

gm = client("master", admin=True)
anna = client("Анна", password="anna-pass")
boris = client("Борис", password="boris-pass")
cid = q("SELECT id FROM campaigns")[0]["id"]
ANNA = q("SELECT * FROM users WHERE username='Анна'")[0]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


def prepare(players, names):
    r = manage("prepare", cid=cid, names="\n".join(names), player=[str(u) for u in players])
    assert r.status_code == 302, r.status_code
    return q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]


def seat(rid, uid):
    return q("SELECT * FROM ritual_seat WHERE rid=? AND uid=?", (rid, uid))[0]


def untouched():
    now = q("SELECT * FROM users WHERE id=?", (ANNA["id"],))
    return bool(now) and all(now[0][k] == ANNA[k] for k in ("username", "login", "password_hash", "tutorial_on"))


# --- старая база: место было ключом человека; после обновления — у сбора, данные на месте
old = sqlite3.connect(":memory:")
old.row_factory = sqlite3.Row
old.executescript("""CREATE TABLE users(id INTEGER PRIMARY KEY, username TEXT, is_admin INTEGER DEFAULT 0);
CREATE TABLE ritual_invite(uid INTEGER PRIMARY KEY, nonce TEXT NOT NULL);
CREATE TABLE ritual_run(id INTEGER PRIMARY KEY, cid INTEGER NOT NULL, phase TEXT NOT NULL, hold INTEGER DEFAULT 0, finale REAL DEFAULT 0);
CREATE TABLE ritual_seat(uid INTEGER PRIMARY KEY, rid INTEGER NOT NULL, name TEXT NOT NULL, alias TEXT NOT NULL, hint TEXT DEFAULT '',
 phrase INTEGER, joined REAL DEFAULT 0, seen REAL DEFAULT 0, stage TEXT DEFAULT 'wait');
CREATE TABLE ritual_sign(id INTEGER PRIMARY KEY, name TEXT NOT NULL, strokes TEXT NOT NULL, created REAL DEFAULT 0);
INSERT INTO ritual_run(id,cid,phase) VALUES (1,1,'done');
INSERT INTO ritual_seat(uid,rid,name,alias,stage,joined) VALUES (7,1,'Тоня','r-abcde','ready',5);""")
ritual_live.upgrade(old)
cols = {row[1]: row for row in old.execute("PRAGMA table_info(ritual_seat)")}
ok(cols["id"][5] == 1 and cols["uid"][5] == 0, "в прежней базе место стало записью сбора, а не ключом человека")
moved = dict(old.execute("SELECT * FROM ritual_seat").fetchone())
ok((moved["uid"], moved["rid"], moved["name"], moved["alias"], moved["stage"], moved["joined"]) == (7, 1, "Тоня", "r-abcde", "ready", 5),
   "прежние места перенесены как были")
old.execute("INSERT INTO ritual_seat(uid,rid,name,alias) VALUES (7,2,'Тоня','')")
ok(len(old.execute("SELECT * FROM ritual_seat WHERE uid=7").fetchall()) == 2, "тот же человек может сидеть и в другом сборе")

# --- подготовка: игроки с аккаунтом и новички вместе; мест должно быть 3–8 на всех
r = manage("prepare", cid=cid, names="Зоя", player=[str(ANNA["id"])])
ok(r.status_code == 400 and "мест" in r.text, "двух мест мало — сбор не готовится")
rid = prepare([ANNA["id"], ANNA["id"]], ["Зоя", "Нина", "Ника"])
rows = q("SELECT * FROM ritual_seat WHERE rid=? ORDER BY id", (rid,))
ok(len(rows) == 4 and rows[0]["uid"] == ANNA["id"] and rows[0]["alias"] == "" and rows[0]["name"] == "Анна",
   "место игрока — с его аккаунтом и именем, без логина со свитка; повтор отметки не дублирует место")
ok(all(r["alias"].startswith("r-") for r in rows[1:]), "у новичков — логины со свитков")
ok(untouched(), "аккаунт игрока при подготовке не изменился")
ok(not q("SELECT 1 FROM ritual_invite WHERE uid=?", (ANNA["id"],)), "приглашения игроку не выдаётся")
page = gm.get("/admin/ritual").text
ok("Игрок сайта" in page, "на пульте видно, что место — игрока с аккаунтом")
scrolls = gm.get("/admin/ritual/invites").text
aliases = {r["alias"] for r in rows[1:]}
ok(len(set(re.findall(r"/login\?u=(r-[a-z0-9]{5})", scrolls))) == 3 and set(re.findall(r"/login\?u=(r-[a-z0-9]{5})", scrolls)) == aliases, "свитки печатаются только новичкам")
ok(manage("reset", rid=rid, uid=ANNA["id"]).status_code == 400 and untouched(), "«Новый пароль» игроку не выдаётся")

# --- пока сбор только подготовлен, игрок пользуется сайтом как обычно
home = anna.get("/", follow_redirects=True)
ok(home.status_code == 200 and home.request.path != "/ritual", "игрок с подготовленным местом ходит по сайту")
ok(anna.get("/learn").status_code == 200, "и может открыть обучение")

# --- сбор начат; «Вернуть к началу» и «Отменить» аккаунт игрока не трогают
manage("start", rid=rid)
manage("admit", rid=rid, uid=ANNA["id"])
ok(seat(rid, ANNA["id"])["joined"] > 0, "Мастер впустил игрока вручную")
ok(anna.get("/ritual/state").status_code == 200, "вход игрока не сбрасывается ни сбором, ни его эпохой")
manage("rewind", rid=rid)
ok(seat(rid, ANNA["id"])["joined"] == 0 and untouched(), "«Вернуть к началу»: место игрока снова в пути, аккаунт прежний")
ok(anna.get("/", follow_redirects=True).request.path != "/login", "игрока при этом не выкинуло из аккаунта")
manage("cancel", rid=rid)
ok(untouched() and not q("SELECT 1 FROM ritual_seat WHERE rid=?", (rid,)), "«Отменить»: места убраны, аккаунт игрока на месте")

# --- тот же игрок приходит на следующий сбор; кто не пришёл — остаётся с аккаунтом
newcid = x("INSERT INTO campaigns(name, number, created_at) VALUES ('Новая', 9, '')")
r = gm.post("/admin/ritual", data=dict(action="prepare", csrf_token=gm.t, cid=newcid, names="Зоя\nНина",
                                       player=[str(ANNA["id"]), str(q("SELECT id FROM users WHERE username='Борис'")[0]["id"])]))
ok(r.status_code == 302, "тот же игрок снова за столом нового сбора")
rid2 = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
boris_id = q("SELECT id FROM users WHERE username='Борис'")[0]["id"]
manage("start", rid=rid2)
for p in q("SELECT uid FROM ritual_seat WHERE rid=?", (rid2,)):
    manage("absent", rid=rid2, uid=p["uid"])
x("UPDATE ritual_run SET finale=0 WHERE id=?", (rid2,))
gm.get("/ritual/state")
gm.get("/ritual/state")
ok(q("SELECT phase FROM ritual_run WHERE id=?", (rid2,))[0]["phase"] == "leaving", "никто не пришёл — отряд всё равно уходит")
x("UPDATE ritual_run SET finale=0 WHERE id=?", (rid2,))
gm.get("/ritual/state")
ok(q("SELECT phase FROM ritual_run WHERE id=?", (rid2,))[0]["phase"] == "done", "сбор окончен")
ok(untouched() and q("SELECT 1 FROM users WHERE id=?", (boris_id,)), "аккаунты не пришедших игроков не удалены")
ok(q("SELECT 1 FROM campaign_members WHERE campaign_id=? AND user_id=?", (newcid, ANNA["id"])) and
   q("SELECT 1 FROM campaign_members WHERE campaign_id=? AND user_id=?", (newcid, boris_id)),
   "отмеченные Мастером игроки попали в новую кампанию, даже пропустив вечер")
ok(not q("SELECT 1 FROM users WHERE username IN ('Зоя','Нина') OR login LIKE 'r-%'"), "аккаунты не пришедших новичков удалены")
ok(len(q("SELECT * FROM ritual_seat WHERE uid=?", (ANNA["id"],))) == 1, "история мест не мешает: у игрока место только в последнем сборе")
print("ALL OK")
