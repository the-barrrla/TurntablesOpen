"""Поле, фаза 10: подготовка — «Проверить поле», группы врагов и сложность встречи.

Перед игрой Мастер открывает «⋯ → Проверить поле» и получает список: что стоит поправить (сетка не выровнена, двери
висят без стен, запертая дверь без Сложности, фишки за краем картинки, туман «по зрению» без стен, неприменённый
черновик тумана, слишком много света или стен) и что полезно знать (поле скрыто от игроков, сколько спрятанных фишек,
куда встанут герои). Проверка ничего не меняет и ничего не запрещает.

Группа врагов — сохранённый состав («Засада: гоблин × 4, варг × 1») в vtt_groups: Мастер выделяет фишки существ,
сохраняет их группой и потом ставит одним касанием на любом поле кампании (обычной постановкой фишек из бестиария).

Сложность встречи (Руководство Мастера 2014, гл. 3; Приложение А.1 ТЗ) — подсказка Мастеру: опыт врагов × множитель
по их числу против порогов отряда. Ничего не запрещает; выключается в настройках кампании («Подсказка сложности встречи»).

Подключается из turntables/vtt.py: install(a, K).
"""
import json
import math

from flask import request

from . import bestiary
from . import vtt_vision, vtt_walls

SCHEMA = """
CREATE TABLE IF NOT EXISTS vtt_groups (       -- группы врагов кампании: состав для постановки одним касанием
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    title       TEXT NOT NULL DEFAULT '',
    items       TEXT NOT NULL DEFAULT '[]',   -- [[ссылка бестиария, сколько], …]
    hidden      INTEGER NOT NULL DEFAULT 0,   -- ставить спрятанными (засада)
    created_at  TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_vtt_groups_campaign ON vtt_groups(campaign_id);
"""
MAX_GROUPS = 40
# пороги опыта на одного героя по уровню: лёгкий, средний, сложный, смертельный
THRESHOLDS = {1: (25, 50, 75, 100), 2: (50, 100, 150, 200), 3: (75, 150, 225, 400), 4: (125, 250, 375, 500), 5: (250, 500, 750, 1100),
              6: (300, 600, 900, 1400), 7: (350, 750, 1100, 1700), 8: (450, 900, 1400, 2100), 9: (550, 1100, 1600, 2400),
              10: (600, 1200, 1900, 2800), 11: (800, 1600, 2400, 3600), 12: (1000, 2000, 3000, 4500), 13: (1100, 2200, 3400, 5100),
              14: (1250, 2500, 3800, 5700), 15: (1400, 2800, 4300, 6400), 16: (1600, 3200, 4800, 7200), 17: (2000, 3900, 5900, 8800),
              18: (2100, 4200, 6300, 9500), 19: (2400, 4900, 7300, 10900), 20: (2800, 5700, 8500, 12700)}
MULTS = (.5, 1, 1.5, 2, 2.5, 3, 4, 5)
LEVELS = ("Пустяковый", "Лёгкий", "Средний", "Сложный", "Смертельный")
MEANS = ("Отряд почти ничего не потратит.", "Отряд победит и потратит немного сил.", "Будет пара опасных моментов, пригодится лечение.",
         "Слабые герои могут упасть, есть небольшой риск смерти.", "Кто-то из героев может погибнуть, отряд может проиграть.")      # Руководство Мастера, гл. 3
CR_XP = {"0": 10, "1/8": 25, "1/4": 50, "1/2": 100, "1": 200, "2": 450, "3": 700, "4": 1100, "5": 1800, "6": 2300, "7": 2900, "8": 3900,
         "9": 5000, "10": 5900, "11": 7200, "12": 8400, "13": 10000, "14": 11500, "15": 13000, "16": 15000, "17": 18000, "18": 20000,
         "19": 22000, "20": 25000, "21": 33000, "22": 41000, "23": 50000, "24": 62000, "25": 75000, "26": 90000, "27": 105000,
         "28": 120000, "29": 135000, "30": 155000}


def multiplier(enemies, heroes):
    """Множитель опыта по числу врагов; маленький отряд (меньше трёх) — ступень выше, большой (шесть и больше) — ниже."""
    i = 1 if enemies <= 1 else 2 if enemies == 2 else 3 if enemies <= 6 else 4 if enemies <= 10 else 5 if enemies <= 14 else 6
    if heroes and heroes < 3:
        i += 1
    elif heroes >= 6:
        i -= 1
    return MULTS[max(0, min(len(MULTS) - 1, i))]


def difficulty(xps, levels):
    """xps — опыт каждого врага, levels — уровни героев → расчёт сложности встречи."""
    total, mult = sum(xps), multiplier(len(xps), len(levels))
    adj = int(round(total * mult))
    th = [sum(THRESHOLDS[max(1, min(20, lv))][k] for lv in levels) for k in range(4)]
    rank = sum(1 for t in th if levels and adj >= t)
    return {"total": total, "mult": mult, "adjusted": adj, "thresholds": th, "rank": rank, "word": LEVELS[rank] if levels and xps else ""}


def scale(d, levels, unknown=()):
    """Расчёт difficulty() → данные шкалы в окнах начала боя (static/combat-setup.js): ступени с порогами, место отметки, чем посчитано.
    unknown — враги без опасности: в расчёт не вошли, Мастер видит их по именам."""
    th, rank = d["thresholds"], d["rank"]
    low = th[rank - 1] if rank else 0
    top = th[rank] if rank < 4 else 2 * th[3]                                   # у «Смертельного» верха нет: край шкалы — двойной порог
    return {"steps": [{"word": w, "from": spaced(t)} for w, t in zip(LEVELS, [0] + th)], "rank": rank, "word": d["word"],
            "mean": MEANS[rank] if d["word"] else "", "at": round(min(1, max(0, (d["adjusted"] - low) / (top - low))), 3) if top > low else 0,
            "total": spaced(d["total"]), "mult": fmt_mult(d["mult"]), "adjusted": spaced(d["adjusted"]),
            "levels": sorted(levels), "unknown": list(dict.fromkeys(unknown))}


def spaced(n):
    return f"{n:,}".replace(",", " ")


def fmt_mult(m):
    return str(m).rstrip("0").rstrip(".").replace(".", ",") if m != int(m) else str(int(m))

MAX_LIGHTS, MAX_WALLS = vtt_vision.LIGHT_BUDGET, vtt_walls.WALL_BUDGET       # сверх этого поле работает, но с предупреждением


def _dist(px, py, w):
    """Расстояние от точки до отрезка стены."""
    ax, ay, bx, by = w["x1"], w["y1"], w["x2"], w["y2"]
    dx, dy = bx - ax, by - ay
    ln = dx * dx + dy * dy
    t = 0 if not ln else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / ln))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def loose_doors(walls, cell):
    """Двери, у которых хотя бы один конец ни к чему не примыкает (ближе трети клетки нет другой преграды)."""
    doors = [w for w in walls if w["kind"] in ("door", "secret")]
    out = []
    for d in doors:
        others = [w for w in walls if w["id"] != d["id"]]
        for px, py in ((d["x1"], d["y1"]), (d["x2"], d["y2"])):
            if not any(_dist(px, py, w) <= cell / 3 for w in others):
                out.append(d["id"])
                break
    return out


def plural(n, one, few, many):
    a, b = n % 10, n % 100
    return f"{n} {one if a == 1 and b != 11 else few if 2 <= a <= 4 and not 12 <= b <= 14 else many}"


def install(a, K):
    app, get_db, jload = a.app, a.get_db, K.jload

    def check(m):
        db, mid, st = get_db(), m["id"], jload(m["settings"])
        px = m["grid_px"] or 70.0
        toks = [dict(r) for r in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ?", (mid,))]
        walls = [dict(r) for r in db.execute("SELECT * FROM vtt_walls WHERE map_id = ?", (mid,))]
        lights = db.execute("SELECT COUNT(*) FROM vtt_lights WHERE map_id = ?", (mid,)).fetchone()[0]
        zones = {jload(r["props"]).get("kind"): jload(r["geom"]) for r in db.execute("SELECT props, geom FROM vtt_shapes WHERE map_id = ? AND layer = 'zone'", (mid,))}
        fog = K.fog_mode(m)
        warn, info = [], []
        if not st.get("grid_aligned"):
            warn.append("Сетка не выровнена: фишки и расстояния могут не совпасть с клетками картинки («⋯ → Выровнять сетку»).")
        heroes = [t for t in toks if t["actor"].startswith("pc:")]
        has_start = bool((zones.get("start") or {}).get("cells"))
        if not heroes and not has_start:
            warn.append("Героев на поле нет и стартовой зоны нет: поставьте фишки героев или нарисуйте зону «Стартовая зона» («Местность»), чтобы игроки встали сами.")
        elif not heroes:
            info.append("Героев на поле пока нет, игроки встанут сами в стартовую зону.")
        off = [t for t in toks if not (0 <= t["x"] <= m["w"] and 0 <= t["y"] <= m["h"])]
        if off:
            warn.append(f"За краем картинки {plural(len(off), 'фишка', 'фишки', 'фишек')}: " + ", ".join(K.token_name(t) for t in off[:5]) + ("…" if len(off) > 5 else "") + ".")
        loose = loose_doors(walls, px)
        if loose:
            warn.append(f"{plural(len(loose), 'дверь висит', 'двери висят', 'дверей висят')} без стен рядом: в обход такой двери можно и пройти, и заглянуть.")
        locked = [w for w in walls if w["kind"] in ("door", "secret") and w["door"] == "locked" and w["dc_pick"] is None and w["dc_break"] is None]
        if locked:
            warn.append(f"У {plural(len(locked), 'запертой двери', 'запертых дверей', 'запертых дверей')} нет Сложности взлома или выбивания.")
        secret = [w for w in walls if w["kind"] == "secret" and w["dc_find"] is None]
        if secret:
            warn.append(f"У {plural(len(secret), 'тайной двери', 'тайных дверей', 'тайных дверей')} нет Сложности «заметить»: пассивным Восприятием её не найдут.")
        if fog in ("vision", "both") and not walls:
            warn.append("Туман «по зрению», а стен на поле нет: герои видят всё поле, насколько хватает света.")
        if fog == "none" and any(t["hidden"] for t in toks):
            info.append("Тумана нет: игроки видят всю картинку (спрятанные фишки им всё равно не видны).")
        drafts = db.execute("SELECT COUNT(*) FROM vtt_fog_ops WHERE map_id = ? AND draft = 1", (mid,)).fetchone()[0]
        if drafts:
            warn.append("В тумане есть черновик, который игроки ещё не видят: «Открыть игрокам» или «Отменить черновик».")
        if lights > MAX_LIGHTS:
            warn.append(f"Источников света больше {MAX_LIGHTS} ({lights}): на слабых телефонах поле может тормозить.")
        if len(walls) > MAX_WALLS:
            warn.append(f"Стен больше {MAX_WALLS} ({len(walls)}): зрение будет считаться заметно дольше.")
        if not m["published"]:
            info.append("Поле скрыто от игроков. Не забудьте «Показать игрокам», когда начнёте.")
        hidden = sum(1 for t in toks if t["hidden"])
        if hidden:
            info.append(f"Спрятано от игроков: {plural(hidden, 'фишка', 'фишки', 'фишек')}.")
        if st.get("pause"):
            info.append("Включена «Пауза движения»: фишки игроков не двигаются.")
        return {"ok": True, "warn": warn, "info": info,
                "counts": {"tokens": len(toks), "heroes": len(heroes), "walls": len(walls), "lights": lights, "fog": fog}}

    def check_full(m, c):
        d = check(m)
        if K.vtt_rules(c).get("encounter", True):
            d["encounter"] = K.encounter(m, c)            # сложность встречи со всеми врагами поля
        return d

    @app.route("/map/<int:mid>/check")
    @a.admin_required
    def vtt_check(mid):
        m, c = K.gm_field(mid)
        return check_full(m, c)

    K.field_check = check

    # ---------------- группы врагов ----------------
    def groups(cid):
        db, out = get_db(), []
        for r in db.execute("SELECT * FROM vtt_groups WHERE campaign_id = ? ORDER BY title COLLATE NOCASE, id", (cid,)):
            items = []
            for ref, n in (json.loads(r["items"]) if r["items"].startswith("[") else []):
                mon = bestiary.get(ref, db)
                if mon:                           # существо могли удалить из своего бестиария
                    items.append([ref, n, mon["name"]])
            out.append({"id": r["id"], "title": r["title"], "items": items, "n": sum(i[1] for i in items), "hidden": bool(r["hidden"]),
                        "text": ", ".join(f"{i[2]} × {i[1]}" if i[1] > 1 else i[2] for i in items) or "существ больше нет в бестиарии"})
        return out

    K.groups = groups

    # ---------------- сложность встречи ----------------
    def mon_xp(ref):
        mon = bestiary.get(ref, get_db()) if ref else None
        if not mon:
            return None
        xp = mon.get("xp")
        if xp is None:
            xp = CR_XP.get(str(mon.get("cr", "")).strip())
        try:
            return max(0, int(xp))
        except (TypeError, ValueError):
            return None

    def encounter(m, c, ids=None, fight=False):
        """Враги — фишки существ стороны «враг» (выбранные или все на поле); герои — стоящие на поле, а если их нет — живые герои кампании.
        fight — окно «Начать бой на поле»: считаются только отмеченные в нём герои и напарники."""
        db, mid = get_db(), m["id"]
        toks = [dict(r) for r in db.execute("SELECT * FROM vtt_tokens WHERE map_id = ? ORDER BY id", (mid,))]
        picked = [t for t in toks if t["id"] in ids] if ids or fight else toks
        foes, skipped, by, unknown = [], 0, {}, []
        for t in picked:
            if t["side"] != "enemy" or t["actor"].startswith(("pc:", "npc:")):
                continue
            xp = mon_xp(t["monster"])
            if xp is None:
                skipped += 1
                unknown.append(t["name"])
                continue
            foes.append(xp)
            row = by.setdefault(t["name"], {"name": t["name"], "n": 0, "xp": xp})
            row["n"] += 1
        chars = {ch["id"]: ch for ch in a.load_characters("c.campaign_id = ?", (m["campaign_id"],)) if ch["status"] == "alive"}
        here = [int(t["actor"][3:]) for t in toks if t["actor"].startswith("pc:") and int(t["actor"][3:]) in chars]
        on_field = bool(here)
        if fight:
            here = [int(t["actor"][3:]) for t in picked if t["actor"].startswith("pc:") and int(t["actor"][3:]) in chars]
        levels = [int(chars[i]["calc"].get("level") or 1) for i in (here if here or fight else chars)]
        if fight:                                                               # напарник считается за персонажа, как в окне на «Отряде»
            pals = {t["actor"] for t in picked}
            levels += [p["lv"] for r, p in a.party_pals(m["campaign_id"]) if f"npc:{r['id']}" in pals]
        d = difficulty(foes, levels)
        if fight:
            d["scale"] = scale(d, levels, unknown) if foes or unknown else None
        d.update(ok=True, enemies=list(by.values()), count=len(foes), heroes=len(levels), levels=sorted(levels), on_field=on_field, skipped=skipped)
        if not foes:
            d["text"] = "Врагов из бестиария на поле нет, считать нечего." if not ids else "Среди выбранных нет врагов из бестиария."
        elif not levels:
            d["text"] = f"Опыт врагов: {spaced(d['total'])} × {fmt_mult(d['mult'])} = {spaced(d['adjusted'])}. В кампании нет героев, сравнивать не с чем."
        else:
            nxt = d["rank"] < 4 and f"порог «{LEVELS[d['rank'] + 1].lower()}»: {spaced(d['thresholds'][d['rank']])}" or f"порог «смертельный»: {spaced(d['thresholds'][3])}"
            d["text"] = f"{d['word']}: {spaced(d['total'])} × {fmt_mult(d['mult'])} = {spaced(d['adjusted'])} опыта ({nxt})"
        return d

    @app.route("/map/<int:mid>/encounter")
    @a.admin_required
    def vtt_encounter(mid):
        m, c = K.gm_field(mid)
        if not K.vtt_rules(c).get("encounter", True):
            return {"ok": True, "off": True, "text": ""}
        try:
            ids = {int(i) for i in json.loads(request.args.get("ids") or "[]")}
        except (ValueError, TypeError):
            ids = set()
        fight = request.args.get("fight") == "1"
        return encounter(m, c, ids if fight else ids or None, fight)

    K.encounter = encounter

    @app.route("/map/<int:mid>/group", methods=["POST"])
    @a.admin_required
    def vtt_group(mid):
        m, c = K.gm_field(mid)
        db, f, cid = get_db(), request.form, m["campaign_id"]
        act = f.get("action")
        if act == "save":
            try:
                ids = [int(i) for i in json.loads(f.get("ids") or "[]")][:300]
            except (ValueError, TypeError):
                ids = []
            rows = db.execute(f"SELECT * FROM vtt_tokens WHERE map_id = ? AND id IN ({','.join('?' * len(ids))}) ORDER BY id", (mid, *ids)).fetchall() if ids else []
            count = {}
            for t in rows:
                if t["monster"] and bestiary.get(t["monster"], db):
                    count[t["monster"]] = count.get(t["monster"], 0) + 1
            if not count:
                return K.fail("Выделите хотя бы одну фишку существа из бестиария (герои и НПС в группу не входят).")
            if db.execute("SELECT COUNT(*) FROM vtt_groups WHERE campaign_id = ?", (cid,)).fetchone()[0] >= MAX_GROUPS:
                return K.fail(f"Групп слишком много (больше {MAX_GROUPS}), удалите лишние.", 409, "many")
            items = [[ref, min(20, n)] for ref, n in count.items()]
            names = [(bestiary.get(ref, db)["name"], n) for ref, n in items]
            title = " ".join((f.get("title") or "").split())[:75] or ", ".join(f"{nm} × {n}" if n > 1 else nm for nm, n in names)[:75]
            mons = [t for t in rows if t["monster"] in count]
            db.execute("INSERT INTO vtt_groups (campaign_id, title, items, hidden, created_at) VALUES (?, ?, ?, ?, ?)",
                       (cid, title, json.dumps(items, ensure_ascii=False), 1 if all(t["hidden"] for t in mons) else 0, a.now()))
        elif act == "del":
            if not db.execute("DELETE FROM vtt_groups WHERE id = ? AND campaign_id = ?", (f.get("id", type=int), cid)).rowcount:
                return K.fail("Группа не найдена. Возможно, её уже удалили.", 409, "gone")
        else:
            return K.fail("Неизвестное действие.")
        db.commit()
        return {"ok": True, "groups": groups(cid)}
