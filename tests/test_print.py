"""Лист героя для печати: открывают владелец и Мастер, чужой игрок — нет; на листе — характеристики, спасброски, навыки, хиты."""
import os
import re

from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
ch = q("SELECT c.id, c.name, u.username FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]
r = pl.get(f"/character/{ch['id']}/print")
html = r.get_data(as_text=True)
ok(r.status_code == 200 and ch["name"] in html, "владелец открывает лист для печати")
ok("Спасброски" in html and "Навыки" in html and "Хиты" in html and 'class="abil"' in html and html.count('class="abil"') == 6, "на листе шесть характеристик, спасброски, навыки, хиты")

# стили: у каждого — свой css, образец на карточке, описание и место в списке панели
P = os.path.join(A.app.static_folder, "print")
js = {n: open(os.path.join(P, n), encoding="utf-8").read() for n in os.listdir(P) if n.endswith(".js")}
order = re.findall(r"'([a-z]+)'", re.search(r"S\.order = \[([^\]]+)\]", js["meta.js"]).group(1))
ok(len(order) == 13 and len(set(order)) == 13, "в списке тринадцать стилей, кроме классического")
for s in order:
    ok(f"/static/print/{s}.css" in html and os.path.exists(os.path.join(P, s + ".css")), f"стиль {s}: css есть и подключён")
    ok(f"M.{s} = {{" in js["meta.js"], f"стиль {s}: есть название, краски и детали")
for s in ["old"] + order:
    ok(f"/static/print/thumbs/{s}.webp" in html and os.path.getsize(os.path.join(P, "thumbs", s + ".webp")) < 40_000, f"стиль {s}: образец на карточке, лёгкий")
for n in js:
    ok(f"/static/print/{n}" in html, f"{n} подключён")
ok(not re.search(r"repeating-linear-gradient\([^;]*\.[0-3]\d*mm", "".join(open(os.path.join(P, s + ".css"), encoding="utf-8").read() for s in order)), "тонкая клетка — линиями: градиент Firefox печатает полосами")
ok('id="cls-sign"' in html and html.count('id="cls-sign"') == 1, "знак класса лежит в странице")
ok('data-act="print"' in html and "window.print()" in js["panel.js"], "есть кнопка печати")
ok(f'data-hero="{ch["id"]}"' in html, "вид листа помнится отдельно для каждого героя")
ok('id="pp-text"' in html and 'data-pe="new"' in html, "владелец правит лист на месте")
ok(gm.get(f"/character/{ch['id']}/print").status_code == 200, "Мастер открывает лист любого героя")
ok(pl2.get(f"/character/{ch['id']}/print").status_code == 403, "чужой игрок лист не открывает")
no_class = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at) SELECT campaign_id, owner_id, 'Без класса', '{}', created_at, updated_at FROM characters WHERE id = ?", (ch["id"],))
r = pl.get(f"/character/{no_class}/print")
ok(r.status_code == 200 and 'id="cls-sign"' in r.get_data(as_text=True), "герой без класса печатается, вместо знака класса — кость")
ok("Печать" in pl.get(f"/character/{ch['id']}").get_data(as_text=True), "на листе героя есть кнопка «Печать»")
print("ALL OK")
