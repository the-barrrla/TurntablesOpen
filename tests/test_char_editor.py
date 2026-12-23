"""Страница создания и редактирования персонажа: открывается, получает правила кампании и сохраняет героя."""
import json
import re
from common import *
import seed

gm = client('gm', admin=True, create=False)
pl = client('pl', create=False)
tor = q("SELECT id FROM characters WHERE name='Торин'")[0]['id']
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]['id']
squash = lambda t: re.sub(r'\s+', '', t)

for who, c in (('Мастер', gm), ('игрок', pl)):
    page = c.get('/character/new').get_data(as_text=True)
    ok('class="charwin cw2' in page and 'id="feat-slots"' in page and 'id="cw-rail"' in page and 'charwin.css' in page, f'{who}: страница создания собрана заново (лист героя, путь, черты)')
    ok(page.count('class="acc-item"') >= 14 and 'data-stage="Происхождение"' in page, f'{who}: разделы разложены по этапам')
    ok('Новый персонаж' in page and 'Создание героя' in page, f'{who}: заголовок создания')

ok('is-new hide-needs' in pl.get('/character/new').get_data(as_text=True), 'у нового героя красные «нужно выбрать» скрыты до нажатия «Сохранить»')
page = pl.get('/character/new').get_data(as_text=True)
ok('class="help-q"' in page and 'Очень редкие: полностью проработанная предыстория' in page and 'Основные (человек, эльф, дварф, гном): берите свободно' in page, 'у раздела «Раса» есть «?» с требованиями допуска по группам')
ed = gm.get(f'/character/{tor}/edit').get_data(as_text=True)
ok('hide-needs' not in ed.split('<form', 1)[1].split('>', 1)[0], 'у существующего героя красные пометки видны сразу')
ok('Редактирование листа персонажа' in ed and 'История правок' in ed and 'К листу' in ed, 'страница редактирования: заголовок, история и возврат к листу')
ok('id="starting-equipment"' not in ed, 'при редактировании стартовое снаряжение второй раз не выдаётся')

# настройки кампании доходят до редактора
x("UPDATE campaigns SET feats_off='1,6' WHERE id=?", (cid,))
page = pl.get('/character/new').get_data(as_text=True)
camp = json.loads(re.search(r'const CAMP = (\{.*?\});', page).group(1))
ok(camp[str(cid)]["feats_off"] == [1, 6], 'редактор знает, на каких уровнях Мастер выключил черты')
x("UPDATE campaigns SET feats_off='' WHERE id=?", (cid,))

# создание героя игроком: сохраняется черновиком, портрет не обязателен
data = {"race": "human", "subrace": "standard", "class": "fighter", "background": "soldier", "level": 1, "feats": ["alert"],
        "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}}
r = pl.post('/character/new', data={'csrf_token': pl.t, 'name': 'Новичок', 'campaign_id': cid, 'data': json.dumps(data)})
ok(r.status_code == 302 and '/character/' in r.headers['Location'], 'игрок создал героя')
new = q("SELECT * FROM characters WHERE name='Новичок'")[0]
ok(new['approval'] == 'draft' and json.loads(new['data'])['feats'] == ['alert'], 'новый герой игрока — черновик, выбранная черта сохранилась')
r = pl.post('/character/new', data={'csrf_token': pl.t, 'name': '', 'campaign_id': cid, 'data': json.dumps(data)})
ok(r.status_code == 200 and 'Укажите имя персонажа' in r.get_data(as_text=True), 'без имени героя не создать, форма остаётся с данными')
print("ALL OK")
