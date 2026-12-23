from common import *
import seed
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

p = client('pl', create=False)
gm = client('gm', admin=True, create=False)
other = client('pl2', create=False)
cid = seed.cid
heroes = p.get(f'/api/player/campaigns/{cid}/party').get_json()['heroes']
chid = next(h['id'] for h in heroes if h['mine'])
foreign = next(h['id'] for h in heroes if not h['mine'])

def command(target, **fields):
    return p.post('/api/player/command', data={'csrf_token': p.t, 'target': target, **fields},
                  headers={'X-Requested-With': 'fetch'})

ok(p.get(f'/api/player/characters/{chid}').status_code == 200, 'own sheet serializes')
ok(str(p.get(f'/api/player/characters/{chid}').get_json()['inventory']['effective_ac']) == str(next(h for h in heroes if h['id'] == chid)['personal']['ac']), 'sheet and party share effective AC')
ok(p.get(f'/api/player/characters/{foreign}').status_code == 403, 'foreign sheet is private')
ok(gm.get(f'/api/player/characters/{chid}').status_code == 401, 'native player endpoints reject GM')
ok(A.app.test_client().get('/api/player/live').status_code == 401, 'live requires login')
ok(command('/admin/backup').status_code == 404, 'command allowlist blocks admin paths')
ok(p.post('/api/player/command', data={'target': f'/campaign/{cid}/journal/new'}).status_code == 400, 'commands require CSRF')
ok(command(f'/campaign/{cid}/journal/new', title='Мобильное задание', body='Найти башню').status_code == 200, 'create journal thread')
tid = q("SELECT id FROM journal_threads WHERE title='Мобильное задание'")[0]['id']
ok(command(f'/journal/{tid}/note', text='Тайная запись').status_code == 200, 'private note')
threads = other.get(f'/api/player/campaigns/{cid}/journal').get_json()['threads']
ok(not next(t for t in threads if t['id'] == tid)['notes'], 'other player cannot read private note')
ok(command(f'/journal/{tid}', action='status', status='done').status_code == 200, 'journal status')
ok(q('SELECT status FROM journal_threads WHERE id=?', (tid,))[0]['status'] == 'done', 'journal changed through shared rules')
for section in ('combat', 'loot', 'handouts'):
    ok(p.get(f'/api/player/campaigns/{cid}/{section}').status_code == 200, section + ' serializes')
for path in ('/api/player/live', '/api/player/messages', '/api/player/wiki', f'/api/player/chat?cid={cid}'):
    ok(p.get(path).status_code == 200, path + ' serializes')
ok(p.get('/api/player/wiki/NoSuchArticle').status_code == 404, 'missing article is JSON 404')
# Secret article names and content must never appear in the native wiki.
x("INSERT INTO articles (title,title_key,category,content,is_secret,created_at,updated_at) VALUES (?,?,?,?,1,?,?)",
  ('NativeSecret', A.key_of('NativeSecret'), 'Тест', 'secret', A.now(), A.now()))
ok('NativeSecret' not in p.get('/api/player/wiki').get_data(as_text=True), 'secret title hidden')
ok(p.get('/api/player/wiki/NativeSecret').status_code == 404, 'secret content hidden')
# Commands use the inventory handler's owner check, also outside an active session.
ok(command(f'/character/{foreign}/items', name='Forbidden', qty='1').status_code == 403, 'foreign inventory protected')
ok(command(f'/character/{chid}/items', name='Мобильный факел', qty='2', kind='other').status_code == 200, 'add inventory item')
iid = q("SELECT id FROM items WHERE name='Мобильный факел'")[0]['id']
ok(command(f'/item/{iid}/deposit', qty='1', expected_qty='2').status_code == 200, 'deposit to loot')
ok(q('SELECT qty FROM items WHERE id=?', (iid,))[0]['qty'] == 1, 'inventory and loot share transaction')
import json
gm.post(f'/campaign/{cid}/session/live', data={'csrf_token': gm.t, 'action': 'start', 'number': '1'})
gm.post(f'/campaign/{cid}/combat', data={'csrf_token': gm.t, 'action': 'start', 'pc': [chid, foreign],
    'enemies': json.dumps([{'enemy_pick': 'Гоблин', 'enemy_count': '1', 'hp_mode': 'std'}])})
battle = p.get(f'/api/player/campaigns/{cid}/combat').get_json()['combat']
enemy = next(e for e in battle['entries'] if e['kind'] == 'enemy')
ok(not {'hp', 'hp_max', 'ac', 'statblock', 'ini_bonus', 'temp', 'conds'} & enemy.keys(), 'enemy secrets never serialized')
x('UPDATE campaigns SET players_act=1 WHERE id=?', (cid,))
ok(p.get(f'/api/player/characters/{chid}/actions').status_code == 200, 'action options serialize')
ok(p.get(f'/api/player/characters/{foreign}/actions').status_code == 403, 'foreign action options denied')
ok(command(f'/character/{chid}/track', op='long_rest').status_code == 400, 'cannot announce own rest')
ok(command(f'/character/{chid}/track', op='death_roll', roll='21').status_code == 400, 'invalid death die denied')
ok(command(f'/character/{chid}/track', op='conc_start', spell='Тест', rounds='3').status_code == 200, 'start concentration')
ok(command(f'/character/{chid}/track', op='conc_end').status_code == 200, 'end concentration')
print('ALL OK')
