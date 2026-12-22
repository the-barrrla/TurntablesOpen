"""Допуск книг для рас и подклассов в кампании.

Мастер выключает книги целиком и любые расы и подклассы по одному. Выключенное не предлагается при новом выборе: в
конструкторе, при повышении уровня, случайному герою и в записках нулевой сессии. У героев, которые уже выбрали,
ничего не пропадает: чек пишет «не по правилам кампании», решает Мастер (turntables/rulings.py).

Хранится только выключенное (campaigns.books_off, JSON), поэтому новая книга, раса или своя запись Мастера всегда
включена. Своя раса ни к какой книге не относится: выключить её можно только саму. Книги заклинаний — отдельная
настройка (turntables/spell_rules.py).
"""
import json
import re

from turntables import class_options
from turntables import dnd_data
from turntables import homebrew

RACE_PROBLEM = "Не по правилам кампании — раса выключена Мастером"
SUB_PROBLEM = "Не по правилам кампании — подкласс выключен Мастером"

# (id, название, как книга подписана у рас, как — у подклассов); порядок — порядок в настройках
_KNOWN = (
    ("phb", "Книга игрока", None, "PHB"),
    ("dmg", "Руководство Мастера", "", "DMG"),
    ("scag", "Sword Coast Adventurer's Guide", "", "SCAG"),
    ("xge", "Xanathar's Guide to Everything", "", "XGtE"),
    ("tce", "Tasha's Cauldron of Everything", "", "TCoE"),
    ("vgm", "Volo's Guide to Monsters", "Volo's guide to monsters", ""),
    ("eepc", "Princes of the Apocalypse", "Princes of the Apocalypse (EEPC)", ""),
    ("egw", "Explorer's Guide to Wildemount", "", "EGtW"),
    ("vrgr", "Van Richten's Guide to Ravenloft", "", "VRGtR"),
    ("ftd", "Fizban's Treasury of Dragons", "", "FToD"),
    ("dsotdq", "Dragonlance: Shadow of the Dragon Queen", "", "SotDQ"),
    ("bgg", "Bigby Presents: Glory of the Giants", "", "BPGotG"),
    ("erlw", "Eberron: Rising from the Last War", "Eberron: Rising from the Last War", ""),
    ("mot", "Mythic Odysseys of Theros", "Mythic Odysseys of Theros", ""),
    ("ggr", "Guildmasters' Guide to Ravnica", "Guildmasters' guide to Ravnica", ""),
    ("scc", "Strixhaven: A Curriculum of Chaos", "Strixhaven: A Curriculum of Chaos", ""),
    ("sais", "Spelljammer: Adventures in Space", "Spelljammer: Adventures in Space", ""),
    ("wbtw", "The Wild Beyond the Witchlight", "The Wild Beyond The Witchlight", ""),
    ("ttp", "The Tortle Package", "The Tortle Package", ""),
    ("oga", "One Grung Above", "One Grung Above", ""),
)
_BY_RACE_SRC = {race: bid for bid, _, race, _ in _KNOWN if race}
_BY_SUB_SRC = {sub: bid for bid, _, _, sub in _KNOWN if sub}
_NAMES = {bid: name for bid, name, _, _ in _KNOWN}
_ORDER = {bid: i for i, (bid, _, _, _) in enumerate(_KNOWN)}
_FAN = re.compile(r"\s*\(homebrew\)", re.I)


def _slug(src):
    return "x-" + (re.sub(r"[^a-z0-9]+", "-", _FAN.sub("", src).lower()).strip("-") or "other")


def race_book(race):
    """Книга расы; "" — своя раса Мастера. У правленой справочной расы книга та же, что была."""
    if race.get("own") or homebrew.is_own(race["id"]):
        return ""
    src = (homebrew.BASE["race"].get(race["id"]) or race).get("src")
    return _BY_RACE_SRC.get(src) or _slug(src) if src else "phb"


def sub_book(sub):
    src = sub.get("src") or "PHB"
    return _BY_SUB_SRC.get(src) or _slug(src)


def sub_key(class_id, sub_id):
    return f"{class_id}/{sub_id}"


def _all_subs():
    for cls in dnd_data.CLASSES:
        for sub in cls["subclasses"]:
            yield cls, sub


def page():
    """Для настроек кампании: книги с числом рас и подклассов и сами расы и подклассы."""
    books, items = {}, []

    def book(bid, src, key):
        b = books.setdefault(bid, {"id": bid, "races": 0, "subs": 0, "fan": bid.startswith("x-"),
                                   "name": _NAMES.get(bid) or class_options.SOURCES.get(src) or _FAN.sub("", src or "") or bid})
        b[key] += 1
        return b["name"]

    for r in sorted(dnd_data.RACES, key=lambda r: r["name"]):
        bid = race_book(r)
        src = (homebrew.BASE["race"].get(r["id"]) or r).get("src")
        items.append({"kind": "race", "id": r["id"], "name": r["name"], "en": r.get("en") or "", "book": bid,
                      "book_name": book(bid, src, "races") if bid else "своя раса", "cls": "", "cls_name": ""})
    for cls, s in sorted(_all_subs(), key=lambda x: (x[0]["name"], x[1]["name"])):
        bid = sub_book(s)
        items.append({"kind": "sub", "id": sub_key(cls["id"], s["id"]), "name": s["name"], "en": "", "book": bid,
                      "book_name": book(bid, s.get("src"), "subs"), "cls": cls["id"], "cls_name": cls["name"]})
    rows = sorted(books.values(), key=lambda b: (b["fan"], _ORDER.get(b["id"], 99), b["name"]))
    return {"rb_books": [b for b in rows if not b["fan"]], "rb_fan": [b for b in rows if b["fan"]], "rb_items": items}


# ---------------------------------------------------------------- хранение
def _strings(v):
    return {x for x in v if isinstance(x, str) and x} if isinstance(v, list) else set()


def parse(text):
    """Строка из базы → {"books", "races", "subs"} — множества выключенного."""
    try:
        d = json.loads(text) if text else {}
    except (TypeError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    return {k: _strings(d.get(k)) for k in ("books", "races", "subs")}


def text_of(off):
    return json.dumps({k: sorted(off[k]) for k in ("books", "races", "subs")}, ensure_ascii=False) if any(off.values()) else ""


def from_form(form, old_text):
    """Настройки из формы. Форма говорит, что в ней было показано и что из этого включено: появившееся, пока страница
    была открыта (своя раса), остаётся как было, а не выключается молча."""
    old = parse(old_text)
    if not form.get("book_rules"):
        return text_of(old)
    out = {}
    for key, name in (("books", "rb_book"), ("races", "rb_race"), ("subs", "rb_sub")):
        shown = set(form.get(name + "_shown", "").split())
        out[key] = (old[key] - shown) | (shown - set(form.getlist(name)))
    return text_of(out)


def bans(text):
    """Для rules_of: выключенное Мастером как есть и всё, что из-за этого под запретом."""
    off = parse(text)
    races, subs = set(), set()
    if any(off.values()):
        races = {r["id"] for r in dnd_data.RACES if r["id"] in off["races"] or race_book(r) in off["books"]}
        subs = {sub_key(c["id"], s["id"]) for c, s in _all_subs()
                if sub_key(c["id"], s["id"]) in off["subs"] or sub_book(s) in off["books"]}
    return {"books_off": off["books"], "races_off": off["races"], "subs_off": off["subs"],
            "races_banned": races, "subs_banned": subs}


# ---------------------------------------------------------------- проверки
def race_off(rules, race_id):
    return bool(race_id) and race_id in rules["races_banned"]


def sub_off(rules, class_id, sub_id):
    return bool(sub_id) and sub_key(class_id, sub_id) in rules["subs_banned"]


def class_closed(rules, cls):
    """У класса в кампании не осталось ни одного подкласса: выбирать нечего, и требовать выбора нельзя."""
    return bool(cls["subclasses"]) and all(sub_off(rules, cls["id"], s["id"]) for s in cls["subclasses"])


def problems(rules, race, cls, sub):
    """[(текст, раздел редактора)] — что у героя выбрано из выключенного."""
    out = []
    if race and race_off(rules, race["id"]):
        out.append((f"{RACE_PROBLEM}: {race['name']}", "race"))
    if cls and sub and sub_off(rules, cls["id"], sub["id"]):
        out.append((f"{SUB_PROBLEM}: {sub['name']}", "class"))
    return out


def refusal(rules, data, old=None, moved=False, held=None):
    """Почему игрок не может сохранить лист: выбрано выключенное. Выбранное раньше (old) в той же кампании и вписанное
    запиской нулевой сессии (held) не мешает — об этом скажет чек. Пустая строка — можно."""
    old = {} if moved else old or {}
    race, cls, sub = data.get("race"), data.get("class"), data.get("subclass")
    if race_off(rules, race) and race != old.get("race") and race != (held or {}).get("race"):
        return f"Мастер выключил эту расу в кампании: {dnd_data.RACES_BY_ID[race]['name']}. Выберите другую."
    if sub_off(rules, cls, sub) and (cls, sub) != (old.get("class"), old.get("subclass")):
        name = next(s["name"] for s in dnd_data.CLASSES_BY_ID[cls]["subclasses"] if s["id"] == sub)
        return f"Мастер выключил этот подкласс в кампании: {name}. Выберите другой."
    return ""


def notes(rules):
    """Строка для раздела ширмы «в этой кампании»: что выключено; "" — ничего."""
    if not (rules.get("races_banned") or rules.get("subs_banned")):
        return ""
    parts, names = [], {b["id"]: b["name"] for b in sum((page()[k] for k in ("rb_books", "rb_fan")), [])}
    books = [names[b] for b in sorted(rules["books_off"], key=lambda b: _ORDER.get(b, 99)) if b in names]
    if books:
        parts.append("книги: " + ", ".join(books))
    if rules["races_off"]:
        parts.append("отдельные расы: " + ", ".join(sorted(r["name"] for r in dnd_data.RACES if r["id"] in rules["races_off"])))
    if rules["subs_off"]:
        parts.append(f"отдельные подклассы: {len(rules['subs_off'])}")
    return "Для рас и подклассов выключены " + "; ".join(parts) + "."
