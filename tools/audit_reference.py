"""Read-only audit of the supplied local reference snapshot and project catalogues."""
import sys, re, json, collections, hashlib, argparse
from pathlib import Path

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--project',type=Path,required=True)
parser.add_argument('--articles',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
ROOT=args.project.resolve()
OUT=args.output.resolve()
sys.path.insert(0,str(ROOT))
sys.dont_write_bytecode=True
from turntables import dnd_data as D, classes_data as C, class_options as O, subclasses_data as S

def load(name): return json.loads((ROOT/'static'/name).read_text(encoding='utf-8'))
monsters=load('monsters.json')['monsters']; equipment=load('equipment.json')
catalog={}
def add(section,items):
    catalog[section]={x['id']:x for x in items}
add('Расы',D.RACES)
add('Подрасы и варианты',[dict(s,id=r['id']+'/'+s['id']) for r in D.RACES for s in r.get('subraces',[])])
add('Классы',D.CLASSES)
add('Подклассы',[dict(s,id=c+'/'+s['id']) for c,subs in S.SUBCLASSES.items() for s in subs])
add('Умения классов',[dict(id=f'{cid}/{i}',level=f[0],name=f[1],desc=f[2],meta=f[3:] ) for cid,fs in C.FEATURES.items() for i,f in enumerate(fs)])
add('Выборы класса',[dict(x,id=k+'/'+x['id']) for k,v in O.OPTIONS.items() for x in v.get('items',[])])
for sec,items in [('Предыстории',D.BACKGROUNDS),('Черты',D.FEATS),('Заклинания',D.SPELLS),('Бестиарий',monsters),('Оружие',equipment['weapons']),('Доспехи',equipment['armor']),('Снаряжение и инструменты',equipment['gear'])]: add(sec,items)
add('Правила, характеристики, навыки и состояния',[dict(x,id='ABILITIES/'+x['id']) for x in D.ABILITIES]+[dict(x,id='SKILLS/'+x['id']) for x in D.SKILLS]+[dict(x,id='condition/'+x['id']) for x in D.CONDITIONS])
sources={}
for p in sorted(args.articles.glob('*.txt')):
    text=p.read_text(encoding='utf-8'); sources[text.splitlines()[0][5:]]=(p,text)

def norm(s):
    s=str(s).lower().replace('ё','е').replace('футов','фт.').replace('фута','фт.').replace('фут','фт.').replace('–','-').replace('−','-')
    s=s.replace('фт.ый','фт.').replace('фт.ая','фт.').replace('пока не рассеется','пока не рассеяно').replace('24 часа','1 день').replace('24 часов','1 дня')
    s=re.sub(r'(?<=\d) (?=\d{3}\b)','',s)
    return re.sub(r'\s+',' ',s).strip()
def after(text,label,stop):
    m=re.search(label+r'\s*(.*?)\s*(?='+stop+r')',text,re.S|re.I)
    return m.group(1).strip() if m else None

rows=[]; section=''
for line in (ROOT/'docs'/'SOURCE_LINKS.md').read_text(encoding='utf-8').splitlines():
    if line.startswith('## '): section=line[3:]
    m=re.match(r'\| (.*?) \| `([^`]+)` \| \[Открыть\]\(([^)]+)\) \|',line)
    if not m: continue
    name,id_,url=m.groups(); old=catalog.get(section,{}).get(id_)
    if section=='Умения классов':
        cid=id_.split('/')[0]
        # The source index uses the level and feature name, not a list offset.
        candidates=[v for v in catalog[section].values() if v['id'].startswith(cid+'/') and (v['name'] in name)]
        old=candidates[0] if len(candidates)==1 else old
    p,text=sources.get(url,(None,''))
    row=dict(section=section,id=id_,name=name,url=url,file=p.name if p else None,checks=[],differences=[],unverified=[],project=old)
    def check(field,expected,actual):
        if expected is None: row['unverified'].append(field);return
        eq=expected==actual
        row['checks'].append(dict(field=field,project=actual,source=expected,equal=eq))
        if not eq: row['differences'].append(field)
    if not text: row['unverified'].append('Нет статьи')
    elif '\ufffd' in text or 'Ğ' in text: row['unverified'].append('Повреждённая кодировка статьи')
    elif old is None: row['unverified'].append('Нет однозначного объекта / правило реализовано в коде')
    elif section=='Заклинания':
        body=text.split('\n\n',2)[-1]
        title=text.split('\n\n')[1].splitlines()[0]
        en=re.search(r'\[([^\]]+)\]',title)
        named_srd_aliases={'hideous-laughter','floating-disk','acid-arrow','arcanists-magic-aura','tiny-hut','faithful-hound','private-sanctum','secret-chest','resilient-sphere','black-tentacles','arcane-hand','telepathic-bond','freezing-sphere','instant-summons','irresistible-dance','magnificent-mansion','arcane-sword'}
        if en and norm(en[1])!=norm(old['en']) and id_ not in named_srd_aliases:
            row['unverified'].append('Статья о другом заклинании: '+title)
            row['status']='wrong_source'; rows.append(row); continue
        m=re.search(r'(?m)^(Заговор|[1-9](?:-й)? уровень),\s*([^\n]+)',body)
        check('level',0 if m and m[1]=='Заговор' else int(m[1][0]) if m else None,old['level'])
        check('school',norm(re.sub(r'\s*\(ритуал\)','',m[2])) if m else None,norm(old['school']))
        check('ritual',bool(m and 'ритуал' in m[2].lower()),old.get('ritual',False))
        for key,label,stop in [('time','Время накладывания:', 'Дистанция:'),('range','Дистанция:', 'Компоненты:'),('components','Компоненты:', 'Длительность:'),('duration','Длительность:', 'Классы:|Подклассы:|Источник:')]:
            val=after(body,re.escape(label),stop)
            if key=='components' and val:
                mat=re.search(r'\((.*)\)',val,re.S)
                row['source_material']=mat[1].strip() if mat else ''
                val=re.sub(r'\s*\(.*\)','',val,flags=re.S)
            if key=='duration' and val:
                check('concentration', 'концентрация' in val.lower(),old.get('concentration',False))
            actual=old[key]
            check(key,norm(val) if val is not None else None,norm(actual))
        row['unverified']+=['Полный эффект, выбор целей, ограничения, масштабирование','Списки классов/подклассов и материальные компоненты']
    elif section=='Бестиарий':
        if '/articles/' in url:
            row['unverified'].append('Обзорная статья с несколькими статблоками: нельзя сравнивать первый статблок с выбранным существом')
            row['status']='ambiguous_source'; rows.append(row); continue
        if id_.startswith(('werewolf-','wereboar-','werebear-','weretiger-','wererat-')):
            row['unverified'].append('В статье несколько форм: требуется отдельный разбор поправок к статблоку')
            row['status']='ambiguous_source'; rows.append(row); continue
        for key,label in [('ac','Класс Доспеха'),('hp','Хиты')]:
            m=re.search(label+r'\s+(\d+)',text,re.I);check(key,int(m[1]) if m else None,old[key])
        for i,a in enumerate(['Сил','Лов','Тел','Инт','Мдр','Хар']):
            m=re.search(r'(?m)^'+a+r'\s+(\d+)\s*\(',text,re.I);check('ab.'+a,int(m[1]) if m else None,old['ab'][i])
        m=re.search(r'Опасность\s+([\d/]+)\s*\((\d+)\s+опыта',text,re.I)
        check('cr',m[1] if m else None,str(old['cr']));check('xp',int(m[2]) if m else None,old['xp'])
        row['unverified']+=['Скорости, чувства, языки, тип, размер, мировоззрение','Спасброски, навыки, сопротивления и иммунитеты','Полные действия, особенности, легендарные действия, реакции, кости хитов']
    elif section=='Классы':
        m=re.search(r'Кость Хитов:\s*1[кd](\d+)',text,re.I);check('hit_die',int(m[1]) if m else None,old['hit_die'])
        row['unverified']+=['Владения, выбор навыков, стартовое снаряжение','Умения, таблицы уровней, ресурсы, ячейки и реализация формул']
    elif section=='Предыстории':
        block=after(text,'Владение навыками:',r'Владение инструментами:|Языки:|Снаряжение:')
        if block:
            skill_names={norm(x['name']):x['id'] for x in D.SKILLS}
            skill_names['расследование']='investigation'
            source_ids=sorted(v for k,v in skill_names.items() if re.search(r'(?<!\w)'+re.escape(k)+r'(?!\w)',norm(block)))
            check('skills',sorted(set(source_ids)),sorted(old['skills']))
        row['unverified']+=['Инструменты, языки, снаряжение, варианты, умение и его ограничения']
    elif section=='Расы':
        m=re.search(r'(?:Ваша базовая скорость|Ваша скорость ходьбы|Базовая скорость|Скорость ходьбы)\s*(?:составляет|равна)?\s*(\d+)\s*фут',text,re.I)
        check('speed',int(m[1]) if m else None,old.get('speed'))
        row['unverified']+=['Бонусы характеристик, языки, размер, возраст, зрение, все расовые умения']
    elif section in ('Оружие','Доспехи','Снаряжение и инструменты'):
        # Match a complete table row, never an incidental mention in prose.
        aliases={'light-crossbow':'Арбалет, лёгкий','heavy-crossbow':'Арбалет, тяжёлый','hand-crossbow':'Арбалет, ручной','leather':'Кожаный','studded-leather':'Проклёпанный кожаный','padded':'Стёганый','hide':'Шкурный','scale-mail':'Чешуйчатый','ring-mail':'Колечный','splint':'Наборный'}
        label=aliases.get(id_,old['name'])
        m=re.search(r'(?m)^'+re.escape(label)+r'(?:\s*\[[^\n]+\])?\n([\d ,½¼¾]+ (?:зм|см|мм|эм|пм))\n',text)
        if m:
            block=text[m.end():m.end()+700]
            check('cost',norm(m[1]),norm(old.get('cost','')))
            weightblock=block.splitlines()
            weightline=weightblock[1] if section=='Оружие' and len(weightblock)>1 else weightblock[0] if section=='Снаряжение и инструменты' else ''
            if section=='Доспехи': weightline='\n'.join(weightblock[:5])
            w=re.search(r'(?m)^([\d ,½¼¾]+) фнт\.',weightline)
            if weightline=='—': check('weight',0,old.get('weight'))
            if w:
                value=w[1].strip().replace(',','.').replace(' ','')
                fractions={'½':.5,'¼':.25,'¾':.75}
                value=fractions[value] if value in fractions else float(value)
                check('weight',value,old.get('weight'))
            if section=='Оружие':
                damage=re.match(r'(\d+к\d+)\s+(\w+)',block)
                check('damage',damage[1] if damage else None,old.get('damage'))
                check('dtype',damage[2] if damage else None,old.get('dtype'))
            if section=='Доспехи':
                ac=re.match(r'(\d+)',block);check('ac',int(ac[1]) if ac else None,old.get('ac'))
        else: row['unverified'].append('Не найдена однозначная строка таблицы')
        row['unverified'].append('Остальные свойства, специальные правила и подробное описание предмета')
    else: row['unverified'].append('Нужна смысловая сверка всех свойств и условий; совпадение заголовка не доказывает равенство')
    row['status']='differences' if row['differences'] else 'needs_semantic_review'
    if old and text: row['source_sha256']=hashlib.sha256(text.encode()).hexdigest()
    rows.append(row)

OUT.mkdir(exist_ok=True)
(OUT/'reference_audit.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
counts=collections.Counter(r['section'] for r in rows)
summary={s:dict(records=n,with_differences=sum(r['section']==s and bool(r['differences']) for r in rows),checked_fields=sum(len(r['checks']) for r in rows if r['section']==s)) for s,n in counts.items()}
print(json.dumps(summary,ensure_ascii=False,indent=2))
diffs=[{k:r[k] for k in ('section','id','name','differences','checks')} for r in rows if r['differences']]
(OUT/'audit_differences.json').write_text(json.dumps(diffs,ensure_ascii=False,indent=2),encoding='utf-8')
