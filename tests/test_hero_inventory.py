"""«Отряд → Герой → Инвентарь»: те же предметы, что на листе (остаток один), разложены для игры;
кнопки на «Отряде» отвечают JSON (без перехода на лист), с листа — как прежде, возвратом к «Снаряжению»."""
import json
import re
from html.parser import HTMLParser

from common import *
import seed
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

gm, pl, pl2 = client('gm', admin=True, create=False), client('pl', create=False), client('pl2', create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]['id']
F = {'X-Requested-With': 'fetch'}


def item(name, kind, qty=1, **data):
    return x('INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
             ('pc', torin, name, kind, qty, 1, json.dumps(data, ensure_ascii=False), 0, A.now()))


row = lambda iid: q('SELECT * FROM items WHERE id=?', (iid,))[0] if q('SELECT 1 FROM items WHERE id=?', (iid,)) else None
data = lambda iid: json.loads(row(iid)['data'])

# раскладка для игры — чистая функция
inv = {'items': [dict(id=1, name='Факел', kind='gear', qty=5, data={}), dict(id=2, name='Свиток заклинания (1 круг)', kind='consumable', qty=1, data={}),
                 dict(id=3, name='Меч', kind='weapon', qty=1, data={'equipped': True}), dict(id=4, name='Палочка', kind='magic', qty=1, data={'charges_max': 7, 'attuned': True}),
                 dict(id=5, name='Кольцо', kind='magic', qty=1, data={'attuned': True}), dict(id=6, name='Верёвка', kind='gear', qty=1, data={}),
                 dict(id=7, name='Стрелы', kind='ammo', qty=20, data={})],
       'attacks': [{'id': 3, 'to_hit': '+5', 'damage': '1к8+3', 'dtype': 'рубящий'}]}
G = A.inventory_play(inv)
ok([k for k, _, _ in G] == ['use', 'worn', 'bag'] and [t for _, t, _ in G] == ['Под рукой', 'Надето', 'В сумке'], 'три группы: «Под рукой», «Надето», «В сумке»')
names = {k: [i['name'] for i in items] for k, _, items in G}
ok(names == {'use': ['Факел', 'Свиток заклинания (1 круг)', 'Палочка', 'Стрелы'], 'worn': ['Меч', 'Кольцо'], 'bag': ['Верёвка']},
   'свет, свитки, заряды, боеприпасы — под рукой; надетое и настроенное — «Надето»; остальное — в сумке')
icons = {i['name']: i['icon'] for _, _, items in G for i in items}
ok(icons['Факел'] == 'u-torch' and icons['Свиток заклинания (1 круг)'] == 'u-scroll' and icons['Меч'] == 'u-combat', 'свои значки у света и свитков')
ok(G[1][2][0]['atk']['to_hit'] == '+5' and G[0][2][0]['atk'] is None, 'у оружия — готовые цифры атаки')
ok(A.inventory_play({'items': [], 'attacks': []}) == [], 'пусто — без групп')

potion = item('Зелье лечения', 'consumable', 3, effect='2к4+2 лечения', magic=True, notes='Красная жидкость мерцает.')
wand = item('Палочка огненных шаров', 'magic', 1, charges=5, charges_max=7, recharge='1к6+1', recharge_when='dawn', attunement=True, attuned=True, magic=True)
torch = item('Факел', 'gear', 5)
sword = item('Длинный меч', 'weapon', 1, damage='1к8', dtype='рубящий', equipped=True, proficient=True, srd='longsword')
rope = item('Верёвка', 'gear', 1)
ring = item('Кольцо невидимости', 'magic', 1, attunement=True, magic=True)

# экран игрока
html = pl.get(f'/campaign/{cid}/party').get_data(as_text=True)
ok('id="hero-inv"' in html and 'hero-inv.css' in html and 'hero-inv.js' in html, 'у игрока на «Герое» — блок «Инвентарь» со своими стилями и скриптом')
hero_at, inv_at = html.index('id="hero"'), html.index('id="hero-inv"')
ok(re.search(r'class="[^"]*\btracker\b', html[hero_at:inv_at]) and inv_at < html.index('id="hero-checks"'), 'блок — под трекером героя, над «Проверками»')
sec = {m.group(1): m.group(2) for m in re.finditer(r'<section class="hi-group hi-(\w+)".*?>(.*?)</section>', html, re.S)}
ok(set(sec) == {'use', 'worn', 'bag'} and 'Зелье лечения' in sec['use'] and 'Палочка огненных шаров' in sec['use'] and 'Факел' in sec['use']
   and 'Длинный меч' in sec['worn'] and 'Верёвка' in sec['bag'] and 'Кольцо невидимости' in sec['bag'], 'предметы разложены по группам')
li = {n: next(s for s in re.split(r'<li class="hi-item', html) if n in s.split('</li>')[0][:600]).split('</li>')[0]
      for n in ('Зелье лечения', 'Палочка огненных шаров', 'Факел', 'Длинный меч', 'Верёвка')}
ok('value="qty"' in li['Зелье лечения'] and '<b class="hi-n">3</b>' in li['Зелье лечения'], 'у зелья — счётчик «− 3 +»')
ok(f'/item/{wand}/charge' in li['Палочка огненных шаров'] and li['Палочка огненных шаров'].count('<i class="on">') == 5 and '5 из 7 зарядов' in li['Палочка огненных шаров'],
   'у палочки — заряды: 5 бусин из 7 и кнопки −/+')
ok(f'/item/{torch}/light' in li['Факел'] and 'value="qty"' in li['Факел'], 'у факела — «Зажечь» и счётчик')
ok('value="qty"' not in li['Верёвка'], 'у одиночной вещи счётчика нет — количество меняется в «Изменить»')
ok('к попаданию' in li['Длинный меч'] and 'value="equip"' in li['Длинный меч'], 'у оружия — бонус попадания и урон, «Снять»')
ok('<template class="gl-card">' in li['Зелье лечения'] and 'Красная жидкость мерцает.' in li['Зелье лечения'], 'название открывает карточку с описанием')


class Outer(HTMLParser):
    """Какие блоки (по id) окружают окно предмета: живое обновление перерисовывает #live-root, окно должно быть вне его."""
    TAGS = ('div', 'section', 'details', 'dialog', 'main', 'ul', 'li', 'form')

    def __init__(self):
        super().__init__()
        self.stack, self.found = [], None

    def handle_starttag(self, tag, attrs):
        if tag in self.TAGS:
            a = dict(attrs)
            if a.get('id') == 'item-dialog':
                self.found = [s for s in self.stack if s]
            self.stack.append(a.get('id'))

    def handle_endtag(self, tag):
        if tag in self.TAGS and self.stack:
            self.stack.pop()


o = Outer()
o.feed(html)
ok(html.count('id="item-dialog"') == 1 and o.found is not None and 'live-root' not in o.found, 'окно «+ Предмет» — одно, вне живого обновления')
ok('var EQ = null' in html and 'equipment.json' in html, 'справочник не вшит в «Отряд» — грузится при открытии окна')
sheet = pl.get(f'/character/{torin}').get_data(as_text=True)
ok('var EQ = {' in sheet and 'id="item-dialog"' in sheet and 'hero-inv' not in sheet, 'на листе окно — прежнее, справочник в странице')
gmh = gm.get(f'/campaign/{cid}/party').get_data(as_text=True)
ok('id="hero-inv"' not in gmh and 'hero-inv.js' not in gmh and 'id="item-dialog"' not in gmh, 'у Мастера своего героя нет — и блока нет')

# кнопки «Отряда»: JSON, тот же остаток, что на листе
r = pl.post(f'/item/{potion}', data={'csrf_token': pl.t, 'action': 'qty', 'delta': '-1'}, headers=F)
ok(r.status_code == 200 and r.get_json() == {'ok': True, 'error': '', 'message': ''} and row(potion)['qty'] == 2, 'зелье −1: JSON, в базе 2')
ok('<b class="hi-n">2</b>' in pl.get(f'/campaign/{cid}/party').get_data(as_text=True) and '×2' in pl.get(f'/character/{torin}').get_data(as_text=True),
   'остаток один: 2 и на «Герое», и на листе')
ok(pl.post(f'/item/{wand}/charge', data={'csrf_token': pl.t, 'd': '-1'}, headers=F).get_json()['ok'] and data(wand)['charges'] == 4, 'заряд −1: JSON, 4/7')
ok(pl.post(f'/item/{torch}/light', data={'csrf_token': pl.t}, headers=F).get_json()['ok'] and data(torch)['lit'], 'факел зажжён без перехода')
ok(pl.post(f'/item/{sword}', data={'csrf_token': pl.t, 'action': 'equip'}, headers=F).get_json()['ok'] and not data(sword)['equipped'], 'меч снят')
r = pl.post(f'/character/{torin}/coins', data={'csrf_token': pl.t, 'gp': '15', 'sp': '3'}, headers=F)
coins = json.loads(q('SELECT data FROM character_state WHERE character_id=?', (torin,))[0]['data'])['coins']
ok(r.get_json()['ok'] and coins['gp'] == 15 and coins['sp'] == 3, 'кошелёк: 15 зм, 3 см')
r = pl.post(f'/character/{torin}/items', data={'csrf_token': pl.t, 'name': 'Зелье героизма', 'kind': 'consumable', 'qty': '2', 'weight': '0.5'}, headers=F)
ok(r.get_json()['ok'] and q("SELECT qty FROM items WHERE owner_id=? AND name='Зелье героизма'", (torin,))[0]['qty'] == 2, '«+ Предмет»: добавлено без перехода')
r = pl.post(f'/character/{torin}/items', data={'csrf_token': pl.t, 'name': '  ', 'kind': 'gear'}, headers=F)
ok(r.get_json() == {'ok': False, 'error': 'Укажите название предмета.', 'message': ''}, 'без названия — ошибка в JSON, а не плашка на листе')
r = pl.post(f'/item/{potion}/deposit', data={'csrf_token': pl.t, 'qty': '1', 'expected_qty': '2'}, headers=F)
ok(r.get_json()['ok'] and 'в общей добыче' in r.get_json()['message'] and row(potion)['qty'] == 1, '«В общую добычу»: сообщение для всплывашки')
for n in ('Амулет', 'Плащ'):
    item(n, 'magic', 1, attunement=True, attuned=True)
r = pl.post(f'/item/{ring}', data={'csrf_token': pl.t, 'action': 'attune'}, headers=F)
ok(r.status_code == 200 and not r.get_json()['ok'] and 'Нельзя настроиться больше чем на 3' in r.get_json()['error'] and not data(ring).get('attuned'),
   'четвёртая настройка: отказ текстом в JSON')
r = pl.post(f'/item/{ring}', data={'csrf_token': pl.t, 'action': 'attune'})
ok(r.status_code == 302 and r.headers['Location'].endswith(f'/character/{torin}#inventory') and 'Нельзя настроиться' in pl.get(f'/character/{torin}').get_data(as_text=True),
   'с листа — как прежде: возврат к «Снаряжению» и плашка')
unid = item('Странный жезл', 'magic', 1, unid=True)
r = pl.post(f'/item/{unid}/identify', data={'csrf_token': pl.t, 'how': 'rest'}, headers=F)
ok(r.get_json() == {'ok': True, 'error': '', 'message': 'Запрос отправлен Мастеру.'}, 'опознание: «Запрос отправлен Мастеру»')
r = pl.post(f'/item/{rope}', data={'csrf_token': pl.t, 'action': 'delete'}, headers=F)
ok(r.get_json()['ok'] and row(rope) is None, 'удалено без перехода')
ok(pl2.post(f'/item/{potion}', data={'csrf_token': pl2.t, 'action': 'qty', 'delta': '-1'}, headers=F).status_code == 403 and row(potion)['qty'] == 1,
   'чужой герой: отказ')
print('ALL OK')
