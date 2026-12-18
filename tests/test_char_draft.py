"""Черновик нового героя: автосохранение по ходу, возврат на странице создания, удаление и очистка после создания героя."""
import json
import re
from common import *
import seed

pl = client('pl', create=False)
gm = client('gm', admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]['id']
uid = q("SELECT id FROM users WHERE username='pl'")[0]['id']


ftag = lambda html: re.search(r'<form[^>]*id="charform"[^>]*>', html).group(0)


def save(c, payload):
    return c.post('/character/draft', data={'csrf_token': c.t, 'payload': json.dumps(payload)})


page = pl.get('/character/new').get_data(as_text=True)
ok('data-autosave' in ftag(page) and 'id="cancel-char"' in page and 'id="draft-dialog"' in page, 'страница создания: автосохранение и окно «Отмена»')
ok('id="draft-note"' in page and 'draft-note" hidden' in page.replace('id="draft-note"', 'draft-note"'), 'без черновика плашка «продолжаем» скрыта')
ok('data-autosave' not in ftag(gm.get(f"/character/{q('SELECT id FROM characters LIMIT 1')[0]['id']}/edit").get_data(as_text=True)),
   'у существующего героя автосохранения черновика нет')

st = {"race": "human", "class": "fighter", "level": 1, "feats": ["alert"], "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}}
r = save(pl, {"ts": 1000, "name": "Недописанный", "campaign_id": cid, "portrait": True, "st": st})
ok(r.status_code == 200 and r.get_json()['ok'], 'черновик сохраняется')
row = q("SELECT * FROM character_drafts WHERE owner_id=?", (uid,))
ok(len(row) == 1 and row[0]['name'] == 'Недописанный' and row[0]['campaign_id'] == cid, 'в базе один черновик с именем и кампанией')
ok(q("SELECT COUNT(*) c FROM characters WHERE name='Недописанный'")[0]['c'] == 0, 'героем он не становится')

st['class'] = 'wizard'
save(pl, {"ts": 2000, "name": "Недописанный Маг", "campaign_id": cid, "st": st})
ok(q("SELECT COUNT(*) c FROM character_drafts WHERE owner_id=?", (uid,))[0]['c'] == 1, 'повторное сохранение заменяет черновик, а не плодит новые')

page = pl.get('/character/new').get_data(as_text=True)
ok('value="Недописанный Маг"' in page and '"class": "wizard"' in page.replace('"class":"wizard"', '"class": "wizard"'), 'страница создания возвращает имя и выбранное')
ok('Продолжаем с того места' in page, 'показана плашка «продолжаем»')
ok('"ts": 2000' in page.replace('"ts":2000', '"ts": 2000'), 'странице передана метка времени черновика')
ok('Недописанный Маг' in pl.get('/characters/my').get_data(as_text=True) and 'Продолжить' in pl.get('/characters/my').get_data(as_text=True),
   'в «Мои персонажи» есть карточка черновика')
ok(q("SELECT COUNT(*) c FROM character_drafts WHERE owner_id != ?", (uid,))[0]['c'] == 0, 'чужого черновика нет')

# чужой черновик не виден другому игроку / мастеру
ok('Недописанный Маг' not in gm.get('/character/new').get_data(as_text=True), 'Мастер чужой черновик не видит')

# повреждённое и слишком большое отвергаются
ok(pl.post('/character/draft', data={'csrf_token': pl.t, 'payload': 'не json'}).status_code == 400, 'повреждённый черновик отвергнут')
ok(pl.post('/character/draft', data={'csrf_token': pl.t, 'payload': json.dumps({"name": "x"})}).status_code == 400, 'черновик без состояния отвергнут')
ok(pl.post('/character/draft', data={'csrf_token': pl.t, 'payload': 'x' * 400_001}).status_code == 413, 'огромный черновик отвергнут')
ok(pl.post('/character/draft', data={'payload': '{}'}).status_code == 400, 'без CSRF-токена черновик не принимается')

# создание героя убирает черновик
data = {"race": "human", "subrace": "standard", "class": "fighter", "background": "soldier", "level": 1, "feats": ["alert"],
        "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}}
r = pl.post('/character/new', data={'csrf_token': pl.t, 'name': '', 'campaign_id': cid, 'data': json.dumps(data)})
ok(q("SELECT COUNT(*) c FROM character_drafts WHERE owner_id=?", (uid,))[0]['c'] == 1, 'неудачная попытка создать (без имени) черновик не стирает')
r = pl.post('/character/new', data={'csrf_token': pl.t, 'name': 'Готовый', 'campaign_id': cid, 'data': json.dumps(data)})
ok(r.status_code == 302 and q("SELECT COUNT(*) c FROM characters WHERE name='Готовый'")[0]['c'] == 1, 'герой создан')
ok(q("SELECT COUNT(*) c FROM character_drafts WHERE owner_id=?", (uid,))[0]['c'] == 0, 'после создания героя черновик удалён')
ok('Продолжаем с того места' not in pl.get('/character/new').get_data(as_text=True), 'новая страница создания — чистая')

# удаление: из окна «Отмена» (fetch) и с карточки
save(pl, {"ts": 3000, "name": "Второй", "campaign_id": cid, "st": st})
r = pl.post('/character/draft/delete', data={'csrf_token': pl.t, 'json': '1'})
ok(r.get_json()['ok'] and q("SELECT COUNT(*) c FROM character_drafts WHERE owner_id=?", (uid,))[0]['c'] == 0, 'черновик удаляется из окна «Отмена»')
save(pl, {"ts": 4000, "name": "Третий", "campaign_id": cid, "st": st})
r = pl.post('/character/draft/delete', data={'csrf_token': pl.t})
ok(r.status_code == 302 and q("SELECT COUNT(*) c FROM character_drafts WHERE owner_id=?", (uid,))[0]['c'] == 0, 'черновик удаляется с карточки в «Моих персонажах»')

# Мастер: черновик помнит и игрока-владельца, и статус
save(gm, {"ts": 5000, "name": "Мастерский", "campaign_id": cid, "owner_id": str(uid), "status": "dead", "st": st})
page = gm.get('/character/new').get_data(as_text=True)
ok('value="Мастерский"' in page and f'<option value="{uid}" selected>' in page and '<option value="dead" selected>' in page, 'у Мастера вернулись игрок и статус')
# портрет черновика лежит на сайте отдельным файлом
import io, os
from PIL import Image
def png():
    b = io.BytesIO(); Image.new('RGB', (300, 200), (200, 30, 30)).save(b, 'PNG'); b.seek(0); return b
pdir = os.path.join(A.PORTRAIT_DIR, f'draft-{uid}.orig.webp')
ok(pl.get('/character/draft/portrait').status_code == 404, 'без портрета черновика файла нет')
r = pl.post('/character/draft/portrait', data={'csrf_token': pl.t, 'portrait': (png(), 'a.png')}, content_type='multipart/form-data')
ok(r.status_code == 200 and os.path.isfile(pdir), 'портрет черновика загружен на сайт')
img = pl.get('/character/draft/portrait')
ok(img.status_code == 200 and img.mimetype == 'image/webp' and Image.open(io.BytesIO(img.data)).size == (300, 200), 'портрет отдаётся обратно целиком (без обрезки)')
img.close()
ok(gm.get('/character/draft/portrait').status_code == 404, 'чужой портрет черновика не виден')
bad = pl.post('/character/draft/portrait', data={'csrf_token': pl.t, 'portrait': (io.BytesIO(b'not an image'), 'a.png')}, content_type='multipart/form-data')
ok(bad.status_code == 400, 'не картинка отвергнута')
save(pl, {"ts": 6000, "name": "С портретом", "campaign_id": cid, "portrait": True, "crop": [0.1, 0.0, 0.6], "mask": 7, "st": st})
page = pl.get('/character/new').get_data(as_text=True)
squashed = page.replace(' ', '')
ok('"portrait":true' in squashed and '"crop":[0.1,0.0,0.6]' in squashed and '"mask":7' in squashed, 'странице переданы портрет, кадр и форма')
save(pl, {"ts": 6500, "name": "С портретом", "campaign_id": cid, "portrait": False, "st": st})
ok(not os.path.isfile(pdir), 'убрали портрет — файл на сайте удалён')
pl.post('/character/draft/portrait', data={'csrf_token': pl.t, 'portrait': (png(), 'a.png')}, content_type='multipart/form-data')
pl.post('/character/draft/delete', data={'csrf_token': pl.t, 'json': '1'})
ok(not os.path.isfile(pdir), 'удаление черновика убирает и файл портрета')
pl.post('/character/draft/portrait', data={'csrf_token': pl.t, 'portrait': (png(), 'a.png')}, content_type='multipart/form-data')
r = pl.post('/character/new', data={'csrf_token': pl.t, 'name': 'С картинкой', 'campaign_id': cid, 'data': json.dumps(data)})
ok(r.status_code == 302 and not os.path.isfile(pdir), 'после создания героя файл портрета черновика убран')
print("ALL OK")
