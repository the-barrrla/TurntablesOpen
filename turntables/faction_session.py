"""Что изменилось за сессию: «Стража: Доверие → Дружба» в итогах сессии на главной, на телевизоре и в титрах.

Берётся только открытое: изменения, которые игроки видели, от первой ступени за сессию к последней. Личные отношения героев и звания тайных
членов сюда не попадают. moves(cid, номер, mine) → [{name, crest, icon, dir, was, word, text}].
Подключение: install(a) после остальных faction_*.py.
"""
import json


def install(a):
    fac = a.fac

    def moves(cid, number, mine=()):
        out = []
        for f in fac.visible(cid, list(mine)):
            seen = [e for e in f.live if e["session_number"] == number and e["shown_at"] and e["show"] != "none" and not e["character_id"]]
            row = {"name": f.face, "crest": f.crest(), "url": ""}
            got = [e for e in seen if e["kind"] == "change"]
            if got or any(e["kind"] == "known" for e in seen):
                ids = [e["id"] for e in seen if e["kind"] in ("change", "known")]
                was, now = f.to(None, True, min(ids)), f.to(None, True, max(ids) + 1)
                w0, w1 = fac.word(was), fac.word(now)
                new = any(e["kind"] == "known" for e in seen)
                if new or was != now:
                    out.append(dict(row, icon="", dir=(now > was) - (now < was), t0=w0[0], t=w1[0], was="" if new or w0 == w1 else w0[1], word=w1[1], text="Новое знакомство" if new else ""))
            for e in seen:
                d = json.loads(e["data"] or "{}") if e["kind"] in ("rank", "plan", "debt") else {}
                if e["kind"] == "rank" or e["kind"] == "debt" or e["kind"] == "plan" and d.get("now", 0) >= d.get("size", 1):
                    out.append(dict(row, icon=fac.looks[e["kind"]][0], dir=0, t0=0, t=0, was="", word="", text=e["why"]))
        return out

    def session(cid, number):
        """Для итогов сессии: смотрящий видит то, что знает сам."""
        return moves(cid, number, () if a.is_spectator() or a.is_admin() else fac.my_heroes(cid))

    def credits(cid, number):
        rows = [[x["name"], f"{x['was']} → {x['word']}" if x["was"] else x["word"] + (", лучше" if x["dir"] > 0 else ", хуже" if x["dir"] < 0 else "") if x["word"] else x["text"]] for x in moves(cid, number)]
        return [{"h": "Фракции", "rows": rows[:14]}] if rows else []

    a.faction_credits = credits
    a.app.jinja_env.globals["faction_moves"] = session
