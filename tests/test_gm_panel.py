"""Панель Мастера в «Кампании → Текущая кампания»: плитки действий, состояние сессии, счётчики и сводка настроек."""
import re
from common import *
import seed

gm = client('gm', admin=True, create=False)
pl = client('pl', create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]['id']
tor = q("SELECT id FROM characters WHERE name='Торин'")[0]['id']


page = gm.get('/').get_data(as_text=True)
ok('class="gp"' in page and 'class="gp-tiles"' in page, 'у Мастера есть панель плиток')
for title in ('Начать сессию 1', 'Отряд и бой', 'Добыча', 'Подготовка сессии', 'Журнал отряда', 'Пульт ТВ', 'Настройки'):
    ok(title in page, f'плитка «{title}»')
ok('Сессий ещё не было' in page, 'пока сессий не было — так и сказано')
ok(f'/campaign/{cid}/edit' in page and f'/campaign/{cid}/prep' in page and f'/campaign/{cid}/session/new' in page,
   'плитки ведут к настройкам и к подготовке сессии, запись о сессии — в меню «⋯»')
ok('Завершить кампанию' in page and 'class="gp-more"' in page, '«Завершить кампанию» убрано в меню «⋯»')
ok('Старт: 1 ур.' in page and 'Черты: 9 из 9 уровней' in page and 'Хиты врагов: скрыты' in page, 'сводка настроек кампании')
ok('class="gp"' not in pl.get('/').get_data(as_text=True), 'игрок панели не видит')
ok('admin-tools' not in page, 'прежних плоских кнопок больше нет')

# согласование и повышение уровня попадают в счётчики
x("UPDATE characters SET approval='pending' WHERE id=?", (tor,))
x("INSERT INTO levelups (campaign_id, character_id, from_level, status, created_at) VALUES (?, ?, 3, 'pending', ?)", (cid, tor, A.now()))
page = gm.get('/').get_data(as_text=True)
ok('На согласовании: <b>1</b>' in page, 'счётчик героев на согласовании')
ok('Ждут повышения: <b>1</b>' in page, 'счётчик ждущих повышения')

# сессия: кнопка запускает её, плитка меняется
r = gm.post(f'/campaign/{cid}/session/live', data={'csrf_token': gm.t, 'action': 'start', 'number': '1'})
ok(r.status_code == 302, 'сессия начата')
page = gm.get('/').get_data(as_text=True)
ok('Сессия 1 идёт с' in page and 'Сессия идёт' in page and 'Начать сессию 1' not in page, 'идёт сессия: бейдж и плитка «Сессия идёт»')
gm.post(f'/campaign/{cid}/session/live', data={'csrf_token': gm.t, 'action': 'stop'})
page = gm.get('/').get_data(as_text=True)
ok('Сессия 1 (завершена)' in page and 'Начать сессию 2' in page, 'после завершения — «Начать сессию 2»')

# завершённая кампания: без плиток ведения, но с меню
x("INSERT INTO campaigns (number, name, status, created_at) VALUES (0, 'Прошлая кампания', 'finished', ?)", (A.now(),))
page = gm.get('/').get_data(as_text=True)
ok('Прошлая кампания' in page, 'завершённая кампания видна среди предыдущих')
print("ALL OK")
