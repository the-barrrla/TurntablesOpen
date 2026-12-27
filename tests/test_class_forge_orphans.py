"""Мастерская классов (CS-13): правка, после которой герои молча остались бы без подкласса, не сохраняется —
свой подкласс нельзя перевести на другой класс, а книжный нельзя убрать из «подойдут», пока он выбран у героя."""
import html

from forge_kit import *


def store(kind, v, rid, status="ready"):
    r = gm.post(f"/ref/forge/{rid}", data={"csrf_token": gm.t, "data": json.dumps(v, ensure_ascii=False), "status": status})
    return r.status_code, re.sub(r"\s+", " ", html.unescape(r.get_data(as_text=True)))


def rec(rid):
    return json.loads(q("SELECT data FROM own_classes WHERE id = ?", (int(rid[4:]),))[0]["data"])


def sub_of(ch):
    return (sheet(ch)["calc"].get("subclass") or {}).get("name")


# ---------- свой класс со своим подклассом и книжным «Чемпионом» из подходящих
guard = klass("Рунный страж", sub_level=3, borrow=["fighter/champion", "fighter/battlemaster"],
              feats=[feat(1, "Руны", b("counter", name="Руны", n=5, back="long"))])
cid = save("class", guard)
hammer = {**F.new_subclass(cid), "name": "Путь молота", "feats": [feat(3, "Каменная кожа", b("counter", name="Каменная кожа", n=3, back="long"))]}
sid = save("subclass", hammer)

# ---------- 1. свой подкласс у героя: перевести его на другой класс нельзя
wear(tor, **{"class": cid, "subclass": sid, "level": 8})
ok(sub_of(tor) == "Путь молота", "у героя подкласс «Путь молота»")
code, page = store("subclass", {**hammer, "cls": "fighter"}, sid)
ok(code == 400 and "Класс сменить нельзя: этот подкласс есть у героев (Торин). Сначала выберите им другой подкласс." in page, f"перевод подкласса на другой класс — отказ с именами героев: {code}")
ok(rec(sid)["cls"] == cid and sub_of(tor) == "Путь молота", "запись не изменилась, подкласс у героя на месте")
code, page = store("subclass", {**hammer, "desc": "Новое описание."}, sid)
ok(code == 302 and rec(sid)["desc"] == "Новое описание.", "остальные правки того же подкласса сохраняются")
code, page = store("subclass", hammer, sid, "draft")
ok(code == 400 and "В черновик нельзя" in page, "в черновик по-прежнему нельзя")
code, page = store("subclass", hammer, sid, "archived")
ok(code == 302, "в архив можно: герой подкласс сохраняет")
ok(sub_of(tor) == "Путь молота", "после архива подкласс у героя на месте")
# многоклассовый герой держит подкласс так же
wear(tor, **{"class": "fighter", "level": 8, "class_path": ["fighter"] * 4 + [cid] * 4, "subclasses": {cid: sid}, "subclass": ""})
code, page = store("subclass", {**hammer, "cls": "fighter"}, sid)
ok(code == 400 and "Класс сменить нельзя" in page, "у героя с двумя классами — тот же отказ")
# у героя другой подкласс — переводить можно
wear(tor, **{"class": cid, "subclass": "champion", "level": 8})
code, page = store("subclass", {**hammer, "cls": "fighter"}, sid)
ok(code == 302 and rec(sid)["cls"] == "fighter", f"героев с подклассом нет — класс меняется: {code}")

# ---------- 2. книжный подкласс из «подойдут» выбран у героя: убрать его нельзя
ok(sub_of(tor) == "Чемпион", "у героя своего класса книжный «Чемпион»")
code, page = store("class", {**guard, "borrow": ["fighter/battlemaster"]}, cid)
ok(code == 400 and "Убрать из подходящих нельзя: «Чемпион» выбран у героев этого класса (Торин). Сначала выберите им другой подкласс." in page, f"убрать выбранный книжный подкласс — отказ: {code}")
ok(sorted(rec(cid)["borrow"]) == ["fighter/battlemaster", "fighter/champion"] and sub_of(tor) == "Чемпион", f"запись не изменилась, подкласс у героя на месте: {rec(cid)['borrow']}, {sub_of(tor)}")
code, page = store("class", {**guard, "borrow": ["fighter/champion"]}, cid)
ok(code == 302 and rec(cid)["borrow"] == ["fighter/champion"], "убрать тот, которого ни у кого нет, можно")
code, page = store("class", {**guard, "borrow": ["fighter/champion", "fighter/eldritch"], "desc": "Стражи рун."}, cid)
ok(code == 302 and rec(cid)["desc"] == "Стражи рун.", "добавить подкласс и править остальное можно")
# «Чемпион» у героя другого класса не мешает
wear(tor, **{"class": "fighter", "subclass": "champion", "level": 8})
code, page = store("class", {**guard, "borrow": []}, cid)
ok(code == 302 and rec(cid)["borrow"] == [], "«Чемпион» у бойца — не помеха: у своего класса его уже никто не держит")
print("ALL OK")
