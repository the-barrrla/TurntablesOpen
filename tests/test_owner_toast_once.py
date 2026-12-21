"""Одно уведомление владельцу героя за одно действие Мастера (app.py, notify_owner): своё уведомление действия
(«из общей добычи: …», «выдано: …») не дублируется пересказом строки лога («Торин получает из добычи …»),
в каком бы порядке они ни шли; уведомления о разных действиях по-прежнему приходят каждое."""
import json

from werkzeug.datastructures import MultiDict

from common import *
import seed
from turntables import inventory as I

gm, pl = client('gm', admin=True, create=False), client('pl', create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]['id']
me = q("SELECT id FROM users WHERE username='pl'")[0]['id']


def toasts():
    return [r['text'] for r in q('SELECT text FROM toasts WHERE user_id=? ORDER BY id', (me,))]


def loot(name):
    nm, kind, qty, w, data = I.clean_item(MultiDict(I.catalog_form(name)))
    return x('INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
             (cid, nm, kind, 1, w, json.dumps(data, ensure_ascii=False), A.now()))


# своё уведомление раньше строки лога: «Отдать» из сундука
x('DELETE FROM toasts')
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'give', 'lid': str(loot('Набор путешественника')), 'chid': str(torin)})
t = toasts()
ok(len(t) == 1 and 'из общей добычи: «Набор путешественника»' in t[0] and 'Распаковать' in t[0], 'Мастер отдал вещь из сундука — одно уведомление, с подсказкой про набор')

# «Выдать герою» — тоже одно
x('DELETE FROM toasts')
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'gift', 'chid': str(torin), 'row': ['1'], 'r1_name': 'Факел', 'r1_qty': '3', 'c_gp': '5'})
t = toasts()
ok(len(t) == 1 and t[0].startswith('Мастер изменил — выдано: «Факел» ×3'), '«Выдать герою» — одно уведомление «выдано: …»')

# строка лога раньше своего уведомления: Мастер кладёт вещь героя в общую добычу
x('DELETE FROM toasts')
iid = q("SELECT id, qty FROM items WHERE owner_kind='pc' AND owner_id=? AND name='Факел'", (torin,))[0]
gm.post(f'/item/{iid["id"]}/deposit', data={'csrf_token': gm.t, 'qty': '1', 'expected_qty': str(iid['qty'])})
t = [s for s in toasts() if 'новые находки' not in s]        # «В общей добыче новые находки» — всем, это другое
ok(len(t) == 1 and 'в общую добычу положено «Факел»' in t[0], 'Мастер положил вещь героя в добычу — одно уведомление о герое')

# только строка лога — уведомление остаётся
x('DELETE FROM toasts')
pack = q("SELECT id FROM items WHERE owner_kind='pc' AND owner_id=? AND name='Набор путешественника'", (torin,))[0]['id']
gm.post(f'/item/{pack}/unpack', data={'csrf_token': gm.t})
t = toasts()
ok(len(t) == 1 and 'разложен' in t[0], 'действие без своего уведомления — уведомление по строке лога, как раньше')

# разные действия — разные уведомления
x('DELETE FROM toasts')
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'give', 'lid': str(loot('Свеча')), 'chid': str(torin)})
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'give', 'lid': str(loot('Мел')), 'chid': str(torin)})
ok(len(toasts()) == 2, 'два действия подряд — два уведомления')

# свои действия игроку не уведомляются
x('DELETE FROM toasts')
pl.post(f'/campaign/{cid}/loot', data={'csrf_token': pl.t, 'action': 'take', 'lid': str(loot('Мел')), 'chid': str(torin)})
ok(toasts() == [], 'игрок забрал сам — без уведомления себе')

print('ALL OK')
