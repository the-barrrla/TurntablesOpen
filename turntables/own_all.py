"""Своё Мастера: одни названия на весь сайт и страница «Всё своё» (/ref/own).

Правило: рядом с книжным — «Свой …» и что именно; чего в книге нет (кампания, НПС, фракция, доска) — «Новый …». Кнопка всегда
с плюсом-значком и называется так же, как заголовок её формы. Копия — «На основе», правка — «Изменить», метки — «своё» и
«изменено». Сторож — tests/test_own_names.py.

Страница собирает созданное по видам: имена ведут к записи, кнопка — сразу в форму. Окна («Недуги», дар, ловушка, раздел ширмы)
открываются по метке в адресе — static/afflictions.js, внизу. Новый вид своего → строка в kinds() и проверка test_own_all.py.
"""
import json

NEW = {"spells": "Своё заклинание", "classes": "Свой класс", "subclasses": "Свой подкласс", "races": "Своя раса", "feats": "Своя черта",
       "backgrounds": "Своя предыстория", "languages": "Свой язык", "weapons": "Своё оружие", "armor": "Свой доспех",
       "gear": "Своя вещь", "tools": "Свой инструмент", "magic": "Свой магический предмет",
       "foes": "Свой враг", "traps": "Своя ловушка", "hazards": "Своя опасность", "ills": "Своя болезнь", "poisons": "Свой яд",
       "lycans": "Свой ликантроп", "boons": "Свой дар", "tables": "Своя таблица", "screen": "Свой раздел", "rules": "Новый хоумрул"}
EDIT = {"races": "Изменить расу", "feats": "Изменить черту", "backgrounds": "Изменить предысторию", "languages": "Изменить язык",
        "weapons": "Изменить оружие", "armor": "Изменить доспех", "gear": "Изменить вещь", "tools": "Изменить инструмент",
        "magic": "Изменить магический предмет"}
STATE = {"draft": "черновик", "archived": "в архиве", "offer": "ждёт Мастера"}
SHOWN = 12          # сколько имён видно сразу, остальные — под «Ещё»


def install(a):
    from flask import render_template, url_for
    from turntables import class_forge as CF
    from turntables import homebrew as HB
    from turntables import own_spells as OS
    from turntables import reference as RF
    from turntables import screen_own as SO
    from turntables import screen_traps as ST

    def buttons(sec):
        """Кнопки «создать своё» в разделе справочника: [(подпись, адрес)]; игроку — только «Предложить заклинание»."""
        if not a.is_admin():
            return [("Предложить заклинание", url_for("own_spell_offer"))] if sec == "spells" and a.current_user() else []
        if sec == "spells":
            return [(NEW[sec], url_for("own_spell_edit"))]
        if sec == "classes":
            return [(NEW[sec], url_for("forge_home"))]          # «Свой подкласс» — в записи самого класса
        return [(NEW[sec], url_for("hb_new", sec=sec))] if sec in HB.SECTION_KIND else []

    def item(name, url, state="", sub=""):
        return {"name": name, "url": url, "state": STATE.get(state, ""), "offer": state == "offer", "sub": sub}

    def kind(id_, title, icon, items, home, new=None):
        items = sorted(items, key=lambda i: HB.key_of(i["name"]))
        return {"id": id_, "title": title, "icon": icon, "items": items[:SHOWN], "more": items[SHOWN:], "n": len(items), "home": home, "new": NEW[id_], "new_url": new}

    def books():
        """Своё в разделах справочника."""
        db, out = a.get_db(), []
        spells = [item(s["name"], url_for("spell_view", sid=s["id"]), "offer" if s["offer"] == "pending" else s["status"])
                  for s in OS.all_own() if s["offer"] not in ("returned", "rejected")]
        out.append(kind("spells", "Заклинания", "u-spell", spells, url_for("own_spells_list"), url_for("own_spell_edit")))
        forge = [r for r in CF.rows(db) if r["kind"] in ("class", "subclass")]
        for k, id_, title, icon in (("class", "classes", "Классы", "u-shield"), ("subclass", "subclasses", "Подклассы", "u-crest")):
            mine = [item(r["v"].get("name") or "Без названия", url_for("forge_edit", rid=r["rid"]), r["status"]) for r in forge if r["kind"] == k]
            out.append(kind(id_, title, icon, mine, url_for("forge_home"), url_for("forge_home", make=k)))
        for s in RF.SECTIONS:
            hk = HB.SECTION_KIND.get(s["id"])
            if not hk:
                continue
            tool = lambda r: r.get("section", "gear") == "gear" and r.get("kind") == "tool"
            here = {"item": lambda r: tool(r) if s["id"] == HB.TOOLS else r.get("section") == s["id"] and not tool(r)}.get(hk, lambda r: True)
            mine = [item(r["name"], url_for("ref_section", sec=s["id"], rid=rid), HB.mark(hk, rid)) for rid, r in HB.records(hk).items()
                    if HB.mark(hk, rid) in ("own", "offer") and here(r)]
            out.append(kind(s["id"], s["title"], s["icon"], mine, url_for("ref_section", sec=s["id"]), url_for("hb_new", sec=s["id"])))
        return out

    def screen():
        """Своё за ширмой: общее на сайт и по кампаниям. Чужая учебная кампания сюда не попадает."""
        db, camps = a.get_db(), {c["id"]: c["name"] for c in a.all_campaigns()}
        now = a.preferred_campaign()
        cid = now["id"] if now else None
        where = lambda c: "" if c in (0, cid) else camps[c]
        at = lambda ep, hash_, c=None, **q: url_for(ep, cid=c or cid, **q) + hash_ if c or cid else None
        rules = lambda rid, c, hash_="": url_for("ref_section", sec="rules", rid=rid, c=c or None) + hash_
        out = [kind("foes", "Враги", "u-skull", [item(m["name"], url_for("bestiary_view", ref=f"my:{m['id']}")) for m in db.execute("SELECT id, name FROM monsters")],
                    url_for("bestiary_list"), url_for("bestiary_edit"))]
        traps = [r for r in ST._rows() if not r["base"] and r["data"] and (not r["cid"] or r["cid"] in camps)]
        for k, id_, title, icon in (("trap", "traps", "Ловушки", "u-trap"), ("hazard", "hazards", "Опасности", "u-warning")):
            mine = [item(ST._data(r)["name"], rules("traps", r["cid"], f"#go=trap-edit:own-{r['id']}"), sub=where(r["cid"])) for r in traps if r["kind"] == k]
            out.append(kind(id_, title, icon, mine, rules("traps", cid), rules("traps", cid, f"#go=trap-edit:new:{k}")))
        aff = [r for r in db.execute("SELECT id, campaign_id, kind, name FROM affliction_own") if r["campaign_id"] in camps]
        for k, id_, title, icon in (("ill", "ills", "Болезни", "u-ill"), ("psn", "poisons", "Яды", "u-poison"), ("lyc", "lycans", "Ликантропы", "u-moon")):
            mine = [item(r["name"], at("party", f"#aff=own-{k}:{r['id']}", r["campaign_id"]), sub=where(r["campaign_id"])) for r in aff if r["kind"] == k]
            out.append(kind(id_, title, icon, mine, at("party", f"#aff=list:{k}"), at("party", f"#aff=own-{k}")))
        boons = [item((json.loads(r["spec"] or "{}")).get("name") or "Без названия", at("boons_page", f"#go=bn-own:{r['id']}", r["campaign_id"]), sub=where(r["campaign_id"]))
                 for r in db.execute("SELECT id, campaign_id, spec FROM boon_book WHERE NOT gone") if r["campaign_id"] in camps]
        out.append(kind("boons", "Дары", "u-sun", boons, at("boons_page", ""), at("boons_page", "#go=bn-own:")))
        tables = [item(r["name"], at("rtable_view", "", tkey=str(r["id"]))) for r in db.execute("SELECT id, name FROM random_tables")] if cid else []
        out.append(kind("tables", "Таблицы случайностей", "u-dice", tables, at("rtables", ""), at("rtable_edit", "")))
        own = [r for r in SO._rows() if not r["cid"] or r["cid"] in camps]
        out.append(kind("screen", "Разделы ширмы", "u-layout", [item(r["title"], rules(f"own-{r['id']}", r["cid"]), sub=where(r["cid"])) for r in own if r["kind"] == "sec"],
                        rules("changes", cid), rules("changes", cid, "#go=scr-own:sec")))
        short = lambda t: t if len(t) <= 60 else t[:59].rstrip() + "…"
        out.append(kind("rules", "Хоумрулы", "u-gavel", [item(short(" ".join(r["text"].split())), rules("changes", r["cid"], f"#go=scr-own-id:{r['id']}"), sub=where(r["cid"]))
                                                         for r in own if r["kind"] == "rule"], rules("changes", cid), rules("changes", cid, "#go=scr-own:rule")))
        return out

    @a.app.route("/ref/own")
    @a.admin_required
    def ref_own():
        groups = [("Для героев", books()), ("За ширмой", screen())]
        return render_template("own_all.html", groups=groups, total=sum(k["n"] for _, ks in groups for k in ks))

    a.app.jinja_env.globals["own_new"] = buttons
