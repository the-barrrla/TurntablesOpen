"""Собранные шаблоны хранятся между запусками (turntables/page_cache.py): правка шаблона видна сразу,
порча и пропажа файлов страницы не ломают."""
import glob
import shutil
import tempfile

import jinja2
from jinja2 import filters, nodes
from jinja2 import tests as jtests

from common import *
import seed  # noqa: F401
from turntables import page_cache as PC

gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
folder = os.path.join(A.DATA_DIR, "cache", "pages")
party = lambda: gm.get(f"/campaign/{cid}/party")
ok(party().status_code == 200 and len(os.listdir(folder)) > 20, "«Отряд» открыт, собранные шаблоны записаны")


def fresh():
    """Как после перезапуска: в памяти ничего нет."""
    A.app.jinja_env.cache.clear()


for f in glob.glob(folder + "/*"):
    open(f, "r+b").truncate(os.path.getsize(f) // 2)
fresh()
ok(party().status_code == 200, "половина каждого файла пропала — страница собирается заново")
for f in glob.glob(folder + "/*"):
    open(f, "wb").write(b"\0" * 500)
fresh()
ok(party().status_code == 200, "вместо файлов нули — тоже")
shutil.rmtree(os.path.join(A.DATA_DIR, "cache"))
fresh()
ok(party().status_code == 200, "папку удалили на ходу — страница открывается")

src, keep = tempfile.mkdtemp(), tempfile.mkdtemp()


def page(text=None):
    """Новый запуск: своя среда, те же папки."""
    if text is not None:
        open(os.path.join(src, "t.html"), "w", encoding="utf-8").write(text)
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(src), bytecode_cache=PC.PageCache(keep, "%s.page"))
    return env.get_template("t.html").render(x=1)


ok(page("было {{ x }}") == "было 1" and page() == "было 1", "собранный шаблон читается после перезапуска")
ok(page("стало {{ x }}") == "стало 1" and len(os.listdir(keep)) == 1, "правка шаблона видна сразу, старый файл заменён")

# Собирая шаблон, Jinja сразу считает фильтры от постоянных значений: {{ 5|plural('день', …) }}. Такой результат лёг бы
# в файл и пережил правку самого фильтра. Значит, фильтру сайта в шаблоне нужно хоть одно непостоянное значение.
env = A.app.jinja_env
own = {k for k, f in env.filters.items() if filters.FILTERS.get(k) is not f} | {k for k, f in env.tests.items() if jtests.TESTS.get(k) is not f}
bad = []
root = os.path.join(A.BASE_DIR, "templates")
for p in glob.glob(root + "/**/*.html", recursive=True):
    for n in env.parse(open(p, encoding="utf-8").read()).find_all((nodes.Filter, nodes.Test)):
        if n.name in own:
            try:
                n.as_const(nodes.EvalContext(env, os.path.basename(p)))
                bad.append(f"{os.path.basename(p)}:{n.lineno} {n.name}")
            except nodes.Impossible:
                pass
ok(len(own) > 10 and not bad, f"результат своих фильтров в файлы не попадает {bad}")
print("ALL OK")
