"""Source recovery rules exercised through real short/long-rest state transitions."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from turntables import dnd_data as D
from turntables import tracker as T

def state(cls,sub,level,key):
    data={'class':cls,'subclass':sub,'level':level,'abilities_base':{'int':18,'wis':16,'cha':16}}
    calc=D.compute(data);presets=D.resource_presets(data,calc)
    preset=next(p for p in presets if p[0]==key)
    ctx=T.Ctx('Source check',hp_max=30,level=level,presets=presets,calc=calc)
    st=T.default_state();st['resources']=[{'key':key,'name':preset[1],'cur':0,'max':preset[2],'reset':'long'}]
    return st,ctx

# короткий отдых: только «Охотничьи чувства»; остальные четыре — по книгам раз за долгий отдых (Занатар, с. 14 и 29; Таша)
for cls,sub,lv,key,short in [('bard','whispers',14,'shadow_lore',0),('druid','shepherd',14,'faithful',0),('ranger','monster_slayer',3,'hunters_sense',1),('fighter','psi_warrior',15,'bulwark_force',0),('fighter','psi_warrior',18,'tk_master',0)]:
    st,ctx=state(cls,sub,lv,key);T.short_rest(st,ctx,[]);r=st['resources'][0]
    assert r['cur']==(r['max'] if short else 0),(sub,key)
    T.long_rest(st,ctx,[]);assert r['cur']==r['max'],(sub,key)

st,ctx=state('wizard','war_magic',6,'power_surge');r=st['resources'][0]
assert r['max']==4
T.long_rest(st,ctx,[]);assert r['cur']==1
r['cur']=3;T.short_rest(st,ctx,[]);assert r['cur']==3
r['cur']=0;T.short_rest(st,ctx,[]);assert r['cur']==1
st,ctx=state('warlock','genie',14,'limited_wish');T.long_rest(st,ctx,[])
assert st['resources'][0]['cur']==0 and st['resources'][0]['reset']=='none'
# раз в 1к4 долгих отдыха: после первого отдыха ждёт броска, выпало 3 — вернётся ещё через два; вернули руками — ожидание снято
for cls,sub,lv,key in [('warlock','genie',14,'limited_wish'),('warlock','undead',10,'necrotic_husk')]:
    st,ctx=state(cls,sub,lv,key);T.short_rest(st,ctx,[]);assert st['waits']=={},key
    T.long_rest(st,ctx,[]);r=st['resources'][0];assert (r['cur'],st['waits'])==(0,{key:0}),key
    T.wait_set(st,r,3-1);assert T.normalize(st)['waits']=={key:2} and T.wait_label(st,key)=='ещё 2 долгих отдыха'
    T.long_rest(st,ctx,[]);assert (r['cur'],st['waits'])==(0,{key:1}) and T.wait_label(st,key)=='ещё 1 долгий отдых'
    T.long_rest(st,ctx,[]);assert (r['cur'],st['waits'])==(1,{}),key
    r['cur']=0;st['waits']={key:2};T.apply(st,ctx,{'op':'res_set','idx':'0','cur':'1'},[]);assert st['waits']=={},key
print('ALL OK: rest periods, power surge and 1d4 long rests')
print('ALL OK')
