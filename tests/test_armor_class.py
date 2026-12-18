import json
from common import *
import seed
from turntables import dnd_data as D
from turntables import inventory as I
from turntables import ac_effects as E
from turntables import tracker as T
from werkzeug.datastructures import MultiDict


def calc(cls='wizard', **data):
    return D.compute(dict({'class':cls,'level':10,'abilities_base':{'str':16,'dex':16,'con':16,'wis':16,'int':18,'cha':16}},**data))


def item(key, **extra):
    form=I.catalog_form(({**I.ARMOR,**I.WEAPONS,**I.GEAR})[key]['name'])
    name,kind,qty,weight,data=I.clean_item(MultiDict(form))
    data.update(equipped=True,**extra)
    return dict(id=key,name=name,kind=kind,qty=qty,weight=weight,data=data)


def ac(c=None,items=(),effects=(),**state):
    st=T.normalize(state)
    for key in effects: E.add(st,key)
    return I.armor_class(list(items),c or calc(),st)[0]

ok(ac()==13 and ac(items=[item('leather-armor')])==14 and ac(items=[item('scale-mail')])==16 and ac(items=[item('chain-mail')])==16,'базовые формулы доспехов')
ok(ac(calc(feats=['medium_armor_master']),[item('scale-mail')])==17,'мастер средних доспехов')
ok(ac(calc('barbarian'),effects=['mage-armor'])==16,'формулы не складываются')
ok(ac(calc('monk'))==16 and ac(calc('monk'),[item('shield')])==15,'щит запрещает защиту монаха')
ok(ac(effects=['mage-armor','shield'])==21,'Доспехи мага и Щит')
ok(ac(items=[item('chain-mail')],effects=['mage-armor'])==16,'Доспехи мага не действуют в доспехах')
ok(ac(calc('wizard',abilities_base={'dex':8}),effects=['barkskin','shield-of-faith'])==16,'Дубовая кора — нижняя граница, не новая складываемая база')
ok(ac(effects=['cover-half','cover-three-quarters'])==18,'укрытия не складываются')
ok(ac(calc('wizard',subclass='war_magic'),conc={'spell':'Свет','rounds':10})==15,'Стойкая магия при концентрации')
ok(ac(calc('wizard',subclass='war_magic'))==13,'Стойкая магия исчезает без концентрации')
c=calc('wizard',subclass='bladesinging')
ok(ac(c,effects=['bladesong'])==17 and ac(c,[item('shield')],['bladesong'])==15,'условия Песни клинка')
ok(ac(c,[item('greatsword')],['bladesong'])==13,'двуручное оружие несовместимо с Песнью клинка')
ok(ac(calc('wizard',race='tortle'),[item('plate-armor')])==17,'доспех не заменяет панцирь тортла')
ok(ac(calc('wizard',race='warforged'))==14,'расовый бонус складывается')
magic=dict(id='ring',name='Кольцо защиты',kind='magic',qty=1,data={'equipped':True,'attunement':True,'attuned':False,'ac_bonus':1})
ok(ac(items=[magic])==13,'ненастроенный предмет не даёт бонус')
magic['data']['attuned']=True
ok(ac(items=[magic,magic])==14,'одинаковые магические эффекты предметов не складываются')
magic['data']['ac_condition']='unarmored-no-shield'
ok(ac(items=[magic,item('shield')])==15,'условие предмета: без доспеха и щита')
inf=item('shield',ac_infusion='enhanced_defense')
ok(ac(calc('artificer',level=9),[inf])==16 and ac(calc('artificer',level=10),[inf])==17,'инфузия пересчитывается с уровнем')
st=T.normalize({}); E.add(st,'shield',who='cb:1'); E.add(st,'shield',who='cb:1')
ok(len(st['ac_effects'])==1,'повторное заклинание не удваивает бонус')
T.turn_event(st,T.Ctx('Герой'),'cb:2','start',[])
ok(bool(st['ac_effects']),'чужой ход не снимает Щит')
T.turn_event(st,T.Ctx('Герой'),'cb:1','start',[])
ok(not st['ac_effects'],'Щит заканчивается в начале своего хода')
E.add(st,'haste',rounds=1);T.tick_round(st,T.Ctx('Герой'),[])
ok(not st['ac_effects'],'истечение раундов снимает бонус')
E.add(st,'mage-armor');T.long_rest(st,T.Ctx('Герой'),[])
ok(not st['ac_effects'],'долгий отдых завершает восьмичасовой эффект')
# All sources use a single effective value; legacy manual values remain authoritative.
gm=client('gm',admin=True,create=False)
char=q('SELECT id FROM characters LIMIT 1')[0]['id']
with A.app.test_request_context('/'):
    A.session['uid']=q("SELECT id FROM users WHERE username='gm'")[0]['id']
    ch=A.get_character(char)
    st=T.normalize({});E.add(st,'mage-armor');A.save_char_state(char,st)
    auto=A.character_ac(ch)['auto']
    ch['data']['ac']='25'
    ok(A.character_ac(ch)['value']=='25','ручной КД имеет приоритет')
    ch['data']['ac']=''
    ok(A.character_ac(ch)['value']==auto,'очистка ручного значения возвращает автоматический КД')
    ok(A.tracker_view(ch)['ac_result']['value']==auto and A.inventory_view(ch,True)['ac']==auto,'трекер и инвентарь согласованы')
    st=T.normalize({'conc':{'spell':'Ускорение','rounds':10}}); E.add(st,'haste',source=f'pc:{char}');A.save_char_state(char,st)
    boosted=A.character_ac(ch)['auto'];st['conc']=None;A.save_char_state(char,st)
    ok(A.character_ac(ch)['auto']==boosted-2,'потеря концентрации снимает её бонус')
ok(E.action_feature('Песнь клинка', [{'name':'Песнь клинка'}]) == 'bladesong'
   and not E.action_feature('Песнь клинка', []), 'действие КД доступно только с умением в листе')
st=T.normalize({}); E.add(st,'defensive-duelist',value=3); E.add(st,'shield')
E.after_attack(st)
ok([e['key'] for e in st['ac_effects']] == ['shield'], 'одна атака снимает одноразовый бонус, но сохраняет Щит')
hero=q("SELECT id, data FROM characters WHERE name='Элара'")[0]
data=json.loads(hero['data']); data['spell_ids']=['shield','shield-of-faith']; data['prepared_ids']=['shield']   # R24: накладывается подготовленное
x('UPDATE characters SET data = ? WHERE id = ?', (json.dumps(data),hero['id']))
response=gm.post(f"/campaign/{ch['campaign_id']}/action", data={'csrf_token':gm.t,'actor':f"pc:{hero['id']}",
    'type':'spell','src_sel':'src-spell=shield','desc':'Щит','econ':'reaction','effect':'none'})
with A.app.app_context():
    ok(response.status_code==302 and any(e['key']=='shield' for e in A.load_char_state(hero['id'])['ac_effects']),
       'заклинание из действия автоматически добавляет бонус КД себе')
print('ALL OK')
