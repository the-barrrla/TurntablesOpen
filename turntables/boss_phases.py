"""«Фазы босса»: на пороге хитов враг останавливается, меняет облик, имя, числа и умения.

Концепт — docs/proposals/boss-phases/README.md. Порог проверяется в одном месте — ctx.gate в расчёте урона
(tracker._damage и tracker.kill); врага готовит app.combatant_subject, он же записывает итог. У врагов без фаз ctx.gate
пуст, и бой идёт как раньше.

Где что лежит:
  combatants.boss — фазы стоящего врага и сыгранное (JSON). Колонка входит в снимок боя, поэтому «Отменить» возвращает её само.
  boss_plans      — заготовки Мастера, общие для кампаний.
  «ph:<участник>:<сколько сыграно>» — статблок после смены: исходное существо и изменения поверх (bestiary.get).

Картинка врага, подмога, «с раунда» и «погиб союзник», фазы в итогах боя — turntables/boss_more.py.

Игроки о фазах не узнают ничего, пока сцена не пошла: всё, что уходит им, собрано в bar() и scene_data().
"""
import copy
import json
import re
import secrets
import time

from flask import after_this_request, g

from turntables import bestiary, foe_looks

SCHEMA = """
CREATE TABLE IF NOT EXISTS boss_plans (           -- заготовки «Фаз босса» (turntables/boss_phases.py): общие для всех кампаний
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    monster    TEXT NOT NULL DEFAULT '',          -- ссылка бестиария; пусто — для любого врага
    attach     INTEGER NOT NULL DEFAULT 1,        -- подключать сама, когда это существо входит в бой одно
    data       TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL DEFAULT ''
);
"""

MAX_PHASES = 6
MAX_ADDS = 4                 # видов подмоги у одной фазы
PIC = re.compile(r"[bm][0-9a-f]{10}")   # b — своя картинка фазы, m — фото существа (turntables/media.py)
WHEN = [("pct", "Осталась доля хитов"), ("hp", "Осталось хитов"), ("zero", "На нуле встаёт снова"),
        ("round", "С раунда боя"), ("fall", "Погиб союзник"), ("hand", "Только по кнопке")]
HPS = ("pct", "hp", "zero")   # смены, которые держат хиты; остальные ждут своего часа в boss_more.settle
HP = [("keep", "Не трогать"), ("heal", "Вылечить на"), ("half", "До половины"), ("full", "До полных"), ("pool", "Новый запас")]
BAR = [("off", "Нет"), ("after", "После первой смены"), ("start", "С начала боя")]
LISTS = ("traits", "actions", "legendary")
DEFENSES = ("vuln", "res", "imm", "cimm")
SHEET = ("ac", "speed", "form", *DEFENSES, *LISTS)          # что меняет статблок
SECS = 14                    # сколько сцена висит на телевизоре, с
SAID = 16                    # сколько фраза держится под полосой, с
STEPS = (5, 10, 15)          # шаг полосы на телевизоре, %: точную долю она не выдаёт; первый — обычный

# рисунки боя: что подставит кнопка в форме
PRESETS = [
    {"id": "second", "name": "Вторая форма", "about": "50 %: другой облик, крепче и злее",
     "phases": [{"when": "pct", "at": 50, "hp": "keep", "ac": "+2", "conds": 1, "conc": 1, "legend": 1, "hue": "blood", "eye": "red"}]},
    {"id": "three", "name": "Три дыхания", "about": "66 % и 33 %: три части боя",
     "phases": [{"when": "pct", "at": 66, "hp": "keep", "speed": "+10", "hue": "storm", "eye": "blue"},
                {"when": "pct", "at": 33, "hp": "keep", "ac": "+1", "conds": 1, "legend": 1, "hue": "blood", "eye": "red"}]},
    {"id": "risen", "name": "Восставший", "about": "0 хитов: встаёт с половиной",
     "phases": [{"when": "zero", "at": 0, "hp": "half", "conds": 1, "conc": 1, "hue": "shadow", "eye": "white"}]},
    {"id": "rage", "name": "Ярость на исходе", "about": "25 %: быстрее, но открыт для ударов",
     "phases": [{"when": "pct", "at": 25, "hp": "keep", "ac": "-2", "speed": "+20", "conds": 1, "hue": "fire", "eye": "amber"}]},
]

A = None                     # приложение: ставит install


def upgrade(db):
    db.executescript(SCHEMA)
    if "boss" not in {r[1] for r in db.execute("PRAGMA table_info(combatants)")}:
        db.execute("ALTER TABLE combatants ADD COLUMN boss TEXT NOT NULL DEFAULT ''")


# ---------------- разбор того, что вписал Мастер ----------------
def one_line(v, n):
    return " ".join(str(v or "").split())[:n].strip()


def number(v, lo, hi):
    try:
        return max(lo, min(hi, int(str(v).strip())))
    except (TypeError, ValueError):
        return None


def signed(v, n=3):
    """«+2», «−2» или «18» → с обычным минусом; остальное — пусто."""
    s = str(v or "").strip().replace("−", "-").replace("–", "-").replace(" ", "")
    return s if re.fullmatch(r"[+-]?\d{1,%d}" % n, s) else ""


def is_no(text):
    return str(text or "").strip().lower().strip(".") in ("нет", "-", "−", "–", "—")


def clean_phase(p, db, n):
    """Фаза из формы → (фаза, ошибка)."""
    who = f"Фаза {n}"
    when = p.get("when") if p.get("when") in dict(WHEN) else "pct"
    at = {"pct": number(p.get("at"), 1, 99), "hp": number(p.get("at"), 1, 9999), "round": number(p.get("at"), 2, 99), "fall": number(p.get("at") or 1, 1, 20)}.get(when, 0)
    if at is None:
        return None, f"{who}: впишите раунд." if when == "round" else f"{who}: впишите порог."
    hp = p.get("hp") if p.get("hp") in dict(HP) else "keep"
    out = {"id": re.sub(r"[^0-9a-f]", "", str(p.get("id") or ""))[:8] or secrets.token_hex(4), "when": when, "at": at, "hp": hp,
           "hpn": number(p.get("hpn"), 1, 9999) or 0, "name": one_line(p.get("name"), 60), "say": one_line(p.get("say"), 200),
           "ac": signed(p.get("ac"), 2), "speed": one_line(p.get("speed"), 120)}
    if p.get("ac") and not out["ac"]:
        return None, f"{who}: КД — число или прибавка, например 18 или +2."
    form = str(p.get("form") or "")
    out["form"] = form if form.startswith(("srd:", "my:")) and bestiary.get(form, db) else ""
    if hp in ("heal", "pool") and not out["hpn"]:
        if hp == "pool" and out["form"]:
            out["hpn"] = (bestiary.get(out["form"], db) or {}).get("hp") or 0
        if not out["hpn"]:
            return None, f"{who}: впишите, сколько хитов."
    if when == "zero" and hp == "keep":
        return None, f"{who}: враг встаёт с нуля, поэтому выберите, с какими хитами."
    for k in DEFENSES:
        out[k] = one_line(p.get(k), 200).strip(" ,;")
    for k in LISTS:
        out[k] = str(p.get(k) or "").replace("\r\n", "\n").strip()[:6000]
    out.update(clean_look(p))
    out["who"] = one_line(p.get("who"), 60) if when == "fall" else ""
    out["adds"], error = clean_adds(p.get("adds"), db, who)
    if error:
        return None, error
    out["music"] = number(p.get("music"), 1, 10 ** 9) or 0
    for k in ("conds", "conc", "legend"):
        out[k] = 1 if p.get(k) else 0
    return out, None


def clean_adds(rows, db, who):
    """Подмога фазы: [{ref, name, n}] → (то же с проверенными существами, ошибка)."""
    out = []
    for x in rows if isinstance(rows, list) else []:
        ref, name = (str(x.get("ref") or ""), one_line(str(x.get("name") or "").replace("★", ""), 60)) if isinstance(x, dict) else ("", "")
        if not ref and not name:
            continue
        m = bestiary.get(ref, db) if ref.startswith(("srd:", "my:")) else next((bestiary.get(p["ref"], db) for p in bestiary.picker(db) if bestiary.fold(p["name"].replace("★", "").strip()) == bestiary.fold(name)), None)
        if not m:
            return None, f"{who}: существа «{name or ref}» нет в бестиарии."
        out.append({"ref": bestiary.ref_of(m), "name": m["name"], "n": number(x.get("n"), 1, 10) or 1})
    return (None, f"{who}: видов подмоги не больше {MAX_ADDS}.") if len(out) > MAX_ADDS else (out, None)


def adds_text(p):
    return ", ".join(x["name"] + (f" ×{x['n']}" if x["n"] > 1 else "") for x in p.get("adds") or [])


def clean_look(p):
    pic = str(p.get("pic") or "")
    return {"pic": pic if pic == "no" or PIC.fullmatch(pic) else "", "look": str(p.get("look") or "") if foe_looks.chosen(p.get("look")) else "", "hue": p.get("hue") if p.get("hue") in dict(foe_looks.HUES) else "",
            "eye": p.get("eye") if p.get("eye") in dict(foe_looks.EYES) else "", "place": p.get("place") if p.get("place") in dict(foe_looks.PLACES) else ""}


def clean(raw, db, old=None):
    """Фазы из формы → (данные, ошибка). old — что уже идёт в бою: сыгранные фазы форма не меняет."""
    raw = raw if isinstance(raw, dict) else {}
    done = set((old or {}).get("done") or [])
    kept = [p for p in (old or {}).get("phases") or [] if p["id"] in done]
    phases, error = list(kept), None
    for p in raw.get("phases") or []:
        if not isinstance(p, dict) or p.get("id") in done:
            continue
        one, error = clean_phase(p, db, len(phases) + 2)
        if error:
            return None, error
        if any(one["id"] == x["id"] for x in phases):
            one["id"] = secrets.token_hex(4)
        phases.append(one)
    if not phases:
        return None, "Добавьте хотя бы одну смену."
    if len(phases) > MAX_PHASES:
        return None, f"Смен может быть не больше {MAX_PHASES}."
    out = {"v": 1, "auto": 1 if raw.get("auto") else 0, "carry": 1 if raw.get("carry") else 0, "scene": 1 if raw.get("scene", 1) else 0,
           "bar": raw.get("bar") if raw.get("bar") in dict(BAR) else "after", "step": step_of(raw), "ahead": 1 if raw.get("ahead") else 0, "pics": 1 if raw.get("pics", 1) else 0,
           "first": clean_look(raw.get("first") or {}), "phases": phases}
    ids = {p["id"] for p in phases}
    for k in ("base", "said", "plan", "hist", "r0", "end"):
        if (old or {}).get(k):
            out[k] = old[k]
    out["done"] = [i for i in (old or {}).get("done") or [] if i in ids]
    out["skip"] = [i for i in (old or {}).get("skip") or [] if i in ids]
    pend = (old or {}).get("pend")
    out["pend"] = pend if pend and pend["id"] in ids else None
    return out, None


def load(text):
    try:
        b = json.loads(text or "{}")
    except (ValueError, TypeError):
        return None
    return b if isinstance(b, dict) and b.get("phases") else None


def of_row(row):
    return load(row["boss"]) if row is not None and "boss" in row.keys() and row["boss"] else None


# ---------------- порядок фаз ----------------
def phase(b, pid):
    return next((p for p in b["phases"] if p["id"] == pid), None)


def ahead(b):
    """Фазы, которые ещё не сыграны и не пропущены, — по порядку."""
    gone = set(b.get("done") or []) | set(b.get("skip") or [])
    return [p for p in b["phases"] if p["id"] not in gone]


def coming(b):
    """Следующая фаза, которую держат хиты."""
    return next((p for p in ahead(b) if p["when"] in HPS), None)


def threshold(p, mx):
    if p["when"] == "pct":
        return max(1, (mx or 0) * p["at"] // 100)
    return p["at"] if p["when"] == "hp" else 0


def mark_at(p, mx):
    """Место порога на полосе заготовки, в процентах. Число хитов ставится, если хиты существа известны."""
    return p["at"] if p["when"] == "pct" else min(100, round(p["at"] * 100 / mx)) if p["when"] == "hp" and mx else 0


def when_text(p, mx=None):
    if p["when"] == "pct":
        return f"{p['at']} %" + (f" ({threshold(p, mx)})" if mx else "")
    if p["when"] == "fall":
        many = f"погибли {p['at']}" if p["at"] > 1 else "погиб"
        return f"{many}: {p['who']}" if p.get("who") else f"погибли союзники: {p['at']}" if p["at"] > 1 else "погиб союзник"
    return {"hp": f"{p['at']} хитов", "zero": "0 хитов", "round": f"раунд {p['at']}", "hand": "по кнопке"}[p["when"]]


def next_text(b, mx):
    """Чего ждёт враг — для пометки в строке боя."""
    p = next((p for p in ahead(b) if p["when"] != "hand"), None)
    return "" if p is None else "встанет снова" if p["when"] == "zero" else f"порог {threshold(p, mx)}" if p["when"] in HPS else when_text(p)


# ---------------- статблок после смены ----------------
BLANK = {"name": "", "size": "Средний", "type": "", "align": "", "ab": [10] * 6, "ac": 10, "hp": 1, "speed": "", "cr": "0", "cr_n": 0, "xp": 0, "id": "phase", "my": True,
         "traits": [], "actions": [], "reactions": [], "legendary": []}


def add_speed(text, plus):
    """«30 фт., летая 60 фт.» и +10 → «40 фт., летая 70 фт.»."""
    return re.sub(r"\d+(?=\s*фт)", lambda m: str(max(0, int(m.group()) + plus)), text) if re.search(r"\d+\s*фт", text or "") else f"{max(0, 30 + plus)} фт."


def key_of(name):
    return bestiary.fold(re.sub(r"\s*\(.*$", "", name or ""))


def merge_lines(items, text):
    """Строки фазы поверх строк статблока: то же название — замена, «- Название» — убрать, остальное — в конец."""
    out = list(items or [])
    for line in bestiary.parse_lines(text):
        whole = (line["n"] + (": " + line["l"] if line["l"] else "")) if line["n"] else line["l"]
        cut = re.match(r"^[-−–]\s*(.+)$", whole)
        if cut:
            out = [x for x in out if key_of(x.get("n")) != key_of(cut.group(1))]
            continue
        at = next((i for i, x in enumerate(out) if line["n"] and key_of(x.get("n")) == key_of(line["n"])), None)
        if at is None:
            out.append(line)
        else:
            out[at] = line
    return out


def sheet_after(base, phases, db):
    """Статблок существа после фаз phases: исходный base (или пустой) и изменения по очереди."""
    m = copy.deepcopy(base) if base else copy.deepcopy(BLANK)
    for p in phases:
        if p.get("form"):
            new = bestiary.get(p["form"], db)
            if new:
                xp = max(m.get("xp") or 0, new.get("xp") or 0)
                m = copy.deepcopy(new)
                m["xp"] = xp or m.get("xp")
        if p.get("name"):
            m.update(name=p["name"], en="")
        if p.get("ac"):
            m["ac"] = int(p["ac"]) + (m.get("ac") or 10) if p["ac"][0] in "+-" else int(p["ac"])
            m["ac_note"] = ""
        if p.get("speed"):
            plus = signed(p["speed"])
            m["speed"] = add_speed(m.get("speed"), int(plus)) if plus[:1] in ("+", "-") else f"{plus} фт." if plus else p["speed"]
        for k in DEFENSES:
            if p.get(k):
                m[k] = "" if is_no(p[k]) else p[k]
        for k in LISTS:
            if p.get(k):
                m[k] = merge_lines(m.get(k), p[k])
    return m


def phased(ref, db):
    """bestiary.get("ph:<участник>:<n>"): статблок врага, который уже сменил фазу."""
    key = ref.split(":")[1] if ref.count(":") else ""
    row = db.execute("SELECT * FROM combatants WHERE id = ?", (int(key),)).fetchone() if key.isdigit() else None
    b = of_row(row)
    if not b or not b.get("base"):
        return None
    m = sheet_after(bestiary.get(b["base"]["monster"], db), [p for p in (phase(b, i) for i in b["done"]) if p], db)
    m.update(ph=ref, name=m["name"] or row["name"])
    if row["ac"] is not None:
        m["ac"] = row["ac"]
    if row["hp_max"]:
        m.update(hp=row["hp_max"], hd="")
    return m


# ---------------- порог ----------------
class Gate:
    """Держит врага на пороге. Живёт столько же, сколько состояние участника (app.combatant_subject): считает в памяти,
    в базу пишет flush() — его зовёт та же save(), что записывает хиты."""

    def __init__(self, row, boss, st, ctx, cid):
        self.row, self.b, self.st, self.ctx, self.cid = row, boss, st, ctx, cid
        self.cols, self.events, self.changed, self.off = {}, [], False, False
        self.low = A.tracker.current_hp(st, ctx)          # ниже этого хиты ещё никто не проверял

    def max(self):
        return A.tracker.max_hp(self.st, self.ctx)

    def __call__(self, cur, new, notes):
        """Хиты падают с cur до new → сколько их останется на самом деле."""
        if self.off or cur is None or cur <= 0:
            return self.pass_(new)
        if self.b.get("pend"):                            # Мастер ещё решает: удар ждёт вместе с ним
            self.b["pend"]["wait"] += cur - new
            self.changed = True
            self.events.append(("gm", f"{self.ctx.name}: порог фазы, урон {cur - new} ждёт вашего решения."))
            return self.pass_(cur)
        p = coming(self.b)
        if p is None or new > threshold(p, self.max()):
            return self.pass_(new)
        hold = min(cur, max(1, threshold(p, self.max())))
        over = max(0, (0 if p["when"] == "zero" else hold) - new)
        self.changed = True
        if self.b.get("auto"):
            return self.fire(p, over if self.b.get("carry") else 0, notes, burnt=0 if self.b.get("carry") else over, hp=hold)
        self.b["pend"] = {"id": p["id"], "over": over, "wait": 0, "at": time.time(), "ask": 1}
        self.events.append(("gm", f"{self.ctx.name}: порог фазы ({when_text(p)}). Враг держится" + (f", лишний урон {over}" if over else "") + ". Решение за вами."))
        return self.pass_(hold)

    def pass_(self, hp):
        self.low = hp if self.low is None else min(self.low, hp)
        return hp

    def check(self, notes):
        """Хиты упали мимо расчёта урона (число вписано прямо в состояние) — порог всё равно действует."""
        now = A.tracker.current_hp(self.st, self.ctx)
        if now is not None and self.low is not None and now < self.low and not self.off:
            self.set_hp(self(self.low, now, notes), notes)

    def set_hp(self, hp, notes):
        T, mx = A.tracker, self.max()
        if hp > 0:
            self.st["hp"] = None if mx and hp >= mx else hp
        elif T.death_ward(self.st, self.ctx, notes):
            self.st["hp"] = 1
        else:
            self.st["hp"] = 0
            notes.append(f"{self.ctx.name}: хиты упали до 0.")
            T._end_conc(self.st, self.ctx, "хиты упали до 0", notes)

    def fire(self, p, extra, notes, burnt=0, hp=None, quiet=False):
        """Смена фазы → хиты после неё (и после урона extra, который дошёл до новой фазы)."""
        b, st, ctx, T, db = self.b, self.st, self.ctx, A.tracker, A.get_db()
        old = {"name": ctx.name, "look": look_now(b, self.row, db), "max": self.max(), "ac": self.cols.get("ac", self.row["ac"])}
        if hp is None:
            hp = T.current_hp(st, ctx)
        if not b.get("base"):
            b["base"] = {"monster": self.row["monster"] or "", "name": self.row["name"], "ac": self.row["ac"], "hp_max": self.row["hp_max"]}
        was = b.get("pend") or {}
        b["done"], b["pend"], self.changed = [*(b.get("done") or []), p["id"]], None, True
        new = bestiary.get(p["form"], db) if p.get("form") else None
        if p.get("name"):
            ctx.name = self.cols["name"] = p["name"]
        ac = self.cols.get("ac", self.row["ac"])
        if new and new.get("ac") is not None:
            ac = new["ac"]
        if p.get("ac"):
            ac = (int(p["ac"]) + ac if ac is not None else None) if p["ac"][0] in "+-" else int(p["ac"])
        self.cols["ac"] = ac
        if any(x.get(k) for x in b["phases"] if x["id"] in b["done"] for k in SHEET):
            self.cols["monster"] = f"ph:{self.row['id']}:{len(b['done'])}"
        # хиты
        if hp is None:                                    # числа хитов у врага нет: менять нечего, кроме нового запаса
            hp = 0 if p["hp"] == "pool" else None
        if hp is not None:
            if p["when"] == "zero":
                hp = 0
            if p["hp"] == "pool":
                ctx.hp_max = self.cols["hp_max"] = p["hpn"]
                hp = self.max()
            elif p["hp"] == "full" and self.max():
                hp = self.max()
            elif p["hp"] == "half" and self.max():
                hp = max(hp, self.max() // 2)
            elif p["hp"] == "heal":
                hp = min(self.max() or 9999, hp + p["hpn"])
            hp = max(1, hp)
        # сбросить
        if p.get("conds") and st["conditions"]:
            T.set_effects(st, ctx, [], st["exhaustion"], notes)
        if p.get("conc") and st["conc"]:
            T._end_conc(st, ctx, "новая фаза", notes)
        if p.get("legend"):
            self.cols["legend"] = True
        nums = [f"хиты {hp}" + (f" из {self.max()}" if self.max() else "")] if hp is not None and p["hp"] != "keep" else []
        if ac != old["ac"] and ac is not None:
            nums.append(f"КД {ac}")
        # след для итогов боя: раунд и чей был удар допишет boss_more.settle в конце запроса
        step = {"id": p["id"], "from": old["name"], "to": ctx.name, "when": p["when"], "why": was.get("why") or when_text(p), "by": was.get("by")}
        if p["when"] in HPS and not was and not quiet:
            step["ask"] = 1
        if p.get("adds"):
            step["join"] = 1
        b.setdefault("hist", []).append(step)
        self.events.append(("fire", {"p": p, "old": old, "name": ctx.name, "quiet": quiet, "n": len(b["done"])}))
        line = f"{ctx.name}: фаза {len(b['done']) + 1} из {len(b['phases']) + 1}" + (": " + ", ".join(nums) if nums else "") + "."
        self.events.append(("gm", line + (f" Лишний урон {burnt} сгорел." if burnt else "")))
        if hp is None:
            return None
        if self.off:                                      # Мастер объявил врага павшим, пока фаза ждала
            return self.pass_(hp)
        self.low = hp
        if extra > 0:
            self.events.append(("gm", f"{ctx.name}: до новой фазы дошло {extra} урона."))
            self.st["hp"] = hp
            left = self(hp, hp - extra, notes)
            if b.get("pend") and was.get("by"):           # тот же удар дошёл и до следующего порога
                b["pend"]["by"] = was["by"]
            return left
        return hp

    def die(self):
        """Кнопка «повержен»: смерть настоящая, пороги больше не держат."""
        self.off = True
        if self.b.get("pend"):
            self.b["pend"], self.changed = None, True

    def flush(self):
        """Записать фазу: колонки участника, лог, сцену на телевизор, музыку. Хиты пишет сама save()."""
        db, cid = A.get_db(), self.cid
        cols = {k: v for k, v in self.cols.items() if k != "legend"}
        if self.cols.get("legend"):
            ex = json.loads(db.execute("SELECT extra FROM combatants WHERE id = ?", (self.row["id"],)).fetchone()["extra"] or "{}")
            cols["extra"] = json.dumps(dict(ex, la_used=0, lr_used=0), ensure_ascii=False)
        hidden = self.row["id"] in A.hidden_combatants(cid)
        if self.events:
            A.boss_touch(cid)
        for kind, x in self.events:
            if kind == "gm":
                A.log_event(cid, x, kind="combat", gm_only=True)
                continue
            p, old, name = x["p"], x["old"], x["name"]
            line = (f"{old['name']} → {name}" if name != old["name"] else name) + (f": «{p['say']}»" if p["say"] else ("" if name != old["name"] else " меняется на глазах"))
            A.log_event(cid, line, kind="combat", gm_only=hidden)
            if hidden:
                next(h for h in reversed(self.b["hist"]) if h["id"] == p["id"])["hid"] = 1
            self.b["said"] = {"t": p["say"], "at": time.time()}
            if self.b.get("scene") and not x["quiet"] and not hidden and not A.calm_on(cid):
                show(cid, self.row["id"], x, look_now(self.b, dict(self.row, name=name), db))
            if p.get("music"):
                play_after(p["music"])
        if self.changed:
            cols["boss"] = json.dumps(self.b, ensure_ascii=False)
        if cols:
            db.execute(f"UPDATE combatants SET {', '.join(k + ' = ?' for k in cols)} WHERE id = ?", (*cols.values(), self.row["id"]))
        self.events, self.cols, self.changed = [], {}, False


def gate_of(row, st, ctx, cid):
    """Порог для врага из строки боя или None, если фаз у него нет."""
    b = of_row(row)
    return Gate(row, b, st, ctx, cid) if b else None


# ---------------- облик и сцена ----------------
def look_now(b, row, db):
    """Как враг выглядит сейчас: облик первой фазы и то, что сменили сыгранные."""
    base = (b.get("base") or {}).get("monster", row["monster"] or "")
    mon = bestiary.get(base, db) if base else None
    out = dict(A.stage_look(mon) if mon else foe_looks.look_of({"name": (b.get("base") or {}).get("name") or row["name"], "type_key": "humanoid"}), kin=(mon or {}).get("type_key") or "humanoid")
    steps = [b.get("first") or {}] + [p for p in (phase(b, i) for i in b.get("done") or []) if p]
    for i, p in enumerate(steps):
        new = bestiary.get(p["form"], db) if p.get("form") else None
        if new:
            out = dict(A.stage_look(new), kin=new.get("type_key") or "humanoid")
        if p.get("look"):
            out = dict(foe_looks.chosen(p["look"], out), kin=out["kin"])
        for k in ("hue", "eye", "place"):
            if p.get(k):
                out[k] = p[k]
        if i and not (p.get("hue") or p.get("look") or new):          # облик не назван: меняется хотя бы свет
            out["hue"] = "blood" if out["hue"] != "blood" else "fire"
    pic = A.boss_pic(b, base)
    return dict({k: out.get(k) for k in ("look", "hue", "eye", "place", "opt", "kin")}, **({"pic": pic} if pic else {}))


def scene_data(old, look, name, say):
    """Всё, что телевизор узнаёт о смене: два облика, имена и фраза. Ни чисел, ни того, сколько фаз впереди."""
    return dict(look, name=name, title=say, was=dict(old["look"], name=old["name"]), secs=SECS)


def show(cid, cbid, x, look):
    A.stage_put(cid, "phase", dict(scene_data(x["old"], look, x["name"], x["p"]["say"]), cb=cbid, n=x["n"]))
    A.stage_wake(cid)
    # бой замер на время сцены: таймер хода начнётся после неё, у ходящего ничего не пропало
    cb = A.get_db().execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
    tm = A.turn_timer(cb) if cb else None
    if tm and not tm["paused"]:
        back = A.datetime.now() - A.timedelta(seconds=max(-SECS, tm["limit"] - tm["left"] - SECS))
        A.get_db().execute("UPDATE combats SET turn_started = ? WHERE id = ?", (back.strftime("%Y-%m-%d %H:%M:%S"), cb["id"]))


def play_after(pid):
    """Плейлист фазы — когда ответ уже готов: музыка сохраняет себя сама и не должна закрывать чужую запись на полпути."""
    if "boss_late" in g:                  # смену пустил boss_more.settle: ответ уже готов
        g.boss_late.append(pid)
        return

    @after_this_request
    def go(resp):
        if resp.status_code < 400:
            A.music_play(pid)
        return resp


def step_of(b):
    n = number(b.get("step"), 1, 99)
    return n if n in STEPS else STEPS[0]


def bar_on(b):
    """Видна ли полоса сейчас."""
    return b["bar"] == "start" or b["bar"] == "after" and bool(b.get("done"))


def rounded(n, mx, step):
    """Доля хитов вверх до шага: полоса и её деления округлены одинаково, на пороге они сходятся."""
    return 0 if n <= 0 else 100 if n >= mx else min(100, -(-n * 100 // (mx * step)) * step)


def bar(cid):
    """Полосы боссов для телевизора: имя, доля хитов с шагом Мастера и деления. Чисел нет; о фазах впереди — только если Мастер разрешил."""
    db, out, hidden = A.get_db(), [], None
    for row in db.execute("SELECT t.* FROM combatants t JOIN combats c ON c.id = t.combat_id WHERE c.campaign_id = ? AND t.boss != '' ORDER BY t.id", (cid,)):
        b = of_row(row)
        if not b or not bar_on(b) or not row["hp_max"] or A.defeated_info(row) is not None:
            continue
        hidden = A.hidden_combatants(cid) if hidden is None else hidden
        if row["id"] in hidden:
            continue
        st = A.tracker.normalize(json.loads(row["state"] or "{}"))
        st["hp"] = row["hp"]
        ctx = A.tracker.Ctx(row["name"], hp_max=row["hp_max"], is_pc=False)
        mx, hp = A.tracker.max_hp(st, ctx), A.tracker.current_hp(st, ctx)
        step = step_of(b)
        rest = [p for p in ahead(b) if p["when"] != "hand"] if b["ahead"] else []
        said = b.get("said") or {}
        age = time.time() - said.get("at", 0)
        out.append({"id": row["id"], "name": row["name"], "pct": rounded(hp, mx, step), "past": len(b["done"]), "left": len(rest),
                    "marks": sorted({rounded(threshold(p, mx), mx, step) for p in rest if p["when"] in ("pct", "hp")} - {0, 100}),
                    "say": said["t"] if said.get("t") and 0 <= age < SAID else ""})
    return out[:3]


# ---------------- сайт ----------------
def install(a):
    global A
    A = a
    app, get_db, tracker, request = a.app, a.get_db, a.tracker, a.request
    bestiary.PHASED = phased
    from turntables import stage as stage_mod, vtt
    stage_mod.NAMES["phase"], stage_mod.HOLD["phase"] = "Новая фаза", SECS
    a.boss_gate = gate_of

    # сцена отменённой фазы с телевизора уходит сама
    stage_was = a.stage_live

    def stage_live(cid):
        st = stage_was(cid)
        if st and st["kind"] == "phase":
            row = get_db().execute("SELECT * FROM combatants WHERE id = ?", (st["data"].get("cb"),)).fetchone()
            b = of_row(row)
            if not b or len(b["done"]) < st["data"].get("n", 0):
                return None
            st["data"] = {k: v for k, v in st["data"].items() if k not in ("cb", "n")}
        return st

    a.stage_live = stage_live
    app.jinja_env.globals["stage_live"] = stage_live

    # ---------------- заготовки ----------------
    def plans(ref=None):
        rows = [dict(r, boss=json.loads(r["data"])) for r in get_db().execute("SELECT * FROM boss_plans ORDER BY name COLLATE NOCASE, id")]
        return rows if ref is None else [r for r in rows if r["monster"] == ref]

    def plan_of(pid):
        r = get_db().execute("SELECT * FROM boss_plans WHERE id = ?", (pid,)).fetchone()
        return dict(r, boss=json.loads(r["data"])) if r else None

    def fresh(boss, pid=None):
        """Чистая копия фаз для нового боя: ничего не сыграно."""
        b = copy.deepcopy(boss)
        for k in ("base", "said", "hist", "r0", "end"):
            b.pop(k, None)
        b.update(done=[], skip=[], pend=None, plan=pid)
        return b

    def attach(cbid, pick, ref, single):
        """Враг вошёл в бой. pick — выбор в окне «+ Враги»: пусто — заготовка существа сама (если враг один), «0» — без фаз, иначе номер.
        → строка для Мастера или ''."""
        pick = str(pick or "")
        if pick == "0":
            return ""
        plan = plan_of(int(pick)) if pick.isdigit() else next((p for p in plans(ref) if p["attach"]), None) if ref and single else None
        if not plan:
            return ""
        get_db().execute("UPDATE combatants SET boss = ? WHERE id = ?", (json.dumps(dict(fresh(plan["boss"], plan["id"]), r0=a.boss_round(cbid)), ensure_ascii=False), cbid))
        return f"Фазы босса «{plan['name']}»: {len(plan['boss']['phases']) + 1}"

    # ---------------- строка врага у Мастера ----------------
    entry_was = a.combat_entry_hook

    def entry_hook(cid, item, row, is_current, cb):
        entry_was(cid, item, row, is_current, cb)
        if row["kind"] != "enemy" or not a.is_admin():
            return
        b = of_row(row)
        if not b:
            return
        todo = ahead(b)
        item["boss"] = {"k": len(b["done"]) + 1, "n": len(b["phases"]) + 1 - len(b.get("skip") or []), "pend": bool(b.get("pend")),
                        "next": next_text(b, item.get("hp_max")), "more": bool(todo), "bar": step_of(b) if bar_on(b) else 0}

    a.combat_entry_hook = entry_hook

    def pending(cids):
        """Карточки Мастера: кто стоит на пороге. Игрокам /live этого не отдаёт."""
        out = []
        for cid in cids:
            for row in get_db().execute("SELECT t.* FROM combatants t JOIN combats c ON c.id = t.combat_id WHERE c.campaign_id = ? AND t.boss != '' ORDER BY t.id", (cid,)):
                b = of_row(row)
                pend = b and b.get("pend")
                if not pend or a.defeated_info(row) is not None:
                    continue
                p = phase(b, pend["id"])
                out.append({"key": f"{row['id']}-{pend['id']}", "cid": cid, "cb": row["id"], "name": row["name"], "to": p["name"], "say": p["say"], "when": when_text(p),
                            "num": len(b["done"]) + 2, "over": pend["over"], "wait": pend["wait"], "carry": bool(b["carry"]), "why": pend.get("why") or "", "adds": adds_text(p),
                            "scene": bool(b["scene"]) and not a.calm_on(cid) and row["id"] not in a.hidden_combatants(cid),
                            "url": a.url_for("boss_act", cid=cid), "edit": a.url_for("boss_foe", cid=cid, cbid=row["id"])})
        return out

    @app.route("/campaign/<int:cid>/boss/act", methods=["POST"])
    @a.admin_required
    def boss_act(cid):
        """Решение Мастера: go — сменить фазу (scene=0 — без сцены), skip — не менять, next — следующая по кнопке, bar — полоса на телевизоре."""
        db, f = get_db(), request.form
        cb = db.execute("SELECT * FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        row = db.execute("SELECT * FROM combatants WHERE id = ? AND combat_id = ?", (f.get("cb", type=int), cb["id"] if cb else 0)).fetchone()
        b, op = of_row(row), f.get("op")

        def no(text):
            if request.headers.get("X-Requested-With") == "fetch":
                return {"ok": False, "error": text}, 409
            a.flash(text, "error")
            return a.redirect(a.url_for("party", cid=cid) + "#combat")
        if not b:
            return no("Этого босса в бою уже нет.")
        if op == "bar":                                   # полоса на телевизоре: 0 — скрыть, иначе показать с этим шагом
            n = f.get("step", type=int)
            if n not in (0, *STEPS):
                return no("Такого шага у полосы нет.")
            b.update({"bar": "start", "step": n} if n else {"bar": "off"})
            db.execute("UPDATE combatants SET boss = ? WHERE id = ?", (json.dumps(b, ensure_ascii=False), row["id"]))
            a.bump(cid)
            db.commit()
            return a.combat_back(cid)
        pend = b.get("pend")
        if op in ("go", "skip") and (not pend or f.get("id") and f["id"] != pend["id"]):
            return no("Эта фаза уже решена.")
        snap = a.Snapshot().combat(cid)
        chars = {c["id"]: c for c in a.load_characters("c.campaign_id = ?", (cid,))}
        st, ctx, save, _ = a.combatant_subject(row, chars, {}, snap)
        gate, notes = ctx.gate, []
        was = tracker.current_hp(st, ctx)
        if op == "skip":
            p = phase(gate.b, pend["id"])
            gate.b["skip"], gate.b["pend"], gate.changed = [*(gate.b.get("skip") or []), p["id"]], None, True
            hurt = pend["over"] + pend["wait"]
            notes.append(f"{ctx.name}: фаза пропущена" + (f", урон {hurt} дошёл" if hurt else "") + ".")
            if p["when"] == "zero":
                hurt = max(hurt, was)                     # на нуле не встал — значит, пал
            if hurt:
                gate.set_hp(gate(was, was - hurt, notes), notes)
        elif op in ("go", "next"):
            p = phase(gate.b, pend["id"]) if pend else next(iter(ahead(gate.b)), None)
            if p is None:
                return no("Фаз больше нет.")
            pend = pend or {"over": 0, "wait": 0}
            carry = f.get("carry") == "1" if f.get("carry") in ("0", "1") else bool(b["carry"])
            hp = gate.fire(p, (pend["over"] if carry else 0) + pend["wait"], notes, burnt=0 if carry else pend["over"], quiet=f.get("scene") == "0")
            if hp is not None:
                gate.set_hp(hp, notes)
                if a.defeated_info(row) is not None and hp > 0:
                    db.execute("UPDATE combatants SET defeated = '' WHERE id = ?", (row["id"],))
        else:
            return no("Неизвестная команда.")
        a.log_event(cid, notes or f"{row['name']}: решение о фазе", kind="combat", gm_only=True, undo=snap.dump())
        save()
        a.boss_touch(cid)                                 # следующая смена могла дождаться своего раунда, пока решалась эта
        a.check_defeat(db, cb, row["id"], st, ctx)
        a.bump(cid)
        db.commit()
        return a.combat_back(cid)

    def boss_token(info, cbid, gm):
        """Фишка босса на поле (vtt.actors): скорость, чувства, статблок и картинка — от нынешней фазы. Уходит ли это игроку, решает поле."""
        row = get_db().execute("SELECT * FROM combatants WHERE id = ?", (cbid,)).fetchone()
        b = of_row(row)
        if not b or not b["done"]:
            return
        info["letter"] = row["name"]                      # буква на фишке без картинки — от нового имени
        info["art"] = next((p["form"] for p in (phase(b, i) for i in reversed(b["done"])) if p and p["form"]), "") or b["base"]["monster"]
        m = bestiary.get(row["monster"], get_db()) if row["monster"].startswith("ph:") else None
        if m and gm:
            info.update(sheet=row["monster"], speed=vtt.parse_speed(m.get("speed")), senses=vtt.parse_senses(m.get("senses")))

    def boss_home(ref):
        """«Открыть отдельно» у статблока босса: его фазы."""
        r = get_db().execute("SELECT t.id, c.campaign_id FROM combatants t JOIN combats c ON c.id = t.combat_id WHERE t.id = ?", (ref.split(":")[1],)).fetchone()
        return a.redirect(a.url_for("boss_foe", cid=r["campaign_id"], cbid=r["id"])) if r else a.abort(404)

    # ---------------- подготовка ----------------
    def playlists():
        return [(r["id"], r["name"]) for r in get_db().execute("SELECT id, name FROM music_playlists ORDER BY pos, id")] if a.music_play else []

    def look_index(ref="", name=""):
        """Силуэт существа для окошка: {look, hue, eye, place, opt, kin}."""
        m = bestiary.get(ref, get_db()) if ref else None
        return dict(a.stage_look(m) if m else foe_looks.look_of({"name": name, "type_key": "humanoid"}), kin=(m or {}).get("type_key") or "humanoid")

    def editor(cid, boss, **ctx):
        opts = {"looks": [{"g": g, "rows": [[f"{i}.{j}", r[1]] for j, r in enumerate(rows)]} for i, (g, rows) in enumerate(foe_looks.LOOKS)],
                "hues": foe_looks.HUES, "eyes": foe_looks.EYES, "places": foe_looks.PLACES, "when": WHEN, "hp": HP, "music": playlists(), "presets": PRESETS, "max": MAX_PHASES, "adds": MAX_ADDS,
                "pics": a.boss_photos(ctx.get("mon_ref"))}
        ps = (boss or {}).get("phases") or []
        forms = {ref: (bestiary.get(ref, get_db()) or {}).get("name", "") for ref in [p["form"] for p in ps if p.get("form")] + [x["ref"] for p in ps for x in p.get("adds") or []]}
        return a.render_template("boss_edit.html", c=a.get_campaign(cid), boss=boss, opts=opts, bars=BAR, forms=forms, **ctx)

    def posted():
        try:
            return json.loads(request.form.get("boss") or "{}")
        except (ValueError, TypeError):
            return {}

    def answer(error, url=None):
        if request.headers.get("X-Requested-With") == "fetch":
            return ({"ok": False, "error": error}, 400) if error else {"ok": True, "url": url}
        if error:
            a.flash(error, "error")
        return a.redirect(url or request.path)

    @app.route("/campaign/<int:cid>/boss")
    @a.admin_required
    def boss_list(cid):
        c, db = a.get_campaign(cid), get_db()
        rows = []
        for p in plans():
            m = bestiary.get(p["monster"], db) if p["monster"] else None
            rows.append(dict(p, mon=m, img=look_index(p["monster"], p["name"]), steps=[{"when": when_text(x), "at": mark_at(x, (m or {}).get("hp")), "name": x["name"], "adds": adds_text(x)} for x in p["boss"]["phases"]]))
        cb = db.execute("SELECT id FROM combats WHERE campaign_id = ?", (cid,)).fetchone()
        foes = [dict(r, b=of_row(r)) for r in db.execute("SELECT * FROM combatants WHERE combat_id = ? AND kind = 'enemy' ORDER BY id", (cb["id"],))] if cb else []
        return a.render_template("boss_list.html", c=c, plans=rows, foes=[f for f in foes if a.defeated_info(f) is None and '"owner"' not in (f["extra"] or "")])

    @app.route("/campaign/<int:cid>/boss/plan", defaults={"pid": None}, methods=["GET", "POST"])
    @app.route("/campaign/<int:cid>/boss/plan/<int:pid>", methods=["GET", "POST"])
    @a.admin_required
    def boss_plan(cid, pid):
        a.get_campaign(cid)
        db, plan = get_db(), plan_of(pid) if pid else None
        if pid and plan is None:
            a.abort(404)
        if request.method == "POST":
            if request.form.get("op") == "delete":
                db.execute("DELETE FROM boss_plans WHERE id = ?", (pid,))
                db.commit()
                return answer(None, a.url_for("boss_list", cid=cid))
            raw = posted()
            boss, error = clean(raw, db)
            ref = str(raw.get("monster") or "")
            m = bestiary.get(ref, db) if ref.startswith(("srd:", "my:")) else None
            name = one_line(raw.get("title"), 60) or (m["name"] if m else "")
            if not error and not name:
                error = "Назовите заготовку или выберите существо."
            if error:
                return answer(error)
            boss = fresh(boss)
            vals = (name, ref if m else "", 1 if raw.get("attach", 1) and m else 0, json.dumps(boss, ensure_ascii=False), a.now())
            if vals[2]:                                   # сама подключается одна заготовка на существо: новая вместо прежней
                db.execute("UPDATE boss_plans SET attach = 0 WHERE monster = ? AND id != ?", (ref, pid or 0))
            if pid:
                db.execute("UPDATE boss_plans SET name = ?, monster = ?, attach = ?, data = ?, updated_at = ? WHERE id = ?", (*vals, pid))
            else:
                db.execute("INSERT INTO boss_plans (name, monster, attach, data, updated_at) VALUES (?, ?, ?, ?, ?)", vals)
            db.commit()
            return answer(None, a.url_for("boss_list", cid=cid))
        ref = plan["monster"] if plan else request.args.get("ref", "")
        m = bestiary.get(ref, db) if ref else None
        return editor(cid, plan["boss"] if plan else None, mode="plan", plan=plan, mon=m, mon_ref=ref if m else "", foe=None,
                      who={"name": m["name"] if m else "", "hp": (m or {}).get("hp"), "ac": (m or {}).get("ac"), "speed": (m or {}).get("speed", ""), "look": look_index(ref if m else "")})

    @app.route("/campaign/<int:cid>/boss/foe/<int:cbid>", methods=["GET", "POST"])
    @a.admin_required
    def boss_foe(cid, cbid):
        a.get_campaign(cid)
        db = get_db()
        row = db.execute("SELECT t.* FROM combatants t JOIN combats c ON c.id = t.combat_id WHERE t.id = ? AND c.campaign_id = ? AND t.kind = 'enemy'", (cbid, cid)).fetchone()
        if row is None:
            a.flash("Этого врага в бою уже нет.", "error")
            return a.redirect(a.url_for("party", cid=cid) + "#combat")
        old, back = of_row(row), a.url_for("party", cid=cid) + "#combat"
        base = (old or {}).get("base") or {}
        ref = base.get("monster", row["monster"] or "")
        if request.method == "POST":
            op, raw = request.form.get("op"), posted()
            if op == "off":
                b = None
                if (old or {}).get("done"):               # облик уже сменился: оставляем как есть, порогов больше нет
                    b = dict(old, phases=[p for p in old["phases"] if p["id"] in old["done"]], skip=[], pend=None)
                db.execute("UPDATE combatants SET boss = ? WHERE id = ?", (json.dumps(b, ensure_ascii=False) if b else "", cbid))
                a.bump(cid)
                db.commit()
                return answer(None, back)
            boss, error = clean(raw, db, old)
            if error:
                return answer(error)
            db.execute("UPDATE combatants SET boss = ? WHERE id = ?", (json.dumps(boss, ensure_ascii=False), cbid))
            a.boss_touch(cid)
            if op == "keep":                              # и в заготовки
                m = bestiary.get(ref, db) if ref else None
                db.execute("INSERT INTO boss_plans (name, monster, attach, data, updated_at) VALUES (?, ?, 0, ?, ?)",
                           (base.get("name") or row["name"], ref if m else "", json.dumps(fresh(boss), ensure_ascii=False), a.now()))
            a.bump(cid)
            db.commit()
            return answer(None, back)
        pick = plan_of(request.args.get("plan", 0, type=int))
        if pick and not old:
            old = fresh(pick["boss"], pick["id"])
        m = bestiary.get(row["monster"], db) if row["monster"] else None
        look = look_now(old, row, db) if old and old.get("done") else look_index(ref, row["name"])
        return editor(cid, old, mode="foe", plan=None, mon=m, mon_ref=ref, foe=row, saved=[(p["id"], p["name"]) for p in plans()] if not old else [],
                      who={"name": row["name"], "hp": row["hp_max"], "now": row["hp"], "ac": row["ac"], "speed": (m or {}).get("speed", ""), "look": look})

    @app.route("/campaign/<int:cid>/boss/preview", methods=["POST"])
    @a.admin_required
    def boss_preview(cid):
        """Сцена для окошка в форме: из полей, ничего не запоминает. n — номер смены в форме."""
        a.get_campaign(cid)
        raw, db = posted(), get_db()
        n, look, name = request.form.get("n", 0, type=int), None, one_line(raw.get("who"), 60) or "Враг"
        ps = [dict(p, id=str(i), form=str(p.get("form") or "") if str(p.get("form") or "").startswith(("srd:", "my:")) else "", **clean_look(p)) for i, p in enumerate(raw.get("phases") or []) if isinstance(p, dict)]
        if not 0 <= n < len(ps):
            return {"ok": False, "error": "Такой смены нет."}, 400
        ref = str(raw.get("monster") or "")
        row = {"monster": ref if ref.startswith(("srd:", "my:")) else "", "name": name}
        names = [name] + [one_line(p.get("name"), 60) for p in ps]
        b = {"phases": ps, "first": clean_look(raw.get("first") or {}), "pics": 1 if raw.get("pics", 1) else 0}
        was = look_now(dict(b, done=[str(i) for i in range(n)]), row, db)
        look = look_now(dict(b, done=[str(i) for i in range(n + 1)]), row, db)
        before = next((x for x in reversed(names[:n + 1]) if x), name)
        return {"ok": True, "data": scene_data({"look": was, "name": before}, look, names[n + 1] or before, one_line(ps[n].get("say"), 200))}

    def boss_link(cid, ref):
        """Со страницы существа: его заготовка или новая."""
        p = next(iter(plans(ref)), None)
        return a.url_for("boss_plan", cid=cid, pid=p["id"]) if p else a.url_for("boss_plan", cid=cid, ref=ref)

    a.boss_link = boss_link
    a.boss_attach, a.boss_live, a.boss_bar, a.boss_plans, a.boss_token, a.boss_home = attach, pending, bar, plans, boss_token, boss_home
    app.jinja_env.globals.update(boss_bar=bar, boss_plans=plans)
