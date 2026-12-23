"""Class starting equipment, PHB 2014 and Tasha's artificer.

A choice has alternatives; each alternative contains independent item slots.
A slot holds allowed catalog IDs and an exact quantity. Server and browser share
this schema. Equipment is granted only by the new-character transaction.
"""
import random
from collections import Counter
from werkzeug.datastructures import MultiDict
from turntables import backgrounds_data, dnd_data as D, inventory as I
from turntables.proficiencies import MUSIC

CATALOG = {**I.WEAPONS, **I.ARMOR, **I.GEAR}
SIMPLE = [k for k, v in I.WEAPONS.items() if v['category'] == 'simple' and not v.get('book')]
MARTIAL = [k for k, v in I.WEAPONS.items() if v['category'] == 'martial' and not v.get('book')]
MELEE = [k for k, v in I.WEAPONS.items() if not v.get('ranged') and not v.get('book')]
ARCANE = ['focus-crystal', 'focus-orb', 'focus-rod', 'focus-staff', 'focus-wand']
HOLY = ['holy-amulet', 'holy-emblem', 'holy-reliquary']
DRUID = ['druid-mistletoe', 'druid-totem', 'druid-staff', 'druid-wand']


def slot(pool, qty=1):
    return dict(pool=[pool] if isinstance(pool, str) else list(pool), qty=qty)


def option(label, *items, requires=None):
    return dict(label=label, items=list(items), requires=requires)


def choice(label, *options):
    return dict(label=label, options=list(options))


def one(label, *ids):
    return choice(label, *(option(CATALOG[k]['name'], slot(k)) for k in ids))


def category(label, pool):
    return choice(label, option(label, slot(pool)))


CROSSBOW = option('Лёгкий арбалет и 20 болтов', slot('crossbow-light'), slot('bolts', 20))
SIMPLE_OPTION = option('Простое оружие', slot(SIMPLE))
MARTIAL_CHOICE = choice('Воинское оружие', option('Оружие и щит', slot(MARTIAL), slot('shield')),
                       option('Два оружия', slot(MARTIAL), slot(MARTIAL)))
FOCUS = choice('Компоненты', option('Мешочек с компонентами', slot('component-pouch')),
               option('Магическая фокусировка', slot(ARCANE)))
PACK = one('Набор', 'pack-dungeoneer', 'pack-explorer')
RULES = {
 'artificer': dict(fixed=[slot('crossbow-light'), slot('bolts',20), slot('thieves-tools'), slot('pack-dungeoneer')], choices=[
     choice('Два простых оружия', option('Выберите каждое оружие', slot(SIMPLE), slot(SIMPLE))),
     one('Доспех', 'studded-leather-armor', 'scale-mail')]),
 'barbarian': dict(fixed=[slot('pack-explorer'),slot('javelin',4)], choices=[
     choice('Основное оружие', option('Секира',slot('greataxe')), option('Воинское рукопашное',slot([k for k in MARTIAL if k in MELEE]))),
     choice('Второе оружие',option('Два ручных топора',slot('handaxe',2)), SIMPLE_OPTION)]),
 'bard': dict(fixed=[slot('leather-armor'),slot('dagger')], choices=[
     choice('Оружие',option('Рапира',slot('rapier')),option('Длинный меч',slot('longsword')),SIMPLE_OPTION),
     one('Набор','pack-diplomat','pack-entertainer'), category('Музыкальный инструмент',MUSIC)]),
 'cleric': dict(fixed=[slot('shield')], choices=[
     choice('Оружие',option('Булава',slot('mace')),option('Боевой молот (при владении)',slot('warhammer'),requires='weapon:warhammer')),
     choice('Доспех',option('Чешуйчатый',slot('scale-mail')),option('Кожаный',slot('leather-armor')),option('Кольчуга (при владении)',slot('chain-mail'),requires='armor:heavy')),
     choice('Второе оружие',CROSSBOW,SIMPLE_OPTION),one('Набор','pack-priest','pack-explorer'),category('Священный символ',HOLY)]),
 'druid': dict(fixed=[slot('leather-armor'),slot('pack-explorer')],choices=[
     choice('Щит или оружие',option('Деревянный щит',slot('shield')),SIMPLE_OPTION),
     choice('Оружие',option('Скимитар',slot('scimitar')),option('Простое рукопашное',slot([k for k in SIMPLE if k in MELEE]))), category('Друидическая фокусировка',DRUID)]),
 'fighter': dict(fixed=[],choices=[
     choice('Доспех',option('Кольчуга',slot('chain-mail')),option('Кожаный доспех, длинный лук и 20 стрел',slot('leather-armor'),slot('longbow'),slot('arrows',20))),
     MARTIAL_CHOICE,choice('Запасное оружие',CROSSBOW,option('Два ручных топора',slot('handaxe',2))),PACK]),
 'monk': dict(fixed=[slot('dart',10)],choices=[choice('Оружие',option('Короткий меч',slot('shortsword')),SIMPLE_OPTION),PACK]),
 'paladin': dict(fixed=[slot('chain-mail')],choices=[MARTIAL_CHOICE,
     choice('Запасное оружие',option('Пять метательных копий',slot('javelin',5)),option('Простое рукопашное',slot([k for k in SIMPLE if k in MELEE]))),
     one('Набор','pack-priest','pack-explorer'),category('Священный символ',HOLY)]),
 'ranger': dict(fixed=[slot('longbow'),slot('quiver'),slot('arrows',20)],choices=[one('Доспех','scale-mail','leather-armor'),
     choice('Оружие',option('Два коротких меча',slot('shortsword',2)),option('Два простых рукопашных',slot([k for k in SIMPLE if k in MELEE]),slot([k for k in SIMPLE if k in MELEE]))),PACK]),
 'rogue': dict(fixed=[slot('leather-armor'),slot('dagger',2),slot('thieves-tools')],choices=[one('Оружие','rapier','shortsword'),
     choice('Второе оружие',option('Короткий лук, колчан и 20 стрел',slot('shortbow'),slot('quiver'),slot('arrows',20)),option('Короткий меч',slot('shortsword'))),
     one('Набор','pack-burglar','pack-dungeoneer','pack-explorer')]),
 'sorcerer': dict(fixed=[slot('dagger',2)],choices=[choice('Оружие',CROSSBOW,SIMPLE_OPTION),FOCUS,PACK]),
 'warlock': dict(fixed=[slot('leather-armor'),slot('dagger',2)],choices=[choice('Оружие',CROSSBOW,SIMPLE_OPTION),FOCUS,
     one('Набор','pack-scholar','pack-dungeoneer'),category('Дополнительное простое оружие',SIMPLE)]),
 'wizard': dict(fixed=[slot('spellbook')],choices=[one('Оружие','quarterstaff','dagger'),FOCUS,one('Набор','pack-scholar','pack-explorer')]),
}


def allowed(opt, calc):
    req = opt.get('requires')
    if not req: return True
    if req.startswith('weapon:'): return I.proficient_with(req.split(':')[1], calc)
    return req in calc['proficiencies']['owned']


def choose(class_id, calc, rng=None):
    """A uniformly chosen alternative, then each category choice independently."""
    rng = rng or random
    return [dict(option=(n := rng.choice([n for n, o in enumerate(c['options']) if allowed(o, calc)])),
                 items=[rng.choice(s['pool']) for s in c['options'][n]['items']]) for c in RULES[class_id]['choices']]


def resolve(class_id, selections, calc):
    if class_id not in RULES: raise ValueError('Выберите класс для стартового снаряжения.')
    rule = RULES[class_id]
    if not isinstance(selections,list) or len(selections) != len(rule['choices']):
        raise ValueError('Завершите выбор стартового снаряжения.')
    counts = Counter({})
    for s in rule['fixed']: counts[s['pool'][0]] += s['qty']
    for c, value in zip(rule['choices'],selections):
        if not isinstance(value,dict) or type(value.get('option')) is not int or not 0 <= value['option'] < len(c['options']):
            raise ValueError('Недопустимый вариант стартового снаряжения.')
        opt = c['options'][value['option']]
        picks = value.get('items')
        if not allowed(opt,calc) or not isinstance(picks,list) or len(picks) != len(opt['items']):
            raise ValueError('Проверьте владения и выбор предметов стартового снаряжения.')
        for item, spec in zip(picks,opt['items']):
            if not isinstance(item,str) or item not in spec['pool']: raise ValueError('Предмет не входит в выбранную категорию.')
            counts[item] += spec['qty']
    return counts


def unpacked(counts):
    """Наборы стартового снаряжения — сразу отдельными вещами (состав из справочника, turntables/packs.py):
    свечи и рационы тратятся по одной, а одинаковое (факелы из набора и отдельные) складывается в одну строку."""
    out = Counter()
    for ident, qty in counts.items():
        for part, n in (CATALOG[ident].get('contents') or [(ident, 1)]):
            out[part] += n * qty
    return out


def grant(db, character_id, counts, calc, timestamp):
    counts = unpacked(counts)
    for number,(ident, qty) in enumerate(counts.items()):
        form = I.catalog_form(CATALOG[ident]['name'])
        form['qty'] = str(qty)
        name,kind,qty,weight,data = I.clean_item(MultiDict(form))
        data['proficient'] = I.proficient_with(ident,calc)
        if ident == 'shield' and calc['cls']['id'] == 'druid': data['notes'] = 'Деревянный щит.'
        db.execute("INSERT INTO items (owner_kind,owner_id,name,kind,qty,weight,data,sort,created_at) VALUES ('pc',?,?,?,?,?,?,?,?)",
                   (character_id,name,kind,qty,weight,__import__('json').dumps(data,ensure_ascii=False),number,timestamp))


# --------------------------------------------------------------------------
# Снаряжение предысторий (Книга игрока): вещи — в инвентарь, монеты из кошеля — в кошелёк героя.
# Предмет: id из справочника снаряжения | ("свой предмет", количество) | {"pick": ключ выбора владения предыстории} —
# инструмент, которым игрок выбрал владеть («один вид ремесленных инструментов», «музыкальный инструмент»).
# --------------------------------------------------------------------------
def _own(name, qty=1, note=''):
    return dict(name=name, qty=qty, note=note)


BACKGROUND_KIT = {
    'acolyte': (15, ['holy-symbol', _own('Молитвенник', note='или молитвенный барабан'), _own('Палочка благовоний', 5), 'robes', 'clothes-common', 'pouch']),
    'charlatan': (15, ['clothes-fine', 'disguise-kit', _own('Приспособление для жульничества', note='на выбор: десять бутылей с подкрашенной жидкостью, шулерские кости, краплёные карты или кольцо-печатка выдуманного герцога'), 'pouch']),
    'criminal': (15, ['crowbar', _own('Тёмная одежда с капюшоном'), 'pouch']),
    'entertainer': (15, [{'pick': 'tools'}, _own('Подарок от поклонника', note='любовное письмо, локон волос или безделушка'), 'clothes-costume', 'pouch']),
    'gladiator': (15, [_own('Необычное оружие гладиатора', note='недорогое, но необычное: трезубец или сеть — добавьте выбранное оружие'), _own('Подарок от поклонника'), 'clothes-costume', 'pouch']),
    'folk_hero': (10, [{'pick': 'tools'}, 'shovel', 'pot-iron', 'clothes-common', 'pouch']),
    'guild_artisan': (15, [{'pick': 'tools'}, _own('Рекомендательное письмо гильдии'), 'clothes-travelers', 'pouch']),
    'guild_merchant': (15, [_own('Мул и телега'), _own('Рекомендательное письмо гильдии'), 'clothes-travelers', 'pouch']),
    'hermit': (5, [_own('Контейнер для свитков с молитвами и изысканиями'), 'blanket', 'clothes-common', 'herbalism-kit']),
    'noble': (25, ['clothes-fine', 'signet-ring', _own('Свиток с генеалогическим древом'), 'pouch']),
    'knight': (25, ['clothes-fine', 'signet-ring', _own('Свиток с родословной'), _own('Знак расположения', note='от дамы сердца или покровителя'), 'pouch']),
    'outlander': (10, ['quarterstaff', 'hunting-trap', _own('Трофей с убитого животного'), 'clothes-travelers', 'pouch']),
    'sage': (10, ['ink', 'ink-pen', 'small-knife', _own('Письмо от мёртвого коллеги', note='с вопросом, на который вы пока не можете ответить'), 'clothes-common', 'pouch']),
    'sailor': (10, ['club', 'rope-silk', _own('Талисман', note='кроличья лапка, камень с дыркой или безделушка'), 'clothes-common', 'pouch']),
    'soldier': (10, [_own('Знак отличия'), _own('Трофей с убитого врага', note='кинжал, сломанный клинок или кусок знамени'), {'pick': 'tools'}, 'clothes-common', 'pouch']),
    'urchin': (10, [_own('Маленький нож'), _own('Карта родного города'), _own('Ручная мышь'), _own('Безделушка в память о родителях'), 'clothes-common', 'pouch']),
}
BACKGROUND_KIT['spy'] = BACKGROUND_KIT['criminal']
BACKGROUND_KIT['pirate'] = BACKGROUND_KIT['sailor']
BACKGROUND_KIT.update(backgrounds_data.KITS)      # предыстории из дополнений


def background_kit(bg_id, data):
    """Что даёт предыстория: (монеты — золотые числом или {"sp": 1}, [(id справочника | None, название, количество, заметка)]). Инструмент «на выбор» —
    тот, владение которым игрок выбрал у предыстории; если выбор ещё не сделан — предмет-напоминание. Копия предыстории
    («Своя на основе») даёт то же, что основа, пока Мастер не очистил у неё поле «Снаряжение»."""
    rec = D.BACKGROUNDS_BY_ID.get(bg_id) or {}
    if 'kit' in rec:                              # вещи и монеты задал Мастер (turntables/background_edit.py)
        gold, items = rec['kit']['coins'], rec['kit']['items']
        gold = gold.get('gp', 0) if set(gold) <= {'gp'} else dict(gold)
    else:
        kit = rec['like'] if rec.get('like') and rec.get('equipment') else bg_id
        if kit not in BACKGROUND_KIT:
            return 0, []
        gold, items = BACKGROUND_KIT[kit]
    picks = (data.get('proficiency_choices') or {}) if isinstance(data, dict) else {}
    out = []
    for it in items:
        if isinstance(it, str):
            out.append((it, CATALOG[it]['name'], 1, ''))
        elif it.get('id') in CATALOG:
            out.append((it['id'], CATALOG[it['id']]['name'], it['qty'], it['note']))
        elif 'pick' in it:
            chosen = [x[5:] for x in picks.get(f"bg:{bg_id}:{it['pick']}", []) if x.startswith('tool:') and x[5:] in CATALOG]
            if chosen:
                out.append((chosen[0], CATALOG[chosen[0]]['name'], 1, ''))
            else:
                out.append((None, 'Инструмент предыстории', 1, 'выберите владение инструментом в листе и замените этот предмет'))
        else:
            out.append((None, it['name'], it['qty'], it['note']))
    return gold, out


def grant_background(db, character_id, bg_id, data, calc, timestamp, sort_from=100):
    """Кладёт вещи предыстории в инвентарь нового героя; возвращает монеты кошеля {"gp": 10} (их добавляют к монетам)."""
    import json
    gold, items = background_kit(bg_id, data)
    for number, (ident, name, qty, note) in enumerate(items):
        if ident:
            form = I.catalog_form(CATALOG[ident]['name'])
            form['qty'] = str(qty)
            if note: form['notes'] = note
        else:
            form = dict(name=name, kind='other', qty=str(qty), weight='0', notes=note)
        iname, kind, iqty, weight, d = I.clean_item(MultiDict(form))
        if ident:
            d['proficient'] = I.proficient_with(ident, calc)
        d['from_background'] = True
        db.execute("INSERT INTO items (owner_kind,owner_id,name,kind,qty,weight,data,sort,created_at) VALUES ('pc',?,?,?,?,?,?,?,?)",
                   (character_id, iname, kind, iqty, weight, json.dumps(d, ensure_ascii=False), sort_from + number, timestamp))
    return gold if isinstance(gold, dict) else {'gp': gold}
