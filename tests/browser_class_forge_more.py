"""Мастерская классов в браузере, вторая часть: конструктор считает то же, что сервер, — хиты за уровень формулой, подготовка у подкласса;
новые части механики в форме; карточка «Мультикласс» на ширме. Планшет, телефон, большой экран, светлая и тёмная тема.
Запускается отдельно: python tests/browser_class_forge_more.py [папка для снимков] [часть]
Без части все они идут одновременно, каждая своим процессом со своей базой и портом.
"""
import json
import logging
import subprocess
import sys
import threading

PARTS = ["hp", "form", "magic", "rest", "bricks", "kit"]
OUT, PART = (sys.argv + ["", ""])[1:3]
if __name__ == "__main__" and not PART:
    runs = [(part, subprocess.Popen([sys.executable, __file__, OUT, part], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")) for part in PARTS]
    bad = []
    for part, run in runs:
        text = run.communicate(timeout=150)[0]
        print(f"— {part}\n{text}")
        if run.returncode or "ALL OK" not in text:
            bad.append(part)
    print(f"НЕ ПРОШЛО: {', '.join(bad)}" if bad else "ALL OK")
    sys.exit(bool(bad))

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed
from turntables import class_forge as F, class_options as CO, dnd_data as D

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT = 5064 + PARTS.index(PART)
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"
errors = []


def enter(b, who, w, h, touch=True):
    p = b.new_context(viewport={"width": w, "height": h}, has_touch=touch, is_mobile=touch and w < 900, service_workers="block").new_page()
    p.set_default_timeout(25000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    p.goto(BASE + "/login")
    p.fill("[name=username]", who)
    p.fill("[name=password]", "secret12")
    p.press("[name=password]", "Enter")
    p.wait_for_load_state("load")
    return p


def shot(p, name, sel=None):
    if OUT:
        if sel:          # прилипшие полосы легли бы поверх снимка
            p.add_style_tag(content=".topbar, .hb-foot { position: static !important }")
        p.wait_for_timeout(300)
        (p.locator(sel).first if sel else p).screenshot(path=os.path.join(OUT, name + ".png"))


def unfold(p, name):
    """Развернуть умение в форме."""
    p.locator(".forge-ft > summary", has_text=name).first.click()
    p.wait_for_timeout(250)


def brick(t, **kw):
    return {"t": t, **kw}


def feat(lvl, name, *blocks, **kw):
    return {"lvl": lvl, "name": name, "desc": "Текст для игрока.", "blocks": [dict(x, id=f"b{i}") for i, x in enumerate(blocks, 1)], **kw}


def store(kind, v, status="ready"):
    v, errs = F.clean(kind, v)
    ok(not errs, f"«{v['name']}» принят: {errs[:2]}")
    with A.app.app_context():
        return F.save(A.get_db(), kind, v, status)


def klass(name, **kw):
    return {**F.new_class(), "name": name, "main": ["wis"], "hit_die": 8, "saves": ["con", "wis"], "skill_count": 0, "feats": [feat(1, "Начало")], **kw}


def num0(n):
    return {"k": "n", "plus": n}


def num(v):
    return brick("num", what="hp_lvl", v=v)


BASE_AB = {"str": 10, "dex": 14, "con": 14, "int": 12, "wis": 16, "cha": 10}
tough = store("class", klass("Крепыш", feats=[
    feat(1, "Мудрая плоть", num({"k": "wis", "plus": 0})), feat(3, "Закалка", num({"by": [[3, 1], [6, 2]]})), feat(5, "Опыт", num({"k": "half_prof", "plus": 1})),
    feat(6, "Тропа", brick("pick", name="Тропа", n=1, items=[{"name": "Камень", "desc": "Крепче.", "blocks": [num({"k": "prof", "plus": 0})]}, {"name": "Вода", "desc": "Быстрее.", "blocks": []}]))]))
star = store("subclass", {**F.new_subclass("fighter"), "name": "Звездочёт", "feats": [feat(3, "Мудрость звёзд")],
                          "magic": {**F.new_magic(), "kind": "third", "ability": "wis", "prep": "prepared", "lists": ["wizard"], "schools": ["Прорицание", "Ограждение"], "cantrips": {"by": [[3, 2], [10, 3]]}}})
ward = lambda dt: brick("def", id="b1", resist=[dt])          # noqa: E731
opt = lambda i, name, *bl: {"id": f"v{i}", "name": name, "desc": f"Вариант «{name}» до следующего выбора.", "lvl": 1, "blocks": list(bl)}          # noqa: E731
sealer = store("class", klass("Печатник", feats=[
    feat(1, "Печать стихии", brick("pick", name="Печать стихии", n=1, rest="any", items=[opt(1, "Пламя", ward("fire")), opt(2, "Стужа", ward("cold")), opt(3, "Гром", ward("thunder"))])),
    feat(2, "Знаки", brick("pick", name="Знаки", n=2, rest="long", items=[opt(1, "Сокол"), opt(2, "Змея"), opt(3, "Вол")]))]))
line = klass("Хранитель строя", feats=[
    feat(1, "Аура стойкости", brick("aura", ft=10, save={"k": "wis", "plus": 0}, resist=["fire", "cold"], adv=["sk:stealth"])),
    feat(2, "Гроза могил", brick("hit", when="weapon", per="hit", dice="1к8", dt="излучение", vs=["undead", "fiend"], use="hd")),
    feat(3, "Каменная кровь", brick("stance", econ="rage", ac={"k": "n", "plus": 1}, resist=["cold"]))])
line = store("class", line)
kit = store("subclass", {**F.new_subclass("wizard"), "name": "Набор", "feats": [
    feat(2, "Пепел", brick("sadd", n={"k": "int", "plus": 0}, per=1, dts=["fire"], dt="некротический")),
    feat(2, "Кара", brick("hit", dice="2к8", dt="излучение", when="weapon", circle=True, low=1, step=1, cap=4)),
    feat(2, "Лечение", brick("act", econ="bonus", effect="heal", dice="1к8", plus="int", circle=True, low=2, step=2, area="одно существо")),
    feat(6, "Скакун", brick("beast", forms=["griffon", "wolf"], hp={"k": "lvl", "plus": 0}, ac=num0(2), atk={"k": "prof", "plus": 0}, after=True)),
    feat(6, "Растение", brick("shape", types=["plant"], cr={"by": [[1, "1/2"], [6, "2"]]})),
    feat(10, "Мясник", brick("atk", crit="18", crit_when="melee"), brick("pierce", when="weapon", imm=True))]})
path = next(k for k, v in CO.OPTIONS.items() if k.startswith("c") and v["name"].endswith("Тропа"))


def hero(name, **data):
    return seed.char(name, seed.uid["pl"], {"race": "human", "subrace": "standard", "background": "sage", "abilities_base": BASE_AB, "choices": {}, **data})


def part_hp(b, p):
    """хиты: конструктор и сервер."""
    cases = [("Лис 1", dict([("class", tough), ("level", 1)])), ("Лис 5", {"class": tough, "level": 5}), ("Лис 9", {"class": tough, "level": 9, "choices": {path: ["v1"]}}),
             ("Лис 4+4", {"class": "fighter", "level": 8, "class_path": ["fighter"] * 4 + [tough] * 4, "subclasses": {"fighter": "champion"}}),
             ("Дракон", {"class": "sorcerer", "subclass": "draconic", "level": 7}), ("Гном", {"class": "wizard", "level": 4, "race": "dwarf", "subrace": "hill", "feats": ["tough"]})]
    for name, data in cases:
        i = hero(name, **data)
        p.goto(BASE + f"/character/{i}/edit")
        p.wait_for_function("() => /\\d/.test(document.querySelector('#f-hp').placeholder)")
        p.wait_for_timeout(300)
        seen, want = p.evaluate("(document.querySelector('#f-hp').placeholder.match(/\\d+/) || [''])[0]"), D.compute(json.loads(q("SELECT data FROM characters WHERE id=?", (i,))[0]["data"]))["hp_auto"]
        ok(seen == str(want), f"{name}: в конструкторе {seen} хитов, на сервере {want}")


def part_form(b, p):
    """форма: число за уровень — любая формула."""
    p.goto(BASE + f"/ref/forge/{tough}")
    p.wait_for_selector(".hb-adds")
    unfold(p, "Мудрая плоть")
    unfold(p, "Закалка")
    ok(p.locator("text=Умножается на уровень класса").count() >= 1, "под числом сказано, что оно действует на все уровни сразу")
    shot(p, "hp_form", ".forge-ladder")


def part_magic(b, p):
    """магия подкласса: «Готовит из всего списка»."""
    p.goto(BASE + f"/ref/forge/{star}")
    p.wait_for_selector("#forge-at-magic")
    prep = p.locator("#forge-at-magic select").filter(has=p.locator("option[value=prepared]"))
    ok(prep.input_value() == "prepared" and prep.locator("option").count() == 2 and p.locator("#forge-at-magic >> text=Знает заклинаний").count() == 0, "в форме подкласса есть «Готовит», число известных спрятано")
    prep.select_option("known")
    ok(p.locator("#forge-at-magic >> text=Знает заклинаний").count() == 1, "«Знает» — число известных на месте")
    p.locator("#forge-at-magic select").filter(has=p.locator("option[value=prepared]")).select_option("prepared")
    shot(p, "magic_form", "#forge-at-magic")
    i = hero("Лис-звездочёт", **{"class": "fighter", "subclass": star, "level": 5, "spell_ids": ["light"], "prepared_ids": ["shield"]})
    p.goto(BASE + f"/character/{i}/edit")
    p.wait_for_function("() => /из \\d/.test(document.querySelector('#sp-prep-note').textContent) || document.querySelector('#sp-prep-note').textContent.length > 20")
    note = p.evaluate("document.querySelector('#sp-prep-note').textContent")
    lim = D.compute(json.loads(q("SELECT data FROM characters WHERE id=?", (i,))[0]["data"]))["prep"]["limit"]
    ok("списка «Волшебник»" in note and f"можно {lim}" in note, f"конструктор: {note[:90]}")
    count = p.evaluate("document.querySelector('#sp-count').textContent.replace(/\\s+/g, ' ')")
    ok("Подготовлено на день" in count and "звестные" not in count, f"счёт заклинаний: {count}")
    p.goto(BASE + f"/character/{i}")
    shot(p, "magic_sheet", "#spells")
    p.goto(BASE + f"/character/{i}/prepare")
    shot(p, "magic_prepare")


def part_rest(b, p):
    """«Что дал отдых»: смена выбора своего класса."""
    p.goto(BASE + f"/ref/forge/{sealer}")
    p.wait_for_selector(".hb-adds")
    unfold(p, "Печать стихии")
    ok(p.locator(".forge-ft select").filter(has=p.locator("option[value=any]")).first.input_value() == "any", "в форме — «Когда можно сменить»")
    shot(p, "rest_form", ".forge-ladder")
    seal = next(k for k, v in CO.OPTIONS.items() if k.startswith("c") and v["name"].endswith("Печать стихии"))
    i = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps({"race": "human", "subrace": "standard", "class": sealer, "level": 5, "abilities_base": BASE_AB, "choices": {seal: ["v1"]}}), i))
    gm = client("gm", admin=True, create=False)          # отдых один на все размеры: сцены прошлых отдыхов заняли бы экран по очереди
    gm.post(f"/campaign/{seed.cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [str(i)], "night": "calm"})
    for w, h in ((1180, 820), (820, 1180), (375, 812)):
        pl = enter(b, "pl", w, h)
        pl.wait_for_selector(".rsm-todo", timeout=15000)
        pl.wait_for_timeout(1800)
        names = pl.locator(".rsm-todo .rsm-t b").all_inner_texts()
        ok({"Печать стихии", "Знаки"} <= {n.replace("\u00ad", "").rpartition(": ")[2] for n in names}, f"окно {w}×{h}: {names}")
        ok(pl.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{w}×{h}: ничего не вылезает")
        fold = pl.locator(".rsm-todo.more [data-fold]")
        if fold.count():
            fold.first.click()
            pl.wait_for_timeout(300)
        shot(pl, f"rest_{w}")
        pl.context.close()


def part_bricks(b, p):
    """аура, виды существ, Кость Хитов, облик вместе с яростью: форма и то, что видит союзник."""
    names = ["Аура стойкости", "Гроза могил", "Каменная кровь"]
    for w, h in ((1180, 820), (820, 1180), (375, 812), (1440, 900)):
        f = p if w == 1180 else enter(b, "gm", w, h, w < 1400)
        f.goto(BASE + f"/ref/forge/{line}")
        f.wait_for_selector(".hb-adds")
        for n in names:
            unfold(f, n)
        ok(f.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"форма {w}×{h}: ничего не вылезает")
        for i, n in enumerate(names):
            shot(f, f"brick{i + 1}_{w}", f".forge-ft:has(> summary:has-text('{n}'))")
    econ = p.locator(".forge-block select").filter(has=p.locator("option[value=wild]")).first
    ok(econ.input_value() == "rage" and p.locator(".forge-block >> text=Сколько держится").count() == 0, "«вместе с яростью» — срока и нажатия нет")
    ok(p.locator(".forge-block >> text=Кончится тоже само").count() == 1, "под полем сказано, когда облик кончится")
    econ.select_option("bonus")
    ok(p.locator(".forge-block >> text=Сколько держится").count() == 1, "бонусным действием — срок на месте")
    econ.select_option("rage")
    use = p.locator(".forge-block select").filter(has=p.locator("option[value=hd]"))
    ok(use.first.input_value() == "hd", "«Тратит» — Кость Хитов")
    # союзник рядом с аурой: поле боя, соседние клетки
    ids = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
    base = {"race": "human", "subrace": "standard", "level": 3, "abilities_base": BASE_AB, "choices": {}}
    for n, c in (("Торин", line), ("Элара", "wizard")):
        x("UPDATE characters SET data=? WHERE id=?", (json.dumps({**base, "class": c}), ids[n]))
    from vtt_util import J, add, new_field
    gm = client("gm", admin=True, create=False)
    gm.post(f"/campaign/{seed.cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
    mid = new_field(gm, seed.cid, "Арена", w=1400, h=980, name="Арена 20x14.png", publish=True)
    toks = [add(gm, mid, [[k, r]], x=cx * 70 + 35, y=385)[0] for k, r, cx in (("pc", ids["Торин"], 4), ("pc", ids["Элара"], 5), ("mon", "srd:goblin", 6))]
    J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps(toks))
    gm.post(f"/campaign/{seed.cid}/combat/initiative", data=dict({f"ini_{r['id']}": "12" for r in q("SELECT id FROM combatants")}, csrf_token=gm.t))
    for w, h in ((1180, 820), (820, 1180), (375, 812)):
        pl = enter(b, "pl2", w, h)
        pl.goto(BASE + f"/campaign/{seed.cid}/party")
        chip = pl.locator(".trk-cond .mark-chip", has_text="Аура стойкости").first
        chip.wait_for(state="attached")
        ok("+3 к спасброскам" in chip.inner_text().replace("\u00a0", " ") or "Торин" in chip.text_content(), f"{w}×{h}: в трекере союзника — аура: {chip.text_content()}")
        ok(pl.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"трекер {w}×{h}: ничего не вылезает")
        shot(pl, f"aura_tracker_{w}", ".trk-block.trk-cond:has(.mark-chip)")
        if w == 1180:
            pl.goto(BASE + f"/character/{ids['Элара']}")
            pl.locator("#sheet-saves").scroll_into_view_if_needed()
            pl.locator("[data-key='sv:wis'] .xv").click()
            pl.wait_for_timeout(500)
            shot(pl, "aura_sheet")
        pl.context.close()


# что в открытых частях механики вылезло за рамку, порвалось посреди слова или срезано (длинные варианты списка режутся сами)
TORN = """() => { const o = [];
  for (const b of document.querySelectorAll('.forge-block')) {
    const R = b.getBoundingClientRect(), n = b.querySelector('b').textContent; if (!R.width) continue;
    for (const e of b.querySelectorAll('button, input, label, b')) { const r = e.getBoundingClientRect(); if (r.width && (r.right > R.right + 1 || r.left < R.left - 1)) o.push(n + ': вылезло ' + (e.textContent || e.tagName).trim()); }
    for (const e of b.querySelectorAll('label.check')) { const w = document.createTreeWalker(e, 4); let x;
      while (x = w.nextNode()) for (const m of x.data.matchAll(/[а-яё]{4,}/gi)) { const g = document.createRange(); g.setStart(x, m.index); g.setEnd(x, m.index + m[0].length); if (g.getClientRects().length > 1) o.push(n + ': порвано ' + m[0]); } }
    for (const e of b.querySelectorAll('.ps-btn, .ps-btn *')) if (!e.children.length && e.clientWidth && e.scrollWidth > e.clientWidth + 1 && e.textContent.trim().length < 20) o.push(n + ': срезано ' + e.textContent.trim());
  } return o; }"""


def part_kit(b, p):
    """прибавка к заклинаниям, кости за круг, существо из бестиария, крит с условием, облики, урон сквозь защиту: планшет и телефон."""
    for w, h in ((1180, 820), (820, 1180), (375, 812)):
        f = p if w == 1180 else enter(b, "gm", w, h)
        f.goto(BASE + f"/ref/forge/{kit}")
        f.wait_for_selector(".hb-adds")
        for n in ("Пепел", "Кара", "Лечение", "Скакун", "Растение", "Мясник"):
            unfold(f, n)
        bad = f.evaluate(TORN)
        ok(f.locator(".forge-block:visible").count() == 7 and not bad, f"форма {w}×{h}: семь частей, ничего не срезано и не порвано {bad[:4]}")
        ok(f.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"форма {w}×{h}: ничего не вылезает")
        shot(f, f"kit_{w}", ".forge-ladder")
        beast = f.locator(".forge-block", has=f.locator("b", has_text="Существо из бестиария"))
        find, had = beast.locator("input[placeholder^='Добав']"), beast.inner_text().count(", опасность")
        find.click()
        find.press_sequentially("скелет")
        f.wait_for_timeout(400)
        find.press("ArrowDown")
        find.press("Enter")
        now = [s for s in beast.inner_text().splitlines() if ", опасность" in s]
        ok(len(now) == had + 1 and "келет" in now[-1], f"{w}×{h}: существо нашлось поиском и добавилось: {now}")
        slot = f.locator(".forge-block", has=f.locator("b", has_text="При попадании"))
        slot.locator("label.check", has_text="Тратит ячейку").click()
        ok("Ячейка не ниже круга" not in slot.inner_text(), f"{w}×{h}: без ячейки её круг не спрашивают")
        slot.locator("label.check", has_text="Тратит ячейку").click()
        ok("Ячейка не ниже круга" in slot.inner_text(), f"{w}×{h}: с ячейкой — спрашивают")
        f.locator(".forge-ft-body .hb-add:visible", has_text="Механика").first.click()
        ok(f.evaluate("[...document.querySelectorAll('.forge-kind')].filter(e => e.getClientRects().length).every(e => { const r = e.getBoundingClientRect(), q = e.closest('.forge-ft').getBoundingClientRect(); return r.right <= q.right + 1 && r.left >= q.left - 1; })"), f"{w}×{h}: список частей не срезан")
        if f is not p:
            f.context.close()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    x("UPDATE users SET tutorial_seen=1")          # приветствие новичка закрыло бы собой окна
    globals()["part_" + PART](b, enter(b, "gm", 1180, 820))
    b.close()

ok(not errors, f"ошибок в консоли нет: {errors[:3]}")
print("ALL OK")
