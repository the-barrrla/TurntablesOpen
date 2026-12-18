import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from turntables import dnd_data as D, class_options as O
ref=json.loads((Path(__file__).resolve().parents[1]/'static/option_reference.json').read_text(encoding='utf8'))
assert len(ref)==258
land=O.OPTIONS['primal_companion']['by_id']['land']['desc']
assert '13 + бонус мастерства' in land and '40 футов' in land
assert '13 + МДР' not in land
twinned=O.OPTIONS['metamagic']['by_id']['twinned']['desc']
assert 'себя' in twinned and 'только на одно существо' in twinned
assert ref['fstyle/blessed']['url'].endswith('94-paladin/')
assert ref['fstyle/druidic']['url'].endswith('97-ranger/')
assert all(next(i for i in O.OPTIONS[k.split('/')[0]]['items'] if i['id']==k.split('/')[1])['desc']==v['text'] for k,v in ref.items())
print('ALL OK: 258 option mappings, companion AC, twinned restrictions and style sources')
print('ALL OK')
