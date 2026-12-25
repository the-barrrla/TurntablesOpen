"""Что Мастер видел в таблице боя, когда нажал кнопку.

Таблица отправляет все строки сразу, а экран мог отстать: игрок только что снял хиты, а у Мастера ещё старое число.
Поэтому вместе с таблицей уходит поле seen — какой она была на экране. Записываются только те поля, которые Мастер
изменил сам; остальные остаются такими, какие они сейчас в базе. Там же — чей ход он видел: если игрок уже закончил
свой ход сам, «Следующий ход» не передаёт его второй раз и не пропускает следующего.

Так же устроены окна «Эффекты» (таблица боя) и «Состояния» (учёт героя на «Отряде»): поле was — что было в окне при открытии.
"""
import json

FIELDS = {"ini": "initiative", "hp": "hp", "hpmax": "hp_max"}          # поле формы → ключ строки в combat_state


def turn_key(rnd, cbid):
    """Чей ход и в каком раунде. По нему видно, что ход успел смениться."""
    return f"{rnd}:{cbid}"


def stamp(combat):
    """Значение скрытого поля seen для таблицы боя (templates/_combat.html): строки — как они напечатаны в полях."""
    rows = {str(it["id"]): {f: "" if it.get(k) is None else str(it[k]) for f, k in FIELDS.items()} for it in combat["entries"]}
    turn = turn_key(combat["round"], combat["current"]["id"]) if combat.get("current") else ""
    return json.dumps({"turn": turn, "rows": rows}, separators=(",", ":"))


def _data(raw):
    try:
        out = json.loads(raw or "null")
    except ValueError:
        out = None
    return out if isinstance(out, dict) else None


def _num(raw):
    try:
        return int(str(raw).strip())
    except ValueError:
        return None


class Seen:
    """Присланная таблица боя. Без поля seen (страница открыта до обновления сайта) изменённым считается всё присланное."""

    def __init__(self, form):
        self.form = form
        data = _data(form.get("seen")) or {}
        self.rows = data["rows"] if isinstance(data.get("rows"), dict) else {}
        self.turn = data.get("turn") or ""

    def turn_passed(self, cb, order):
        """На экране Мастера был уже не нынешний ход. Не прислали, чей ход он видел, — считаем, что нынешний."""
        now = turn_key(cb["round"], order[min(cb["turn"], len(order) - 1)]["id"]) if order else ""
        return bool(self.turn and now and self.turn != now)

    def has(self, rid):
        return any(f"{f}_{rid}" in self.form for f in FIELDS)

    def changed(self, field, rid):
        """Что Мастер вписал в поле строки, или None, если поля не прислали или он его не трогал."""
        raw = self.form.get(f"{field}_{rid}")
        if raw is None:
            return None
        row = self.rows.get(str(rid))
        raw = raw.strip()
        return None if isinstance(row, dict) and row.get(field) == raw else raw


class SeenEffects:
    """Присланное окно «Эффекты» или «Состояния». Нетронутое берётся из st, какое оно сейчас; тронутое — из окна.
    Без поля was (страница открыта до обновления сайта) тронутым считается всё."""

    def __init__(self, form):
        self.form, self.was = form, _data(form.get("was"))

    def conds(self, st):
        """[(состояние, раунды)] — для tracker.set_effects."""
        sent = {k: _num(self.form.get(f"cond_rounds_{k}", "")) for k in self.form.getlist("cond")}
        if self.was is None:
            return list(sent.items())
        old = self.was.get("conds")
        old = {k: v or None for k, v in old.items()} if isinstance(old, dict) else {}
        out = {c["key"]: c["rounds"] for c in st["conditions"]}
        for k in [*sent, *(k for k in old if k not in sent)]:
            if k not in sent:
                out.pop(k, None)
            elif k not in old or sent[k] != old[k]:
                out[k] = sent[k]
        return list(out.items())

    def exhaustion(self, st):
        n = _num(self.form.get("exhaustion", ""))
        if n is None or self.was is not None and n == (self.was.get("exhaustion") or 0):
            return st["exhaustion"]
        return max(0, min(6, n))

    def temp(self, st):
        n = _num(self.form.get("temp", ""))
        if self.was is not None:
            n = n or 0                      # поле очистили — временных хитов нет
            if n == (self.was.get("temp") or 0):
                n = None
        return st["temp"] if n is None else max(0, n)

    def conc(self, st):
        """(заклинание, раунды), если концентрацию надо поменять; None — не трогать."""
        spell, rounds = (self.form.get("conc_spell") or "").strip(), _num(self.form.get("conc_rounds", ""))
        if self.was is not None:
            old = self.was.get("conc")
            old = old if isinstance(old, dict) else {}
            name = str(old.get("spell") or "").strip()
            if (spell, rounds) == (name, old.get("rounds") or None):
                return None
            if spell in ("", name) and ((st["conc"] or {}).get("spell") or "").strip() != name:
                return None                 # правили концентрацию, которой уже нет: новую не обрываем
        return spell, rounds
