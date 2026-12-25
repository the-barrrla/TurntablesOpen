"""F-054: свой класс из мастерской, к которому не сделали ни одного подкласса. С уровня выбора подкласса выбирать нечего:
чек готовности не должен держать героя ошибкой, которую не исправить, и героя можно отправить Мастеру. Редактор, чек и
страница повышения говорят одно и то же — у класса подклассов пока нет. Мастерская показывает это у карточки класса."""
import json
import re

from forge_kit import *

pl = client("pl", create=False)
BASE = {"race": "tiefling", "subrace": "", "background": "sailor", "alignment": "ng", "ability_method": "standard", "choices": {}, "feats": ["tough"],
        "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}}
page = lambda c, url: c.get(url).get_data(as_text=True)          # noqa: E731
hid, tick = tor["id"], [0]


def wear_as(cls, level, approval="draft"):
    """Лист героя напрямую; updated_at меняется — чек готовности считается заново."""
    tick[0] += 1
    x("UPDATE characters SET data = ?, approval = ?, updated_at = ? WHERE id = ?",
      (json.dumps({**BASE, "class": cls, "level": level}, ensure_ascii=False), approval, f"{A.now()}.{tick[0]}", hid))


def problems():
    with A.app.test_request_context():
        A.session["user_id"] = tor["owner_id"]
        return A.character_problems(A.get_character(hid))


def about_sub():
    return [p for p in problems() if "подкласс" in p["text"].lower()]


def send_button():
    m = re.search(r'<button class="btn" name="action" value="submit"([^>]*)>', page(pl, f"/character/{hid}"))
    return m.group(1) if m else None


keeper = save("class", klass("Страж маяка"))
ok(D.CLASSES_BY_ID[keeper]["subclasses"] == [] and D.CLASSES_BY_ID[keeper]["subclass_level"] == 3, "свой класс в игре: подклассов нет, выбор подкласса — с 3 уровня")

# ---------------- чек готовности и отправка Мастеру ----------------
wear_as(keeper, 3)
subs, errors = about_sub(), [p["text"] for p in problems() if p["level"] == "error"]
ok(len(subs) == 1 and subs[0]["level"] == "warn", f"чек: про подкласс одно замечание, и это не ошибка: {subs}")
ok("их пока нет" in subs[0]["text"] and "Страж маяка" in subs[0]["text"] and "он нужен с" not in subs[0]["text"], f"замечание называет причину — подклассов у класса нет: {subs[0]['text']}")
ok(not errors, f"других ошибок у этого листа нет: {errors}")
btn = send_button()
ok(btn is not None and "disabled" not in btn, f"кнопка «Отправить на согласование» включена: {btn!r}")
r = pl.post(f"/character/{hid}/approval", data={"csrf_token": pl.t, "action": "submit"})
ok(r.status_code == 302 and q("SELECT approval FROM characters WHERE id = ?", (hid,))[0]["approval"] == "pending", "героя 3 уровня без подкласса можно отправить Мастеру")
ok(A.book_rules.class_closed(A.rules_of({}), D.CLASSES_BY_ID[keeper]) is False, "класс без подклассов «выключенным в кампании» не считается")

# до уровня выбора подкласса замечания нет вовсе
wear_as(keeper, 2)
ok(not about_sub(), "на 2 уровне про подкласс ни слова")

# ---------------- страница повышения: та же правда ----------------
wear_as(keeper, 2, "approved")
gm.post(f"/campaign/{cid_}/levelup", data={"csrf_token": gm.t, "pc": [hid]})
lid = q("SELECT id FROM levelups WHERE character_id = ? AND status = 'pending'", (hid,))[0]["id"]
html = page(pl, f"/levelup/{lid}")
ok("у этого класса вариантов пока нет" in html and "Мастер выключил в кампании все варианты" not in html, "повышение до 3 уровня: «у этого класса вариантов пока нет»")

# ---------------- книжный класс: выбор по-прежнему обязателен ----------------
wear_as("fighter", 3)
need = about_sub()
ok(len(need) == 1 and need[0]["level"] == "error" and "он нужен с 3 уровня" in need[0]["text"], f"воин 3 уровня без архетипа — ошибка, как раньше: {need}")
ok("disabled" in send_button(), "и кнопка отправки выключена")

# ---------------- редактор: карточка класса и подсказка под выбором подкласса ----------------
src = open(A.os.path.join(A.app.root_path, "templates", "character_edit.html"), encoding="utf-8").read()
ok("у класса их пока нет" in src and "У этого класса подклассов пока нет" in src, "редактор различает «выключены в кампании» и «у класса их нет»")

# ---------------- мастерская: число подклассов и подсказка у карточки ----------------
html = page(gm, "/ref/forge")
ok("подклассов: 0" in html and "Подклассов нет: с 3 уровня героям будет нечего выбрать" in html, "мастерская: у класса без подклассов есть подсказка")
fire = {**F.new_subclass(keeper), "name": "Смотритель огня", "feats": [feat(3, "Пламя маяка")]}
sub = save("subclass", fire, "draft")
html = page(gm, "/ref/forge")
ok("подклассов: 0" in html and "Подклассы пока не в игре: с 3 уровня героям будет нечего выбрать" in html, "подкласс в черновике — героям всё ещё нечего выбрать, подсказка говорит об этом")
wear_as(keeper, 3)
ok(about_sub()[0]["level"] == "warn", "и чек по-прежнему не держит героя")
save("subclass", fire, "ready", sub)
html = page(gm, "/ref/forge")
ok("подклассов: 1" in html and "Подклассов нет" not in html and "пока не в игре" not in html, "подкласс в игре — подсказки нет, счётчик 1")
wear_as(keeper, 3)
need = about_sub()
ok(len(need) == 1 and need[0]["level"] == "error" and "он нужен с 3 уровня" in need[0]["text"], f"появился подкласс — выбор снова обязателен: {need}")
print("ALL OK")
