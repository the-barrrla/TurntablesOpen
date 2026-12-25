"""Враг погиб — что это даёт героям рядом, даже если добил не владелец умения.

do — что происходит:
  • cursed — умер проклятый этим героем («Проклятие ведьмовского клинка»): лечение heal без вопросов;
  • souls — «Хранитель душ»: хиты по числу Костей Хитов врага одному раненому на выбор, раз до начала своего хода;
  • trinket — «Частица души усопшего»: реакцией поймать душу в безделушку (счётчик res).
ft — на каком расстоянии: дальше умение молчит, а без поля расстояние знает стол.

Состояния героев правятся после ответа на запрос: в самом запросе их ещё держит и сохранит тот, кто записывал урон.
"""
import json
import re
import time

from flask import g, has_request_context

from turntables import subclass_triggers as TR

A = None
FOOT = "Игра идёт дальше: Мастер этого ответа не ждёт."


def hit_dice(c):
    """Сколько Костей Хитов у врага: «7к10+21» → 7; у своего врага Мастера без статблока — 0."""
    m = re.match(r"\s*(\d+)\s*[кd]\d", str(((c or {}).get("mon") or {}).get("hd") or ""))
    return int(m.group(1)) if m else 0


def ask(cid, key, owner, name, title, text, offers):
    A.get_db().execute("INSERT INTO reaction_asks (campaign_id, target, owner_id, roll_id, data, created_at) VALUES (?, ?, ?, NULL, ?, ?)",
                       (cid, key, owner, json.dumps({"offers": offers, "text": text, "title": title, "attacker": "", "name": name, "at": time.time(), "before": [1, 0], "foot": FOOT},
                                                    ensure_ascii=False), A.now()))
    A.bump(cid)


def hurt(cid, order):
    """Кого можно лечить: герои, НПС отряда и спутники в бою, у кого хитов не хватает. → [(ключ, имя)]"""
    out = []
    for r in order:
        key = TR._key(r)
        if TR._foe(r):
            continue
        subj = A.subject_by_key(key, cid, A.Snapshot())
        cur, top = (A.tracker.current_hp(subj[0], subj[1]), A.tracker.max_hp(subj[0], subj[1])) if subj and not subj[1].dead else (None, None)
        if top and cur is not None and cur < top:
            out.append((key, subj[1].name))
    return out


def settle(cbid):
    db = A.get_db()
    row = db.execute("SELECT * FROM combatants WHERE id = ?", (cbid,)).fetchone()
    cb = row and db.execute("SELECT * FROM combats WHERE id = ?", (row["combat_id"],)).fetchone()
    if not cb or A.defeated_info(row) is None:
        return
    cid, fkey, order = cb["campaign_id"], TR._key(row), A.combat_order(cb["id"])
    foe = A.combat_creature(fkey, cid)
    for r in order:
        c = A.combat_creature(TR._key(r), cid) if r["kind"] == "pc" else None
        for t in TR.triggers((c or {}).get("calc"), "fell"):
            key = c["key"]
            ft = TR._ft(cid, key, fkey) if t.get("ft") else None
            if foe is None or ft is not None and ft > t["ft"] or A.tracker.current_hp(c["st"], A.char_ctx(c["ch"])) == 0:
                continue
            fell, far = A.combat_public_name(cid, foe) + ": враг погиб. ", "" if ft is not None else f" Только если до врага не больше {t.get('ft')} фт."
            if t["do"] == "cursed":
                if any(m.get("sp") == t["key"] and m.get("src") == key for m in foe["marks"]):
                    snap, st, notes = A.Snapshot().char(c["ch"]["id"]), A.load_char_state(c["ch"]["id"]), []
                    if TR._heal_self(st, A.char_ctx(c["ch"]), int(t["heal"]), t["name"], c["name"], notes):
                        A.save_char_state(c["ch"]["id"], st)
                        A.log_event(cid, notes, kind="combat", undo=snap.dump())
            elif t["do"] == "souls":
                econ, n, who = json.loads(r["econ"] or "{}"), hit_dice(foe), hurt(cid, order)
                if n and who and not econ.get("souls"):
                    ask(cid, key, c["owner"], c["name"], t["name"], f"{fell}Кому вернуть {n} хитов?{far}",
                        [{"id": f"fell:souls:{k}:{n}", "name": nm, "text": f"+{n} хитов"} for k, nm in who[:8]])
            elif t["do"] == "trinket" and not econ_reaction(r) and trinkets(c)[0] < trinkets(c)[1]:
                have, top = trinkets(c)
                ask(cid, key, c["owner"], c["name"], "", f"{fell}Поймать душу в безделушку?{far}",
                    [{"id": "fell:trinket", "name": t["name"], "text": f"безделушек станет {have + 1} из {top}"}])


def econ_reaction(row):
    return bool(json.loads(row["econ"] or "{}").get("reaction"))


def trinkets(c):
    """Безделушки души: (сколько есть, сколько можно)."""
    one = next((x for x in c["st"].get("resources") or [] if x.get("key") == "soul_trinkets"), None)
    top = next((p[2] for p in A.char_ctx(c["ch"]).presets if p[0] == "soul_trinkets"), 0)
    return (one["cur"] if one else 0), top


def answer(cid, choice, c, st, row, snap):
    """Ответ в окне: → (что записать в лог, потрачена ли реакция). st — состояние самого героя, его сохранит вызвавший."""
    _, what, rest = (choice + "::").split(":", 2)
    if what == "trinket":
        r = TR._res(st, A.char_ctx(c["ch"]), "soul_trinkets")
        r["cur"] = min(r["max"], r["cur"] + 1)
        return f"безделушек души {r['cur']} из {r['max']}", True
    key, _, n = rest.rstrip(":").rpartition(":")
    notes = []
    if key == c["key"]:
        A.tracker.apply(st, A.char_ctx(c["ch"]), A._OpForm(op="heal", n=int(n)), notes)
    else:
        subj = A.subject_by_key(key, cid, snap)
        if subj:
            A.tracker.apply(subj[0], subj[1], A._OpForm(op="heal", n=int(n)), notes)
            subj[2]()
    if row:
        econ = dict(json.loads(row["econ"] or "{}"), souls=True)
        A.get_db().execute("UPDATE combatants SET econ = ? WHERE id = ?", (json.dumps(econ), row["id"]))
    return "; ".join(x.rstrip(".") for x in notes) or f"+{n} хитов", False


def install(a):
    global A
    A = a
    old = a.mark_defeated

    def mark_defeated(db, cbrow, amount=None, hit=None):
        out = old(db, cbrow, amount, hit)
        if has_request_context() and TR._foe(cbrow):
            g.setdefault("fell", []).append(cbrow["id"])
        return out

    @a.app.after_request
    def fell_after(resp):
        for cbid in g.pop("fell", ()) if "fell" in g and resp.status_code < 400 else ():
            try:
                settle(cbid)
                a.get_db().commit()
            except Exception:           # подсказка о погибшем не должна ломать ответ
                a.get_db().rollback()
                a.app.logger.exception("погиб враг: умения героев")
        return resp

    a.mark_defeated = mark_defeated
    a.fallen_answer = answer
