"""Regression checks for source-specific monster stats, conditions and forms."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from turntables import bestiary as B
from turntables.monsters_extra import EXTRA
from turntables.monster_books import MONSTERS
M=B.SRD_BY_ID
assert len(EXTRA)==22 and len(M)==334+len(EXTRA)+len(MONSTERS)
assert all(m.get('source_url','').startswith('https://5e14.dnd.su/bestiary/') for m in EXTRA)
assert M['basilisk']['ac']==15 and M['azer']['ac']==17
assert M['cult-fanatic']['hp']==33 and M['cult-fanatic']['hd']=='6к8+6'
assert M['priest']['skills'] and dict(M['priest']['skills'])['Религия']==5
assert dict(M['bone-devil']['saves'])['ХАР']==7     # Бестиарий и SRD: +7 (у dnd.su опечатка +6)
assert not M['bearded-devil'].get('source_sha256') and '/homebrew/' not in M['bearded-devil']['source_url']
assert not any(a['n'] in ('Врождённое колдовство','Сокрушительный удар') for a in M['bearded-devil']['traits']+M['bearded-devil']['actions'])
assert '/homebrew/' not in M['ice-devil']['source_url'] and not any(a['n'] in ('Ледяное копье','Ледяной кинжал') for a in M['ice-devil']['actions'])
for v in ('vampire-vampire','vampire-bat','vampire-mist'):
    names=[a['n'] for a in M[v]['traits']]
    assert names[names.index('Слабости вампира')+1:][:4]==['Запрет','Урон от текущей воды','Кол в сердце','Гиперчувствительность к солнечному свету'],v
assert dict(M['mage']['saves'])=={'ИНТ':6,'МДР':4} and dict(M['half-red-dragon-veteran']['skills'])=={'Атлетика':5,'Восприятие':2}
assert 'захват' in M['swarm-of-spiders']['cimm'] and 'парализовано' in M['swarm-of-centipedes']['actions'][0]['d']
assert M['pegasus']['senses']=='пассивное Восприятие 16'
assert dict(M['spy']['skills'])['Ловкость рук']==4
assert dict(M['werewolf-human']['skills'])['Скрытность']==3
assert M['werewolf-human']['ac']==11 and M['werewolf-wolf']['ac']==12
assert '40' in M['werewolf-wolf']['speed']
assert not M['vampire-mist']['actions'] and not M['vampire-mist']['legendary']
assert not any(a['n']=='Безоружный удар' for a in M['vampire-bat']['legendary'])
tentacle=next(a['d'] for a in M['aboleth']['actions'] if a['n']=='Щупальце')
assert 'болезн' in tentacle and 'восстанавливать хиты' in tentacle and 'Сл 14' in tentacle
for m in M.values():
    assert len(m.get('ab') or [10]*6)==6 and (m['hp'] or m.get('hp_note'))
    for group in ('traits','actions','bonus','legendary','reactions'):
        for ability in m.get(group) or []:
            assert any('а'<=c.lower()<='я' for c in ability['d']),(m['id'],ability['n'])
    B.statblock(m)
print('ALL OK: source stats, %d rendered blocks, complete Russian abilities and form restrictions' % len(M))
print('ALL OK')
