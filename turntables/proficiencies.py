"""Структурированные владения D&D 5e 2014. Правила выбора общие для листа и редактора.

Снаряжение и тексты рас/классов берутся из справочников проекта. Базовые языки:
https://www.dndbeyond.com/sources/dnd/basic-rules-2014/personality-and-background
Инструменты: https://www.dndbeyond.com/sources/dnd/basic-rules-2014/equipment
Владение не добавляет сам предмет в инвентарь.
"""
import json
from functools import lru_cache
from pathlib import Path

EQUIPMENT = json.loads((Path(__file__).resolve().parent.parent / 'static' / 'equipment.json').read_text(encoding='utf-8'))
GROUPS = [('language', 'Языки'), ('tool', 'Инструменты и наборы'), ('armor', 'Доспехи'),
          ('weapon', 'Оружие'), ('skill', 'Навыки'), ('save', 'Спасброски')]
LANGUAGES = [
    ('common', 'Общий', 'обычный'), ('dwarvish', 'Дварфийский', 'обычный'),
    ('elvish', 'Эльфийский', 'обычный'), ('giant', 'Великаний', 'обычный'),
    ('gnomish', 'Гномий', 'обычный'), ('goblin', 'Гоблинский', 'обычный'),
    ('halfling', 'Язык полуросликов', 'обычный'), ('orc', 'Орочий', 'обычный'),
    ('abyssal', 'Бездны', 'экзотический'), ('celestial', 'Небесный', 'экзотический'),
    ('draconic', 'Драконий', 'экзотический'), ('deep-speech', 'Глубинная речь', 'экзотический'),
    ('infernal', 'Инфернальный', 'экзотический'), ('primordial', 'Первичный', 'экзотический'),
    ('sylvan', 'Сильван', 'экзотический'), ('undercommon', 'Подземный', 'экзотический'),
    ('auran', 'Ауран', 'диалект первичного'), ('aquan', 'Акван', 'диалект первичного'),
    ('ignan', 'Игнан', 'диалект первичного'), ('terran', 'Терран', 'диалект первичного'),
    ('druidic', 'Друидический', 'тайный'), ('thieves-cant', 'Воровской жаргон', 'тайный'),
    ('aarakocra', 'Язык ааракокр', 'расовый'), ('leonin', 'Язык леонинов', 'расовый'),
    ('loxodon', 'Язык локсодонов', 'расовый'), ('grung', 'Язык грунгов', 'расовый'),
    ('slimee', 'Язык склизышей', 'авторский'), ('mousefolk', 'Мышиный', 'авторский'),
    ('north', 'Северный', 'авторский'), ('shadow', 'Теневой', 'авторский'),
]
ARTISAN = ['alchemists-supplies', 'brewers-supplies', 'calligraphers-supplies', 'carpenters-tools',
           'cartographers-tools', 'cobblers-tools', 'cooks-utensils', 'glassblowers-tools',
           'jewelers-tools', 'leatherworkers-tools', 'masons-tools', 'painters-supplies',
           'potters-tools', 'smiths-tools', 'tinkers-tools', 'weavers-tools', 'woodcarvers-tools']
MUSIC = ['bagpipes', 'drum', 'dulcimer', 'flute', 'lute', 'lyre', 'horn', 'pan-flute', 'shawm', 'viol']
GAMES = ['dice-set', 'dragonchess-set', 'playing-cards', 'three-dragon-ante']


@lru_cache(maxsize=1)
def catalog():
    from turntables import dnd_data as D
    rows = []

    def add(kind, ident, name, desc, group='', source='Справочник проекта; D&D 5e 2014 / SRD 5.1'):
        rows.append(dict(id=f'{kind}:{ident}', kind=kind, name=name, description=desc,
                         group=group, source=source,
                         wiki=name if kind == 'language' else f'{name} — владение'))

    for ident, name, group in LANGUAGES:
        desc = f'Язык: {name}. Категория: {group}.'
        if group == 'диалект первичного':
            desc += ' Носители диалектов первичного понимают друг друга.'
        if group != 'обычный':
            desc += ' Выбор вне расового или классового умения согласуйте с Мастером.'
        if ident == 'thieves-cant':
            desc += ' Условные слова и знаки плутов, а не самостоятельный разговорный язык.'
        add('language', ident, name, desc, group,
            'Правила языков D&D 5e 2014' if group in ('обычный', 'экзотический', 'диалект первичного', 'тайный')
            else 'Описание соответствующей расы в справочнике проекта' + (' (homebrew)' if group == 'авторский' else ''))
    for it in EQUIPMENT['gear']:
        if it.get('kind') != 'tool':
            continue
        group = 'Ремесленные' if it['id'] in ARTISAN else 'Музыкальные' if it['id'] in MUSIC else 'Игровые' if it['id'] in GAMES else 'Наборы'
        add('tool', it['id'], it['name'], 'Бонус мастерства к проверкам с этим инструментом или набором. Характеристику определяет задача. Сам предмет приобретается отдельно.', group)
    for ident, name in [('vehicles-land', 'Наземный транспорт'), ('vehicles-water', 'Водный транспорт')]:
        add('tool', ident, name, 'Бонус мастерства к проверкам управления этим видом транспорта в сложных условиях.', 'Транспорт')
    for ident, name in [('light', 'Лёгкие доспехи'), ('medium', 'Средние доспехи'), ('heavy', 'Тяжёлые доспехи'), ('shield', 'Щиты')]:
        add('armor', ident, name, 'Позволяет использовать эту категорию защиты без штрафов за отсутствие владения. Не выдаёт доспех или щит.')
    for ident, name in [('simple', 'Простое оружие'), ('martial', 'Воинское оружие'), ('improvised', 'Импровизированное оружие')]:
        add('weapon', ident, name, 'Бонус мастерства к броскам атаки оружием этой категории.')
    for w in EQUIPMENT['weapons']:
        add('weapon', w['id'], w['name'], 'Бонус мастерства к броскам атаки этим оружием.', w['category'])
    for s in D.SKILLS:
        ability = next(a['name'] for a in D.ABILITIES if a['id'] == s['ability'])
        add('skill', s['id'], s['name'], f'Навык. Обычно используется характеристика «{ability}». Владение добавляет бонус мастерства; компетентность удваивает его.')
    for a in D.ABILITIES:
        add('save', a['id'], 'Спасброски: ' + a['name'], 'Бонус мастерства к спасброскам этой характеристики.')
    return rows


def index():
    return {r['id']: r for r in catalog()}


def ids(kind, names):
    return [f'{kind}:{x}' for x in names]


@lru_cache(maxsize=1)
def rules():
    """Декларативные источники; тот же набор получает браузер."""
    from turntables import dnd_data as D
    from turntables import inventory
    from turntables import classes_data
    out = {}
    languages = [r['id'] for r in catalog() if r['kind'] == 'language' and r['group'] != 'тайный']
    tools = [r['id'] for r in catalog() if r['kind'] == 'tool']
    skills = ids('skill', D.ALL_SKILLS)

    def source(key, name, fixed=()):
        out[key] = dict(name=name, fixed=list(fixed), choices=[])
        return out[key]

    def choice(s, key, n, pool, label, optional=False):
        s['choices'].append(dict(key=key, n=n, pool=list(pool), label=label, optional=optional))

    for c in D.CLASSES:
        simple, martial, weapons = inventory.CLASS_WEAPONS[c['id']]
        fixed = ids('weapon', weapons) + ids('save', c['saves'])
        if simple: fixed.append('weapon:simple')
        if martial: fixed.append('weapon:martial')
        if c['id'] not in ('monk', 'wizard', 'sorcerer'): fixed.append('armor:light')
        if c['id'] in ('artificer', 'barbarian', 'cleric', 'druid', 'fighter', 'paladin', 'ranger'):
            fixed += ['armor:medium', 'armor:shield']
        if c['id'] in ('fighter', 'paladin'): fixed.append('armor:heavy')
        fixed += ids('tool', {'artificer': ['thieves-tools', 'tinkers-tools'], 'rogue': ['thieves-tools'], 'druid': ['herbalism-kit']}.get(c['id'], []))
        fixed += ids('language', {'rogue': ['thieves-cant'], 'druid': ['druidic']}.get(c['id'], []))
        s = source('class:' + c['id'], c['name'], fixed)
        choice(s, 'skills', c['skill_count'], ids('skill', c['skill_list']), 'Навыки класса')
        if c['id'] == 'bard': choice(s, 'tools', 3, ids('tool', MUSIC), 'Музыкальные инструменты')
        if c['id'] == 'monk': choice(s, 'tools', 1, ids('tool', ARTISAN + MUSIC), 'Инструмент ремесленника или музыкальный')
        if c['id'] == 'artificer': choice(s, 'tools', 1, ids('tool', ARTISAN), 'Инструмент ремесленника')

    bg_fixed = {
        'charlatan': ['disguise-kit', 'forgery-kit'], 'criminal': ['thieves-tools'], 'spy': ['thieves-tools'],
        'entertainer': ['disguise-kit'], 'gladiator': ['disguise-kit'], 'folk_hero': ['vehicles-land'],
        'hermit': ['herbalism-kit'], 'sailor': ['navigators-tools', 'vehicles-water'],
        'pirate': ['navigators-tools', 'vehicles-water'], 'soldier': ['vehicles-land'],
        'urchin': ['disguise-kit', 'thieves-tools'],
    }
    for b in D.BACKGROUNDS:
        s = source('bg:' + b['id'], b['name'], ids('skill', b['skills']) + ids('tool', bg_fixed.get(b['id'], [])))
        if b['id'] in ('criminal', 'spy', 'noble', 'knight', 'soldier'): choice(s, 'tools', 1, ids('tool', GAMES), 'Игровой набор')
        if b['id'] in ('entertainer', 'gladiator', 'outlander'): choice(s, 'tools', 1, ids('tool', MUSIC), 'Музыкальный инструмент')
        if b['id'] in ('folk_hero', 'guild_artisan'): choice(s, 'tools', 1, ids('tool', ARTISAN), 'Инструмент ремесленника')
        if b['id'] == 'guild_merchant': choice(s, 'trade', 1, ['tool:navigators-tools'] + languages, 'Инструменты навигатора или ещё один язык')
        if b['languages']: choice(s, 'languages', 2 if b['id'] in ('acolyte', 'sage') else 1, languages, 'Языки предыстории')

    race_langs = {
        'human': ['common'], 'elf': ['common', 'elvish'], 'dwarf': ['common', 'dwarvish'],
        'gnome': ['common', 'gnomish'], 'halfling': ['common', 'halfling'], 'tiefling': ['common', 'infernal'],
        'half-orc': ['common', 'orc'], 'half-elf': ['common', 'elvish'], 'dragonborn': ['common', 'draconic'],
        'goliath': ['common', 'giant'], 'hobgoblin': ['common', 'goblin'], 'aasimar': ['common', 'celestial'],
        'kenku': ['common', 'auran'], 'triton': ['common', 'primordial'], 'firbolg': ['common', 'elvish', 'giant'],
        'aarakocra': ['common', 'auran', 'aarakocra'], 'genasi': ['common', 'primordial'],
        'leonin': ['common', 'leonin'], 'loxodon': ['common', 'loxodon'], 'tortle': ['common', 'aquan'],
        'graceza': ['common', 'aquan'], 'grung': ['grung'], 'slimee': ['common', 'slimee'],
        'elkian': ['common', 'elvish'], 'drevan': ['common', 'sylvan'], 'mousefolk': ['common', 'mousefolk'],
    }
    for r in D.RACES:
        s = source('race:' + r['id'], r['name'], ids('language', race_langs.get(r['id'], ['common'])) + ids('skill', r.get('skills', [])))
        s['note'] = r['languages']
        if r.get('language_choices'): choice(s, 'languages', r['language_choices'], languages, 'Дополнительный язык')
        if r['id'] == 'florene': choice(s, 'languages', 2, languages, 'До двух языков носителя', optional=True)
        if r['id'] == 'bearfolk': choice(s, 'languages', 1, ids('language', ['north', 'shadow']), 'Северный или теневой')
        if r.get('skill_choices'):
            pool = ids('skill', ['acrobatics', 'deception', 'stealth', 'sleight']) if r['id'] == 'kenku' else ids('skill', ['athletics', 'intimidation', 'perception', 'survival']) if r['id'] == 'leonin' else skills
            choice(s, 'skills', r['skill_choices'], pool, 'Навыки расы')
        s['fixed'] += ids('weapon', inventory.RACE_WEAPONS.get(r['id'], []))
        if r['id'] == 'dwarf': choice(s, 'tools', 1, ids('tool', ['smiths-tools', 'brewers-supplies', 'masons-tools']), 'Инструменты дварфа')
        if r['id'] == 'warforged': choice(s, 'tools', 1, tools, 'Инструмент специальной сборки')
        if r['id'] == 'hobgoblin':
            s['fixed'].append('armor:light')
            choice(s, 'weapons', 2, ['weapon:' + w['id'] for w in EQUIPMENT['weapons'] if w['category'] == 'martial'], 'Боевая подготовка')
        for sub in r.get('subraces', []):
            ss = source(f"sub:{r['id']}:{sub['id']}", sub['name'], ids('skill', sub.get('skills', [])))
            if r['id'] == 'elf':
                ss['fixed'] += ids('weapon', inventory.RACE_WEAPONS.get(sub['id'], []))
                if sub['id'] == 'high': choice(ss, 'languages', 1, languages, 'Дополнительный язык')
            if r['id'] == 'human' and sub['id'] == 'variant': choice(ss, 'skills', 1, skills, 'Навык человека')
            if r['id'] == 'dwarf' and sub['id'] == 'mountain': ss['fixed'] += ['armor:light', 'armor:medium']
            if r['id'] == 'gnome' and sub['id'] == 'rock': ss['fixed'].append('tool:tinkers-tools')
            if r['id'] == 'manikin' and sub['id'] == 'tamer': ss['fixed'].append('tool:disguise-kit')
    s = source('feat:skilled', 'Одарённый')
    choice(s, 'training', 3, skills + tools, 'Три навыка или инструмента в любой комбинации')
    for level in (1, 6, 14):
        s = source(f'feature:ranger:enemy-language:{level}', 'Избранный враг')
        s.update(cls='ranger', sub='', level=level, excludes='favored_foe')
        choice(s, 'language', 1, languages, 'Язык избранного врага (если у врагов нет языка — любой)')
    s = source('feat:linguist', 'Языковед')
    choice(s, 'languages', 3, languages, 'Дополнительные языки')
    for key, fixed in [('lightly_armored', ['armor:light']), ('moderately_armored', ['armor:medium', 'armor:shield']),
                       ('heavily_armored', ['armor:heavy']), ('tavern_brawler', ['weapon:improvised'])]:
        source('feat:' + key, D.FEATS_BY_ID[key]['name'], fixed)
    # Прямые выдачи умений класса/подкласса также видны в редакторе с нужного уровня.
    by_name = {r['name'].casefold(): r['id'] for r in catalog()}
    by_name.update({'язык великанов': 'language:giant', 'драконий язык': 'language:draconic',
                    'первичный язык': 'language:primordial'})
    feature_lists = [(c, '', rows) for c, rows in classes_data.FEATURES.items()]
    feature_lists += [(c, sub, rows) for (c, sub), rows in classes_data.SUBFEATURES.items()]
    for cls, sub, rows in feature_lists:
        for number, f in enumerate(rows):
            meta = f[3] if len(f) > 3 and isinstance(f[3], dict) else {}
            fx = meta.get('fx') or {}
            if not isinstance(fx, dict): continue
            fixed = []
            for text in fx.get('prof', []):
                for name in text.split(','):
                    ident = by_name.get(name.strip().casefold())
                    if ident: fixed.append(ident)
            fixed += [x for x in ids('skill', fx.get('skills', [])) + ids('weapon', fx.get('weapons', [])) if x in index()]
            if fx.get('martial'): fixed.append('weapon:martial')
            if not fixed and not any(x in fx.get('prof', []) for x in ('Два языка', 'Один игровой набор')): continue
            key = f'feature:{cls}:{sub}:{number}'
            s = source(key, f[1], list(dict.fromkeys(fixed)))
            s.update(cls=cls, sub=sub, level=f[0])
            if 'Два языка' in fx.get('prof', []): choice(s, 'languages', 2, languages, 'Дополнительные языки')
            if 'Один игровой набор' in fx.get('prof', []): choice(s, 'tools', 1, ids('tool', GAMES), 'Игровой набор')
    return out


def active_sources(data):
    base = [f"class:{data.get('class', '')}", f"race:{data.get('race', '')}",
            f"sub:{data.get('race', '')}:{data.get('subrace', '')}", f"bg:{data.get('background', '')}"] + [f'feat:{f}' for f in data.get('feats', [])]
    try: level = int(data.get('level') or 1)
    except (TypeError, ValueError): level = 1
    return base + [key for key, src in rules().items() if src.get('cls') and src['cls'] == data.get('class')
                   and src.get('excludes') not in (data.get('choices') or {}).get('tce_ranger', [])
                   and (not src['sub'] or src['sub'] == data.get('subclass')) and level >= src['level']]


def clean_ids(value):
    known = index()
    return list(dict.fromkeys(x for x in value if isinstance(x, str) and x in known))[:len(known)] if isinstance(value, list) else []


def migrate(data):
    """Ленивое преобразование старого листа без изменения произвольного текста."""
    out = dict(data)
    out['proficiency_ids'] = clean_ids(data.get('proficiency_ids', []))
    raw = data.get('proficiency_choices')
    out['proficiency_choices'] = {k: clean_ids(v) for k, v in raw.items() if isinstance(k, str) and len(k) < 180} if isinstance(raw, dict) else {}
    old_skilled = (data.get('choices') or {}).get('skilled_skills', [])
    if 'skilled' in data.get('feats', []) and old_skilled:
        out['proficiency_choices'].setdefault('feat:skilled:training', ids('skill', old_skilled)[:3])
    if data.get('proficiency_version') == 1:
        # Only additions to the old API field are imported. The snapshot prevents
        # a removed structured choice from reappearing as an extra proficiency.
        represented = set(data.get('proficiency_skills_snapshot', []))
        represented.update(x[6:] for values in out['proficiency_choices'].values() for x in values if x.startswith('skill:'))
        out['proficiency_ids'] = clean_ids(out['proficiency_ids'] + ids('skill', [x for x in data.get('skills', []) if x not in represented]))
        return out
    known = index()
    names = {r['name'].casefold(): r['id'] for r in known.values()}
    import re
    for key in ('languages', 'proficiencies'):
        for name in re.split(r'[,;\n]', str(data.get(key) or '')):
            ident = names.get(name.strip().casefold())
            if ident and ident not in out['proficiency_ids']: out['proficiency_ids'].append(ident)
    remaining = ids('skill', data.get('skills') or [])
    for src in active_sources(data):
        for c in rules().get(src, {}).get('choices', []):
            if c['key'] != 'skills': continue
            selected = [x for x in remaining if x in c['pool']][:c['n']]
            out['proficiency_choices'].setdefault(src + ':' + c['key'], selected)
            remaining = [x for x in remaining if x not in selected]
    out['proficiency_ids'] += [x for x in remaining if x in known and x not in out['proficiency_ids']]
    old_tool = (data.get('choices') or {}).get('dwarf_tool', [])
    tool_map = {'smith': 'smiths-tools', 'brewer': 'brewers-supplies', 'mason': 'masons-tools'}
    if old_tool and old_tool[0] in tool_map:
        out['proficiency_choices'].setdefault('race:dwarf:tools', ['tool:' + tool_map[old_tool[0]]])
    out['proficiency_version'] = 1
    return out


def resolve(data):
    data = migrate(data)
    known, defs, fixed, choices, notes = index(), rules(), {}, [], []
    for key in active_sources(data):
        src = defs.get(key)
        if not src: continue
        if src.get('note'): notes.append(src['note'])
        for ident in src['fixed']:
            if ident in fixed and known[ident]['kind'] in ('skill', 'tool'):
                kind = known[ident]['kind']
                choices.append(dict(id='replace:' + key + ':' + ident, n=1,
                                    pool=[r['id'] for r in known.values() if r['kind'] == kind],
                                    label=src['name'] + ': замена повторного владения «' + known[ident]['name'] + '»', optional=False))
            fixed.setdefault(ident, []).append(src['name'])
        for c in src['choices']:
            choices.append(dict(c, id=key + ':' + c['key'], label=src['name'] + ': ' + c['label']))
    owned = dict(fixed)
    selected, pending, errors = {}, [], []
    for c in choices:
        raw = data['proficiency_choices'].get(c['id'], [])
        values = [x for x in raw if x in c['pool'] and x not in owned][:c['n']]
        if values != raw: errors.append(c['label'] + ': недопустимый, повторный или лишний выбор')
        selected[c['id']] = values
        c['selected'] = values
        for ident in values: owned[ident] = [c['label']]
        if len(values) < c['n'] and not c.get('optional'):
            pending.append(dict(id=c['id'], label=c['label'], missing=c['n'] - len(values)))
    for ident in data['proficiency_ids']:
        owned.setdefault(ident, ['Дополнительно / прежняя запись'])
    return dict(fixed=fixed, owned=owned, choices=choices, selected=selected, pending=pending, errors=errors, notes=notes)


def clean(data):
    out = migrate(data)
    result = resolve(out)
    out['proficiency_choices'] = {k: v for k, v in result['selected'].items() if v}
    # Совместимость с существующими расчётами навыков и повышением уровня.
    out['skills'] = [x[6:] for x in result['owned'] if x.startswith('skill:') and x not in result['fixed']]
    out['proficiency_skills_snapshot'] = list(out['skills'])
    # Единственный выбор инструмента дварфа; старый механизм эффектов остаётся совместимым.
    mapping = {'tool:smiths-tools': 'smith', 'tool:brewers-supplies': 'brewer', 'tool:masons-tools': 'mason'}
    choices = dict(out.get('choices') or {})
    choices.pop('dwarf_tool', None)
    choices.pop('skilled_skills', None)
    picked = out['proficiency_choices'].get('race:dwarf:tools', [])
    if picked: choices['dwarf_tool'] = [mapping[picked[0]]]
    out['choices'] = choices
    return out


def sheet(data, fx=None):
    result = resolve(data)
    owned, known = result['owned'], index()
    fx = fx or {}
    for kind, key in [('skill', 'skills'), ('save', 'saves'), ('weapon', 'weapons')]:
        for ident in ids(kind, fx.get(key, [])):
            if ident in known: owned.setdefault(ident, ['Умение'])
    if fx.get('martial'): owned.setdefault('weapon:martial', ['Умение'])
    if fx.get('all_saves'):
        for ident, row in known.items():
            if row['kind'] == 'save': owned.setdefault(ident, ['Умение'])
    names = {r['name'].casefold(): r['id'] for r in known.values()}
    for text in fx.get('prof', []):
        for name in text.split(','):
            ident = names.get(name.strip().casefold())
            if ident: owned.setdefault(ident, ['Умение'])
    result['groups'] = [dict(kind=k, name=n, items=[dict(r, sources=owned[r['id']]) for r in catalog() if r['kind'] == k and r['id'] in owned]) for k, n in GROUPS]
    return result


def seed_catalog(db, now):
    """Идемпотентное наполнение. Редактируемые статьи Мастера не перезаписываются."""
    db.execute('CREATE TABLE IF NOT EXISTS proficiency_catalog (id TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, data TEXT NOT NULL, article_id INTEGER REFERENCES articles(id) ON DELETE SET NULL)')
    for row in catalog():
        old = db.execute('SELECT article_id FROM proficiency_catalog WHERE id = ?', (row['id'],)).fetchone()
        if old:
            db.execute('UPDATE proficiency_catalog SET kind=?, name=?, data=? WHERE id=?',
                       (row['kind'], row['name'], json.dumps(row, ensure_ascii=False), row['id']))
            if row['kind'] == 'language' and old[0] is not None:
                article = db.execute('SELECT title, content FROM articles WHERE id=?', (old[0],)).fetchone()
                if article:
                    title = row['wiki'] if article[0] == f"{row['name']} — владение" else article[0]
                    content = '\n\n'.join(part for part in article[1].split('\n\n')
                        if part not in (
                            f"Источник: {row['source']}.",
                            'Владение выбирается в редакторе персонажа, раздел «Владения и языки».',
                            '[Правила языков (2014)](https://www.dndbeyond.com/sources/dnd/basic-rules-2014/personality-and-background)',
                        ))
                    if title != article[0] or content != article[1]:
                        db.execute('UPDATE articles SET title=?, title_key=?, content=? WHERE id=?',
                                   (title, ' '.join(title.split()).casefold(), content, old[0]))
            continue
        title = row['wiki']
        key = ' '.join(title.split()).casefold()
        content = row['description'] if row['kind'] == 'language' else f"{row['description']}\n\nИсточник: {row['source']}.\n\nВладение выбирается в редакторе персонажа, раздел «Владения и языки»."
        if row['kind'] != 'language':
            content += '\n\n[Правила снаряжения (2014)](https://www.dndbeyond.com/sources/dnd/basic-rules-2014/equipment)'
        category = 'Народы / Языки' if row['kind'] == 'language' else 'Ресурсы / Правила / Владения'
        db.execute('INSERT OR IGNORE INTO articles (title, title_key, category, content, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)',
                   (title, key, category, content, now, now))
        aid = db.execute('SELECT id FROM articles WHERE title_key=?', (key,)).fetchone()[0]
        db.execute('INSERT INTO proficiency_catalog VALUES (?, ?, ?, ?, ?)',
                   (row['id'], row['kind'], row['name'], json.dumps(row, ensure_ascii=False), aid))
