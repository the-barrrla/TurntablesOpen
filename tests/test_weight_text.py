"""Вес пишется одним способом (VT-07): «219 фнт.», а не «219.0»; дробь через запятую — «4,5». Раньше каждое место выводило число
по-своему: на листе «219.0 фнт.», на печатном листе «Кольчуга 55.0», в добыче «(0.5 за шт.)», в справочнике «Дубинка 2.0 фнт.»,
а дротик в четверть фунта округлялся до «0.2». Способ один — turntables/inventory.py: weight_text, в шаблонах фильтр wt."""
import glob
import html as H
import os
import re

from common import *
import seed

from turntables import inventory as I
from turntables import magic_items as M

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
words = lambda page: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<script\b.*?</script>", " ", page, flags=re.S))))

# ---------------------------------------------------------------- сам способ
for w, text in ((219.0, "219"), (4.5, "4,5"), (0.25, "0,25"), (0, "0"), (None, "0"), (55, "55"), (2.999, "3"), (0.333, "0,33"), (1234567.0, "1234567"),
                (70.10000000000001, "70,1"), ("3.50", "3,5")):
    ok(I.weight_text(w) == text, f"{w!r} → «{I.weight_text(w)}», ждали «{text}»")

# ---------------------------------------------------------------- лист героя, печатный лист, сводка в «Отряде»
x("UPDATE campaigns SET weight_show = 1, weight_warn = 1 WHERE id = ?", (cid,))
x("DELETE FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (torin,))
for name, qty, w in (("Кольчуга", 1, 55), ("Мешок камней", 1, 90), ("Бочонок эля", 2, 35), ("Зелье лечения", 3, 0.5), ("Наковальня", 1, 400)):
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, 'gear', ?, ?, '{}', 0, ?)", (torin, name, qty, w, A.now()))
raw = pl.get(f"/character/{torin}").get_data(as_text=True)
page = words(raw)
ok("616,5 фнт." in page and "616.5" not in page, "лист: общий вес «616,5 фнт.» — через запятую")
note = re.search(r'<p class="warn inv-over-note">(.*?)</p>', raw, re.S)[1]
ok("Перегруз: герой несёт 616,5 фнт., а может нести" in H.unescape(re.sub(r"<[^>]+>", "", note)), "плашка перегруза — тем же числом")
ok(re.search(r"</svg>\s*<span>Перегруз.*</span>\s*$", note, re.S), "текст плашки — одним куском: строка не рвётся на части с промежутками вокруг чисел")
x("UPDATE items SET qty = 2 WHERE owner_id = ? AND name = 'Зелье лечения'", (torin,))
page = words(pl.get(f"/character/{torin}").get_data(as_text=True))
ok("616 фнт." in page and "616.0" not in page, "целый вес — «616 фнт.», без «.0»")
sheet = pl.get(f"/character/{torin}/print")
paper = words(sheet.get_data(as_text=True))
sheet.close()
ok(all(s in paper for s in ("Кольчуга 55 ", "Мешок камней 90 ", "Бочонок эля ×2 70 ", "Зелье лечения ×2 1 ")) and "55.0" not in paper and "70.0" not in paper,
   f"печатный лист: «Кольчуга 55», «Бочонок эля ×2 70» — {paper[paper.find('Кольчуга'):][:120]}")
x("UPDATE items SET qty = 3 WHERE owner_id = ? AND name = 'Зелье лечения'", (torin,))
sheet = pl.get(f"/character/{torin}/print")
paper = words(sheet.get_data(as_text=True))
sheet.close()
ok("Зелье лечения ×3 1,5 " in paper, "дробный вес на бумаге — «1,5»")
party = pl.get(f"/campaign/{cid}/party?char={torin}").get_data(as_text=True)
ok("Вес <b>616,5</b>" in party and "несёт 616,5 фнт." in party, "сводка героя в «Отряде»: «Вес 616,5» и в подсказке то же")

# ---------------------------------------------------------------- общая добыча
for name, qty, w in (("Кольчуга", 1, 55), ("Зелье лечения", 3, 0.5)):
    x("INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, 'gear', ?, ?, '{}', ?)", (cid, name, qty, w, A.now()))
loot = words(gm.get(f"/campaign/{cid}/party?tab=loot").get_data(as_text=True))
ok("56,5 фнт." in loot and "55 фнт." in loot and "1,5 фнт. (0,5 за шт.)" in loot and "55.0" not in loot and "0.5 за шт" not in loot,
   "добыча: «55 фнт.», «1,5 фнт. (0,5 за шт.)», всего «56,5 фнт.»")

# ---------------------------------------------------------------- справочник и карточка снаряжения
for sec, rid, text in (("weapons", "club", "2 фнт."), ("weapons", "dart", "0,25 фнт."), ("armor", "leather-armor", "10 фнт."), ("gear", "potion-healing", "0,5 фнт.")):
    rec = words(gm.get(f"/ref/{sec}/{rid}?frag=1").get_data(as_text=True))
    ok(f"Вес {text}" in rec, f"справочник, {rid}: «Вес {text}» — {rec[rec.find('Вес'):][:40]}")
card = words(gm.get("/equipment/club").get_data(as_text=True))
ok("Вес: 2 фнт." in card, f"карточка снаряжения: «Вес: 2 фнт.» — {card[card.find('Вес:'):][:30]}")
recs = [r for r in (I.MAGIC.values() if isinstance(I.MAGIC, dict) else I.MAGIC) if isinstance(r, dict) and r.get("weight")]
whole, frac = next(r for r in recs if not r["weight"] % 1), next((r for r in recs if r["weight"] % 1), None)
ok(dict(M.facts(whole)).get("Вес") == f"{int(whole['weight'])} фнт.", f"магический предмет ({whole['name']}): «{dict(M.facts(whole)).get('Вес')}» — без «.0»")
ok(frac is None or dict(M.facts(frac)).get("Вес") == str(frac["weight"]).replace(".", ",") + " фнт.", "и дробный вес у него — через запятую")

# ---------------------------------------------------------------- сторож: в шаблонах вес выводится только через фильтр
bad = []
for path in glob.glob(os.path.join(os.path.dirname(os.path.abspath(A.__file__)), "templates", "*.html")):
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        for expr in re.findall(r"\{\{(.*?)\}\}", line):
            if re.search(r"\bweight\b|\bns\.w\b", expr) and "|wt" not in expr and "tojson" not in expr and "appearance" not in expr \
                    and "фнт" in line[line.find(expr):][:len(expr) + 40]:
                bad.append(f"{os.path.basename(path)}:{n}: {expr.strip()[:70]}")
ok(not bad, f"вес перед «фнт.» в шаблонах идёт через фильтр wt: {bad}")
print("ALL OK")
