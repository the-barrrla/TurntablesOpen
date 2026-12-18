"""Согласование героя Мастером: черновик → на согласовании → согласован / на переделке."""
from common import *
import seed

gm = client('gm', admin=True, create=False)
pl = client('pl', create=False)
pl2 = client('pl2', create=False)
tor = q("SELECT id FROM characters WHERE name='Торин'")[0]['id']
url = f'/character/{tor}/approval'
st = lambda: q("SELECT approval, approval_note FROM characters WHERE id=?", (tor,))[0]

ok(st()['approval'] == 'approved', 'прежние герои согласованы')
x("UPDATE characters SET approval='draft' WHERE id=?", (tor,))
page = pl.get(f'/character/{tor}').get_data(as_text=True)
ok('id="approval"' in page and 'Черновик' in page, 'у владельца виден блок согласования')
pl.post(url, data={'csrf_token': pl.t, 'action': 'submit'})
ok(st()['approval'] == 'draft', 'с ошибками в чеке отправить нельзя')
ok(pl2.post(url, data={'csrf_token': pl2.t, 'action': 'submit'}).status_code == 403, 'чужой игрок не отправляет')

# пусть чек пройден: подставляем пустой список проблем в кэш
with A.app.test_request_context():
    A.g.user = None
    ch = A.load_characters('c.id = ?', (tor,))[0]
    A._PROBLEM_CACHE[(ch['id'], ch['updated_at'], ch['name'], ch['owner_id'])] = []
pl.post(url, data={'csrf_token': pl.t, 'action': 'submit'})
ok(st()['approval'] == 'pending', 'отправлено на согласование')
ok(pl.post(url, data={'csrf_token': pl.t, 'action': 'approve'}).status_code == 403, 'игрок не согласует сам')
ok('Согласовать' in gm.get(f'/character/{tor}').get_data(as_text=True), 'Мастер видит кнопки')

gm.post(url, data={'csrf_token': gm.t, 'action': 'rework', 'note': 'Выберите подкласс'})
ok(st() == {'approval': 'rework', 'approval_note': 'Выберите подкласс'}, 'возвращён с замечанием')
ok('Выберите подкласс' in pl.get(f'/character/{tor}').get_data(as_text=True), 'игрок видит замечание')
ok('has-problems' in pl.get('/characters/my').get_data(as_text=True), 'вкладка игрока мигает')
ok(q("SELECT 1 FROM toasts WHERE text LIKE '%вернули на переделку%'"), 'игрок получил уведомление')

gm.post(url, data={'csrf_token': gm.t, 'action': 'approve'})
ok(st()['approval'] == 'approved', 'согласован')
ok('id="approval"' not in pl.get(f'/character/{tor}').get_data(as_text=True), 'блок согласования исчез')
print('ALL OK')
