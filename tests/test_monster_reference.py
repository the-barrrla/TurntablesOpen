"""Regression checks for source-specific monster stats, conditions and forms."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from turntables import bestiary as B
M=B.SRD_BY_ID
assert len(M)==334
assert M['basilisk']['ac']==15 and M['azer']['ac']==17
assert M['cult-fanatic']['hp']==33 and M['cult-fanatic']['hd']=='6к8+6'
assert M['priest']['skills'] and dict(M['priest']['skills'])['Религия']==5
assert dict(M['bone-devil']['saves'])['ХАР']==6
assert dict(M['spy']['skills'])['Ловкость рук']==4
assert dict(M['werewolf-human']['skills'])['Скрытность']==3
assert M['werewolf-human']['ac']==11 and M['werewolf-wolf']['ac']==12
assert '40' in M['werewolf-wolf']['speed']
assert not M['vampire-mist']['actions'] and not M['vampire-mist']['legendary']
assert not any(a['n']=='Безоружный удар' for a in M['vampire-bat']['legendary'])
tentacle=next(a['d'] for a in M['aboleth']['actions'] if a['n']=='Щупальце')
assert 'болезн' in tentacle and 'восстанавливать хиты' in tentacle and 'Сл 14' in tentacle
for m in M.values():
    assert len(m['ab'])==6 and m['hp']>0
    for group in ('traits','actions','legendary','reactions'):
        for ability in m[group]:
            assert any('а'<=c.lower()<='я' for c in ability['d']),(m['id'],ability['n'])
    B.statblock(m)
print('ALL OK: source stats, 334 rendered blocks, complete Russian abilities and form restrictions')
print('ALL OK')
