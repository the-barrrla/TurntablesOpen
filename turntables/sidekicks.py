"""Напарники на сайте («Котёл Таши», глава 4). Правила и числа — turntables/sidekick_rules.py, здесь база, права, страницы.

Напарник — это НПС (таблица npcs) с классом: колонка sidekick, JSON из sidekick_rules + "was": {"hp", "ac"} (что было в карточке до
превращения). Живое состояние — обычное npc_state: трекер, бой и поле видят его через app.npc_ctx и combat_creature.

- Делает напарником Мастер: окно «Сделать напарником» на странице НПС и на странице существа (/pal/form, /pal/make).
- Ведёт игрок, которого он выбрал: пока НПС в отряде, игрок видит весь лист напарника и действует за него там же, где за героя
  (когда «Игроки сами вносят данные» и идёт сессия). Заметки Мастера и закрытые поля НПС ему не отдаются.
- Уровень — средний по отряду, вниз. Выборы делает игрок, Мастер решает в «На решение» (вид вопроса «pal», turntables/rulings.py).
- Отдыхает вместе с отрядом; кости хитов тратит тот, кто ведёт.
Выключено в настройках кампании («Напарники») — сайт ведёт такого НПС как обычного, выборы не пропадают.

Подключение: install(app_module) в конце app.py; колонку заводит upgrade(db) из init_db.
"""
import copy
import json

from flask import abort, flash, g, redirect, render_template, request, url_for

from turntables import ac_effects
from turntables import auras as AU
from turntables import bestiary as B
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import inventory
from turntables import marks as M
from turntables import sidekick_rules as R

COLS = ("sidekick", "data", "companion", "in_scene", "listed", "revealed")          # что возвращает отмена


def upgrade(db):
    if "sidekick" not in {r[1] for r in db.execute("PRAGMA table_info(npcs)")}:
        db.execute("ALTER TABLE npcs ADD COLUMN sidekick TEXT NOT NULL DEFAULT ''")


def jload(s, d=None):
    try:
        v = json.loads(s or "")
    except (TypeError, ValueError):
        v = None
    return v if v is not None else {} if d is None else d


def restore(db, nid, v):
    """Отмена: класс, числа карточки и место НПС такими, какими были (app.restore_snapshot)."""
    if v:
        db.execute(f"UPDATE npcs SET {', '.join(c + ' = ?' for c in COLS)} WHERE id = ?", (*(v[c] for c in COLS), int(nid)))


def picks_from(f, s, lv):
    """Выборы из формы уровня → {"lv", "hd", "asi", …}: только то, о чём спрашивали."""
    out = {"lv": lv, "hd": {}, "asi": {}}
    for i in range(1, lv + 1):
        v = R.num(f.get(f"hd_{i}"))
        if v:
            out["hd"][str(i)] = v
        up = [x for x in (f.get(f"asi_{i}_1"), f.get(f"asi_{i}_2")) if x in R.AB]
        if up:
            out["asi"][str(i)] = up
    for k in ("expert", "cantrips", "spells"):
        if f"has_{k}" in f:
            out[k] = R.uniq(f.getlist(k))
    for k in ("save2", "school"):
        if f.get(k):
            out[k] = f.get(k)
    if f.get("drop") and f.get("take"):
        out["swap"] = [f.get("drop"), f.get("take")]
    return out


def merged(s, picks):
    """Состояние с выборами: списки дополняются, замена заклинания — одно на одно."""
    t = copy.deepcopy(s)
    t["lv"] = max(s["lv"], int(picks.get("lv") or 1))
    for k in ("hd", "asi"):
        t[k] = {**(s.get(k) or {}), **{i: v for i, v in (picks.get(k) or {}).items() if i not in (s.get(k) or {})}}
    for k in ("expert", "cantrips", "spells"):
        t[k] = R.uniq((s.get(k) or []) + (picks.get(k) or []))
    for k in ("save2", "school"):
        t[k] = s.get(k) or picks.get(k) or ""
    if picks.get("swap") and picks["swap"][0] in (s.get("spells") or []) and picks["swap"][1] not in t["spells"]:
        t["spells"] = [picks["swap"][1] if x == picks["swap"][0] else x for x in t["spells"]]
    t.pop("up", None)
    return R.clean(t)


def told(s, t):
    """Что изменится — строками для Мастера и лога: «Кость хитов: 5», «+1 Ловкость, +1 Мудрость»."""
    out, was, now = [], R.build(s), R.build(t)
    if t["lv"] > s["lv"]:
        out.append(f"{s['lv']} → {t['lv']} уровень")
        for i in range(s["lv"] + 1, t["lv"] + 1):
            got = (t.get("hd") or {}).get(str(i))
            out.append(f"кость хитов к{was['die']}: " + (f"выпало {got}" if got else f"среднее, {R.average(was['die'])}"))
    if now["hp"] != was["hp"]:
        out.append(f"хиты {was['hp']} → {now['hp']}")
    for i, up in (t.get("asi") or {}).items():
        if up != (s.get("asi") or {}).get(i):
            out.append(", ".join(f"+{up.count(k)} {R.AB_NAME[k]}" for k in dict.fromkeys(up)))
    names = {"expert": ("двойное мастерство", lambda x: R.SKILLS[x]["name"]), "cantrips": ("заговоры", lambda x: D.SPELLS_BY_ID[x]["name"]),
             "spells": ("заклинания", lambda x: D.SPELLS_BY_ID[x]["name"])}
    for k, (word, name) in names.items():
        new, gone = [x for x in t.get(k) or [] if x not in (s.get(k) or [])], [x for x in s.get(k) or [] if x not in (t.get(k) or [])]
        if new:
            out.append(f"{word}: " + ", ".join(name(x) for x in new) + (f" вместо: {', '.join(name(x) for x in gone)}" if gone else ""))
    if t.get("save2") and t.get("save2") != s.get("save2"):
        out.append(f"спасбросок: {R.AB_NAME[t['save2']]}")
    if t.get("school") and t.get("school") != s.get("school"):
        out.append(f"школа усиленных заклинаний: {t['school']}")
    return out


def attack_rows(pal):
    """Атаки для карточки: [{"i": номер в списке «Действие», "n", "hit", "dmg"}] — номера те же, что у src-monster."""
    out, i = [], 0
    for x in pal["sb"]["actions"]:
        if x.get("n") in ("Мультиатака", "Multiattack"):
            continue
        i += 1
        p = CR.parse_monster_attack(R.text_of(x))
        if p:
            out.append({"i": i, "n": x["n"], "hit": CR.fmt(p["bonus"]), "dmg": f"{p['dmg']} {p['dtype']}".strip(),
                        "far": p["ranged"] and not p["melee"]})
    return out


def install(a):
    app, get_db = a.app, a.get_db

    # ------------------------------------------------------------------ кто это
    def raw_of(row):
        if "sidekick" in row.keys():
            return row["sidekick"]
        r = get_db().execute("SELECT sidekick FROM npcs WHERE id = ?", (row["id"],)).fetchone()
        return r["sidekick"] if r else ""

    def state(row):
        s = jload(raw_of(row)) if row is not None else {}
        return s if isinstance(s, dict) and s.get("cls") in R.CLASSES and s.get("base") else None

    def pal_of(row):
        """Посчитанный напарник (sidekick_rules.build + id, lead, state) или None: обычный НПС либо напарники в кампании выключены."""
        if row is None:
            return None
        raw = raw_of(row)
        if not raw or not a.campaign_rules(row["campaign_id"])["pals"]["on"]:
            return None
        cache = g.setdefault("pal_cache", {})
        key = (row["id"], raw, row["companion"], row["name"])
        if key not in cache:
            s = state(row)
            pal = None
            if s:
                pal = R.build(s)
                pal["sb"]["name"] = row["name"]
                pal.update(id=row["id"], key=f"npc:{row['id']}", state=s, lead=s.get("lead") if row["companion"] else None, traits=pal["sb"]["traits"])
            cache[key] = pal
        return cache[key]

    def row_of(nid):
        return get_db().execute("SELECT * FROM npcs WHERE id = ?", (nid,)).fetchone()

    def pal_by_key(key, cid=None):
        """«npc:7» → напарник или None."""
        kind, _, ref = str(key or "").partition(":")
        row = row_of(int(ref)) if kind == "npc" and ref.isdigit() else None
        return pal_of(row) if row is not None and (cid is None or row["campaign_id"] == cid) else None

    def lead_of(row):
        p = pal_of(row)
        return p["lead"] if p else None

    def mine(row):
        """Ведёт ли этого НПС тот, кто смотрит."""
        me, lead = a.current_user(), lead_of(row)
        return bool(me and lead and me["id"] == lead)

    def may_act(row, c=None):
        """Менять живое состояние и действовать: Мастер, а ведущий — когда игроки сами вносят данные и идёт сессия."""
        return a.is_admin() or mine(row) and a.players_can_act(c or a.get_campaign(row["campaign_id"]))

    def brief(row, pal):
        """Что о напарнике пишут в списках: ведущему и Мастеру — класс и уровень, остальным — только кто его ведёт."""
        u = get_db().execute("SELECT username FROM users WHERE id = ?", (pal["lead"] or 0,)).fetchone()
        own, out = mine(row), {"lead": u["username"] if u else "", "mine": mine(row), "full": False}
        if a.is_admin() or own:
            out.update(full=True, cls=pal["cls_name"], role=pal["role_name"], lv=pal["lv"], icon=R.CLASSES[pal["cls"]]["icon"])
        out["text"] = ", ".join(["Напарник"] + ([f"{out['cls'].lower()}, {out['lv']} уровень"] if out["full"] else [])) \
            + (" · ведёте вы" if own else f" · ведёт {out['lead']}" if out["lead"] else "")
        return out

    def save_bonus(pal, ab):
        """Бонус спасброска с аурами героев рядом."""
        return AU.creature_save(row_of(pal["id"])["campaign_id"], pal["key"], pal["sb"], ab)[0]

    def death_bonus(cid, nid):
        """Прибавки к спасброску от смерти напарника: ауры героев (как app.death_save_bonus)."""
        who = AU.mate(cid, f"npc:{nid}")
        parts = AU.death(who) if who else []
        return {"bonus": sum(x["value"] for x in parts), "parts": parts, "off": []}

    def checks(cid, uid, can):
        """Окна для ведущего (/live): потрясение от раны и концентрация напарника."""
        out = []
        for row, pal in party_pals(cid):
            if pal["lead"] != uid:
                continue
            st = a.load_npc_state(row["id"])
            hurt = a.wound_live(cid, pal["key"], row["name"], st, can)
            if hurt:
                out.append(hurt)
            elif st.get("conc_check"):
                out.append({"key": f"npc-{row['id']}-{st.get('conc_check_id', 0)}", "cid": cid, "name": row["name"], "dc": st["conc_check"], "bonus": save_bonus(pal, "con"),
                            "hint": AU.hint(AU.mate(cid, pal["key"]), "con"), "spell": (st.get("conc") or {}).get("spell", ""), "adv": False, "can_enter": can,
                            "url": url_for("npc_track", nid=row["id"]), "mode": "track"})
        return out

    def party_pals(cid):
        """Напарники, которые сейчас в отряде: [(строка npcs, напарник)]."""
        rows = get_db().execute("SELECT * FROM npcs WHERE campaign_id = ? AND companion = 1 AND sidekick != '' ORDER BY name COLLATE NOCASE", (cid,)).fetchall()
        return [(r, p) for r in rows if (p := pal_of(r))]

    def dead(nid):
        st = get_db().execute("SELECT data FROM npc_state WHERE npc_id = ?", (nid,)).fetchone()
        st = jload(st["data"]) if st else {}
        return st.get("hp") == 0 and (st.get("death") or {}).get("f", 0) >= 3

    def need(nid, act=False):
        """Строка НПС-напарника для страницы: Мастеру и ведущему, остальным её нет."""
        row = row_of(nid)
        if row is None or not (a.is_admin() or mine(row)):
            abort(404)
        if pal_of(row) is None:
            abort(404)
        if act and not may_act(row):
            abort(403)
        return row

    # ------------------------------------------------------------------ запись
    def save(row, s, **cols):
        """Записать состояние; хиты и КД карточки НПС — те же, что на листе напарника (их читают список НПС, телевизор, начало боя)."""
        data = jload(row["data"])
        if s:
            built = R.build(s)
            data.update(hp=str(built["hp"]), ac=str(built["ac"]), pal_pp=built["pp"])          # pal_pp — пассивное Восприятие (explore_plus.npc_pp)
        cols = {"sidekick": json.dumps(s, ensure_ascii=False) if s else "", "data": json.dumps(data, ensure_ascii=False), "updated_at": a.now(), **cols}
        get_db().execute(f"UPDATE npcs SET {', '.join(k + ' = ?' for k in cols)} WHERE id = ?", (*cols.values(), row["id"]))
        a.bump(row["campaign_id"])

    def resync(nid):
        """Мастер сохранил карточку НПС: хиты и КД напарника считает его лист, а не поле формы; игрок из другой кампании его не ведёт."""
        row = row_of(nid)
        s = state(row) if row is not None else None
        if s:
            s["lead"] = s.get("lead") if s.get("lead") in {i for i, _ in leads(row["campaign_id"])} else None
            save(row, s)

    def gone(row):
        """НПС удаляют или он больше не напарник: его вопрос Мастеру снят."""
        r = ruling(row) if row is not None else None
        if r is not None:
            get_db().execute("UPDATE rulings SET status = 'withdrawn', decided_at = ? WHERE id = ?", (a.now(), r["id"]))

    def snap_pal(snap, nid):
        r = row_of(nid)
        snap._add(f"pal:{nid}", {c: r[c] for c in COLS} if r else None)
        return snap

    def tell_lead(row, text):
        lead = lead_of(row)
        if lead and lead != a.current_user()["id"]:
            get_db().execute("INSERT INTO toasts (user_id, text, url, created_at) VALUES (?, ?, ?, ?)",
                             (lead, text[:400], url_for("pal_sheet", nid=row["id"]), a.now()))

    # ------------------------------------------------------------------ окно «Сделать напарником»
    def leads(cid):
        """Кого можно выбрать ведущим: [(id, «pl (Торин)»)]."""
        return [(p["id"], p["username"] + (f" ({', '.join(p['chars'])})" if p["chars"] else "")) for p in a.campaign_players(cid)]

    def level_of(cid):
        return max(1, min(20, app.jinja_env.globals["party_level"](cid) or 1))

    def base_of(f, row):
        """(существо, ссылка на него): то, что выбрано в окне, иначе снимок нынешнего напарника или статблок из карточки НПС."""
        db, ref, pick = get_db(), f.get("ref") or "", " ".join((f.get("pick") or "").split())
        if pick:
            want = B.fold(pick)
            ref = next((p["ref"] for p in B.picker(db) if B.fold(p["name"]) == want), ref if not f.get("pick_was") or pick == f.get("pick_was") else "")
        s = state(row)
        if s and (not ref or ref == s.get("ref")):
            return s["base"], s.get("ref") or ""
        if not ref and not pick and row is not None:
            ref = jload(row["data"]).get("statblock") or ""
        return (B.get(ref, db) if ref else None), ref

    def guess(s):
        """Заготовка выборов: лучший спасбросок и самые сильные навыки. Мастер меняет что угодно."""
        k, m = R.CLASSES[s["cls"]], s["base"]
        mods = dict(zip(R.AB, (B.mod(x) for x in m.get("ab") or [10] * 6)))
        have, own = R.base_skills(m), {x[0].strip().upper()[:3] for x in R.pairs(m.get("saves"))}
        if not s.get("save"):
            s["save"] = max(k["saves"], key=lambda x: (R.AB_SHORT[x] not in own, mods[x]))
        if not s.get("skills"):
            free = [x for x in k["skills"] if x not in have]
            s["skills"] = sorted(free, key=lambda x: (-mods[R.SKILLS[x]["ability"]], x not in ("perception", "stealth", "insight", "investigation"), k["skills"].index(x)))[:k["n_skills"]]

    def from_form(f, row, base, ref, cid):
        """Состояние из полей окна. Форма пришла впервые — заготовка по существу."""
        was = state(row)
        fits = R.classes_for(base)
        s = copy.deepcopy(was) if was else {"lv": level_of(cid), "lead": None}
        old = s.get("cls")
        if f.get("cls") in R.CLASSES:
            s.update(cls=f.get("cls"), role=f.get("role") or "", lv=R.num(f.get("lv")) or s["lv"], lead=R.num(f.get("lead")), save=f.get("save") or "",
                     skills=f.getlist("skills"), armor=f.get("armor") or "", shield=bool(f.get("shield")), weapons=f.getlist("weapons"))
            if f.get("cls") != f.get("cls_was"):          # другой класс: спасбросок и навыки — заново
                s.update(save="", skills=[])
        elif not was:
            players = leads(cid)
            s.update(cls="expert" if "expert" in fits else "warrior", role="", save="", skills=[], lead=players[0][0] if len(players) == 1 else None)
        if s["cls"] not in fits:
            s["cls"] = fits[0]
        if old and old != s["cls"]:
            s.update(asi={}, expert=[], cantrips=[], spells=[], school="", save2="")
        s.update(base=was["base"] if was and (ref or "") == (was.get("ref") or "") else base, ref=ref or "")
        s["lead"] = s.get("lead") if s.get("lead") in {i for i, _ in leads(cid)} else None
        if f.get("cls") is None or f.get("cls") != f.get("cls_was") or f.get("pick", "") != f.get("pick_was", ""):
            R.clean(s)
            guess(s)
        return R.clean(s)

    def form_args():
        """Откуда открыто окно: (строка НПС или None, id кампании)."""
        f = request.values
        row = row_of(R.num(f.get("npc"))) if f.get("npc") else None
        if f.get("npc") and row is None:
            abort(404)
        camps = [c for c in a.all_campaigns() if a.campaign_rules(c["id"])["pals"]["on"]]
        cid = row["campaign_id"] if row is not None else R.num(f.get("campaign")) or (a.preferred_campaign() or {"id": 0})["id"]
        if row is None and cid not in {c["id"] for c in camps}:
            cid = camps[0]["id"] if camps else 0
        if not cid or not a.campaign_rules(cid)["pals"]["on"]:
            abort(404)
        return row, cid, camps

    def can(m):
        """Показать ли у существа «Взять в напарники»: подходит по книге и есть кампания, где напарники включены."""
        return not R.fits(m) and any(a.campaign_rules(c["id"])["pals"]["on"] for c in a.all_campaigns())

    @app.route("/pal/form", methods=["GET", "POST"])
    @a.admin_required
    def pal_form():
        """Содержимое окна «Сделать напарником»: выбор поменялся — окно спрашивает его заново, числа считает сервер."""
        row, cid, camps = form_args()
        f = request.form if request.method == "POST" else request.args
        base, ref = base_of(f, row)
        why = R.fits(base) if base else ""
        s = built = None
        if base and not why:
            s = from_form(f, row, base, ref, cid)
            built = R.build(s)
        was = state(row)
        return render_template("_pal_form.html", npc=row, cid=cid, camps=camps, base=base, ref=ref, why=why, s=s, pal=built, was=was, R=R,
                               known=R.base_skills(base) if s else {}, fits=R.classes_for(base) if s else [], leads=leads(cid), mean=level_of(cid),
                               hd0=R.hd_of(base) if s else None, name=f.get("name") or (base["name"] if base else ""), pick=f.get("pick") or (base or {}).get("name", ""),
                               armors=R.armor_choices(s) if s else [], arms=R.weapon_choices(s) if s else [], show=f.get("show") != "0" if "cls_was" not in f else bool(f.get("show")))

    @app.route("/pal/make", methods=["POST"])
    @a.admin_required
    def pal_make():
        """«Взять в отряд»: НПС получает класс; со страницы существа — сперва заводится НПС с этим именем."""
        db, f = get_db(), request.form
        row, cid, _ = form_args()
        base, ref = base_of(f, row)
        err = (R.fits(base) if base else "Выберите существо из бестиария.")
        s = None if err else from_form(f, row, base, ref, cid)
        err = err or R.problems(s)
        name = " ".join((f.get("name") or "").split())[:100]
        if not err and row is None and not name:
            err = "Впишите имя."
        if err:
            return {"ok": False, "error": err}
        was, fresh = state(row), row is None
        if fresh:
            nid = db.execute("INSERT INTO npcs (campaign_id, name, data, revealed, listed, created_at, updated_at) VALUES (?, ?, ?, '[]', 0, ?, ?)",
                             (cid, name, json.dumps({"statblock": ref, "race": base.get("type") or ""}, ensure_ascii=False), a.now(), a.now())).lastrowid
            row = row_of(nid)
        snap = a.Snapshot().npc(row["id"])
        snap_pal(snap, row["id"])
        if not was:
            s["was"] = {"hp": jload(row["data"]).get("hp") or "", "ac": jload(row["data"]).get("ac") or ""}
        cols = {}
        if not was or f.get("show"):
            open_ = [x for x in jload(row["revealed"], []) if x not in ("name", "portrait")]
            if f.get("show"):
                cols.update(listed=1, revealed=json.dumps(open_ + ["name", "portrait"]))
        if not was:
            cols.update(companion=1, in_scene=0)
        save(row, s, **cols)
        row, built = row_of(row["id"]), R.build(s)
        if not was:             # в отряд входит полный сил
            st = a.load_npc_state(row["id"])
            st["hp"] = None
            a.save_npc_state(row["id"], st)
        seen = row["listed"] and "name" in jload(row["revealed"], [])
        line = f"{row['name']} " + (f"— напарник: {built['cls_name'].lower()}, {built['lv']} уровень" if was else f"присоединяется к отряду. Напарник: {built['cls_name'].lower()}, {built['lv']} уровень")
        a.log_event(cid, line, kind="scene", gm_only=not seen, undo=None if fresh else snap.dump())
        if s.get("lead") and s.get("lead") != (was or {}).get("lead"):
            tell_lead(row, f"Вы ведёте напарника: {row['name']}")
        db.commit()
        flash(f"{row['name']}: напарник, {built['cls_name'].lower()}, {built['lv']} уровень.", "ok")
        return {"ok": True, "url": url_for("pal_sheet", nid=row["id"])}

    # ------------------------------------------------------------------ лист
    def ruling(row):
        """Вопрос Мастеру о выборах этого напарника, который ещё не решён."""
        up = (state(row) or {}).get("up") or {}
        r = get_db().execute("SELECT * FROM rulings WHERE id = ? AND status = 'pending'", (up.get("rid") or 0,)).fetchone()
        return r

    def step(row, pal):
        """Что предстоит выбрать: {"lv", "asks", "new"} или None. new — это повышение, а не долги по нынешнему уровню."""
        s, mean = pal["state"], level_of(row["campaign_id"])
        up = mean > pal["lv"] and row["companion"]
        t = dict(copy.deepcopy(s), lv=pal["lv"] + 1 if up else pal["lv"])
        R.clean(t)
        asks = R.missing(t)
        if not up and not asks:
            return None
        return {"lv": t["lv"], "new": bool(up), "asks": asks, "mean": mean, "die": pal["die"], "avg": R.average(pal["die"]), "s": t,
                "need": {k: sum(x["n"] for x in asks if x["k"] == k) for k in ("expert", "cantrips", "spells")},
                "swap": bool(up and s["cls"] == "caster" and s.get("spells")), "gain": [x for x in R.features(t, R.build(t)["mods"], t["lv"]) if x["lv"] == t["lv"]] if up else []}

    def view(row):
        """Всё для листа и карточки на «Отряде»."""
        pal = pal_of(row)
        rest = a.open_rest(row["campaign_id"])
        st, ctx = a.load_npc_state(row["id"]), a.npc_ctx(row)
        lead = get_db().execute("SELECT id, username FROM users WHERE id = ?", (pal["lead"] or 0,)).fetchone()
        act = may_act(row)
        up = ruling(row)
        ac, ac_how = ac_now(pal, st, row["campaign_id"])
        return {"ac": ac, "ac_how": ac_how, "row": row, "pal": pal, "id": row["id"], "name": row["name"], "portrait": row["portrait"], "lead": lead, "mine": mine(row), "act": act,
                "attacks": attack_rows(pal), "tv": a.tracker_view(npc=row, editable=act), "step": step(row, pal), "ask": a.rulings_mod.view(up) if up else None,
                "rest": bool(rest and row["id"] in (jload(rest["data"]).get("pals") or [])), "hd_left": max(0, pal["dice"] - st["hd_used"]),
                "dead": ctx.dead, "speed": pal["sb"]["speed"]}

    @app.route("/npc/<int:nid>/pal")
    @a.login_required
    def pal_sheet(nid):
        row = need(nid)
        v = view(row)
        return render_template("pal.html", v=v, pal=v["pal"], c=a.get_campaign(row["campaign_id"]), sb=stat(v["pal"]), R=R, spells_by_id=D.SPELLS_BY_ID,
                               **a.conds_for(row["campaign_id"]))

    def stat(pal, full=False):
        """Статблок для шаблона _statblock.html; full — с умениями класса (окно «Действие», печать)."""
        sb = dict(pal["sb"])
        if full:
            sb["traits"] = [{"n": x["n"], "l": x["l"], "d": ""} for x in pal["features"]] + sb["traits"]
        out = B.statblock(dict(sb, id="", my=False), links=False)
        out.update(ref=None, cr=None, book="", source_url="", en="")
        out["meta"] = ", ".join(x for x in (f"Напарник: {pal['cls_name'].lower()}", pal["role_name"].lower(), f"{pal['lv']} уровень") if x)
        return out

    @app.route("/npc/<int:nid>/pal/block")
    @a.login_required
    def pal_block(nid):
        """Статблок напарника для окна «Действие» (по ссылке «Статблок»)."""
        return render_template("_statblock.html", sb=stat(pal_of(need(nid)), full=True), frag=True, tv=True)

    @app.route("/npc/<int:nid>/pal/print")
    @a.login_required
    def pal_print(nid):
        """Лист напарника на бумагу: статблок с умениями и заклинаниями."""
        row = need(nid)
        pal = pal_of(row)
        return render_template("pal_print.html", row=row, pal=pal, sb=stat(pal), R=R, spells=spell_rows(pal))

    def spell_rows(pal):
        """Заклинания по кругам: [(круг, [заклинание])]."""
        out = {}
        for x in (pal["magic"] or {}).get("spells") or []:
            sp = D.SPELLS_BY_ID.get(x["id"])
            if sp:
                out.setdefault(sp["level"], []).append(sp)
        return sorted(out.items())

    # ------------------------------------------------------------------ новый уровень и долги выбора
    @app.route("/npc/<int:nid>/pal/up", methods=["POST"])
    @a.login_required
    def pal_up(nid):
        """Выборы уровня: Мастеру — сразу, от игрока — вопросом «На решение». Уровни идут по одному."""
        row = need(nid)
        pal, back = pal_of(row), redirect(url_for("pal_sheet", nid=nid) + "#up")
        st, s = step(row, pal), pal["state"]
        if ruling(row) is not None:
            flash("Выборы уже ждут решения Мастера.", "error")
            return back
        if st is None:
            flash("Выбирать сейчас нечего.", "error")
            return back
        picks = picks_from(request.form, s, st["lv"])
        t = merged(s, picks)
        left, die = R.missing(t), pal["die"]
        bad = next((f"На к{die} выпадает от 1 до {die}." for v in picks["hd"].values() if not 1 <= v <= die), "")
        if not bad and left:
            words = {"asi": "характеристики", "expert": "навыки с двойным мастерством", "save2": "спасбросок", "school": "школа", "cantrips": "заговоры", "spells": "заклинания"}
            bad = "Не выбрано: " + ", ".join(dict.fromkeys(f"{words[x['k']]}" for x in left)) + "."
        if bad:
            flash(bad, "error")
            return back
        lines = told(s, t)
        if a.is_admin():
            apply_up(row, t, lines)
            get_db().commit()
            flash(f"{row['name']}: " + "; ".join(lines) + ".", "ok")
            return back
        rid = a.rulings_mod.submit({"id": None, "name": row["name"], "campaign_id": row["campaign_id"], "owner": a.current_user()["username"]},
                                   [{"text": x} for x in lines], "pal", f"Напарник: {st['lv']} уровень" if st["new"] else "Напарник: выборы", "",
                                   after={"npc": nid, "picks": picks}, name_after=row["name"])
        s["up"] = {"rid": rid}
        save(row, s)
        get_db().commit()
        flash("Отправлено Мастеру.", "ok")
        return back

    @app.route("/npc/<int:nid>/pal/withdraw", methods=["POST"])
    @a.login_required
    def pal_withdraw(nid):
        """Игрок передумал: выборы, которые ждут Мастера, сняты."""
        row = need(nid)
        r = ruling(row)
        if r is not None and (a.is_admin() or r["user_id"] == a.current_user()["id"]):
            gone(row)
            save(row, {k: v for k, v in state(row).items() if k != "up"})
            get_db().commit()
            flash("Выборы отозваны. Можно выбрать заново.", "ok")
        return redirect(url_for("pal_sheet", nid=nid) + "#up")

    def apply_up(row, t, lines):
        snap = snap_pal(a.Snapshot().npc(row["id"]), row["id"])
        old, new = pal_of(row)["hp"], R.build(t)["hp"]
        save(row, t)
        st = a.load_npc_state(row["id"])
        if st["hp"] and new > old:            # вырос максимум — выросли и нынешние хиты
            st["hp"] += new - old
            a.save_npc_state(row["id"], st)
        lead = lead_of(row)
        a.log_event(row["campaign_id"], f"{row['name']}: " + "; ".join(lines), kind="info", gm_only=lead is None, private_to=lead, undo=snap.dump())

    def decide(r, ok):
        """Мастер решил вопрос вида «pal» (turntables/rulings.py) → что дописать к ответу."""
        want = jload(r["after"])
        row = row_of(R.num(want.get("npc")) or 0)
        s = state(row) if row is not None else None
        if s is None:
            return " Напарника уже нет."
        s.pop("up", None)
        if not ok or pal_of(row) is None:
            save(row, s)
            return "" if not ok else " Напарники в этой кампании выключены."
        t = merged(s, want.get("picks") or {})
        lines = told(s, t)
        apply_up(row, t, lines)
        return " Записано в лист."

    # ------------------------------------------------------------------ прочее на листе
    @app.route("/npc/<int:nid>/pal/lead", methods=["POST"])
    @a.admin_required
    def pal_lead(nid):
        row = need(nid)
        s, lead = state(row), request.form.get("lead", type=int)
        s["lead"] = lead if lead in {i for i, _ in leads(row["campaign_id"])} else None
        save(row, s)
        row = row_of(nid)
        if s["lead"]:
            tell_lead(row, f"Вы ведёте напарника: {row['name']}")
        get_db().commit()
        flash("Кто ведёт напарника: сохранено.", "ok")
        return redirect(url_for("pal_sheet", nid=nid))

    @app.route("/npc/<int:nid>/pal/release", methods=["POST"])
    @a.admin_required
    def pal_release(nid):
        """«Больше не напарник»: класс снят, в карточке снова прежние хиты и КД, НПС остаётся там же, где был."""
        row = need(nid)
        s, snap = state(row), snap_pal(a.Snapshot().npc(nid), nid)
        data = jload(row["data"])
        data.update(s.get("was") or {})
        data.pop("pal_pp", None)
        gone(row)
        get_db().execute("UPDATE npcs SET sidekick = '', data = ?, updated_at = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), a.now(), nid))
        st = a.load_npc_state(nid)
        st.update(hp=None, death={"s": 0, "f": 0}, hd_used=0, slots_used={}, resources=[x for x in st["resources"] if not str(x.get("key") or "").startswith("pal_")])
        a.save_npc_state(nid, st)
        a.log_event(row["campaign_id"], f"{row['name']}: больше не напарник", kind="scene", gm_only=True, undo=snap.dump())
        get_db().commit()
        flash(f"{row['name']}: больше не напарник.", "ok")
        return redirect(url_for("npc_view", nid=nid))

    @app.route("/npc/<int:nid>/pal/hd", methods=["POST"])
    @a.login_required
    def pal_hd(nid):
        """Кость хитов напарника на коротком отдыхе: вписывают выпавшее."""
        row = need(nid)
        v, pal, back = view(row), pal_of(row), redirect(a.safe_next(request.form.get("next")) if request.form.get("next") else url_for("pal_sheet", nid=nid))
        n = request.form.get("value", type=int) or 0
        err = ("Короткого отдыха сейчас нет." if not v["rest"] else "Погибший не восстанавливает хиты." if v["dead"] else
               "Костей хитов не осталось." if v["hd_left"] <= 0 else "" if 1 <= n <= pal["die"] else f"На к{pal['die']} выпадает от 1 до {pal['die']}.")
        scene = request.headers.get("X-Requested-With") == "fetch" and request.form.get("from") == "scene"      # сцена «Привал» (static/fx-table.js)
        if err:
            if scene:
                return {"ok": False, "error": err}
            flash(err, "error")
            return back
        snap, st, ctx = a.Snapshot().npc(nid), a.load_npc_state(nid), a.npc_ctx(row)
        was = a.tracker.hp_str(st, ctx)
        ill = max((m.get("hdh") or 0 for m in st.get("marks") or []), default=0)        # болезнь: кость лечит вполовину или никак
        heal = max(0, n + pal["mods"]["con"])
        heal = heal // 2 if ill == 1 else 0 if ill else heal
        st["hd_used"] += 1
        a.tracker.heal(st, ctx, heal, [])
        a.save_npc_state(nid, st)
        a.log_event(row["campaign_id"], f"{row['name']}: кость хитов к{pal['die']}, выпало {n}, +{heal} хитов ({was} → {a.tracker.hp_str(st, ctx)})", kind="rest",
                    undo=snap.dump(), gm_only=pal["lead"] is None, private_to=pal["lead"])
        get_db().commit()
        return {"ok": True, "heal": heal, "left": max(0, pal["dice"] - st["hd_used"])} if scene else back

    @app.route("/npc/<int:nid>/pal/revive", methods=["POST"])
    @a.admin_required
    def pal_revive(nid):
        """Мастер возвращает погибшего напарника к жизни: 1 хит."""
        row = need(nid)
        snap, st = a.Snapshot().npc(nid), a.load_npc_state(nid)
        raise_up(st, 1)
        a.save_npc_state(nid, st)
        a.log_event(row["campaign_id"], f"{a.npc_display(row)}: снова жив, 1 хит", kind="info", gm_only=not row["listed"], undo=snap.dump())
        get_db().commit()
        return redirect(url_for("pal_sheet", nid=nid))

    def raise_up(st, hp):
        st["hp"], st["death"] = hp, {"s": 0, "f": 0}
        st["conditions"] = [c for c in st["conditions"] if c["key"] != "unconscious"]
        st.pop("dust", None)

    # ------------------------------------------------------------------ отдых вместе с отрядом
    def picked(f):
        """Кого из напарников отметили в окне отдыха; окно без них — отдыхают все."""
        return {int(x) for x in f.getlist("pal") if x.isdigit()} if "pals_form" in f else None

    def rest(cid, kind, snap, ids=None, minutes=8 * 60, hp0=None):
        """Напарники отряда отдохнули. ids — кого отметили (None — всех). Строки идут не в общий лог, а ведущему и Мастеру. → id отдохнувших."""
        out = []
        for row, pal in party_pals(cid):
            if ids is not None and row["id"] not in ids or dead(row["id"]):
                continue
            snap.npc(row["id"])
            st, ctx, notes = a.load_npc_state(row["id"]), a.npc_ctx(row), []
            if kind == "long":
                a.tracker.long_rest(st, ctx, notes, minutes=minutes, hp0=(hp0 or {}).get(str(row["id"])))
            else:
                a.tracker.short_rest(st, ctx, notes)
            a.save_npc_state(row["id"], st)
            out.append(row["id"])
            g.setdefault("pal_rest_notes", []).append((pal["lead"], notes))
        return out

    def rest_scene(rest, uid):
        """Напарники игрока на идущем коротком отдыхе: их кости хитов — в той же сцене, что у героя."""
        ids, out = jload(rest["data"]).get("pals") or [], []
        for row, pal in party_pals(rest["campaign_id"]):
            if row["id"] in ids and pal["lead"] == uid and not dead(row["id"]):
                out.append({"name": row["name"], "die": pal["die"], "con": pal["mods"]["con"], "left": max(0, pal["dice"] - a.load_npc_state(row["id"])["hd_used"]),
                            "url": url_for("pal_hd", nid=row["id"])})
        return out

    def rest_tell(cid):
        """Строки об отдыхе напарников — после общей записи отдыха (у неё отмена)."""
        for lead, notes in g.pop("pal_rest_notes", []):
            a.log_event(cid, notes, kind="rest", gm_only=lead is None, private_to=lead)

    def hits_now(cid):
        """Хиты напарников отряда в начале отдыха: {"7": 12}."""
        return {str(r["id"]): a.tracker.current_hp(a.load_npc_state(r["id"]), a.npc_ctx(r)) for r, _ in party_pals(cid)}

    # ------------------------------------------------------------------ в бою
    def hero_row(cb_id, uid):
        """Строка боя героя, за которым ходит напарник этого игрока."""
        return get_db().execute("SELECT b.* FROM combatants b JOIN characters c ON c.id = b.ref_id WHERE b.combat_id = ? AND b.kind = 'pc' AND c.owner_id = ? ORDER BY b.id LIMIT 1",
                                (cb_id, uid or 0)).fetchone()

    def join(cid, cb_id, how=None):
        """Напарники, вставшие в бой: «сразу после своего игрока» — следом за его героем. how — выбор из окна «Начать бой»."""
        want = a.campaign_rules(cid)["pals"]["turn"]
        db = get_db()
        if want == "ask":                   # вступает посреди боя — ходит так же, как остальные напарники этого боя
            want = how if how in ("own", "after") else "after" if any(
                jload(r["extra"]).get("after") for r in db.execute("SELECT extra FROM combatants WHERE combat_id = ? AND kind = 'npc'", (cb_id,))) else "own"
        if want != "after":
            return
        for r in db.execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'npc'", (cb_id,)).fetchall():
            pal, ex = pal_by_key(f"npc:{r['ref_id']}", cid), jload(r["extra"])
            hero = hero_row(cb_id, pal["lead"]) if pal else None
            if hero is not None and not ex.get("after"):
                ex["after"] = hero["id"]
                db.execute("UPDATE combatants SET extra = ?, initiative = ? WHERE id = ?", (json.dumps(ex, ensure_ascii=False), hero["initiative"], r["id"]))

    def follow(cb_id):
        """Инициатива героя изменилась — у напарника, который ходит следом, она та же."""
        db = get_db()
        rows = {r["id"]: r for r in db.execute("SELECT * FROM combatants WHERE combat_id = ?", (cb_id,))}
        for r in rows.values():
            hero = rows.get(jload(r["extra"]).get("after")) if r["kind"] == "npc" else None
            if hero is not None and hero["initiative"] != r["initiative"]:
                db.execute("UPDATE combatants SET initiative = ? WHERE id = ?", (hero["initiative"], r["id"]))

    def entry(cid, item, row):
        """Строка боя напарника: чья она, и что видит ведущий (app.combat_state)."""
        pal = pal_by_key(f"npc:{row['ref_id']}", cid) if row["kind"] == "npc" else None
        if pal is None:
            return None
        own, key = mine(row_of(pal["id"])), pal["key"]
        item.update(pal=True, mine=own, can_resolve=item["can_resolve"] or own, hp_visible=item["hp_visible"] or own, details_visible=item["details_visible"] or own)
        if a.is_admin() or own:
            near = AU.mate(cid, key)
            ac = ac_now(pal, a.load_npc_state(pal["id"]), cid)[0]
            item.update(ini_bonus=B.fmt(pal["ini"] + (AU.plus(near, "init") if near else 0)), ac=AU.armored(ac, near) if near else ac,
                        link=url_for("pal_sheet", nid=pal["id"]))
            if pal["ini_adv"]:
                item["ini_adv"] = "Боеготовность"
        if own:
            n = row_of(pal["id"])
            item.update(name=n["name"], portrait=n["portrait"], mask=n["portrait_mask"])
        if pal["lead"]:
            item["owner_uid"] = pal["lead"]
        hero = jload(row["extra"]).get("after")
        if hero and get_db().execute("SELECT 1 FROM combatants WHERE id = ? AND combat_id = ?", (hero, row["combat_id"])).fetchone():
            item["follows"] = True              # ходит сразу после своего игрока: свою инициативу не бросает
        return pal

    def ac_now(pal, st, cid):
        """(КД, из чего) с заклинаниями на нём: «Доспехи мага», «Щит», «Дубовая кора»… Ауры прибавляет вызвавший."""
        ac, note = pal["ac"], (pal["ac_note"] or "").lower()
        armor = pal["state"].get("armor") or note and "природн" not in note and note != "щит"          # в доспехе «Доспехи мага» не действуют
        ac, how = ac_effects.over(ac, pal["mods"]["dex"], ac_effects.clean(a.live_ac(st, cid)), bool(armor))
        return ac, ", ".join([pal["ac_note"]] * bool(pal["ac_note"]) + how)

    # ------------------------------------------------------------------ окно «Действие»
    def bonus_items(pal):
        """Общие действия, которые эксперт делает бонусным: [(ключ общего действия, название, пояснение)]."""
        have = {x["k"]: x for x in pal["features"]}
        return ([("help", "Помощь", have["help"]["l"])] if "help" in have else []) \
            + ([(k, n, "«Хитрое действие»") for k, n in (("dash", "Рывок"), ("disengage", "Отход"), ("hide", "Засада"))] if "cunning" in have else [])

    def helped(cid, actor_key, a_st, st, a_pub, vs, start, end, econ):
        """Напарник-эксперт помог (common_actions): «Скоординированный удар» — себе на этот ход, «Вдохновляющая помощь» — тому, кому помог."""
        pal = pal_by_key(actor_key, cid)
        have = {x["k"] for x in pal["features"]} if pal else set()
        if "strike" in have and vs and econ == "bonus":
            M.add(a_st, "other", "Скоординированный удар: +2к6 первым попаданием этого хода", src=actor_key, sp="pal-strike", vs=vs, uses=1, until=end[0], rounds=end[1], rf="hit:2к6::weapon")
        if "inspire" in have:
            die = "2к6" if pal["lv"] >= 20 else "к6"
            M.add(st, "die", f"Вдохновляющая помощь (+{die})", src=actor_key, src_name=a_pub, die=die, scope="any", uses=1, until=start[0], rounds=start[1])

    def options(out, key, cid):
        """Чем действует напарник (app.actor_options): атаки статблока, заклинания, умения класса, счётчики."""
        pal = pal_by_key(key, cid)
        if pal is None:
            return False
        nid = pal["id"]
        st, row = a.load_npc_state(nid), row_of(nid)
        a.monster_options(out, pal["sb"], pal["magic"], st)
        tv = a.tracker_view(npc=row, st=st)
        out.update(pal=pal, statblock=url_for("pal_block", nid=nid), res_all=tv["resources"], resources=[r for r in tv["resources"] + tv["presets_new"] if r["cur"] > 0],
                   abilities=[{"name": x["n"], "desc": x["l"], "group": "Умения напарника", "econ": x["econ"], "econ_name": a.classes_data.ACT_NAMES.get(x["econ"], ""), "conc": False, "src": x["l"]}
                              for x in pal["features"] if x["econ"] and x["k"] not in ("help", "cunning")], conc_choices=[])          # эти два — на вкладке «Общее»
        if pal.get("mod") is not None and out.get("spell_attack"):
            out["spell_attack"]["mod"] = pal["mod"]
        return True

    def spell_adds(pal, sp, n):
        """Прибавки к заклинанию напарника: «Могущественные заговоры» с 6 уровня, «Усиленные заклинания» с 14."""
        n, m, out = n or {}, pal.get("mod") or 0, []
        if pal.get("potent") and not sp["level"] and m > 0 and (n.get("dmg") or n.get("ask")):
            out.append({"k": "pal_potent", "name": "Могущественные заговоры", "n": m})
        if pal.get("school") and sp["level"] and sp.get("school") == pal["school"] and m > 0 and (n.get("dmg") or n.get("ask") or n.get("heal")):
            out.append({"k": "pal_power", "name": "Усиленные заклинания", "n": m, **({"to": "heal"} if n.get("heal") and not n.get("dmg") else {})})
        return out

    a.pal_of, a.pal_by_key, a.pal_lead, a.pal_mine, a.pal_may, a.party_pals, a.pal_dead = pal_of, pal_by_key, lead_of, mine, may_act, party_pals, dead
    a.pal_view, a.pal_decide, a.pal_resync, a.pal_rest, a.pal_rest_tell, a.pal_hits, a.pal_rest_scene = view, decide, resync, rest, rest_tell, hits_now, rest_scene
    a.pal_join, a.pal_follow, a.pal_entry, a.pal_options, a.pal_spell_adds, a.pal_raise = join, follow, entry, options, spell_adds, raise_up
    a.pal_snap, a.pal_brief, a.pal_save, a.pal_death_bonus, a.pal_checks, a.pal_picked, a.pal_gone, a.pal_ac, a.pal_bonus, a.pal_helped, a.pal_can = snap_pal, brief, save_bonus, death_bonus, checks, picked, gone, ac_now, bonus_items, helped, can
    app.jinja_env.globals.update(pal_view=lambda nid: view(row_of(nid)), pal_of=pal_of, pal_mine=mine, pals_on=lambda cid: a.campaign_rules(cid)["pals"]["on"],
                                 pals_turn=lambda cid: a.campaign_rules(cid)["pals"]["turn"], pal_down=dead, party_pals=party_pals, pal_spells=spell_rows, pal_bonus=lambda pal: {k: sub for k, _, sub in bonus_items(pal)} if pal else {},
                                 pal_armor=lambda i: next((x for x in inventory.EQUIPMENT["armor"] if x["id"] == i), None))
