"""Краткие эффекты заклинаний: у всех 514 есть своя строка — по-русски, без латиницы и без обрыва на «…»."""
import sys, pathlib, re
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
from turntables import dnd_data as D
assert len(D.SPELLS) == 514 and set(D.SPELL_SUMMARIES) == set(D.SPELLS_BY_ID)
for spell in D.SPELLS:
    text = spell['summary']
    assert 10 < len(text) < 220, (spell['id'], len(text))
    assert re.search('[а-яА-Я]', text) and not re.search('[a-zA-Z]', text), spell['id']
    assert not text.rstrip().endswith(('…', '...')), (spell['id'], 'краткий эффект обрывается')
    assert text not in spell['desc'], (spell['id'], 'краткий эффект скопирован из описания')
assert '+5 КД' in D.SPELL_SUMMARIES['shield']
assert 'КД не меняет' in D.SPELL_SUMMARIES['fire-shield']
assert '13 + ' in D.SPELL_SUMMARIES['mage-armor']
assert '2к8' in D.SPELL_SUMMARIES['magnify-gravity'] and 'Телосложения' in D.SPELL_SUMMARIES['magnify-gravity']
print('ALL OK')
