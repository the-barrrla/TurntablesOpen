"""Browser checks for equipment, proficiencies, spell cards and AC, two viewports."""
import logging,threading,pathlib,json,re
from common import *
import seed
from turntables import starting_equipment as S
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright,expect
logging.getLogger('werkzeug').setLevel(logging.ERROR)
server=make_server('127.0.0.1',5018,A.app,threaded=True)
threading.Thread(target=server.serve_forever,daemon=True).start()
BASE='http://127.0.0.1:5018';ART=pathlib.Path('/tmp/turntables-browser');ART.mkdir(exist_ok=True)
x('UPDATE users SET tutorial_seen=1')

def section(page,name):
    el=page.locator(f'[data-sec={name}]')
    if 'open' not in (el.get_attribute('class') or ''):el.locator('.acc-head').click()

def pick(page,box,key):
    page.locator(f'{box} [data-id="{key}"]').click()
    page.locator(f'{box} [data-pick]').click()

with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
 try:
  for width in (1440,390):
   ctx=b.new_context(viewport={'width':width,'height':844},reduced_motion='reduce');page=ctx.new_page();page.set_default_timeout(12000)
   errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(BASE+'/login');page.fill('[name=username]','gm');page.fill('[name=password]','secret12');page.get_by_role('button',name='Войти',exact=True).click()
   page.goto(BASE+'/character/new');page.wait_for_timeout(1000)
   for cls,rule in S.RULES.items():
    section(page,'class');pick(page,'#pk-class',cls);section(page,'equipment')
    expect(page.locator('[data-starter-option]')).to_have_count(len(rule['choices']))
    for i,c in enumerate(rule['choices']):
     opts=page.locator(f'[data-starter-option="{i}"] option:not([disabled])').all()
     if opts:page.locator(f'[data-starter-option="{i}"]').select_option(opts[-1].get_attribute('value'))
    assert page.locator('#starting-equipment select').evaluate_all('(xs)=>xs.every(x=>!!x.value)')
    print('editor',width,cls,flush=True)
   section(page,'class');pick(page,'#pk-class','ranger');page.locator('#f-level').fill('14');page.locator('#f-level').dispatch_event('input')
   section(page,'prof')
   expect(page.locator('[data-prof-choice*="enemy-language"][data-slot="0"]')).to_have_count(3)
   for i,sel in enumerate(page.locator('[data-prof-choice*="enemy-language"]').all()):sel.select_option(['language:giant','language:draconic','language:orc'][i])
   section(page,'feats');pick(page,'#pk-feats','skilled');section(page,'prof')
   for i,val in enumerate(['skill:arcana','tool:flute','tool:smiths-tools']):page.locator(f'[data-prof-choice="feat:skilled:training"][data-slot="{i}"]').select_option(val)
   section(page,'class');pick(page,'#pk-class','wizard');page.locator('#f-level').fill('20');page.locator('#f-level').dispatch_event('input')
   section(page,'spells');page.locator('#sp-scope').select_option('all');page.locator('#sp-scope').dispatch_event('input')
   page.locator('#sp-lvl').select_option('9');page.locator('#sp-filter-school').select_option('Воплощение');page.locator('#sp-q').fill('Метеорит')
   expect(page.locator('#pk-spells [data-id]')).to_have_count(1)
   assert 'Четыре огромных взрыва' in page.locator('#pk-spells').inner_text()
   pick(page,'#pk-spells','meteor-swarm');expect(page.locator('[data-unspell="meteor-swarm"]')).to_be_visible()
   page.screenshot(path=str(ART/f'spells-{width}.png'))
   page.locator('[data-unspell="meteor-swarm"]').click();expect(page.locator('[data-unspell="meteor-swarm"]')).to_have_count(0)
   page.locator('#sp-q').fill('');page.locator('#sp-filter-school').select_option('');page.locator('#sp-lvl').select_option('')
   from turntables import dnd_data as D
   longest=max(D.SPELLS,key=lambda spell:len(spell['name']))
   page.locator('#sp-q').fill(longest['name'])
   expect(page.locator('#pk-spells [data-id]')).to_have_count(1)
   assert page.locator('#pk-spells').evaluate('(el)=>el.scrollWidth <= el.clientWidth')
   pick(page,'#pk-spells',longest['id']);expect(page.locator('[data-unspell="'+longest['id']+'"]')).to_be_visible()
   page.screenshot(path=str(ART/f'spell-long-name-{width}.png'))
   page.locator('[data-unspell="'+longest['id']+'"]').click()
   page.locator('#f-name').fill('Browser wizard '+str(width));page.locator('#save-char').click();expect(page).to_have_url(re.compile(r'/character/\d+$'))
   cid=int(page.url.rsplit('/',1)[1]);items=q("SELECT id,data FROM items WHERE owner_kind='pc' AND owner_id=?",(cid,));assert items
   saved=json.loads(q('SELECT data FROM characters WHERE id=?',(cid,))[0]['data']);assert set(saved['proficiency_choices']['feat:skilled:training'])=={'skill:arcana','tool:flute','tool:smiths-tools'}
   before=int(page.locator(f'[data-character-ac="pc-{cid}"]').first.inner_text())
   sheet=page;page=ctx.new_page();page.goto(BASE+f'/campaign/{seed.cid}/party?char={cid}')
   page.locator(f'[data-dialog="m-pc-{cid}"]').click()
   page.locator(f'#trk-pc-{cid} [data-dialog="ac-dialog-pc-{cid}"]').click()
   page.locator(f'#trk-pc-{cid} [name=ac_key]').select_option('shield');page.locator(f'#trk-pc-{cid} form').filter(has=page.locator('[name=ac_key]')).get_by_role('button',name='Включить').click()
   expect(page.locator(f'[data-character-ac="pc-{cid}"]').first).to_have_text(str(before+5))
   sheet.bring_to_front()
   expect(sheet.locator(f'[data-character-ac="pc-{cid}"]').first).to_have_text(str(before+5),timeout=12000)
   page.bring_to_front()
   page.screenshot(path=str(ART/f'ac-{width}.png'))
   page.locator(f'#trk-pc-{cid} [data-dialog="ac-dialog-pc-{cid}"]').click()
   page.locator(f'#trk-pc-{cid} form').filter(has=page.locator('[name=op][value=ac_remove]')).get_by_role('button',name='Завершить').first.click()
   expect(page.locator(f'[data-character-ac="pc-{cid}"]').first).to_have_text(str(before))
   page.goto(BASE+f'/character/{cid}/edit');section(page,'combat');page.locator('[data-bind=ac]').fill('27');page.locator('#save-char').click()
   expect(page.locator(f'[data-character-ac="pc-{cid}"]').first).to_have_text('27')
   page.goto(BASE+f'/character/{cid}/edit');section(page,'combat');page.locator('[data-bind=ac]').fill('');page.locator('#save-char').click()
   expect(page.locator(f'[data-character-ac="pc-{cid}"]').first).to_have_text(str(before))
   assert items==q("SELECT id,data FROM items WHERE owner_kind='pc' AND owner_id=?",(cid,))
   assert not errors,errors
   ctx.close()
 except Exception:
  for n,ctx in enumerate(b.contexts):
   for j,page in enumerate(ctx.pages):
    page.screenshot(path=str(ART/f'editor-failure-{n}-{j}.png'),full_page=True)
    (ART/f'editor-failure-{n}-{j}.html').write_text(page.content())
  raise
 finally:b.close();server.shutdown()
print('ALL OK')
