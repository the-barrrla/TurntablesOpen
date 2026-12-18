"""Общая добыча: несколько предметов и деньги за раз, счёт «кто сколько получил» в медных, отмена."""
import json
from common import *
import seed

gm = client('gm', admin=True, create=False)
cid = seed.cid
url = f'/campaign/{cid}/loot'

r = gm.post(url, data={'csrf_token': gm.t, 'action': 'add', 'row': ['1', '2', '3'],
                       'r1_name': 'Длинный меч', 'r1_qty': '2',
                       'r2_name': 'Рубин', 'r2_kind': 'treasure', 'r2_qty': '3', 'r2_weight': '0,1', 'r2_notes': 'с трещинкой', 'r2_magic': '1',
                       'r3_name': '', 'c_gp': '3', 'c_ep': '2'})
ok(r.status_code == 302, 'добавление нескольких предметов')
rows = {x['name']: x for x in q('SELECT * FROM loot WHERE campaign_id=?', (cid,))}
ok(set(rows) >= {'Длинный меч', 'Рубин'} and 'Длинный меч' in rows and rows['Длинный меч']['qty'] == 2 and rows['Длинный меч']['kind'] == 'weapon', 'меч из справочника, ×2')
ok(rows['Рубин']['qty'] == 3 and abs(rows['Рубин']['weight'] - 0.1) < 1e-9 and json.loads(rows['Рубин']['data'])['magic'], 'свой предмет: вид, вес, магия')
coins = json.loads(q('SELECT data FROM loot_coins WHERE campaign_id=?', (cid,))[0]['data'])
ok(coins['gp'] == 3 and coins['ep'] == 2, 'деньги добавлены в том же окне')

ok(gm.post(url, data={'csrf_token': gm.t, 'action': 'add', 'row': ['1'], 'r1_name': ' '}).status_code == 302, 'пустая форма')
alive = [x['id'] for x in q("SELECT id FROM characters WHERE campaign_id=? AND status='alive'", (cid,))][:2]
r = gm.post(url, data={'csrf_token': gm.t, 'action': 'split', 'chid': [str(i) for i in alive]})
ok(r.status_code == 302, 'делёж поровну')
got = {int(k): v for k, v in json.loads(q('SELECT data FROM loot_coins WHERE campaign_id=?', (cid,))[0]['data']).get('got', {}).items()}
ok(len(alive) == 2 and got.get(alive[0]) == got.get(alive[1]) == 200, f'каждому записано 200 мм: {got}')
page = gm.get(f'/campaign/{cid}/party').get_data(as_text=True)
ok('Получено из добычи' in page and 'title="200 мм"' in page, 'счёт видно на странице')


# Выдача сразу одному герою, минуя общий сундук
hero = alive[0]
pool_before = q('SELECT COUNT(*) n FROM loot WHERE campaign_id=?', (cid,))[0]['n']
r = gm.post(url, data={'csrf_token': gm.t, 'action': 'gift', 'chid': str(hero), 'row': ['1'], 'r1_name': 'Короткий меч', 'r1_qty': '2', 'c_gp': '5'})
ok(r.status_code == 302, 'выдача герою')
mine = q("SELECT * FROM items WHERE owner_kind='pc' AND owner_id=? AND name='Короткий меч'", (hero,))
ok(mine and mine[0]['qty'] == 2, 'предмет сразу в инвентаре героя')
ok(q('SELECT COUNT(*) n FROM loot WHERE campaign_id=?', (cid,))[0]['n'] == pool_before, 'общий сундук не тронут')
ok(gm.post(url, data={'csrf_token': gm.t, 'action': 'gift', 'row': ['1'], 'r1_name': 'Рубин'}).status_code == 302, 'без героя — отказ без падения')
print("ALL OK")
