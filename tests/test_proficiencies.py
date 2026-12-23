"""Справочник, ограничения выборов, совместимость, вики и паритет с браузером."""
import copy
import json
import subprocess
from urllib.parse import unquote
from collections import Counter
from common import *
import seed
from turntables import proficiencies as P
from turntables import dnd_data as D
from turntables import inventory

from turntables import backgrounds_data, races_more
gm, pl = client('gm', admin=True, create=False), client('pl', create=False)
known = P.index()
counts = Counter(r['kind'] for r in P.catalog())
ok(counts == {'language': 30 + len(races_more.LANGUAGES) + len(backgrounds_data.LANGUAGES), 'tool': 39 + len(backgrounds_data.VEHICLES), 'armor': 4, 'weapon': 42, 'skill': 18, 'save': 6}, 'полный каталог базовых владений и языков имеющихся рас')
ok(len(q('SELECT * FROM proficiency_catalog')) == len(known), 'каталог сохранён в SQLite')
ok(not q('SELECT 1 FROM proficiency_catalog WHERE article_id IS NOT NULL') and
   not q("SELECT 1 FROM articles WHERE category IN ('Народы / Языки', 'Ресурсы / Правила / Владения')"),
   'справочник владений не заводит статей в вики')
ok(not q("SELECT 1 FROM articles WHERE title_key='стабилизация'") and q("SELECT 1 FROM articles WHERE title_key='черта на 1 уровне (хоумрул)'"),
   'в вики только статья, на которую ссылается сайт')
for key, spec in P.rules().items():
    assert all(i in known for i in spec['fixed']), key
    for c in spec['choices']:
        assert c['n'] <= len(c['pool']) and all(i in known for i in c['pool']), key
ok(all('class:' + c['id'] in P.rules() for c in D.CLASSES) and all('bg:' + b['id'] in P.rules() for b in D.BACKGROUNDS), 'правила всех классов и предысторий имеют действительные ссылки')

base = {'class':'rogue', 'race':'human', 'background':'criminal', 'proficiency_version':1,
        'proficiency_choices': {'class:rogue:skills': ['skill:acrobatics', 'skill:athletics', 'skill:insight', 'skill:perception'],
          'race:human:languages': ['language:elvish'], 'bg:criminal:tools': ['tool:dice-set'],
          'replace:bg:criminal:tool:thieves-tools': ['tool:herbalism-kit']}}
p = P.resolve(base)
ok(not p['pending'] and not p['errors'] and 'language:thieves-cant' in p['owned'], 'все выборы плута, языка и замены инструмента заполнены')
ok('skill:deception' in p['fixed'] and 'tool:thieves-tools' in p['fixed'], 'фиксированные владения предыстории и класса')
bad = copy.deepcopy(base)
bad['proficiency_choices']['class:rogue:skills'] += ['skill:medicine', 'tool:flute']
ok(P.resolve(bad)['errors'] and 'tool:flute' not in P.resolve(bad)['owned'], 'ограничены количество и допустимый список')
bad['proficiency_choices']['class:rogue:skills'] = ['skill:deception']
ok(P.resolve(bad)['errors'], 'фиксированный навык не расходует выбор класса повторно')
changed = P.clean(dict(base, **{'class':'wizard', 'background':'sage'}))
ok('class:rogue:skills' not in changed['proficiency_choices'] and 'tool:thieves-tools' not in P.resolve(changed)['owned'], 'смена класса и предыстории убирает старые автоматические выдачи')
old = {'class':'rogue', 'race':'dwarf', 'skills':['insight', 'investigation'], 'languages':'Общий; язык моего мира',
       'proficiencies':'Флейта\nОсобое владение', 'choices':{'dwarf_tool':['smith']}}
clean = A.clean_character_data(old)
ok(clean['languages'] == old['languages'] and clean['proficiencies'] == old['proficiencies'], 'произвольные прежние записи сохранены')
ok('tool:flute' in P.resolve(clean)['owned'] and 'tool:smiths-tools' in P.resolve(clean)['owned'], 'известные старые записи и выбор дварфа распознаны')
ok(set(clean['skills']) == set(old['skills']) and clean == A.clean_character_data(clean), 'старые навыки сохранены; повторное сохранение стабильно')
cal = D.compute(A.clean_character_data({'class':'wizard', 'proficiency_ids':['weapon:longsword','skill:athletics','save:con']}))
ok(inventory.proficient_with('longsword', cal), 'дополнительное владение оружием учитывается')
weapon = {'id':1, 'name':'Меч', 'data':{'srd':'longsword', 'damage':'1к8', 'proficient':False}}
attack = inventory.weapon_attack(weapon, cal)
ok(attack['proficient'] and attack['to_hit'] == '+2', 'новое владение сразу меняет атаку уже имеющимся оружием')
ok(next(s for s in cal['skills'] if s['id']=='athletics')['prof'] and next(s for s in cal['saves'] if s['id']=='con')['prof'], 'дополнительные навыки и спасброски участвуют в расчёте')
ok('armor:heavy' not in P.resolve({'class':'artificer','subclass':'armorer','level':2})['owned'] and
   'armor:heavy' in P.resolve({'class':'artificer','subclass':'armorer','level':3})['owned'], 'владения подкласса появляются с нужного уровня')
for background in D.BACKGROUNDS:
    p = P.resolve({'background':background['id']})
    assert all('skill:' + s in p['fixed'] for s in background['skills'])
ok(True, f'навыки всех {len(D.BACKGROUNDS)} предысторий автоматические')

# Прежние статьи справочника: нетронутая стирается при запуске, правленная Мастером остаётся.
def old_article(pid, title):
    ts = A.now()
    aid = x("INSERT INTO articles (title, title_key, category, content, created_at, updated_at) VALUES (?, ?, 'Народы / Языки', 'Язык.', ?, ?)",
            (title, title.casefold(), ts, ts))
    x('UPDATE proficiency_catalog SET article_id=? WHERE id=?', (aid, pid))
    return aid
untouched = old_article('language:common', 'Общий')
edited = old_article('language:elvish', 'Эльфийский')
x("INSERT INTO revisions (article_id, title, category, content, edited_at) VALUES (?, 'Эльфийский', 'Народы / Языки', 'Заметка Мастера', ?)", (edited, A.now()))
A.init_db()
ok(not q('SELECT 1 FROM articles WHERE id=?', (untouched,)) and q('SELECT 1 FROM articles WHERE id=?', (edited,)),
   'нетронутая статья языка убрана, правленная Мастером осталась')
ok(q("SELECT article_id FROM proficiency_catalog WHERE id='language:common'")[0]['article_id'] is None, 'справочник больше не ссылается на убранную статью')

r = pl.post('/character/new', data={'csrf_token':pl.t, 'name':'Проверка владений', 'campaign_id':seed.cid, 'data':json.dumps(base)})
ok(r.status_code == 302, 'сохранение структурированных выборов через настоящий обработчик')
ch = q("SELECT * FROM characters WHERE name='Проверка владений'")[0]
stored = json.loads(ch['data'])
ok(not P.resolve(stored)['pending'], 'выборы проходят сохранение без потери')
html = pl.get(r.location).get_data(as_text=True)
ok('Общий' in unquote(html) and 'языки не указаны' not in html, 'лист показывает ссылки и конкретные языки')
bad = copy.deepcopy(base); bad['proficiency_choices']['race:human:languages'] = ['language:elvish', 'language:giant']
r = pl.post(f"/character/{ch['id']}/edit", data={'csrf_token':pl.t, 'name':ch['name'], 'campaign_id':seed.cid, 'data':json.dumps(bad)})
ok(r.status_code == 400 and q('SELECT data FROM characters WHERE id=?', (ch['id'],))[0]['data'] == ch['data'], 'сервер отклоняет превышение лимита, лист не изменён')
draft = dict(base, proficiency_choices={})
r = pl.post(f"/character/{ch['id']}/edit", data={'csrf_token':pl.t, 'name':ch['name'], 'campaign_id':seed.cid, 'data':json.dumps(draft)})
ok(r.status_code == 302 and 'Осталось выбрать:' in pl.get(r.location).get_data(as_text=True), 'незавершённый выбор сохраняется как видимый долг')

# Тот же resolver на клиенте: все сочетания классов/предысторий, расы и подклассы.
cases = [P.migrate(dict(base, **{'class':c['id'], 'background':b['id']})) for c in D.CLASSES for b in D.BACKGROUNDS]
cases += [P.migrate({'class':'artificer','race':r['id'], 'subrace':s['id'], 'level':3}) for r in D.RACES for s in ([{'id':''}] + r.get('subraces',[]))]
cases += [P.migrate({'class':c['id'],'subclass':s['id'],'level':20}) for c in D.CLASSES for s in c['subclasses']]
payload = {'def': {'catalog':P.catalog(), 'rules':P.rules(), 'groups':P.GROUPS}, 'cases':cases}
js = "require('./static/proficiencies.js'); let s=''; process.stdin.on('data',x=>s+=x); process.stdin.on('end',()=>{const d=JSON.parse(s);process.stdout.write(JSON.stringify(d.cases.map(st=>{const e=Proficiencies.create(d.def,st);const p=e.resolve();e.randomize();return {owned:p.owned,pending:p.pending,random:st};})));});"
proc = subprocess.run(['node','-e',js], input=json.dumps(payload), text=True, encoding='utf-8', capture_output=True, cwd=os.path.dirname(A.__file__))
assert proc.returncode == 0, proc.stderr
for case, result in zip(cases, json.loads(proc.stdout)):
    expected = P.resolve(case)
    assert result['owned'] == expected['owned'] and result['pending'] == expected['pending'], case
    assert not P.resolve(result['random'])['errors'], result['random']
ok(True, f'браузер и сервер совпадают для {len(cases)} комбинаций; случайные выборы допустимы')
# «Случайный персонаж» заполняет всё: каждая предыстория с каждой расой и подрасой, классы по кругу; варианты предыстории — тоже
heroes = [(r['id'], s['id']) for r in D.RACES for s in r.get('subraces') or [{'id': ''}]]
cases = [{'race': r, 'subrace': s, 'background': b['id'], 'class': D.CLASSES[(n + k) % len(D.CLASSES)]['id'], 'level': 1,
          'choices': {D.bg_spec_set(b): [D.bg_spec_ids(b)[n % len(D.bg_spec_ids(b))]]} if b.get('spec') else {}}
         for k, b in enumerate(D.BACKGROUNDS) for n, (r, s) in enumerate(heroes)]
js = ("require('./static/proficiencies.js'); let s=''; process.stdin.on('data',x=>s+=x); process.stdin.on('end',()=>{const d=JSON.parse(s);"
      "process.stdout.write(JSON.stringify(d.cases.map(st=>{const e=Proficiencies.create(d.def,st);e.randomize();return e.resolve().pending.map(x=>x.label);})));});")
proc = subprocess.run(['node', '-e', js], input=json.dumps({'def': payload['def'], 'cases': cases}), text=True, encoding='utf-8', capture_output=True,
                      cwd=os.path.dirname(A.__file__), check=True)
left = {f"{c['background']}: {x}" for c, res in zip(cases, json.loads(proc.stdout)) for x in res}
ok(not left, f'случайный герой: владения выбраны во всех {len(cases)} сочетаниях расы и предыстории' + (f' — кроме {sorted(left)[:12]}' if left else ''))
ok(not q('PRAGMA foreign_key_check'), 'внешние ключи целы')
# Regression cases from the November 4 integration audit.
for level, count in [(1, 1), (5, 1), (6, 2), (14, 3), (20, 3)]:
    slots = [c for c in P.resolve({'class':'ranger', 'level':level})['choices'] if 'enemy-language' in c['id']]
    ok(len(slots) == count, f'языки избранного врага: уровень {level}')
ok(not any('enemy-language' in c['id'] for c in P.resolve({'class':'ranger', 'level':14, 'choices':{'tce_ranger':['favored_foe']}})['choices']), 'замена избранного врага не даёт языки')
legacy = P.migrate({'class':'monk', 'background':'outlander', 'level':1, 'skills':['athletics', 'survival', 'insight', 'religion']})
ok(legacy['proficiency_choices'].get('class:monk:skills') == ['skill:insight', 'skill:religion'] and not legacy['proficiency_ids'],
   'старый лист: навыки предыстории не занимают места навыков класса')
trained = P.clean({'class':'wizard', 'feats':['skilled'], 'proficiency_version':1,
    'proficiency_choices':{'feat:skilled:training':['skill:athletics','tool:flute','tool:smiths-tools']}})
ok(all(x in P.resolve(trained)['owned'] for x in ['skill:athletics','tool:flute','tool:smiths-tools']), 'Одарённый: общий лимит навыков и инструментов')
old = P.clean({'class':'wizard', 'skills':['athletics'], 'proficiency_version':1})
ok('athletics' in old['skills'], 'старое API навыков сохраняется при версии 1')
trained['proficiency_choices']['feat:skilled:training'] = ['tool:flute','tool:smiths-tools']
ok('athletics' not in P.clean(trained)['skills'], 'удалённый структурированный навык не воскресает из старого поля')
print('ALL OK')
