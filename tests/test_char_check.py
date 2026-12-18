"""Чек готовности персонажа: проблемы на листе, подсветка вкладки и карточек."""
from common import *
import seed

gm = client('gm', admin=True, create=False)
pl = client('pl', create=False)
tor = q("SELECT id FROM characters WHERE name='Торин'")[0]['id']

with A.app.test_request_context():
    A.g.user = None
    ch = [c for c in A.load_characters('c.id = ?', (tor,))][0]
    texts = [p['text'] for p in A.character_problems(ch)]
ok(any('подкласс' in t for t in texts), f'воин 3 уровня без подкласса: {texts}')
ok(len([t for t in texts if 'Инструменты дварфа' in t]) == 1, 'один и тот же выбор не дублируется')

page = gm.get(f'/character/{tor}').get_data(as_text=True)
ok('id="readiness"' in page and 'Персонаж пока не готов' in page, 'на листе — рамка с проблемами')
nav = pl.get('/characters/my').get_data(as_text=True)
ok('has-problems' in nav and 'has-problem' in nav, 'у игрока вкладка и карточка подсвечены')
ok('has-problems' in gm.get('/characters/my').get_data(as_text=True), 'у Мастера вкладка подсвечена')

# после правки данных чек пересчитывается (кэш по updated_at)
x("UPDATE characters SET data=json_set(data, '$.subclass', 'champion'), updated_at=? WHERE id=?", (A.now() + 'x', tor))
with A.app.test_request_context():
    A.g.user = None
    ch = A.load_characters('c.id = ?', (tor,))[0]
    ok(not any('подкласс' in p['text'] for p in A.character_problems(ch)), 'подкласс выбран — проблема ушла')

print("ALL OK")
