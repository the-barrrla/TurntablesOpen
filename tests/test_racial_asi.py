"""Source rules: four flexible races allow +2/+1 OR three distinct +1 bonuses."""
from common import *
from turntables import dnd_data as D

def bonuses(raw):
    return {x['id']: x['racial'] for x in D.compute(raw)['abilities']}

for race in ('owlin', 'giff', 'harengon', 'florene'):
    old = dict(race=race, race_ability_choices=['str', 'dex'])
    result = bonuses(A.clean_character_data(old))
    assert result['str'] == 2 and result['dex'] == 1 and sum(result.values()) == 3
    triple = dict(race=race, race_ability_variant='1-1-1', race_ability_choices=['str', 'dex', 'con'])
    cleaned = A.clean_character_data(triple)
    assert cleaned['race_ability_choices'] == ['str', 'dex', 'con']
    assert cleaned['race_ability_variant'] == '1-1-1'
    result = bonuses(cleaned)
    assert [result[x] for x in ('str', 'dex', 'con')] == [1, 1, 1]
    assert sum(result.values()) == 3
    for value in ('bogus', [], {}):
        bad = dict(old, race_ability_variant=value)
        assert bonuses(A.clean_character_data(bad)) == bonuses(old)
    duplicate = dict(triple, race_ability_choices=['str', 'str', 'str'])
    assert bonuses(duplicate)['str'] == 1
    assert sum(bonuses(A.clean_character_data(duplicate)).values()) == 1
    excess = dict(old, race_ability_choices=['str', 'dex', 'con'])
    assert A.clean_character_data(excess)['race_ability_choices'] == ['str', 'dex']

human = dict(race='human', subrace='variant', race_ability_variant='1-1-1', race_ability_choices=['str', 'dex', 'con'])
assert bonuses(human)['str'] == bonuses(human)['dex'] == 1
assert bonuses(human)['con'] == 0
halfelf = dict(race='half-elf', race_ability_choices=['cha', 'dex'])
assert bonuses(halfelf)['cha'] == 2 and bonuses(halfelf)['dex'] == 1
assert D.compute({'race':'giff','race_ability_choices':[{},'str']})
assert len(D.client_data()['races']) == len(D.RACES)
print('ALL OK: flexible racial bonuses, old saves, exclusions and tampered input')
print('ALL OK')
