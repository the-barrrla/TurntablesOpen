"""Class tables and subclass spell grants agree with the reference articles."""
from common import *
from turntables import dnd_data as D
from turntables import classes_data as C
from turntables import class_options as O


def plan(data):
    d = A.clean_character_data(data)
    return A.levelup_plan({"id": 0, "name": "Проба", "data": d, "calc": D.compute(d), "owner_id": 1})


# Arcane Trickster: the class table counts Mage Hand among the 3 (then 4) cantrips known.
for level, want in ((3, '3'), (9, '3'), (10, '4'), (20, '4')):
    assert dict(C.scaling('rogue', 'arcane_trickster', level, {}))['Известных заговоров'] == want, level
for level, want in ((3, '2'), (10, '3')):
    assert dict(C.scaling('fighter', 'eldritch', level, {}))['Известных заговоров'] == want, level
# Mage Hand is granted by the subclass, so the player picks two cantrips at 3rd level and one more at 10th
# (at 9th level the hero already knows the two cantrips and six spells of the table — no choice debts).
w9 = [s['id'] for s in D.SPELLS if 'wizard' in s['classes'] and s['level'] == 0 and s['en'] != 'Mage Hand'][:2] + \
    [s['id'] for s in D.SPELLS if 'wizard' in s['classes'] and s['level'] == 1 and s['school'] in ('Очарование', 'Иллюзия')][:6]
e9 = w9[:2] + [s['id'] for s in D.SPELLS if 'wizard' in s['classes'] and s['level'] == 1 and s['school'] in ('Ограждение', 'Воплощение')][:6]
assert plan({'class': 'rogue', 'subclass': 'arcane_trickster', 'level': 2})['new_cantrips'] == 2
assert plan({'class': 'rogue', 'subclass': 'arcane_trickster', 'level': 9, 'spell_ids': w9})['new_cantrips'] == 1
assert plan({'class': 'fighter', 'subclass': 'eldritch', 'level': 2})['new_cantrips'] == 2
assert plan({'class': 'fighter', 'subclass': 'eldritch', 'level': 9, 'spell_ids': e9})['new_cantrips'] == 1
# 3rd-level knight/trickster spell slot and spell tables.
for sub, cid in (('eldritch', 'fighter'), ('arcane_trickster', 'rogue')):
    assert D.spell_slots(cid, sub, 3)[0] == [2] and D.spell_slots(cid, sub, 19)[0] == [4, 3, 3, 1]
    assert C.THIRD_KNOWN[2] == 3 and C.THIRD_KNOWN[19] == 13

# Genie: the expanded list reaches 9th-level Wish, and it can be taken as the 9th-level Mystic Arcanum.
raw = {'class': 'warlock', 'subclass': 'genie', 'level': 17, 'choices': {'genie_kind': ['dao']}}
calc = D.compute(raw)
wish = D.spell_by_en('Wish')['id']
assert wish in calc['expanded']
opts = A.pick_options('arcanum9', {'from': ['Таинственный арканум (9)']}, calc, A.clean_character_data(raw))
assert wish in [o['id'] for o in opts]
plain = {'class': 'warlock', 'subclass': 'fiend', 'level': 17}
assert wish not in [o['id'] for o in A.pick_options('arcanum9', {}, D.compute(plain), plain)]

print('ALL OK: trickster cantrips, genie Wish arcanum')
print('ALL OK')
