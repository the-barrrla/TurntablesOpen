"""Перенос из инвентаря: сохранность, права, повторные запросы и отмена."""
import json
from concurrent.futures import ThreadPoolExecutor
from common import *
import seed

gm, pl, pl2 = client('gm', admin=True, create=False), client('pl', create=False), client('pl2', create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]['id']
details = {'srd': 'longsword', 'damage': '1к8', 'versatile': '1к10', 'magic': True, 'magic_bonus': 2,
           'attunement': True, 'attuned': True, 'equipped': True, 'proficient': True,
           'notes': 'Именной меч', 'custom': {'runes': 3}}


def item(qty=3, owner_kind='pc'):
    return x('INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
             (owner_kind, torin, 'Меч испытания', 'weapon', qty, 3, json.dumps(details), 4, A.now()))


def deposit(c, iid, qty, expected=3):
    return c.post(f'/item/{iid}/deposit', data={'csrf_token': c.t, 'qty': qty, 'expected_qty': expected})


iid = item()
before = q('SELECT * FROM items WHERE id=?', (iid,))[0]
ok(deposit(pl2, iid, 1).status_code == 403, 'чужой герой: отказ')
ok(pl.post(f'/item/{iid}/deposit', data={'qty': 1, 'expected_qty': 3}).status_code == 400, 'нужен CSRF')
for bad in ('', 'bad', '1.5', 0, -1, 4, '999999999999999999999999'):
    ok(deposit(pl, iid, bad).status_code == 400, f'неверное количество {bad!r}: отказ')
ok(not q('SELECT * FROM loot'), 'неверные запросы не создают добычу')
ok(deposit(pl, iid, 1, expected=2).status_code == 400, 'устаревшая форма: отказ')
ok(deposit(pl, iid, 2).status_code == 302, 'владелец передаёт часть без запущенной сессии')
remaining = q('SELECT * FROM items WHERE id=?', (iid,))[0]
loot = q('SELECT * FROM loot')[0]
data = json.loads(loot['data'])
ok(remaining['qty'] == 1 and remaining['data'] == before['data'], 'у остатка сохранены экипировка, настройка и свойства')
ok(loot['qty'] == 2 and loot['campaign_id'] == cid and loot['weight'] == 3, 'правильное количество, вес и кампания')
ok(not data['equipped'] and not data['attuned'] and not data['proficient'], 'нет чужой экипировки, настройки и владения')
ok(all(data[k] == details[k] for k in details if k not in ('equipped', 'attuned', 'proficient')), 'все свойства и дополнительные поля сохранены')
ok(deposit(pl, iid, 2).status_code == 400 and len(q('SELECT * FROM loot')) == 1, 'повторный запрос не дублирует добычу')
ok('в общую добычу положено' in q('SELECT text FROM log_entries ORDER BY id DESC LIMIT 1')[0]['text'], 'есть запись в журнале')
gm.post(f'/campaign/{cid}/undo', data={'csrf_token': gm.t})
ok(q('SELECT * FROM items WHERE id=?', (iid,))[0] == before and not q('SELECT * FROM loot'), 'отмена частичного переноса восстанавливает обе стороны')
ok(deposit(gm, iid, 3).status_code == 302 and not q('SELECT * FROM items WHERE id=?', (iid,)), 'Мастер передаёт весь предмет')
ok(any('в общую добычу положено' in r['text'] for r in q('SELECT text FROM toasts')), 'владельцу отправлено уведомление')
gm.post(f'/campaign/{cid}/undo', data={'csrf_token': gm.t})
ok(q('SELECT * FROM items WHERE id=?', (iid,))[0] == before and not q('SELECT * FROM loot'), 'отмена полного переноса восстанавливает исходный id, сортировку и свойства')
ok(deposit(pl, item(0), 1, 0).status_code == 400, 'нельзя передать пустой остаток')
ok(deposit(pl, item(owner_kind='npc'), 1).status_code == 404, 'маршрут только для инвентаря героев')
ok(deposit(pl, 999999, 1).status_code == 404, 'несуществующий предмет')

# Два отдельных подключения одновременно видят один исходный остаток.
other = client('pl', create=False)
iid = item(1)
with ThreadPoolExecutor(2) as pool:
    codes = list(pool.map(lambda c: deposit(c, iid, 1, 1).status_code, [pl, other]))
ok(sorted(codes) == [302, 404] and len(q('SELECT * FROM loot')) == 1, 'два одновременных переноса не создают копию')
ok(not q('PRAGMA foreign_key_check'), 'внешние ключи целы')
print('ALL OK')
