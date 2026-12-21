"""Поле, фаза 12: погоня.

Погоня — помощник Мастера на поле: дорожка с расстояниями в футах. Мастер выделяет фишки, отмечает беглецов и начинает
погоню; дальше по ходам двигает участников («Ход» — на скорость, «Рывок» — на две скорости), сайт считает Рывки
(бесплатных — 3 + модификатор Телосложения, дальше подсказывает проверку Телосложения Сл 10 — провал даёт истощение),
показывает осложнение по выпавшему к20 (город или дикая местность, своими словами) и расстояния между участниками.
Спасбросок или проверка героя из строки осложнения сразу открывается окном у игрока (разбор строки —
turntables/chase_rules.py, общий с погоней без поля).
Игроки и телевизор видят дорожку — «бегущие фишки» — и последнее осложнение. Бой при этом не меняется: порядок ходов
Мастер ведёт сам (или по инициативе идущего боя).

Состояние погони — в настройках поля (ключ chase). Подключается из turntables/vtt.py: install(a, K).
"""
import json

from flask import request

from . import bestiary, chase_rules

TERRAINS = {"city": "Город", "wild": "Дикая местность"}
# осложнения по к20: 1–10 — строка таблицы, 11–20 — без осложнений (своими словами по таблицам Руководства Мастера)
COMPLICATIONS = {
    "city": [
        "Дорогу перегородила повозка или всадник: Ловкость (Акробатика) Сл 15 — проскочить; провал — препятствие считается 10 футами труднопроходимой местности.",
        "Толпа на пути: Сила (Атлетика) или Ловкость (Акробатика) Сл 10; провал — толпа считается 10 футами труднопроходимой местности.",
        "Впереди витраж, ширма или похожая преграда: спасбросок Силы Сл 10, чтобы проломить и бежать дальше; провал — отскочил и упал ничком.",
        "Лабиринт бочек, ящиков и лотков: Ловкость (Акробатика) или Интеллект Сл 10; провал — 10 футов труднопроходимой местности.",
        "Скользко — дождь, масло или помои: спасбросок Ловкости Сл 10; провал — упал ничком.",
        "Свора собак дерётся за объедки: Ловкость (Акробатика) Сл 10; провал — укус (1к4 колющего) и собаки считаются 5 футами труднопроходимой местности.",
        "Вбежал в уличную драку: Сила (Атлетика), Ловкость (Акробатика) или Харизма (Запугивание) Сл 15; провал — 2к4 дробящего и драка считается 10 футами труднопроходимой местности.",
        "Нищий хватает за одежду: Сила (Атлетика), Ловкость (Акробатика) или Харизма (Запугивание) Сл 10 (брошенная монета — успех без броска); провал — 5 футов труднопроходимой местности.",
        "Ретивый стражник принял за другого: если в этот ход пробежать 20 футов и больше, он бьёт копьём атакой по возможности (+3 к попаданию, 1к6+1 колющего).",
        "Приходится резко свернуть, чтобы не врезаться: спасбросок Ловкости Сл 10; провал — столкновение с чем-то твёрдым, 1к4 дробящего.",
    ],
    "wild": [
        "Путь идёт через густой кустарник: Сила (Атлетика) или Ловкость (Акробатика) Сл 10; провал — 5 футов труднопроходимой местности.",
        "Неровная земля, корни и камни: Ловкость (Акробатика) Сл 10; провал — 10 футов труднопроходимой местности.",
        "Рой насекомых на пути: рой совершает атаку по возможности (+3 к попаданию, 4к4 колющего).",
        "Ручей, овраг или каменная осыпь преграждают дорогу: Сила (Атлетика) или Ловкость (Акробатика) Сл 10; провал — 10 футов труднопроходимой местности.",
        "В лицо летит песок, пепел, снег или пыльца: спасбросок Телосложения Сл 10; провал — ослеплён до конца своего хода, скорость при этом вдвое меньше.",
        "Внезапный обрыв: спасбросок Ловкости Сл 10; провал — падение на 1к4 × 5 футов (1к6 дробящего за каждые 10 футов) и приземление ничком.",
        "Угодил в охотничий силок: спасбросок Ловкости Сл 15; провал — пойман в сеть и опутан.",
        "Попал в стадо перепуганных животных: спасбросок Ловкости Сл 10; провал — помят в давке, 1к4 дробящего и 1к4 колющего.",
        "Рядом заросли бритволиста: спасбросок Ловкости Сл 15 или потратить 10 футов движения, чтобы обойти; провал — 1к10 рубящего.",
        "За бегущим увязалось местное существо — какое, решает Мастер.",
    ],
}
DASH_NOTE = "Рывок сверх бесплатных: проверка Телосложения Сл 10 в конце хода; провал — уровень истощения."
ESCAPE_NOTE = "Уйти: когда беглеца не видит ни один преследователь — его Ловкость (Скрытность) против их пассивного Восприятия (в конце раунда)."
MAX_RUNNERS = 24


def complication(terrain, roll):
    """Строка осложнения по выпавшему к20 или None (11–20 — без осложнений)."""
    rows = COMPLICATIONS.get(terrain) or COMPLICATIONS["city"]
    return rows[roll - 1] if 1 <= roll <= len(rows) else None


def gaps(runners):
    """Участники от первого к последнему с расстоянием до бегущего впереди."""
    order = sorted([r for r in runners if not r.get("out")], key=lambda r: -r["pos"])
    return [dict(r, gap=(order[i - 1]["pos"] - r["pos"]) if i else None) for i, r in enumerate(order)]


def install(a, K):
    app, get_db, jload = a.app, a.get_db, K.jload

    def load(m):
        ch = jload(m["settings"]).get("chase")
        return ch if isinstance(ch, dict) and ch.get("on") and isinstance(ch.get("runners"), list) else None

    def save(m, ch, label):
        st = jload(m["settings"])
        if ch is None:
            st.pop("chase", None)
        else:
            st["chase"] = ch
        get_db().execute("UPDATE campaign_maps SET settings = ? WHERE id = ?", (json.dumps(st, ensure_ascii=False), m["id"]))
        K.write_op(m, "field", [], label=label)

    def con_mod(t, chars):
        """Модификатор Телосложения: герой — из листа, существо — из бестиария; иначе 0."""
        kind, _, ref = t["actor"].partition(":")
        if kind == "pc" and ref.isdigit() and int(ref) in chars:
            return next(((int(ab["score"]) - 10) // 2 for ab in chars[int(ref)]["calc"]["abilities"] if ab["id"] == "con"), 0)
        mon = bestiary.get(t["monster"], get_db()) if t["monster"] else None
        score = (mon or {}).get("con")
        if score is None and isinstance((mon or {}).get("abilities"), dict):
            score = mon["abilities"].get("con")
        try:
            return (int(score) - 10) // 2
        except (TypeError, ValueError):
            return 0

    def view(m, role):
        """Блок погони в состоянии поля: Мастеру — всё, игрокам и телевизору — дорожка без спрятанных фишек."""
        ch = load(m)
        if ch is None:
            return None
        hidden = {r["id"] for r in get_db().execute("SELECT id FROM vtt_tokens WHERE map_id = ? AND hidden = 1", (m["id"],))}
        rs = ch["runners"] if role == "gm" else [r for r in ch["runners"] if r.get("tok") not in hidden]
        out = {"on": True, "round": ch.get("round", 1), "terrain": ch.get("terrain", "city"), "terrain_name": TERRAINS.get(ch.get("terrain"), TERRAINS["city"])}
        if role == "gm":
            out.update(runners=rs, order=[r["id"] for r in gaps(rs)], last=ch.get("last"), notes={"dash": DASH_NOTE, "escape": ESCAPE_NOTE})
        else:
            out["runners"] = [{"id": r["id"], "name": r["name"], "side": r["side"], "pos": r["pos"], "out": bool(r.get("out")), "tok": r.get("tok")} for r in rs]
            last = ch.get("last")
            if last and (last.get("rid") in {r["id"] for r in rs}):
                out["last"] = {"who": last["who"], "text": last["text"], "n": last["n"]}
        return out

    K.chase_view = view

    @app.route("/map/<int:mid>/chase", methods=["POST"])
    @a.admin_required
    def vtt_chase(mid):
        m, c = K.gm_field(mid)
        f, since = request.form, request.form.get("since", type=int)
        act, ch = f.get("action"), load(m)
        if act == "start":
            try:
                ids = [int(i) for i in json.loads(f.get("ids") or "[]")][:MAX_RUNNERS]
                quarry = {int(i) for i in json.loads(f.get("quarry") or "[]")}
            except (ValueError, TypeError):
                ids, quarry = [], set()
            rows = K.token_rows(mid, ids)
            if len(rows) < 2 or not (quarry & set(rows)) or not (set(rows) - quarry):
                return K.fail("Для погони нужны хотя бы один беглец и один преследователь. Выделите фишки и отметьте, кто убегает.")
            gap = max(5, min(2000, f.get("gap", type=int) or 60))
            info = K.actors(m["campaign_id"], "gm")["info"]
            chars = {x["id"]: x for x in a.load_characters("c.campaign_id = ?", (m["campaign_id"],))}
            runners = []
            for n, (tid, t) in enumerate(rows.items(), 1):
                sp = (info.get(t["actor"]) or {}).get("speed") or jload(t["data"]).get("speed") or {"walk": 30}
                runners.append({"id": n, "tok": tid, "name": K.token_name(t), "side": "quarry" if tid in quarry else "pursuer",
                                "pos": gap if tid in quarry else 0, "speed": int(sp.get("walk") or 30), "free": max(0, 3 + con_mod(t, chars)),
                                "dashes": 0, "exh": 0, "out": False, "key": t["actor"] or ""})
            ch = {"on": True, "terrain": f.get("terrain") if f.get("terrain") in TERRAINS else "city", "round": 1, "runners": runners, "last": None}
            save(m, ch, "Погоня началась: " + ", ".join(r["name"] for r in runners if r["side"] == "quarry")[:80] + " убегает")
            return K.done(m, c, since)
        if ch is None:
            return K.fail("Погоня не идёт.", 409, "off")
        if act == "end":
            save(m, None, "Погоня закончена")
            return K.done(m, c, since)
        if act == "round":
            ch["round"] = int(ch.get("round", 1)) + 1
            save(m, ch, f"Погоня: раунд {ch['round']}")
            return K.done(m, c, since)
        if act == "terrain":
            if f.get("terrain") not in TERRAINS:
                return K.fail("Местность погони: город или дикая местность.")
            ch["terrain"] = f.get("terrain")
            save(m, ch, "Погоня: " + TERRAINS[ch["terrain"]].lower())
            return K.done(m, c, since)
        r = next((x for x in ch["runners"] if x["id"] == f.get("id", type=int)), None)
        if r is None:
            return K.fail("Такого участника погони нет.", 409, "gone")
        note = ""
        if act in ("move", "dash"):
            if r.get("out"):
                return K.fail(f"{r['name']} выбыл из погони.", 409, "out")
            ft = f.get("ft", type=int)
            step = ft if ft is not None and -2000 <= ft <= 2000 else r["speed"] * (2 if act == "dash" else 1)
            r["pos"] = max(-100000, min(100000, r["pos"] + step))
            if act == "dash":
                r["dashes"] += 1
                if r["dashes"] > r["free"]:
                    note = DASH_NOTE
            label = f"Погоня: {r['name']} — " + ("рывок" if act == "dash" else "ход") + f", {step:+d} фт."
        elif act == "exh":
            d = f.get("d", type=int)
            if d not in (-1, 1):
                return K.fail("Истощение меняется на один уровень.")
            r["exh"] = max(0, min(6, r.get("exh", 0) + d))
            if r["exh"] >= 5:
                r["out"] = True                       # пятый уровень истощения: скорость 0 — выбывает
                note = f"{r['name']}: пятый уровень истощения, скорость 0, выбывает из погони."
            label = f"Погоня: {r['name']}, истощение {r['exh']}"
        elif act == "out":
            r["out"] = f.get("on") == "1"
            label = f"Погоня: {r['name']} " + ("выбыл" if r["out"] else "снова бежит")
        elif act == "edit":
            for key, lo, hi in (("pos", -100000, 100000), ("speed", 0, 400), ("free", 0, 20), ("dashes", 0, 99)):
                v = f.get(key, type=int)
                if v is not None:
                    r[key] = max(lo, min(hi, v))
            if f.get("side") in ("quarry", "pursuer"):
                r["side"] = f.get("side")
            label = f"Погоня: {r['name']}, правка"
        elif act == "comp":
            roll = f.get("roll", type=int)
            if roll is None or not (1 <= roll <= 20):
                return K.fail("Осложнение: впишите число от 1 до 20.")
            text = complication(ch.get("terrain", "city"), roll) or "Без осложнений."
            ch["last"] = {"rid": r["id"], "who": r["name"], "roll": roll, "text": text, "n": int((ch.get("last") or {}).get("n") or 0) + 1}
            note = text
            if f.get("open") != "0":         # спасбросок или проверка героя — сразу окном у игрока (из вариантов — лучший)
                key = r.get("key")
                if key is None:              # погоня начата до того, как участник запомнил, чья он фишка
                    key = ((K.token_rows(mid, [r["tok"]]) or {}).get(r["tok"]) or {"actor": ""})["actor"] or ""
                asked = chase_rules.open_for_player(a, m["campaign_id"], key, r["name"], text, {"chase_map": m["id"], "chase": r["id"]})
                if asked:
                    ch["last"]["asked"] = asked
                    note = text + " У игрока окно: " + asked + "."
            label = f"Погоня: осложнение у {r['name']} (к20: {roll})"
        else:
            return K.fail("Неизвестное действие.")
        save(m, ch, label)
        return K.done(m, c, since, note=note)
