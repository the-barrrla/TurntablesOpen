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

for cls,sub,lv,key in [('bard','whispers',14,'shadow_lore'),('druid','shepherd',14,'faithful'),('ranger','monster_slayer',3,'hunters_sense'),('fighter','psi_warrior',15,'bulwark_force'),('fighter','psi_warrior',18,'tk_master')]:
    st,ctx=state(cls,sub,lv,key);T.short_rest(st,ctx,[])
    assert st['resources'][0]['cur']==st['resources'][0]['max'],(sub,key)

st,ctx=state('wizard','war_magic',6,'power_surge');r=st['resources'][0]
assert r['max']==4
T.long_rest(st,ctx,[]);assert r['cur']==1
r['cur']=3;T.short_rest(st,ctx,[]);assert r['cur']==3
r['cur']=0;T.short_rest(st,ctx,[]);assert r['cur']==1
st,ctx=state('warlock','genie',14,'limited_wish');T.long_rest(st,ctx,[])
assert st['resources'][0]['cur']==0 and st['resources'][0]['reset']=='none'
print('ALL OK: five short-rest recoveries, power surge and limited wish')
print('ALL OK')
