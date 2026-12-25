"""Source regressions that were lost in the shortened class descriptions."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from turntables import classes_data as C
from turntables import subclasses_data as S
from turntables.reference_texts import feature_texts, _FEATURES

assert sum(map(len,C.FEATURES.values())) == len(_FEATURES['classes']) == 140
assert sum(len(s['features']) for subs in S.SUBCLASSES.values() for s in subs if not s.get('hb')) == len(_FEATURES['subclasses']) == 626
frenzy = S.SUBCLASSES_BY_KEY['barbarian','berserker']['features'][0][2]
assert 'после текущего' in frenzy and 'одну рукопашную атаку оружием' in frenzy
stored = C.FEATURES['artificer'][8][2]
assert '1 действие' in stored and 'минимум дважды' in stored and 'концентрации' in stored
rage = C.FEATURES['barbarian'][0][2]
assert 'тяжёлый доспех' in rage and 'не можете накладывать' in rage
meta={'fx': {'notes': {'sv:*': 'unchanged'}}}
record=_FEATURES['classes']['barbarian/0']
feature=(record['local_level'],record['local_name'],'shortened',meta)
assert feature_texts('classes','barbarian',[feature])[0][3] is meta
try:
    feature_texts('classes','barbarian',[(1,'Different feature','unsafe',meta)])
    raise AssertionError('Mismatched source mapping accepted')
except ValueError: pass
print('ALL OK: 766 source descriptions, restored conditions and preserved metadata')
print('ALL OK')
