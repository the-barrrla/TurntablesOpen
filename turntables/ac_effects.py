"""Explicit temporary AC effects. Durations use game rounds/turns, never wall time."""
from turntables import multiclass as MC
from turntables import race_copy

SPECS = {
 'shield': ('Щит', 5, 1, 'start'),
 'mage-armor': ('Доспехи мага', 0, 4800, ''),
 'shield-of-faith': ('Щит веры', 2, 100, ''),
 'haste': ('Ускорение', 2, 10, ''),
 'slow': ('Замедление', -2, 10, ''),
 'barkskin': ('Дубовая кора', 0, 600, ''),
 'warding-bond': ('Охранная связь', 1, 600, ''),
 'bladesong': ('Песнь клинка', 0, 10, ''),
 'agile-parry': ('Ловкое парирование кэнсэя (после безоружного удара)', 2, 1, 'start'),
 'astral-body': ('Пробуждение астрального тела', 2, 100, ''),
 'shell-defense': ('Панцирная защита', 4, 0, ''),
 'shifting': ('Звериная шкура шифтера', 1, 10, ''),
 'wild-lights': ('Всплеск дикости: защитные огоньки', 1, 10, ''),
 'arcane-deflection': ('Магическое отражение (против одной атаки)', 2, 0, ''),
 'defensive-duelist': ('Оборонительный дуэлянт (против одной атаки)', 0, 0, ''),
 'defensive-flourish': ('Защитный росчерк: выпавшая кость', None, 1, 'start'),
 'combat-inspiration': ('Боевое вдохновение: выпавшая кость (одна атака)', None, 0, ''),
 'evasive-footwork': ('Активное уклонение: кость (до конца перемещения)', None, 0, ''),
 'bait-and-switch': ('Подмена: выпавшая кость', None, 1, 'start'),
 'warding-maneuver': ('Защитный манёвр: кость (одна атака)', None, 0, ''),
 'glorious-defense': ('Блестящая оборона: модификатор Харизмы союзника (одна атака)', None, 0, ''),
 'cover-half': ('Укрытие наполовину', 2, 0, ''),
 'cover-three-quarters': ('Укрытие на три четверти', 5, 0, ''),
 'multiattack-defense': ('Защита от мультиатаки: против текущего нападающего до конца его хода', 4, 0, ''),
 'brittle-shell': ('Хрупкий панцирь: до первого попадания атакой', 2, 0, ''),
 'manikin-medium-dex': ('Золочение: среднее покрытие, Ловкость', 0, 0, ''),
 'manikin-medium-str': ('Золочение: среднее покрытие, Сила', 0, 0, ''),
 'manikin-heavy': ('Золочение: тяжёлое покрытие', 0, 0, ''),
 'spell-light': ('Доспех заклинания: лёгкий', None, 0, ''),          # КД и Ловкость
 'spell-medium': ('Доспех заклинания: средний', None, 0, ''),         # Ловкость — не больше 2
 'spell-heavy': ('Доспех заклинания: тяжёлый', None, 0, ''),
 'spell-floor': ('КД не ниже', None, 0, ''),
 'custom': ('Другой условный бонус: укажите источник и величину', None, 0, ''),
}
CONCENTRATION = {'shield-of-faith','haste','slow','barkskin'}
SPELL_ARMOR = ('spell-light', 'spell-medium', 'spell-heavy')
ONE_ATTACK = {'arcane-deflection', 'defensive-duelist', 'combat-inspiration',
              'warding-maneuver', 'glorious-defense'}


def after_attack(st):
    """An attack consumes bonuses that only protect against that attack."""
    st['ac_effects'] = [e for e in st.get('ac_effects', []) if e['key'] not in ONE_ATTACK]

# Names shown in the action form. Only unambiguous, explicitly activated abilities
# belong here; passive traits and situational AC bonuses still need a manual choice.
ACTION_FEATURES = {
 'Песнь клинка': 'bladesong',
 'Пробуждение астрального тела': 'astral-body',
 'Магическое отражение': 'arcane-deflection',
 'Оборонительный дуэлянт': 'defensive-duelist',
 'Защитный росчерк': 'defensive-flourish',
 'Боевое вдохновение': 'combat-inspiration',
 'Активное уклонение': 'evasive-footwork',
 'Подмена': 'bait-and-switch',
 'Защитный манёвр': 'warding-maneuver',
 'Блестящая оборона': 'glorious-defense',
}


def action_feature(name, available):
    """Resolve a selected feature only when it is actually on the actor's sheet."""
    if name not in {a['name'] for a in available}: return ''
    return ACTION_FEATURES.get(name, '')


def clean(raw):
    out=[]
    for e in raw if isinstance(raw,list) else []:
        if not isinstance(e,dict) or e.get('key') not in SPECS: continue
        try:
            key=e['key']; spec=SPECS[key]
            value=max(-20,min(30,int(e.get('value') or 0))) if spec[1] is None else spec[1]
            rounds=max(0,min(99999,int(e.get('rounds') or 0)))
            item=dict(key=key,value=value,rounds=rounds,label=str(e.get('label') or spec[0])[:120],
                      source=str(e.get('source') or '')[:40])
            if isinstance(e.get('until'),dict) and e['until'].get('when') in ('start','end'):
                item['until']={k:e['until'][k] for k in ('who','when') if k in e['until']}
            # Recasting the same named effect never stacks; custom sources differ.
            out=[x for x in out if (x['key'],x['label'] if key=='custom' else '') != (key,item['label'] if key=='custom' else '')]
            out.append(item)
        except (ValueError,TypeError): continue
    return out[:40]


def add(st,key,*,value=0,label='',rounds=None,source='',who=''):
    if key not in SPECS: return
    name,bonus,duration,when=SPECS[key]
    effect=dict(key=key,value=value,label=label if key=='custom' or key.startswith('spell-') and label else name,rounds=duration if rounds is None else rounds,source=source)
    if when and who: effect['until']={'who':who,'when':when};effect['rounds']=0
    st['ac_effects']=clean(st.get('ac_effects',[])+[effect])


def sweep(st):
    """Прибавка к КД от умения (источник «pc:1#ключ») живёт, пока на существе есть метка этого умения. Зовут tracker.normalize и subclass_mech."""
    if any('#' in (e.get('source') or '') for e in st.get('ac_effects') or []):
        live={f"{m.get('src')}#{m.get('sp')}"[:40] for m in st.get('marks') or []}
        st['ac_effects']=[e for e in st['ac_effects'] if '#' not in (e.get('source') or '') or e['source'] in live]


def of_features(ac, how, calc, items):
    """Постоянные прибавки умений к КД, которых нет у снаряжения: ac_noshield — пока нет щита («Улучшенный боевой кулак»),
    ac_in_light — в лёгком доспехе, ac_min — «не ниже 16» («Гнев природы»)."""
    fx = calc.get('fx') or {}
    if not any(fx.get(k) for k in ('ac_noshield', 'ac_in_light', 'ac_min', 'ac_always')) or not str(ac).lstrip('-').isdigit():
        return ac, how
    on = [i for i in items if i.get('qty', 1) > 0 and i['data'].get('equipped')]
    rows = [] if any(i['kind'] == 'shield' for i in on) else list(fx.get('ac_noshield') or [])
    if any(i['kind'] == 'armor' and i['data'].get('armor_cat') == 'light' for i in on):
        rows += fx.get('ac_in_light') or []
    rows += fx.get('ac_always') or []          # облик ликантропа: +1 с любым снаряжением
    ac = int(ac)
    for label, v in rows:
        ac += v
        how += f' + {label} +{v}'
    for label, v in fx.get('ac_min') or []:
        if ac < v:
            ac, how = v, f'{how} + {label}: минимум {v}'
    return ac, how


def tick(st,who=None,when=None):
    keep=[]
    for e in st.get('ac_effects',[]):
        if who is not None:
            if e.get('until') == {'who':who,'when':when}: continue
        elif e.get('rounds'):
            e['rounds']-=1
            if not e['rounds']: continue
        keep.append(e)
    st['ac_effects']=keep


def worn(e, dex):
    """КД доспеха, который создало заклинание («Одеяние из осколков»): (число, подпись) — или None."""
    if e['key'] not in SPELL_ARMOR: return None
    plus={'spell-light':dex,'spell-medium':min(dex,2),'spell-heavy':0}[e['key']]
    return e['value']+plus,f"{e['label']} {e['value']}"+(f" + ЛОВ {plus}" if plus else '')


def over(ac, dex, rows, armor=False):
    """КД существа без листа (враг, НПС, напарник) с заклинаниями на нём: «Доспехи мага», «Щит», «Дубовая кора»… → (КД, [из чего]).
    armor — он в доспехе: «Доспехи мага» не действуют."""
    how, floor = [], None
    for e in rows:
        k, (name, plus) = e['key'], SPECS[e['key']][:2]
        made = worn(e, dex)
        if made or k == 'mage-armor' and not armor:
            made = made or (13 + dex, name)
            if made[0] > ac:
                ac = made[0]; how.append(made[1])
        elif k == 'spell-floor' or k == 'barkskin':
            floor = max(floor or (0, ''), (e['value'] if k == 'spell-floor' else 16, e.get('label') or name))
        elif k == 'custom' or plus:
            n = (e.get('value') or 0) if k == 'custom' else plus
            ac += n; how.append(f"{e.get('label') or name} {n:+d}")
    if floor and ac < floor[0]:
        ac = floor[0]; how.append(floor[1])
    return ac, how


def applies(key,calc,armor,shield,weapons,state):
    of=lambda cls,sub,feat: MC.sub_lv(calc,cls,sub,feat)          # уровень класса с этим подклассом, иначе 0
    race=calc.get('race'); sr=calc.get('subrace') or {}
    incapacitated=any(c['key'] in ('incapacitated','unconscious','paralyzed','petrified','stunned') for c in state.get('conditions',[]))
    if key=='bladesong': return of('wizard','bladesinging','Песнь клинка')>=2 and not shield and (not armor or armor['data'].get('armor_cat')=='light') and not any('two_handed' in w['data'].get('props',[]) for w in weapons) and not incapacitated
    if key=='agile-parry': return of('monk','kensei','Путь кэнсэя')>=3 and not armor and not shield and any(w['data'].get('srd') in calc.get('fx',{}).get('kensei',[]) and not w['data'].get('ranged') for w in weapons) and not incapacitated
    if key=='astral-body': return of('monk','astral_self','Пробуждение астрального тела')>=17 and not incapacitated
    if key=='brittle-shell': return race_copy.has(race,'isetsu','Хрупкий панцирь')
    if key.startswith('manikin-'):
        return race_copy.has(race,'manikin','Модульное золочение') and ('armor:heavy' if key=='manikin-heavy' else 'armor:medium') in calc['proficiencies']['owned']
    if key=='multiattack-defense': return 'multiattack_defense' in [x for v in calc.get('chosen',{}).values() for x in v]
    if key=='shell-defense': return race_copy.has(race,'tortle','Панцирная защита')
    if key=='shifting': return race_copy.has(race,'shifter','Смена формы') and sr.get('id')=='beasthide' and race_copy.kept(sr,'Особенности смены формы')
    if key=='arcane-deflection': return of('wizard','war_magic','Магическое отражение')>=2
    if key=='defensive-duelist':
        from turntables import inventory
        return 'defensive_duelist' in calc.get('feat_ids',[]) and any('finesse' in w['data'].get('props',[]) and inventory.proficient_with(w['data'].get('srd'),calc) for w in weapons)
    return True
