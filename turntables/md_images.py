"""Картинки в тексте человека (Markdown, карточки баз вики): какой адрес годится в <img src>.

Картинку браузер читателя запрашивает сам, едва страница открылась, и со входом читателя. Игрок пишет в журнал
отряда ![](/admin/backup.zip) — и каждый раз, когда Мастер открывает журнал, сайт собирает ему полный архив.
Поэтому свой адрес картинке разрешён, только если по нему лежит файл (ENDPOINTS), а чужой сайт — любой: входа
на наш сайт запрос к нему не несёт. «Свой» — это и полный адрес с именем сайта: тем, что в адресной строке
читателя, именами, под которыми сайт уже открывали, этим компьютером и его адресом в сети.

Подключается из app.py: safe_image() для Markdown и turntables/bases.py.
"""
import ipaddress
import re
import unicodedata
from urllib.parse import unquote, urlsplit

from werkzeug.exceptions import HTTPException

from turntables import site_addr

# Свои адреса, которые отдают файл и больше ничего не делают
ENDPOINTS = frozenset(("static", "uploaded", "media_file", "portrait_file", "art_file", "book_image", "boss_pic", "faction_pic",
                       "item_pic_file", "crest_file", "handout_file", "map_file", "session_file", "torn_pic"))
ODD_RE = re.compile(r"(?i)%2f|%5c|//|(?:^|/)(?:\.|%2e){1,2}(?:/|$)")      # «..», «//», закодированная косая: браузер и сервер прочтут путь по-разному
NUM_RE = re.compile(r"0x[0-9a-f]*|[0-9]+")
HOSTS = set()                 # имена, под которыми сайт открывали те, кто вошёл (домен, адрес в сети, localhost)
HOSTS_MAX = 64


def ip4(host):
    """Имя из одних чисел браузер читает как адрес: «127.1», «0x7f.0.0.1» и «2130706433» — всё это 127.0.0.1."""
    parts = host.split(".")
    if len(parts) > 1 and parts[-1] == "":
        parts.pop()                                   # точка в конце имени не считается
    if not 1 <= len(parts) <= 4 or not all(NUM_RE.fullmatch(p) for p in parts):
        return None
    try:
        nums = [int(p[2:] or "0", 16) if p.startswith("0x") else int(p, 8) if len(p) > 1 and p[0] == "0" else int(p) for p in parts]
    except ValueError:                                # «08» — не число: такой адрес браузер не откроет
        return None
    if any(n > 255 for n in nums[:-1]) or nums[-1] >= 256 ** (5 - len(nums)):
        return None
    return str(ipaddress.ip_address(sum(n << (8 * (3 - i)) for i, n in enumerate(nums[:-1])) + nums[-1]))


def norm(host):
    """Имя сайта так, как его прочтёт браузер: «%6cocalhost», «ＬＯＣＡＬＨＯＳＴ» и «127.1» — это localhost и 127.0.0.1."""
    host = unicodedata.normalize("NFKC", unquote(host or "")).replace("\u3002", ".").strip("[]").lower()
    return ip4(host) or host


def name_of(netloc):
    """Имя без порта: «192.168.1.5:8080» → «192.168.1.5», «[::1]:5000» → «::1»."""
    try:
        return norm(urlsplit("//" + (netloc or "")).hostname)
    except ValueError:
        return ""


def seen(netloc):
    """Запоминает имя, под которым сайт открыли (request.host того, кто вошёл)."""
    name = name_of(netloc)
    if name and name not in HOSTS and len(HOSTS) < HOSTS_MAX:
        HOSTS.add(name)


def own_host(host, here=""):
    """Это наш сайт? here — request.host читателя."""
    host = norm(host)
    return bool(host) and (host == name_of(here) or host in HOSTS or site_addr.is_local(host) or host == (site_addr.lan_ip() or ""))


def own_path(url_map, path):
    """Свой адрес годится картинке, только если это файл."""
    path = path.split("#")[0].split("?")[0]
    if not path.startswith("/") or ODD_RE.search(path):
        return False
    try:
        endpoint = url_map.bind("").match(unquote(path), method="GET")[0]
    except HTTPException:                             # адреса нет, он не для GET или перенаправляет
        return False
    return endpoint in ENDPOINTS


def allowed(url_map, url, here=""):
    """Годится ли адрес картинке. url — уже таким, каким его прочтёт браузер (без пробелов и «&#106;»)."""
    raw = url.replace("\\", "/")                      # «\» в адресе сайта браузер читает как «/»
    try:
        parts = urlsplit(raw)
        host = parts.hostname
    except ValueError:
        return False
    if parts.scheme not in ("", "http", "https"):
        return False
    if parts.scheme or raw.startswith("//"):          # полный адрес: чужой сайт — да, наш — только файл
        return bool(host) and (not own_host(host, here) or own_path(url_map, parts.path or "/"))
    return own_path(url_map, parts.path)
