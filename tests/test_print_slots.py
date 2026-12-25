"""Печатный лист: клетки ячеек заклинаний есть у каждого круга, где есть ячейки, и у колдуна напечатаны ячейки договора (RK-08).
Раньше у героя с одним классом клетки стояли только в заголовках тех кругов, чьи заклинания записаны: чародей 5 уровня с заклинаниями
одного 1 круга оставался без клеток 2 и 3 кругов, паладин без подготовленных заклинаний — без раздела совсем, а у колдуна на листе
не было ни одной клетки: ячейки договора печатались только у мультикласса."""
import html as H
import re

from common import *
import seed

gm = client("gm", admin=True, create=False)
AB = {"str": 8, "dex": 14, "con": 14, "int": 10, "wis": 12, "cha": 16}


def paper(name, data):
    """Что напечатано: {заголовок круга: (клеток, строк заклинаний, пустых строк)}, строка ячеек в шапке [(подпись, клеток)], текст шапки."""
    chid = seed.char(name, seed.uid["pl"], dict(data, abilities_base=AB))
    r = gm.get(f"/character/{chid}/print")
    page = r.get_data(as_text=True)
    r.close()
    ok(r.status_code == 200, f"{name}: лист открылся")
    cols = re.search(r'<div class="fl-cols spells" data-sec="spells">(.*?)\n  </div>', page, re.S)
    heads = {}
    for h, body, rows in re.findall(r'<h4 class="sl-h" data-head="([^"]+)">(.*?)</h4>(.*?)(?=<h4 class="sl-h"|$)', cols[1] if cols else "", re.S):
        heads[H.unescape(h)] = (body.count('class="dot'), rows.count('class="sp"'), rows.count('class="sp sp-blank"'))
    row = [(H.unescape(a).strip(), b.count('class="dot')) for a, b in re.findall(r'<span>([^<]*круг) <span class="slots">(.*?)</span></span>', page, re.S)]
    head = " ".join(re.sub(r"<[^>]+>", " ", " ".join(re.findall(r'<div class="fl spell-head" data-sec="spells">(.*?)</div>', page, re.S))).split())
    return heads, row, H.unescape(head)


# ---------------------------------------------------------------- один класс: клетки у каждого круга с ячейками
heads, row, head = paper("Чародей одного круга", {"class": "sorcerer", "subclass": "draconic", "level": 5, "spell_ids": [
    "fire-bolt", "light", "mage-hand", "prestidigitation", "ray-of-frost", "magic-missile", "shield", "sleep", "mage-armor", "burning-hands", "chromatic-orb"]})
ok(heads.get("1 круг", (0,))[0] == 4 and heads["1 круг"][1] == 6 and heads["1 круг"][2] == 0, f"чародей 5, заклинания только 1 круга: у «1 круга» 4 клетки и шесть заклинаний — {heads}")
ok(heads.get("2 круг") == (3, 0, 1) and heads.get("3 круг") == (2, 0, 1), f"у 2 и 3 кругов заклинаний нет, а клетки есть — 3 и 2, под ними строка, куда вписать: {heads}")
ok(heads.get("Заговоры", (1,))[0] == 0 and not row, "у заговоров клеток нет, отдельной строки ячеек у одного класса нет — клетки в заголовках кругов")

heads, row, head = paper("Чародей трёх кругов", {"class": "sorcerer", "subclass": "draconic", "level": 5, "spell_ids": [
    "fire-bolt", "light", "mage-hand", "prestidigitation", "ray-of-frost", "magic-missile", "shield", "sleep", "scorching-ray", "misty-step", "fireball"]})
ok([heads[f"{n} круг"][0] for n in (1, 2, 3)] == [4, 3, 2] and all(heads[f"{n} круг"][2] == 0 for n in (1, 2, 3)) and "4 круг" not in heads,
   f"заклинания всех кругов записаны — лист прежний: клетки 4, 3, 2, пустых строк нет, лишних кругов нет: {heads}")

heads, row, head = paper("Колдун", {"class": "warlock", "subclass": "fiend", "level": 5, "spell_ids": [
    "eldritch-blast", "minor-illusion", "mage-hand", "hex", "armor-of-agathys", "hold-person", "misty-step", "fireball", "counterspell"]})
ok(row == [("Договор, 3 круг", 2)] and "Договор, 3 круг" in head, f"колдун 5: в шапке заклинаний «Договор, 3 круг» и две клетки — {row}; {head}")
ok(all(heads[k][0] == 0 and heads[k][2] == 0 for k in heads) and {"1 круг", "2 круг", "3 круг"} <= set(heads), f"в заголовках кругов у колдуна клеток нет, пустых строк тоже: {heads}")

heads, row, head = paper("Паладин без заклинаний", {"class": "paladin", "subclass": "devotion", "level": 2})
ok("Сл спасброска" in head and heads == {"1 круг": (2, 0, 1)}, f"паладин 2 ещё ничего не подготовил: раздел заклинаний есть, «1 круг» с двумя клетками и пустой строкой — {heads}; {head}")

heads, row, head = paper("Воин", {"class": "fighter", "level": 5})
ok(not heads and not row and not head, f"у воина раздела заклинаний нет: {heads} {row} {head}")

# ---------------------------------------------------------------- мультикласс — как было: общая строка ячеек, без клеток в заголовках
heads, row, head = paper("Колдун-чародей", {"class": "warlock", "class_path": ["warlock"] * 3 + ["sorcerer"] * 2, "level": 5, "subclasses": {"warlock": "fiend", "sorcerer": "draconic"},
                                         "subclass": "fiend", "spell_ids": ["eldritch-blast", "hex", "fire-bolt", "shield"]})
ok(row == [("1 круг", 3), ("Договор, 2 круг", 2)] and all(v[0] == 0 and v[2] == 0 for v in heads.values()), f"колдун 3 / чародей 2: «1 круг» три клетки и «Договор, 2 круг» две — {row}")
heads, row, head = paper("Паладин-чародей без заклинаний", {"class": "paladin", "class_path": ["paladin"] * 2 + ["sorcerer"], "level": 3, "subclasses": {"paladin": "devotion"},
                                                          "subclass": "devotion"})
ok(row and row[0][0] == "1 круг" and row[0][1] >= 3 and "Сл" in head, f"мультикласс без единого заклинания: строка ячеек всё равно напечатана — {row}; {head}")
print("ALL OK")
