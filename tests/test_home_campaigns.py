"""Вкладка «Кампании» (главная): что видят игрок и Мастер."""
from common import *  # noqa: F401,F403
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
old = x("INSERT INTO campaigns (number, name, status, created_at) VALUES (0, 'Прошлая кампания', 'finished', ?)", (A.now(),))
for n in range(1, 5):
    x("INSERT INTO sessions (campaign_id, number, updated_at, status) VALUES (?, ?, ?, 'finished')", (old, n, A.now()))

# игрок не участвовал в завершённой кампании: только сюжет, без ссылок на отряд и журнал (журнал ему закрыт)
home = pl.get("/").get_data(as_text=True)
part = home[home.index("Прошлая кампания"):]
ok("Вы не участвовали в этой кампании" in part, "пояснение для не участвовавшего")
ok(f"/campaign/{old}/journal" not in home and f"/campaign/{old}/party" not in home, "ссылки на чужие отряд и журнал")
ok(f"/campaign/{cid}/journal" in home, "в своей кампании журнал есть")
ok(pl.get(f"/campaign/{old}/journal").status_code == 403, "журнал чужой кампании закрыт")
# Мастер видит всё
ok(f"/campaign/{old}/party" in gm.get("/").get_data(as_text=True), "Мастеру — отряд любой кампании")
# удаление кампании: с героями — кнопка неактивна и сказано почему; пустую — можно, с числом сессий в вопросе
ed = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok("сначала перенесите их" in ed and "disabled>Удалить кампанию" in ed, "удаление кампании с героями")
x("DELETE FROM characters WHERE campaign_id = ?", (old,))
ed = gm.get(f"/campaign/{old}/edit").get_data(as_text=True)
ok(f"/campaign/{old}/delete" in ed and "вместе с 4 сессиями" in ed, "удаление пустой кампании")
print("OK home campaigns")
print("ALL OK")  # tests/run_all.py ждёт последней строкой ровно «ALL OK»
