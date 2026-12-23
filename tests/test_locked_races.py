"""Race variants from the articles are readable but cannot be chosen when creating a character."""
from common import *
from turntables import dnd_data as D

locked = {r['id']: r['locked_subraces'] for r in D.RACES if r['locked_subraces']}
assert {'goliath/desert', 'warforged/living_construct'} <= {f"{k}/{s['id']}" for k, v in locked.items() for s in v}, locked.keys()
for rid, subs in locked.items():
    chosen = {s['id'] for s in D.RACES_BY_ID[rid]['subraces']}
    for s in subs:
        assert s['locked'] and s['name'] and s['desc'], (rid, s['id'])
        assert s['id'] not in chosen, (rid, s['id'])

# A locked variant stored by a tampered request is ignored: no subrace and no bonuses are applied.
raw = {'race': 'goliath', 'subrace': 'desert', 'level': 1, 'class': 'fighter'}
assert A.clean_character_data(raw)['subrace'] == ''
assert D.compute(raw)['subrace'] is None
print('ALL OK: locked race variants')
print('ALL OK')
