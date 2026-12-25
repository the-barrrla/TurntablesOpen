"""Поле, фаза 12: погоня.

Погоня — помощник Мастера на поле: дорожка с расстояниями в футах. Мастер выделяет фишки, отмечает беглецов и начинает
погоню; дальше по ходам двигает участников («Ход» — на скорость, «Рывок» — на две скорости), сайт считает Рывки
(бесплатных — 3 + модификатор Телосложения, дальше подсказывает проверку Телосложения Сл 10 — провал даёт истощение),
показывает осложнение по выпавшему на кости (город, дикая местность или своя таблица Мастера) и расстояния между участниками.
Спасбросок или проверка героя из строки осложнения сразу открывается окном у игрока (turntables/chase_tables.py и
chase_rules.py, общие с погоней без поля).
Игроки и телевизор видят дорожку — «бегущие фишки» — и последнее осложнение. Бой при этом не меняется: порядок ходов
Мастер ведёт сам (или по инициативе идущего боя).

Состояние погони — в настройках поля (ключ chase). Подключается из turntables/vtt.py: install(a, K).
"""
import json

from flask import request

from . import bestiary, chase_rules
from . import rule_nums as RN
from . import speeds as S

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
        "Попал в стадо перепуганных животных: спасбросок Ловкости Сл 10; провал — сбит с ног и помят в давке, 1к4 дробящего и 1к4 колющего.",
        "Рядом заросли бритволиста: спасбросок Ловкости Сл 15 или потратить 10 футов движения, чтобы обойти; провал — 1к10 рубящего.",
        "За бегущим увязалось местное существо — какое, решает Мастер.",
    ],
}
ESCAPE_NOTE = ("Скрыться: в конце раунда, когда походили все, — Ловкость (Скрытность) беглеца против пассивного Восприятия преследователей. "
               "Ближайший преследователь ни разу не терял его из виду — не выйдет. Преимущество: есть где спрятаться, людно или шумно. "
               "Помеха: прятаться негде, безлюдно или тихо, погоню ведёт следопыт, владеющий Выживанием.")
MAX_RUNNERS = 24


def dash_note(n=RN.BOOK):
    return f"Рывок сверх бесплатных: проверка Телосложения Сл {n['dash_dc']} в конце хода; провал — уровень истощения. Его снимет короткий или долгий отдых."


def comp_note(n=RN.BOOK, table=None):
    upto = f"1–{n['chase_comp']}" if n["chase_comp"] > 1 else "1"
    roll = f"к{table['die']} по таблице «{table['name']}», выпавшая строка" if table else f"к20, на {upto} оно"
    return (f"Осложнение: в конце хода участник бросает {roll} достаётся следующему по очереди. Любой из двоих может потратить "
            "вдохновение, чтобы осложнения не было. Участники погони не бьют друг друга атаками по возможности.")


def notes(n=RN.BOOK, table=None):
    """Подсказки Мастеру к погоне с её числами и её таблицей."""
    return {"dash": dash_note(n), "escape": ESCAPE_NOTE, "comp": comp_note(n, table)}


def complication(terrain, roll, limit=10):
    """Строка осложнения по выпавшему к20 или None (больше limit — без осложнений). Свой limit делит строки таблицы поровну."""
    rows = COMPLICATIONS.get(terrain) or COMPLICATIONS["city"]
    return rows[(roll - 1) * len(rows) // limit] if 1 <= roll <= limit else None


def gaps(runners):
    """Участники от первого к последнему с расстоянием до бегущего впереди."""
    order = sorted([r for r in runners if not r.get("out")], key=lambda r: -r["pos"])
    return [dict(r, gap=(order[i - 1]["pos"] - r["pos"]) if i else None) for i, r in enumerate(order)]


def install(a, K):
    from . import chase_tables as CT        # здесь, а не сверху: таблицы случайностей сами берут отсюда COMPLICATIONS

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
        try:
            return (int(mon["ab"][2]) - 10) // 2
        except (TypeError, ValueError, KeyError, IndexError):
            return 0

    def view(m, role):
        """Блок погони в состоянии поля: Мастеру — всё, игрокам и телевизору — дорожка без спрятанных фишек."""
        ch = load(m)
        if ch is None:
            return None
        hidden = {r["id"] for r in get_db().execute("SELECT id FROM vtt_tokens WHERE map_id = ? AND hidden = 1", (m["id"],))}
        rs = ch["runners"] if role == "gm" else [r for r in ch["runners"] if r.get("tok") not in hidden]
        out = {"on": True, "round": ch.get("round", 1), "terrain": ch.get("terrain", "city"), "terrain_name": CT.name(ch), "die": CT.die(ch)}
        if role == "gm":
            out.update(runners=[dict(r, modes=chase_rules.modes(r), pace=chase_rules.pace(r)) for r in rs], order=[r["id"] for r in gaps(rs)], last=ch.get("last"),
                       notes=notes(chase_rules.nums(ch), ch.get("table")),
                       ask=ch.get("ask"), next=chase_rules.next_id(ch, (ch.get("ask") or {}).get("id")))
        else:
            out["runners"] = [{"id": r["id"], "name": r["name"], "side": r["side"], "pos": r["pos"], "out": bool(r.get("out")), "tok": r.get("tok")} for r in rs]
            last = ch.get("last")
            if last and (last.get("rid") in {r["id"] for r in rs}):
                out["last"] = {"who": last["who"], "text": last["text"], "n": last["n"]}
        return out

    K.chase_view = view
    K.chase_own = lambda m: CT.options(get_db(), load(m))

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
            runners, nums = [], a.campaign_rules(m["campaign_id"])["nums"]
            for n, (tid, t) in enumerate(rows.items(), 1):
                sp = (info.get(t["actor"]) or {}).get("speed") or jload(t["data"]).get("speed")
                runners.append({"id": n, "tok": tid, "name": K.token_name(t), "side": "quarry" if tid in quarry else "pursuer",
                                "pos": gap if tid in quarry else 0, **chase_rules.gait(sp, jload(t["move"]).get("mode")), "free": chase_rules.free_dashes(con_mod(t, chars), nums),
                                "dashes": 0, "exh": chase_rules.tired_already(a, t["actor"]), "out": False, "key": t["actor"] or ""})
            where = CT.take(get_db(), f.get("terrain"))
            if where is None:
                return K.fail("Этой таблицы для погони больше нет. Выберите местность заново.", 409, "gone")
            ch = dict({"on": True, "round": 1, "runners": runners, "last": None, "nums": RN.snap(nums)}, **where)
            save(m, ch, "Погоня началась: " + ", ".join(r["name"] for r in runners if r["side"] == "quarry")[:80] + " убегает")
            return K.done(m, c, since)
        if ch is None:
            return K.fail("Погоня не идёт.", 409, "off")
        if act == "end":
            save(m, None, "Погоня закончена")
            return K.done(m, c, since)
        if act == "round":
            ch["round"], ch["ask"] = int(ch.get("round", 1)) + 1, None
            save(m, ch, f"Погоня: раунд {ch['round']}")
            return K.done(m, c, since)
        if act == "terrain":
            where = CT.take(get_db(), f.get("terrain"))
            if where is None:
                return K.fail("Этой таблицы для погони больше нет.", 409, "gone")
            ch.update(where)
            save(m, ch, "Погоня: " + CT.name(ch))
            return K.done(m, c, since)
        r = next((x for x in ch["runners"] if x["id"] == f.get("id", type=int)), None)
        if r is None:
            return K.fail("Такого участника погони нет.", 409, "gone")
        note = ""
        if act in ("move", "dash"):
            if r.get("out"):
                return K.fail(f"{r['name']} выбыл из погони.", 409, "out")
            ft = f.get("ft", type=int)
            step = ft if ft is not None and -2000 <= ft <= 2000 else chase_rules.pace(r) * (2 if act == "dash" else 1)          # истощение 2 и выше — шаг вдвое короче
            r["pos"] = max(-100000, min(100000, r["pos"] + step))
            chase_rules.turn_done(ch, r)
            if act == "dash":
                r["dashes"] += 1
                if r["dashes"] > r["free"]:
                    note = dash_note(chase_rules.nums(ch))
            label = f"Погоня: {r['name']} — " + ("рывок" if act == "dash" else "ход") + f", {step:+d} фт."
        elif act == "mode":
            if not chase_rules.take_mode(r, f.get("mode")):
                return K.fail(f"{r['name']}: такой скорости нет.")
            label = f"Погоня: {r['name']} движется {S.SELF[r['mode']]}, {chase_rules.pace(r)} фт."
        elif act == "exh":
            d = f.get("d", type=int)
            if d not in (-1, 1):
                return K.fail("Истощение меняется на один уровень.")
            limit = chase_rules.nums(ch)["chase_out"]
            chase_rules.tire(a, r, d, limit)
            if d > 0 and r["exh"] >= limit:           # по книге пятый: скорость 0
                note = f"{r['name']}: истощение {r['exh']}, выбывает из погони."
            label = f"Погоня: {r['name']}, истощение {r['exh']}"
        elif act == "out":
            r["out"] = f.get("on") == "1"
            label = f"Погоня: {r['name']} " + ("выбыл" if r["out"] else "снова бежит")
        elif act == "edit":
            for key, lo, hi in (("pos", -100000, 100000), ("speed", 0, 400), ("free", 0, 20), ("dashes", 0, 99)):
                v = f.get(key, type=int)
                if v is not None:
                    r[key] = max(lo, min(hi, v))
                    if key == "speed" and r.get("ways"):
                        r["ways"][r["mode"]] = r[key]
            if f.get("side") in ("quarry", "pursuer"):
                r["side"] = f.get("side")
            label = f"Погоня: {r['name']}, правка"
        elif act == "comp":
            roll, die = f.get("roll", type=int), CT.die(ch)
            if roll is None or not (1 <= roll <= die):
                return K.fail(f"Осложнение: впишите число от 1 до {die}.")

            def key_of(hit):
                if hit.get("key") is not None:
                    return hit["key"]
                # погоня начата до того, как участник запомнил, чья он фишка
                return ((K.token_rows(mid, [hit["tok"]]) or {}).get(hit["tok"]) or {"actor": ""})["actor"] or ""
            # осложнение — следующему по очереди или тому, кого выбрал Мастер (to); спасбросок или проверка героя — сразу окном у игрока
            hit = CT.strike(a, m["campaign_id"], ch, r, roll, f.get("to", type=int), f.get("open") != "0", {"chase_map": m["id"]}, key_of)
            text = ch["last"]["text"]
            note = text if hit is r else f"{hit['name']}. {text}"
            if ch["last"].get("asked"):
                note += " У игрока окно: " + ch["last"]["asked"] + "."
            label = f"Погоня: осложнение, {hit['name']} (к{die}: {roll})"
        else:
            return K.fail("Неизвестное действие.")
        save(m, ch, label)
        return K.done(m, c, since, note=note)
