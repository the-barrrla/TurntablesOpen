"""Собранные шаблоны страниц хранятся между запусками сайта.

Без этого после каждого запуска первая страница собирает свои шаблоны заново: «Отряд» открывался почти секунду.
Файлы лежат в data/cache/pages, их можно удалить в любой момент. Изменённый шаблон собирается заново сам: вместе
с собранным хранится отпечаток исходника. Не вышло прочитать или записать — страница просто собирается, как раньше.
"""
import os

import jinja2
from jinja2.bccache import FileSystemBytecodeCache


class PageCache(FileSystemBytecodeCache):
    def get_source_checksum(self, source):
        return super().get_source_checksum(f"{jinja2.__version__}\n{source}")

    def load_bytecode(self, bucket):
        try:
            super().load_bytecode(bucket)
        except Exception:           # файл испорчен (например, выключили питание): соберём заново
            bucket.reset()

    def dump_bytecode(self, bucket):
        try:
            super().dump_bytecode(bucket)
        except OSError:             # нет места или прав
            pass


def install(app, data):
    folder = os.path.join(data, "cache", "pages")
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        return
    app.jinja_env.bytecode_cache = PageCache(folder, "%s.page")
