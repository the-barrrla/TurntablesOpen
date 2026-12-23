"""Bind canonical source text while preserving executable feature metadata."""
import json
from pathlib import Path

EDITS = {}          # (раздел, приставка, уровень, умение) → текст, который поправил Мастер (turntables/full_texts.py)
_ORIGINAL = {}      # поправленный текст → справочный: правила сайт считает по справочному


def set_originals(texts):
    global _ORIGINAL
    _ORIGINAL = texts


def original(text):
    """Справочный текст, что бы Мастер ни написал вместо него."""
    return _ORIGINAL.get(text, text)


_FEATURES = json.loads((Path(__file__).resolve().parent.parent / 'static' / 'class_reference.json').read_text(encoding='utf-8'))

def feature_texts(domain, prefix, features):
    result = []
    for i, feature in enumerate(features):
        record = _FEATURES[domain].get(f'{prefix}/{i}')
        if record is None or (record['local_level'], record['local_name']) != tuple(feature[:2]):
            raise ValueError(f'Source mapping must be reviewed: {domain}/{prefix}/{i}')
        text = EDITS.get((domain, prefix, feature[0], feature[1])) or record['text']
        result.append((feature[0], feature[1], text, *feature[3:]))
    return result


def apply_race_texts(races):
    records = json.loads((Path(__file__).resolve().parent.parent / 'static' / 'race_reference.json').read_text(encoding='utf-8'))
    for race in races:
        record = records[race['id']]
        if record['name'] != race['name']:
            raise ValueError('Race source mapping must be reviewed')
        race['traits'] = record['traits']
        race.update(record['fields'])
        for sub in race.get('subraces', []):
            source = record['subraces'][sub['id']]
            if source['name'] != sub['name']:
                raise ValueError('Subrace source mapping must be reviewed')
            sub['traits'] = source['traits']
            if race['id'] in ('dragonborn', 'slimee'):
                sub['desc'] = source['traits'][0][1]
