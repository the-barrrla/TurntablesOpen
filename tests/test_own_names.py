"""Одни названия на весь сайт (turntables/own_all.py): кнопка раздела и заголовок формы совпадают, копия — «На основе»,
правка — «Изменить», метка — «своё», плюс — значком. Прежние названия в шаблоны и скрипты не возвращаются."""
import glob
import os
import re
from common import *  # noqa: F401,F403
import seed
from turntables import own_all

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
gm, pl = seed.gm, client("pl", create=False)


def text(c, url):
    return c.get(url).get_data(as_text=True)


def head(c, sec):
    """Кнопки «создать» в шапке раздела: [(подпись, адрес)]."""
    return [(re.sub(r"<[^>]+>", "", t).strip(), u) for u, t in re.findall(r'<a class="btn btn-small hb-new" href="([^"]+)">(.*?)</a>', text(c, "/ref/" + sec))]


# ---- раздел справочника: подпись кнопки = заголовок формы
for sec in ("races", "feats", "backgrounds", "languages", "weapons", "armor", "gear", "tools", "magic", "spells"):
    b = head(gm, sec)
    ok([n for n, _ in b] == [own_all.NEW[sec]], f"{sec}: кнопка «{own_all.NEW[sec]}»: {b}")
    h1 = re.sub(r"<[^>]+>", "", re.search(r"<h1[^>]*>(.*?)</h1>", text(gm, b[0][1]), re.S)[1]).strip()
    ok(h1 == own_all.NEW[sec], f"{sec}: форма называется так же: {h1}")
ok([n for n, _ in head(gm, "classes")] == ["Свой класс"] and text(gm, "/ref/classes/rogue").count("Свой подкласс") == 1, "классы: «Свой класс» в шапке, «Свой подкласс» — в записи класса")
ok("<h1>Свои классы и подклассы</h1>" in text(gm, "/ref/forge"), "страница своих классов")
for sec in ("options", "conditions", "rules", "glossary"):
    ok(head(gm, sec) == [], f"{sec}: своего пока нет — и кнопки нет")
ok([n for n, _ in head(pl, "spells")] == ["Предложить заклинание"] and head(pl, "races") == [] and head(pl, "classes") == [], "игроку — только «Предложить заклинание»")
ok("Мои предложения" in text(pl, "/ref/spells") and "<h1" in text(pl, "/spells/offer"), "и список его предложений рядом")
ok("Изменить оружие</h1>" in text(gm, "/ref/weapons/longsword/edit"), "правка: «Изменить оружие»")

# ---- прежние названия не возвращаются
OLD = re.compile(r"Мастерская классов|Мои заклинания|Мои враги|Своё Мастера<|Сделать сво(?:ё|его) на основе|Свой на основе|Предложить своё|>\s*Править|=\"Править|'Править|Редактировать|⧉ (?:Сде|Скоп|Копи|На осн)|✎ Изменить|[>'\"]\+ (?:Сво|Нов)(?!я строка)")
bad = []
for p in glob.glob(os.path.join(HERE, "templates", "*.html")) + glob.glob(os.path.join(HERE, "static", "*.js")):
    if os.path.basename(p).startswith("updates"):          # прошлые выпуски — как были
        continue
    with open(p, encoding="utf-8") as f:
        body = re.sub(r"\{#.*?#\}|/\*.*?\*/", "", f.read(), flags=re.S)
    bad += [f"{os.path.basename(p)}: {body[max(0, m.start() - 30):m.end() + 20]!r}" for m in OLD.finditer(body)]
ok(not bad, "старые названия: " + "; ".join(bad[:12]))
print("ALL OK")
