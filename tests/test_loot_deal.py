import json
from concurrent.futures import ThreadPoolExecutor
from common import *
import seed

gm, pl, pl2 = client('gm', create=False), client('pl', create=False), client('pl2', create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]['id']
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]['id']
gm.post(f'/campaign/{cid}/session/live', data={'csrf_token': gm.t, 'action': 'start', 'number': '1'})
gm.post(f'/campaign/{cid}/players-act', data={'csrf_token': gm.t})
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'add', 'name': 'Рубин', 'qty': '2'})
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'coins', 'c_gp': '7'})

def state(c):
    return next(d for d in c.get('/live').get_json()['loot_deals'] if d['cid'] == cid)

def send(c, action, **kw):
    current = state(c)
    payload = dict(action=action, revision=current['revision'], deal_id=current['data']['id'], **kw)
    return c.post(f'/campaign/{cid}/loot/deal', data={'csrf_token': c.t, 'payload': json.dumps(payload)})

def start():
    r = pl.post(f'/campaign/{cid}/loot/deal', data={'csrf_token': pl.t, 'payload': json.dumps({'action': 'start'})})
    ok(r.status_code == 200, 'игрок сам начинает раздел')

ok(any(row['url'].endswith('#loot') for row in q('SELECT url FROM toasts')), 'новая добыча отправляет уведомление со ссылкой')
ok(not pl.get('/live').get_json()['loot_deals'], 'добавление добычи не начинает раздел')
start()
ok(state(pl)['data']['participants'] == [torin], 'присоединён только инициатор')
ok(send(pl2, 'decline').status_code == 200, 'приглашённый может отказаться')
ok(elara not in state(pl)['data']['participants'], 'отказавшийся не участвует')
ok(send(pl2, 'edit', participants=[torin, elara]).status_code == 403, 'неучастник не редактирует ведомость')
ok(send(pl, 'edit', participants=[torin, elara]).status_code == 400, 'нельзя включить чужого героя')
ok(send(pl2, 'join').status_code == 200, 'можно присоединиться после отказа')
s = state(pl)
lid = str(s['data']['pool']['items'][0]['id'])
proposal = {'participants': [torin, elara], 'items': {lid: {str(torin): 1, str(elara): 0}},
            'coins': {str(torin): {'gp': 2}, str(elara): {'gp': 2}}}
ok(send(pl, 'edit', **proposal).status_code == 200, 'игрок сохраняет общее предложение')
ok(send(pl, 'agree', character=elara).status_code == 403, 'нельзя согласиться за чужого героя')
ok(send(pl, 'agree', character=torin).status_code == 200, 'герой подтверждает свою долю')
ok(torin in state(pl2)['data']['agreed'], 'согласие видно другому игроку')
proposal['coins'][str(elara)]['gp'] = 3
ok(send(pl2, 'edit', **proposal).status_code == 200 and not state(pl)['data']['agreed'], 'правка сбрасывает согласия')
stale = state(pl)['revision'] - 1
r = pl.post(f'/campaign/{cid}/loot/deal', data={'csrf_token': pl.t, 'payload': json.dumps({'action': 'agree', 'revision': stale, 'character': torin})})
ok(r.status_code == 409, 'устаревшее согласие отклоняется')
ok(send(pl, 'agree', character=torin).status_code == 200, 'первый герой согласен')
ok(send(pl2, 'agree', character=elara).get_json()['complete'], 'последнее согласие завершает делёж')
# сцена дележа (static/fx-deal.js): кто что получил — имя, монеты, вещи с редкостью; кто завершил
fxld = json.loads(q("SELECT data FROM fx_events WHERE campaign_id=? AND kind='loot-distributed' ORDER BY id DESC LIMIT 1", (cid,))[0]['data'])
ok([(h['n'], h['coins'], [(i['n'], i['q'], i['r']) for i in h['items']]) for h in fxld['heroes']] == [('Торин', '2 зм', [('Рубин', 1, 0)]), ('Элара', '3 зм', [])]
   and fxld['forced'] is False and fxld['total_coins'] == '5 зм' and all('img' in h for h in fxld['heroes']), 'сцена дележа знает, кто что получил')
ok(not pl.get('/live').get_json()['loot_deals'], 'ведомость закрыта')
# игроку — своя доля (mine: номера его героев), Мастеру и телевизору — общая ведомость; владельцы не уходят никому
def deal_fx(c):
    return [f['data'] for f in c.get('/live').get_json()['fx'] if f['kind'] == 'loot-distributed'][-1]
ok(deal_fx(pl).get('mine') == [0] and deal_fx(pl2).get('mine') == [1], 'игрок получает номер своего героя в дележе')
ok('mine' not in deal_fx(gm) and all('o' not in h for c in (pl, pl2, gm) for h in deal_fx(c)['heroes']), 'Мастер видит общую ведомость, владельцы героев не уходят')
with A.app.app_context():
    tv_fx = A.fx_rows(A.get_db().execute("SELECT * FROM fx_events WHERE kind='loot-distributed' ORDER BY id DESC LIMIT 1").fetchall(), False, {}, tv=True)[0]['data']
ok('mine' not in tv_fx and all('o' not in h for h in tv_fx['heroes']) and len(tv_fx['heroes']) == 2, 'телевизор показывает общую ведомость')
ok(q('SELECT qty FROM loot WHERE id=?', (int(lid),))[0]['qty'] == 1, 'часть предметов осталась в сундуке')
ok(json.loads(q('SELECT data FROM loot_coins WHERE campaign_id=?', (cid,))[0]['data'])['gp'] == 2, 'остаток монет сохранён')
ok(q("SELECT qty FROM items WHERE owner_kind='pc' AND owner_id=? AND name='Рубин'", (torin,))[0]['qty'] == 1, 'предмет передан в инвентарь')
gm.post(f'/campaign/{cid}/undo', data={'csrf_token': gm.t})
ok(q('SELECT qty FROM loot WHERE id=?', (int(lid),))[0]['qty'] == 2, 'отмена возвращает предмет')
ok(json.loads(q('SELECT data FROM loot_coins WHERE campaign_id=?', (cid,))[0]['data'])['gp'] == 7, 'отмена возвращает монеты')
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'add', 'name': 'Сапфир'})
start()
send(pl2, 'join')
ok(send(pl, 'force').status_code == 403, 'игрок не может завершить принудительно')
ok(send(pl, 'equal').status_code == 200, 'монеты предлагаются поровну')
ok(send(pl, 'agree', character=torin).status_code == 200, 'согласие записано')
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'coins', 'c_gp': '1'})
ok(not state(pl)['data']['agreed'], 'изменение сундука сбрасывает согласия')
ok(send(gm, 'force').get_json()['complete'], 'Мастер завершает без согласий')
ok(json.loads(q("SELECT data FROM fx_events WHERE campaign_id=? AND kind='loot-distributed' ORDER BY id DESC LIMIT 1", (cid,))[0]['data'])['forced'] is True, 'сцена знает, что делёж завершил Мастер')
ok(any('принудительно Мастером' in row['text'] for row in q('SELECT text FROM log_entries')), 'принудительное завершение отмечено в журнале')
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'coins', 'c_gp': '7'})
start()
send(pl2, 'join')
before = state(pl)['data']['pool']['coins']['gp']
ok(send(pl, 'equal', exchange=True).status_code == 200, 'делёж монет с разменом доступен')
plan = state(pl)['data']
ok(plan['exchanged'] and plan['coin_pool']['gp'] <= before, 'в ведомости показан размен')
old = {'action': 'agree', 'character': torin, 'revision': state(pl)['revision'], 'deal_id': plan['id']}
ok(send(gm, 'force').get_json()['complete'], 'разменённые монеты распределены')
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'add', 'name': 'Топаз'})
start()
r = pl.post(f'/campaign/{cid}/loot/deal', data={'csrf_token': pl.t, 'payload': json.dumps(old)})
ok(r.status_code == 409, 'запрос из предыдущего дележа не влияет на новый')
deal = state(pl)
same = {'action': 'force', 'revision': deal['revision'], 'deal_id': deal['data']['id']}
gm2 = client('gm', create=False)
def force(c):
    return c.post(f'/campaign/{cid}/loot/deal', data={'csrf_token': c.t, 'payload': json.dumps(same)}).status_code
with ThreadPoolExecutor(max_workers=2) as executor:
    codes = list(executor.map(force, (gm, gm2)))
ok(sorted(codes) == [200, 409], 'одновременное завершение проходит только один раз')

# Отказ удаляет назначенную долю, не выдаёт её и не мешает остальным завершить раздел.
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'coins', 'c_gp': '10'})
start()
send(pl2, 'join')
send(pl, 'equal')
before = q('SELECT data FROM character_state WHERE character_id=?', (elara,))[0]['data']
send(pl2, 'decline')
s = state(pl)
ok(str(elara) not in s['data']['coins'], 'отказ удаляет назначенные монеты')
ok(send(pl2, 'agree', character=elara).status_code == 403, 'отказавшийся не подтверждает долю')
revision = s['revision']
pl2.post(f'/campaign/{cid}/loot', data={'csrf_token': pl2.t, 'action': 'split', 'chid': str(elara)})
ok(state(pl)['revision'] == revision, 'старый способ раздела не обходит ведомость')
ok(send(pl, 'agree', character=torin).get_json()['complete'], 'участник завершает раздел без отказавшегося')
ok(q('SELECT data FROM character_state WHERE character_id=?', (elara,))[0]['data'] == before, 'отказавшийся ничего не получает')

# сцена дележа подключена на сайте, телевизоре и в лаборатории; звук печати — общий (на телефонах молчит, если звук только на ТВ)
import os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rd = lambda f: open(os.path.join(R, f), encoding='utf-8').read()
js, css = rd('static/fx-deal.js'), rd('static/fx-deal.css')
ok(all("fx-deal.js" in rd(f) and "fx-deal.css" in rd(f) and rd(f).index('fx-deal.js') > rd(f).index('fx-moments.js') for f in
       ('templates/base.html', 'templates/tv.html', 'animation-lab/index.html', 'animation-lab/whats-new.html', 'animation-lab/sounds.html')),
   'сцена дележа подключена после остальных сцен: сайт, телевизор, лаборатория')
ok("NEXT['loot-distributed'] = {hold: true" in js and 'PREV.build(d)' in js and "'deal-seal'" in rd('static/live.js') and "FX.TUNES['deal-seal']" in js,
   'новая версия сцены держится до нажатия; старое событие без героев — прежняя сцена; звук печати общий')
ok('.fx-reduced .fxld-rays' in css and 'prefers-reduced-motion' in css and '.fxld-stage.fin' in css, 'без движения и по нажатию — сразу итог')
ok(rd('animation-lab/lab.js').count("'scene', 'loot-distributed', {") == 4 and 'mine: [' in rd('animation-lab/lab.js'), 'в лаборатории — четыре варианта дележа, среди них экран игрока')
ok("'Ваша доля'" in js and 'FX.bigScreen ? []' in js and '.fxld.mine' in css, 'у игрока своя квитанция, телевизор всегда показывает общую')

# имена сцены — только её: раньше они совпали с роликами урона (.fxd), и тёмный фон ведомости закрывал карточку при ударе
import glob, re
names = lambda t: set(re.findall(r'@keyframes\s+([\w-]+)', t)) | set(re.findall(r'\.(fxld[\w-]*)', t))
others = set().union(*(names(open(f, encoding='utf-8').read()) for f in glob.glob(os.path.join(R, 'static', '*.css')) if not f.endswith('fx-deal.css')))
ok(not names(css) & others and not re.search(r'\.fxd\b', css), 'классы и анимации дележа не совпадают с чужими')

print('ALL OK')
