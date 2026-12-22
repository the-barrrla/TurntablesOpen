"""Explicit temporary AC effects. Durations use game rounds/turns, never wall time."""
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
 'custom': ('Другой условный бонус: укажите источник и величину', None, 0, ''),
}
CONCENTRATION = {'shield-of-faith','haste','slow','barkskin'}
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
    effect=dict(key=key,value=value,label=label if key=='custom' else name,rounds=duration if rounds is None else rounds,source=source)
    if when and who: effect['until']={'who':who,'when':when};effect['rounds']=0
    st['ac_effects']=clean(st.get('ac_effects',[])+[effect])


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


def applies(key,calc,armor,shield,weapons,state):
    cls=(calc.get('cls') or {}).get('id'); sub=(calc.get('subclass') or {}).get('id')
    race=calc.get('race'); sr=calc.get('subrace') or {}; level=calc.get('level',1)
    incapacitated=any(c['key'] in ('incapacitated','unconscious','paralyzed','petrified','stunned') for c in state.get('conditions',[]))
    if key=='bladesong': return cls=='wizard' and sub=='bladesinging' and level>=2 and not shield and (not armor or armor['data'].get('armor_cat')=='light') and not any('two_handed' in w['data'].get('props',[]) for w in weapons) and not incapacitated
    if key=='agile-parry': return cls=='monk' and sub=='kensei' and level>=3 and not armor and not shield and any(w['data'].get('srd') in calc.get('fx',{}).get('kensei',[]) and not w['data'].get('ranged') for w in weapons) and not incapacitated
    if key=='astral-body': return cls=='monk' and sub=='astral_self' and level>=17 and not incapacitated
    if key=='brittle-shell': return race_copy.has(race,'isetsu','Хрупкий панцирь')
    if key.startswith('manikin-'):
        return race_copy.has(race,'manikin','Модульное золочение') and ('armor:heavy' if key=='manikin-heavy' else 'armor:medium') in calc['proficiencies']['owned']
    if key=='multiattack-defense': return 'multiattack_defense' in [x for v in calc.get('chosen',{}).values() for x in v]
    if key=='shell-defense': return race_copy.has(race,'tortle','Панцирная защита')
    if key=='shifting': return race_copy.has(race,'shifter','Смена формы') and sr.get('id')=='beasthide' and race_copy.kept(sr,'Особенности смены формы')
    if key=='arcane-deflection': return cls=='wizard' and sub=='war_magic' and level>=2
    if key=='defensive-duelist':
        from turntables import inventory
        return 'defensive_duelist' in calc.get('feat_ids',[]) and any('finesse' in w['data'].get('props',[]) and inventory.proficient_with(w['data'].get('srd'),calc) for w in weapons)
    return True
