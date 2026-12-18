"""Бестиарий: опасность «от–до» ползунком, сортировка, страница монстра с быстрыми цифрами,
«Добавить в бой» в текущую кампанию и удаление своего врага удержанием."""
import json
import re
from urllib.parse import unquote
from common import *
import seed  # noqa: F401  (Мастер gm, игрок pl, текущая кампания)
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]

h = gm.get("/bestiary?cr_min=2&cr_max=4&sort=hp-desc").get_data(as_text=True)
ok("data-bf-range" in h and 'data-bf-lo' in h and 'value="5"' in h and 'value="7"' in h and 'class="seg bf-cr"' not in h,
   "опасность — ползунок «от–до» по шагам 0, 1/8 … 30; значения из адреса стоят на месте")
ok('data-sort="hp" aria-pressed="true"' in h and "↓" in h and 'data-hp="' in h, "сортировка: по хитам в обратную сторону из адреса")

h = gm.get("/bestiary/m/srd:goblin").get_data(as_text=True)
ok('class="mq-nums"' in h and "50 опыта" in h and "Пасс. восп." in h, "у монстра справа — быстрые цифры")
m = re.search(r'data-mq-go href="([^"]+)"', h)
ok(m and f"/campaign/{cid}/party?enemies=" in m.group(1) and "Начать бой с ним" in h,
   "боя нет — «Начать бой с ним» ведёт в «Отряд» с врагом в очереди окна начала боя")
ok(m and json.loads(unquote(m.group(1).split("enemies=")[1].split("#")[0].replace("&#34;", '"'))) == [{"enemy_pick": "Гоблин", "enemy_count": "1"}],
   "в очереди — гоблин, по одному (число меняет «Сколько»)")

# идёт бой — «Добавить в бой» открывает окно «+ Враги»
x("INSERT INTO combats (campaign_id, updated_at, started_at) VALUES (?, ?, ?)", (cid, A.now(), A.now()))
h = gm.get("/bestiary/m/srd:goblin").get_data(as_text=True)
ok("add_enemies=" in h and "Добавить в бой" in h, "в бою — «Добавить в бой» (окно «+ Враги» в «Отряде»)")

# свой враг: «Удалить» — в «⋯» и только удержанием, без окна «Вы уверены?»
mid = x("INSERT INTO monsters (name, data, created_at, updated_at) VALUES (?, ?, ?, ?)",
        ("Болотный тролль", json.dumps({"cr": "5", "hp": 84, "ac": 15}, ensure_ascii=False), A.now(), A.now()))
h = gm.get(f"/bestiary/m/my:{mid}").get_data(as_text=True)
ok("sheet-more" in h and "data-hold" in h and not re.search(r'<form[^>]*bestiary/my/\d+/delete[^>]*data-sure', h) and "Болотный тролль ★" in h, "своего — удалить удержанием в «⋯»")
ok(pl.get("/bestiary/m/srd:goblin").status_code == 403, "игроку бестиарий закрыт по-прежнему")
print("ALL OK")
