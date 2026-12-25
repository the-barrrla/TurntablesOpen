"""Предел попыток входа: неверные пароли и коды приглашения считаются, после нескольких подряд — пауза, и она растёт.

Счёт живёт в памяти процесса. Ключи: пара «логин + адрес» (подбор пароля к одному аккаунту), сам адрес (перебор по разным
логинам) и «код приглашения + адрес». Общего замка «на логин с любого адреса» нет нарочно: иначе посторонний, зная логин
Мастера, держал бы его аккаунт закрытым, просто ошибаясь раз в четверть часа.
"""
import math
import threading
import time

FREE = 5              # пятая ошибка подряд назначает первую паузу
FREE_ADDR = 20        # то же по адресу в целом: за столом с одного адреса входят несколько человек
FIRST = 30            # первая пауза, секунд; каждая следующая ошибка её удваивает
TOP = 15 * 60         # предел паузы
FORGET = 60 * 60      # час без ошибок — счёт забыт
KEEP = 4000           # записей в памяти, не больше

clock = time.monotonic        # проверки подменяют, чтобы не ждать по-настоящему
_lock = threading.Lock()
_fails = {}                   # ключ -> [ошибок подряд, когда последняя, пауза до]


def _free(key):
    return FREE_ADDR if key[0] == "addr" else FREE


def wait(keys):
    """Сколько секунд ещё ждать (0 — можно пробовать). Попытка во время паузы не проверяется и паузу не продлевает."""
    now = clock()
    with _lock:
        left = [rec[2] - now for rec in (_fails.get(k) for k in keys) if rec and rec[2] > now]
    return math.ceil(max(left)) if left else 0


def fail(keys):
    """Ещё одна ошибка по каждому ключу."""
    now = clock()
    with _lock:
        for k in keys:
            rec = _fails.get(k)
            if rec is None or now - rec[1] > FORGET:
                rec = _fails[k] = [0, now, 0]
            rec[0] += 1
            rec[1] = now
            over = rec[0] - _free(k)
            if over >= 0:
                rec[2] = now + min(TOP, FIRST * 2 ** min(over, 10))
        if len(_fails) > KEEP:
            _trim(now)


def clear(keys):
    """Вошёл верно: счёт по этим ключам с нуля."""
    with _lock:
        for k in keys:
            _fails.pop(k, None)


def _trim(now):
    """Память не растёт без конца: сначала уходит забытое, потом самое давнее. Идущие паузы остаются."""
    for k in [k for k, rec in _fails.items() if now - rec[1] > FORGET and rec[2] <= now]:
        del _fails[k]
    extra = len(_fails) - KEEP
    if extra > 0:
        for k in sorted((k for k, rec in _fails.items() if rec[2] <= now), key=lambda k: _fails[k][1])[:extra]:
            del _fails[k]
    extra = len(_fails) - KEEP
    if extra > 0:                         # одни идущие паузы (тысячи адресов сразу): уходят те, что кончатся раньше
        for k in sorted(_fails, key=lambda k: _fails[k][2])[:extra]:
            del _fails[k]


def text(seconds):
    """Отказ словами."""
    return "Слишком много неверных попыток. Попробуйте снова через " + (f"{seconds} с." if seconds < 90 else f"{-(-seconds // 60)} мин.")
