from common import *
from turntables import dnd_data as D
from turntables import tracker

for kind in ('dao','djinni','efreeti','marid'):
    for level in (1,5,6,14,20):
        raw={'class':'warlock','subclass':'genie','level':level,'choices':{'genie_kind':[kind]}}
        calc=D.compute(raw)
        resist=[r for r in calc['fx'].get('resist',[]) if 'Стихийный дар' in r]
        assert bool(resist)==(level>=6),(kind,level,resist)

raw={'class':'warlock','subclass':'genie','level':14,'choices':{'genie_kind':['dao']}}
calc=D.compute(raw)
presets=D.resource_presets(raw,calc)
wish=next(p for p in presets if p[0]=='limited_wish')
assert wish[2]==1 and wish[3]=='none' and tracker.WAIT_DICE['limited_wish']==4      # срок «1к4 долгих отдыха» — у счётчика, не в названии
assert next(p for p in presets if p[0]=='elemental_gift')[3]=='long'
print('ALL OK: four genie resistances start at level 6; wish is not reset by one rest')
print('ALL OK')
