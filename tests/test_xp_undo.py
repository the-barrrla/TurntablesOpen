"""FZ-19: «Отменить» после раздачи опыта возвращает опыт. Раньше в снимок попадало состояние героя в трекере (хиты, ячейки),
а опыт лежит в листе: журнал писал «Отменено», опыт оставался — и убрать ошибочно выданное было нечем.
Теперь отмена возвращает именно опыт (остальной лист не трогает) и награду за бой: её снова можно раздать."""
import json

import seed
from common import *

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", (json.dumps({"xp": "award", "group_turns": False}), cid))
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
sheet = lambda hid: json.loads(q("SELECT data FROM characters WHERE id = ?", (hid,))[0]["data"])          # noqa: E731
xp = lambda hid: sheet(hid).get("xp")          # noqa: E731
state = lambda hid: (q("SELECT data FROM character_state WHERE character_id = ?", (hid,)) or [{"data": None}])[0]["data"]          # noqa: E731
last = lambda: q("SELECT id, text, undone, undo, redo FROM log_entries WHERE campaign_id = ? ORDER BY sort DESC LIMIT 1", (cid,))[0]          # noqa: E731
toast = lambda who: (q("SELECT text FROM toasts WHERE user_id = ? ORDER BY id DESC LIMIT 1", (uid[who],)) or [{"text": ""}])[0]["text"]          # noqa: E731


def post(url, **data):
    return gm.post(url, data=dict(data, csrf_token=gm.t))


def flashes():
    with gm.session_transaction() as s:
        return [m for _c, m in s.pop("_flashes", [])]


gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1", "no_intro": "1"})
x("UPDATE characters SET data = json_set(data, '$.xp', 120) WHERE id = ?", (elara,))
ok(xp(torin) is None and xp(elara) == 120, "до раздачи: у Торина опыта нет, у Элары 120")

# ---------- 1. «Дать опыт»: Мастер хотел 500, вписал 5000 → «Отменить»
post(f"/character/{torin}/track", op="damage", n="4")           # состояние в трекере: отмена опыта его не трогает
r = post(f"/campaign/{cid}/xp?award=0", total="5000", pc=[torin, elara], why="за караван")
ok(r.status_code == 302 and (xp(torin), xp(elara)) == (2500, 2620), f"выдано по 2 500: {xp(torin)}, {xp(elara)}")
e = last()
parts = [it["k"] for it in json.loads(e["undo"])]
ok(e["text"].startswith("✦ Опыт: +2 500 каждому") and sorted(parts) == sorted([f"xp:{torin}", f"xp:{elara}"]),
   f"в снимке раздачи — опыт героев и ничего лишнего: {parts}")
ok("+2 500 опыта" in toast("pl") and "+2 500 опыта" in toast("pl2"), "игрокам пришло уведомление о выданном опыте")
x("UPDATE characters SET data = json_set(data, '$.notes', 'записал после награды') WHERE id = ?", (torin,))      # игрок успел поправить лист
post(f"/character/{elara}/track", op="damage", n="3")           # … а Элару ранили: это уже следующая запись журнала
hurt = state(elara)
post(f"/campaign/{cid}/undo")                                    # отменяется урон Эларе
flashes()
tor_state, ela_state = state(torin), state(elara)
ok(ela_state != hurt, "первая отмена вернула хиты Элары")
r = post(f"/campaign/{cid}/undo")
said = flashes()
ok(r.status_code == 302 and any("Отменено: ✦ Опыт: +2 500 каждому" in m for m in said), f"«Отменить» отменяет раздачу опыта: {said}")
ok((xp(torin), xp(elara)) == (None, 120), f"опыт вернулся: у Торина его снова нет, у Элары 120 — {xp(torin)}, {xp(elara)}")
ok("xp" not in sheet(torin), "у героя без опыта ключ опыта не появился")
ok(sheet(torin).get("notes") == "записал после награды", "правка листа, сделанная после раздачи, осталась")
ok((state(torin), state(elara)) == (tor_state, ela_state), "хиты и ячейки отмена опыта не трогает")
ok(q("SELECT undone FROM log_entries WHERE id = ?", (e["id"],))[0]["undone"] == 1 and last()["text"].startswith("↶ Отменено: ✦ Опыт"), "в журнале — «Отменено», запись снята")
ok("↶ Отменено: ✦ Опыт" in toast("pl") and "↶ Отменено: ✦ Опыт" in toast("pl2"), "игроки узнают, что опыт отменён")
html = pl.get(f"/character/{torin}").get_data(as_text=True)
ok('<span class="xp-label">Опыт 0 / 2 700</span>' in html, "в листе Торина — опыта снова нет")

# ---------- 2. «Повторить» возвращает раздачу, вторая отмена — снова снимает
r = post(f"/campaign/{cid}/redo")
ok(r.status_code == 302 and (xp(torin), xp(elara)) == (2500, 2620), f"«Повторить»: опыт снова выдан — {xp(torin)}, {xp(elara)}")
post(f"/campaign/{cid}/undo")
ok((xp(torin), xp(elara)) == (None, 120), "отмена после повтора снова возвращает прежний опыт")
flashes()
r = post(f"/campaign/{cid}/xp?award=0", total="500", pc=[torin, elara], why="за караван")
ok((xp(torin), xp(elara)) == (250, 370), f"теперь выдано как хотели, по 250: {xp(torin)}, {xp(elara)}")

# ---------- 3. опыт за бой: отмена возвращает и саму награду — её можно раздать заново
post(f"/campaign/{cid}/combat", action="start", pc=[torin, elara], enemies=json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}]))
for row in q("SELECT id FROM combatants WHERE kind = 'enemy'"):
    post(f"/campaign/{cid}/combat", action=f"defeat:{row['id']}")
r = post(f"/campaign/{cid}/combat", action="end")
aw = q("SELECT * FROM xp_awards")[0]
ok(r.headers["Location"].endswith(f"/campaign/{cid}/xp") and (aw["total"], aw["status"]) == (100, "open"), "бой окончен: награда 100 опыта ждёт раздачи")
post(f"/campaign/{cid}/xp", total="100", pc=[torin, elara])
ok((xp(torin), xp(elara)) == (300, 420) and q("SELECT status FROM xp_awards")[0]["status"] == "given", "награда роздана на двоих по 50")
ok("Раздать опыт за бой" not in gm.get(f"/campaign/{cid}/xp").get_data(as_text=True), "розданная награда больше не предлагается")
flashes()
r = post(f"/campaign/{cid}/undo")
ok(r.status_code == 302 and (xp(torin), xp(elara)) == (250, 370), f"отмена вернула опыт за бой: {xp(torin)}, {xp(elara)}")
ok(q("SELECT status FROM xp_awards")[0]["status"] == "open", "награда за бой снова ждёт раздачи")
html = gm.get(f"/campaign/{cid}/xp").get_data(as_text=True)
ok("Раздать опыт за бой" in html and "Гоблин 1 (50)" in html, "окно «Раздать опыт за бой» открывается снова")
post(f"/campaign/{cid}/xp", total="100", pc=[torin])
ok((xp(torin), xp(elara)) == (350, 370) and q("SELECT status, COUNT(*) n FROM xp_awards")[0] == {"status": "given", "n": 1},
   f"раздана заново — одному Торину: {xp(torin)}, {xp(elara)}")
post(f"/campaign/{cid}/undo")
r = post(f"/campaign/{cid}/redo")
ok((xp(torin), xp(elara)) == (350, 370) and q("SELECT status FROM xp_awards")[0]["status"] == "given", "«Повторить» возвращает и опыт, и отметку «роздано»")

# ---------- 4. удаление сессии с откатом возвращает опыт, выданный за неё
flashes()
r = post(f"/campaign/{cid}/session/live", action="end")
sid = q("SELECT id FROM sessions WHERE campaign_id = ? AND number = 1", (cid,))
if sid:
    r = post(f"/campaign/{cid}/session/{sid[0]['id']}", action="delete", confirm_number="1", rollback="1")
    ok(r.status_code == 302 and (xp(torin), xp(elara)) == (None, 120), f"откат сессии вернул опыт к началу: {xp(torin)}, {xp(elara)}")
    ok(sheet(torin).get("notes") == "записал после награды", "… а заметки игрока остались")
else:
    ok(False, "сессия 1 должна быть в списке")
print("ALL OK")
