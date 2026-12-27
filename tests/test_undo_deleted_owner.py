"""FZ-02: «Отменить» и удаление сессии с откатом после того, как героя или НПС удалили. Снимок для отмены возвращал
состояние удалённого вставкой в таблицу, привязанную к нему, — вставка упиралась во внешний ключ, выходил ответ 500, и так
при каждом нажатии: запись оставалась «последней отменяемой». Теперь такая часть снимка пропускается, остальное возвращается."""
import json

from common import *  # noqa: F401,F403
import seed

gm, cid = seed.gm, seed.cid
A.app.config["PROPAGATE_EXCEPTIONS"] = False          # как на сайте: сбой — это ответ 500
A.app.config["TESTING"] = False
tor, ela = [q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара")]
npc = q("SELECT id FROM npcs WHERE name = 'Гоблин-проводник'")[0]["id"]


def post(url, **f):
    return gm.post(url, data=dict(f, csrf_token=gm.t))


def hp(kind, i):
    with A.app.app_context():
        return (A.load_char_state(i) if kind == "pc" else A.load_npc_state(i)).get("hp")


def undoable():
    r = q("SELECT id, text FROM log_entries WHERE campaign_id = ? AND undo IS NOT NULL AND undone = 0 ORDER BY sort DESC LIMIT 1", (cid,))
    return r[0] if r else None


def flashes():
    with gm.session_transaction() as s:
        return [m for _c, m in s.pop("_flashes", [])]


# ---------- 1. урон герою → герой удалён → «Отменить»
ela_was = hp("pc", ela)
ok(post(f"/character/{tor}/track", op="damage", n="1").status_code in (200, 302), "первый урон Торину: у героя появилось записанное состояние")
ok(post(f"/character/{ela}/track", op="damage", n="2").status_code in (200, 302), "урон Эларе")
ela_hit = hp("pc", ela)
ok(ela_hit is not None and ela_hit != ela_was, f"хиты Элары изменились: {ela_was} → {ela_hit}")
ok(post(f"/character/{tor}/track", op="damage", n="3").status_code in (200, 302), "урон Торину")
e = undoable()
ok(e and "Торин" in e["text"], f"последнее отменяемое — урон Торину: {e and e['text']}")
ok(json.loads(q("SELECT undo FROM log_entries WHERE id = ?", (e["id"],))[0]["undo"])[0]["v"], "в снимке — прежнее состояние героя: его отмена пишет в таблицу, привязанную к герою")
ok(post(f"/character/{tor}/delete").status_code == 302 and not q("SELECT 1 FROM characters WHERE id = ?", (tor,)), "Торин удалён")
flashes()
r = post(f"/campaign/{cid}/undo")
ok(r.status_code == 302, f"«Отменить» после удаления героя — не сбой: {r.status_code}")
ok(any("Отменено" in m and "Торин" in m for m in flashes()), "отмена сообщает, что отменено")
ok(q("SELECT undone FROM log_entries WHERE id = ?", (e["id"],))[0]["undone"] == 1, "запись снята с очереди отмены, а не осталась «последней отменяемой»")
ok(not q("SELECT 1 FROM character_state WHERE character_id = ?", (tor,)), "состояние удалённого героя не создано заново")
e2 = undoable()
ok(e2 and "Элара" in e2["text"], f"следующей отменяется запись Элары: {e2 and e2['text']}")
r = post(f"/campaign/{cid}/undo")
ok(r.status_code == 302 and hp("pc", ela) == ela_was, f"вторая отмена возвращает хиты Элары: {hp('pc', ela)} из {ela_was}")
r = post(f"/campaign/{cid}/redo")
ok(r.status_code == 302 and hp("pc", ela) == ela_hit, f"«Повторить» работает как прежде: {hp('pc', ela)} из {ela_hit}")
r = post(f"/campaign/{cid}/redo")
ok(r.status_code == 302, f"«Повторить» запись удалённого героя — не сбой: {r.status_code}")
flashes()

# ---------- 2. НПС с записанным состоянием: урон дважды → удалён → «Отменить» дважды
for n in ("2", "1"):
    ok(post(f"/npc/{npc}/track", op="damage", n=n).status_code in (200, 302), f"урон НПС {n}")
ok(post(f"/npc/{npc}/delete").status_code == 302 and not q("SELECT 1 FROM npcs WHERE id = ?", (npc,)), "НПС удалён")
for i in (1, 2):
    r = post(f"/campaign/{cid}/undo")
    ok(r.status_code == 302, f"«Отменить» {i} после удаления НПС — не сбой: {r.status_code}")
ok(not q("SELECT 1 FROM npc_state WHERE npc_id = ?", (npc,)), "состояние удалённого НПС не создано заново")
flashes()

# ---------- 3. одно действие на двоих: одного уже нет — второму состояние возвращается
pl2 = q("SELECT owner_id FROM characters WHERE id = ?", (ela,))[0]["owner_id"]
x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by) SELECT campaign_id, owner_id, 'Бранд', data, created_at, updated_at, updated_by FROM characters WHERE id = ?", (ela,))
bra = q("SELECT id FROM characters WHERE name = 'Бранд'")[0]["id"]
ela_now = hp("pc", ela)
with A.app.test_request_context():
    A.session["uid"] = seed.uid["gm"]
    snap = A.Snapshot().char(ela).char(bra)
    for i in (ela, bra):
        st = A.load_char_state(i)
        st["hp"] = 1
        A.save_char_state(i, st)
    A.log_event(cid, "Проба: взрыв задел Элару и Бранда", undo=snap.dump())
    A.get_db().commit()
ok(hp("pc", ela) == 1 and hp("pc", bra) == 1, "взрыв задел обоих")
ok(post(f"/character/{bra}/delete").status_code == 302, "Бранд удалён")
r = post(f"/campaign/{cid}/undo")
ok(r.status_code == 302 and hp("pc", ela) == ela_now, f"отмена вернула хиты Эларе, хотя второго героя уже нет: {hp('pc', ela)} из {ela_now}")
flashes()

# ---------- 4. сессия, в которой действовал удалённый потом герой, удаляется с откатом
ok(post(f"/campaign/{cid}/session/live", action="start", number="7", no_intro="1").status_code in (200, 302), "сессия 7 началась")
x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by) SELECT campaign_id, owner_id, 'Грета', data, created_at, updated_at, updated_by FROM characters WHERE id = ?", (ela,))
gre = q("SELECT id FROM characters WHERE name = 'Грета'")[0]["id"]
ela_now = hp("pc", ela)
ok(post(f"/character/{ela}/track", op="damage", n="1").status_code in (200, 302) and post(f"/character/{gre}/track", op="damage", n="2").status_code in (200, 302), "урон Эларе и Грете в сессии")
ok(post(f"/character/{gre}/delete").status_code == 302, "Грета удалена")
s = q("SELECT id, number FROM sessions WHERE campaign_id = ? AND number = 7", (cid,))[0]
flashes()
r = post(f"/campaign/{cid}/session/{s['id']}", action="delete", confirm_number="7", rollback="1", wipe_log="1", wipe_chat="1")
ok(r.status_code == 302 and not q("SELECT 1 FROM sessions WHERE id = ?", (s["id"],)), f"сессия удалена с откатом: {r.status_code}")
ok(any("откачено изменений" in m for m in flashes()), "удаление сообщает, сколько изменений откачено")
ok(hp("pc", ela) == ela_now, f"откат вернул хиты Эларе: {hp('pc', ela)} из {ela_now}")
print("ALL OK")
