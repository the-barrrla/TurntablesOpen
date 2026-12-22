"""Удаление героя Мастером из листа героя: после удаления — назад на вкладку «Персонажи», а не на главную."""
import json

from common import *
import seed  # noqa: F401

gm = client('gm', admin=True, create=False)
pl = client('pl', create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]['id']
data = {"race": "human", "subrace": "standard", "class": "fighter", "background": "soldier", "level": 1, "feats": ["alert"],
        "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}}
gm.post('/character/new', data={'csrf_token': gm.t, 'name': 'На удаление', 'campaign_id': cid, 'data': json.dumps(data)})
hid = q("SELECT id FROM characters WHERE name='На удаление'")[0]['id']

ok(pl.post(f'/character/{hid}/delete', data={'csrf_token': pl.t}).status_code == 403, 'игрок героя удалить не может')
r = gm.post(f'/character/{hid}/delete', data={'csrf_token': gm.t})
ok(r.status_code == 302 and r.headers['Location'].endswith('/characters/my'), 'после удаления — на вкладку «Персонажи»')
ok(q("SELECT COUNT(*) c FROM characters WHERE id=?", (hid,))[0]['c'] == 0, 'герой удалён из базы')
page = gm.get(r.headers['Location']).get_data(as_text=True)
ok('Персонаж «На удаление» удалён.' in page, 'на вкладке «Персонажи» видно сообщение об удалении')
print("ALL OK")
