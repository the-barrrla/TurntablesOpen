"""Страница создания и редактирования персонажа: открывается, получает правила кампании и сохраняет героя."""
import json
import re
import subprocess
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

# раздел «Заклинания»: у паладина и следопыта 1 уровня их ещё нет — раздел не обязателен; остальным магам выбрать нужно
one = lambda name: re.search(rf'^  const {name} = .*$', page, re.M).group(0)
block = lambda name: re.search(rf'^  function {name}\(\) {{.*?^  }}$', page, re.M | re.S).group(0)
js = '\n'.join([one('D'), 'const SPELLS = [], SPI = {}, st = {spell_ids: [], prepared_ids: []}; let now;',
                'const cls = () => now, subcls = () => null, mod = v => Math.floor((v - 10) / 2), spellExtras = () => ({always: []}), givenSpells = () => new Set();',
                'const scores = () => ({str: 10, dex: 10, con: 10, int: 10, wis: 10, cha: 10});',
                *map(one, ('PREP', 'isWizard', 'prepId', 'prepList', 'spellShort', 'spellLater')), *map(block, ('prepLimit', 'maxSpellLevel', 'spellStatus')),
                'const out = {later: [], need: []};',
                'for (const c of D.classes) for (st.level = 1; st.level <= 20; st.level++) { now = c; const sp = spellStatus();',
                '  if (spellLater(sp)) out.later.push(c.id + st.level); else if (sp && !spellShort(sp)) out.need.push(c.id + st.level); }',
                'console.log(JSON.stringify(out));'])
res = json.loads(subprocess.run(['node', '-'], input=js, capture_output=True, encoding='utf-8', check=True).stdout)
ok(sorted(res['later']) == ['paladin1', 'ranger1'], 'паладин и следопыт 1 уровня: раздел «Заклинания» не требует выбора')
ok(not res['need'], 'у остальных заклинателей пустой раздел «Заклинания» — не заполнен, на всех уровнях')
ok("later: spellLater(spellStatus())" in page and "later = sp && sps.every(x => x.later)" in page and "if (sp && !later) REQ.push('spells')" in page,
   'обязательность раздела берётся из этой проверки: у нескольких классов — когда ждут все')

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
