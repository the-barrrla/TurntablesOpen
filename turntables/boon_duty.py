"""Дары: что сайт делает сам в начале хода и о чём напоминает Мастеру.

- «Благословение затягивающихся ран»: герой с 0 хитов умирает в начале своего хода — сайт стабилизирует его вместо окна
  спасброска от смерти. «Отменить» возвращает и ход, и героя.
- Полосы на ширме Мастера (AFF_STRIPS, templates/_aff_strips.html): дела с кнопкой «Готово» и строки даров, которые
  действуют всё время. Игрокам и телевизору их нет нигде. Полоса нигде не записана, она выводится из самого дара, поэтому
  «Отменить» убирает и её; хранится только «Готово» (boons.noted).

Подключение: install(app_module) после turntables/boons.py.
"""
from flask import abort, g, url_for

from turntables import boons as BN

SICK = 1440            # сколько минут мира кости хитов лечат на максимум после чар живучести


def install(a):
    app, get_db = a.app, a.get_db

    # ---------------------------------------------------------------- стабилизация
    prev_prompts = a.add_turn_prompts

    def steady(row, chars):
        """Дар, который не даёт этому герою умереть в начале хода, или None."""
        ch = chars.get(row["ref_id"]) if row["kind"] == "pc" else None
        x = next((x for x in BN.hero_rows(get_db(), ch["id"]) if x["on"] and x["key"] == "wound"), None) if ch else None
        return (x, ch) if x else (None, None)

    def add_turn_prompts(prompts, row, when, chars, npc_names):
        """Начало хода умирающего с «Благословением затягивающихся ран»: стабилизирован, спасбросок не нужен."""
        x, ch = steady(row, chars) if when == "start" else (None, None)
        if x:
            st, ctx = a.load_char_state(ch["id"]), a.char_ctx(ch)
            if a.tracker.turn_hints(st, ctx, "start")["death"]:
                if g.get("snap_last") is not None:
                    g.snap_last.char(ch["id"])
                st["death"] = {"s": 3, "f": 0}
                a.save_char_state(ch["id"], st)
                why = f"{ch['name']}: стабилизирован. Причина: «{x['name']}»"
                if x["secret"]:             # тайный дар: остальные видят только исход
                    a.log_event(x["campaign_id"], f"{ch['name']}: стабилизирован", "combat")
                    a.log_event(x["campaign_id"], why, "boon", gm_only=True)
                else:
                    a.log_event(x["campaign_id"], why, "combat")
        return prev_prompts(prompts, row, when, chars, npc_names)

    a.add_turn_prompts = add_turn_prompts

    # ---------------------------------------------------------------- полосы Мастера
    def tasks(x, ch):
        """Дело, которое за сайт делает Мастер: (заголовок, текст, кнопки)."""
        if x["noted"]:
            return None
        if x["key"] == "vitality" and x["empty"]:
            if x["used_at"] is not None and x["wt"] is not None and x["wt"] >= x["used_at"] + SICK:
                return None
            return "чары живучести", "Снимите болезнь, если она есть. Сутки каждая кость хитов лечит на максимум.", []
        if x["key"] == "feat" and x["on"] and not BN.picked(x):
            return "новая черта", "В списке игрока только черты без выбора внутри. Другую добавьте в редакторе листа.", \
                [{"label": "Редактор листа", "href": url_for("character_edit", cid=ch["id"])}]
        return None

    def strips(cid):
        """Полосы на ширме: сперва дела, потом одной полосой — дары, которые действуют всё время."""
        out, keep = [], []
        for ch in a.load_characters("c.campaign_id = ?", (cid,)):
            if ch["status"] == "dead":
                continue
            rows = BN.hero_rows(get_db(), ch["id"])
            marks = None
            for x in rows:
                got = tasks(x, ch)
                if got:
                    what, text, acts = got
                    out.append({"icon": "boon", "title": f"{ch['name']}: {what}", "text": text,
                                "acts": acts + [{"label": "Готово", "post": url_for("boon_noted", bid=x["id"]), "main": True}]})
                watch = x["s"].get("watch") if x["on"] else ""
                if watch and x["key"] == "night":          # строка живёт, пока герой невидим от этого дара
                    marks = a.load_char_state(ch["id"]).get("marks") or [] if marks is None else marks
                    watch = watch if any(m.get("sp") == f"boon_{x['id']}" for m in marks) else ""
                if watch:
                    keep.append({"b": f"{ch['name']}: {watch}", "small": x["name"]})
        if keep:
            out.append({"icon": "boon", "title": "Дары: помните за столом", "lines": keep, "acts": []})
        return out

    a.AFF_STRIPS.append(strips)

    @app.post("/boon/<int:bid>/noted")
    @a.admin_required
    def boon_noted(bid):
        """«Готово»: Мастер сделал то, о чём просила полоса."""
        r = get_db().execute("SELECT campaign_id FROM boons WHERE id = ?", (bid,)).fetchone() or abort(404)
        get_db().execute("UPDATE boons SET noted = 1 WHERE id = ?", (bid,))
        a.bump(r["campaign_id"])
        get_db().commit()
        return {"ok": True}
