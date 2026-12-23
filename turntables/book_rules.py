"""Допуск книг для рас, подклассов, предысторий и черт в кампании.

Мастер выключает книги целиком и любые расы, подклассы, предыстории и черты по одному. Выключенное не предлагается при новом выборе: в
конструкторе, при повышении уровня, случайному герою и в записках нулевой сессии. У героев, которые уже выбрали,
ничего не пропадает: чек пишет «не по правилам кампании», решает Мастер (turntables/rulings.py).

Хранится только выключенное (campaigns.books_off, JSON), поэтому новая книга, раса или своя запись Мастера всегда
включена. Своя раса или предыстория ни к какой книге не относится: выключить её можно только саму. Книги заклинаний — отдельная
настройка (turntables/spell_rules.py).

Подраса из другой книги, чем сама раса (морской эльф из Mordenkainen), — отдельная строка с ключом «раса/подраса» среди рас.
Раса под запретом, когда запрещены все её подрасы. Раса, напечатанная в нескольких книгах (also), доступна, пока включена
хотя бы одна из них. Черту, которую даёт предыстория героя, запрет черт не трогает: её выключают вместе с предысторией.
"""
import json
import re

from turntables import class_options
from turntables import dnd_data
from turntables import homebrew
from turntables import multiclass

RACE_PROBLEM = "Не по правилам кампании — раса выключена Мастером"
SUB_PROBLEM = "Не по правилам кампании — подкласс выключен Мастером"
BG_PROBLEM = "Не по правилам кампании — предыстория выключена Мастером"
FEAT_PROBLEM = "Не по правилам кампании — черта выключена Мастером"

# (id, название, как книга подписана у рас, как — у подклассов); порядок — порядок в настройках
_KNOWN = (
    ("phb", "Книга игрока", None, "PHB"),
    ("dmg", "Руководство Мастера", "", "DMG"),
    ("scag", "Sword Coast Adventurer's Guide", "Sword Coast Adventurer's Guide", "SCAG"),
    ("xge", "Xanathar's Guide to Everything", "", "XGtE"),
    ("tce", "Tasha's Cauldron of Everything", "Tasha's Cauldron of Everything", "TCoE"),
    ("vgm", "Volo's Guide to Monsters", "Volo's guide to monsters", ""),
    ("mtf", "Mordenkainen's Tome of Foes", "Mordenkainen's Tome of Foes", ""),
    ("mpmm", "Monsters of the Multiverse", "Mordenkainen Presents: Monsters of the Multiverse", ""),
    ("eepc", "Princes of the Apocalypse", "Princes of the Apocalypse (EEPC)", ""),
    ("egw", "Explorer's Guide to Wildemount", "Explorer's Guide to Wildemount", "EGtW"),
    ("vrgr", "Van Richten's Guide to Ravenloft", "Van Richten's Guide to Ravenloft", "VRGtR"),
    ("ftd", "Fizban's Treasury of Dragons", "Fizban's Treasury of Dragons", "FToD"),
    ("dsotdq", "Dragonlance: Shadow of the Dragon Queen", "", "SotDQ"),
    ("bgg", "Bigby Presents: Glory of the Giants", "", "BPGotG"),
    ("bmt", "The Book of Many Things", "", ""),
    ("sato", "Planescape: Adventures in the Multiverse", "", ""),
    ("erlw", "Eberron: Rising from the Last War", "Eberron: Rising from the Last War", ""),
    ("mot", "Mythic Odysseys of Theros", "Mythic Odysseys of Theros", ""),
    ("ggr", "Guildmasters' Guide to Ravnica", "Guildmasters' guide to Ravnica", ""),
    ("scc", "Strixhaven: A Curriculum of Chaos", "Strixhaven: A Curriculum of Chaos", ""),
    ("sais", "Spelljammer: Adventures in Space", "Spelljammer: Adventures in Space", ""),
    ("wbtw", "The Wild Beyond the Witchlight", "The Wild Beyond The Witchlight", ""),
    ("ttp", "The Tortle Package", "The Tortle Package", ""),
    ("oga", "One Grung Above", "One Grung Above", ""),
    ("ai", "Acquisitions Incorporated", "Acquisitions Incorporated", ""),
)
_BY_RACE_SRC = {race: bid for bid, _, race, _ in _KNOWN if race}
_BY_SUB_SRC = {sub: bid for bid, _, _, sub in _KNOWN if sub}
# коды книг у предысторий и черт (turntables/backgrounds_data.py, feats_data.py) — те же, что у подклассов, и книги, где подклассов на сайте нет
_BY_BG_SRC = {**_BY_SUB_SRC, "AI": "ai", "AAG": "sais", "BMT": "bmt", "ERLW": "erlw", "GGtR": "ggr", "MOoT": "mot", "SatO": "sato"}
_NAMES = {bid: name for bid, name, _, _ in _KNOWN}
_ORDER = {bid: i for i, (bid, _, _, _) in enumerate(_KNOWN)}
_FAN = re.compile(r"\s*\(homebrew\)", re.I)


def _slug(src):
    return "x-" + (re.sub(r"[^a-z0-9]+", "-", _FAN.sub("", src).lower()).strip("-") or "other")


def _race_src(src):
    return (_BY_RACE_SRC.get(src) or _slug(src)) if src else "phb"


def race_books(race):
    """Книги, где напечатана раса, главная — первой; [] — своя раса Мастера. У правленой справочной расы — те же, что были."""
    if race.get("own") or homebrew.is_own(race["id"]):
        return []
    base = homebrew.BASE["race"].get(race["id"]) or race
    return [_race_src(src) for src in [base.get("src"), *(base.get("also") or [])]]


def race_book(race):
    """Книга расы; "" — своя раса Мастера."""
    return next(iter(race_books(race)), "")


def subrace_key(race_id, sub_id):
    return f"{race_id}/{sub_id}"


def _guest_subs(race):
    """Подрасы из других книг, чем сама раса: [(подраса, книга)]."""
    if race.get("own") or homebrew.is_own(race["id"]):
        return []
    return [(s, _race_src(s["src"])) for s in race.get("subraces") or [] if s.get("src") and _race_src(s["src"]) != race_book(race)]


def sub_book(sub):
    src = sub.get("src") or "PHB"
    return _BY_SUB_SRC.get(src) or _slug(src)


def sub_key(class_id, sub_id):
    return f"{class_id}/{sub_id}"


def bg_book(bg):
    """Книга предыстории; "" — своя предыстория Мастера."""
    if bg.get("own") or homebrew.is_own(bg["id"]):
        return ""
    src = bg.get("src") or "PHB"
    return _BY_BG_SRC.get(src) or _slug(src)


def feat_book(feat):
    """Книга черты; "" — своя черта Мастера."""
    return bg_book(feat)


def _all_subs():
    for cls in dnd_data.CLASSES:
        for sub in cls["subclasses"]:
            yield cls, sub


def page():
    """Для настроек кампании: книги с числом рас, подклассов, предысторий и черт и они сами."""
    books, items = {}, []

    def book(bid, src, key):
        b = books.setdefault(bid, {"id": bid, "races": 0, "subs": 0, "bgs": 0, "feats": 0, "fan": bid.startswith("x-"),
                                   "name": _NAMES.get(bid) or class_options.SOURCES.get(src) or _FAN.sub("", src or "") or bid})
        b[key] += 1
        return b["name"]

    for r in sorted(dnd_data.RACES, key=lambda r: r["name"]):
        base = homebrew.BASE["race"].get(r["id"]) or r
        named = [book(b, src, "races") for b, src in zip(race_books(r), [base.get("src"), *(base.get("also") or [])])]
        items.append({"kind": "race", "id": r["id"], "name": r["name"], "en": r.get("en") or "", "book": " ".join(race_books(r)),
                      "book_name": ", ".join(named) or "своя раса", "cls": "", "cls_name": ""})
        for s, bid in _guest_subs(r):
            items.append({"kind": "race", "id": subrace_key(r["id"], s["id"]), "name": f"{r['name']}: {s['name'][0].lower() + s['name'][1:]}", "en": "",
                          "book": bid, "book_name": book(bid, s["src"], "races"), "cls": "", "cls_name": ""})
    for cls, s in sorted(_all_subs(), key=lambda x: (x[0]["name"], x[1]["name"])):
        bid = sub_book(s)
        items.append({"kind": "sub", "id": sub_key(cls["id"], s["id"]), "name": s["name"], "en": "", "book": bid,
                      "book_name": book(bid, s.get("src"), "subs"), "cls": cls["id"], "cls_name": cls["name"]})
    for b in sorted(dnd_data.BACKGROUNDS, key=lambda b: b["name"]):
        bid = bg_book(b)
        items.append({"kind": "bg", "id": b["id"], "name": b["name"], "en": b.get("en") or "", "book": bid,
                      "book_name": book(bid, b.get("src"), "bgs") if bid else "своя", "cls": "", "cls_name": ""})
    for f in sorted(dnd_data.FEATS, key=lambda f: f["name"]):
        bid = feat_book(f)
        items.append({"kind": "feat", "id": f["id"], "name": f["name"], "en": f.get("en") or "", "book": bid,
                      "book_name": book(bid, f.get("src"), "feats") if bid else "своя", "cls": "", "cls_name": ""})
    rows = sorted(books.values(), key=lambda b: (b["fan"], _ORDER.get(b["id"], 99), b["name"]))
    return {"rb_books": [b for b in rows if not b["fan"]], "rb_fan": [b for b in rows if b["fan"]], "rb_items": items}


# ---------------------------------------------------------------- хранение
KEYS = ("books", "races", "subs", "bgs", "feats")
VERSION = 2         # в настройке есть варианты расы (of) и подрасы из других книг


def _strings(v):
    return {x for x in v if isinstance(x, str) and x} if isinstance(v, list) else set()


def parse(text):
    """Строка из базы → {"books", "races", "subs", "bgs", "feats"} — множества выключенного."""
    try:
        d = json.loads(text) if text else {}
    except (TypeError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    out = {k: _strings(d.get(k)) for k in KEYS}
    if d.get("v") != VERSION:       # настройка сохранена до появления вариантов расы: выключенная раса выключает и их
        out["races"] |= {r["id"] for r in dnd_data.RACES if r.get("of") in out["races"]}
    return out


def text_of(off):
    return json.dumps({**{k: sorted(off.get(k) or ()) for k in KEYS}, "v": VERSION}, ensure_ascii=False) if any(off.values()) else ""


def from_form(form, old_text):
    """Настройки из формы. Форма говорит, что в ней было показано и что из этого включено: появившееся, пока страница
    была открыта (своя раса), остаётся как было, а не выключается молча."""
    old = parse(old_text)
    if not form.get("book_rules"):
        return text_of(old)
    out = {}
    for key, name in (("books", "rb_book"), ("races", "rb_race"), ("subs", "rb_sub"), ("bgs", "rb_bg"), ("feats", "rb_feat")):
        shown = set(form.get(name + "_shown", "").split())
        out[key] = (old[key] - shown) | (shown - set(form.getlist(name)))
    return text_of(out)


def bans(text):
    """Для rules_of: выключенное Мастером как есть и всё, что из-за этого под запретом."""
    off = parse(text)
    races, subs, bgs, feats = set(), set(), set(), set()
    if any(off.values()):
        races = set()
        for r in dnd_data.RACES:
            books, guests = race_books(r), dict((s["id"], b) for s, b in _guest_subs(r))
            closed = bool(books) and all(b in off["books"] for b in books)
            keys = {subrace_key(r["id"], s["id"]) for s in r.get("subraces") or []
                    if (guests[s["id"]] in off["books"] or subrace_key(r["id"], s["id"]) in off["races"] if s["id"] in guests else closed)}
            if r["id"] in off["races"] or (len(keys) == len(r["subraces"]) if r.get("subraces") else closed):
                races.add(r["id"])
            else:
                races |= keys
        subs = {sub_key(c["id"], s["id"]) for c, s in _all_subs()
                if sub_key(c["id"], s["id"]) in off["subs"] or sub_book(s) in off["books"]}
        bgs = {b["id"] for b in dnd_data.BACKGROUNDS if b["id"] in off["bgs"] or bg_book(b) in off["books"]}
        feats = {f["id"] for f in dnd_data.FEATS if f["id"] in off["feats"] or feat_book(f) in off["books"]}
    return {"books_off": off["books"], "races_off": off["races"], "subs_off": off["subs"], "bgs_off": off["bgs"], "feats_one_off": off["feats"],
            "races_banned": races, "subs_banned": subs, "bgs_banned": bgs, "feats_banned": feats}


# ---------------------------------------------------------------- проверки
def race_off(rules, race_id, sub_id=""):
    """Раса под запретом; с подрасой — и когда запрещена только подраса."""
    return bool(race_id) and (race_id in rules["races_banned"] or bool(sub_id) and subrace_key(race_id, sub_id) in rules["races_banned"])


def _race_name(race_id, sub_id=""):
    race = dnd_data.RACES_BY_ID[race_id]
    return next((s["name"] for s in race.get("subraces") or [] if s["id"] == sub_id), "") or race["name"]


def sub_off(rules, class_id, sub_id):
    return bool(sub_id) and sub_key(class_id, sub_id) in rules["subs_banned"]


def bg_off(rules, bg_id):
    return bool(bg_id) and bg_id in rules["bgs_banned"]


def feats_closed(rules, data):
    """Выключенные черты героя; ту, что дала его предыстория, запрет не касается."""
    given = (dnd_data.BACKGROUNDS_BY_ID.get(data.get("background")) or {}).get("feats") or ()
    return [f for f in dict.fromkeys(data.get("feats") or []) if f in rules["feats_banned"] and f in dnd_data.FEATS_BY_ID and f not in given]


def class_closed(rules, cls):
    """У класса в кампании не осталось ни одного подкласса: выбирать нечего, и требовать выбора нельзя."""
    return bool(cls["subclasses"]) and all(sub_off(rules, cls["id"], s["id"]) for s in cls["subclasses"])


def problems(rules, race, cls, sub, subrace=None, bg=None, data=None):
    """[(текст, раздел редактора)] — что у героя выбрано из выключенного."""
    out = []
    if race and race_off(rules, race["id"]):
        out.append((f"{RACE_PROBLEM}: {race['name']}", "race"))
    elif race and subrace and race_off(rules, race["id"], subrace["id"]):
        out.append((f"{RACE_PROBLEM}: {subrace['name']}", "race"))
    if cls and sub and sub_off(rules, cls["id"], sub["id"]):
        out.append((f"{SUB_PROBLEM}: {sub['name']}", "class"))
    if bg and bg_off(rules, bg["id"]):
        out.append((f"{BG_PROBLEM}: {bg['name']}", "background"))
    return out + [(f"{FEAT_PROBLEM}: {dnd_data.FEATS_BY_ID[f]['name']}", "feats") for f in feats_closed(rules, data or {})]


def refusal(rules, data, old=None, moved=False, held=None):
    """Почему игрок не может сохранить лист: выбрано выключенное. Выбранное раньше (old) в той же кампании и вписанное
    запиской нулевой сессии (held) не мешает — об этом скажет чек. Пустая строка — можно."""
    old = {} if moved else old or {}
    race = data.get("race")
    folk = data.get("subrace") or ""
    if race_off(rules, race) and race != old.get("race") and race != (held or {}).get("race"):
        return f"Мастер выключил эту расу в кампании: {_race_name(race)}. Выберите другую."
    if race_off(rules, race, folk) and not race_off(rules, race) and all((race, folk) != (x.get("race"), x.get("subrace")) for x in (old, held or {})):
        return f"Мастер выключил эту подрасу в кампании: {_race_name(race, folk)}. Выберите другую."
    had = {(c["id"], c["sub"]) for c in multiclass.classes(old)} | {(old.get("class"), old.get("subclass"))}
    for c in multiclass.classes(data):
        if sub_off(rules, c["id"], c["sub"]) and (c["id"], c["sub"]) not in had:
            name = next(s["name"] for s in dnd_data.CLASSES_BY_ID[c["id"]]["subclasses"] if s["id"] == c["sub"])
            return f"Мастер выключил этот подкласс в кампании: {name}. Выберите другой."
    bg = data.get("background")
    if bg_off(rules, bg) and bg != old.get("background"):
        return f"Мастер выключил эту предысторию в кампании: {dnd_data.BACKGROUNDS_BY_ID[bg]['name']}. Выберите другую."
    new = [f for f in feats_closed(rules, data) if f not in (old.get("feats") or ())]
    if new:
        return f"Мастер выключил эту черту в кампании: {dnd_data.FEATS_BY_ID[new[0]]['name']}. Выберите другую."
    return ""


def notes(rules):
    """Строка для раздела ширмы «в этой кампании»: что выключено; "" — ничего."""
    if not (rules.get("races_banned") or rules.get("subs_banned") or rules.get("bgs_banned") or rules.get("feats_banned")):
        return ""
    parts, names = [], {b["id"]: b["name"] for b in sum((page()[k] for k in ("rb_books", "rb_fan")), [])}
    books = [names[b] for b in sorted(rules["books_off"], key=lambda b: _ORDER.get(b, 99)) if b in names]
    if books:
        parts.append("книги: " + ", ".join(books))
    if rules["races_off"]:
        parts.append("отдельные расы: " + ", ".join(sorted(it["name"] for it in page()["rb_items"] if it["kind"] == "race" and it["id"] in rules["races_off"])))
    if rules["subs_off"]:
        parts.append(f"отдельные подклассы: {len(rules['subs_off'])}")
    if rules["bgs_off"]:
        parts.append("отдельные предыстории: " + ", ".join(sorted(it["name"] for it in page()["rb_items"] if it["kind"] == "bg" and it["id"] in rules["bgs_off"])))
    if rules["feats_one_off"]:
        parts.append("отдельные черты: " + ", ".join(sorted(it["name"] for it in page()["rb_items"] if it["kind"] == "feat" and it["id"] in rules["feats_one_off"])))
    return "Для рас, подклассов, предысторий и черт выключены " + "; ".join(parts) + "."
