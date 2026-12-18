from common import *
import seed

anonymous = A.app.test_client()
ok(anonymous.get('/api/player/campaigns').status_code == 401, 'API требует вход')
session_info = anonymous.get('/api/player/session').get_json()
ok(anonymous.post('/api/player/session', data={'username': 'pl', 'password': 'secret12'}).status_code == 400,
   'вход защищён CSRF')
bad = anonymous.post('/api/player/session', data={'csrf_token': session_info['csrf'], 'username': 'pl', 'password': 'bad'})
ok(bad.status_code == 401, 'неверный пароль отклоняется')
login = anonymous.post('/api/player/session', data={'csrf_token': session_info['csrf'], 'username': 'pl', 'password': 'secret12'})
ok(login.status_code == 200 and login.get_json()['username'] == 'pl', 'вход игрока')
campaigns = anonymous.get('/api/player/campaigns').get_json()
cid = seed.cid
ok(any(c['id'] == cid for c in campaigns['campaigns']), 'видимые кампании')
party = anonymous.get(f'/api/player/campaigns/{cid}/party').get_json()
heroes = {h['name']: h for h in party['heroes']}
ok(heroes['Торин']['mine'] and not heroes['Элара']['mine'], 'владелец героя')
ok(not ({'data', 'calc', 'resources', 'slots'} & heroes['Элара'].keys()), 'личные данные другого героя не выдаются')
ok('personal' in heroes['Торин'] and 'personal' not in heroes['Элара'], 'ресурсы и ячейки доступны только владельцу')
torin = heroes['Торин']['id']
elara = heroes['Элара']['id']
csrf = login.get_json()['csrf']
hp_url = f'/api/player/characters/{torin}/hp'
ok(anonymous.post(hp_url, data={'csrf_token': csrf, 'op': 'damage', 'n': '2'}).status_code == 403,
   'вне сессии изменение хитов запрещено')
gm_web = client('gm', admin=True, create=False)
gm_web.post(f'/campaign/{cid}/session/live', data={'csrf_token': gm_web.t, 'action': 'start'})
x('UPDATE campaigns SET players_act = 1 WHERE id = ?', (cid,))
ok(anonymous.post(f'/api/player/characters/{elara}/hp', data={'csrf_token': csrf, 'op': 'damage', 'n': '2'}).status_code == 403,
   'чужого героя менять нельзя')
ok(anonymous.post(hp_url, data={'csrf_token': csrf, 'op': 'damage', 'n': '-1'}).status_code == 400,
   'неверное количество отклоняется')
before = heroes['Торин']['hp']
ok(anonymous.post(hp_url, data={'csrf_token': csrf, 'op': 'damage', 'n': '2'}).get_json()['ok'], 'урон принят')
updated = anonymous.get(f'/api/player/campaigns/{cid}/party').get_json()['heroes']
ok(next(h for h in updated if h['id'] == torin)['hp'] == before - 2, 'урон применён по правилам трекера')
track_url = f'/api/player/characters/{torin}/tracker'
anonymous.post(f'/character/{torin}/track', data={'csrf_token': csrf, 'op': 'res_add', 'name': 'Заряд', 'max': '3'})
resource = lambda: next(h for h in anonymous.get(f'/api/player/campaigns/{cid}/party').get_json()['heroes'] if h['id'] == torin)['personal']['resources'][0]
ok(resource()['cur'] == 3, 'ресурс создан')
ok(anonymous.post(track_url, data={'csrf_token': csrf, 'op': 'res_set', 'idx': '0', 'cur': '2', 'before': '3', 'name': 'Заряд'}).get_json()['ok'], 'ресурс изменён')
ok(resource()['cur'] == 2, 'значение ресурса сохранено')
ok(anonymous.post(track_url, data={'csrf_token': csrf, 'op': 'res_set', 'idx': '0', 'cur': '2', 'before': '3', 'name': 'Заряд'}).status_code == 409, 'устаревшее значение отклонено')
ok(anonymous.post(track_url, data={'csrf_token': csrf, 'op': 'res_set', 'idx': '99', 'cur': '1'}).status_code == 400, 'несуществующий ресурс отклонён')
ok(anonymous.post(track_url, data={'csrf_token': csrf, 'op': 'res_set', 'idx': '0', 'cur': '4'}).status_code == 400, 'значение выше максимума отклонено')
ok(anonymous.post(f'/api/player/characters/{elara}/tracker', data={'csrf_token': csrf, 'op': 'res_set', 'idx': '0', 'cur': '1'}).status_code == 403, 'чужой ресурс менять нельзя')
ok(anonymous.post(track_url, data={'csrf_token': csrf, 'op': 'inspiration'}).get_json()['ok'], 'вдохновение изменено')
ok(anonymous.post(track_url, data={'csrf_token': csrf, 'op': 'slot', 'level': '1', 'idx': '99'}).status_code == 400, 'несуществующая ячейка отклонена')
ok(anonymous.post(f'/api/player/characters/{elara}/tracker', data={'csrf_token': csrf, 'op': 'inspiration'}).status_code == 403, 'чужие ресурсы менять нельзя')
wizard = client('pl2', create=False)
ok(wizard.post(f'/api/player/characters/{elara}/tracker', data={'csrf_token': wizard.t, 'op': 'slot', 'level': '1', 'idx': '0'}).get_json()['ok'], 'ячейка волшебника изменена')
wizard_heroes = wizard.get(f'/api/player/campaigns/{cid}/party').get_json()['heroes']
ok(next(h for h in wizard_heroes if h['id'] == elara)['personal']['slots'][0]['used'] == 1, 'потраченная ячейка сохранена')
other = client('other')
other_id = q("SELECT id FROM users WHERE username='other'")[0]['id']
sandbox = x("INSERT INTO campaigns (number, name, status, sandbox_user, created_at) VALUES (99, 'Тайная учебная', 'current', ?, ?)", (other_id, A.now()))
ok(anonymous.get(f'/api/player/campaigns/{sandbox}/party').status_code == 404, 'чужая учебная кампания закрыта')
gm = A.app.test_client()
t = gm.get('/api/player/session').get_json()['csrf']
ok(gm.post('/api/player/session', data={'csrf_token': t, 'username': 'gm', 'password': 'secret12'}).status_code == 403,
   'вход Мастера в приложение игрока закрыт')
print('ALL OK')
