"""Настройки кампании Мастера: старт героя, способы характеристик, хиты при повышении, видимость врагов, вес."""
import json
import re
from common import *
import seed
from turntables import dnd_data

gm = client('gm', admin=True, create=False)
pl = client('pl', create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]['id']
tor = q("SELECT id FROM characters WHERE name='Торин'")[0]['id']
camp = lambda: q("SELECT * FROM campaigns WHERE id=?", (cid,))[0]
ok(camp()['start_level'] == 1 and camp()['start_gold'] == 0 and camp()['hp_mode'] == 'choice' and camp()['pointbuy_total'] == 27, 'по умолчанию всё как раньше: 1 уровень, 0 золота, бюджет 27')
ok(camp()['enemy_hp_vis'] == 'hidden' and camp()['enemy_ac_vis'] == 0 and camp()['weight_show'] == 1 and camp()['weight_warn'] == 0, 'по умолчанию враги скрыты, вес виден, предупреждения нет')

# --- страница настроек и сохранение ---------------------------------------
page = gm.get(f'/campaign/{cid}/edit').get_data(as_text=True)
for name in ('start_level', 'start_gold', 'pb_total', 'method', 'hp_mode', 'enemy_hp', 'enemy_ac', 'weight_show', 'weight_warn'):
    ok(f'name="{name}"' in page, f'на странице настроек есть «{name}»')
base = {"csrf_token": gm.t, "number": 2, "name": "Перекрёсток", "status": "current", "summary": "", "feat_on": ["1", "4", "8"]}
form = dict(base, start_level="3", start_gold="150", pb_total="30", method=["standard", "pointbuy"], hp_mode="avg", enemy_hp="bar", enemy_ac="1", weight_show="1", weight_warn="1")
ok(gm.post(f'/campaign/{cid}/edit', data=form).status_code == 302, 'настройки сохранены')
c = camp()
ok((c['start_level'], c['start_gold'], c['pointbuy_total'], c['ability_methods'], c['hp_mode']) == (3, 150, 30, 'standard,pointbuy', 'avg'), f'в базе стартовые настройки ({c["start_level"]}, {c["start_gold"]}, {c["pointbuy_total"]}, {c["ability_methods"]}, {c["hp_mode"]})')
ok((c['enemy_hp_vis'], c['enemy_ac_vis'], c['weight_show'], c['weight_warn']) == ('bar', 1, 1, 1), 'в базе видимость и вес')
gm.post(f'/campaign/{cid}/edit', data=dict(base, method=[], start_level="99", pb_total="0"))
c = camp()
ok(c['ability_methods'] == 'standard,pointbuy,manual', 'без выбранных способов включаются все три')
ok(c['start_level'] == 20 and c['pointbuy_total'] == 1, 'числа обрезаются по допустимым пределам')
ok(c['weight_show'] == 0 and c['enemy_ac_vis'] == 0, 'снятые переключатели выключают настройки')

# --- создание героя игроком -----------------------------------------------
gm.post(f'/campaign/{cid}/edit', data=dict(base, start_level="3", start_gold="150", pb_total="30", method=["standard", "pointbuy"], hp_mode="avg",
                                           enemy_hp="bar", enemy_ac="1", weight_show="1", weight_warn="1"))
def make(name, **extra):
    data = {"race": "human", "subrace": "standard", "class": "fighter", "background": "soldier", "level": 1, "feats": ["alert"],
            "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}}
    data.update(extra)
    return pl.post('/character/new', data={'csrf_token': pl.t, 'name': name, 'campaign_id': cid, 'data': json.dumps(data)})
r = make('Стартовый')
ok(r.status_code == 302, 'игрок создал героя')
new = q("SELECT * FROM characters WHERE name='Стартовый'")[0]
ok(json.loads(new['data'])['level'] == 3, 'уровень нового героя игрока — стартовый уровень кампании, даже если в форме 1')
state = q("SELECT data FROM character_state WHERE character_id=?", (new['id'],))
ok(state and json.loads(state[0]['data'])['coins']['gp'] == 160, 'выдано стартовое золото — 150 зм и 10 зм из кошеля предыстории (солдат)')
ok(make('Ручной', ability_method='manual').status_code == 400, 'способ «вручную» отключён — героя с ним не создать')
ok(make('Покупка', ability_method='pointbuy').status_code == 302, 'покупка очков разрешена')
# Мастер уровень не ограничен
data = {"race": "human", "subrace": "standard", "class": "fighter", "background": "soldier", "level": 5}
gm.post('/character/new', data={'csrf_token': gm.t, 'name': 'Мастерский', 'campaign_id': cid, 'data': json.dumps(data)})
ok(json.loads(q("SELECT data FROM characters WHERE name='Мастерский'")[0]['data'])['level'] == 5, 'Мастер может создать героя любого уровня')

# --- чек готовности: бюджет покупки очков ------------------------------------
def problems(ch_id):
    with A.app.test_request_context():
        A.g.user = None
        return A.character_problems(A.load_characters('c.id = ?', (ch_id,), everyone=True)[0])  # чек готовности видит и тайных героев
pb = q("SELECT id FROM characters WHERE name='Покупка'")[0]['id']
x("UPDATE characters SET data=json_set(data, '$.abilities_base', json('{\"str\":15,\"dex\":15,\"con\":15,\"int\":8,\"wis\":8,\"cha\":8}')) WHERE id=?", (pb,))
txt = ' '.join(p['text'] for p in problems(pb))
ok('Покупка очков: не потрачено 3' in txt, f'бюджет покупки в чеке берётся из кампании ({txt[:120]})')
x("UPDATE characters SET data=json_set(data, '$.ability_method', 'manual') WHERE id=?", (pb,))
ok(any('не разрешён' in p['text'] for p in problems(pb)), 'неразрешённый способ — предупреждение в чеке')

# --- хиты при повышении уровня ------------------------------------------------
x("UPDATE characters SET data=json_set(data, '$.level', 3, '$.subclass', 'champion'), approval='approved' WHERE id=?", (tor,))
with A.app.test_request_context():
    A.g.user = None
    plan = A.levelup_plan(A.load_characters('c.id = ?', (tor,))[0])
ok(plan['hp_policy'] == 'avg', 'повышение уровня знает правило хитов: только среднее')

# --- видимость врагов в бою ---------------------------------------------------
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
enemies = json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [tor], "enemies": enemies})
ok(q("SELECT 1 FROM combatants WHERE kind='enemy'"), 'бой с врагом начат')
x("UPDATE combatants SET ac=15 WHERE kind='enemy'")
x("UPDATE combatants SET hp=3, hp_max=7 WHERE kind='enemy'")
def combat_for(username):
    with A.app.test_request_context('/'):
        A.g.user = q("SELECT * FROM users WHERE username=?", (username,))[0]
        cs = A.combat_state(cid)
        return next(e for e in cs['entries'] if e['kind'] == 'enemy')
x("UPDATE campaigns SET enemy_hp_vis='hidden', enemy_ac_vis=0 WHERE id=?", (cid,))
e = combat_for('pl')
ok(not e['hp_visible'] and e.get('hp_pct') is None and not e.get('ac_pub') and e['ac'] is None, 'скрыто: игрок не видит ни хитов врага, ни КД')
x("UPDATE campaigns SET enemy_hp_vis='bar', enemy_ac_vis=1 WHERE id=?", (cid,))
e = combat_for('pl')
ok(not e['hp_visible'] and e['hp_pct'] == 43 and e['hp_word'] == 'тяжело ранен', f"шкала: процент и слово без чисел ({e['hp_pct']}, {e['hp_word']})")
ok(e['ac_pub'] == 15, 'КД врага показан')
ok(e['hp'] == 3 and e['hp_max'] == 7, 'числа в данных остаются только для сервера — шаблон их не выводит')
page = pl.get(f'/campaign/{cid}/party').get_data(as_text=True)
ok('тяжело ранен' in page and 'hp-word' in page, 'в таблице боя у игрока — слова вместо чисел')
ok('3 / 7' not in page, 'точные хиты врага в таблице не просочились')
x("UPDATE campaigns SET enemy_hp_vis='numbers' WHERE id=?", (cid,))
e = combat_for('pl')
ok(e['hp_visible'] and e['hp'] == 3, 'числа: игрок видит точные хиты')
ok(combat_for('gm')['hp_visible'], 'Мастер видит хиты всегда')
x("UPDATE campaigns SET enemy_hp_vis='hidden', enemy_ac_vis=0 WHERE id=?", (cid,))

# --- вес и перегруз ---------------------------------------------------------------
x("UPDATE campaigns SET weight_show=0, weight_warn=0 WHERE id=?", (cid,))
x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Наковальня', 'gear', 1, 500, '{}', 0, ?)", (tor, A.now()))
page = pl.get(f'/character/{tor}').get_data(as_text=True)
ok('можно нести' not in page and 'Перегруз' not in page, 'вес скрыт, предупреждения выключены — ничего лишнего')
x("UPDATE campaigns SET weight_warn=1 WHERE id=?", (cid,))
page = pl.get(f'/character/{tor}').get_data(as_text=True)
ok('Перегруз' in page and 'можно нести' not in page and '500' not in page.split('inv-over-note')[1][:300], 'вес скрыт, но предупреждение есть — без чисел')
x("UPDATE campaigns SET weight_show=1 WHERE id=?", (cid,))
page = pl.get(f'/character/{tor}').get_data(as_text=True)
ok('можно нести' in page and 'Перегруз: герой несёт' in page, 'вес виден и предупреждение с числами')
x("UPDATE campaigns SET weight_warn=0 WHERE id=?", (cid,))
ok('Перегруз: герой несёт' not in pl.get(f'/character/{tor}').get_data(as_text=True), 'предупреждение выключено — его нет')
print("ALL OK")
