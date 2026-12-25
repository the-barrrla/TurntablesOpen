"""Состояние, которое держит чужая концентрация: «Удержание личности», «Жуткий смех Таши», «Корона безумия».

Окно «Действие» с начатой концентрацией кладёт на цель состояние со ссылкой
    conc = {"src": «pc:2» — кто концентрируется, "spell": название, "id": метка этой концентрации, "last": 1 — см. ниже}.
Концентрация кончилась или сменилась — кончилось и заклинание (Книга игрока, с. 203), и состояния с такой ссылкой снимаются у всех.
Ловится это при записи состояния заклинателя, поэтому разом закрыты все пути: провал проверки, 0 хитов, недееспособность, новое заклинание
с концентрацией, «Снять концентрацию», вышедший срок, долгий отдых. Снятое попадает в снимок того же действия: «Отменить» возвращает
и концентрацию, и состояние.

Обратная сторона — last: цель выдержала повторный спасбросок, и заклинание больше никого не держит — концентрация кончается сама. Только
у заклинаний, про которые это известно точно: таблица чисел знает повторный спасбросок, а само заклинание не оставляет ничего, что живёт дальше.
"""
import json
from contextlib import contextmanager

from flask import g, has_request_context

from turntables import dnd_data as D
from turntables import spell_numbers as SN

# цель освободилась, а заклинание живёт дальше: сфера, стена и призванная звезда остаются, взгляд переводят на другого, облик держится,
# окаменению нужны три успеха
HOLDS_ON = frozenset("eyebite flesh-to-stone wall-of-light watery-sphere quintessence summon-star".split())
_a = None


def same(x, y):
    """Та же ли это концентрация: название, а если метка есть у обеих — то и она (то же заклинание, наложенное заново, — уже другое)."""
    return (bool(x and y) and str(x.get("spell") or "").lower() == str(y.get("spell") or "").lower()
            and (not x.get("id") or not y.get("id") or x["id"] == y["id"]))


def ends_with_target(sid):
    """Кончается ли заклинание, когда освободилась его последняя цель. Своё заклинание судим по тому, с какого оно списано."""
    sp = D.SPELLS_BY_ID.get(sid) or {}
    sid = (sp.get("base") if sp.get("own") else sid) or ""
    n = SN.AUTO.get(sid) or {}
    return bool(n.get("cond") and n.get("again")) and sid not in HOLDS_ON and not (D.SPELLS_BY_ID.get(sid) or {}).get("own")


def link(key, st, sid=""):
    """Ссылка для состояния, которое кладёт заклинание с только что начатой концентрацией: key — кто его наложил, st — его состояние."""
    c = st.get("conc")
    if not c:
        return None
    out = {"src": key, "spell": c["spell"]}
    if c.get("id"):
        out["id"] = c["id"]
    if ends_with_target(sid):
        out["last"] = 1
    return out


def _hit(c, gone):
    ln = c.get("conc") if isinstance(c, dict) else None
    return isinstance(ln, dict) and ln.get("src") == gone["src"] and same(ln, gone)


def _load(raw):
    try:
        data = json.loads(raw or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _conds(data):
    return data["conditions"] if isinstance(data.get("conditions"), list) else []


def _stored(key):
    """Записанное состояние существа как есть, его имя и кампания; None — такого нет."""
    kind, _, ref = str(key).partition(":")
    if kind not in ("pc", "npc", "en") or not ref.isdigit():
        return None
    db = _a.get_db()
    if kind == "pc":
        return db.execute("SELECT s.data AS data, ch.name AS name, ch.campaign_id AS cid FROM characters ch"
                          " LEFT JOIN character_state s ON s.character_id = ch.id WHERE ch.id = ?", (int(ref),)).fetchone()
    if kind == "npc":
        return db.execute("SELECT s.data AS data, n.name AS name, n.campaign_id AS cid FROM npcs n"
                          " LEFT JOIN npc_state s ON s.npc_id = n.id WHERE n.id = ?", (int(ref),)).fetchone()
    return db.execute("SELECT c.state AS data, c.name AS name, b.campaign_id AS cid FROM combatants c JOIN combats b ON b.id = c.combat_id"
                      " WHERE c.id = ?", (int(ref),)).fetchone()


def _holders(cid, src):
    """Все в кампании, у кого записано что-то со ссылкой на src: (вид, строка с id, data, name)."""
    db, like = _a.get_db(), f'%"src": "{src}"%'
    out = [("pc", r) for r in db.execute(
        "SELECT s.character_id AS id, s.data AS data, ch.name AS name FROM character_state s JOIN characters ch ON ch.id = s.character_id"
        " WHERE ch.campaign_id = ? AND s.data LIKE ?", (cid, like))]
    out += [("npc", r) for r in db.execute(
        "SELECT s.npc_id AS id, s.data AS data, n.name AS name FROM npc_state s JOIN npcs n ON n.id = s.npc_id"
        " WHERE n.campaign_id = ? AND s.data LIKE ?", (cid, like))]
    out += [("en", r) for r in db.execute(
        "SELECT c.id AS id, c.state AS data, c.name AS name FROM combatants c JOIN combats b ON b.id = c.combat_id"
        " WHERE b.campaign_id = ? AND c.kind = 'enemy' AND c.state LIKE ?", (cid, like))]
    return out


def _line(name, conds, gone):
    names = ", ".join(D.CONDITIONS_BY_ID[c["key"]]["name"].lower() for c in conds if c.get("key") in D.CONDITIONS_BY_ID)
    return f"{name}: больше не {names} — концентрация на «{gone['spell']}» кончилась."


def _unask(cid, freed, snap):
    """Ждущие повторные спасброски против снятых состояний больше не нужны. freed — [(вид, id существа, [состояния])]."""
    db = _a.get_db()
    cb = db.execute("SELECT id, events FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    if not cb or not freed or '"save"' not in (cb["events"] or ""):
        return
    rows = {("en" if r["kind"] == "enemy" else r["kind"], r["id"] if r["kind"] == "enemy" else r["ref_id"]): r["id"]
            for r in db.execute("SELECT id, kind, ref_id FROM combatants WHERE combat_id = ?", (cb["id"],))}
    gone = {(rows.get((kind, rid)), k) for kind, rid, keys in freed for k in keys}
    asks = _load('{"e": %s}' % (cb["events"] or "[]")).get("e")
    keep = [p for p in asks if not (isinstance(p, dict) and p.get("type") == "save" and (p.get("cb"), p.get("cond")) in gone)] if isinstance(asks, list) else None
    if keep is not None and len(keep) != len(asks):
        if snap is not None:
            snap.combat(cid)
        db.execute("UPDATE combats SET events = ? WHERE id = ?", (json.dumps(keep, ensure_ascii=False), cb["id"]))


def let_go(cid, key, old, st=None, name=""):
    """Концентрация old существа key кончилась: снять у всех в кампании состояния, которые она держала. st — состояние самого заклинателя,
    которое сейчас записывают (на себе он мог держать «Невидимость»)."""
    gone = {"src": key, "spell": old.get("spell") or "", "id": old.get("id")}
    live = has_request_context()
    snap = g.get("snap_last") if live else None
    if live:          # кто прочитал своё состояние раньше и запишет его позже — снимет то же самое (saving)
        g.setdefault("conc_gone", []).append(gone)
    lines, freed = {False: [], True: []}, []          # всем / только Мастеру: имена врагов и НПС игрокам могут быть не видны
    mine = [c for c in (st or {}).get("conditions") or [] if _hit(c, gone)]
    if mine:
        st["conditions"] = [c for c in st["conditions"] if not _hit(c, gone)]
        lines[not key.startswith("pc:")].append(_line(name, mine, gone))
        freed.append((key.partition(":")[0], int(key.partition(":")[2]), [c["key"] for c in mine]))
    db = _a.get_db()
    for kind, r in _holders(cid, key) if cid is not None else ():
        data = _load(r["data"])
        off = [c for c in _conds(data) if _hit(c, gone)]
        if not off or f"{kind}:{r['id']}" == key:
            continue
        if snap is not None:          # «Отменить» вернёт и состояние цели
            snap.char(r["id"]) if kind == "pc" else snap.npc(r["id"]) if kind == "npc" else snap.combat(cid)
        data["conditions"] = [c for c in _conds(data) if not _hit(c, gone)]
        raw = json.dumps(data, ensure_ascii=False)
        if kind == "pc":
            db.execute("UPDATE character_state SET data = ?, updated_at = ? WHERE character_id = ?", (raw, _a.now(), r["id"]))
        elif kind == "npc":
            db.execute("UPDATE npc_state SET data = ?, updated_at = ? WHERE npc_id = ?", (raw, _a.now(), r["id"]))
        else:
            db.execute("UPDATE combatants SET state = ? WHERE id = ?", (raw, r["id"]))
        lines[kind != "pc"].append(_line(r["name"], off, gone))
        freed.append((kind, r["id"], [c["key"] for c in off]))
    if cid is not None:
        _unask(cid, freed, snap)
    for gm_only, said in lines.items() if live and cid is not None else ():
        if said:
            _a.log_event(cid, said, kind="combat", gm_only=gm_only)
    return lines[False] + lines[True]


@contextmanager
def hands_off():
    """«Контрзаклинание» само снимает и возвращает всё, что сделало заклинание, и запоминает это для обратного хода: снять состояние
    раньше него — значит оставить его без записи, и вернуть будет нечего. Пока оно работает, сюда не вмешиваемся."""
    live = has_request_context()
    was = g.get("conc_off") if live else None
    if live:
        g.conc_off = True
    try:
        yield
    finally:
        if live:
            g.conc_off = was


def saving(key, st):
    """Зовётся перед записью состояния существа key. Его концентрация кончилась или сменилась — отпускаем тех, кого она держала."""
    if _a is None or has_request_context() and g.get("conc_off"):
        return
    for gone in (g.get("conc_gone") or ()) if has_request_context() else ():
        if any(_hit(c, gone) for c in st.get("conditions") or []):          # состояние прочитано до того, как концентрация кончилась
            st["conditions"] = [c for c in st["conditions"] if not _hit(c, gone)]
    row = _stored(key)
    old = _load(row["data"]).get("conc") if row else None
    if isinstance(old, dict) and old.get("spell") and not same(old, st.get("conc")):
        let_go(row["cid"], key, old, st, row["name"])


def alive(ln):
    """Держится ли ещё концентрация, на которую ссылается состояние."""
    row = _stored(ln.get("src") or "") if isinstance(ln, dict) else None
    return bool(row) and same(_load(row["data"]).get("conc"), ln)


def freed(cid, ln, snap):
    """Цель сама сбросила состояние со ссылкой ln (выдержала повторный спасбросок). Если заклинание больше никого не держит и кончается
    вместе с последней целью — концентрация заклинателя снята. Возвращает (строка лога, только ли Мастеру) или None."""
    if not (isinstance(ln, dict) and ln.get("last") and ln.get("src")):
        return None
    gone = {"src": ln["src"], "spell": ln.get("spell") or "", "id": ln.get("id")}
    if any(_hit(c, gone) for _, r in _holders(cid, ln["src"]) for c in _conds(_load(r["data"]))):
        return None          # кого-то ещё держит: «Удержание личности» ячейкой выше — на двоих
    subj = _a.subject_by_key(ln["src"], cid, snap)
    if not subj or not same(subj[0].get("conc"), gone):
        return None
    st, ctx, save, gm_only = subj[:4]
    st["conc"], st["conc_check"] = None, None
    save()
    return f"{ctx.name}: концентрация на «{gone['spell']}» окончена — заклинание больше никого не держит.", gm_only


def install(a):
    global _a
    _a = a
    a.conc_link, a.conc_alive, a.conc_freed = link, alive, freed
