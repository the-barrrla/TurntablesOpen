"""Every class, every category member, quantities, persistence and edit safety."""
import copy
import json
import random
from common import *
import seed
from turntables import starting_equipment as S
from turntables import dnd_data as D

ok(set(S.RULES) == {c['id'] for c in D.CLASSES}, 'комплекты всех 13 классов')
for cls, rule in S.RULES.items():
    calc = D.compute({'class':cls, 'proficiency_ids':['weapon:martial','armor:heavy']})
    base = S.choose(cls,calc,random.Random(1))
    for i,c in enumerate(rule['choices']):
        for n,opt in enumerate(c['options']):
            for j,spec in enumerate(opt['items']):
                for ident in spec['pool']:
                    values = copy.deepcopy(base)
                    values[i] = {'option':n,'items':[s['pool'][0] for s in opt['items']]}
                    values[i]['items'][j] = ident
                    counts = S.resolve(cls,values,calc)
                    assert counts[ident] >= spec['qty']
                    assert all(k in S.CATALOG and v > 0 for k,v in counts.items())
    for n in range(100):
        counts = S.resolve(cls,S.choose(cls,calc,random.Random(n)),calc)
        for spec in rule['fixed']: assert counts[spec['pool'][0]] >= spec['qty']
    ok(True, cls + ': все варианты, категории и 100 случайных комплектов')
for cls, expected in {'monk':('dart',10), 'barbarian':('javelin',4),'ranger':('arrows',20),'sorcerer':('dagger',2),'artificer':('bolts',20)}.items():
    calc=D.compute({'class':cls})
    counts=S.resolve(cls,S.choose(cls,calc,random.Random(0)),calc)
    ok(counts[expected[0]] >= expected[1], cls + ': обязательное количество')
calc=D.compute({'class':'wizard'})
invalid=S.choose('wizard',calc); invalid[0]['items']=['plate-armor']
try: S.resolve('wizard',invalid,calc); assert False
except ValueError: pass
ok(True, 'сервер отклоняет предмет чужой категории')
gm=client('gm',admin=True,create=False)
cid=q('SELECT id FROM campaigns LIMIT 1')[0]['id']
for cls in S.RULES:
    data={'class':cls,'level':1}
    data['starting_equipment']=S.choose(cls,D.compute(data),random.Random(5))
    response=gm.post('/character/new',data={'csrf_token':gm.t,'name':'Start '+cls,'campaign_id':cid,'data':json.dumps(data)})
    assert response.status_code == 302, response.get_data(as_text=True)[:500]
    char=q('SELECT id FROM characters WHERE name=?',('Start '+cls,))[0]['id']
    before=q("SELECT * FROM items WHERE owner_kind='pc' AND owner_id=?",(char,))
    assert before and all(json.loads(i['data'])['srd'] in S.CATALOG for i in before)
    assert {json.loads(i['data'])['srd']:i['qty'] for i in before} == dict(S.unpacked(S.resolve(cls,data['starting_equipment'],D.compute(data))))
    assert not any(json.loads(i['data'])['srd'].startswith('pack-') for i in before), cls   # набор приходит разложенным
    data['class']='wizard'
    response=gm.post(f'/character/{char}/edit',data={'csrf_token':gm.t,'name':'Start '+cls,'campaign_id':cid,'data':json.dumps(data)})
    assert response.status_code == 302
    assert before == q("SELECT * FROM items WHERE owner_kind='pc' AND owner_id=?",(char,))
for ident in S.CATALOG:
    assert gm.get('/equipment/'+ident).status_code == 200, ident
ok(True, 'все ссылки карточек справочника открываются')
ok(True,'сохранение выдаёт карточки справочника, наборы — уже разложенными; редактирование и смена класса не выдают вещи повторно')
print('ALL OK')
