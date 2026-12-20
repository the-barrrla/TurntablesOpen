"""Адрес сайта для других устройств: телевизора, телефонов, QR-кодов приглашений.

Если Мастер открыл сайт на этом же компьютере (http://127.0.0.1:5000, http://localhost:5000), такой адрес на телевизоре
ведёт в сам телевизор, и там пусто. Тогда вместо него — адрес компьютера в домашней сети (Wi-Fi, кабель) с тем же портом
и схемой. Сайт, который слушает только этот компьютер (DND_HOST=127.0.0.1), адрес
не меняет: из сети по нему всё равно не зайти. Открытый по домену или по адресу в сети сайт тоже остаётся как есть.

Подключается из app.py: site_url() (и в шаблонах) — вместо request.host_url там, где адрес показывают для других устройств.
"""
import ipaddress
import os
import socket
import time
from urllib.parse import urlsplit

TTL = 60                       # секунд: адрес в сети пересчитывается раз в минуту (ноутбук мог сменить Wi-Fi)
_cache = {"at": -TTL, "ip": None}
_HOMES = (ipaddress.ip_network("192.168.0.0/16"), ipaddress.ip_network("10.0.0.0/8"), ipaddress.ip_network("172.16.0.0/12"))


def _ip(a):
    try:
        return ipaddress.ip_address((a or "").strip("[]"))
    except ValueError:
        return None


def is_local(host):
    """Адрес «этот компьютер»: localhost, 127.x, ::1 (и пустой или 0.0.0.0 — тоже не адрес для другого устройства)."""
    h = (host or "").strip("[]").lower()
    if h in ("", "localhost", "0.0.0.0", "::") or h.endswith(".localhost"):
        return True
    ip = _ip(h)
    return bool(ip and ip.is_loopback)


def listens_local_only(listen):
    """Сайт запущен только для этого компьютера (DND_HOST=127.0.0.1 / localhost / ::1)."""
    h = (listen or "").strip("[]").lower()
    ip = _ip(h)
    return h == "localhost" or bool(ip and ip.is_loopback)


def _rank(a):
    """Домашняя сеть: 192.168.x — обычный Wi-Fi, затем 10.x, затем 172.16–31 (там часто виртуальные сети); иначе None."""
    ip = _ip(a)
    if ip is None or ip.version != 4:
        return None
    return next((i for i, net in enumerate(_HOMES) if ip in net), None)


def candidates():
    """Адреса этого компьютера: сначала тот, через который идёт маршрут по умолчанию (пакеты не отправляются)."""
    out = []
    for target in ("8.8.8.8", "10.255.255.255"):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect((target, 1))
                out.append(s.getsockname()[0])
            finally:
                s.close()
        except OSError:
            pass
    try:
        out += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    return list(dict.fromkeys(out))


def lan_ip():
    """Адрес компьютера в домашней сети или None (нет сети)."""
    now = time.monotonic()
    if now - _cache["at"] < TTL:
        return _cache["ip"]
    found = [(r, i, a) for i, a in enumerate(candidates()) for r in [_rank(a)] if r is not None]
    _cache.update(at=now, ip=min(found)[2] if found else None)
    return _cache["ip"]


def share_url(host_url, listen=None):
    """Адрес сайта без «/» в конце, по которому зайдут другие устройства. host_url — request.host_url."""
    base = (host_url or "").rstrip("/")
    u = urlsplit(base)
    listen = os.environ.get("DND_HOST", "0.0.0.0") if listen is None else listen
    if not is_local(u.hostname) or listens_local_only(listen):
        return base
    ip = lan_ip()
    if not ip:
        return base
    return f"{u.scheme}://{ip}" + (f":{u.port}" if u.port else "")
