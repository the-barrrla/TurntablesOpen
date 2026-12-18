from common import *
import seed  # noqa: F401
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
h = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok('id="party-tabs"' in h and 'data-tab="Герой"' in h and 'data-tab="Бой"' in h, "вкладки и разделы у игрока")
ok("Бой не идёт" in h and "В сцене никого" in h, "пустой бой и сцена у игрока — с подсказкой")
ok("data-compact" in h and "trk-side" in h and "inspo-star" in h, "компактный режим героя (вдохновение видно и в нём)")
h = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Начать бой" in h and "В сцене никого" in h and 'data-tab="Герой"' not in h, "у Мастера — своё пустое состояние, без «Героя»")
gm.post(f"/campaign/{cid}/note", data={"csrf_token": gm.t, "text": "Торин нашёл сундук"})
gm.post(f"/campaign/{cid}/note", data={"csrf_token": gm.t, "text": "Элара читает свиток"})
h = gm.get(f"/campaign/{cid}/log?session=all").get_data(as_text=True)
ok(h.index("Элара читает свиток") < h.index("Торин нашёл сундук"), "полный лог показывает новые записи сверху")
# фильтры работают сразу (10.15): на странице все строки сессии, не подходящие под фильтр из адреса — скрыты
import re as _re
def row_hidden(h, text):
    m = _re.search(r'<li id="e\d+"([^>]*)>(?:(?!</li>).)*?' + _re.escape(text), h, _re.S)
    return m and " hidden" in m.group(1)
h = gm.get(f"/campaign/{cid}/log?session=all&who=Торин").get_data(as_text=True)
ok(row_hidden(h, "Торин нашёл сундук") is False and row_hidden(h, "Элара читает свиток") and "Найдено строк: <b>1</b>" in h, "фильтр «Кто»")
h = gm.get(f"/campaign/{cid}/log?session=all&kind=note&q=свиток").get_data(as_text=True)
ok(row_hidden(h, "Элара читает свиток") is False and row_hidden(h, "Торин нашёл сундук"), "фильтр по виду и тексту")
ok('data-log-kind="note"' in h and 'data-log-who="Торин"' in h and "data-log-export" in h, "чипы и «Кто» — для фильтра без перезагрузки")
t = gm.get(f"/campaign/{cid}/log.txt?session=all&who=Элара").get_data(as_text=True)
ok("свиток" in t and "сундук" not in t and "фильтр: Элара" in t, "выгрузка учитывает фильтр")
party_url = f"/campaign/{cid}/party"
description_url = party_url + "/description"
hero_id = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]

# «Отряд» — один вид у всех
for who in (pl, gm):
    h = who.get(party_url).get_data(as_text=True)
    ok('class="container party-page"' in h and 'data-tab="Отряд и сцена"' in h and 'id="combat-wrap"' in h and "Бой не идёт." in h
       and "party-layout-switch" not in h and "Классическая" not in h, "один вид «Отряда», без переключателя")
ok("Бой не идёт." in pl.get(f"/campaign/{cid}/combat").get_data(as_text=True), "фрагмент боя — в том же виде")
ok(pl.post(party_url + "/layout", data={"csrf_token": pl.t, "layout": "redesign"}).status_code in (404, 405), "старого переключателя вида больше нет")

ok(pl.post(description_url, data={"csrf_token": pl.t, "description": "Чужая правка"}).status_code == 403,
   "игрок не может изменить описание")
ok(gm.post(description_url, data={"csrf_token": gm.t, "description": "  Отряд   у маяка "}).status_code == 302,
   "Мастер сохраняет описание кампании")
ok('<p class="party-description">Отряд у маяка</p>' in pl.get(party_url).get_data(as_text=True),
   "игрок видит сохранённое описание")
gm.post(description_url, data={"csrf_token": gm.t, "description": " "})
ok('class="party-description"' not in pl.get(party_url).get_data(as_text=True), "пустое описание скрыто")

print("ALL OK")
