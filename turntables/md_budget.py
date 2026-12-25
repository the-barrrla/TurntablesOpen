"""Предел времени на разбор разметки одного текста.

Библиотека Markdown на «мусорном» тексте — тысячи незакрытых ссылок, скобок, обратных кавычек, одинаковых заголовков —
работает за квадрат его длины. Предыстория героя из 30 000 таких знаков разбиралась от десяти секунд до двух минут,
и так при каждом открытии листа, у всех, кто его открывает.

Здесь у разбора одного текста есть предел — секунды процессора, а не часов на стене: под нагрузкой обычный текст в него
не упирается. Не уложился — разбор обрывается и текст показывается как есть. Тяжёлый текст запоминается: уложившийся —
готовым, не уложившийся — пометкой, и второй раз время на него не тратится. Разбор зависит только от самого текста
(тайное и ссылки вики подставляются до и после него), поэтому готовое годится любому, кто увидит тот же текст.

Оборвать разбор можно только между вызовами, поэтому проверка стоит везде, куда библиотека заходит много раз: у каждого
правила строки (handleMatch), блока (test, run) и прохода (run), и в функциях, которые сайт даёт ей сам (wrap).
Вызов, застрявший внутри одного регулярного выражения, так не оборвать: от этого защищает версия библиотеки
(requirements.txt) — в 3.11.2 и новее таких выражений нет.

Тем же путём идёт текст, на котором разбор упал. Вложенные списки и вложенное выделение библиотека разбирает
рекурсией: тысяча знаков «* * * * …» упирается в предел глубины Python. Такой текст тоже показывается как есть.
Новые версии библиотеки сотни вложенных списков разбирают, но читать такое нельзя — список уезжает за край страницы:
вложенность глубже DEEP тоже считается слишком сложной разметкой.
"""
import hashlib
import re
import sys
import threading
import time
from collections import OrderedDict

import markdown
from markupsafe import escape

LIMIT = 2.0             # секунд процессора на один текст…
PER_100K = 1.0          # …и ещё секунда на каждые 100 000 знаков: длинной статье нужно больше…
TOP = 10.0              # …но не больше этого
HEAVY = 0.25            # разбор дольше этого запоминается готовым
BIG = 2_000_000         # готовое длиннее этого не запоминается
KEEP = 64               # сколько тяжёлых текстов помнить
RETRY = 600             # через столько секунд не уложившийся текст пробуем разобрать снова
DEEP = 40               # списки и цитаты, вложенные глубже, показываются как есть: в настоящих текстах такой глубины нет
NOTE = "Текст показан как есть: разметка в нём слишком сложная."
NEED = (3, 11, 2)       # с этой версии библиотека не застревает на обратных кавычках

OLD = tuple(markdown.__version_info__[:3]) < NEED
if OLD:
    print(f" ! Библиотека Markdown {markdown.__version__} устарела: на ней разбор разметки может зависать."
          " Обновите зависимости сайта: pip install -r requirements.txt", file=sys.stderr)

_BLANK, _BLOCK = re.compile(r"\n[ \t]*\n+"), re.compile(r"(?:GMSECRETPH|SHEETPH)\d+X")      # граница абзацев; вставка сайта отдельным абзацем
_NEST = re.compile(r"<(/?)(?:ul|ol|blockquote)[ >]")
_seen, _lock = OrderedDict(), threading.Lock()      # отпечаток текста → (готовый HTML или None, выноски, когда записан)


class TooSlow(Exception):
    """Разбор текста не уложился в предел."""


def _key(text):
    return hashlib.blake2b(text.encode("utf-8", "surrogatepass"), digest_size=16).digest()


def limit_for(text):
    return min(TOP, LIMIT + len(text) / 100_000 * PER_100K)


def too_deep(html):
    """Списки и цитаты в готовом HTML вложены глубже DEEP."""
    if html.count("<ul") + html.count("<ol") + html.count("<blockquote") <= DEEP:
        return False
    depth = 0
    for m in _NEST.finditer(html):
        depth += -1 if m.group(1) else 1
        if depth > DEEP:
            return True
    return False


class Budget:
    """Предел на разбор одного текста. Часы идут, пока работает convert."""

    def __init__(self, text, limit=None):
        self.text, self.stop = text, None
        self.limit = limit_for(text) if limit is None else limit

    def check(self):
        if self.stop is not None and time.thread_time() > self.stop:
            raise TooSlow

    def wrap(self, fn):
        """Та же функция, но с проверкой предела перед каждым вызовом."""
        def inner(*a, **k):
            self.check()
            return fn(*a, **k)
        return inner

    def _guard(self, md):
        for group, names in ((md.inlinePatterns, ("handleMatch",)), (md.parser.blockprocessors, ("test", "run")),
                             (md.preprocessors, ("run",)), (md.treeprocessors, ("run",)), (md.postprocessors, ("run",))):
            for item in group:
                for name in names:
                    fn = getattr(item, name, None)
                    if callable(fn):
                        setattr(item, name, self.wrap(fn))

    def convert(self, md):
        """HTML текста или None, если разбор не уложился в предел или упал (тогда текст показывают через plain)."""
        key = _key(self.text)
        with _lock:
            hit = _seen.get(key)
            if hit and hit[0] is None and time.monotonic() - hit[2] >= RETRY:
                hit = None
            if hit:
                _seen.move_to_end(key)
        if hit:
            if hit[1]:
                md.obs_callouts = list(hit[1])
            return hit[0]
        self._guard(md)
        start = time.thread_time()
        self.stop = start + self.limit
        try:
            html = md.convert(self.text)
        except TooSlow:
            html = None
        except Exception as e:      # RecursionError от глубокой вложенности, ошибка в правиле разметки
            print(f" ! Разметка не разобрана, текст показан как есть: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
            html = None
        finally:
            self.stop = None
        if html is not None and too_deep(html):
            html = None
        if html is None or (time.thread_time() - start > HEAVY and len(html) <= BIG):
            with _lock:
                _seen[key] = (html, tuple(md.__dict__.get("obs_callouts") or ()), time.monotonic())
                _seen.move_to_end(key)
                while len(_seen) > KEEP:
                    _seen.popitem(last=False)
        return html


def plain(text):
    """Текст без разметки: как набран, по абзацам, с переносами строк и пометкой, почему он так выглядит.
    Абзац из одной вставки сайта (тайное Мастера, таблица) остаётся обычным абзацем — её подставят как всегда."""
    out = [f'<p class="muted small md-plain-note">{NOTE}</p>']
    for part in _BLANK.split(text.replace("\r\n", "\n")):
        if _BLOCK.fullmatch(part.strip()):
            out.append(f"<p>{part.strip()}</p>")
        elif part.strip():
            out.append('<p class="md-plain">' + str(escape(part.strip("\n"))).replace("\n", "<br>\n") + "</p>")
    return "\n".join(out)


def forget():
    """Забыть тяжёлые тексты (для проверок)."""
    with _lock:
        _seen.clear()
