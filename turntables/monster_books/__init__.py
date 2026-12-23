"""Существа из книг, которых нет в SRD: по файлу на книгу (<код>.json), в виде записей static/monsters.json.

Числа — по статблокам dnd.su (страница — в source_url), тексты особенностей и действий — кратко своими словами; строки
атак, спасбросков и колдовства держат общий вид бестиария: по нему их узнают окно «Действие» и поле боя.
Новая книга: файл <код>.json и строка в BOOKS. Существо, которое есть в двух книгах, живёт только в одной.

Поля сверх обычных: env — где водится (для «Случайной встречи»), book — название книги (его ставит этот модуль).
"""
import json
import os

_DIR = os.path.dirname(os.path.abspath(__file__))
# (код, название) — в этом порядке книги стоят в фильтре бестиария; у книги без файла существ пока нет
BOOKS = [
    ("mm", "Monster Manual"),
    ("dmg", "Dungeon Master's Guide"),
    ("phb", "Player's Handbook"),                   # сокол: остальные звери книги — в SRD
    ("motm", "Monsters of the Multiverse"),
    ("sais", "Spelljammer: Adventures in Space"),
    ("ftod", "Fizban's Treasury of Dragons"),
    ("ggr", "Guildmasters' Guide to Ravnica"),
    ("egtw", "Explorer's Guide to Wildemount"),
    ("bgg", "Bigby Presents: Glory of the Giants"),
    ("psa", "Planescape: Adventures in the Multiverse"),
    ("mot", "Mythic Odysseys of Theros"),
    ("ai", "Acquisitions Incorporated"),
    ("erlw", "Eberron: Rising from the Last War"),
    ("bmt", "The Book of Many Things"),
    ("vrgr", "Van Richten's Guide to Ravenloft"),
    ("vgm", "Volo's Guide to Monsters"),
    ("mtf", "Mordenkainen's Tome of Foes"),
    ("tce", "Tasha's Cauldron of Everything"),
    ("xge", "Xanathar's Guide to Everything"),
]
PARTS = ("traits", "actions", "bonus", "reactions", "legendary")
CORE = "Monster Manual"                    # книга существ SRD (static/monsters.json)
# короткие подписи в списке; у книг приключений (существа из описаний заклинаний) — сокращения dnd.su
SHORT = {
    "Monster Manual": "MM", "Dungeon Master's Guide": "DMG", "Player's Handbook": "PHB", "Monsters of the Multiverse": "MotM",
    "Spelljammer: Adventures in Space": "SAiS", "Fizban's Treasury of Dragons": "FToD", "Guildmasters' Guide to Ravnica": "GGR",
    "Explorer's Guide to Wildemount": "EGtW", "Bigby Presents: Glory of the Giants": "BGG",
    "Planescape: Adventures in the Multiverse": "PSA", "Mythic Odysseys of Theros": "MOT", "Acquisitions Incorporated": "AI",
    "Eberron: Rising from the Last War": "ERLW", "The Book of Many Things": "BMT", "Van Richten's Guide to Ravenloft": "VRGR",
    "Volo's Guide to Monsters": "VGM", "Mordenkainen's Tome of Foes": "MTF", "Tasha's Cauldron of Everything": "TCE",
    "Xanathar's Guide to Everything": "XGE", "Tomb of Annihilation": "ToA", "Icewind Dale: Rime of the Frostmaiden": "IDRotF",
    "Baldur's Gate: Descent into Avernus": "BGDiA", "Storm King's Thunder": "SKT",
}


def _load(code, book):
    path = os.path.join(_DIR, code + ".json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        out = json.load(f)
    for m in out:
        m["book"] = book
        for part in PARTS:                 # в файле текст записан один раз, шаблоны и разбор ждут пару d и l
            for a in m[part]:
                a["l"] = a["d"]
    return out


MONSTERS = [m for code, book in BOOKS for m in _load(code, book)]
