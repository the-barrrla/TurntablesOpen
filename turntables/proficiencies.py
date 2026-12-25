"""Структурированные владения D&D 5e 2014. Правила выбора общие для листа и редактора.

Снаряжение и тексты рас/классов берутся из справочников проекта. Базовые языки:
https://www.dndbeyond.com/sources/dnd/basic-rules-2014/personality-and-background
Инструменты: https://www.dndbeyond.com/sources/dnd/basic-rules-2014/equipment
Владение не добавляет сам предмет в инвентарь.
"""
import json
from functools import lru_cache
from pathlib import Path

from turntables import backgrounds_data, feats_data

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
] + backgrounds_data.LANGUAGES
ARTISAN = ['alchemists-supplies', 'brewers-supplies', 'calligraphers-supplies', 'carpenters-tools',
           'cartographers-tools', 'cobblers-tools', 'cooks-utensils', 'glassblowers-tools',
           'jewelers-tools', 'leatherworkers-tools', 'masons-tools', 'painters-supplies',
           'potters-tools', 'smiths-tools', 'tinkers-tools', 'weavers-tools', 'woodcarvers-tools']
# Кто говорит и чем пишут — таблица «Языки» на ширме и страница языка. Нет «кто говорит» — сайт пишет расы, которые знают
# язык сразу. Мастер меняет оба поля в справочнике (turntables/homebrew.py)
LANGUAGE_USE = {
    'common': ('люди и почти все', 'общая'), 'giant': ('великаны, огры', 'дварфийская'), 'gnomish': ('гномы', 'дварфийская'),
    'goblin': ('гоблиноиды', 'дварфийская'), 'dwarvish': ('дварфы', 'дварфийская'), 'orc': ('орки', 'дварфийская'),
    'halfling': ('полурослики', 'общая'), 'elvish': ('эльфы', 'эльфийская'), 'abyssal': ('демоны', 'инфернальная'),
    'deep-speech': ('иллитиды, бехолдеры', ''), 'draconic': ('драконы, драконорождённые', 'драконья'),
    'infernal': ('дьяволы', 'инфернальная'), 'celestial': ('небожители', 'небесная'), 'primordial': ('элементали', 'дварфийская'),
    'undercommon': ('торговцы Подземья', 'эльфийская'), 'sylvan': ('феи', 'эльфийская'),
    'aquan': ('элементали воды', 'дварфийская'), 'auran': ('элементали воздуха', 'дварфийская'),
    'ignan': ('элементали огня', 'дварфийская'), 'terran': ('элементали земли', 'дварфийская'),
    'druidic': ('друиды', ''), 'thieves-cant': ('плуты и преступный мир', 'тайные знаки'),
    'aarakocra': ('ааракокры', ''), 'leonin': ('леонины', ''), 'loxodon': ('локсодоны', ''), 'grung': ('грунги', ''),
    'minotaur': ('минотавры', ''), 'vedalken': ('ведалкены', ''), 'gith': ('гитъянки и гитцераи', ''),
    'slimee': ('склизыши', ''), 'mousefolk': ('мышинцы', ''), 'kraul': ('краулы', ''), 'quori': ('куори, калаштары', ''),
}
LANGUAGE_DESC = {}     # своё описание языка (правка Мастера, turntables/homebrew.py)
LANGUAGE_OWN = set()   # свои языки Мастера: у них страница в справочнике, а не статья вики
MUSIC = ['bagpipes', 'drum', 'dulcimer', 'flute', 'lute', 'lyre', 'horn', 'pan-flute', 'shawm', 'viol']
GAMES = ['dice-set', 'dragonchess-set', 'playing-cards', 'three-dragon-ante']
TOOL_GROUPS = {'artisan': 'Ремесленные', 'music': 'Музыкальные', 'games': 'Игровые', 'kit': 'Наборы'}
_TOOL_BASE = {'artisan': ARTISAN, 'music': MUSIC, 'games': GAMES}


def tool_group_of(it):
    """Вид инструмента: выбор Мастера (tool_group своего или правленого, turntables/homebrew.py) или по справочным спискам."""
    if it.get('tool_group') in TOOL_GROUPS:
        return it['tool_group']
    return next((k for k, lst in _TOOL_BASE.items() if it.get('id') in lst), 'kit')


def tool_ids(group):
    """Инструменты вида для выборов («музыкальный инструмент»): справочный порядок, потом свои Мастера."""
    tools = {it['id']: it for it in EQUIPMENT['gear'] if it.get('kind') == 'tool'}
    base = [i for i in _TOOL_BASE.get(group, []) if i not in tools or tool_group_of(tools[i]) == group]
    return ids('tool', base + [i for i, it in tools.items() if i not in base and tool_group_of(it) == group])
# Языки рас по справочнику. Раса с полем grants (правка Мастера или своя, turntables/homebrew.py) берёт выдачи оттуда.
RACE_LANGS = {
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
BG_TOOLS = {
    'charlatan': ['disguise-kit', 'forgery-kit'], 'criminal': ['thieves-tools'], 'spy': ['thieves-tools'],
    'entertainer': ['disguise-kit'], 'gladiator': ['disguise-kit'], 'folk_hero': ['vehicles-land'],
    'hermit': ['herbalism-kit'], 'sailor': ['navigators-tools', 'vehicles-water'],
    'pirate': ['navigators-tools', 'vehicles-water'], 'soldier': ['vehicles-land'],
    'urchin': ['disguise-kit', 'thieves-tools'],
}
# Наборы для выборов: «язык», «навык», «инструмент», «оружие» и т. п. раскрываются по справочнику при сборке правил,
# поэтому в выбор сами попадают свои языки и инструменты Мастера.
POOL_NAMES = {'language': 'любой язык', 'skill': 'любой навык', 'tool': 'любой инструмент', 'weapon': 'любое оружие',
              'simple': 'простое оружие', 'martial': 'воинское оружие', 'games': 'игровой набор', 'music': 'музыкальный инструмент',
              'artisan': 'инструмент ремесленника'}


def _grant_choice(key, n, pool, label, optional=False):
    out = dict(key=key, n=n, pool=list(pool) if isinstance(pool, (list, tuple)) else pool, label=label)
    if optional:
        out['optional'] = True
    return out


def default_grants(kind, rec, race=None):
    """Владения, которые запись даёт по справочнику: {"fixed": [id], "choices": [{key, n, pool, label, optional}]}.
    pool — список id или имя набора из POOL_NAMES. kind: race, sub (нужна race), bg, feat."""
    from turntables import inventory
    rid = rec.get('id')
    fixed, choices = [], []
    if kind == 'race':
        fixed = ids('language', RACE_LANGS.get(rid, ['common'])) + ids('skill', rec.get('skills', []))
        if rec.get('language_choices'):
            choices.append(_grant_choice('languages', rec['language_choices'], 'language', 'Дополнительный язык'))
        if rid == 'florene':
            choices.append(_grant_choice('languages', 2, 'language', 'До двух языков носителя', optional=True))
        if rid == 'bearfolk':
            choices.append(_grant_choice('languages', 1, ids('language', ['north', 'shadow']), 'Северный или теневой'))
        if rec.get('skill_choices'):
            pool = ids('skill', ['acrobatics', 'deception', 'stealth', 'sleight']) if rid == 'kenku' else \
                ids('skill', ['athletics', 'intimidation', 'perception', 'survival']) if rid == 'leonin' else 'skill'
            choices.append(_grant_choice('skills', rec['skill_choices'], pool, 'Навыки расы'))
        fixed += ids('weapon', inventory.RACE_WEAPONS.get(rid, []))
        if rid == 'dwarf':
            choices.append(_grant_choice('tools', 1, ids('tool', ['smiths-tools', 'brewers-supplies', 'masons-tools']), 'Инструменты дварфа'))
        if rid == 'warforged':
            choices.append(_grant_choice('tools', 1, 'tool', 'Инструмент специальной сборки'))
        if rid == 'hobgoblin':
            fixed.append('armor:light')
            choices.append(_grant_choice('weapons', 2, 'martial', 'Боевая подготовка'))
    elif kind == 'sub':
        race_id, sid = (race or {}).get('id'), rid
        fixed = ids('skill', rec.get('skills', []))
        if race_id == 'elf':
            fixed += ids('weapon', inventory.RACE_WEAPONS.get(sid, []))
            if sid == 'high':
                choices.append(_grant_choice('languages', 1, 'language', 'Дополнительный язык'))
        if race_id == 'human' and sid == 'variant':
            choices.append(_grant_choice('skills', 1, 'skill', 'Навык человека'))
        if race_id == 'dwarf' and sid == 'mountain':
            fixed += ['armor:light', 'armor:medium']
        if race_id == 'gnome' and sid == 'rock':
            fixed.append('tool:tinkers-tools')
        if race_id == 'manikin' and sid == 'tamer':
            fixed.append('tool:disguise-kit')
    elif kind == 'bg':
        fixed = ids('skill', rec.get('skills', [])) + ids('tool', BG_TOOLS.get(rid, []))
        if rid in ('criminal', 'spy', 'noble', 'knight', 'soldier'):
            choices.append(_grant_choice('tools', 1, 'games', 'Игровой набор'))
        if rid in ('entertainer', 'gladiator', 'outlander'):
            choices.append(_grant_choice('tools', 1, 'music', 'Музыкальный инструмент'))
        if rid in ('folk_hero', 'guild_artisan'):
            choices.append(_grant_choice('tools', 1, 'artisan', 'Инструмент ремесленника'))
        if rid == 'guild_merchant':
            choices.append(_grant_choice('trade', 1, ['tool:navigators-tools', 'language'], 'Инструменты навигатора или ещё один язык'))
        if rec.get('languages'):
            choices.append(_grant_choice('languages', 2 if rid in ('acolyte', 'sage') else 1, 'language', 'Языки предыстории'))
    elif kind == 'feat':
        if rid in feats_data.GRANTS:            # черты дополнительных книг
            return feats_data.GRANTS[rid]
        if rid == 'skilled':
            choices.append(_grant_choice('training', 3, ['skill', 'tool'], 'Три навыка или инструмента в любой комбинации'))
        if rid == 'linguist':
            choices.append(_grant_choice('languages', 3, 'language', 'Дополнительные языки'))
        fixed = {'lightly_armored': ['armor:light'], 'moderately_armored': ['armor:medium', 'armor:shield'],
                 'heavily_armored': ['armor:heavy'], 'tavern_brawler': ['weapon:improvised']}.get(rid, [])
    return {'fixed': fixed, 'choices': choices}


def grants_of(kind, rec, race=None):
    """Выдачи записи: правка Мастера или своя запись (поле grants) — иначе справочные."""
    g = rec.get('grants')
    return g if isinstance(g, dict) else default_grants(kind, rec, race)


PLAIN = ('simple', 'martial')       # огнестрельным владеют целиком (weapon:firearm), по видам его не выбирают


@lru_cache(maxsize=1)
def catalog():
    from turntables import dnd_data as D
    rows = []

    def add(kind, ident, name, desc, group='', source='Справочник проекта; D&D 5e 2014 / SRD 5.1'):
        rows.append(dict(id=f'{kind}:{ident}', kind=kind, name=name, description=desc,
                         group=group, source=source,
                         wiki=name if kind == 'language' else f'{name} — владение'))
        if kind == 'language':
            rows[-1]['url'] = f'/ref/languages/{ident}'

    for ident, name, group in LANGUAGES:
        desc = f'Язык: {name}. Категория: {group}.'
        if group == 'диалект первичного':
            desc += ' Носители диалектов первичного понимают друг друга.'
        if group != 'обычный':
            desc += ' Выбор вне расового или классового умения согласуйте с Мастером.'
        if ident == 'thieves-cant':
            desc += ' Условные слова и знаки плутов, а не самостоятельный разговорный язык.'
        add('language', ident, name, LANGUAGE_DESC.get(ident) or desc, group,
            'Свой язык Мастера' if ident in LANGUAGE_OWN
            else 'Правила языков D&D 5e 2014' if group in ('обычный', 'экзотический', 'диалект первичного', 'тайный')
            else backgrounds_data.BOOKS['GGtR'] if ident in {x[0] for x in backgrounds_data.LANGUAGES}
            else 'Описание соответствующей расы в справочнике проекта' + (' (homebrew)' if group == 'авторский' else ''))
    for it in EQUIPMENT['gear']:
        if it.get('kind') != 'tool':
            continue
        group = TOOL_GROUPS[tool_group_of(it)]
        add('tool', it['id'], it['name'], 'Бонус мастерства к проверкам с этим инструментом или набором. Характеристику определяет задача. Сам предмет приобретается отдельно.', group)
    for ident, name in [('vehicles-land', 'Наземный транспорт'), ('vehicles-water', 'Водный транспорт')] + backgrounds_data.VEHICLES:
        add('tool', ident, name, 'Бонус мастерства к проверкам управления этим видом транспорта в сложных условиях.', 'Транспорт')
    for ident, name in [('light', 'Лёгкие доспехи'), ('medium', 'Средние доспехи'), ('heavy', 'Тяжёлые доспехи'), ('shield', 'Щиты')]:
        add('armor', ident, name, 'Позволяет использовать эту категорию защиты без штрафов за отсутствие владения. Не выдаёт доспех или щит.')
    for ident, name in [('simple', 'Простое оружие'), ('martial', 'Воинское оружие'), ('firearm', 'Огнестрельное оружие'), ('improvised', 'Импровизированное оружие')]:
        add('weapon', ident, name, 'Бонус мастерства к броскам атаки оружием этой категории.')
    for w in EQUIPMENT['weapons']:
        if w['category'] in PLAIN:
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


OWN_CLASS = {}          # {свой класс: {"fixed": [владения], "choices": [(ключ, сколько, [из чего], подпись)]}}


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

    known = index()

    def source(key, name, fixed=()):
        out[key] = dict(name=name, fixed=[x for x in fixed if x in known], choices=[])   # язык «нет в мире» — не выдаётся
        return out[key]

    def choice(s, key, n, pool, label, optional=False):
        s['choices'].append(dict(key=key, n=n, pool=list(pool), label=label, optional=optional))

    for c in D.CLASSES:
        if c['id'] in OWN_CLASS:            # свой класс: владения и выборы задал Мастер (turntables/class_forge.py)
            s = source('class:' + c['id'], c['name'], ids('save', c['saves']) + OWN_CLASS[c['id']]['fixed'])
            choice(s, 'skills', c['skill_count'], ids('skill', c['skill_list']), 'Навыки класса')
            for key, n, pool, label in OWN_CLASS[c['id']]['choices']:
                choice(s, key, n, [x for x in pool if x in known], label)
            continue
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
        if c['id'] == 'bard': choice(s, 'tools', 3, tool_ids('music'), 'Музыкальные инструменты')
        if c['id'] == 'monk': choice(s, 'tools', 1, tool_ids('artisan') + tool_ids('music'), 'Инструмент ремесленника или музыкальный')
        if c['id'] == 'artificer': choice(s, 'tools', 1, tool_ids('artisan'), 'Инструмент ремесленника')

    from turntables import multiclass as MC
    for c in D.CLASSES:               # владения второго и следующих классов — свой, меньший набор (Книга игрока, стр. 164)
        fixed, picks = MC.PROF[c['id']]
        s = source('multiclass:' + c['id'], c['name'] + ' (новый класс)', fixed + MC.SECRET.get(c['id'], []))
        for key, n, pool, label in picks:
            choice(s, key, n, skills if pool == 'skill:*' else ids('skill', c['skill_list']) if pool == 'skill:class' else tool_ids(pool), label)

    expand = {'language': languages, 'skill': skills, 'tool': tools,
              'weapon': ['weapon:' + w['id'] for w in EQUIPMENT['weapons'] if w['category'] in PLAIN],
              'simple': ['weapon:' + w['id'] for w in EQUIPMENT['weapons'] if w['category'] == 'simple'],
              'martial': ['weapon:' + w['id'] for w in EQUIPMENT['weapons'] if w['category'] == 'martial'],
              'games': tool_ids('games'), 'music': tool_ids('music'), 'artisan': tool_ids('artisan')}

    def pool_of(pool):
        out = []
        for t in (pool if isinstance(pool, list) else [pool]):
            out += expand.get(t, [t])
        return [x for x in dict.fromkeys(out) if x in known]

    def granted(key, name, g):
        s = source(key, name, dict.fromkeys(g.get('fixed') or []))
        for c in g.get('choices') or []:
            if c.get('n'):
                choice(s, c['key'], int(c['n']), pool_of(c.get('pool')), c.get('label') or 'На выбор', bool(c.get('optional')))
        return s

    for b in D.BACKGROUNDS:
        s = granted('bg:' + b['id'], b['name'], grants_of('bg', b))
        if b.get('spec_grants'):               # свои владения у каждого варианта (Дом Эберрона, фракция Сигила)
            s['spec'] = D.bg_spec_set(b)
            for ident, name, g in zip(D.bg_spec_ids(b), b['spec'][1], b['spec_grants']):
                granted(f"bg:{b['id']}:{ident}", name, g)
    for r in D.RACES:
        s = granted('race:' + r['id'], r['name'], grants_of('race', r))
        s['note'] = r['languages']
        for sub in r.get('subraces', []):
            granted(f"sub:{r['id']}:{sub['id']}", sub['name'], grants_of('sub', sub, r))
    for f in D.FEATS:
        g = grants_of('feat', f)
        if g.get('fixed') or g.get('choices'):
            granted('feat:' + f['id'], f['name'], g)
    for level in (1, 6, 14):
        s = source(f'feature:ranger:enemy-language:{level}', 'Избранный враг')
        s.update(cls='ranger', sub='', level=level, excludes='favored_foe')
        choice(s, 'language', 1, languages, 'Язык избранного врага (если у врагов нет языка — любой)')
    # Прямые выдачи умений класса/подкласса также видны в редакторе с нужного уровня.
    by_name = {r['name'].casefold(): r['id'] for r in catalog()}
    by_name.update({'язык великанов': 'language:giant', 'драконий язык': 'language:draconic',
                    'первичный язык': 'language:primordial'})
    feature_lists = [(c, '', rows) for c, rows in classes_data.FEATURES.items()]
    feature_lists += [(c, sub, rows) for (c, sub), rows in classes_data.SUBFEATURES.items()]
    for cls, sub, rows in feature_lists:
        for number, f in enumerate(rows):
            meta = f[3] if len(f) > 3 and isinstance(f[3], dict) else {}
            if meta.get('prof_pick'):          # владение, которое меняют после отдыха («Шёпот мёртвых»): (ключ, сколько, из чего, подпись)
                key, n, pool, label = meta['prof_pick']
                s = source(f'feature:{cls}:{sub}:{key}', f[1])
                s.update(cls=cls, sub=sub, level=f[0])
                choice(s, key, n, pool_of(pool), label, True)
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
            if 'Один игровой набор' in fx.get('prof', []): choice(s, 'tools', 1, tool_ids('games'), 'Игровой набор')
    return out


def active_sources(data):
    from turntables import multiclass as MC
    base = [f"class:{data.get('class', '')}", f"race:{data.get('race', '')}",
            f"sub:{data.get('race', '')}:{data.get('subrace', '')}", f"bg:{data.get('background', '')}"] + [f'feat:{f}' for f in data.get('feats', [])]
    of = {c['id']: c for c in MC.classes(data)}         # класс → его подкласс и уровень
    more = [f'multiclass:{c}' for c in of if c != data.get('class')]
    spec = rules().get(base[3], {}).get('spec')
    base += [f'{base[3]}:{x}' for x in (data.get('choices') or {}).get(spec) or []] if spec else []
    return base + more + [key for key, src in rules().items() if src.get('cls') in of
                          and src.get('excludes') not in (data.get('choices') or {}).get('tce_ranger', [])
                          and (not src['sub'] or src['sub'] == of[src['cls']]['sub']) and of[src['cls']]['level'] >= src['level']]


def clean_ids(value):
    known = index()
    return list(dict.fromkeys(x for x in value if isinstance(x, str) and x in known))[:len(known)] if isinstance(value, list) else []


def distribute(idents, places):
    """Раздать владения по местам выбора, закрыв как можно больше мест: places — [(ключ места, пул)], место на одно
    владение; раньше в списке — важнее. {ключ: [id]}. «Кто первый, тот и забрал» не годится: лютня заняла бы место
    монаха «инструмент ремесленника или музыкальный», и Чужеземцу с одними алхимическими инструментами не хватило бы."""
    pools, holder = [set(pool) for _, pool in places], {}

    def seat(i, seen):
        for x in idents:
            if x in pools[i] and x not in seen:
                seen.add(x)
                if x not in holder or seat(holder[x], seen):
                    holder[x] = i
                    return True
        return False
    for i in range(len(places)):
        seat(i, set())
    out = {}
    for x in idents:
        if x in holder:
            out.setdefault(places[holder[x]][0], []).append(x)
    return out


def migrate(data):
    """Ленивое преобразование старого листа без изменения произвольного текста."""
    out = dict(data)
    out['proficiency_ids'] = clean_ids(data.get('proficiency_ids', []))
    raw = data.get('proficiency_choices')
    out['proficiency_choices'] = {k: clean_ids(v) for k, v in raw.items() if isinstance(k, str) and len(k) < 180} if isinstance(raw, dict) else {}
    removed = clean_ids(data.get('proficiency_removed', []))
    # прежняя замена владения расы («Котёл Таши», swap:<источник>:<вид>:<id>) — теперь «убрано одно, дано другое»
    for key in [k for k in out['proficiency_choices'] if k.startswith('swap:')]:
        to, ident = out['proficiency_choices'].pop(key), ':'.join(key.split(':')[-2:])
        if len(to) == 1:
            removed = clean_ids(removed + [ident])
            out['proficiency_ids'] = clean_ids(out['proficiency_ids'] + to)
    out['proficiency_removed'] = removed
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
    sources = [(src, rules()[src]) for src in active_sources(data) if src in rules()]
    given = {x for _, s in sources for x in s['fixed']}      # навык предыстории или расы не занимает место выбора класса
    given.update(x for v in out['proficiency_choices'].values() for x in v)
    remaining = [x for x in ids('skill', data.get('skills') or []) if x not in given]
    places = [(src + ':' + c['key'], c['pool']) for src, s in sources for c in s['choices']
              if c['key'] == 'skills' and src + ':' + c['key'] not in out['proficiency_choices'] for _ in range(c['n'])]
    for key, selected in distribute(remaining, places).items():
        out['proficiency_choices'][key] = selected
        remaining = [x for x in remaining if x not in selected]
    out['proficiency_ids'] += [x for x in remaining if x in known and x not in out['proficiency_ids']]
    old_tool = (data.get('choices') or {}).get('dwarf_tool', [])
    tool_map = {'smith': 'smiths-tools', 'brewer': 'brewers-supplies', 'mason': 'masons-tools'}
    if old_tool and old_tool[0] in tool_map:
        out['proficiency_choices'].setdefault('race:dwarf:tools', ['tool:' + tool_map[old_tool[0]]])
    out['proficiency_version'] = 1
    return out


def resolve(data):
    """Владения героя по источникам. proficiency_removed — «Убрать у этого героя»: то, что дают раса, класс, предыстория,
    черта или умение, герой не получает; выбранное и данное отдельно (proficiency_ids) — сильнее. removed → {id: [источники]}."""
    data = migrate(data)
    known, defs, fixed, choices, notes = index(), rules(), {}, [], []
    cut, taken, errors = set(data['proficiency_removed']), {}, []
    for key in active_sources(data):
        src = defs.get(key)
        if not src: continue
        if src.get('note') and not cut.intersection(src['fixed']): notes.append(src['note'])
        for ident in src['fixed']:
            kind = known[ident]['kind']
            if (ident in fixed or ident in taken) and kind in ('skill', 'tool'):
                choices.append(dict(id='replace:' + key + ':' + ident, n=1,
                                    pool=[r['id'] for r in known.values() if r['kind'] == kind],
                                    label=src['name'] + ': замена повторного владения «' + known[ident]['name'] + '»', optional=False))
            if ident in cut:
                taken.setdefault(ident, []).append(src['name'])
                continue
            fixed.setdefault(ident, []).append(src['name'])
        for c in src['choices']:
            choices.append(dict(c, id=key + ':' + c['key'], label=src['name'] + ': ' + c['label']))
    owned = dict(fixed)
    selected, pending = {}, []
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
    return dict(fixed=fixed, owned=owned, choices=choices, selected=selected, pending=pending, errors=errors, notes=notes,
                removed={k: v for k, v in taken.items() if k not in owned})


def clean(data):
    out = migrate(data)
    result = resolve(out)
    out['proficiency_choices'] = {k: v for k, v in result['selected'].items() if v}
    out['proficiency_removed'] = list(result['removed'])
    if not out['proficiency_removed']: del out['proficiency_removed']       # пусто — ключа в листе нет, как раньше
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
    owned, known, cut = result['owned'], index(), result['removed']        # убранное не возвращают и числа умений
    fx = fx or {}
    for kind, key in [('skill', 'skills'), ('save', 'saves'), ('weapon', 'weapons')]:
        for ident in ids(kind, fx.get(key, [])):
            if ident in known and ident not in cut: owned.setdefault(ident, ['Умение'])
    if fx.get('martial') and 'weapon:martial' not in cut: owned.setdefault('weapon:martial', ['Умение'])
    if fx.get('all_saves'):
        for ident, row in known.items():
            if row['kind'] == 'save' and ident not in cut: owned.setdefault(ident, ['Умение'])
    names = {r['name'].casefold(): r['id'] for r in known.values()}
    for text in fx.get('prof', []):
        for name in text.split(','):
            ident = names.get(name.strip().casefold())
            if ident and ident not in cut: owned.setdefault(ident, ['Умение'])
    result['removed_items'] = [dict(known[k], sources=v) for k, v in cut.items()]
    result['groups'] = [dict(kind=k, name=n, items=[dict(r, sources=owned[r['id']]) for r in catalog() if r['kind'] == k and r['id'] in owned]) for k, n in GROUPS]
    return result


def seed_catalog(db, now):
    """Идемпотентное наполнение справочника. Статей в вики не заводит; прежние, которые никто не правил, убирает."""
    db.execute('CREATE TABLE IF NOT EXISTS proficiency_catalog (id TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, data TEXT NOT NULL, article_id INTEGER REFERENCES articles(id) ON DELETE SET NULL)')
    for row in catalog():
        data = json.dumps(row, ensure_ascii=False)
        old = db.execute('SELECT article_id FROM proficiency_catalog WHERE id = ?', (row['id'],)).fetchone()
        if old is None:
            db.execute('INSERT INTO proficiency_catalog VALUES (?, ?, ?, ?, NULL)', (row['id'], row['kind'], row['name'], data))
            continue
        db.execute('UPDATE proficiency_catalog SET kind=?, name=?, data=? WHERE id=?', (row['kind'], row['name'], data, row['id']))
        if old[0] is not None and not db.execute('SELECT 1 FROM revisions WHERE article_id=? LIMIT 1', (old[0],)).fetchone():
            db.execute('DELETE FROM articles WHERE id=?', (old[0],))
            db.execute('UPDATE proficiency_catalog SET article_id=NULL WHERE id=?', (row['id'],))
