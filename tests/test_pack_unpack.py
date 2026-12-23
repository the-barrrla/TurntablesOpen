"""Наборы снаряжения (turntables/packs.py): целый набор в сумке — с составом и «Распаковать»; распаковка кладёт вещи
по отдельности и прибавляет к тем, что уже есть; «Вернуть набор» отменяет её; «+ Предмет» раскладывает сразу;
в сундуке Мастер раскладывает набор для раздачи; стартовое снаряжение приходит уже разложенным."""
import json
import re
from collections import Counter

from werkzeug.datastructures import MultiDict

from common import *
import seed
from turntables import inventory as I
from turntables import packs as P
from turntables import starting_equipment as S
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

gm, pl, pl2 = client('gm', admin=True, create=False), client('pl', create=False), client('pl2', create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]['id']
F = {'X-Requested-With': 'fetch'}


def form(name, **kw):
    f = dict(I.catalog_form(name))
    f.update(kw)
    return f


def add(name, qty=1, **kw):
    r = pl.post(f'/character/{torin}/items', data=dict(form(name, qty=str(qty), **kw), csrf_token=pl.t), headers=F)
    assert r.get_json()['ok'], r.get_json()
    return r.get_json()


def items():
    return q("SELECT * FROM items WHERE owner_kind='pc' AND owner_id=? ORDER BY sort, id", (torin,))


def by_srd(srd):
    return [i for i in items() if json.loads(i['data']).get('srd') == srd]


def weight():
    return round(sum(i['weight'] * i['qty'] for i in items()), 2)


# состав и подсказка — чистые функции
ok(P.contents_of({'srd': 'pack-priest'})[:2] == [('backpack', 1), ('blanket', 1)] and P.contents_of({'srd': 'torch'}) == [], 'состав набора — из справочника; у факела состава нет')
ok(P.hint(['«Набор священника»']) and not P.hint(['«Факел»']), 'подсказка «нажмите „Распаковать“» — только если выдан набор')
c = S.unpacked(Counter({'mace': 1, 'pack-explorer': 1, 'torch': 2}))
ok('pack-explorer' not in c and c['torch'] == 12 and c['rations'] == 10 and c['mace'] == 1, 'стартовое снаряжение: набор раскладывается, факелы складываются в одну стопку')

# целый набор в сумке
add('Свеча', 2)
add('Рационы (1 день)', 3)
add('Набор священника')
pack = by_srd('pack-priest')[0]
before_w, before_n = weight(), len(items())
html = pl.get(f'/campaign/{cid}/party').get_data(as_text=True)
li = next(s for s in re.split(r'<li class="hi-item', html)[1:] if 'Набор священника' in s.split('</li>')[0][:900]).split('</li>')[0]
ok('pk-pack' in li and 'Распаковать' in li and 'набор · 10 вещей' in li and 'новое' in li, 'строка набора: пунктир, «набор · 10 вещей», «новое» и «Распаковать»')
ok(f'/item/{pack["id"]}/unpack' in li and 'Распаковать набор' in li, 'в меню «⋯» первым — «Распаковать набор»')
d = json.loads(re.search(r"data-pack='([^']+)'", li).group(1))
have = {ln['name']: ln['have'] for ln in d['lines']}
ok(have['Свеча'] == 2 and have['Рационы (1 день)'] == 3 and have['Рюкзак'] == 0 and d['merges'] == 2 and d['weight'] == '24',
   'окно распаковки знает, что свечи и рационы уже есть («у вас уже 2 → станет 12»)')
bag = re.search(r'<section class="hi-group hi-bag".*?</section>', html, re.S).group(0)
ok(bag.index('Набор священника') < bag.index('Священный символ') if 'Священный символ' in bag else 'Набор священника' in bag, 'набор — первым в «В сумке»')
ok('packs.css' in html and 'id="pack-dialog"' in html and 'packs.js' in html, 'окно и стили распаковки подключены на «Отряде»')
sheet = pl.get(f'/character/{torin}').get_data(as_text=True)
ok('packs.css' in sheet and f'/item/{pack["id"]}/unpack' in sheet and 'id="pack-dialog"' in sheet, 'на листе героя — та же кнопка «Распаковать»')

# чужой набор не распаковать
ok(pl2.post(f'/item/{pack["id"]}/unpack', data={'csrf_token': pl2.t}, headers=F).status_code == 403, 'чужой игрок распаковать не может')

# распаковка
r = pl.post(f'/item/{pack["id"]}/unpack', data={'csrf_token': pl.t}, headers=F).get_json()
ok(r['ok'] and r['message'] == '«Набор священника» разложен: 10 вещей в сумке.' and len(r['fresh']) == 8 and len(r['merged']) == 2,
   'распаковка: 8 новых строк и 2 прибавки, сообщение «… разложен: 10 вещей в сумке.»')
ok(not by_srd('pack-priest') and by_srd('candle')[0]['qty'] == 12 and by_srd('rations')[0]['qty'] == 5 and by_srd('incense')[0]['qty'] == 2,
   'набора больше нет; свечей 12, рационов 5, благовоний 2')
ok(weight() == before_w and len(items()) == before_n - 1 + 8, 'вес сумки не изменился')
ok(q("SELECT 1 FROM log_entries WHERE text LIKE '%Набор священника» разложен%'"), 'в логе — «Торин: «Набор священника» разложен…»')
ok(json.loads(by_srd('vestments')[0]['data'])['notes'].startswith('Церковные одежды'), 'у вещей набора — описание из справочника')

# «Вернуть набор»
u = pl.post(r['undo'], data={'csrf_token': pl.t}, headers=F).get_json()
ok(u['ok'] and by_srd('pack-priest')[0]['id'] == pack['id'] and by_srd('candle')[0]['qty'] == 2 and by_srd('rations')[0]['qty'] == 3
   and not by_srd('vestments') and weight() == before_w, '«Вернуть набор»: набор снова целый, свечи и рационы — как были')
ok(pl.post(r['undo'], data={'csrf_token': pl.t}, headers=F).status_code == 409, 'второй раз вернуть нельзя')
r = pl.post(f'/item/{pack["id"]}/unpack', data={'csrf_token': pl.t}, headers=F).get_json()
vest = by_srd('vestments')[0]['id']
pl.post(f'/item/{vest}', data={'csrf_token': pl.t, 'action': 'delete'}, headers=F)
g = pl.post(r['undo'], data={'csrf_token': pl.t}, headers=F)
ok(g.status_code == 409 and 'уже не вернуть' in g.get_json()['error'] and not by_srd('pack-priest'), 'вещь из набора выбросили — вернуть набор уже нельзя (лог не ломается)')
ok(pl.post(f'/item/{by_srd("candle")[0]["id"]}/unpack', data={'csrf_token': pl.t}, headers=F).get_json()['error'], 'свечу «распаковать» нельзя — это не набор')

# «+ Предмет» — сразу разложить
torches = sum(i['qty'] for i in by_srd('torch'))
j = add('Набор путешественника', unpack='1')
ok(not by_srd('pack-explorer') and sum(i['qty'] for i in by_srd('torch')) == torches + 10 and by_srd('bedroll') and j['fresh'],
   '«+ Предмет» с «Сразу разложить»: строки набора нет, вещи в сумке, подсветка знает новые строки')
ok(q("SELECT 1 FROM log_entries WHERE text LIKE '%добавлен «Набор путешественника» — сразу разложен%'"), 'в логе — «добавлен … — сразу разложен»')
gm.post(f'/campaign/{cid}/undo', data={'csrf_token': gm.t})
ok(not by_srd('bedroll') and not by_srd('pack-explorer') and sum(i['qty'] for i in by_srd('torch')) == torches, 'отмена в логе убирает все вещи набора')
add('Набор путешественника')
ok(len(by_srd('pack-explorer')) == 1, 'без переключателя набор ложится целым')
dlg = pl.get(f'/campaign/{cid}/party').get_data(as_text=True)
ok('class="pk-addpack" hidden' in dlg and 'name="unpack" value="1" checked disabled' in dlg, 'в «+ Предмет» — блок набора и переключатель «Сразу разложить»')

# сундук отряда
nm, kind, qty, w, data = I.clean_item(MultiDict(I.catalog_form('Набор путешественника')))
lid = x('INSERT INTO loot (campaign_id, name, kind, qty, weight, data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
        (cid, nm, kind, 1, w, json.dumps(data, ensure_ascii=False), A.now()))
ph, gh = pl.get(f'/campaign/{cid}/party').get_data(as_text=True), gm.get(f'/campaign/{cid}/party').get_data(as_text=True)
loot_li = lambda h: next(s for s in re.split(r'<li class="loot-item', h)[1:] if 'Набор путешественника' in s[:900]).split('class="li-note"')[0]
ok('набор · 8 вещей' in loot_li(ph) and 'pk-chips' in loot_li(ph) and 'Разложить в сундуке' not in loot_li(ph), 'игрок видит состав набора в сундуке, но не «Разложить»')
ok(f'/campaign/{cid}/loot/{lid}/unpack' in loot_li(gh) and 'Рюкзак' in loot_li(gh), 'у Мастера — «Разложить в сундуке»')
ok(pl.post(f'/campaign/{cid}/loot/{lid}/unpack', data={'csrf_token': pl.t}).status_code in (302, 403), 'игрок разложить сундук не может')
gm.post(f'/campaign/{cid}/loot/{lid}/unpack', data={'csrf_token': gm.t})
loot = {r['name']: r['qty'] for r in q('SELECT * FROM loot WHERE campaign_id=?', (cid,))}
ok('Набор путешественника' not in loot and loot.get('Факел') == 10 and loot.get('Рационы (1 день)') == 10 and 'Спальник' in loot,
   'в сундуке вместо набора — 8 отдельных вещей')
gm.post(f'/campaign/{cid}/undo', data={'csrf_token': gm.t})
loot = {r['name']: r['qty'] for r in q('SELECT * FROM loot WHERE campaign_id=?', (cid,))}
ok(loot.get('Набор путешественника') == 1 and 'Спальник' not in loot, 'отмена в логе собирает набор обратно')

# Мастер отдаёт набор из сундука — игрок получает подсказку
x('DELETE FROM toasts')
gm.post(f'/campaign/{cid}/loot', data={'csrf_token': gm.t, 'action': 'give', 'lid': str(lid), 'chid': str(torin)})
t = q("SELECT text FROM toasts WHERE user_id=(SELECT id FROM users WHERE username='pl')")
ok(any('Набор путешественника' in r['text'] and 'Распаковать' in r['text'] for r in t), 'уведомление игроку: набор в сумке, «нажмите „Распаковать“»')

# карточка справочника
card = pl.get('/equipment/pack-priest').get_data(as_text=True)
ok('Что внутри' in card and 'href="/equipment/vestments"' in card and '×10' in card, 'в справочнике у набора — состав со ссылками')

print('ALL OK')
