"""Начало идущей сессии: сегодня — только время, а если уже новый день — ещё и дата. У Мастера на «Отряде» и на главной, у игрока на «Отряде»."""
import re
from datetime import datetime, timedelta
from common import *
import seed

gm, pl, cid = client("gm", admin=True, create=False), client("pl", create=False), seed.cid
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "7"})
NOW = datetime.now()
MON = A.MONTHS_SHORT


def plain(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))


def seen(start):
    x("UPDATE sessions SET started_at = ? WHERE status = 'running'", (start.strftime("%Y-%m-%d %H:%M:%S"),))
    party = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
    head = party.split('class="gm-session', 1)[1]
    return plain('<i class="' + head.split("<div", 1)[0]), plain(pl.get(f"/campaign/{cid}/party").get_data(as_text=True)), plain(gm.get("/").get_data(as_text=True)), head.split(">", 1)[0]


today = NOW.replace(hour=0, minute=0, second=5)
g, p, h, cls = seen(today)
ok("Идёт сессия 7 · с 00:00" in g and "day" not in cls, f"началась сегодня — только время: {g[:60]}")
ok("Сессия 7 · идёт с 00:00" in p and "Сессия 7 идёт с 00:00" in h, "у игрока и на главной тоже только время")

last = today - timedelta(seconds=6)          # 23:59:59 вчера: дата появляется сразу после полуночи
day = f"{last.day} {MON[last.month - 1]}" + ("" if last.year == NOW.year else f" {last.year}")
g, p, h, cls = seen(last)
ok(f"Идёт сессия 7 · с {day}, 23:59" in g and " day" in cls, f"началась вчера — с датой: {g[:60]}")
ok(f"идёт с {day}, 23:59" in p and f"идёт с {day}, 23:59" in h, "дату видят и игрок, и главная")

ok(A.since_dt(f"{NOW.year - 1}-12-31 21:40:00") == f"31 дек {NOW.year - 1}, 21:40", "другой год — с годом")
ok(A.since_dt("") == "" and A.since_dt(None) == "", "нет начала — пусто, без ошибки")
print("OK session_since")
