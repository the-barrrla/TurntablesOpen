"""Один номер — одна сессия: запись о сессии без игры считается сыгранной, запись с занятым номером
дописывается в существующую сессию через черту, при смене номера к сессии переходят заметки, оценки и файлы."""
from common import *  # noqa: F401,F403
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]


def save(sid=None, **kw):
    data = {"csrf_token": gm.t, "action": "save", "number": "1", "title": "", "date": "", "recap": "", "npcs": ""}
    data.update({k: str(v) for k, v in kw.items()})
    return gm.post(f"/campaign/{cid}/session/{sid}" if sid else f"/campaign/{cid}/session/new", data=data)


def rows():
    return q("SELECT * FROM sessions WHERE campaign_id = ? ORDER BY number, id", (cid,))


# запись без игры — сыграна, панель Мастера это видит, следующая игра — со следующим номером
save(number=1, title="Засада у моста", date="2026-10-05", recap="Часть первая.", npcs="- [[Боб]]")
r = rows()
ok(len(r) == 1 and r[0]["status"] == "finished", r)
ok(r[0]["date"] == "05.10.2026", r[0]["date"])
home = gm.get("/").get_data(as_text=True)
ok("Сессий ещё не было" not in home and "Сессия 1 (завершена)" in home, "панель Мастера не видит запись без игры")
ok("Начать сессию 2" in home, "следующая сессия — 2")

# тот же номер — дописывается в ту же сессию через черту с подписью
save(number=1, title="Вторая запись", recap="Часть вторая.", npcs="- [[Алиса]]")
r = rows()
ok(len(r) == 1, f"дубль номера: {len(r)} строк")
ok(r[0]["title"] == "Засада у моста", r[0]["title"])
rc = r[0]["recap"]
ok(rc.index("Часть первая.") < rc.index("\n---\n") < rc.index("Часть вторая."), rc)
ok("*Дописано" in rc and "«Вторая запись»" in rc, rc)
ok("[[Боб]]" in r[0]["npcs"] and "\n---\n" in r[0]["npcs"] and "[[Алиса]]" in r[0]["npcs"], r[0]["npcs"])
html = gm.get("/").get_data(as_text=True)
ok("<hr" in html, "черта между частями видна в «Сюжете»")

# смена номера на занятый: сессия 2 сливается с 1, заметки, оценки и файлы переходят
save(number=2, title="Маяк", recap="Про маяк.")
s1, s2 = (x["id"] for x in rows())
uid = q("SELECT id FROM users WHERE username='pl'")[0]["id"]
x("INSERT INTO notes (user_id, target_kind, target_id, text, updated_at) VALUES (?, 'session', ?, 'заметка к 1', ?)", (uid, s1, A.now()))
x("INSERT INTO notes (user_id, target_kind, target_id, text, updated_at) VALUES (?, 'session', ?, 'заметка к 2', ?)", (uid, s2, A.now()))
x("INSERT INTO session_ratings (session_id, user_id, mood, comment, created_at) VALUES (?, ?, 4, 'ок', ?)", (s2, uid, A.now()))
x("INSERT INTO session_files (campaign_id, session_id, kind, name, file, created_at) VALUES (?, ?, 'image', 'карта', 'x.png', ?)", (cid, s2, A.now()))
save(s2, number=1, title="Маяк", recap="Про маяк.")
r = rows()
ok(len(r) == 1 and r[0]["id"] == s1, r)
ok("Про маяк." in r[0]["recap"] and r[0]["recap"].count("\n---\n") == 2, r[0]["recap"])
n = q("SELECT text FROM notes WHERE target_kind='session' AND user_id=?", (uid,))
ok(len(n) == 1 and "заметка к 1" in n[0]["text"] and "заметка к 2" in n[0]["text"], n)
ok(q("SELECT session_id FROM session_ratings")[0]["session_id"] == s1, "оценка перешла")
ok(q("SELECT session_id FROM session_files")[0]["session_id"] == s1, "файл подготовки перешёл")

# правка без смены номера — обычное сохранение, без черты
save(s1, number=1, title="Засада у моста", recap="Переписано целиком.")
ok(rows()[0]["recap"] == "Переписано целиком.", rows()[0]["recap"])

# старые дубли сливаются при запуске; старая «запись без игры» становится сыгранной
x("INSERT INTO sessions (campaign_id, number, title, recap, npcs, updated_at) VALUES (?, 5, 'А', 'раз', '', ?)", (cid, A.now()))
x("INSERT INTO sessions (campaign_id, number, title, recap, npcs, updated_at) VALUES (?, 5, 'Б', 'два', '', ?)", (cid, A.now()))
A.init_db()
five = q("SELECT * FROM sessions WHERE campaign_id = ? AND number = 5", (cid,))
ok(len(five) == 1 and five[0]["status"] == "finished", five)
ok(five[0]["recap"].index("раз") < five[0]["recap"].index("---") < five[0]["recap"].index("два"), five[0]["recap"])

# подсказка в форме о занятом номере
form = gm.get(f"/campaign/{cid}/session/new").get_data(as_text=True)
ok("ses-num-hint" in form and '"5":' in form, "форма знает занятые номера")
print("OK session merge")
print("ALL OK")  # tests/run_all.py ждёт последней строкой ровно «ALL OK»
