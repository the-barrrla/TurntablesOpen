"""Разрушаемые предметы: сундук, верёвка, статуя — в сцене, дверь, окно, решётка — на поле (замысел —
docs/proposals/breakables/README.md).

Два хранилища, один вид. Свободные предметы — таблица breakables, ключ цели «ob:<id>». Преграды поля остаются в vtt_walls
(хиты и КД там были и раньше), остальное — в столбце tough, ключ «wl:<id>». Дальше все работают с одним словарём — thing().

Урон считает strike() из окна «Действие» и soak() с карточки преграды: невосприимчивость и сопротивление, потом порог.
Что видно не Мастеру, решают seen_by() и pub(): название, слово о прочности и ступень 0–3. Хиты, КД, порог — только при open.

Подключение: upgrade(db) в init_db после vtt.upgrade, install(app_module) после vtt.install.
"""
import json
import re

from flask import abort, flash, g, redirect, request, url_for

from turntables import breakables_data as D
from turntables import combat_rules as CR
from turntables import vtt_geom as G

SCHEMA = """
CREATE TABLE IF NOT EXISTS breakables (          -- предметы, которые можно сломать: в сцене или в бою, без места на поле
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    ac          INTEGER NOT NULL,
    hp          INTEGER NOT NULL,
    hp_max      INTEGER NOT NULL,
    data        TEXT NOT NULL DEFAULT '{}',      -- icon, mat, size, thr, dc, res, vuln, imm, build, area, seen, open, noise, weak, weakno
    created_at  TEXT
);
CREATE INDEX IF NOT EXISTS idx_breakables_campaign ON breakables(campaign_id);
"""
MAX = 60                              # предметов в кампании разом
KIND_NAME = {"door": "Дверь", "secret": "Дверь", "window": "Окно", "grate": "Решётка", "wall": "Стена", "low": "Преграда"}
KIND_MAT = {"window": "glass", "grate": "metal", "wall": "stone"}
KIND_ICON = {"door": "u-door", "secret": "u-door", "window": "u-window", "grate": "u-grate", "wall": "u-wall", "low": "u-wall"}
MAT_ICON = {"wood": "u-chest", "stone": "u-wall", "metal": "u-lock", "glass": "u-gem", "cloth": "u-net"}          # свой предмет без значка
AUTO_FAIL = ("str", "dex")            # Книга игрока, с. 185: остальные спасброски предметов не касаются
BRACE = 5                            # на столько плотник поднимает Сл выбить дверь
SIEGE = re.compile(r"Осадное чудовище|двойн\w+ урон\w*[^.]{0,40}(предмет|объект|строени|сооружени)", re.I)


def upgrade(db):
    db.executescript(SCHEMA)
    if "tough" not in {r[1] for r in db.execute("PRAGMA table_info(vtt_walls)")}:
        db.execute("ALTER TABLE vtt_walls ADD COLUMN tough TEXT")


def jload(raw):
    try:
        d = json.loads(raw or "{}")
    except (ValueError, TypeError):
        return {}
    return d if isinstance(d, dict) else {}


def num(v, lo, hi, default=None):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


def install(a):
    app, get_db = a.app, a.get_db
    K = a.vtt_K
    a.affliction_tables = tuple(a.affliction_tables) + ("breakables",)          # «Отменить» возвращает строки таблицы

    # ------------------------------------------------------------------ один вид
    def base(d, name, icon, mat, stony=False):
        """stony — каменное здесь считается постройкой, пока Мастер не решил иначе."""
        ids = lambda k: [x for x in d.get(k) or [] if x in CR.DTYPE_RU]  # noqa: E731
        mat = d["mat"] if d.get("mat") in D.MATERIALS else mat
        return {"name": d.get("name") or name, "icon": d.get("icon") or icon, "mat": mat, "build": bool(d.get("build", stony and mat == "stone")),
                "size": d.get("size") or "", "thr": d.get("thr") or 0, "dc": d.get("dc"), "res": ids("res"), "vuln": ids("vuln"), "imm": ids("imm"),
                "area": bool(d.get("area")), "open": bool(d.get("open")), "noise": bool(d.get("noise")),
                "weak": bool(d.get("weak")), "weakno": d.get("weakno") or "",          # слабое место: нашли; кто искал и не нашёл
                "brace": bool(d.get("brace")), "magic": bool(d.get("magic"))}          # укрепил плотник (Сл уже с +5); магический: любой урон вполовину

    def of_row(r):
        d = jload(r["data"])
        t = base(d, r["name"], MAT_ICON[D.MATERIALS.get(d.get("mat"), D.MATERIALS["wood"])[4]], "wood", bool((D.PRESET.get(d.get("preset")) or {}).get("build")))
        t.update(key=f"ob:{r['id']}", kind="ob", id=r["id"], cid=r["campaign_id"], name=r["name"], ac=r["ac"], hp=r["hp"], hp_max=r["hp_max"],
                 seen=bool(d.get("seen", 1)), broken=r["hp"] <= 0)
        return finish(t)

    def of_wall(w, cid):
        """Преграда поля; None — прочность не задана, ломать нечего."""
        if not w["hp_max"]:
            return None
        d = jload(w.get("tough"))
        t = base(d, KIND_NAME.get(w["kind"], "Преграда"), KIND_ICON.get(w["kind"], "u-wall"), KIND_MAT.get(w["kind"], "wood"), True)
        t.update(key=f"wl:{w['id']}", kind="wl", id=w["id"], cid=cid, mid=w["map_id"], wall=w, ac=w["ac"], hp=w["hp"] or 0, hp_max=w["hp_max"],
                 seen=bool(d.get("seen")), dc=w["dc_break"], broken=w["door"] == "broken" or (w["hp"] or 0) <= 0)
        return finish(t)

    def finish(t):
        t["stage"] = 3 if t["broken"] else D.stage(t["hp"], t["hp_max"])
        t["word"] = D.word(t["name"], t["mat"], 0 if t["broken"] else t["hp"], t["hp_max"])
        t["door"] = t["wall"]["kind"] in ("door", "secret", "window") if t["kind"] == "wl" else D.is_door(t["name"], t["icon"])
        t["braced"] = D.BRACED[D.gender(t["name"])] if t["brace"] and not t["broken"] else ""
        return t

    def noticed(wid):
        u = a.current_user()
        return bool(u) and get_db().execute(
            "SELECT 1 FROM vtt_noticed n JOIN characters ch ON ch.id = n.character_id WHERE n.kind = 'wall' AND n.obj_id = ? AND n.ok = 1 AND ch.owner_id = ?",
            (wid, u["id"])).fetchone() is not None

    def public(t, m=None):
        """Видят ли предмет все игроки: обычная дверь не в тумане, остальные преграды — только показанные Мастером."""
        if t["kind"] == "ob":
            return t["seen"]
        m = m or get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (t["mid"],)).fetchone()
        w = t["wall"]
        if not m["published"] or w["kind"] == "secret" or w["kind"] != "door" and not t["seen"]:
            return False
        return K.door_visible(dict(w, kind="door"), m)

    def seen_by(t, m=None):
        """Видит ли предмет тот, кто спрашивает: Мастер — всё, игрок — открытое всем и тайную дверь, которую заметил его герой."""
        if a.is_admin() or public(t, m):
            return True
        if t["kind"] != "wl" or t["wall"]["kind"] != "secret" or a.is_spectator():
            return False
        m = m or get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (t["mid"],)).fetchone()
        return bool(m["published"]) and noticed(t["id"])

    def pub(t):
        """Всё, что можно показать не Мастеру."""
        out = {k: t[k] for k in ("key", "name", "icon", "stage", "word", "broken")}
        if t["weak"] and not t["broken"]:
            out["weak"] = 1
        if t["braced"]:
            out["braced"] = t["braced"]
        if t["open"]:
            out["nums"] = {k: t[k] for k in ("ac", "hp", "hp_max", "thr")}
        return out

    def load(key, cid):
        """Предмет по ключу цели, если он из этой кампании и смотрящий его видит."""
        kind, _, ref = (key or "").partition(":")
        if kind not in ("ob", "wl") or not ref.isdigit():
            return None
        db = get_db()
        if kind == "ob":
            r = db.execute("SELECT * FROM breakables WHERE id = ? AND campaign_id = ?", (int(ref), cid)).fetchone()
            t = of_row(r) if r else None
        else:
            r = db.execute("SELECT w.* FROM vtt_walls w JOIN campaign_maps m ON m.id = w.map_id WHERE w.id = ? AND m.campaign_id = ?", (int(ref), cid)).fetchone()
            t = of_wall(dict(r), cid) if r else None
        return t if t and seen_by(t) else None

    def of_scene(cid):
        return [of_row(r) for r in get_db().execute("SELECT * FROM breakables WHERE campaign_id = ? ORDER BY id", (cid,))]

    def listed(cid, everybody=False):
        """Предметы сцены: Мастеру — целиком, остальным — pub(). everybody — телевизор: вход Мастера в том же браузере ничего не открывает."""
        rows = of_scene(cid)
        return rows if a.is_admin() and not everybody else [pub(t) for t in rows if t["seen"]]

    # ------------------------------------------------------------------ поле
    def token_of(cid, akey):
        return get_db().execute("SELECT t.* FROM vtt_tokens t JOIN campaign_maps m ON m.id = t.map_id WHERE m.campaign_id = ? AND t.actor = ?", (cid, akey)).fetchone()

    def wall_ft(m, tok, w):
        """Сколько футов от фишки до преграды: вплотную — 5."""
        px = m["grid_px"] or 70.0
        d = G.seg_dist(tok["x"], tok["y"], w["x1"], w["y1"], w["x2"], w["y2"]) - G.SIZES.get(tok["size"], 1) * px / 2
        return (int(max(0, d) / px + .5) + 1) * (m["grid_ft"] or 5)

    def near_walls(cid, akey, limit=12):
        """Преграды с прочностью на поле, где стоит фишка действующего, от ближних к дальним: [(футы, предмет)]."""
        tok = token_of(cid, akey)
        if tok is None:
            return []
        m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (tok["map_id"],)).fetchone()
        out = []
        for w in K.wall_rows(m["id"]):
            t = of_wall(w, cid)
            if t and not t["broken"] and seen_by(t, m):
                out.append((wall_ft(m, tok, w), t))
        return sorted(out, key=lambda x: (x[0], x[1]["id"]))[:limit]

    def targets(cid, akey, picked=""):
        """Предметы для окна «Действие» — в том же виде, что и участники (action_participants); x2 — за что удвоится удар оружием, x2s — атака заклинанием."""
        why = a.break_twice(akey, cid)

        def row(t, more=""):
            return {"key": t["key"], "name": t["name"] + more, "group": "Предметы", "x2": why(t, True, True), "x2s": why(t, False, True)}

        out = [row(t) for t in of_scene(cid) if not t["broken"] and seen_by(t)]
        out += [row(t, f", {ft} фт.") for ft, t in near_walls(cid, akey)]
        for key in picked.split(","):         # открыли с поля — дальняя преграда тоже нужна в списке
            t = load(key, cid) if key.startswith("wl:") and all(o["key"] != key for o in out) else None
            if t and not t["broken"]:
                out.append(row(t))
        return out

    pair_was = getattr(a, "vtt_pair_aim", None)

    def pair_aim(cid, akey, tkey):
        """Расстояние до преграды для окна броска; остальные пары — как раньше (turntables/vtt_tactic.py)."""
        if not tkey.startswith("wl:"):
            return pair_was(cid, akey, tkey) if pair_was else None
        t, tok = load(tkey, cid), token_of(cid, akey)
        if t is None or tok is None or tok["map_id"] != t["mid"]:
            return None
        m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (t["mid"],)).fetchone()
        reach = jload(tok["data"]).get("reach")
        return {"ft": wall_ft(m, tok, t["wall"]), "hints": [], "reach": reach if isinstance(reach, int) and 5 <= reach <= 60 else 5}

    a.vtt_pair_aim = pair_aim
    view_was = K.wall_view

    def wall_view(out, m, role):
        """Состояние поля: Мастеру к каждой преграде — её прочность, остальным — отдельный список с одним словом."""
        view_was(out, m, role)
        rows = K.wall_rows(m["id"])
        if role == "gm":
            by = {w["id"]: w for w in rows if w.get("tough")}
            for w in out["walls"]:
                if w["id"] in by:
                    w["t"] = jload(by[w["id"]]["tough"])
        out["brks"] = []
        for w in rows:
            t = of_wall(w, m["campaign_id"])
            if t is None or not (role == "gm" or (public(t, m) if role == "tv" else seen_by(t, m))):
                continue
            b = dict(pub(t), id=w["id"], s=[round(v, 2) for v in K.wall_seg(w)], mat=D.MATERIALS[t["mat"]][4])
            if role != "tv" and a.break_useful(t):          # есть дело для инструмента — рядом с «Ударить» гаечный ключ
                b["tools"] = url_for("break_tools", cid=t["cid"], key=t["key"])
            out["brks"].append(b)

    K.wall_view = wall_view

    def aoe_keys(m, geom, gd):
        """Преграды, которые область задевает и которым Мастер включил «Урон по области»."""
        shape, out = G.aoe_px(gd, geom), []
        for w in K.wall_rows(m["id"]):
            t = of_wall(w, m["campaign_id"])
            if t and t["area"] and not t["broken"] and any(
                    G.aoe_has(shape, w["x1"] + (w["x2"] - w["x1"]) * i / 8, w["y1"] + (w["y2"] - w["y1"]) * i / 8) for i in range(9)):
                out.append(t["key"])
        return out

    a.break_aoe_keys = aoe_keys

    # ------------------------------------------------------------------ участник для окна «Действие»
    def creature(key, cid):
        """Предмет в том виде, в каком окно броска ждёт существо: без состояний, меток и листа."""
        t = load(key, cid)
        if t is None:
            return None
        defs = CR.empty_defenses()
        defs["imm"]["all"] |= set(D.ALWAYS) | set(t["imm"])
        defs["res"]["all"] |= set(CR.DTYPE_RU) if t["magic"] else set(t["res"])
        defs["vuln"]["all"] |= set(t["vuln"])
        return {"key": key, "kind": t["kind"], "name": t["name"], "ac": t["ac"], "defenses": defs, "calc": None, "mon": None, "cb": None,
                "st": a.tracker.normalize({}), "row": {"hp": t["hp"], "hp_max": t["hp_max"]}, "conds": set(), "marks": [], "thing": t}

    a.break_creature = creature

    def is_thing(key):
        return str(key).startswith(("ob:", "wl:"))

    a.is_thing = is_thing

    def public_name(key, cid):
        t = load(key, cid)
        return t["name"] if t and public(t) else ""

    a.break_public_name = public_name

    # ------------------------------------------------------------------ урон
    def soaked(t, n):
        return bool(t["thr"]) and 0 < n < t["thr"]

    def lock(t, cid):
        """Занять базу на запись и перечитать: два удара с двух планшетов считаются по очереди, ни один не теряется."""
        table = "breakables" if t["kind"] == "ob" else "vtt_walls"
        get_db().execute(f"UPDATE {table} SET hp = hp WHERE id = ?", (t["id"],))
        forget(t)
        return load(t["key"], cid)

    def put(t, **kw):
        """Поменять пометки предмета (weak, weakno, noise…); пустое значение — убрать пометку."""
        table, col = ("breakables", "data") if t["kind"] == "ob" else ("vtt_walls", "tough")
        r = get_db().execute(f"SELECT {col} FROM {table} WHERE id = ?", (t["id"],)).fetchone()
        if r is None:
            return
        d = {k: v for k, v in dict(jload(r[0]), **kw).items() if k not in kw or v}
        get_db().execute(f"UPDATE {table} SET {col} = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), t["id"]))
        forget(t)

    def brace(t, on=True):
        """Укрепить дверь или окно: Сл выбить растёт на 5; Сл не задана — только пометка. on=False — укрепления больше нет. → предмет."""
        dc = max(1, t["dc"] + (BRACE if on else -BRACE)) if t["dc"] else None
        if t["kind"] == "wl":
            get_db().execute("UPDATE vtt_walls SET dc_break = ? WHERE id = ?", (dc, t["id"]))
            put(t, brace=int(on))
        else:
            put(t, brace=int(on), dc=dc)
        return finish(dict(t, brace=on, dc=dc))

    def fix(t, hp, **kw):
        """Починить до hp хитов: сломанное снова целое, дверь закрыта; у целого слабого места уже нет. → предмет после ремонта."""
        if t["broken"] and t["brace"]:          # доски разлетелись вместе с дверью
            t = brace(t, False)
        db = get_db()
        if t["kind"] == "ob":
            db.execute("UPDATE breakables SET hp = ? WHERE id = ?", (hp, t["id"]))
        else:
            db.execute("UPDATE vtt_walls SET hp = ?, door = CASE WHEN door = 'broken' THEN 'closed' ELSE door END WHERE id = ?", (hp, t["id"]))
        if hp >= t["hp_max"]:
            kw["weak"] = 0
        forget(t)
        if kw:
            put(t, **kw)
        return finish(dict(t, hp=hp, broken=hp <= 0, **{k: bool(v) for k, v in kw.items() if k in ("weak", "magic")}))

    def forget(t):
        if t["kind"] == "wl":
            (g.get("_vtt_walls") or {}).pop(t["mid"], None)

    def capture(snap, key):
        """Снимок для «Отменить»: своя строка таблицы или преграда поля вместе с номером поля."""
        kind, _, ref = key.partition(":")
        if kind == "ob":
            return snap.row("breakables", int(ref))
        mid, _, wid = ref.partition(".")
        w = get_db().execute("SELECT * FROM vtt_walls WHERE id = ?", (int(wid),)).fetchone()
        snap._add(f"brkw:{mid}.{wid}", dict(w) if w else None)

    def restore(key, row):
        """«Отменить» и «Повторить» в журнале: преграда поля встаёт как была, поле узнаёт об этом по новой ревизии."""
        mid, _, wid = key.partition(".")
        m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (int(mid),)).fetchone()
        if m is None:
            return
        K.wall_restore(m, f"w{wid}", row)
        moved(m, [int(wid)])

    def moved(m, wids):
        """Преграды изменились мимо истории поля: новая ревизия, области и зрение пересчитываются."""
        if getattr(K, "aoe_refresh", None):
            K.aoe_refresh(m)
        rev = K.write_op(m, "req", [], label="")
        get_db().execute(f"UPDATE vtt_walls SET rev = ? WHERE id IN ({','.join('?' * len(wids))})", (rev, *wids))

    def shot(snap, t):
        capture(snap, t["key"] if t["kind"] == "ob" else f"wl:{t['mid']}.{t['id']}")

    a.break_capture = lambda snap, key: capture(snap, "wl:" + key)
    a.break_restore = restore

    def wound(t, n, snap):
        """Снять n хитов. Предмет остаётся сломанным, дверь — сломанной, другая преграда исчезает → предмет после удара."""
        db = get_db()
        shot(snap, t)
        left = max(0, t["hp"] - n)
        if not left and t["weak"]:
            put(t, weak=0)
        if t["kind"] == "ob":
            db.execute("UPDATE breakables SET hp = ? WHERE id = ?", (left, t["id"]))
        elif left:
            db.execute("UPDATE vtt_walls SET hp = ? WHERE id = ?", (left, t["id"]))
        elif t["wall"]["kind"] in ("door", "secret"):
            db.execute("UPDATE vtt_walls SET hp = 0, door = 'broken', kind = 'door' WHERE id = ?", (t["id"],))
        else:
            db.execute("DELETE FROM vtt_walls WHERE id = ?", (t["id"],))
        forget(t)
        return finish(dict(t, hp=left, broken=left <= 0))

    def scene(t, was_public):
        """Короткая сцена на телевизоре — только о том, что видели все."""
        if was_public:
            a.fx_event(t["cid"], "tv-smash", name=t["name"], word=t["word"], mat=D.MATERIALS[t["mat"]][4], icon=t["icon"])

    def loud(t, gm_notes):
        """Напоминание Мастеру о шуме — один раз на предмет. Сайт никого не будит."""
        if t["noise"] or not D.MATERIALS[t["mat"]][5]:
            return
        put(t, noise=1)
        gm_notes.append(f"{t['name']}: ломают громко. Кто рядом мог услышать?")

    def left_text(t):
        return t["word"] if t["broken"] else f"осталось {t['hp']} из {t['hp_max']}"

    def split(f, atk, keys):
        """Цели-предметы — отдельно от существ: (предметы, существа)."""
        things = [k for k in dict.fromkeys(f.getlist("target") + ([atk["target"]] if atk else [])) if is_thing(k)]
        return things, [k for k in keys if not is_thing(k)]

    a.break_split = split

    def sieging(akey, cid):
        """«Осадное чудовище» из статблока: двойной урон предметам и строениям."""
        mon = (a.combat_creature(akey, cid) or {}).get("mon") or {}
        return any(SIEGE.search(" ".join(str(x) for x in (tr if isinstance(tr, (list, tuple)) else tr.values() if isinstance(tr, dict) else [tr])))
                   for tr in mon.get("traits") or [])

    a.break_siege = sieging

    def in_area(f, kind, spell_id):
        """Урон по области — фигура на поле, заклинание с областью или общий спасбросок без заклинания (дыхание дракона)."""
        if num(f.get("aoe"), 0, 10 ** 9, 0):
            return True
        if kind == "spell":
            return bool(((a.spell_numbers(spell_id) or {}).get("data") or {}).get("shape"))
        return bool(f.get("gs_on")) and kind != "attack"

    def by_spell(spell_id):
        """Атака заклинанием, даже если попадание отметили без броска на сайте."""
        return bool(spell_id and ((a.spell_numbers(spell_id) or {}).get("data") or {}).get("atk"))

    def strike(cid, keys, f, x, snap, tparts, pub_notes, gm_notes):
        """Удар из окна «Действие» по предметам. x — что уже посчитало действие: actor, kind, effect, parts, magic, atk, spell, one, miss, mode."""
        done, own_say, atk, twice = [], [], x["atk"], a.break_twice(x["actor"], cid)          # за что удар удваивается: turntables/break_tools.py
        for key in keys[:30]:
            t = load(key, cid)
            if t is None or t["broken"]:
                continue
            vis = public(t)
            say, notes = tparts if vis else own_say, gm_notes          # чего не видят все, в общий журнал не попадает
            name = t["name"]
            if atk and key == atk["target"] and not atk["hit"] or x["miss"]:
                say.append(f"{name}: промах")
                continue
            if x["effect"] != "damage":
                say.append(name if x["effect"] == "none" else f"{name}: не действует")
                continue
            if f.get("gs_on") and f.get("gs_ab") not in AUTO_FAIL:
                say.append(f"{name}: не действует")
                notes.append(f"{name}: на предметы действуют только эффекты со спасброском Силы или Ловкости.")
                continue
            wide = in_area(f, x["kind"], x["spell"])
            if wide and not t["area"] and not a.is_admin():
                say.append(f"{name}: область не задела")
                notes.append(f"{name}: «Урон по области задевает» выключено, урон не нанесён.")
                continue
            own = f.get(f"amt_{key}") not in (None, "")
            parts = x["grown"](x["parts"], x["one"][1]) if key == x["one"][0] else x["parts"]
            half = bool(f.get(f"half_{key}"))
            why = ""
            if parts and not own and f.get("hitmod") not in ("r", "v", "i", "n"):
                r = a.target_damage(cid, key, parts, x["magic"], half)
                n, why = r["total"], r["text"].partition(": ")[2] + (f" ⚠ {r['warn']}" if r["warn"] else "")
            else:
                n = num(f.get(f"amt_{key}"), 0, 9999) if own else num(f.get("amount"), 0, 9999, 0) if not parts else sum(p["n"] for p in parts)
                if own:
                    n = CR.crit_total(n, x["mode"], sum(a.crit_maxes(f)))
                n = n // 2 if half else n
                why = str(n)
                if t["magic"] and not own and not parts and f.get("hitmod") not in ("r", "v", "i", "n"):
                    n, why = n // 2, f"{n}, магический ½ = {n // 2}"
            weapon = not wide and (x["kind"] == "attack" or bool(atk) and x["kind"] != "spell")
            double = twice(t, weapon, weapon or not wide and (bool(atk) or by_spell(x["spell"]))) if n else ""
            if double:
                n *= 2
                why += f", {double} ×2 = {n}"
            t = lock(t, cid)
            if t is None or t["broken"]:
                continue
            if x["kind"] == "spell" and not re.search("предмет|объект", (a.dnd_data.SPELLS_BY_ID.get(x["spell"]) or {}).get("desc") or "предмет"):
                notes.append(f"{name}: в описании заклинания о предметах ни слова. Действует ли оно, решаете вы.")
            if not n or soaked(t, n):
                say.append(f"{name}: удар не оставил следа")
                notes.append(f"{name}: урон {why}" + (f", порог {t['thr']} не пройден" if n else ", урона нет"))
                continue
            t = wound(t, n, snap)
            loud(t, notes)
            say.append(f"{name}: {'попадание, ' if atk and key == atk['target'] else ''}{t['word']}")
            notes.append(f"{name}: урон {why}, {left_text(t)}")
            if t["broken"]:
                scene(t, vis)
            if t["kind"] == "wl":
                done.append(t)
        if own_say and not a.is_admin():          # тайная дверь, которую заметил только этот герой
            a.log_event(cid, own_say, kind="action", private_to=a.current_user()["id"])
        g.break_done = done

    a.break_strike = strike

    def after(cid, log_id):
        """Удар по преграде — ещё и шаг истории поля: стрелка «Отменить» на поле отменит эту запись журнала."""
        by = {}
        for t in g.pop("break_done", None) or []:
            by.setdefault(t["mid"], []).append(t)
        for mid, ts in by.items():
            m = get_db().execute("SELECT * FROM campaign_maps WHERE id = ?", (mid,)).fetchone()
            if getattr(K, "aoe_refresh", None):
                K.aoe_refresh(m)
            rev = K.write_op(m, "edit", [], {f"g{log_id}": "undo"}, {f"g{log_id}": "redo"}, f"{ts[0]['name']}: {ts[0].get('did') or ts[0]['word']}")
            get_db().execute(f"UPDATE vtt_walls SET rev = ? WHERE id IN ({','.join('?' * len(ts))})", (rev, *[t["id"] for t in ts]))

    a.break_after = after

    def soak(w, cid, n, dt=""):
        """Удар с карточки преграды у Мастера: (сколько прошло, почему ноль)."""
        t = of_wall(w, cid)
        if dt in CR.DTYPE_RU:
            n = a.target_damage(cid, t["key"], [{"n": n, "dt": dt, "dts": [dt], "ru": CR.DTYPE_RU[dt]}], False)["total"]
        elif t["magic"]:
            n //= 2
        if not n:
            return 0, "Этот вид урона преграде не вредит."
        if soaked(t, n):
            return 0, f"Урон {n} меньше порога {t['thr']}: следа не осталось."
        return n, ""

    def fallen(w, cid):
        """Преграду сломал сам Мастер на поле: сцена, если её видели все."""
        t = of_wall(w, cid)
        scene(finish(dict(t, hp=0, broken=True)), public(t))

    a.break_soak, a.break_fallen = soak, fallen

    # ------------------------------------------------------------------ Мастер
    def spec(f):
        """Числа из формы: готовый предмет целиком или поля. → (название, КД, хиты, data) или текст ошибки."""
        p = D.PRESET.get(f.get("preset", ""))
        if p:
            keep = {k: p[k] for k in ("icon", "mat", "size", "thr", "dc", "res", "vuln", "imm") if p[k]}
            return p["name"], p["ac"], p["hp"], dict(keep, preset=p["key"], build=p["build"])
        name = " ".join(f.get("name", "").split())[:60]
        mat = f.get("mat") if f.get("mat") in D.MATERIALS else "wood"
        size = f.get("size") if f.get("size") in D.SIZES else "medium"
        ac = num(f.get("ac"), 1, 40, D.MATERIALS[mat][1])
        hp = num(f.get("hp"), 1, 10000, D.book_hp(size, f.get("tough") != "0"))
        if not name:
            return "Впишите название предмета."
        sets = {k: [x for x in dict.fromkeys(",".join(f.getlist(k)).split(",")) if x in CR.DTYPE_RU] for k in ("res", "vuln", "imm")}
        d = {"mat": mat, "size": size, "thr": num(f.get("thr"), 0, 1000, 0), "dc": num(f.get("dc"), 1, 40), **sets}
        if f.get("icon") in {q["icon"] for q in D.PRESETS}:
            d["icon"] = f.get("icon")
        if f.get("magic"):
            d["magic"] = 1
        return name, ac, hp, dict({k: v for k, v in d.items() if v}, build=1 if f.get("build") else 0)

    def flags(f, d):
        for k in ("seen", "open", "area"):
            d[k] = 1 if f.get(k) else 0
        return d

    def keep(t, f, d):
        """Правка чисел не стирает того, что с предметом уже случилось. «Слабое место» Мастер меняет в том же окне."""
        if t and not f.get("preset"):
            weak = f.get("weak", "1" if t["weak"] else "no" if t["weakno"] else "")
            d.update({k: v for k, v in {"noise": 1 if t["noise"] else 0, "weak": 1 if weak == "1" else 0,
                                        "weakno": (t["weakno"] or 1) if weak == "no" else 0}.items() if v})
            if f.get("brace"):          # Сл в окне Мастер видит и пишет уже с +5
                d["brace"] = 1
        elif t and t["brace"] and t["kind"] == "wl":          # готовый набор на укреплённую дверь: доски на месте, Сл выбить прежняя
            d["brace"] = 1
        return flags(f, d)

    def answer(cid, text="", err=False):
        """Ответ формы: странице — JSON, без скриптов — обычный возврат на «Отряд»."""
        get_db().commit()
        if request.headers.get("X-Requested-With") == "fetch":
            return ({"ok": False, "error": text}, 409) if err else {"ok": True, "text": text}
        if text:
            flash(text, "error" if err else "ok")
        return redirect(a.safe_next(request.form.get("next")) if request.form.get("next") else url_for("party", cid=cid) + "#breakables")

    def tell(cid, t, text, exact="", snap=None, kind="scene"):
        """В журнал: общими словами — всем, если предмет виден; точное — только Мастеру."""
        undo = snap.dump() if snap else None
        if public(t) if t["kind"] == "ob" else False:
            a.log_event(cid, text, kind=kind, undo=undo)
            if exact:
                a.log_event(cid, exact, kind=kind, gm_only=True)
        else:
            a.log_event(cid, exact or text, kind=kind, gm_only=True, undo=undo)
        a.bump(cid)

    @app.route("/campaign/<int:cid>/breakable", methods=["POST"])
    @a.admin_required
    def breakable_edit(cid):
        """Мастер: поставить, поправить, ударить, починить, сломать, показать и убрать предмет."""
        a.get_campaign(cid)
        db, f, snap = get_db(), request.form, a.Snapshot()
        act = f.get("action", "")
        if act == "add":
            s = spec(f)
            if isinstance(s, str):
                return answer(cid, s, True)
            if db.execute("SELECT COUNT(*) FROM breakables WHERE campaign_id = ?", (cid,)).fetchone()[0] >= MAX:
                return answer(cid, f"Предметов уже {MAX}. Уберите лишние.", True)
            name, ac, hp, d = s
            flags(f, d)
            rid = db.execute("INSERT INTO breakables (campaign_id, name, ac, hp, hp_max, data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                             (cid, name, ac, hp, hp, json.dumps(d, ensure_ascii=False), a.now())).lastrowid
            snap._add(f"row:breakables:{rid}", None)
            tell(cid, load(f"ob:{rid}", cid), f"В сцене: {name}", f"{name}: КД {ac}, хиты {hp}" + (f", порог {d['thr']}" if d.get("thr") else ""), snap)
            return answer(cid, f"{name}: в сцене")
        if act == "sweep":
            gone = [r["id"] for r in db.execute("SELECT id FROM breakables WHERE campaign_id = ? AND hp <= 0", (cid,))]
            for rid in gone:
                snap.row("breakables", rid)
            db.execute("DELETE FROM breakables WHERE campaign_id = ? AND hp <= 0", (cid,))
            if gone:
                a.log_event(cid, f"Сломанные предметы убраны: {len(gone)}", kind="scene", gm_only=True, undo=snap.dump())
                a.bump(cid)
            return answer(cid)
        t = load(f"ob:{num(f.get('id'), 1, 10 ** 12, 0)}", cid)
        if t is None:
            return answer(cid, "Предмета уже нет.", True)
        t = lock(t, cid)
        snap.row("breakables", t["id"])
        name = t["name"]
        if act == "del":
            vis = public(t)
            db.execute("DELETE FROM breakables WHERE id = ?", (t["id"],))
            a.log_event(cid, f"{name}: больше не в сцене", kind="scene", gm_only=not vis, undo=snap.dump())
            a.bump(cid)
        elif act == "save":
            s = spec(f)
            if isinstance(s, str):
                return answer(cid, s, True)
            new, ac, hp, d = s
            left = num(f.get("left"), 0, hp, min(t["hp"], hp))
            db.execute("UPDATE breakables SET name = ?, ac = ?, hp = ?, hp_max = ?, data = ? WHERE id = ?",
                       (new, ac, left, hp, json.dumps(keep(t, f, d), ensure_ascii=False), t["id"]))
            a.log_event(cid, f"{new}: числа изменены", kind="scene", gm_only=True, undo=snap.dump())
            a.bump(cid)
        elif act in ("seen", "open", "area"):
            d = jload(db.execute("SELECT data FROM breakables WHERE id = ?", (t["id"],)).fetchone()[0])
            d[act] = 0 if t[act] else 1
            db.execute("UPDATE breakables SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), t["id"]))
            word = {"seen": ("игроки видят", "спрятано от игроков"), "open": ("числа открыты игрокам", "числа скрыты"),
                    "area": ("урон по области задевает", "урон по области не задевает")}[act][0 if d[act] else 1]
            a.log_event(cid, f"{name}: {word}", kind="scene", gm_only=True, undo=snap.dump())
            a.bump(cid)
        elif act == "weak":          # поставить метку, снять её или разрешить искать снова
            found = not (t["weak"] or t["weakno"])
            put(t, weak=1 if found else 0, weakno=0)
            say = f"{name}: слабое место найдено, урон атаки ×2" if found else f"{name}: слабого места больше нет" if t["weak"] else f"{name}: слабое место можно искать снова"
            tell(cid, t, say, snap=snap)
        elif act == "mend":
            t = fix(t, t["hp_max"])
            tell(cid, t, f"{name}: снова {t['word']}", snap=snap)
        elif act in ("hit", "smash"):
            if t["broken"]:
                return answer(cid, f"{name}: {t['word']}", True)
            n, exact = t["hp"], f"{name}: {D.word(name, t['mat'], 0, 1)} без броска"
            if act == "hit":
                n, dt = num(f.get("n"), 1, 9999, 0), f.get("dt", "")
                if not n:
                    return answer(cid, "Впишите урон.", True)
                why = str(n)
                if dt in CR.DTYPE_RU:
                    r = a.target_damage(cid, t["key"], [{"n": n, "dt": dt, "dts": [dt], "ru": CR.DTYPE_RU[dt]}], bool(f.get("magic")))
                    n, why = r["total"], r["text"].partition(": ")[2]
                elif t["magic"]:
                    n, why = n // 2, f"{n}, магический ½ = {n // 2}"
                if not n or soaked(t, n):
                    tell(cid, t, f"{name}: удар не оставил следа", f"{name}: урон {why}" + (f", порог {t['thr']} не пройден" if n else ", урона нет"), kind="combat")
                    return answer(cid, f"{name}: " + (f"урон {n} меньше порога {t['thr']}" if n else "этот вид урона не вредит"))
                exact = ""
            t, notes = wound(t, n, snap), []
            loud(t, notes)
            tell(cid, t, f"{name}: {t['word']}", exact or f"{name}: урон {why}, {left_text(t)}", snap, kind="combat")
            for line in notes:
                a.log_event(cid, line, kind="combat", gm_only=True)
            if t["broken"]:
                scene(t, public(t))
            return answer(cid, notes[0] if notes else f"{name}: {left_text(t)}")
        else:
            abort(400)
        return answer(cid)

    @app.route("/map/<int:mid>/tough", methods=["POST"])
    @a.login_required
    def breakable_wall(mid):
        """Мастер задаёт прочность преграде поля: готовый набор, свои числа, починить или снять."""
        m, c, role = K.get_field(mid)
        if role != "gm":
            abort(403)
        db, f = get_db(), request.form
        r = db.execute("SELECT * FROM vtt_walls WHERE id = ? AND map_id = ?", (num(f.get("id"), 1, 10 ** 12, 0), mid)).fetchone()
        if r is None:
            return K.fail("Преграды уже нет.", 409, "gone")
        w, act, key, t = dict(r), f.get("action", "save"), f"w{r['id']}", of_wall(dict(r), c["id"])
        if act == "off":
            if t and t["brace"]:
                brace(t, False)
            db.execute("UPDATE vtt_walls SET hp = NULL, hp_max = NULL, ac = NULL, tough = NULL WHERE id = ?", (w["id"],))
            label = "Прочность снята"
        elif act == "mend":
            if t:
                fix(t, t["hp_max"])
            label = "Починено"
        else:
            s = spec(f)
            if isinstance(s, str):
                return K.fail(s)
            name, ac, hp, d = s
            dc = d.pop("dc", None)
            d["name"] = name
            left = num(f.get("left"), 0, hp, hp)
            if w["door"] != "broken" and left < 1:
                left = 1                          # сломать — ударом или кнопкой состояния, а не правкой чисел
            db.execute("UPDATE vtt_walls SET ac = ?, hp = ?, hp_max = ?, dc_break = ?, tough = ? WHERE id = ?",
                       (ac, left, hp, dc if dc else w["dc_break"], json.dumps(keep(t, f, d), ensure_ascii=False), w["id"]))
            label = f"{name}: прочность {hp}"
        forget({"kind": "wl", "mid": mid})
        K.write_op(m, "edit", [], {key: w}, {key: dict(db.execute("SELECT * FROM vtt_walls WHERE id = ?", (w["id"],)).fetchone())}, label)
        return K.done(m, c, f.get("since", type=int))

    @app.route("/map/<int:mid>/tough/<int:wid>/strike")
    @a.login_required
    def breakable_strike(mid, wid):
        """Адрес окна «Действие» с этой преградой целью: игроку — от его фишки, Мастеру — от выделенной."""
        m, c, role = K.get_field(mid)
        t = load(f"wl:{wid}", c["id"]) if role != "tv" else None
        if t is None or t["mid"] != mid or t["broken"]:
            return K.fail("Ударить здесь не по чему.", 409, "gone")
        info = K.actors(c["id"], role)["info"]
        want, uid, keys = request.args.get("actor", ""), a.current_user()["id"], []
        for tok in get_db().execute("SELECT * FROM vtt_tokens WHERE map_id = ? ORDER BY id", (mid,)):
            k = tok["actor"]
            if k.split(":")[0] in ("pc", "npc", "en") and (k == want or not want and role != "gm" and (info.get(k) or {}).get("owner") == uid):
                keys.append(k)
        keys = [k for k in sorted(keys, key=lambda k: not k.startswith("pc:")) if a.can_act_key(k, c)]
        if not keys:
            return K.fail("Выделите фишку того, кто бьёт." if role == "gm" else "Сейчас действовать нельзя, или вашей фишки нет на поле.", 409, "actor")
        return {"ok": True, "url": url_for("action", cid=c["id"], actor=keys[0], t=t["key"], ty="attack", next=url_for("campaign_map", cid=c["id"], f=mid))}

    # ------------------------------------------------------------------ шаблоны
    def meta():
        """Списки для окна Мастера: готовые предметы, материалы, размеры, виды урона."""
        return {"presets": D.PRESETS, "mats": [(k, v[0], v[1]) for k, v in D.MATERIALS.items()], "sizes": [(k, v[0], v[1], v[2], v[4]) for k, v in D.SIZES.items()],
                "types": [(k, v) for k, v in CR.DTYPE_RU.items() if k not in D.ALWAYS]}

    def defense_text(t):
        """«½ дробящий · ×2 огонь · не берёт: холод» — строка на карточке Мастера."""
        ru = lambda ids: ", ".join(CR.DTYPE_RU[x] for x in ids)  # noqa: E731
        return " · ".join(x for x in ("½ " + ru(t["res"]) if t["res"] else "", "×2 " + ru(t["vuln"]) if t["vuln"] else "", "не вредит: " + ru(t["imm"]) if t["imm"] else "") if x)

    def raw(t):
        return {k: t[k] for k in ("id", "name", "icon", "mat", "size", "ac", "hp", "hp_max", "thr", "dc", "res", "vuln", "imm", "build", "area", "seen", "open", "weak", "weakno", "brace", "magic", "door")}

    a.break_brace = brace
    a.break_load, a.break_lock, a.break_put, a.break_fix, a.break_shot, a.break_public, a.break_scene = load, lock, put, fix, shot, public, of_scene
    app.jinja_env.globals.update(break_list=listed, break_targets=targets, break_meta=meta, break_defense=defense_text, break_raw=raw)
