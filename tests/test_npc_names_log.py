"""Имя НПС, которое Мастер игрокам не открывал, в общие строки лога не попадает (NS-03): «Бой начат» со страницы «Отряд»
и «тратит реакцию». Открытого НПС называют как есть; Мастеру неназванные перечислены отдельной строкой."""
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
from vtt_util import P

gm = client("gm", admin=True, create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]


def npc(name, listed, revealed):
    return x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, companion, created_at, updated_at) VALUES (?, ?, '{\"hp\": \"20\", \"ac\": \"12\"}', ?, ?, 1, ?, ?)",
             (cid, name, revealed, listed, A.now(), A.now()))


def lines(gm_only):
    return " | ".join(r["text"] for r in q("SELECT text FROM log_entries WHERE gm_only = ? ORDER BY id", (gm_only,)))


zorg, mara, ragnar = npc("Зорг-Тайный", 0, "[]"), npc("Мара-Безымянная", 1, "[]"), npc("Рагнар", 1, '["name"]')
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "npc": [zorg, mara, ragnar]})
pub, own = lines(0), lines(1)
ok("⚔ Бой начат: Торин, Рагнар" in pub, f"в общей строке «Бой начат» — герои и НПС, которых игроки знают по имени: {pub}")
ok("Зорг-Тайный" not in pub and "Мара-Безымянная" not in pub, "НПС, чьего имени игроки не знают, в общей строке нет")
ok("Зорг-Тайный" in own and "Мара-Безымянная" in own and "Рагнар" not in own, f"Мастеру они названы отдельной строкой: {own}")

rows = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants")}
for name in ("Зорг-Тайный", "Мара-Безымянная", "Рагнар"):
    P(gm, f"/campaign/{cid}/combat/econ", cb=str(rows[name]), slot="reaction")
pub = lines(0)
ok("Рагнар тратит реакцию" in pub and pub.count("??? тратит реакцию") == 2 and "Зорг-Тайный" not in pub and "Мара-Безымянная" not in pub,
   f"«тратит реакцию»: неназванный НПС — «???», как в остальных строках боя: {pub}")
print("ALL OK")
