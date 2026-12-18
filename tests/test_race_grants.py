"""Racial spells and damage resistances agree with the race articles."""
from common import *
from turntables import dnd_data as D


# Racial spells granted by the articles are listed with their level thresholds.
def race_spells(race, sub, level):
    raw = {'race': race, 'subrace': sub, 'class': 'fighter', 'level': level}
    return {s['en'] for s in D.compute(raw)['spells'] if s['tag'] == 'раса'}
assert race_spells('aasimar', 'protector', 1) == {'Light'}
assert race_spells('triton', None, 1) == {'Fog Cloud'} and race_spells('triton', None, 3) == {'Fog Cloud', 'Gust of Wind'}
assert race_spells('genasi', 'fire', 2) == {'Produce Flame'} and race_spells('genasi', 'fire', 3) == {'Produce Flame', 'Burning Hands'}
assert race_spells('florene', 'deep', 5) == {'Disguise Self', 'Phantasmal Force'}
assert race_spells('firbolg', None, 1) == {'Detect Magic', 'Disguise Self'}

# Unconditional damage resistances named by the race articles.
def race_resist(race, sub):
    raw = {'race': race, 'subrace': sub, 'class': 'fighter', 'level': 1}
    return {x.split(' (')[0] for x in D.compute(raw)['fx'].get('resist', [])}
assert race_resist('goliath', None) == {'холод'} and race_resist('triton', None) == {'холод'}
assert race_resist('aasimar', 'fallen') == {'излучение', 'некротический'}
assert race_resist('genasi', 'fire') == {'огонь'} and race_resist('genasi', 'air') == set()
assert race_resist('florene', 'rock') == {'яд', 'холод'} and race_resist('bearfolk', 'pure') == set()
assert race_resist('tiefling', None) == {'огонь'} and race_resist('dwarf', 'hill') == {'яд'}

print('ALL OK: racial spell lists and damage resistances')
print('ALL OK')
