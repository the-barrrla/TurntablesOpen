"""Набор целителя: десять использований (Книга игрока, гл. 5) — и хоумрул «Кости хитов — только с набором целителя».

Заряды считаются всегда: «Действие» (стабилизация, черта «Лекарь») и кнопка в сумке тратят один, а не весь набор.
Сами они не возвращаются: набор кончился — нужен новый. Счётчик (charges / charges_max, как у жезла) записывается у предмета
при первой трате; пока его нет, набор полный, и сумка показывает 10 из 10 (medkit_show). Несколько штук в одной строке: заряды
считаются у начатого, остальные полные.

Хоумрул (Руководство Мастера, гл. 9; настройка кампании combat.kit_rest, по умолчанию выключена). На коротком отдыхе герой тратит кости хитов, только если на него ушёл заряд набора: один на героя за отдых, перед первой
костью. Набор может быть и чужой. Заряд записан в rest_dice.kit = {"n": чей набор, "left": сколько осталось}; у траты своя
запись в логе с отменой.

Подключение: install(app_module) в конце app.py, после items_plus.
"""
import json

FULL = 10
NAMES = ("набор целителя", "набор лекаря", "комплект целителя")


def is_kit(name, data):
    return data.get("srd") == "healers-kit" or name.strip().casefold().startswith(NAMES)


def left(data, qty):
    """Сколько зарядов во всех наборах этой строки инвентаря."""
    if qty <= 0:
        return 0
    if not data.get("charges_max"):
        return FULL * qty
    return int(data.get("charges") or 0) + (qty - 1) * int(data["charges_max"])


def take(data, qty, n=1):
    """Тратит n зарядов (их должно хватать): меняет data, возвращает новое количество штук. Пустой последний набор остаётся в сумке."""
    if not data.get("charges_max"):
        data["charges_max"] = data["charges"] = FULL
    data["charges"] = int(data.get("charges") or 0) - n
    while data["charges"] < 0:
        data["charges"], qty = data["charges"] + data["charges_max"], qty - 1
    if not data["charges"] and qty > 1:
        data["charges"], qty = data["charges_max"], qty - 1
    return qty


def show(items):
    """Для сумки: у непочатого набора видно 10 из 10 (в базе счётчик появится при первой трате)."""
    for i in items:
        if i["qty"] > 0 and not i["data"].get("charges_max") and is_kit(i["name"], i["data"]):
            i["data"].update(charges=FULL, charges_max=FULL)
    return items


def install(a):
    get_db = a.get_db

    def on(cid):
        c = get_db().execute("SELECT * FROM campaigns WHERE id = ?", (cid,)).fetchone()
        return bool(c and a.rules_of(c)["combat"]["kit_rest"])

    def kits_of(chid):
        return [i for i in a.load_items(chid) if is_kit(i["name"], i["data"]) and left(i["data"], i["qty"])]

    def party(cid, me=None):
        """У кого из живых героев есть набор: [{"id", "n", "left", "own"}], свой — первым. Хоумрул выключен — None."""
        if not on(cid):
            return None
        out = []
        for ch in a.load_characters("c.campaign_id = ?", (cid,)):
            total = sum(left(i["data"], i["qty"]) for i in kits_of(ch["id"])) if ch["status"] == "alive" else 0
            if total:
                out.append({"id": ch["id"], "n": ch["name"], "left": total, "own": ch["id"] == me})
        return sorted(out, key=lambda k: (not k["own"], -k["left"]))

    def need(cid, entry):
        """Перед первой костью нужен заряд: наборы отряда (может быть и пусто). Не нужен — None."""
        if entry["done"] or entry["kit"] or json.loads(entry["dice"] or "[]"):
            return None
        return party(cid, entry["character_id"])

    def pay(entry, ch, who):
        """Тратит заряд на героя перед первой костью: who — чей набор (не указан — свой или самый полный). → ошибка или ''."""
        cid, kits = ch["campaign_id"], need(ch["campaign_id"], entry)
        if kits is None:
            return ""
        if not kits:
            return "В отряде нет набора целителя с зарядами: кости хитов не потратить."
        kit = next((k for k in kits if k["id"] == who), None) if who else kits[0]
        if kit is None:
            return "В этом наборе целителя зарядов больше нет. Выберите другой."
        item = min(kits_of(kit["id"]), key=lambda i: (not i["data"].get("charges_max"), i["id"]))      # сначала начатый
        snap = a.Snapshot().row("rest_dice", entry["id"]).item(item["id"])
        qty = take(item["data"], item["qty"])
        get_db().execute("UPDATE items SET data = ?, qty = ? WHERE id = ?", (json.dumps(item["data"], ensure_ascii=False), qty, item["id"]))
        get_db().execute("UPDATE rest_dice SET kit = ? WHERE id = ?", (json.dumps({"n": kit["n"], "left": kit["left"] - 1}, ensure_ascii=False), entry["id"]))
        a.log_event(cid, f"{ch['name']}: заряд набора целителя" + ("" if kit["own"] else f" (набор: {kit['n']})") + f", осталось {kit['left'] - 1}",
                    kind="rest", undo=snap.dump())
        return ""

    # ---------------- «Действие» и сумка ----------------
    def counted(row):
        return is_kit(row["name"], json.loads(row["data"] or "{}"))

    spend_charges = a.item_spend_charges

    def spend(row, n, notes, snap=None):
        d = json.loads(row["data"] or "{}")
        if not is_kit(row["name"], d):
            return spend_charges(row, n, notes, snap)
        qty = take(d, row["qty"], n)
        get_db().execute("UPDATE items SET data = ?, qty = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), qty, row["id"]))
        return f"{row['name']}: заряды −{n}, осталось {left(d, qty)}"

    a.item_spend_charges = spend
    a.medkit_counted, a.medkit_left = counted, lambda row: left(json.loads(row["data"] or "{}"), row["qty"])
    a.medkit_party, a.medkit_need, a.medkit_pay, a.medkit_show = party, need, pay, show
    a.app.jinja_env.globals["medkit_party"] = party
