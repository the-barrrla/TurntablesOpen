"""GM can upload and position race and class art; players only see the result."""
from common import *
import io
from PIL import Image

gm = client('gm', admin=True)
pl = client('pl')
assert gm.get('/admin/art').status_code == 200
assert pl.get('/admin/art').status_code == 403

d = {'csrf_token': gm.t, 'key': 'elf'}
r = gm.post('/admin/art', data={**d, 'action': 'pos', 'x': '10', 'y': '-5', 's': '1.2'})
assert r.status_code == 200
m = pl.get('/art/map.json').get_json()
assert m['races']['elf']['x'] == 10 and m['races']['elf']['url'].startswith('/static/img/races/elf'), m

# сильное приближение: край картинки дальше 100 % рамки — сдвиг до ±250 %
gm.post('/admin/art', data={**d, 'action': 'pos', 'x': '-180', 'y': '999', 's': '9'})
m = pl.get('/art/map.json').get_json()['races']['elf']
assert m['x'] == -180 and m['y'] == 250 and m['s'] == 4, m

buf = io.BytesIO(); Image.new('RGB', (40, 60), 'red').save(buf, 'PNG'); buf.seek(0)
r = gm.post('/admin/art', data={**d, 'action': 'upload', 'file': (buf, 'a.png')}, content_type='multipart/form-data')
assert r.status_code == 200, r.get_data(as_text=True)
j = r.get_json()     # редактору — адрес новой картинки и положение, без перезагрузки страницы
u = pl.get('/art/map.json').get_json()['races']['elf']['url']
assert j['url'] == u and j['custom'] is True and (j['x'], j['y'], j['s']) == (0, 0, 1), j
f = pl.get(u); assert f.status_code == 200; f.close()
assert gm.post('/admin/art', data={**d, 'key': 'nope', 'action': 'pos'}).status_code == 400
j = gm.post('/admin/art', data={**d, 'action': 'reset'}).get_json()
assert j['custom'] is False and j['url'].startswith('/static/img/races/elf'), j
# без своей картинки в карте — запасной файл static/img/races/elf.jpg без сдвига: конструктор не угадывает адреса
m = pl.get('/art/map.json').get_json()['races']['elf']
assert m['url'].startswith('/static/img/races/elf') and (m['x'], m['y'], m['s']) == (0, 0, 1), m
assert 'human' not in pl.get('/art/map.json').get_json()['races']     # нет ни загрузки, ни файла — нет и записи

# страница: плитки как в конструкторе — клякса как у maskOf, строка характеристик, группы по редкости
h = gm.get('/admin/art').get_data(as_text=True)
def mask(key):      # maskOf из templates/character_edit.html
    v = 7.0
    for ch in key:
        v = v * 31 + ord(ch)
    return 'mk-%d' % int(v % 48)
assert f'data-key="elf"' in h and mask('elf') in h.split('data-key="elf"')[1].split('</li>')[0]
assert '+2 ЛОВ · 30 фт.' in h and 'Основные' in h and 'Очень редкие' in h
assert 'href="/admin/art?kind=classes"' in h and 'aria-current="page">Расы' in h

# классы: та же страница с переключателем, своя запись в карте
assert gm.get('/admin/art?kind=nope').status_code == 404
h = gm.get('/admin/art?kind=classes').get_data(as_text=True)
assert 'aria-current="page">Классы' in h and 'data-key="wizard"' in h and 'data-key="elf"' not in h
assert 'к6 · Интеллект' in h and 'Магия: Интеллект' in h and 'Без заклинаний от класса' in h and 'class="pk-group"' not in h
assert 'Следующий класс' in h and 'в описании класса' in h and '"classes"' in h
c = {'csrf_token': gm.t, 'kind': 'classes', 'key': 'wizard'}
assert gm.post('/admin/art', data={**c, 'key': 'elf', 'action': 'pos'}).status_code == 400     # раса — не класс
buf = io.BytesIO(); Image.new('RGB', (60, 80), 'blue').save(buf, 'PNG'); buf.seek(0)
j = gm.post('/admin/art', data={**c, 'action': 'upload', 'file': (buf, 'w.png')}, content_type='multipart/form-data').get_json()
assert j['custom'] is True and j['url'].startswith('/art/file/classes-wizard-'), j
gm.post('/admin/art', data={**c, 'action': 'pos', 'x': '4', 'y': '-6', 's': '1.5'})
m = pl.get('/art/map.json').get_json()
assert m['classes']['wizard'] == {'url': j['url'], 'x': 4, 'y': -6, 's': 1.5}, m['classes']
assert 'wizard' not in m['races'], m['races']
j = gm.post('/admin/art', data={**c, 'action': 'reset'}).get_json()
assert j['custom'] is False and j['url'] == '', j
assert 'wizard' not in pl.get('/art/map.json').get_json().get('classes', {})
print('ALL OK')
