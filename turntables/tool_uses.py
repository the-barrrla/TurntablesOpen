"""Инструменты на листе, в просьбах Мастера и в справочнике.

Книга лежит в tool_uses_data.py, правки Мастера — в таблице tool_edits: поле за полем, поверх книги. cid 0 — для всех кампаний;
в кампании действует её собственная правка, иначе общая, иначе книга. Учебная кампания всегда по книге.

Ключи проверок (их понимает общее окно броска, app.check_lookup):
  tl:<инструмент>:<характеристика>[:<дело>] — характеристика + мастерство за инструмент (★ — удвоенное);
  ts:<инструмент>:<навык> — навык, которому инструмент помогает: владеет и тем и другим — преимущество.

Тайна. Дело «Сл знает Мастер» (secret) и дело, скрытое от игроков (off), наружу отдаёт только entry(..., gm=True): страницы и JSON
игроков строятся из entry(..., gm=False), где числа Сл нет вовсе.

Подключение: install(app_module) в конце app.py, после отдыха и справочника. Работы за отдых — tool_works.py.
"""
import json
from collections import Counter

from flask import abort, g, has_app_context, redirect, render_template, request

from turntables import dnd_data as D
from turntables import homebrew as HB
from turntables import proficiencies as P
from turntables import tool_uses_data as T

API = {}                      # reference.py: записи раздела «Инструменты» и таблица ширмы (ставит install)

SCHEMA = """
CREATE TABLE IF NOT EXISTS tool_edits (           -- правки Мастера в инструментах и свои применения (turntables/tool_uses.py)
    cid        INTEGER NOT NULL DEFAULT 0,        -- кампания; 0 — для всех кампаний
    tool       TEXT NOT NULL,                     -- запись tool_uses_data или id своего инструмента
    key        TEXT NOT NULL,                     -- d:<дело> | s:<применение> | h:<навык> | kit | own:<номер>
    data       TEXT NOT NULL DEFAULT '{}',        -- только изменённые поля; у своего применения — все
    updated_by INTEGER,
    updated_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (cid, tool, key)
);
CREATE TRIGGER IF NOT EXISTS tool_edits_gone AFTER DELETE ON campaigns BEGIN DELETE FROM tool_edits WHERE cid = OLD.id; END;
"""
SKILL = {s["id"]: s["name"] for s in D.SKILLS}
SKILL_AB = {s["id"]: s["ability"] for s in D.SKILLS}
NAME_MAX, TEXT_MAX = 100, 500


def low(s):
    """Дело внутри строки: «Вскрыть замок» → «вскрыть замок»."""
    return s[:1].lower() + s[1:]


def line(v, n):
    return " ".join(str(v or "").split())[:n]


def group_key(tool):
    """Группа фильтра в справочнике: ремесленные, музыкальные…; транспорт и прочее — «own»."""
    name = (P.index().get("tool:" + tool) or {}).get("group")
    return next((k for k, n in P.TOOL_GROUPS.items() if n == name), "own")


def main_ab(deeds):
    """Характеристика, с которой инструмент берут чаще всего: её бонус стоит на кнопке листа."""
    got = Counter(d["ab"] for d in deeds)
    return max(got, key=lambda k: (got[k], -[d["ab"] for d in deeds].index(k))) if got else "int"


def install(a):
    app, get_db = a.app, a.get_db

    # ------------------------------------------------------------------ записи с правками
    def edits():
        """Правки на время запроса: {(кампания, инструмент): {ключ: данные}}."""
        if not has_app_context():          # справочник собирают и без запроса: тогда — по книге
            return {}
        if "_tool_edits" not in g:
            g._tool_edits = {}
            for r in get_db().execute("SELECT * FROM tool_edits ORDER BY rowid"):
                g._tool_edits.setdefault((r["cid"], r["tool"]), {})[r["key"]] = json.loads(r["data"] or "{}")
        return g._tool_edits

    def camp_of(cid):
        """Кампания, чьи правки действуют; None — всё по книге (учебная)."""
        return None if cid and a.campaign_rules(cid)["book"] else cid or 0

    def entry(eid, cid=0, gm=False):
        """Запись инструмента с правками. gm=False — то, что можно отдать игроку."""
        cid, book = camp_of(cid), T.TOOLS_BY_ID.get(eid) or {}
        common, own = ({}, {}) if cid is None else (edits().get((0, eid), {}), edits().get((cid, eid), {}) if cid else {})

        def put(key, base):
            for scope, src in (("camp", own), ("all", common)):
                if key in src:
                    return dict(base, **src[key], scope=scope)
            return dict(base, scope="")

        deeds = [put("d:" + d["key"], dict(d, secret=0, off=0, own=0)) for d in book.get("deeds", [])]
        mine = [k for k in dict.fromkeys([*common, *own]) if k.startswith("own:")]
        deeds += [put(k, {"key": k.replace(":", "-"), "ab": "int", "dc": None, "sk": [], "secret": 0, "off": 0, "own": 1}) for k in mine]
        out = {"id": eid, "name": T.name_of(eid), "icon": book.get("icon") or "u-wrench", "covers": book.get("covers") or [eid], "book": bool(book),
               "kit": put("kit", {"text": book.get("kit", "")}),
               "helps": [put("h:" + s, {"key": s, "name": SKILL[s], "text": t}) for s, t in book.get("helps", {}).items()],
               "special": [put("s:" + s["key"], dict(s, when_ru=T.WHEN.get(s["when"], ""))) for s in book.get("special", [])]}
        for d in deeds:
            d.update(ab_name=T.AB_NAME[d["ab"]], short=T.AB_SHORT[d["ab"]])
        if not gm:
            deeds = [{k: v for k, v in d.items() if k not in ("off", "scope")} for d in deeds if not d["off"]]
            for d in deeds:
                if d["secret"]:
                    d["dc"] = None
        return dict(out, deeds=deeds, ab=main_ab([d for d in deeds if not d["own"]] or deeds))

    def all_ids():
        """Все записи: книга и инструменты справочника, которых в книге нет (свои)."""
        more = dict.fromkeys(T.entry_id(k) for k, r in P.index().items() if r["kind"] == "tool")
        return [t["id"] for t in T.TOOLS] + [e for e in more if e not in T.TOOLS_BY_ID]

    def own_shared():
        """Свои инструменты Мастера внутри общих записей («Музыкальный инструмент», «Игровой набор»): [(id, название, запись)].
        Дела у них общие, а название, цена и описание — свои. Чужие предложения «ждёт Мастера» сюда не попадают."""
        hide, out = HB.unseen(), []
        for r in P.index().values():
            i = r["id"].removeprefix("tool:")
            if r["kind"] == "tool" and i not in T.OF and T.entry_id(i) != i and ("item", i) not in hide:
                out.append((i, r["name"], T.entry_id(i)))
        return out

    def about(tool):
        """Вещь справочника за инструментом: у своего — цена, вес и описание, у книжного — описание, если Мастер его правил."""
        rec = HB.record("item", tool) or {}
        own, w = bool(rec.get("own")), rec.get("weight")
        return {"facts": ", ".join(x for x in (rec.get("cost"), f"{w:g} фнт." if w else "") if x) if own else "",
                "desc": (rec.get("desc") or "") if own or "desc" in (rec.get("edited") or []) else ""}

    # ------------------------------------------------------------------ герой
    def experts(calc):
        return {str(t.get("id") or "").removeprefix("tool:").replace("_", "-") for t in calc.get("tool_expertise") or []}

    def owned(ch, items=None):
        """Инструменты, которыми герой владеет: [{"id", "eid", "name", "x2", "bag"}]. bag: None — в сумке не носят (транспорт)."""
        calc = ch["calc"]
        known, x2 = P.index(), experts(calc)
        ids = [i.removeprefix("tool:") for i in (calc.get("proficiencies") or {}).get("owned") or {} if i.startswith("tool:") and i in known]
        ids += [i for i in x2 if i not in ids and "tool:" + i in known]
        if not ids:
            return []
        items = a.load_items(ch["id"]) if items is None else items
        srd, names = {i["data"].get("srd") for i in items if i["qty"] > 0}, {i["name"].casefold() for i in items if i["qty"] > 0}
        return [{"id": i, "eid": T.entry_id(i), "name": known["tool:" + i]["name"], "x2": i in x2,
                 "bag": None if i.startswith("vehicles-") else i in srd or known["tool:" + i]["name"].casefold() in names} for i in ids]

    def plain_parts(row):
        """Части бонуса без «½ мастерства»: с владением оно не складывается."""
        return [p for p in row["parts"] if "½ мастерства" not in p[0]]

    def rows_of(ch, tool, sheet=None, items=None, tools=None, gm=False):
        """Все проверки с одним инструментом: {ключ: строка окна броска}. tool — инструмент или запись (герой может им и не владеть)."""
        sheet = sheet or a.check_sheet(ch)
        flat = {r["key"]: r for _, rows in sheet["groups"] for r in rows}
        tools = owned(ch, items) if tools is None else tools
        got = next((t for t in tools if t["id"] == tool), None) or next((t for t in tools if t["eid"] == T.entry_id(tool)), None)
        e = entry(T.entry_id(tool), ch["campaign_id"], gm)
        name, prof = got["name"] if got else e["name"], ch["calc"]["prof_n"]
        sure = [n.replace("владеете навыком", "владеете инструментом") for n in ((ch["calc"].get("fx") or {}).get("notes") or {}).get("sk:*", []) if "владеете навыком" in n]
        skilled = {s["id"] for s in ch["calc"]["skills"] if s["prof"] or s["expert"]}
        out = {}

        def base(ab):
            r = json.loads(json.dumps(flat["ab:" + ab]))
            if got:
                r["parts"] = plain_parts(r) + [["Компетентность (мастерство ×2)" if got["x2"] else "Владение инструментом (мастерство)", prof * (2 if got["x2"] else 1)]]
                r["notes"] += sure
                if got["bag"] is False:
                    r["notes"].append(f"В сумке нет: {name}")
            else:
                r["notes"].append("Вы не владеете этим инструментом: мастерства в бонусе нет")
            r["bonus_n"] = sum(v for _, v in r["parts"])
            r["bonus"] = D.fmt_mod(r["bonus_n"])
            return dict(r, tool=name)

        for ab in T.AB_NAME:
            out[f"tl:{tool}:{ab}"] = dict(base(ab), key=f"tl:{tool}:{ab}", name=f"{name}: {T.AB_NAME[ab]}", short=name, ab3=T.AB_SHORT[ab])
        for d in e["deeds"]:
            r, k = base(d["ab"]), f"tl:{tool}:{d['ab']}:{d['key']}"
            both = [SKILL[s] for s in d["sk"] if s in skilled] if got else []
            if both:
                r["adv"].append(f"Навык и инструмент вместе ({', '.join(both)}): если Мастер согласен")
            r.update(key=k, name=f"{name}: {low(d['name'])}", short=d["name"], ab3=T.AB_SHORT[d["ab"]], both=both)
            r.update(({"dc": d["dc"], **({"secret": 1} if d["secret"] else {})} if gm and d["dc"] else {"dc_secret": 1}) if d["secret"] else {"dc": d["dc"]} if d["dc"] else {})
            out[k] = r
        for h in e["helps"]:
            r = json.loads(json.dumps(flat["sk:" + h["key"]]))
            if got and h["key"] in skilled:
                r["adv"].append(f"{name}: {low(h['text'])}. Если Мастер согласен")
            out[f"ts:{tool}:{h['key']}"] = dict(r, key=f"ts:{tool}:{h['key']}", name=f"{r['name']} ({name})", tool=name)
        return out

    def check(ch, key):
        """Строка окна броска по ключу tl:… или ts:… (app.check_lookup)."""
        tool = (key.split(":") + ["", ""])[1]
        if not ch["calc"]["abilities"] or tool not in all_ids() and "tool:" + tool not in P.index():
            return None
        return rows_of(ch, tool, gm=a.is_admin()).get(key)

    a.tool_check = check

    def for_skills(ch, items=None):
        """Чем инструменты героя помогут навыкам, которыми он владеет: {навык: [{"n", "t"}]} — кнопки в окне навыка."""
        out, skilled = {}, {s["id"] for s in ch["calc"]["skills"] if s["prof"] or s["expert"]}
        seen = set()
        for t in owned(ch, items):
            if t["eid"] in seen:
                continue
            seen.add(t["eid"])
            for h in entry(t["eid"], ch["campaign_id"])["helps"]:
                if h["key"] in skilled:
                    out.setdefault(h["key"], []).append({"n": t["name"], "t": h["text"]})
        return out

    a.tool_for_skills = for_skills

    def chips(ch, chk=None, items=None):
        """Кнопки листа: инструменты героя с бонусом самой ходовой характеристики."""
        if not (chk or ch["calc"]["abilities"]):
            return []
        sheet, tools, out = chk or a.check_sheet(ch), owned(ch, items), []
        for t in tools:
            e = entry(t["eid"], ch["campaign_id"])
            r = rows_of(ch, t["id"], sheet, tools=tools)[f"tl:{t['id']}:{e['ab']}"]
            out.append(dict(t, icon=e["icon"], bonus=r["bonus"], short=T.AB_SHORT[e["ab"]]))
        return out

    def paper(ch):
        """Печатный лист: инструменты с бонусом и делами одной строкой."""
        out, tools = [], owned(ch)
        if not ch["calc"]["abilities"] or not tools:
            return out
        sheet = a.check_sheet(ch)
        for t in tools:
            e, rows = entry(t["eid"], ch["campaign_id"]), rows_of(ch, t["id"], sheet, tools=tools)
            by = {}
            for d in e["deeds"]:
                by.setdefault(d["ab"], []).append(low(d["name"]) + (f" ({d['dc']})" if d["dc"] else ""))
            out.append({"name": t["name"], "x2": t["x2"], "rows": [{"ab": T.AB_SHORT[k], "bonus": rows[f"tl:{t['id']}:{k}"]["bonus"], "text": ", ".join(v)} for k, v in by.items()],
                        "special": [s["name"] for s in e["special"]]})
        return out

    # ------------------------------------------------------------------ отряд — Мастеру
    def heroes(cid):
        return a.load_characters("c.campaign_id = ? AND c.owner_id IS NOT NULL AND c.status != 'dead'", (cid,)) if cid else []

    def who_has(cid, eid, tool=None):
        """Кто в отряде владеет: [{"id", "name", "tool", "x2", "bag", "bonus"}], сильные сверху. tool — именно этим из общей записи."""
        out = []
        for ch in heroes(cid):
            t = next((t for t in owned(ch) if t["eid"] == eid and tool in (None, t["id"])), None) if ch["calc"]["abilities"] else None
            if t:
                ab = entry(eid, cid)["ab"]
                r = rows_of(ch, t["id"])[f"tl:{t['id']}:{ab}"]
                out.append({"id": ch["id"], "name": ch["name"], "tool": t["name"], "x2": t["x2"], "bag": t["bag"], "bonus": r["bonus"], "n": r["bonus_n"], "short": T.AB_SHORT[ab]})
        return sorted(out, key=lambda x: (-x["n"], x["name"]))

    def table(cid, gm=False):
        """Таблица ширмы: инструмент — дела со Сл — кто владеет (Мастеру)."""
        party = {}
        if gm and cid:
            for ch in heroes(cid):
                for eid in {t["eid"] for t in owned(ch, [])} if ch["calc"]["abilities"] else ():
                    party.setdefault(eid, []).append(ch["name"])
        return [dict(entry(e, cid, gm), who=party.get(e, [])) for e in all_ids() if ("item", e) not in HB.unseen()]

    def card(eid, cid, gm, ch=None, tool=None):
        """Окно инструмента: запись и, если открыли с листа, числа героя. tool без героя — свой инструмент общей записи."""
        e, part = entry(eid, cid, gm), bool(tool and tool != eid and not ch)
        out = {"e": e, "cid": cid, "gm": gm, "ch": ch, "abilities": list(T.AB_NAME.items()), "rows": {}, "tool": tool or eid, "skills": SKILL,
               "members": [P.index()["tool:" + k]["name"] for k in e["covers"] if "tool:" + k in P.index()] + [n for _, n, x in own_shared() if x == eid]
               if len(e["covers"]) > 1 and not part else [], "about": about(tool or eid), "part": part,
               "pens": gm and camp_of(cid) is not None and not part, "party": who_has(cid, eid, tool if part else None) if gm and not ch else []}
        if part:
            out["name"] = P.index()["tool:" + tool]["name"]
        if ch:
            got = next((t for t in owned(ch) if t["id"] == tool), None)
            rows = rows_of(ch, tool, gm=gm)
            out.update(got=got, rows=rows, name=got["name"] if got else e["name"],
                       chk={"name": ch["name"], "url": a.url_for("character_check", chid=ch["id"]), "can_log": a.can_act_char(ch), "checks": rows})
        return out

    def ref_card(eid, ctx):
        """Запись раздела «Инструменты» справочника (reference.record). На телевизоре — как у игроков."""
        camp, tool = ctx.get("camp"), None
        if eid not in all_ids():
            tool, eid = eid, next((e for i, _, e in own_shared() if i == eid), None)
            if not eid:
                return None
        return card(eid, camp["id"] if camp else 0, bool(ctx.get("gm") and not ctx.get("tv")), tool=tool)

    def ref_items(ctx):
        """Список раздела «Инструменты»: (id, название, группа, первые дела)."""
        camp = ctx.get("camp")
        order = [*P.TOOL_GROUPS, "own"]
        return sorted([(e["id"], e["name"], group_key(e["covers"][0]), ", ".join(low(d["name"]) for d in e["deeds"][:2]))
                for e in (entry(i, camp["id"] if camp else 0, bool(ctx.get("gm"))) for i in all_ids())]
                + [(i, n, group_key(i), "") for i, n, _ in own_shared()], key=lambda x: (order.index(x[2]), x[1]))

    API.update(card=ref_card, table=table, items=ref_items)
    app.jinja_env.globals.update(tool_chips=chips, tool_paper=paper, tool_abilities=list(T.AB_NAME.items()))

    @app.route("/tools/<eid>")
    @a.login_required
    def tool_window(eid):
        """Окно инструмента: ?ch= — с листа героя (инструмент — его), без героя — справка."""
        chid = request.args.get("ch", type=int)
        ch = a.get_character(chid) if chid else None
        if ch and (not a.sees_all(ch) or not ch["calc"]["abilities"]):
            abort(403)
        key = T.entry_id(eid)
        if key not in all_ids() or not ch and ("item", eid) in HB.unseen():
            abort(404)
        camp = None if ch else a.preferred_campaign()
        cid = ch["campaign_id"] if ch else (request.args.get("c", type=int) if a.is_admin() else None) or (camp["id"] if camp else 0)
        return render_template("_tool_card.html", rec=card(key, cid, a.is_admin(), ch, eid if ch else None), win=not request.args.get("ref"))

    # ------------------------------------------------------------------ карандаш Мастера
    @app.route("/tools/<eid>/edit", methods=["POST"])
    @a.admin_required
    def tool_edit(eid):
        """Правка куска записи. key — что правим (own — новое применение), do = save | reset | drop, all — для всех кампаний."""
        if eid not in all_ids():
            abort(404)
        f, db = request.form, get_db()
        camp = 0 if f.get("all") else f.get("c", type=int) or 0
        if camp:
            a.get_campaign(camp)
        if f.get("c", type=int) and camp_of(f.get("c", type=int)) is None:
            return {"ok": False, "error": "Учебная кампания идёт по книге: правок в ней нет."}, 400
        key, full = f.get("key") or "", entry(eid, camp, True)
        kind, _, sub = key.partition(":")
        places = (0, f.get("c", type=int) or 0)

        def gone(where):
            for c in where:
                db.execute("DELETE FROM tool_edits WHERE cid = ? AND tool = ? AND key = ?", (c, eid, key))

        if key == "own":
            n = db.execute("SELECT COALESCE(MAX(CAST(SUBSTR(key, 5) AS INTEGER)), 0) + 1 FROM tool_edits WHERE key LIKE 'own:%'").fetchone()[0]
            key = f"own:{n}"
        known = {"d": {d["key"] for d in T.TOOLS_BY_ID.get(eid, {}).get("deeds", [])}, "s": {s["key"] for s in full["special"]}, "h": {h["key"] for h in full["helps"]}}
        old = key.startswith("own:") and sub and db.execute("SELECT 1 FROM tool_edits WHERE tool = ? AND key = ?", (eid, key)).fetchone()
        if not (key == "kit" or kind == "own" and (not sub or old) or sub in known.get(kind, ())):
            abort(404)
        if f.get("do") in ("reset", "drop"):
            gone(places)
        else:
            if key == "kit" or kind in "hs":
                data = {"text": line(f.get("text"), TEXT_MAX)}
                if not data["text"] and key != "kit":
                    return {"ok": False, "error": "Впишите текст."}, 400
            else:
                raw = (f.get("dc") or "").strip()
                data = {"name": line(f.get("name"), NAME_MAX), "ab": f.get("ab"), "dc": int(raw) if raw.isdigit() and 1 <= int(raw) <= 40 else None,
                        "secret": 1 if f.get("secret") else 0, "off": 1 if f.get("off") else 0}
                if not data["name"] or data["ab"] not in T.AB_NAME:
                    return {"ok": False, "error": "Впишите, что делают, и выберите характеристику."}, 400
                if raw and data["dc"] is None:
                    return {"ok": False, "error": "Сл — число от 1 до 40."}, 400
            gone(places if camp == 0 else (camp,))          # правка «для всех» снимает правку кампании: иначе её не было бы видно
            db.execute("INSERT INTO tool_edits (cid, tool, key, data, updated_by, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                       (camp, eid, key, json.dumps(data, ensure_ascii=False), a.current_user()["id"], a.now()))
        g.pop("_tool_edits", None)
        db.commit()
        return {"ok": True}

    # ------------------------------------------------------------------ «Мастер просит бросок»
    def ask_form(cid):
        """Всё для вкладки «Инструмент»: записи с делами и герои с числами (считает и показывает static/tool-uses.js)."""
        tools = [{"id": e, "n": x["name"], "deeds": [{"k": d["key"], "n": d["name"], "ab": d["ab"], "dc": d["dc"], "sk": d["sk"]} for d in x["deeds"]]}
                 for e in all_ids() for x in [entry(e, cid, True)]]
        people = []
        for ch in heroes(cid):
            if not ch["calc"]["abilities"]:
                continue
            flat = {r["key"]: r for _, rows in a.check_sheet(ch)["groups"] for r in rows}
            has = {}
            for t in owned(ch):
                was = has.get(t["eid"])
                if not was or t["x2"] and not was["x2"]:
                    has[t["eid"]] = {"x2": t["x2"], "bag": t["bag"], "n": t["name"]}
            people.append({"id": ch["id"], "ch": ch, "name": ch["name"], "prof": ch["calc"]["prof_n"], "has": has,
                           "sk": [s["id"] for s in ch["calc"]["skills"] if s["prof"] or s["expert"]],
                           "ab": {k: [sum(v for _, v in plain_parts(flat["ab:" + k])), flat["ab:" + k]["bonus_n"]] for k in T.AB_NAME}})
        return {"tools": tools, "heroes": people, "skills": SKILL}

    app.jinja_env.globals["tool_ask_form"] = ask_form
    app.jinja_env.filters["tool_hero"] = lambda h: {k: v for k, v in h.items() if k != "ch"}

    @app.route("/campaign/<int:cid>/tool-ask", methods=["POST"])
    @a.admin_required
    def tool_ask(cid):
        """Просьба о броске с инструментом: у каждого героя свой бонус; both — преимущество тем, кто владеет и подходящим навыком."""
        a.get_campaign(cid)
        f, db = request.form, get_db()
        eid, ab, raw = f.get("tool") or "", f.get("ab"), (f.get("dc") or "").strip()
        chosen = [ch for ch in heroes(cid) if str(ch["id"]) in f.getlist("hero") and ch["calc"]["abilities"]]
        if eid not in all_ids() or ab not in T.AB_NAME or not chosen:
            return {"ok": False, "error": "Выберите инструмент и отметьте, кто бросает."}, 400
        if raw and not (raw.isdigit() and 1 <= int(raw) <= 40):
            return {"ok": False, "error": "Сл — число от 1 до 40."}, 400
        e, dc, note = entry(eid, cid, True), int(raw) if raw else None, line(f.get("note"), 240)
        deed = next((d for d in e["deeds"] if d["key"] == f.get("deed")), None)
        adv = f.get("adv") if f.get("adv") in ("adv", "dis") else ""
        keys, modes, why, to = {}, {}, {}, []
        for ch in chosen:
            t = next((t for t in sorted(owned(ch, []), key=lambda t: not t["x2"]) if t["eid"] == eid), None)
            tool = t["id"] if t else eid
            r = rows_of(ch, tool, items=[], gm=True)[f"tl:{tool}:{ab}"]
            keys[str(ch["id"])] = r["key"]
            to.append((ch, r["bonus_n"]))
            skills = [SKILL[s["id"]] for s in ch["calc"]["skills"] if deed and s["id"] in deed["sk"] and (s["prof"] or s["expert"])]
            if f.get("both") and t and skills and not adv:
                modes[str(ch["id"])], why[str(ch["id"])] = "adv", [f"навык и инструмент вместе: {', '.join(skills)}"]
        label = e["name"] + (f": {low(deed['name'])}" if deed else f": {T.AB_NAME[ab]}")
        meta = {"tl": keys, "modes": modes, "why": why, **({"hide": 1} if f.get("hide") else {})}
        rid = db.execute("INSERT INTO roll_requests (campaign_id, label, adv, dc, note, created_at, grp, meta) VALUES (?, ?, ?, ?, ?, ?, 0, ?)",
                         (cid, label, adv, dc, note, a.now(), json.dumps(meta, ensure_ascii=False))).lastrowid
        db.executemany("INSERT INTO roll_request_to (request_id, character_id, bonus) VALUES (?, ?, ?)", [(rid, ch["id"], n) for ch, n in to])
        a.log_event(cid, f"🎲 Просьба о броске: {label}{f' (Сл {dc})' if dc else ''} — " + ", ".join(ch["name"] for ch, _ in to), kind="scene", gm_only=True)
        a.bump(cid)
        db.commit()
        return {"ok": True} if request.headers.get("X-Requested-With") == "fetch" else redirect(a.url_for("gm_rolls", cid=cid))

    a.tool_entry, a.tool_owned, a.tool_rows = entry, owned, rows_of
