"""Шрифты оформления: семейства сайта и выбор по ролям внутри стиля.

У стиля есть готовые наборы (static/tokens.css, [data-style][data-font]) — в наборе заданы шрифты всех ролей.
Поверх набора человек может поменять шрифт отдельной роли: заголовки, текст, кнопки и подписи, цифры.
Семейства делятся на «свои» для стиля (их файл стиля уже грузит) и «другие» (подгружаются по одному, fam-<id>.css).
Выбор запоминается для каждого стиля отдельно: {"<стиль>": {"set": "<набор>", "head": "<семейство>", ...}}.
Список семейств — static/fonts/families.json, его собирает tools/build_fonts.py.
"""
import json
import os

ROLES = (("head", "Заголовки"), ("body", "Текст"), ("ui", "Кнопки и подписи"), ("num", "Цифры"))
ROLE_IDS = tuple(r for r, _ in ROLES)
# прежний режим «Раздельно» (до декабря 2026): восемь общих шрифтов → семейства
LEGACY = {"serif": "sysserif", "sans": "syssans", "ptserif": "ptserif", "golostext": "golostext", "spectral": "spectral",
          "comfortaa": "comfortaa", "montserrat": "montserrat", "rubik": "rubik"}

_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "fonts", "families.json")
with open(_path, encoding="utf-8") as _f:
    _data = json.load(_f)
KINDS = [tuple(k) for k in _data["kinds"]]
FAMILIES = _data["families"]
BY_ID = {f["id"]: f for f in FAMILIES}
BY_NAME = {f["name"]: f for f in FAMILIES}


def style_families(style_id):
    """Семейства для выбора в стиле: свои и остальные по видам — [(название группы, [семейства])]."""
    own = [f for f in FAMILIES if style_id in f["styles"]]
    groups = []
    for kind, label in KINDS:
        rest = [f for f in FAMILIES if f["kind"] == kind and style_id not in f["styles"]]
        if rest:
            groups.append((label, rest))
    return own, groups


def parse_store(raw, styles_by_id):
    """Сохранённый выбор по стилям; всё незнакомое отбрасывается."""
    try:
        data = json.loads(raw) if raw else {}
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    store = {}
    for sid, entry in data.items():
        style = styles_by_id.get(sid)
        if not style or not isinstance(entry, dict):
            continue
        clean = {}
        if entry.get("set") in {f for f, _ in style["fonts"]}:
            clean["set"] = entry["set"]
        clean.update(clean_roles(entry))
        if clean:
            store[sid] = clean
    return store


def clean_roles(roles):
    """Только известные роли и семейства; пустое значение — «как в наборе» — не хранится."""
    if not isinstance(roles, dict):
        return {}
    return {r: roles[r] for r in ROLE_IDS if isinstance(roles.get(r), str) and roles[r] in BY_ID}


def dump_store(store):
    return json.dumps(store, separators=(",", ":"), ensure_ascii=True) if store else ""


def legacy_roles(head, ui):
    """Прежнее «Раздельно»: шрифт заголовков и шрифт кнопок с подписями."""
    roles = {}
    if head in LEGACY:
        roles["head"] = LEGACY[head]
    if ui in LEGACY:
        roles["ui"] = LEGACY[ui]
    return roles


def roles_css(roles):
    """Правило, которое ставит шрифты ролей поверх набора стиля (сильнее [data-style][data-font])."""
    decl = "".join("--font-%s:%s;" % (r, BY_ID[roles[r]]["css"]) for r in ROLE_IDS if r in roles)
    return "html:root[data-style][data-font]{%s}" % decl if decl else ""


def extra_families(roles, style_id):
    """Семейства ролей, которых нет в файле шрифтов стиля: их файлы надо подключить отдельно."""
    seen = []
    for r in ROLE_IDS:
        f = BY_ID.get(roles.get(r))
        if f and f["file"] and style_id not in f["styles"] and f["id"] not in seen:
            seen.append(f["id"])
    return seen


def set_families(style):
    """Для каждого набора стиля — семейства его ролей: {набор: {роль: id семейства}} (для образцов и подписей)."""
    out = {}
    for fid, _ in style["fonts"]:
        roles = {}
        for r in ROLE_IDS:
            css = style["font_css"].get(fid, {}).get(r) or ""
            name = css.split(",")[0].strip().strip("'\"")
            if name in BY_NAME:
                roles[r] = BY_NAME[name]["id"]
        out[fid] = roles
    return out
