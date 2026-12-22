"""Предел героев на игрока: своё число кампании (campaigns.heroes_max, 0 — без предела).

Место держат живой герой и пропавший без вести (он может вернуться в любой день), а ещё черновики и герои на
согласовании: иначе заготовок можно наделать сколько угодно. Погибший и покинувший отряд место освобождают.
Мастера предел не касается: он создаёт и возвращает героев сверх числа, сайт только предупреждает. Игроку сообщение
называет лишь его собственных героев, чужих (в том числе тайных, turntables/hero_veil.py) в нём нет.
"""
TOP = 20
HOLDS = ("alive", "missing")
SHORT = "Добавить героя пока нельзя: в кампании для него нет места. Почему — ниже."


def clean(value, default=0):
    """Число из формы: поля нет — default, пусто — без предела."""
    if value is None:
        return default
    if not str(value).strip():
        return 0
    try:
        return max(0, min(TOP, int(value)))
    except ValueError:
        return default


def heroes(n):
    return "героя" if n % 10 == 1 and n % 100 != 11 else "героев"


def names(a, cid, uid, skip=None):
    """Герои игрока, которые держат место; skip — id героя, которого не считать (его и правят)."""
    return [r["name"] for r in a.get_db().execute(
        "SELECT id, name FROM characters WHERE campaign_id = ? AND owner_id = ? AND status IN (?, ?) ORDER BY id", (cid, uid, *HOLDS))
        if r["id"] != skip]


def refusal(a, cid, skip=None):
    """Почему нынешний игрок не может завести в кампании ещё одного героя; пусто — может. Мастеру — всегда пусто."""
    limit = a.campaign_rules(cid)["heroes_max"]
    if not limit or a.is_admin():
        return ""
    have = names(a, cid, a.current_user()["id"], skip)
    if len(have) < limit:
        return ""
    return (f"В этой кампании у игрока не больше {limit} {heroes(limit)}. {'Место занято' if len(have) == 1 else 'Места заняты'}: {', '.join(have)}. "
            "Место освободится, если герой погибнет или покинет отряд; пропавший без вести его держит. Нужен ещё один — попросите Мастера.")


def full(a, campaigns):
    """{id кампании: отказ} — куда нынешний игрок не может добавить героя."""
    out = {c["id"]: refusal(a, c["id"]) for c in campaigns}
    return {cid: text for cid, text in out.items() if text}


def over(a, cid):
    """[(игрок, сколько героев, предел)] — у кого больше предела (для Мастера)."""
    limit = a.campaign_rules(cid)["heroes_max"]
    if not limit:
        return []
    return [(r["username"], r["n"], limit) for r in a.get_db().execute(
        "SELECT u.username, COUNT(*) AS n FROM characters c JOIN users u ON u.id = c.owner_id WHERE c.campaign_id = ? AND u.is_admin = 0"
        " AND c.status IN (?, ?) GROUP BY u.id HAVING n > ? ORDER BY u.username COLLATE NOCASE", (cid, *HOLDS, limit))]


def warning(a, cid, owner_id):
    """Мастер добавил или вернул героя: предупреждение, если у его игрока теперь больше предела."""
    row = a.get_db().execute("SELECT username FROM users WHERE id = ?", (owner_id,)).fetchone() if owner_id else None
    hit = next((x for x in over(a, cid) if row and x[0] == row["username"]), None)
    return f"Сверх предела кампании: {hit[0]}, героев {hit[1]} из {hit[2]}. Герой остался, решать вам." if hit else ""
