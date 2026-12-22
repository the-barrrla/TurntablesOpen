"""Каталог и сохранение оформления: только временная база."""
import re
import json
from pathlib import Path

from common import A, client, ok, q, tok, x

guest = A.app.test_client()
token = tok(guest.get('/login', follow_redirects=True).get_data(as_text=True))
page = guest.get('/appearance')
ok(page.status_code == 200, 'Каталог доступен гостю')
html = page.get_data(as_text=True)
# Стили: у каждого свои темы и шрифты; по умолчанию — «Сукно и свечи» с «Таверной»
ok(len(A.STYLES) == 14 and sum(len(st['themes']) for st in A.STYLES) == 74, 'Четырнадцать стилей, 74 темы стилей')
ok(all(st['themes'] and st['fonts'] for st in A.STYLES), 'У каждого стиля есть темы и шрифты')
# решение Мастера (18.11.2026): у каждого стиля светлых и тёмных тем поровну
_uneven = [f"{st['id']}: {sum(t['scheme'] == 'dark' for t in st['themes'])} тёмн. / {sum(t['scheme'] == 'light' for t in st['themes'])} светл."
           for st in A.STYLES if st['id'] != 'skazka' and 2 * sum(t['scheme'] == 'dark' for t in st['themes']) != len(st['themes'])]
# «Ночная сказка» (9.12.2026) задумана только ночной: четыре тёмные темы, светлых нет
ok(not _uneven, 'у каждого стиля светлых и тёмных тем поровну' + (f' (не поровну: {_uneven})' if _uneven else ''))
ok('<html lang="ru" data-style="sukno" data-theme="tavern"' in html and 'data-font="alegreya"' in html, 'Гостю по умолчанию — «Сукно и свечи», «Таверна»')
# Быстрое меню (18.11.2026): четыре стиля, у стиля — тёмная и светлая тема и «Своя», размер текста; шрифта нет
def quick_menu(text):
    menu = text.split('<div class="dropdown appearance-panel">', 1)[1].split('</details>', 1)[0]
    panel = menu.split('<div class="themes"', 1)[1].split('<div class="ap-title">', 1)[0]
    return (re.findall(r'class="style-btn[^"]*" data-ui="style" data-value="([^"]+)"', menu),
            re.findall(r'data-ui="theme" data-value="([^"]+)"', panel), menu)


styles_, themes_, menu_ = quick_menu(html)
ok(A.QUICK_STYLES == ['sukno', 'pult', 'letopis', 'paper'] and styles_ == A.QUICK_STYLES, 'В быстром меню — четыре стиля')
ok(A.STYLES_BY_ID['pult']['name'] == 'Консоль', 'стиль «Пульт Мастера» называется «Консоль»')
ok(themes_ == ['tavern', 'day'] and '#custom-theme-title"' in menu_ and '>Своя<br>' in menu_, 'В быстром меню — тёмная и светлая тема стиля и «Своя»')
ok('data-ui="font"' not in menu_ and 'data-ui="scale"' in menu_, 'В быстром меню есть размер текста, а шрифта нет')
for sid in A.QUICK_STYLES:
    st = A.STYLES_BY_ID[sid]
    assert {t['scheme'] for t in st['themes']} == {'dark', 'light'}, sid
    guest.post('/appearance', data={'csrf_token': token, 'style': sid})
    styles_, themes_, _ = quick_menu(guest.get('/appearance').get_data(as_text=True))
    first = lambda scheme: next(t['id'] for t in st['themes'] if t['scheme'] == scheme)  # noqa: E731
    assert styles_ == A.QUICK_STYLES and themes_ == [first('dark'), first('light')], (sid, themes_)
ok(True, 'у каждого из четырёх стилей — первая тёмная и первая светлая тема')
guest.post('/appearance', data={'csrf_token': token, 'style': 'sukno'})
guest.post('/appearance', data={'csrf_token': token, 'theme': 'library'})
ok(quick_menu(guest.get('/appearance').get_data(as_text=True))[1] == ['library', 'day'], 'тема из «Всех настроек» встаёт в меню на место своей (тёмной или светлой)')
guest.post('/appearance', data={'csrf_token': token, 'style': 'ship'})
styles_, themes_, menu_ = quick_menu(guest.get('/appearance').get_data(as_text=True))
ok(styles_ == A.QUICK_STYLES + ['ship'] and 'style-btn style-extra" data-ui="style" data-value="ship" aria-pressed="true"' in menu_,
   'стиль из «Всех настроек» виден в меню пятым и выбранным')
guest.post('/appearance', data={'csrf_token': token, 'style': 'sukno'})
examples = html.split('<div class="modal ap-show-modal" inert>', 1)[1].split('</aside>', 1)[0]
tokens_css = Path(A.app.static_folder, 'tokens.css').read_text(encoding='utf-8')
PALETTE = {'bg', 'panel', 'border', 'text', 'muted', 'accent', 'on-accent', 'red', 'green'}   # цвета темы стиля (MASTER.md 2.2) без своих
for st in A.STYLES:
    sid = st['id']
    assert Path(A.app.static_folder, 'styles', sid + '.css').exists(), sid
    assert guest.post('/appearance', data={'csrf_token': token, 'style': sid}).status_code == 204
    rendered = guest.get('/appearance').get_data(as_text=True)
    assert f'<html lang="ru" data-style="{sid}" data-theme="{st["themes"][0]["id"]}"' in rendered, sid
    assert f'data-font="{st["fonts"][0][0]}"' in rendered, sid
    assert re.findall(r'<link[^>]*/static/styles/([a-z]+)\.css', rendered) == [sid], sid
    for theme in st['themes']:
        block = re.search(r'\[data-style="' + sid + r'"\]:is\(\[data-theme="' + theme['id'] + r'"\][^{]*\{([^}]+)', tokens_css)[1]
        assert PALETTE <= set(re.findall(r'--([\w-]+):', block)), (sid, theme['id'])
        assert guest.post('/appearance', data={'csrf_token': token, 'theme': theme['id']}).status_code == 204
        rendered = guest.get('/appearance').get_data(as_text=True)
        assert f'data-style="{sid}" data-theme="{theme["id"]}"' in rendered, (sid, theme['id'])
        assert examples == rendered.split('<div class="modal ap-show-modal" inert>', 1)[1].split('</aside>', 1)[0]
ok(True, 'Все стили и их темы сохраняются у гостя; полная палитра; примеры одинаковые; грузится файл только выбранного стиля')
user = client('theme-reader')
for st in A.STYLES:
    assert user.post('/appearance', data={'csrf_token': user.t, 'style': st['id']}).status_code == 204
    row = q("SELECT ui_style, ui_theme, ui_font FROM users WHERE username = 'theme-reader'")[0]
    assert (row['ui_style'], row['ui_theme'], row['ui_font']) == (st['id'], st['themes'][0]['id'], st['fonts'][0][0]), row
    assert user.post('/appearance', data={'csrf_token': user.t, 'theme': st['themes'][-1]['id'], 'font': st['fonts'][-1][0]}).status_code == 204
    row = q("SELECT ui_theme, ui_font FROM users WHERE username = 'theme-reader'")[0]
    assert (row['ui_theme'], row['ui_font']) == (st['themes'][-1]['id'], st['fonts'][-1][0]), row
ok(True, 'Стиль, его тема и шрифт сохраняются в аккаунте; новый стиль — с темой и шрифтом по умолчанию')
cur = A.STYLES[-1]
mine = {t['id'] for t in cur['themes']}
foreign = next(t['id'] for st in A.STYLES for t in st['themes'] if t['id'] not in mine)
user.post('/appearance', data={'csrf_token': user.t, 'theme': foreign, 'font': 'alegreya'})
row = q("SELECT ui_theme, ui_font FROM users WHERE username = 'theme-reader'")[0]
assert (row['ui_theme'], row['ui_font']) == (cur['themes'][-1]['id'], cur['fonts'][-1][0]), row
assert user.post('/appearance', data={'theme': cur['themes'][0]['id']}).status_code == 400
user.post('/appearance', data={'csrf_token': user.t, 'theme': 'unknown'})
assert q("SELECT ui_theme FROM users WHERE username = 'theme-reader'")[0]['ui_theme'] == cur['themes'][-1]['id']
other_device = client('theme-reader', create=False)
assert f'data-style="{cur["id"]}" data-theme="{cur["themes"][-1]["id"]}"' in other_device.get('/appearance').get_data(as_text=True)
ok(True, 'CSRF, темы и шрифты чужого стиля, неизвестные темы, восстановление на другом устройстве')
# тема, сохранённая до стилей: стиль по умолчанию и его первая тема
old = client('old-theme')
x("UPDATE users SET ui_style = '', ui_theme = 'pearl', ui_font = 'serif' WHERE username = 'old-theme'")
old_html = old.get('/appearance').get_data(as_text=True)
ok('data-style="sukno" data-theme="tavern"' in old_html and 'data-font="alegreya"' in old_html, 'Тема до стилей → «Сукно и свечи», «Таверна»')

lab_catalog = user.get('/lab/themes.html')
assert lab_catalog.status_code == 200
lab_html = lab_catalog.get_data(as_text=True)
assert '<title>Темы оформления · Лаборатория анимаций</title>' in lab_html
assert 'src="/lab/chrome.js"' in lab_html
assert examples == lab_html.split('<div class="modal ap-show-modal" inert>', 1)[1].split('</aside>', 1)[0]
assert len(re.findall(r'class="theme-btn" data-ui="theme"', lab_html)) == len(cur['themes'])
assert f'data-style="{cur["id"]}"' in lab_html and f'/static/styles/{cur["id"]}.css' in lab_html
chrome_js = user.get('/lab/chrome.js').get_data(as_text=True)
# быстрое меню «Оформление» лаборатория берёт у сайта, своей старой копии (темы списком, 8 шрифтов) нет
assert "doc.querySelector('details.appearance')" in chrome_js and "setAttribute('href', 'themes.html')" in chrome_js
assert 'data-lab-ui' not in chrome_js and 'Книжный' not in chrome_js
ok(True, 'Каталог лаборатории использует её шапку, стиль и те же темы и примеры; меню «Оформление» — с сайта')

for theme_id in (cur['themes'][0]['id'], cur['themes'][1]['id']):
    assert user.post('/appearance', data={'csrf_token': user.t, 'theme': theme_id}).status_code == 204
    assert f'data-theme="{theme_id}"' in user.get('/lab/themes.html').get_data(as_text=True)
    lab_index = user.get('/lab/index.html').get_data(as_text=True)
    assert f'"theme": "{theme_id}"' in lab_index and f'"style": "{cur["id"]}"' in lab_index
    assert f'"scale": "m"' in lab_index
    assert f'data-theme="{theme_id}"' in user.get('/appearance').get_data(as_text=True)
ok(True, 'Стиль и тема из общего хранилища действуют на сайт и все страницы лаборатории')

base = cur['themes'][1]
palette = dict(zip(('bg', 'panel', 'accent', 'text'), base['c']))
palette.update(base=base['id'], accent2=base['c'][2])
assert user.post('/appearance', data={'csrf_token': user.t, 'theme': 'custom',
                                      'custom_theme': json.dumps(palette)}).status_code == 204
assert f'data-theme="custom" data-theme-base="{base["id"]}"' in user.get('/lab/themes.html').get_data(as_text=True)
assert '"theme": "custom"' in user.get('/lab/index.html').get_data(as_text=True)
palette.update(base='pearl')   # своя тема с основой из тем до стилей — основой становится первая тема стиля
assert user.post('/appearance', data={'csrf_token': user.t, 'theme': 'custom',
                                      'custom_theme': json.dumps(palette)}).status_code == 204
assert f'data-theme="custom" data-theme-base="{cur["themes"][0]["id"]}"' in user.get('/appearance').get_data(as_text=True)
ok(True, 'Своя палитра на основе темы стиля; открывается и в лаборатории')

# Доступность: текстовый акцент не ниже 4.5:1 на --panel и --bg в каждой теме; уменьшение движения; aria-current; зоны нажатия
static_dir = Path(__file__).resolve().parent.parent / 'static'
tokens_css = (static_dir / 'tokens.css').read_text(encoding='utf-8')
style_css = ''.join((static_dir / f).read_text(encoding='utf-8') for f in ('base.css', 'components.css', 'screens.css'))   # бывший style.css (шаг 5.5)
css = tokens_css + style_css
# Токены в одном месте: темы и общие переменные только в tokens.css, он подключён перед style.css везде
ok('[data-theme=' not in style_css and ':root {' not in style_css and '[data-theme="tavern"]' in tokens_css, 'темы и общие переменные — только в tokens.css')
root = static_dir.parent
for page in ('templates/base.html', 'templates/tv.html', 'templates/lab_appearance.html', 'templates/music_window.html',
             'animation-lab/index.html', 'animation-lab/ritual.html', 'animation-lab/sounds.html'):
    text = (root / page).read_text(encoding='utf-8')
    ok(text.count('tokens.css') >= 1 and text.index('tokens.css') < text.index('base.css') < text.index('components.css') < text.index('screens.css'), page + ': tokens.css, base.css, components.css, screens.css — по порядку')
# Кнопки: у каждой кнопки-значка (.icon-btn) в шаблонах и скриптах есть подпись — aria-label или title
import glob as _glob
_unnamed = [f for f in _glob.glob(str(root / 'templates' / '*.html')) + _glob.glob(str(static_dir / '*.js'))
            for tag in re.findall(r'<(?:button|a)\b[^>]*class=["\'][^"\']*\bicon-btn\b[^>]*>', Path(f).read_text(encoding='utf-8'))
            if not re.search(r'aria-label|title=|aria-labelledby', tag)]
ok(not _unnamed, 'у кнопок-значков есть подпись' + (f' (нет: {_unnamed})' if _unnamed else ''))
ok('.btn:focus-visible' in style_css and '(pointer: coarse)' in style_css and 'var(--touch)' in style_css, 'кнопки: видимый фокус и зона касания 44 px')
js = (Path(__file__).resolve().parent.parent / 'static' / 'party.js').read_text(encoding='utf-8')


def _lum(h):
    c = [int(h.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def _mix(a, b, p):
    f = lambda h: [int(h.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]  # noqa: E731
    return '#' + ''.join(f'{round(x * p + y * (1 - p)):02x}' for x, y in zip(f(a), f(b)))


def _cr(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + .05) / (lo + .05)


m = re.search(r'--accent-text: color-mix\(in srgb, var\(--accent\) (\d+)%, var\(--text\)\)', css)
ok(m is not None, 'D06: в стилях есть --accent-text')
# Контраст всех 70 тем стилей: текст ≥ 7:1, приглушённый, акцент для текста, красный и зелёный ≥ 4.5:1
# на фоне и карточке; подпись на акцентной кнопке ≥ 4.5:1. Своя доля акцента для текста у темы — правилом «… * { --accent-text }».
bad = []
for sid, tid, body in re.findall(r'\[data-style="([a-z]+)"\]:is\(\[data-theme="([a-z0-9]+)"\][^{]*\{([^}]*)\}', tokens_css):
    v = dict(re.findall(r'--([\w-]+):\s*(#[0-9a-fA-F]{6})\b', body))
    own = re.search(r'\[data-style="' + sid + r'"\]\[data-theme="' + tid + r'"\] \*[^{]*\{ --accent-text: color-mix\(in srgb, var\(--accent\) (\d+)%', tokens_css)
    v['accent-text'] = _mix(v['accent'], v['text'], int((own or m).group(1)) / 100)
    for fg, need in (('text', 7), ('muted', 4.5), ('accent-text', 4.5), ('red', 4.5), ('green', 4.5)):
        bad += [f'{sid}/{tid}: {fg} на {b}' for b in ('bg', 'panel') if _cr(v[fg], v[b]) < need]
    if _cr(v['on-accent'], v['accent']) < 4.5:
        bad.append(f'{sid}/{tid}: подпись на акценте')
ok(not bad, 'D06, 6.2: контраст всех пар во всех темах стилей' + (f' (не проходят: {bad})' if bad else ''))
# Своя тема (6.3): служебные цвета выводятся из её цветов — проверка на палитрах всех тем стилей как своих
custom = re.search(r'\[data-style\]\[data-theme="custom"\] \{([^}]*)\}', tokens_css).group(1)
ok({'felt', 'pale-r', 'pale-g', 'pale-y', 'pale-b', 'mark', 'edge', 'shade'} <= set(re.findall(r'--([\w-]+):', custom)) and len(re.findall(r'--(?:red|green|info): color-mix', custom)) == 3,
   '6.3: своя тема выводит красный, зелёный, сукно, бледные плашки, маркер и обводку из своих цветов')
bad = []
for sid, tid, body in re.findall(r'\[data-style="([a-z]+)"\]:is\(\[data-theme="([a-z0-9]+)"\][^{]*\{([^}]*)\}', tokens_css):
    v = dict(re.findall(r'--([\w-]+):\s*(#[0-9a-fA-F]{6})\b', body))
    panel = _mix(v['text'], v['bg'], .04 if _lum(v['bg']) > .4 else .07)   # как complete() в _appearance_script.html
    for name, (base, pct) in {k: (b, p) for k, b, p in re.findall(r'--(red|green|info): color-mix\(in srgb, (#[0-9a-f]{6}) (\d+)%', custom)}.items():
        c = _mix(base, v['text'], int(pct) / 100)
        bad += [f'{sid}/{tid}: {name}' for b in (v['bg'], panel) if _cr(c, b) < 4.5]
ok(not bad, '6.3: служебные цвета своей темы ≥ 4.5:1 на её фоне и карточке' + (f' (не проходят: {bad})' if bad else ''))
for page in ('templates/base.html', 'templates/lab_appearance.html', 'templates/music_window.html', 'templates/tv.html'):
    ok('color-scheme:{{ ui.custom_scheme }}' in (root / page).read_text(encoding='utf-8'), page + ': схема своей темы — по яркости её фона')
ok('color: var(--accent);' not in re.sub(r'[-\w]color: var\(--accent\);', '', css), 'D06: мелкий текст не использует «голый» --accent')
ok('.ptab-badge.dot { animation: none; }' in css and '.fx-reduced .ptab-badge.dot' in css, 'Движение: точка-счётчик не пульсирует при «уменьшить движение»')
ok("behavior: reduced() ? 'auto' : 'smooth'" in js and "'smooth'})" not in js.replace("reduced() ? 'auto' : 'smooth'})", ''), 'Движение: прокрутка вкладок учитывает настройку')
ok('aria-current' in js and 'removeAttribute(\'aria-current\')' in js, 'D04: у активной вкладки aria-current')
ok('sr-only' in js and 'Количество' in js and 'Есть новое' in js, 'D04: число и точка в счётчиках различаются для всех')
ok('.pip::after' in css and '44px' in css, 'D06: зона нажатия 44 px у ячеек, «?» и звёзд на телефоне')
tracker = "".join((Path(__file__).resolve().parent.parent / 'templates' / f).read_text(encoding='utf-8') for f in ('_tracker.html', '_hero_parts.html'))
ok(tracker.count('pip-count') >= 3 and '/ 6' in tracker, 'Текущее / максимум: ячейки, договор, спасброски от смерти, истощение')
# Шрифты стилей: локально, только выбранного стиля; у каждого семейства из tokens.css есть @font-face и лицензия
fonts_dir = static_dir / 'fonts'
bad = []
for st in A.STYLES:
    sid = st['id']
    fcss = fonts_dir / f'style-{sid}.css'
    if not fcss.exists():
        bad.append(f'{sid}: нет fonts/style-{sid}.css'); continue
    text = fcss.read_text(encoding='utf-8')
    bad += [f'{sid}: нет файла {u}' for u in re.findall(r"url\('([^']+)'\)", text) if not (fonts_dir / u).exists()]
    fams = set()
    for blk in re.findall(r'\[data-style="' + sid + r'"\][^{]*\{([^}]*)\}', tokens_css):
        for m_ in re.finditer(r"--font-[\w-]+\s*:\s*([^;]+);", blk):
            fams |= set(re.findall(r"'([^']+)'", m_.group(1)))
    have = set(re.findall(r"font-family:\s*'([^']+)'", text))
    bad += [f'{sid}: нет @font-face «{f}»' for f in sorted(fams - have)]
    bad += [f'{sid}: нет лицензии «{f}»' for f in sorted(fams) if not list(fonts_dir.glob(re.sub(r'[^a-z0-9]+', '', f.lower()) + '-*.txt'))]
ok(not bad, 'шрифты всех стилей локально, с лицензиями' + (f' ({bad[:5]})' if bad else ''))
page_html = A.app.test_client().get('/appearance').get_data(as_text=True)
ok(re.findall(r'<link[^>]*/static/fonts/style-([a-z]+)\.css', page_html) == ['sukno'], 'страница грузит шрифты только выбранного стиля')

# Шрифты внутри стиля (декабрь 2026): наборы стиля и выбор по отдельности — заголовки, текст, кнопки и подписи, цифры.
# Шрифт текста набора задан сам, а не var(--font-ui): иначе выбор «Кнопки и подписи» уводил бы за собой и текст.
font_blocks = re.findall(r'\[data-style="[a-z]+"\]\[data-font="[a-z0-9]+"\]\s*\{([^}]*)\}', tokens_css)
ok(font_blocks and not [b for b in font_blocks if re.search(r'--font-body:\s*var\(--font-ui\)', b)], 'шрифт текста набора не зависит от шрифта кнопок и подписей')
ok(all(set(st['font_css']) == {k for k, _ in st['fonts']} and all(v['head'] and v['ui'] for v in st['font_css'].values()) for st in A.STYLES),
   'у каждого набора известны шрифты заголовков и текста')
F = A.fonts_mod
ok(len(F.FAMILIES) == 52 and all((fonts_dir / f'fam-{f["id"]}.css').exists() for f in F.FAMILIES if f['file']) and (fonts_dir / 'all.css').exists(),
   '50 семейств с файлами и два системных; у каждого семейства свой файл')
ok(all(st['families_own'] and len(st['families_own']) + sum(len(g) for _, g in st['family_groups']) == 52 for st in A.STYLES),
   'в каждом стиле семейства делятся на свои и остальные')
ok(all(fam in {f['id'] for f in st['families_own']} for st in A.STYLES for roles in st['set_families'].values() for fam in roles.values()),
   'шрифты наборов стиля — из его же семейств')
splitter = client('font-splitter')
P = lambda **kw: splitter.post('/appearance', data=dict(kw, csrf_token=splitter.t)).status_code
G = lambda: splitter.get('/appearance').get_data(as_text=True)
S = lambda: json.loads(q("SELECT ui_font_roles FROM users WHERE username = 'font-splitter'")[0]['ui_font_roles'] or '{}')
ok(P(style='pult') == 204 and P(font='plex') == 204, 'стиль и набор шрифтов сохраняются')
menu = G()
quick = menu.split('<div class="dropdown appearance-panel">', 1)[1].split('</details>', 1)[0]
ok('data-ui="font"' not in quick and 'Шрифт' not in quick, 'в быстром меню шрифта нет — он на странице «Оформление»')
ok('style="font-family: &#39;Tektur&#39;' in menu and 'data-font-roles' in menu and 'data-font-mode' not in menu, 'набор показан своим шрифтом; прежнего «Раздельно» нет')
ok('<style id="ui-font-roles"></style>' in menu and '/static/fonts/fam-' not in menu.split('</head>')[0], 'без своих шрифтов страница не грузит лишнего')
ok(P(font_roles=json.dumps({'head': 'firasans', 'num': 'caveat', 'ui': ''})) == 204 and S() == {'pult': {'set': 'plex', 'head': 'firasans', 'num': 'caveat'}},
   'шрифты ролей сохраняются в своём стиле; пустая роль — как в наборе')
head = G().split('</head>')[0]
ok("--font-head:'Fira Sans', system-ui, sans-serif;" in head and "--font-num:'Caveat', cursive;" in head and '--font-ui:' not in head.split('id="ui-font-roles"')[1][:300],
   'выбранные роли перекрывают шрифты набора')
ok(re.findall(r'/static/fonts/fam-([a-z0-9]+)\.css', head) == ['caveat'], 'отдельно грузится только семейство не из своего стиля')
ok(P(font_roles=json.dumps({'head': 'nosuch'})) == 400 and P(font_roles='[1]') == 400 and P(font_roles=json.dumps({'title': 'caveat'})) == 400 and P(font_roles='{') == 400,
   'неизвестные роли и семейства отклоняются')
P(style='sukno')
row = q("SELECT ui_font FROM users WHERE username = 'font-splitter'")[0]
ok(row['ui_font'] == 'alegreya' and '<style id="ui-font-roles"></style>' in G(), 'в другом стиле — его шрифты, чужой выбор не действует')
P(style='pult')
row = q("SELECT ui_font FROM users WHERE username = 'font-splitter'")[0]
ok(row['ui_font'] == 'plex' and "--font-head:'Fira Sans'" in G(), 'при возврате в стиль возвращаются его набор и свои шрифты')
ok(P(font='condensed') == 204 and S()['pult'] == {'set': 'condensed'} and '<style id="ui-font-roles"></style>' in G(), 'выбор набора заменяет шрифты всех ролей')
ok(F.legacy_roles('ptserif', 'same') == {'head': 'ptserif'} and F.legacy_roles('serif', 'rubik') == {'head': 'sysserif', 'ui': 'rubik'}, 'прежнее «Раздельно» переводится в роли')
old_guest = A.app.test_client()
old_guest.set_cookie('ui_font_head', 'ptserif')
old_head = old_guest.get('/appearance').get_data(as_text=True).split('</head>')[0]
ok("--font-head:'PT Serif', Georgia, serif;" in old_head and '/static/fonts/fam-ptserif.css' in old_head, 'прежнее «Раздельно» гостя продолжает действовать')

# Живой фон (16.11.2026): в выборе — «Нет», три встроенных фона и 17 фонов из livebg-more.js, у каждого — образец;
# скрипт с дополнительными фонами подгружается по адресу с версией из data-more
bg_page = splitter.get('/appearance').get_data(as_text=True)
bg_ids = re.findall(r'class="lb-tile" data-motion-bg="([a-z]+)"', bg_page)
more_ids = re.findall(r'^  DEFS\.([a-z]+) = \{', Path(A.app.static_folder, 'livebg-more.js').read_text(encoding='utf-8'), re.M)
ok(bg_ids[:4] == ['off', 'dots', 'aurora', 'light'] and len(more_ids) == 17 and sorted(bg_ids[4:]) == sorted(more_ids),
   'в выборе живого фона — все фоны, и каждый описан в livebg-more.js')
ok(sorted(re.findall(r'data-lb-thumb="([a-z]+)"', bg_page)) == sorted(bg_ids[1:]), 'у каждого фона, кроме «Нет», есть образец')
ok(re.search(r'livebg\.js\?v=\d+" data-more="/static/livebg-more\.js\?v=\d+"', bg_page), 'дополнительные фоны подгружаются с версией файла')
# ползунки фона (как на reactbits.dev): место под них на странице и по три своих настройки у каждого из 17 фонов
more_js = Path(A.app.static_folder, 'livebg-more.js').read_text(encoding='utf-8')
ok('<div class="lb-opts" data-lb-opts hidden></div>' in bg_page, 'на странице есть место для ползунков выбранного фона')
ok(len(re.findall(r'^    opts: \[\{k: ', more_js, re.M)) == 17 and all(len(re.findall(r"\{k: '", blk)) == 3 for blk in re.findall(r'^    opts: (\[.*?\]),', more_js, re.M | re.S)),
   'у каждого из 17 фонов — по три своих ползунка')
print('ALL OK')
