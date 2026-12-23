"""Background rule conditions and the entertainer's one-to-three specialties."""
from common import *
from turntables import dnd_data as D
PHB=[b for b in D.BACKGROUNDS if b['src']=='PHB']      # предыстории дополнений — tests/test_backgrounds_books.py
assert len(PHB)==18
ent=D.BACKGROUNDS_BY_ID['entertainer']
assert 'каждый вечер' in ent['feature'][1]
assert 'комфортным' in ent['feature'][1]
assert 'опасности' in D.BACKGROUNDS_BY_ID['knight']['feature'][1]
raw={'background':'entertainer','choices':{'bg_spec_entertainer':['s0','s1','s2']}}
cleaned=A.clean_character_data(raw)
assert cleaned['choices']['bg_spec_entertainer']==['s0','s1','s2']
rows=D.other_features(None,None,ent,[])
assert rows[0][3]['picks'][0]['n']==3
assert all(bg.get('source_url') and len(bg['feature'][1])>40 for bg in D.BACKGROUNDS)
print('ALL OK: 18 full backgrounds and three entertainer specialties')
print('ALL OK')
