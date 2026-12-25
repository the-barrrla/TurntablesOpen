"""Свойства, которые умение дало вещи после отдыха: инфузии изобретателя, «Благословение кузницы», «Проклятый воитель»,
посвящённое оружие монаха, руны, мистическое огнестрельное оружие, хранилище заклинаний.

Лежат в данных вещи и ездят вместе с ней (инфузию можно отдать союзнику): data["daily"] = [метка, …], метка —
{"k": что это (один вид от одного героя — на одной вещи), "by": id героя, "n": название, "at": номер по порядку,
 "hit", "dmg", "ac", "sp": прибавки к попаданию, урону, КД и атаке заклинаниями, "ab": характеристика атаки вместо своей,
 "mag": вещь стала магической, "monk": оружие монаха, "fin": фехтовальное, "sil": посеребрённое, "noammo": без боеприпасов, "res": id вида урона (сопротивление), "t": что ещё,
 "att": действует, только пока на вещь настроены, "own_att" / "own_ch": настройку / заряды дала сама метка,
 "made": вещь создана умением и исчезает вместе с ним}.
Ставит и снимает окно «Что дал отдых» (turntables/rest_choices.py); считают — inventory.py и app.character_info.
"""


def tags(d):
    return [t for t in (d or {}).get("daily") or [] if isinstance(t, dict) and t.get("k")]


def active(d):
    """Метки, которые сейчас действуют: у вещи с настройкой — только пока на неё настроены."""
    return [t for t in tags(d) if not t.get("att") or d.get("attuned")]


def total(d, field):
    return sum(int(t.get(field) or 0) for t in active(d))


def rows(d, field):
    """[(название, прибавка)] — строки расчёта."""
    return [(t["n"], int(t[field])) for t in active(d) if t.get(field)]


def label(t):
    """«Улучшенная защита: +1 КД» — для строки свойств вещи."""
    hit, dmg = t.get("hit"), t.get("dmg")
    parts = [f"+{hit} к атаке и урону" if hit and hit == dmg else "", f"+{t['ac']} КД" if t.get("ac") else "",
             f"+{t['sp']} к атаке заклинаниями" if t.get("sp") else "", t.get("t") or ""]
    text = ", ".join(p for p in parts if p)
    return t["n"] + (f": {text}" if text else "")


def put(d, tag, attune=False):
    """Поставить метку (прежняя того же вида от того же героя заменяется). attune — сразу настроиться, если место есть."""
    drop(d, tag["by"], tag["k"])
    tag = dict(tag)
    charges = tag.pop("charges", None)
    if tag.get("att"):
        if not d.get("attunement"):
            d["attunement"], tag["own_att"] = True, 1
        if attune:
            d["attuned"] = True
    if charges and not d.get("charges_max"):
        d.update(charges_max=charges[0], charges=charges[0], recharge=charges[1], recharge_when="dawn")
        tag["own_ch"] = 1
    d["daily"] = tags(d) + [tag]
    return tag


def drop(d, by, k):
    """Снять метку и то, что она дала вещи (настройку, заряды). → снятая метка или None."""
    gone = next((t for t in tags(d) if t.get("by") == by and t["k"] == k), None)
    if gone is None:
        return None
    left = [t for t in tags(d) if t is not gone]
    if left:
        d["daily"] = left
    else:
        d.pop("daily", None)
    if gone.get("own_att") and not any(t.get("att") for t in left):
        d["attunement"] = d["attuned"] = False
    if gone.get("own_ch"):
        for f in ("charges_max", "charges", "recharge", "recharge_when"):
            d.pop(f, None)
    return gone
