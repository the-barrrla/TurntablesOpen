"""Лист героя для печати: открывают владелец и Мастер, чужой игрок — нет; на листе — характеристики, спасброски, навыки, хиты."""
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
ch = q("SELECT c.id, c.name, u.username FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]
r = pl.get(f"/character/{ch['id']}/print")
html = r.get_data(as_text=True)
ok(r.status_code == 200 and ch["name"] in html, "владелец открывает лист для печати")
ok("Спасброски" in html and "Навыки" in html and "Хиты" in html and 'class="abil"' in html and html.count('class="abil"') == 6, "на листе шесть характеристик, спасброски, навыки, хиты")
ok('data-opt="style"' in html and 'data-opt="orn"' in html and "window.print()" in html, "есть выбор бумаги и орнамента и кнопка печати")
ok(gm.get(f"/character/{ch['id']}/print").status_code == 200, "Мастер открывает лист любого героя")
ok(pl2.get(f"/character/{ch['id']}/print").status_code == 403, "чужой игрок лист не открывает")
ok("Печать" in pl.get(f"/character/{ch['id']}").get_data(as_text=True), "на листе героя есть кнопка «Печать»")
print("ALL OK")
