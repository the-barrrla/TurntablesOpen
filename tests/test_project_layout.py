"""Пути после организации проекта: импорты, ресурсы сайта и лаборатории."""
import importlib
import pkgutil
from pathlib import Path

from common import A, client, ok
import turntables

root = Path(A.BASE_DIR)
for info in pkgutil.iter_modules(turntables.__path__):
    importlib.import_module('turntables.' + info.name)
ok(True, 'все серверные модули импортируются из пакета')
ok(Path(A.app.static_folder) == root / 'static', 'статика находится в корне проекта')
ok(Path(A.DB_PATH).parent != root / 'data', 'проверка использует отдельную временную базу')

gm = client('layout_gm', admin=True)
for url in ('/', '/wiki', '/characters/my', '/lab/', '/lab/lab.js', '/static/tokens.css', '/static/base.css', '/static/components.css', '/static/screens.css',
            '/static/spells.json', '/static/equipment.json', '/static/monsters.json',
            '/static/option_reference.json', '/learn', '/static/campfire.ogg'):
    response = gm.get(url, follow_redirects=True)
    ok(response.status_code == 200, 'доступен ресурс ' + url)
print('ALL OK')
