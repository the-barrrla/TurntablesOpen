"""Метамагия в окне «Действие»: чародей и черта «Адепт метамагии» отмечают вариант, сайт списывает единицы и меняет заклинание.

Платят сначала единицами черты (metamagic_adept: их можно тратить только на метамагию), потом единицами чародейства.
К заклинанию — один вариант; «Усиленное» и «Ищущее» совмещаются с любым.

Что делает сайт сам: «Ускоренное» — бонусным действием; «Непреодолимое» — помеха цели; «Аккуратное» — свои среди целей проходят
спасбросок; «Продлённое» — сроки концентрации, состояния и меток вдвое; «Преобразованное» — вид урона; «Удвоенное» — цена по кругу.
Переброски («Усиленное», «Ищущее»), дальность и компоненты — на стороне игрока, они только попадают в лог.
"""
import re

from werkzeug.datastructures import MultiDict

from turntables import class_options
from turntables import combat_rules as CR
from turntables import dnd_data as D
from turntables import spell_numbers as SN
from turntables import spell_numbers_data as SD

POOLS = ("metamagic_adept", "sorcery")
COST = {"heightened": 3, "quickened": 2, "seeking": 2}       # остальные — 1, «Удвоенное» — круг заклинания
BESIDE = {"empowered", "seeking"}                            # совмещаются с другой метамагией
ELEMENTS = ("acid", "cold", "fire", "lightning", "poison", "thunder")
DAY = 14400                                                  # раундов в сутках: дольше «Продлённое» не держит
# своё заклинание, написанное с нуля: целей больше одной, если в тексте область или счёт существ
MANY = re.compile(r"радиус|конус|кажд\w+ существ|кажд\w+ из \w+ (существ|цел)|линия|куб\w* с|(до|не более|любое число|любое количество|любых) (дв\w+|тр\w+|четыр\w+|пят\w+|шест\w+|дес\w+"
                  r"|любо\w+|нескольк\w+)[^.]{0,25}(существ|цел)|любое (число|количество) (существ|цел)|(два|три|четыре|пять|нескольк\w+) \w*\s?(луч|дротик|существ)|кажд\w+ (луч|дротик)"
                  r"|выбранны\w+ (вами )?существ|существа по вашему выбору|перепрыгива|на (други\w+|нескольк\w+) (цел|существ)", re.I)
ASKS = re.compile(r"спасброс(ок|ка|ке) (Сил|Ловк|Телос|Интел|Мудр|Харизм)")          # заставляет спасаться, а не помогает со спасбросками
DOES = {                                                      # строка под плашками: {n} — модификатор Харизмы, не меньше 1
    "careful": "До {n} своих среди целей сами проходят спасбросок.", "distant": "Дальность вдвое больше, касание — на 30 фт.",
    "empowered": "Можно перебросить до {n} костей урона.", "extended": "Заклинание держится вдвое дольше, но не больше суток.",
    "heightened": "Первый спасбросок одной цели — с помехой.", "quickened": "Заклинание накладывается бонусным действием.", "subtle": "Без слов и жестов.",
    "twinned": "То же заклинание действует и на вторую цель.", "seeking": "Промах этой атаки можно перебросить.", "transmuted": "Урон другого вида.",
}
ITEMS = {o["id"]: o for o in class_options.METAMAGIC}


def known(calc):
    return [k for k in ITEMS if k in ((calc or {}).get("chosen") or {}).get("metamagic", [])]


def cost(key, level):
    return max(1, level) if key == "twinned" else COST.get(key, 1)


def rounds_of(sp):
    return D.concentration_rounds(sp.get("duration")) or 0


def one_creature(sp, n=None):
    """Нацелено ли заклинание только на одно существо и не «на себя» — условие «Удвоенного» (Книга игрока, с. 102).

    Книжные и homebrew — по сверенной таблице целей окна «Действие»: одна цель, кроме вещей, созданий и «одно или два» (spell_numbers_data.TWIN_NO).
    Своё заклинание — по основе, а написанное с нуля — по тексту описания."""
    if (sp.get("range") or "").lower().startswith("на себя") or (n or {}).get("burst") or SN.burst_of(sp.get("id") or ""):          # взрыв заденет и соседей
        return False
    sid = (sp.get("base") if sp.get("own") else sp.get("id")) or ""
    if sid in SN.AUTO and not sid.startswith("own-"):
        return sid in SD.TWIN_YES or sid not in SD.TWIN_NO and SN.aim_kind(sid, SN.AUTO[sid]) == "one"
    text = sp.get("desc") or ""
    return bool(re.search("существ|цел", text, re.I)) and not MANY.search(text)


def fits(sp, nums=None):
    """Какие варианты подходят заклинанию: по его времени, дальности, длительности и тексту."""
    n, text, reach = nums or {}, sp.get("desc") or "", (sp.get("range") or "").lower()
    save, atk = n.get("save") or n.get("burst") or ASKS.search(text), n.get("atk") or re.search(r"атак\w* заклинанием", text)
    dts = {n.get("dt")} | {k for k in ELEMENTS if re.search(rf"урон\w* {CR.DTYPE_IN[k]}|{CR.DTYPE_IN[k]} урон", text)}
    if re.search(r"урон\w* (выбранн|этого|того|соответств)", text):
        dts |= set(ELEMENTS)
    self_ = reach.startswith("на себя")
    out = {"subtle"}
    out |= {"careful", "heightened"} if save else set()
    out |= {"distant"} if reach and not self_ and reach[:1].isdigit() or reach.startswith("касан") else set()
    out |= {"empowered"} if n.get("dmg") or re.search(r"\dк\d", text) and "урон" in text else set()
    out |= {"extended"} if rounds_of(sp) >= 10 else set()
    out |= {"quickened"} if (sp.get("time") or "").lower().startswith("1 действ") else set()
    out |= {"twinned"} if one_creature(sp, n) else set()
    out |= {"seeking"} if atk else set()
    out |= {"transmuted"} if dts & set(ELEMENTS) else set()
    return [k for k in ITEMS if k in out]


def stretch(st, sid, name, src):
    """«Продлённое»: метки, КД и облик этого заклинания у существа держатся вдвое дольше."""
    for m in st.get("marks") or []:
        conc = m.get("conc") or {}
        mine = m.get("src") == src and m.get("sp") == sid or conc.get("src") == src and (conc.get("spell") or "").lower() == name.lower()
        if not mine or (m.get("rounds") or 0) < 10 and not m.get("mins"):
            continue
        if m.get("rounds"):
            m["rounds"] = min(DAY, m["rounds"] * 2)
        if m.get("mins"):
            more = min(1440, m["mins"] * 2) - m["mins"]
            m["mins"] += more
            if m.get("ends") is not None:
                m["ends"] += more
    for e in st.get("ac_effects") or []:
        if e["key"] == sid and (e.get("rounds") or 0) >= 10:
            e["rounds"] = min(DAY, e["rounds"] * 2)


def install(a):
    app = a.app

    def pools(ch, st, ctx=None):
        """[(ключ, название, осталось)] — откуда берутся единицы, в порядке трат."""
        presets = {p[0]: p for p in (ctx.presets if ctx else a.char_ctx(ch).presets)}
        have = {r.get("key"): r["cur"] for r in st["resources"]}
        return [(k, presets[k][1], have.get(k, presets[k][2])) for k in POOLS if k in presets]

    def view(ch):
        """Блок «Метамагия» окна действия или None: {"left", "pools", "cha", "opts": [{key, name, cost, text, beside}]}."""
        keys = known(ch["calc"])
        if not keys:
            return None
        ps = pools(ch, a.load_char_state(ch["id"]))
        return {"left": sum(p[2] for p in ps), "own": next((p[2] for p in ps if p[0] == "metamagic_adept"), 0) if len(ps) > 1 else 0,
                "opts": [{"key": k, "name": ITEMS[k]["name"].replace(" заклинание", ""), "cost": 0 if k == "twinned" else cost(k, 0), "beside": k in BESIDE,
                          "text": DOES[k].format(n=reach_n(ch["calc"]))} for k in keys]}

    def reach_n(calc):
        return max(1, next((D.mod(x["score"]) for x in calc["abilities"] if x["id"] == "cha"), 1))

    def read(cid, opts, f, sp, level, st, ctx):
        """Отмеченная метамагия: {"form": форма с поправками, "keys", "names", "dis", "spare", "ext"} и ошибки; единицы списаны со st."""
        ch, calc = opts["ch"], opts["ch"]["calc"]
        keys = [k for k in dict.fromkeys(f.getlist("mm")) if k in known(calc) and k in fits(sp, a.spell_numbers_cast(sp["id"]))]
        if not keys:
            return None, [], []
        if len([k for k in keys if k not in BESIDE]) > 1:
            return None, ["К одному заклинанию — один вариант метамагии; добавить можно только «Усиленное» и «Ищущее»."], []
        targets = list(dict.fromkeys(f.getlist("target") + f.getlist("boom_t")))          # boom_t — кого задел взрыв
        if "twinned" in keys and len(targets) > 2:
            return None, ["«Удвоенное заклинание» — ровно на две цели."], []
        need, spends = sum(cost(k, level) for k in keys), []
        ps = pools(ch, st, ctx)
        if sum(p[2] for p in ps) < need:
            return None, [f"На метамагию нужно единиц: {need}, осталось {sum(p[2] for p in ps)}."], []
        left = need
        for key, _, cur in ps:
            n = min(cur, left)
            if n:
                spends.append(a.spend_resource(st, ctx, key, n)[0])
                left -= n
        form = MultiDict(f)
        base = rounds_of(sp)
        if "quickened" in keys and form.get("econ") == "action":
            form["econ"] = "bonus"
        if "extended" in keys:
            for field in ("conc_rounds", "cond_rounds"):
                if CR.to_int(form.get(field), 0) == base:          # срок изменили вручную — так и остаётся
                    form[field] = str(min(DAY, base * 2))
        if "transmuted" in keys and f.get("mm_dt") in ELEMENTS:
            swap = lambda dt: CR.DTYPE_RU[f["mm_dt"]] if set(CR.types_all(dt or "")) & set(ELEMENTS) else dt      # noqa: E731
            form["dtype"] = swap(form.get("dtype"))
            form.setlist("part_dt", [swap(x) for x in form.getlist("part_dt")])
        out = {"form": form, "keys": keys, "names": [ITEMS[k]["name"] for k in keys], "ext": "extended" in keys, "dis": "", "spare": []}
        if "careful" in keys:
            pals = [k for k in targets if k.startswith("pc:")] + [k for k in targets if not k.startswith("pc:") and a.reaction_ally(cid, k)]
            out["spare"] = pals[:reach_n(calc)]
        if "heightened" in keys and targets:
            out["dis"] = f.get("mm_high") if f.get("mm_high") in targets else next((k for k in targets if k not in pals_of(cid, targets)), targets[0])
        return out, [], spends

    def pals_of(cid, keys):
        return [k for k in keys if k.startswith("pc:") or a.reaction_ally(cid, k)]

    def tweak(meta):
        """Что метамагия меняет в спасброске каждой цели — для group_save_create."""
        if not meta:
            return None
        out = {k: {"ok": ITEMS["careful"]["name"]} for k in meta["spare"]}
        if meta["dis"]:
            out.setdefault(meta["dis"], {})["dis"] = f"{ITEMS['heightened']['name']}: с помехой"
        return out

    def after(cid, meta, sp, actor_key, actor, keys, names, a_pub, asked, snap, notes):
        """После заклинания: сроки вдвое и строки в лог о том, что сайт сделал. asked — спасброски запрошены."""
        if "distant" in meta["keys"]:
            m = re.match(r"(\d+) фт", sp.get("range") or "")
            notes.append(f"{a_pub}: дальность " + (f"{int(m[1]) * 2} фт" if m else "30 фт вместо касания" if (sp.get("range") or "").lower().startswith("касан") else "вдвое больше") + ".")
        if meta["spare"]:
            notes.append(f"{a_pub}: «{ITEMS['careful']['name']}» — сами проходят спасбросок: " + ", ".join(names.get(k, k) for k in meta["spare"]) + ".")
        if meta["dis"] and not asked:
            notes.append(f"{a_pub}: «{ITEMS['heightened']['name']}» — первый спасбросок с помехой: {names.get(meta['dis'], '')}.")
        if meta["ext"]:
            for key in dict.fromkeys([actor_key, *keys]):
                subj = actor if key == actor_key else a.subject_by_key(key, cid, snap)
                if subj:
                    stretch(subj[0], sp["id"], sp["name"], actor_key)
                    subj[2]()
            notes.append(f"{a_pub}: «{sp['name']}» держится вдвое дольше — {a.marks_mod.left_text(min(DAY, rounds_of(sp) * 2), min(DAY, rounds_of(sp) * 2) // 10)}.")

    def plain(f, meta):
        """Форма для «Как в прошлый раз»: без метамагии заклинание снова идёт действием."""
        if not meta or "quickened" not in meta["keys"]:
            return f
        out = MultiDict(f)
        out["econ"] = "action"
        return out

    a.metamagic_read, a.metamagic_tweak, a.metamagic_after, a.metamagic_plain, a.metamagic_stretch = read, tweak, after, plain, stretch
    a.metamagic_fits = fits
    app.jinja_env.globals["metamagic_view"] = view
    app.jinja_env.globals["metamagic_elements"] = [(k, CR.DTYPE_RU[k]) for k in ELEMENTS]
