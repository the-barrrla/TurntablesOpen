"""Что герой выбирает заново после отдыха: строки окна «Что дал отдых» (turntables/rest_day.py, static/rest-day.js).

Строка (Row) знает, у кого она есть (has), что выбрано сейчас (value), как выглядит (view) и как записать выбор (put).
  when: "long" — только после долгого отдыха, "any" — и после короткого;
  need: "day"  — выбор на день: считается невыполненным, пока его не сделали или не нажали «Как вчера»;
        "keep" — действует, пока не сменят: просит сделать выбор, только если его ещё нет, дальше стоит в «Можно сменить»;
        "free" — ничего не просит, всегда в «Можно сменить».
Записанное сразу действует: варианты лежат в листе (choices, наборы — rest_sets.py), владения — в proficiency_choices, свойства
вещей — на самих вещах (daily_tags.py), выпавшие кости — в состоянии героя (tracker: daily, waits).
В памяти окна (rest_days.data["picks"][id строки]) — {"was": что было до отдыха, "ok": сделано, "more": стоит в «Можно сменить», …}.
"""
import json
import re

from werkzeug.datastructures import MultiDict

from turntables import briefs, class_options, classes_data, combat_rules, daily_tags as DT, dnd_data as D, inventory as I, proficiencies as P
from turntables import marks as M, multiclass as MC, tracker as T
from turntables.rest_sets import ELIXIRS

GONE = ("cosmic_omen", "seance_spell", "card_spell", "scribe_scroll")          # к концу долгого отдыха прошло само: выбирают с чистого листа
KIND_RU = {"skill": "Навыки", "tool": "Инструменты", "weapon": "Оружие"}
RINGS, BOOTS, HELMS, FOCUS, ROBES = (re.compile(x, re.I) for x in (
    r"кольц|перстень", r"сапог|ботин|туфл|обув|башмак|сандал", r"шлем|шапк|капюшон|маск|корон|диадем", r"жезл|посох|палочк", r"мантия|роба|ряса"))
HOLD = ("weapon", "armor", "shield", "magic", "gear", "tool", "treasure", "other")          # что можно надеть или держать в руке
MAKE = "new"             # «вещь не из сумки»: заводится новая
INF_CHARGES = {"mind_sharpener": [4, "1к4"], "radiant_weapon": [4, "1к4"], "repulsion_shield": [4, "1к4"], "armor_magical_strength": [6, "1к6"], "spell_refueling_ring": [1, "1"]}
INF_TEXT = {"enhanced_focus": "половинное укрытие не мешает", "mind_sharpener": "реакцией и зарядом — концентрация не потеряна", "repeating_shot": "без перезарядки и боеприпасов",
            "returning_weapon": "после броска возвращается в руку", "radiant_weapon": "светится; реакцией и зарядом ослепляет напавшего", "repulsion_shield": "реакцией и зарядом отталкивает на 15 фт.",
            "spell_refueling_ring": "раз в день возвращает ячейку до 3 круга", "boots_winding_path": "бонусным действием — назад, до 15 фт.", "helm_awareness": "инициатива с преимуществом, врасплох не застать",
            "armor_magical_strength": "заряд: +ИНТ к проверке или спасброску СИЛ, не упасть", "arcane_propulsion": "рукавицы: 1к8 силовым полем, можно метнуть на 20/60 фт."}
RESIST = ("thunder", "radiant", "acid", "necrotic", "fire", "psychic", "force", "cold", "lightning", "poison")


def simple_weapon(i):
    """Простое или воинское оружие; своё, не из справочника, — тоже."""
    w = I.WEAPONS.get(i["data"].get("srd"))
    return i["kind"] == "weapon" and (w is None or w["category"] in ("simple", "martial"))


def plain(i):
    return not i["data"].get("magic") and i["kind"] != "magic"


def named(rx):
    return lambda i: bool(rx.search(i["name"])) and i["kind"] not in ("consumable", "ammo")


SKILLS = {s["id"]: s for s in D.SKILLS}
INF_FITS = {
    "enhanced_focus": named(FOCUS), "enhanced_defense": lambda i: I.is_armor(i) or i["kind"] == "shield", "enhanced_weapon": simple_weapon, "radiant_weapon": simple_weapon,
    "mind_sharpener": lambda i: i["kind"] == "armor" or named(ROBES)(i), "repeating_shot": lambda i: simple_weapon(i) and "ammunition" in (i["data"].get("props") or []),
    "returning_weapon": lambda i: simple_weapon(i) and "thrown" in (i["data"].get("props") or []), "repulsion_shield": lambda i: i["kind"] == "shield",
    "resistant_armor": I.is_armor, "armor_magical_strength": I.is_armor, "arcane_propulsion": I.is_armor,
    "spell_refueling_ring": named(RINGS), "boots_winding_path": named(BOOTS), "helm_awareness": named(HELMS)}
SKILLS = {s["id"]: s for s in D.SKILLS}
GUNS = {k for k, w in I.WEAPONS.items() if w.get("category") == "firearm"}
INF_NEW = {"spell_refueling_ring": "gear", "boots_winding_path": "gear", "helm_awareness": "gear"}          # простое кольцо, сапоги и шлем в сумку обычно не записывают


def bits(kind, i):
    return {"id": str(i["id"]), "n": i["name"], "s": i["summary"], "p": i.get("pic")}


def install(a):
    class Hero:
        """Герой строки: лист, вещи и состояние читаются один раз и только если понадобились."""
        def __init__(self, ch):
            self.ch, self.id, self.data, self.calc = ch, ch["id"], ch["data"], ch["calc"]
            self.classes = [(p.get("cls") or {}).get("id") or "" for p in MC.parts(self.calc)]
            self.mods = {x["id"]: D.mod(x["score"]) for x in self.calc["abilities"]}
            self.prof = self.calc.get("prof_n") or 2
            self._items = self._st = self._away = None

        def lvl(self, cls, feat="", sub=""):
            """Уровень этого класса; у героя с одним классом — его уровень. feat — умение, о котором речь (multiclass.lv)."""
            return MC.sub_lv(self.calc, cls, sub, feat)

        def is_(self, cls, sub="", lvl=1, feat=""):
            return self.lvl(cls, feat, sub) >= lvl

        def tce(self, cls, key):
            return self.is_(cls) and key in ((self.calc.get("chosen") or {}).get("tce_" + cls) or [])

        def own(self, s):
            """(расчёт, лист) глазами класса, который дал набор s: круги заклинаний и книга — его."""
            cid = (self.calc.get("set_of") or {}).get(s)
            return (MC.part(self.calc, cid) or self.calc, MC.view(self.data, cid)) if cid else (self.calc, self.data)

        def feat(self, key):
            return key in (self.calc.get("feat_ids") or [])

        def slot(self, s):
            return (self.calc.get("slots") or {}).get(s)

        def chosen(self, s):
            return ((self.calc.get("chosen") or {}).get(s) or [""])[0]

        @property
        def items(self):
            if self._items is None:
                self._items = [i for i in a.load_items(self.id) if i["qty"] > 0 and not i["data"].get("unid")]
                for i in self._items:
                    i["pic"] = a.item_pic(i["data"])
            return self._items

        @property
        def away(self):
            """Вещи с метками этого героя, которые сейчас не у него: инфузию можно отдать союзнику."""
            if self._away is None:
                rows = [dict(r, data=json.loads(r["data"] or "{}")) for r in a.get_db().execute(
                    "SELECT * FROM items WHERE data LIKE '%\"daily\"%' AND NOT (owner_kind = 'pc' AND owner_id = ?)", (self.id,)).fetchall()]
                self._away = [dict(r, away=1, summary="", pic=None) for r in rows if any(t.get("by") == self.id for t in DT.tags(r["data"]))]
            return self._away

        def tagged(self, prefix):
            """[(вещь, метка)] этого героя, вид которой начинается с prefix, — по порядку, в каком их ставили."""
            out = [(i, t) for i in self.items + self.away for t in DT.tags(i["data"]) if t.get("by") == self.id and t["k"].startswith(prefix)]
            return sorted(out, key=lambda x: x[1].get("at") or 0)

        def has_tag(self, k):
            return next(((i, t) for i, t in self.tagged(k) if t["k"] == k), (None, None))

        def item(self, iid):
            return next((i for i in self.items if str(i["id"]) == str(iid)), None)

        @property
        def st(self):
            if self._st is None:
                self._st = a.load_char_state(self.id)
                T.sync_resources(self._st, a.char_ctx(self.ch))
            return self._st

        def res(self, key):
            """Счётчик героя; на лист его могли ещё не добавить — тогда он полон (как в app.spend_resource)."""
            r = next((r for r in self.st["resources"] if r.get("key") == key), None)
            p = r is None and next((p for p in a.char_ctx(self.ch).presets if p[0] == key), None)
            if p:
                r = {"key": key, "name": p[1], "max": p[2], "cur": 0 if p[3] == "zero" else p[2], "reset": p[3]}
                self.st["resources"].append(r)
            return r

    # ------------------------------------------------------------------ запись
    def save_sheet(h, snap, **kw):
        snap.data(h.id)
        data = a.clean_character_data(dict(h.data, **kw))
        a.get_db().execute("UPDATE characters SET data = ?, updated_at = ?, updated_by = ? WHERE id = ?",
                           (json.dumps(data, ensure_ascii=False), a.now(), a.current_user()["id"], h.id))
        return data

    def choose(h, snap, s, ids):
        save_sheet(h, snap, choices=dict(h.data.get("choices") or {}, **{s: ids}))

    def save_item(i, snap):
        snap.item(i["id"])
        a.get_db().execute("UPDATE items SET qty = ?, data = ? WHERE id = ?", (i["qty"], json.dumps(i["data"], ensure_ascii=False), i["id"]))

    def new_item(h, snap, name, kind, weight, data, like=None):
        db = a.get_db()
        top = like["sort"] if like else db.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (h.id,)).fetchone()[0]
        iid = db.execute("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, 1, ?, ?, ?, ?)",
                         (h.id, name, kind, weight, json.dumps(data, ensure_ascii=False), top, a.now())).lastrowid
        snap._add(f"item:{iid}", None)
        return iid

    def untag(h, snap, k):
        """Снять метку с вещи, у кого бы она ни была; созданная умением вещь исчезает."""
        i, t = h.has_tag(k)
        if i is None:
            return
        if t.get("made"):
            snap.item(i["id"])
            a.get_db().execute("DELETE FROM items WHERE id = ?", (i["id"],))
        else:
            DT.drop(i["data"], h.id, k)
            save_item(i, snap)
        h._items = h._away = None

    def tag(h, snap, i, t):
        """Поставить метку на одну вещь; из стопки (кинжалы ×5) вещь отделяется."""
        untag(h, snap, t["k"])
        i = h.item(i["id"])
        if i is None:
            return "Этой вещи уже нет в сумке."
        order = [x.get("at") or 0 for _i, x in h.tagged("")]
        free = sum(1 for x in h.items if x["data"].get("attuned")) < I.attunement_limit(h.calc, a.campaign_rules(h.ch["campaign_id"])["attune_base"] if h.ch["campaign_id"] else 3)
        t = dict(t, by=h.id, at=max(order, default=0) + 1)
        if i["qty"] > 1:
            snap.item(i["id"])
            a.get_db().execute("UPDATE items SET qty = qty - 1 WHERE id = ?", (i["id"],))
            data = json.loads(json.dumps(i["data"]))
            DT.put(data, t, free)
            new_item(h, snap, i["name"], i["kind"], i["weight"], data, like=i)
        else:
            DT.put(i["data"], t, free)
            save_item(i, snap)
        h._items = h._away = None
        return ""

    def skill_kind(h, sid):
        x = next((x for x in h.calc["skills"] if x["id"] == sid), None)
        return f"{x['ability']}, сейчас {x['bonus']}" if x else ""

    def sheet_kind(set_id, oid, h):
        """Короткий текст варианта: своя краткая строка справочника или описание из набора."""
        key = briefs.key_option(set_id, oid)
        return briefs.text(key, briefs.numbers(h.calc)) or (class_options.OPTIONS[set_id]["by_id"].get(oid) or {}).get("desc") or ""

    # ------------------------------------------------------------------ строки
    class Row:
        k, need, when = "", "day", "long"

        def __init__(self, ident, name, icon, when=None, need=None, has=None, **kw):
            self.id, self.name, self.icon = ident, name, icon
            self.when, self.need = when or self.when, need or self.need
            self._has = has
            self.__dict__.update(kw)

        def has(self, h):
            return bool(self._has(h))

        def value(self, h):
            return ""

        def done(self, h, m):
            """Сделан ли выбор: на день — подтверждён сегодня, до смены — просто есть."""
            return bool(self.value(h)) and bool(m.get("ok") or self.need != "day")

        def view(self, h, m):
            return {}

        def options(self, h, m, part):
            return []

        def put(self, h, m, form, snap):
            return "Такого варианта нет."

        def same(self, h, m, snap):
            """«Как вчера»: то, что действовало до отдыха, остаётся."""
            return "" if self.value(h) else "Вчера выбора не было."

    class Pick(Row):
        """Плитки: вариант из набора."""
        k = "pick"

        def has(self, h):
            return bool(h.slot(self.id))

        def value(self, h):
            return h.chosen(self.id)

        def items(self, h):
            """Варианты, до которых герой дорос."""
            level = h.own(self.id)[0]["level"]
            return [o for o in class_options.OPTIONS[self.id]["items"] if (o.get("req") or {}).get("lvl", 0) <= level]

        def view(self, h, m):
            spec, now = class_options.OPTIONS[self.id], self.value(h)
            on = now if self.done(h, m) else ""
            old = spec["by_id"].get(now if not on else "") or {}
            told = on or now
            return {"set": self.id, "opts": [{"id": o["id"], "n": o["name"], **{k: o[k] for k in ("art", "icon") if o.get(k)}} for o in self.items(h)], "on": on, "was": old.get("id") or "",
                    "s": spec["by_id"][on]["name"] if on else f"Вчера: {old['name']}" if old else self.ask, "note": sheet_kind(self.id, told, h) if told else ""}

        def put(self, h, m, form, snap):
            v = form.get("v")
            if v not in {o["id"] for o in self.items(h)}:
                return "Такого варианта нет."
            if v != self.value(h):
                choose(h, snap, self.id, [v])
            m["ok"] = 1
            return ""

        ask = ""

    class Dice(Row):
        """Выпавшее на костях после отдыха: «Знамение», «Экспериментальный эликсир»."""
        k = "dice"

        def has(self, h):
            r = h.res(self.id)
            return bool(r and r["max"])

        def value(self, h):
            return h.st["daily"].get(self.id)

        def view(self, h, m):
            got, n = [x[0] for x in self.value(h) or []], h.res(self.id)["max"]
            names = {str(i): x for i, x in ELIXIRS.items()} if self.id == "elixir" else {}
            return {"die": self.die, "v": got, "count": n, "names": names, "s": self.ask}

        def put(self, h, m, form, snap):
            n = h.res(self.id)["max"]
            got = [T._int(form.get(f"v{i}"), 0, 0, 999) for i in range(n)]
            if not all(1 <= v <= self.die for v in got):
                return f"Впишите число от 1 до {self.die}." if n == 1 else f"Впишите все {n} числа от 1 до {self.die}."
            snap.char(h.id)
            T.daily_set(h.st, self.id, got)
            h.res(self.id)["cur"] = n
            a.save_char_state(h.id, h.st)
            m["ok"] = 1
            return ""

    class Wait(Row):
        """«Раз в 1к4 долгих отдыха»: сколько ждать, решает кость."""
        k = "dice"

        def has(self, h):
            return h.st["waits"].get(self.id) == 0

        def value(self, h):
            return h.st["waits"].get(self.id)

        def done(self, h, m):
            return bool(m.get("ok"))

        def view(self, h, m):
            n = self.value(h)
            return {"die": T.WAIT_DICE[self.id], "v": [n + 1] if m.get("ok") and n else [], "count": 1, "names": {}, "note": "",
                    "s": (T.wait_label(h.st, self.id)[:1].upper() + T.wait_label(h.st, self.id)[1:] if n else "Умение вернулось") if m.get("ok") else self.ask}

        def put(self, h, m, form, snap):
            v, r = T._int(form.get("v0"), 0, 0, 99), h.res(self.id)
            if not r or not 1 <= v <= T.WAIT_DICE[self.id]:
                return f"Впишите число от 1 до {T.WAIT_DICE[self.id]}."
            snap.char(h.id)
            h.st["waits"][self.id] = 0
            r["cur"] = 0
            T.wait_set(h.st, r, v - 1)          # эта ночь уже позади
            a.save_char_state(h.id, h.st)
            m["ok"] = 1
            return ""

        def same(self, h, m, snap):
            return "Впишите, что выпало."

    class Form(Row):
        """Одна или несколько строк «выбрать из списка». parts → [{"id", "n": подпись, "v", "t": что выбрано, "s": подробность}]."""
        k = "form"

        def parts(self, h, m):
            return []

        def value(self, h):
            got = self.parts(h, {})
            return got if got and all(p["v"] for p in got if not p.get("extra")) else ""

        def view(self, h, m):
            return {"parts": self.parts(h, m), "s": self.ask}

        def after(self, h, m):
            """Выбор записан: строка готова, когда выбраны все её части."""
            h2 = Hero(a.get_character(h.id))
            m["ok"] = 1 if self.value(h2) else 0

    class ItemTag(Form):
        """Одна вещь из сумки, которой умение что-то даёт до следующего выбора."""
        def fit(self, h):
            return [i for i in h.items if self.fits(h, i)]

        def parts(self, h, m):
            i, t = h.has_tag(self.id)
            if i is None and not self.fit(h):
                return []
            return [{"id": "item", "n": self.label, "v": str(i["id"]) if i else "", "t": i["name"] if i else "", "p": i and i["pic"],
                     "s": "сейчас у другого" if i and i.get("away") else self.gives(h, i) if i else ""}]

        def view(self, h, m):
            return dict(super().view(h, m), **({} if self.parts(h, m) else {"none": self.need_text}))

        def gives(self, h, i):
            return ""

        def options(self, h, m, part):
            return [bits("", i) for i in self.fit(h)]

        def put(self, h, m, form, snap):
            i = h.item(form.get("v"))
            if i is None or not self.fits(h, i):
                return "Эта вещь не подходит."
            err = tag(h, snap, i, dict(self.tag(h, i), k=self.id))
            if not err:
                self.after(h, m)
            return err

    class Runes(Form):
        """Рыцарь рун: каждая известная руна — на свой предмет."""
        def known(self, h):
            by = class_options.OPTIONS["rune"]["by_id"]
            return [by[r] for r in (h.calc.get("chosen") or {}).get("rune") or [] if r in by]

        def parts(self, h, m):
            out = []
            for r in self.known(h):
                i, _t = h.has_tag("rune:" + r["id"])
                out.append({"id": r["id"], "n": r["name"], "v": str(i["id"]) if i else "", "t": i["name"] if i else "", "p": i and i["pic"], "s": ""})
            return out

        def options(self, h, m, part):
            busy = {i["id"]: t["n"] for i, t in h.tagged("rune:") if t["k"] != "rune:" + part}
            return [dict(bits("", i), **({"s": f"здесь {busy[i['id']]}", "off": 1} if i["id"] in busy else {})) for i in h.items if i["kind"] in HOLD]

        def put(self, h, m, form, snap):
            r, i = next((x for x in self.known(h) if x["id"] == form.get("part")), None), h.item(form.get("v"))
            if r is None or i is None or i["kind"] not in HOLD:
                return "Эта вещь не подходит."
            if any(t["k"].startswith("rune:") and t["k"] != "rune:" + r["id"] for _i, t in h.tagged("rune:") if _i["id"] == i["id"]):
                return "На этой вещи уже есть руна."
            err = tag(h, snap, i, {"k": "rune:" + r["id"], "n": r["name"]})
            if not err:
                self.after(h, m)
            return err

    class Infusions(Form):
        """Инфузии изобретателя: известных больше, чем можно держать разом; лишняя снимает самую старую."""
        def known(self, h):
            return [i for i in map(classes_data.infusion_info, h.data.get("infusions") or []) if i and i["id"] != "replicate_item"]

        def limit(self, h):
            return sum(v for _, v in (h.calc.get("fx") or {}).get("inf_plus") or []) + (MC.num(h.calc, "artificer", "Инфузии", "items") if h.lvl("artificer", "Инфузии") >= 2 else 0) + (2 if h.is_("artificer", "armorer", 9, "Модификации доспеха") else 0)

        def value(self, h):
            return h.tagged("inf:")

        def parts(self, h, m):
            out = []
            for x in self.known(h):
                i, t = h.has_tag("inf:" + x["id"])
                made = bool(x.get("replicate") or x["id"] == "homunculus")
                p = {"id": x["id"], "n": x["name"], "v": str(i["id"]) if i else "", "t": i["name"] if i else "", "p": i and i["pic"], "clear": 1 if i else 0,
                     "s": ("у другого героя. " if i and i.get("away") else "") + (x["desc"] if not i or made else DT.label(t).partition(": ")[2] or x["desc"])}
                if made:
                    p.update(make="Создать", t=(x.get("item_name") or "Гомункул") if i else "", n=x["name"])
                elif i and t.get("att") and not i["data"].get("attuned"):
                    p["s"] += ". Нужна настройка"
                out.append(p)
                if i and x["id"] == "resistant_armor":
                    out.append({"id": "resist", "n": "От какого урона", "v": t.get("res") or "", "t": (combat_rules.DTYPE_RU.get(t.get("res")) or "").capitalize(), "s": "", "sub": 1})
            return out

        def view(self, h, m):
            n, top = len(h.tagged("inf:")), self.limit(h)
            more = "Две — только на части доспеха. " if h.is_("artificer", "armorer", 9, "Модификации доспеха") else ""
            return {"parts": self.parts(h, m), "s": f"Действует {n} из {top}. {more}" + ("Новая снимет самую старую." if n >= top else ""), "any": 1}

        def options(self, h, m, part):
            if part == "resist":
                return [{"id": t, "n": combat_rules.DTYPE_RU[t].capitalize(), "s": "", "d": t} for t in RESIST]
            fits = INF_FITS.get(part)
            if fits is None:
                return []
            k = "inf:" + part
            out = [bits("", i) for i in h.items if fits(i) and plain(i) and not any(t["k"].startswith("inf:") and t["k"] != k for t in DT.tags(i["data"]))]
            if part in INF_NEW:
                out.append({"id": MAKE, "n": "Вещь не из сумки", "s": "Появится в сумке", "p": None})
            return out

        def tag_of(self, h, x):
            n, by = 2 if h.lvl("artificer", "Инфузии") >= 10 else 1, x["id"]
            t = {"k": "inf:" + by, "n": x["name"], "att": 1 if x.get("attune") is True else 0, "t": INF_TEXT.get(by, ""), "charges": INF_CHARGES.get(by)}
            if by == "enhanced_focus":
                t["sp"] = n
            elif by in ("enhanced_defense", "repulsion_shield"):
                t["ac"] = n if by == "enhanced_defense" else 1
            elif by in ("enhanced_weapon", "repeating_shot", "returning_weapon", "radiant_weapon"):
                t.update(hit=n if by == "enhanced_weapon" else 1, dmg=n if by == "enhanced_weapon" else 1, mag=1)
            elif by == "arcane_propulsion":
                t["spd"] = 5
            return {k: v for k, v in t.items() if v}

        def put(self, h, m, form, snap):
            part, v = form.get("part"), form.get("v") or ""
            if part == "resist":
                i, t = h.has_tag("inf:resistant_armor")
                if i is None or v not in RESIST:
                    return "Такого варианта нет."
                t["res"] = v
                save_item(i, snap)
                m["ok"] = 1
                return ""
            x = next((x for x in self.known(h) if x["id"] == part), None)
            if x is None:
                return "Такого варианта нет."
            k = "inf:" + part
            if not v:                                       # снять
                untag(h, snap, k)
                m["ok"] = 1
                return ""
            made, old = x.get("replicate") or part == "homunculus", h.has_tag(k)[0]
            i = None if made or v == MAKE and part in INF_NEW else h.item(v)
            if not made and v != MAKE and (i is None or str(i["id"]) not in {o["id"] for o in self.options(h, m, part)}):
                return "Эта вещь не подходит."
            if old is None:                                 # больше предела нельзя: уходит самая старая
                on = h.tagged("inf:")
                for _i, t in on[:max(0, len(on) - self.limit(h) + 1)]:
                    untag(h, snap, t["k"])
            if i is not None:
                err = tag(h, snap, i, self.tag_of(h, x))
                if err:
                    return err
            else:
                untag(h, snap, k)
                order = max([t.get("at") or 0 for _i, t in h.tagged("")], default=0) + 1
                if x.get("replicate"):
                    f = replica(x)
                    name, kind, _q, weight, data = I.clean_item(f)
                    data = dict(data, daily=[{"k": k, "n": "Инфузия", "by": h.id, "at": order, "made": 1, "t": "исчезнет, если создать другую"}])
                else:
                    name, kind, weight = ("Сердце гомункула", "treasure", 0) if part == "homunculus" else (x["name"], INF_NEW[part], 1)
                    _n, _k, _q, _w, data = I.clean_item(MultiDict({"name": name, "kind": kind, "magic": "1"}))
                    t = self.tag_of(h, x)
                    DT.put(data, dict({"n": "Инфузия"} if part == "homunculus" else t, k=k, by=h.id, at=order, made=1,
                                      t=INF_TEXT.get(part) or "камень внутри слуги-гомункула", **({"charges": t["charges"]} if t.get("charges") else {})), attune=True)
                new_item(h, snap, name, kind, weight, data)
                h._items = h._away = None
            m["ok"] = 1
            return ""

    def replica(x):
        """Форма вещи-копии: по названию из списка, иначе по карточке справочника."""
        from turntables import magic_items as MI
        f = MI.catalog_form(x["item_name"])
        if not f:
            rec = MI.entry(x.get("card") or "")[1]
            f = MI.form_of(rec) if rec else {"name": x["item_name"], "kind": "magic", "magic": "1", "qty": "1", "notes": x.get("full") or ""}
        return MultiDict([(k, y) for k, v in dict(f, name=x["item_name"]).items() for y in (v if isinstance(v, list) else [v])])

    class Spell(Form):
        """Заклинание, вложенное после отдыха, — набором типа spell."""
        label = "Заклинание"

        def has(self, h):
            return bool(h.slot(self.id)) and (self._has is None or bool(self._has(h)))

        def parts(self, h, m):
            sp = D.SPELLS_BY_ID.get(h.chosen(self.id))
            was = D.SPELLS_BY_ID.get(m.get("was") or "") if not sp else None
            out = [{"id": "spell", "n": self.label, "v": sp["id"] if sp else "", "t": sp["name"] if sp else "", "s": sp_text(sp) if sp else ""}]
            if was and not m.get("ok"):
                out[0]["s"] = f"Вчера: {was['name']}"
            return out

        def options(self, h, m, part):
            pool = [o for o in a.pick_options(self.id, h.slot(self.id), *h.own(self.id), banned=a.campaign_spells_banned(h.ch)) if o.get("level") or D.SPELLS_BY_ID[o["id"]]["level"]]
            now = h.chosen(self.id)
            pool = [D.SPELLS_BY_ID[o["id"]] for o in pool] + ([D.SPELLS_BY_ID[now]] if now in D.SPELLS_BY_ID else [])
            pool = [sp for sp in pool if self.fits is None or self.fits(h, sp)]
            return [{"id": sp["id"], "n": sp["name"], "s": sp_text(sp), "g": f"{sp['level']} круг"} for sp in sorted(pool, key=lambda s: (s["level"], s["name"]))]

        fits = None

        def put(self, h, m, form, snap):
            v = form.get("v")
            if v not in {o["id"] for o in self.options(h, m, "spell")}:
                return "Такого варианта нет."
            err = self.pay(h, m, snap)
            if err:
                return err
            choose(h, snap, self.id, [v])
            m["ok"] = 1
            return ""

        def pay(self, h, m, snap):
            """Сеанс спиритиста тратит свой счётчик: один раз, сколько бы заклинание потом ни меняли."""
            if not self.cost or m.get("paid"):
                return ""
            r = h.res(self.cost)
            if r and r["cur"] < 1:
                return "До долгого отдыха это уже использовано."
            if r:
                snap.char(h.id)
                r["cur"] -= 1
                a.save_char_state(h.id, h.st)
            m["paid"] = 1
            return ""

        cost = ""

        def same(self, h, m, snap):
            return self.put(h, m, {"v": h.chosen(self.id) or m.get("was") or ""}, snap)

    class Several(Form):
        """Выбор своего класса (turntables/class_forge.py) из нескольких мест или из заклинаний: место — строка со списком."""
        need = "keep"

        def has(self, h):
            return bool(h.slot(self.id))

        def now(self, h):
            return list((h.calc.get("chosen") or {}).get(self.id) or [])

        def parts(self, h, m):
            spec, got, n = class_options.OPTIONS[self.id], self.now(h), h.slot(self.id)["n"] or 0
            by = D.SPELLS_BY_ID if spec["type"] == "spell" else SKILLS if spec["type"] == "skill" else spec["by_id"]
            word = "Навык" if by is SKILLS else "Вариант" if by is not D.SPELLS_BY_ID else "Заговор" if spec.get("level") == 0 else "Заклинание"
            out = []
            for i in range(n):
                x = by.get(got[i]) if i < len(got) else None
                out.append({"id": str(i), "n": word + (f" {i + 1}" if n > 1 else ""), "v": x["id"] if x else "", "t": x["name"] if x else "",
                            "s": "" if not x else sp_text(x) if by is D.SPELLS_BY_ID else skill_kind(h, x["id"]) if by is SKILLS else sheet_kind(self.id, x["id"], h), "off": 1 if i > len(got) else 0})
            return out

        def options(self, h, m, part):
            got, i = self.now(h), int(part) if str(part).isdigit() else 99
            if i > len(got) or i >= (h.slot(self.id)["n"] or 0):
                return []
            busy = {x for n, x in enumerate(got) if n != i}
            if class_options.OPTIONS[self.id]["type"] == "skill":          # навыки по порядку списка; нынешний — среди них
                ids = {o["id"] for o in a.pick_options(self.id, h.slot(self.id), *h.own(self.id))} | set(got[i:i + 1])
                return [{"id": k, "n": s["name"], "s": skill_kind(h, k)} for k, s in SKILLS.items() if k in ids - busy]
            if class_options.OPTIONS[self.id]["type"] != "spell":
                return [{"id": o["id"], "n": o["name"], "s": sheet_kind(self.id, o["id"], h)} for o in Pick.items(self, h) if o["id"] not in busy]
            ids = {o["id"] for o in a.pick_options(self.id, h.slot(self.id), *h.own(self.id), banned=a.campaign_spells_banned(h.ch))} | set(got[i:i + 1])
            pool = sorted((D.SPELLS_BY_ID[x] for x in ids - busy if x in D.SPELLS_BY_ID), key=lambda s: (s["level"], s["name"]))
            return [{"id": s["id"], "n": s["name"], "s": sp_text(s), "g": f"{s['level']} круг" if s["level"] else "Заговоры"} for s in pool]

        def put(self, h, m, form, snap):
            part, v = form.get("part"), form.get("v")
            if v not in {o["id"] for o in self.options(h, m, part)}:
                return "Такого варианта нет."
            got = self.now(h)
            got[int(part):int(part) + 1] = [v]
            choose(h, snap, self.id, got)
            self.after(h, m)
            return ""

    class Stored(Spell):
        """«Хранилище заклинаний» изобретателя: предмет и заклинание в нём."""
        def fit(self, h):
            return [i for i in h.items if simple_weapon(i) or named(FOCUS)(i) or i["kind"] == "tool"]

        def parts(self, h, m):
            i, _t = h.has_tag("spell_storing")
            return [{"id": "item", "n": "Предмет", "v": str(i["id"]) if i else "", "t": i["name"] if i else "", "p": i and i["pic"], "s": "сейчас у другого" if i and i.get("away") else ""}] + super().parts(h, m)

        def options(self, h, m, part):
            return [bits("", i) for i in self.fit(h)] if part == "item" else super().options(h, m, part)

        def put(self, h, m, form, snap):
            part, v = form.get("part"), form.get("v")
            i, _t = h.has_tag("spell_storing")
            sp = D.SPELLS_BY_ID.get(h.chosen(self.id))
            if part == "item":
                i = next((x for x in self.fit(h) if str(x["id"]) == v), None)
                if i is None:
                    return "Эта вещь не подходит."
            else:
                if v not in {o["id"] for o in self.options(h, m, "spell")}:
                    return "Такого варианта нет."
                sp = D.SPELLS_BY_ID[v]
                choose(h, snap, self.id, [v])
            if i is not None and not i.get("away"):
                err = tag(h, snap, i, {"k": "spell_storing", "n": "Хранилище", "t": f"«{sp['name']}»" if sp else "заклинание не выбрано"})
                if err:
                    return err
            m["ok"] = 1 if i is not None and sp else 0
            return ""

    class Swap(Form):
        """«Формулы заговоров» волшебника: один заговор на другой."""
        def value(self, h):
            return "x"

        def parts(self, h, m):
            old = D.SPELLS_BY_ID.get(m.get("from") or "")
            if m.get("ok"):
                return []
            return [{"id": "from", "n": "Что заменить", "v": old["id"] if old else "", "t": old["name"] if old else "", "s": ""},
                    {"id": "to", "n": "На что", "v": "", "t": "", "s": "", "off": 0 if old else 1}]

        def view(self, h, m):
            new, old = D.SPELLS_BY_ID.get(m.get("to") or ""), D.SPELLS_BY_ID.get(m.get("from") or "")
            return {"parts": self.parts(h, m), "s": f"{old['name']} → {new['name']}" if m.get("ok") and new and old else self.ask, "final": 1 if m.get("ok") else 0}

        def options(self, h, m, part):
            own = [i for i in MC.view(h.data, "wizard").get("spell_ids") or [] if (D.SPELLS_BY_ID.get(i) or {"level": 1})["level"] == 0]
            if part == "from":
                pool = [D.SPELLS_BY_ID[i] for i in own if "wizard" in D.SPELLS_BY_ID[i]["classes"]]
            else:
                ban, known = a.campaign_spells_banned(h.ch), {s["id"] for s in h.calc["spells"]} | set(own)
                pool = [s for s in D.SPELLS if s["level"] == 0 and "wizard" in s["classes"] and s["id"] not in known and s["id"] not in ban]
            return [{"id": s["id"], "n": s["name"], "s": sp_text(s)} for s in sorted(pool, key=lambda s: s["name"])]

        def put(self, h, m, form, snap):
            part, v = form.get("part"), form.get("v")
            if m.get("ok") or part not in ("from", "to") or v not in {o["id"] for o in self.options(h, m, part)}:
                return "Такого варианта нет."
            if part == "to" and not m.get("from"):
                return "Сначала выберите, что заменить."
            m[part] = v
            if part == "to":
                new = lambda ids: [v if i == m["from"] else i for i in ids or []]          # noqa: E731
                by = h.data.get("spells_by")
                if by:                      # мультикласс: заговор меняет только волшебник, тот же заговор другого класса остаётся
                    by = dict(by, wizard=new(by.get("wizard")))
                    save_sheet(h, snap, spells_by=by, spell_ids=list(dict.fromkeys(i for v in by.values() for i in v)))
                else:
                    save_sheet(h, snap, spell_ids=new(h.data.get("spell_ids")))
                m["ok"] = 1
            return ""

    class Prof(Form):
        """Владение до следующего отдыха: «Шёпот мёртвых», транс эльфов, астральное знание гитъянки."""
        def found(self, h):
            if "profs" not in h.__dict__:
                h.profs = P.resolve(h.data)
            return [c for c in h.profs["choices"] if c["id"].endswith(self.ends)]

        def has(self, h):
            return bool(self.found(h))

        def parts(self, h, m):
            known, out = P.index(), []
            for c in self.found(h):
                kinds = {known[x]["kind"] for x in c["pool"]}
                word = "Навык" if kinds == {"skill"} else "Навык или инструмент" if "skill" in kinds else "Оружие или инструмент"
                for n in range(c["n"]):
                    v = c["selected"][n] if n < len(c["selected"]) else ""
                    out.append({"id": f"{c['id']}|{n}", "n": word + (f" {n + 1}" if c["n"] > 1 else ""), "v": v, "t": known[v]["name"] if v else "", "s": "",
                                "off": 1 if n > len(c["selected"]) else 0})
            return out

        def split(self, h, part):
            ident, _x, n = (part or "").rpartition("|")
            return next((c for c in self.found(h) if c["id"] == ident), None), int(n) if n.isdigit() else 0

        def options(self, h, m, part):
            c, n = self.split(h, part)
            if c is None or n >= c["n"]:
                return []
            known, now = P.index(), c["selected"][n] if n < len(c["selected"]) else ""
            owned = set(h.profs["owned"]) | {r["id"] for g in (h.calc.get("proficiencies") or {}).get("groups") or [] for r in g["items"]}
            pool = [known[x] for x in c["pool"] if x == now or x not in owned]
            return [{"id": r["id"], "n": r["name"], "s": "", "g": KIND_RU.get(r["kind"], "")} for r in sorted(pool, key=lambda r: (list(KIND_RU).index(r["kind"]), r["name"]))]

        def put(self, h, m, form, snap):
            (c, n), v = self.split(h, form.get("part")), form.get("v")
            if c is None or v not in {o["id"] for o in self.options(h, m, form.get("part"))}:
                return "Такого варианта нет."
            got = list(c["selected"])
            got[n:n + 1] = [v]
            save_sheet(h, snap, proficiency_choices=dict(h.data.get("proficiency_choices") or {}, **{c["id"]: got}))
            self.after(h, m)
            return ""

    class Allies(Row):
        """«Небесное сопротивление»: временные хиты союзникам, до пяти."""
        k, top = "many", 5

        def people(self, h):
            return [c for c in a.load_characters("c.campaign_id = ? AND c.status = 'alive'", (h.ch["campaign_id"],)) if c["id"] != h.id and not c.get("unknown")]

        def has(self, h):
            return h.is_("warlock", "celestial", 10, "Небесное сопротивление") and bool(self.people(h))

        def amount(self, h):
            return max(0, h.lvl("warlock", "Небесное сопротивление", "celestial") // 2 + h.mods["cha"])

        def done(self, h, m):
            return bool(m.get("ok"))

        def view(self, h, m):
            got = m.get("to") or []
            who = [{"id": str(c["id"]), "n": c["name"], "av": a.url_for("portrait_file", name=c["portrait"]) if c["portrait"] else "", "on": 1 if not m.get("ok") or c["id"] in got else 0} for c in self.people(h)]
            for x in who[self.top:]:
                x["on"] = 0 if not m.get("ok") else x["on"]
            return {"who": who, "top": self.top, "s": f"По {self.amount(h)} временных хитов" + (": " + ", ".join(x["n"] for x in who if x["on"]) if m.get("ok") else f", до {self.top} союзников"), "final": 1 if m.get("ok") else 0}

        def put(self, h, m, form, snap):
            ids = set(form.getlist("to")) if hasattr(form, "getlist") else set()
            got = [c for c in self.people(h) if str(c["id"]) in ids]
            if m.get("ok") or not got or len(got) > self.top:
                return f"Отметьте от 1 до {self.top} союзников."
            for c in got:
                snap.char(c["id"])
                st = a.load_char_state(c["id"])
                st["temp"] = max(st["temp"], self.amount(h))
                a.save_char_state(c["id"], st)
            m.update(ok=1, to=[c["id"] for c in got])
            a.log_event(h.ch["campaign_id"], f"{h.ch['name']}: «Небесное сопротивление» — по {self.amount(h)} временных хитов: " + ", ".join(c["name"] for c in got), kind="track")
            return ""

        def same(self, h, m, snap):
            return "Отметьте союзников."

    def sp_text(sp):
        return sp["school"] + (f". {sp['summary']}" if sp.get("summary") else "")

    one_action = lambda h, sp: sp["time"].startswith("1 действие")          # noqa: E731
    forge = lambda h, i: {"n": "Благословение кузницы", "mag": 1, **({"ac": 1} if i["kind"] == "armor" else {"hit": 1, "dmg": 1})}          # noqa: E731
    skilled = lambda h, i: simple_weapon(i) and I.item_proficient(i["data"], h.calc)          # noqa: E731
    prop = lambda i, *names: any(n in (i["data"].get("props") or []) for n in names)          # noqa: E731

    ROWS = [
        # кости на день
        Dice("portent", "Знамение", "u-dice", die=20, ask="Этими числами заменяют любые броски до следующего долгого отдыха"),
        Dice("elixir", "Экспериментальный эликсир", "u-potion", die=6, ask="Что получилось в склянке, решает кость"),
        Wait("limited_wish", "Ограниченное желание", "u-hourglass", ask="Через сколько долгих отдыхов вернётся"),
        Wait("necrotic_husk", "Омертвевшая оболочка", "u-hourglass", ask="Через сколько долгих отдыхов вернётся"),
        # плитки
        Pick("lunar_phase", "Фаза луны", "u-moon"),
        Pick("cosmic_omen", "Космическое знамение", "u-sun", ask="Кость чётная — благо, нечётная — горе"),
        Pick("beast_soul", "Звериная душа", "u-footprints", when="any"),
        Pick("planar_adapt", "Планарная адаптация", "u-shield", ask="Сопротивление до следующего долгого отдыха"),
        Pick("fiend_resist", "Устойчивость исчадия", "u-shield", when="any", need="keep", ask="Сопротивление одному виду урона"),
        Pick("armor_model", "Модель доспеха", "u-shield", when="any", need="keep"),
        Pick("primal_companion", "Первичный спутник", "u-footprints", need="keep"),
        Pick("fey_season", "Время года", "u-clover", need="keep"),
        # вещи
        ItemTag("hex", "Проклятый воитель", "u-combat", label="Оружие", ask="Это оружие бьёт с Харизмой", has=lambda h: h.is_("warlock", "hexblade", 1, "Проклятый воитель"),
                fits=lambda h, i: skilled(h, i) and not prop(i, "two_handed"), tag=lambda h, i: {"n": "Проклятый воитель", "ab": "cha", "t": "бьёт с Харизмой"},
                need_text="Нужно оружие без свойства «двуручное», которым вы владеете"),
        ItemTag("forge", "Благословение кузницы", "u-wrench", label="Оружие или доспех", ask="+1 к КД доспеха или к атаке и урону оружия", has=lambda h: h.is_("cleric", "forge", 1, "Благословение кузницы"),
                fits=lambda h, i: plain(i) and (I.is_armor(i) or simple_weapon(i)), tag=forge, gives=lambda h, i: "+1 к КД" if i["kind"] == "armor" else "+1 к атаке и урону",
                need_text="Нужен обычный, не магический, доспех или оружие в сумке"),
        ItemTag("dedicated", "Выбранное оружие", "u-combat", when="any", need="free", label="Оружие", ask="Считается оружием монаха", has=lambda h: h.tce("monk", "dedicated_weapon"),
                fits=lambda h, i: skilled(h, i) and not prop(i, "heavy", "special"), tag=lambda h, i: {"n": "Выбранное оружие", "monk": 1, "t": "оружие монаха"},
                need_text="Нужно простое или воинское оружие, которым вы владеете, не тяжёлое"),
        ItemTag("arcane_firearm", "Мистическое огнестрельное оружие", "u-magic", need="keep", label="Жезл, посох или палочка", ask="+1к8 к одному броску урона заклинания изобретателя",
                has=lambda h: h.is_("artificer", "artillerist", 5, "Мистическое огнестрельное оружие"), fits=lambda h, i: named(FOCUS)(i), tag=lambda h, i: {"n": "Мистическое огнестрельное оружие", "t": "+1к8 к урону заклинания"},
                need_text="Нужен жезл, посох или палочка в сумке"),
        Runes("runes", "Руны", "u-magic", ask="Каждая руна — на свой предмет", has=lambda h: h.slot("rune") and h.chosen("rune")),
        ItemTag("rune_shaper", "Ваятель рун", "u-magic", label="Предмет с рунами", ask="Пока он при вас, работают заклинания рун", has=lambda h: h.feat("rune_shaper"),
                fits=lambda h, i: plain(i) and i["kind"] in HOLD, tag=lambda h, i: {"n": "Руны великанов", "t": "заклинания рун, пока предмет при вас"}, need_text="Нужна обычная, не магическая, вещь в сумке"),
        Infusions("infusions", "Инфузии", "u-gear", need="keep", ask="", has=lambda h: h.is_("artificer", "", 2, "Инфузии") and any(i != "replicate_item" for i in h.data.get("infusions") or [])),
        Stored("stored_spell", "Хранилище заклинаний", "u-gem", need="keep", ask="Заклинание 1–2 круга, которое наложит любой, кто держит предмет", fits=one_action),
        # заклинания
        Spell("seance_spell", "Спиритический сеанс", "u-spell", when="any", need="day", ask="Ритуал во время отдыха: заклинание до следующего долгого отдыха", cost="seance",
              has=lambda h: h.chosen("seance_spell") or (h.res("seance") or {"cur": 0})["cur"] > 0, fits=lambda h, sp: sp["level"] <= h.prof),
        Spell("card_spell", "Туз в рукаве", "u-layers", ask="Карта хранит заклинание 8 часов", fits=lambda h, sp: one_action(h, sp) and any(c in sp["classes"] for c in h.classes)),
        Spell("scribe_scroll", "Мастер скриптория", "u-scroll", ask="Свиток из своей книги: действует как ячейкой на круг выше"),
        Swap("cantrip_formulas", "Формулы заговоров", "u-book", need="free", ask="Можно заменить один заговор", has=lambda h: h.tce("wizard", "cantrip_formulas")),
        # владения
        Prof("whispers", "Шёпот мёртвых", "u-skull", when="any", need="keep", ask="Владение, пока не смените", ends=(":whispers",)),
        Prof("astral", "Астральное знание", "u-swirl", ask="Владение до следующего долгого отдыха", ends=("githyanki-mpmm:skills_astral", "githyanki-mpmm:astral")),
        Prof("trance", "Транс", "u-moon", ask="Владение до следующего долгого отдыха", ends=(":trance", ":skills_trance")),
        # союзники
        Allies("celestial", "Небесное сопротивление", "u-heart", when="any"),
    ]

    def tag_for(t, i):
        """Свойства вещи от умения; top — бонус не складывается со своим бонусом вещи, действует больший («Гаал’шаарат»)."""
        own = int(i["data"].get("magic_bonus") or 0) if t.get("top") and i["data"].get("magic") else 0
        return {k: v for k, v in dict(t["tag"], n=t["name"], **{k: max(0, t["tag"][k] - own) for k in ("hit", "dmg") if own and t["tag"].get(k)}).items() if v}

    # какая вещь годится умению с fx.tags
    FITS = {"weapon": lambda h, i: simple_weapon(i), "melee": lambda h, i: simple_weapon(i) and not i["data"].get("ranged"),
            "ranged": lambda h, i: simple_weapon(i) and bool(i["data"].get("ranged")), "plain_weapon": lambda h, i: plain(i) and simple_weapon(i),
            "blade": lambda h, i: simple_weapon(i) and not i["data"].get("ranged") and (i["data"].get("dtype") or "") in ("колющий", "рубящий"), "gun": lambda h, i: simple_weapon(i) and i["data"].get("srd") in GUNS,
            "armor": lambda h, i: I.is_armor(i), "any": lambda h, i: i["kind"] in HOLD}

    def rows_of(h):
        """Строки этого героя: книжные и выборы своих классов, которые можно менять после отдыха (spec["again"], с уровня again_lvl; forge_rules.AGAIN);
        вещь, которой умение даёт свойства (fx.tags: {"key", "name", "icon", "label", "ask", "fits", "tag", "need_text"})."""
        own = [ItemTag(t["key"], t["name"], t.get("icon") or "u-combat", need="keep", label=t.get("label") or "Оружие", ask=t.get("ask") or "", has=lambda h: True,
                       fits=lambda h, i, t=t: FITS[t["fits"]](h, i), tag=lambda h, i, t=t: tag_for(t, i), need_text=t.get("need_text") or "Подходящей вещи в сумке нет",
                       gives=lambda h, i, t=t: DT.label(dict(tag_for(t, i), n="")).lstrip(": "))
               for t in (h.calc.get("fx") or {}).get("tags") or []]
        for s, slot in (h.calc.get("slots") or {}).items():
            spec = class_options.OPTIONS.get(s) or {}
            if spec.get("again") and h.own(s)[0]["level"] >= spec.get("again_lvl", 1):
                one = spec["type"] == "opt" and slot["n"] == 1
                own.append((Pick if one else Several)(s, spec["name"], "u-spell" if spec["type"] == "spell" else "u-feature", when=spec["again"], need="keep",
                                                      ask=spec.get("again_ask") or "Выбор действует, пока его не сменят"))
        return ROWS + own

    # ------------------------------------------------------------------ для окна (rest_day.py)
    def expire(ch, snap):
        """Конец долгого отдыха: что держалось до него, прошло. → (герой, {набор: что было})."""
        was = {s: ((ch["calc"].get("chosen") or {}).get(s) or [""])[0] for s in GONE}
        was = {k: v for k, v in was.items() if v}
        if was:
            snap.data(ch["id"])
            left = {k: v for k, v in (ch["data"].get("choices") or {}).items() if k not in was}
            data = a.clean_character_data(dict(ch["data"], choices=left))
            a.get_db().execute("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(data, ensure_ascii=False), ch["id"]))
            ch = a.get_character(ch["id"])
        return ch, was

    def start(ch, kind, was=()):
        """Строки нового окна: {id: память}. kind — short | long."""
        h, out = Hero(ch), {}
        for r in rows_of(h):
            if (kind == "long" or r.when == "any") and r.has(h):
                now = bool(r.value(h))
                more = r.need == "free" or r.need == "keep" and now
                if r.need == "keep" and not now and r.k == "form" and getattr(r, "need_text", "") and not r.parts(h, {}):
                    more = True                 # подходящей вещи нет: напоминание без счёта
                out[r.id] = {"was": dict(was or {}).get(r.id) or (r.value(h) if r.k == "pick" else ""), **({"more": 1} if more else {})}
        return out

    def views(ch, picks):
        """Строки окна: сначала «На сегодня», потом «Можно сменить» (more)."""
        h, out = Hero(ch), []
        for r in rows_of(h):
            m = picks.get(r.id)
            if m is None or not (r.has(h) or m.get("ok")):
                continue
            v = dict({"k": r.k, "id": r.id, "i": r.icon, "n": r.name}, **r.view(h, m))
            if m.get("more"):
                v.update(more=1, **({"ok": 1} if m.get("ok") else {}))
            elif r.done(h, m) or v.get("none"):
                v["ok"] = 1 if not v.get("none") else 0
                if v.get("none"):
                    v["idle"] = 1             # выбирать не из чего: строка объясняет, что нужно, и не считается
            elif r.need == "day" and r.k == "form" and (r.value(h) or m.get("was")):
                v["same"] = 1
            out.append(v)
        return out

    def asks(ch, picks):
        """Открывать ли окно после короткого отдыха: есть невыбранное или то, что меняют именно на отдыхе («free» — не повод)."""
        need = {r.id: r.need for r in rows_of(Hero(ch))}
        return any(need[v["id"]] != "free" and not v.get("idle") for v in views(ch, picks))

    def put(ch, picks, form, snap):
        h, ident = Hero(ch), form.get("row") or ""
        r, m = next((r for r in rows_of(h) if r.id == ident), None), picks.get(ident)
        if r is None or m is None:
            return "Этого выбора уже нет.", ""
        if not r.has(h) and not m.get("ok"):
            return "Этого выбора уже нет.", ""
        error = r.same(h, m, snap) if form.get("same") else r.put(h, m, form, snap)
        if not error and form.get("same"):
            m["ok"] = 1
        if error:
            return error, ""
        h = Hero(a.get_character(ch["id"]))
        v = r.view(h, m)
        said = v.get("s") if r.k in ("pick", "many") else ", ".join(p["t"] for p in v.get("parts") or [] if p["t"]) or ", ".join(str((v.get("names") or {}).get(str(x), x)) for x in v.get("v") or [])
        return "", f"{r.name.lower()} — {said}" if said else r.name.lower()

    def options(ch, picks, row, part):
        h, m = Hero(ch), picks.get(row)
        r = next((r for r in rows_of(h) if r.id == row), None)
        return r.options(h, m, part) if r and m is not None else []

    def resilience(ch, st, group=()):
        """«Небесное сопротивление»: временные хиты после любого отдыха даются сами — себе и тем, кто отдыхал вместе (group). → сколько."""
        n = 0
        for who in [ch] + [x for x in group if x["id"] != ch["id"]]:
            for t in ((who["calc"] or {}).get("fx") or {}).get("trigger") or ():
                if t.get("on") == "rested" and t.get("temp") and (who is ch or ch["id"] in [x["id"] for x in group if x["id"] != who["id"]][:t["most"]]):
                    n = max(n, int(t["temp" if who is ch else "ally"]))
        if n > st["temp"]:
            st["temp"] = n
            return n
        return 0

    def morning(ch, st):
        """«Умиротворение» монаха открытой ладони: «Убежище» на себя после долгого отдыха — метка до следующего. → строка окна или None."""
        h = Hero(ch)
        t = next((t for t in ((ch["calc"] or {}).get("fx") or {}).get("trigger") or () if t.get("on") == "rested" and t.get("do") == "refill"), None)
        r = a.subclass_triggers._res(st, a.char_ctx(ch), t["res"]) if t else None
        if r and not r["cur"]:          # «Друг смерти»: безделушек души нет — утром появляется одна
            r["cur"] = 1
            return {"i": "u-heart", "n": r["name"], "s": f"{t['name']}: появилась одна"}
        if not h.is_("monk", "open_hand", 11, "Умиротворение"):
            return None
        dc = 8 + h.prof + h.mods["wis"]
        rule = f"атака и вредоносное заклинание по герою — сперва спасбросок Мудрости Сл {dc}"
        M.add(st, "spell", "Убежище", src="rest:tranquility", mins=1440, nt=2, note=rule[:1].upper() + rule[1:] + ". Кончается, если герой сам нападает")
        return {"i": "u-shield", "n": "Убежище", "s": f"Умиротворение: {rule}"}

    a.rest_choices = type("RestChoices", (), {"expire": staticmethod(expire), "start": staticmethod(start), "views": staticmethod(views), "asks": staticmethod(asks), "put": staticmethod(put),
                                              "options": staticmethod(options), "resilience": staticmethod(resilience), "morning": staticmethod(morning), "ROWS": ROWS})
