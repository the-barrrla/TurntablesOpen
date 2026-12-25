"""Магия, которая лечит болезни и обезвреживает яды: «Малое восстановление», «Полное исцеление», «Наложение рук» и другие.

Главное правило: ответ игрокам одинаков, болен герой или здоров, — «если болезнь была, она прошла». Иначе, лечащее заклинание
стало бы проверкой на скрытую болезнь. Что сняли на самом деле, видит Мастер: полоса «тайная болезнь прошла» с выбором, кому
сказать. Болезнь, о которой за столом уже знают, проходит открыто.

Подключение: install(app_module) из turntables/combat_plus.py, после turntables/diseases.py.
"""
from flask import abort, request, url_for

from turntables import marks as M
from turntables import spell_effects as SE
from turntables import tracker as T
from turntables import world_calendar as wcal
from turntables.combat_rules import to_int

KINDS = {"ill": ("если болезнь была, она прошла", "болезнь", "болезни"), "psn": ("если яд был, он обезврежен", "яд", "яды"),
         "mad": ("если безумие было, оно прошло", "безумие", "безумие"), "lyc": ("если проклятие было, оно снято", "проклятие", "проклятия")}
NONE = {"ill": "болезни нет", "psn": "яда нет", "lyc": "проклятия нет"}          # ответ, если в настройках кампании выбрано «Правду»
SEEK = {"detect-poison-and-disease": ("ill", "psn")}          # заклинания, которые находят недуги рядом
LAY = {"disease": "ill", "poison": "psn"}
LAY_COST = 5
EDGE = "rec-adv:"          # sp метки «Восстановления»: дальше — от чего преимущество («aff:5», «poisoned»)


def install(a):
    app = a.app

    def magic(cid, tkey, st, pub, kinds, notes, gm_notes, snap, by="", who="", level=1, every=False, quiet=False, spell=""):
        """Лечащая магия коснулась героя. st сохраняет вызывающий. every — снимает всё, а не одно; quiet — о скрытом не говорить
        ничего (заклинание и так говорит само за себя). by — ключ заклинателя, who — чем лечили, spell — id заклинания. → True, если что-то снято."""
        open_ = [d for d in SE.DISEASES if T.spell_mark(st, d)] if "ill" in kinds else []
        if open_:                                     # «Поражение» и «Заражение» лежат на существе у всех на виду
            for d in open_:
                T.drop_spell_mark(st, d)
            notes.append(f"{pub}: болезнь прошла.")
            if not every:
                return True
            quiet = True
        ref = tkey.partition(":")[2]
        ch = a.aff_hero(cid, int(ref)) if tkey.startswith("pc:") and ref.isdigit() else None
        if ch is None:
            return bool(open_)
        live = [x for k in kinds for x in a.aff_rows(cid, chid=ch["id"], kind=k)]
        frank = a.aff_knob(cid, "af_cure") == "true"
        known = lambda x: frank and x["kind"] != "mad" or x["stage"] != "hidden" and (x["d"].get("vis") != "hero" or bool(x["d"].get("tv")))
        live.sort(key=lambda x: (not known(x), x["stage"] == "hidden"))
        gone, tough = [], []
        for x in live:
            need, holds = a.AFF_KINDS[x["kind"]].get("need"), a.AFF_KINDS[x["kind"]].get("holds")
            if need and level < need(x) or holds and holds(x, spell):          # слизь аболета после первой минуты: нужна магия 6 круга; бессрочное безумие: «Высшее»
                tough.append(x)
                continue
            gone.append(x)
            if not every:
                break
        tough = tough if not gone or every else []
        for x in tough:                          # о том, чего за столом не знают, — только Мастеру: иначе отказ выдал бы тайну
            (notes if known(x) else gm_notes).append(f"{pub if known(x) else ch['name']}: {KINDS[x['kind']][1]} не поддаётся, нужна магия посильнее"
                                                     + ("." if known(x) else f" — {x['name']}. Игроки об этом не знают."))
        for x in gone:
            spec, was = a.AFF_KINDS[x["kind"]], x["stage"]
            a.aff_cure(x, st, snap, who)
            gm_notes.append(f"{ch['name']}: снято — {x['name']}" + (" (об этом никто не знал)" if was == "hidden" else ""))
            if was == "hidden" and not frank:
                hero = a.aff_hero(cid, int(by[3:])) if by.startswith("pc:") and by[3:].isdigit() else None
                a.gm_hint(cid, "cured", {"ch": ch["id"], "aff": x["id"], "what": x["name"], "kind": x["kind"], "by": hero["id"] if hero else None, "how": who}, snap)
                continue
            left = [("Осталось", f"истощение {st['exhaustion']}, теперь проходит за долгий отдых")] if st.get("exhaustion") and x["kind"] == "ill" else []
            if spec.get("relief"):
                spec["relief"](x, snap)
            else:
                a.hero_notice(cid, ch, spec["gone"], "", left, icon=x["kind"], tone="good", snap=snap)
            if known(x):
                notes.append(f"{pub}: {spec['log']}.")
        if not quiet and not any(known(x) for x in tough) and not any(x["stage"] == "cured" and known(dict(x, stage=x["d"]["back"]["stage"])) for x in gone):
            notes += [f"{pub}: {NONE[k] if frank and k in NONE else KINDS[k][0]}." for k in kinds]
        return bool(gone)

    a.cure_magic = magic

    def cond_lifted(cid, tkey, key, st, snap, how):
        """Магия сняла состояние: с ним уходят метки ядов, которые его держали. С отравлением уходит весь яд —
        остальное (без сознания, паралич) держится, только пока герой отравлен."""
        held = [m for m in st.get("marks") or [] if m.get("cnd") == key and str(m.get("src") or "").startswith(("psn:", "aff:"))]
        psn = {m.get("src") for m in st.get("marks") or [] if m.get("sp") == "aff-psn" or str(m.get("src") or "").startswith("psn:")}
        whole = {m["src"] for m in held if key == "poisoned" and m["src"] in psn}
        mad = {m["src"] for m in st.get("marks") or [] if m.get("sp") == "aff-mad"} & {m["src"] for m in held}          # слепота и есть всё безумие: проходит целиком
        for s in mad:
            x = a.aff_get(int(s[4:]))
            a.aff_cure(x, st, snap, how)
            a.AFF_KINDS["mad"]["relief"](x, snap)
        gone = [m for m in st.get("marks") or [] if m in held or m.get("src") in whole]
        if gone:
            st["marks"] = [m for m in st["marks"] if m not in gone]
            M.drop_linked(st, gone)
        if tkey.startswith("pc:") and tkey[3:].isdigit():
            a.psn_tidy(cid, int(tkey[3:]), st, snap, how)

    a.cond_lifted = cond_lifted

    def sought(cid, actor_key, name, spell_id, snap):
        """«Обнаружение болезней и яда»: Мастеру — у кого что скрыто, игроку сайт не отвечает сам."""
        kinds = SEEK.get(spell_id)
        if not kinds:
            return
        ref = actor_key.partition(":")[2]
        found = [x["id"] for k in kinds for x in a.aff_rows(cid, kind=k)]
        a.gm_hint(cid, "sought", {"by": int(ref) if actor_key.startswith("pc:") and ref.isdigit() else None, "name": name, "affs": found}, snap)

    a.cure_sought = sought

    # ---------------- «Наложение рук»: 5 хитов запаса снимают одну болезнь или один яд ----------------
    def lay_problem(f, res):
        """До записи действия: на болезнь и яд запаса должно уйти хотя бы 5. res — ресурс героя, из которого тратят."""
        if f.get("lay") not in LAY or not res or res.get("key") != "lay_on_hands":
            return ""
        return "" if (to_int(f.get("res_n")) or 1) >= LAY_COST else f"Одна болезнь или один яд — {LAY_COST} хитов запаса."

    def lay_touch(cid, f, actor_key, tkey, st, ctx, pub, notes, gm_notes, snap):
        """Касание паладина. Отравление снимается вместе с ядом."""
        kind = LAY[f.get("lay")]
        if kind == "psn" and any(c.get("key") == "poisoned" for c in st.get("conditions") or []):
            T._remove_condition(st, "poisoned")
            notes.append(f"{pub}: яд обезврежен, отравление снято.")
            magic(cid, tkey, st, pub, (kind,), notes, gm_notes, snap, by=actor_key, who="«Наложение рук»", quiet=True)
            cond_lifted(cid, tkey, "poisoned", st, snap, "«Наложение рук»")
        elif not magic(cid, tkey, st, pub, (kind,), notes, gm_notes, snap, by=actor_key, who="«Наложение рук»") and not tkey.startswith("pc:"):
            notes.append(f"{pub}: {KINDS[kind][0]}.")

    a.lay_problem, a.lay_touch, a.LAY = lay_problem, lay_touch, LAY

    # ---------------- «Восстановление» в простое (turntables/downtime.py) ----------------
    def rest_ills(ch):
        """Что герою даст «Восстановление»: «heal:aff:5» — недуг перестанет мешать лечению, «adv:aff:5» — сутки преимущества на спасброски
        от него, «adv:poisoned» — от отравления без записи в «Недугах». Только то, о чём герой знает, — [(ключ, название)]."""
        heal, adv = [], []
        for k, noun in (("ill", "Болезнь"), ("psn", "Яд")):
            for x in a.aff_rows(ch["campaign_id"], ("shown", "known"), chid=ch["id"], kind=k):
                knows = x["stage"] == "known" and (x["d"].get("tv") or ch["id"] in (x["d"].get("who") or []))
                name = x["name"] if knows else noun
                if a.AFF_KINDS[k]["blocks"](x):
                    heal.append((f"heal:aff:{x['id']}", name))
                adv.append((f"adv:aff:{x['id']}", name))
        st = a.load_char_state(ch["id"])
        held = any(m.get("cnd") == "poisoned" and str(m.get("src") or "").startswith("aff:") for m in st["marks"])
        if not held and any(c["key"] == "poisoned" for c in st["conditions"]):
            adv.append(("adv:poisoned", "Отравление"))
        return heal + adv

    def rest_aff(ch, what):
        """Недуг из ключа «heal:aff:5», если он ещё у героя."""
        ref = what.partition(":aff:")[2]
        x = a.aff_get(int(ref)) if ref.isdigit() else None
        return x if x and x["chid"] == ch["id"] and x["stage"] not in ("cured", "past") else None

    def rest_heal(ch, what, st, snap, gm_notes):
        """«Окончите один эффект, не дающий восстанавливать хиты»: сам недуг остаётся. До отдыха — хиты вернутся уже за эти дни."""
        x = rest_aff(ch, what)
        if x and a.AFF_KINDS[x["kind"]]["blocks"](x):
            snap.row("afflictions", x["id"])
            a.AFF_KINDS[x["kind"]]["unblock"](x, st, a.char_ctx(ch))
            a.aff_put(x)
            gm_notes.append(f"{ch['name']}: {x['name']} больше не мешает лечиться")

    def rest_edge(ch, what, name, st, wt):
        """Сутки преимущества на спасброски от одного недуга: метка до срока, видят хозяин и Мастер. wt — часы мира после простоя."""
        if what != "adv:poisoned" and rest_aff(ch, what) is None:
            return
        M.add(st, "other", f"Преимущество на спасброски: {name}", same=False, sp=EDGE + what[4:], src="rest", eye="own", mins=wcal.DAY, **({"ends": wt + wcal.DAY} if wt is not None else {}))

    def rest_ease(ch, snap):
        """Неделя отдыха: спасброски от болезней и ядов, которые накопились за эти дни, — с преимуществом."""
        t = a.aff_wtime(ch["campaign_id"])
        for k in ("ill", "psn"):
            for x in a.aff_rows(ch["campaign_id"], chid=ch["id"], kind=k):
                if k == "ill" and x["stage"] == "hidden":          # от болезни без симптомов спасбросков нет
                    continue
                if x["d"].get("pend") or x["due"] is not None and t is not None and x["due"] <= t:
                    snap.row("afflictions", x["id"])
                    x["d"]["eased"] = 1
                    a.aff_put(x)

    def rest_adv(x):
        """Преимущество от «Восстановления» на спасбросок от этого недуга: [причина] или []."""
        marks = a.load_char_state(x["chid"])["marks"]
        return ["Восстановление"] if x["d"].get("eased") or any(m.get("sp") == f"{EDGE}aff:{x['id']}" for m in marks) else []

    a.rest_ills, a.rest_heal, a.rest_edge, a.rest_ease, a.rest_adv = rest_ills, rest_heal, rest_edge, rest_ease, rest_adv

    # ---------------- полосы Мастеру ----------------
    def strips(cid):
        out = []
        for hid, _, h in a.gm_hint_rows(cid, "cured"):
            ch, by = a.aff_hero(cid, h["ch"]), a.aff_hero(cid, h["by"]) if h.get("by") else None
            if ch is None:
                continue
            url = url_for("cure_tell", hid=hid)
            acts = [{"label": f"Сказать: {by['name']}", "url": url, "fields": {"to": "by"}, "quiet": True}] if by else []
            what = {"ill": "тайная болезнь прошла", "lyc": "тайное проклятие снято"}.get(h["kind"], "тайный яд обезврежен")
            out.append({"icon": h["kind"], "title": f"{ch['name']}: {what}", "text": f"{h['what']}. {h['how']}. Игроки об этом не знают.",
                        "acts": acts + [{"label": "Сказать всем", "url": url, "fields": {"to": "all"}, "quiet": True},
                                        {"label": "Промолчать", "url": url_for("gm_hint_dismiss", hid=hid)}]})
        for hid, _, h in a.gm_hint_rows(cid, "sought"):
            live = [x for x in (a.aff_get(i) for i in h["affs"]) if x and x["stage"] not in ("cured", "past")]
            rows = [(x, a.aff_hero(cid, x["chid"])) for x in live]
            rows = [(x, ch) for x, ch in rows if ch]
            acts = [{"label": f"Раскрыть: {ch['name']}", "dialog": "aff-dialog", "open": f"reveal:{x['id']}" + (f"|{h['by']}" if h.get("by") else "")} for x, ch in rows[:3]]
            out.append({"icon": "ill", "title": f"{h['name']}: «Обнаружение болезней и яда»",
                        "text": "; ".join(f"{ch['name']} — {x['name']}" for x, ch in rows) + "." if rows else "Среди героев ни болезней, ни ядов. Остальное вокруг решаете вы.",
                        "acts": acts + [{"label": "Готово", "url": url_for("gm_hint_dismiss", hid=hid)}]})
        return out

    a.AFF_STRIPS.append(strips)

    @app.route("/hint/<int:hid>/told", methods=["POST"])
    @a.admin_required
    def cure_tell(hid):
        """«Сказать» о тайной болезни, которая уже прошла: заклинателю карточкой или всем строкой в логе. Названия здесь нет."""
        r, h = a.gm_hint_take(hid, "cured")
        if r is None:
            return {"ok": True}
        cid = r["campaign_id"]
        ch = a.aff_hero(cid, h["ch"]) or abort(404)
        ill = h["kind"] == "ill"
        title, text = ("Болезнь была и прошла", "болезнь была, теперь её нет") if ill else ("Яд был и обезврежен", "яд был, теперь его нет")
        if request.form.get("to") == "all":
            a.log_event(cid, f"✨ {ch['name']}: {text}", kind="info")
            a.hero_notice(cid, ch, title, "", [], icon=h["kind"], tone="good")
        else:
            by = a.aff_hero(cid, h.get("by") or 0) or abort(404)
            a.hero_notice(cid, by, title, "", [(ch["name"], text)], icon=h["kind"], tone="good", about=ch["name"])
        a.gm_hint_close(hid)
        a.bump(cid)
        a.get_db().commit()
        return a.combat_back(cid)
