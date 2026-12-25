"""Черновик рекапа после «Завершить сессию» собирается из лога. Рекап читают игроки на главной, поэтому в черновик идут только
общие строки: строк «только Мастеру» (хиты и КД врагов) и личных строк игроков (кости хитов на отдыхе) в нём нет (LK-14)."""
import html
import json
import re
from common import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
post = lambda c, url, **data: c.post(url, data={"csrf_token": c.t, **data})      # noqa: E731
page = lambda c, url: html.unescape(c.get(url).get_data(as_text=True))      # noqa: E731

post(gm, f"/campaign/{cid}/session/live", action="start", number="1")
post(gm, f"/campaign/{cid}/note", text="Отряд вошёл в склеп")
enemies = json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])
post(gm, f"/campaign/{cid}/combat", action="start", pc=[torin, elara], enemies=enemies)
secret = q("SELECT text FROM log_entries WHERE gm_only = 1 AND kind = 'combat'")
ok(secret and "КД" in secret[0]["text"], f"начало боя оставило Мастеру строку с хитами и КД врага: {[r['text'] for r in secret]}")
post(gm, f"/campaign/{cid}/combat", action="end")
post(gm, f"/character/{torin}/track", op="damage", n="6")           # ранен: есть что лечить костью хитов
post(gm, f"/campaign/{cid}/rest", kind="short", pc=[str(torin), str(elara)])
rid = q("SELECT id FROM rests WHERE campaign_id = ? AND status = 'open'", (cid,))[0]["id"]
post(pl, f"/rest/{rid}/{torin}", action="add")
post(pl, f"/rest/{rid}/{torin}", action="lock", value="4")
mine = q("SELECT text FROM log_entries WHERE private_to IS NOT NULL AND kind = 'rest'")
ok(mine, f"кость хитов на отдыхе — личная строка игрока: {[r['text'] for r in mine]}")
HIDDEN = [r["text"] for r in secret + mine]

r = post(gm, f"/campaign/{cid}/session/live", action="stop")
ok("draft=1" in r.headers["Location"], "«Завершить сессию» открывает запись сессии с черновиком рекапа")
form = page(gm, r.headers["Location"])
draft = re.search(r'<textarea name="recap"[^>]*>(.*?)</textarea>', form, re.S).group(1)
ok("Отряд вошёл в склеп" in draft and "Бой" in draft, "в черновике — общие строки: заметка, начало и конец боя")
ok(not [t for t in HIDDEN if t in draft], f"строк «только Мастеру» и личных строк в черновике нет: {[t for t in HIDDEN if t in draft]}")
ok("КД" not in draft and "кост" not in draft.lower(), "ни КД врага, ни костей хитов в черновике нет")

sid = q("SELECT id FROM sessions WHERE campaign_id = ? AND number = 1", (cid,))[0]["id"]
post(gm, f"/campaign/{cid}/session/{sid}", number="1", title="Склеп", date="", recap=draft, npcs="")
home = page(pl2, "/")
ok("Отряд вошёл в склеп" in home, "игрок читает сохранённый рекап на главной")
ok(not [t for t in HIDDEN if t in home] and "КД 1" not in home, "и тайных строк в нём нет")
# Мастер может вернуться к черновику позже: правило то же
again = page(gm, f"/campaign/{cid}/session/{sid}?draft=1")
ok(not [t for t in HIDDEN if t in again.split("</textarea>")[0]], "повторный черновик той же сессии — тоже без тайных строк")
print("ALL OK")
