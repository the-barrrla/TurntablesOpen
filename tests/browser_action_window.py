"""Окно «Действие» в настоящем браузере, как им пользуется человек: ничего не выбрано заранее, чем и кого складываются в строку,
пишут выпавшее, «?», «Добавить», строка хода сбоку, вторая атака, «Как в прошлый раз». Планшет стоя, ничего не вылезает.
Запускается отдельно: python tests/browser_action_window.py [папка для снимков]
"""
import json
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
threading.Thread(target=make_server("127.0.0.1", 5049, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = "http://127.0.0.1:5049", sys.argv[1] if len(sys.argv) > 1 else ""
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]


def upd(ch, **kw):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (ch,))[0]["data"])
    d.update(kw)
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), ch))


def item(owner, name, kind, data, qty=1):
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, 1, ?, 0, ?)", (owner, name, kind, qty, json.dumps(data, ensure_ascii=False), A.now()))


x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"xp": "award", "group_turns": False}), cid))
upd(torin, **{"class": "barbarian", "level": 5, "feats": ["gwm"], "abilities_base": {"str": 18, "dex": 14, "con": 16, "int": 8, "wis": 12, "cha": 10}})
axe = item(torin, "Секира", "weapon", {"equipped": True, "srd": "greataxe", "damage": "1к12", "dtype": "рубящий", "props": ["heavy", "two_handed"], "proficient": True})
sword = item(torin, "Пылающий меч", "weapon", {"equipped": True, "srd": "longsword", "damage": "1к8", "versatile": "1к10", "dtype": "рубящий", "extra_damage": "1к6 огнём", "props": ["versatile"], "proficient": True})
brew = item(torin, "Бабушкин отвар", "consumable", {"notes": "Лечит 1к8+1"})
SP = ["ice-knife", "fire-bolt", "magic-missile", "fireball", "hold-person", "misty-step", "counterspell", "scorching-ray", "ray-of-sickness", "summon-fey"]
upd(elara, **{"class": "wizard", "level": 5, "abilities_base": {"str": 8, "dex": 14, "con": 14, "int": 18, "wis": 12, "cha": 10}, "spell_ids": SP, "prepared_ids": SP})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}, {"enemy_pick": "Взрослый красный дракон", "enemy_count": "1", "hp_mode": "std"}])})
with A.app.test_request_context():
    st_ = A.load_char_state(elara)
    st_["resources"] = [{"key": "", "name": "Магическое восстановление", "cur": 1, "max": 1, "reset": "long"}]
    A.save_char_state(elara, st_)
    A.get_db().commit()
g1, g2 = [r["id"] for r in q("SELECT id FROM combatants WHERE kind='enemy' AND name LIKE 'Гоблин%' ORDER BY id")]
x("UPDATE combatants SET hp=60, hp_max=60 WHERE kind='enemy'")
order = {f"pc:{torin}": 20, f"pc:{elara}": 15}
for k, v in order.items():
    x("UPDATE combatants SET initiative=? WHERE kind='pc' AND ref_id=?", (v, k[3:]))
x("UPDATE combatants SET initiative=1 WHERE kind='enemy'")
errors = []

with sync_playwright() as pw:
    try:
        b = pw.chromium.launch()
    except Exception:
        b = pw.chromium.launch(channel="msedge")

    def enter(who, w=820, h=1180):
        ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", has_touch=True, service_workers="block")
        # окно «Инициатива» и подобные — не про это
        ctx.add_init_script("addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = '.check-modal { display: none !important; }'; document.head.append(s); })")
        p = ctx.new_page()
        p.set_default_timeout(9000)
        p.on("pageerror", lambda e: errors.append(str(e) + " " + str(getattr(e, "stack", ""))[:400]) if "ViewTransition" not in str(e) else None)
        p.goto(BASE + "/login")
        p.fill("[name=username]", who); p.fill("[name=password]", "secret12"); p.press("[name=password]", "Enter")
        p.wait_for_load_state("load")
        return p

    def go(p, actor, more=""):
        p.goto(f"{BASE}/campaign/{cid}/action?actor={actor}{more}")
        p.wait_for_function("document.querySelector('.aw.is-ready')")
        p.wait_for_timeout(500)

    src = lambda p, s, v: (p.click(f'[data-sel="{s}"][data-v="{v}"]'), p.wait_for_timeout(200))      # noqa: E731
    aim = lambda p, *ks: ([p.click(f'.aw-t[data-k="{k}"]') for k in ks], p.wait_for_timeout(500))      # noqa: E731
    tab = lambda p, t: (p.click(f".aw-tabs label:has(input[value={t}])"), p.wait_for_timeout(200))      # noqa: E731
    act = lambda p, a, v: (p.locator(f'[data-a="{a}"][data-v="{v}"]:visible').first.click(), p.wait_for_timeout(200))      # noqa: E731
    say = lambda p: " ".join(p.inner_text("#aw-say").split())      # noqa: E731
    seen = lambda p, s: p.locator(s + ":visible").count()      # noqa: E731
    val = lambda p, n: p.evaluate("n => { const e = document.getElementById('action-form').elements[n]; return e ? e.value : null; }", n)      # noqa: E731
    ghosts = lambda p: p.evaluate("[...document.querySelectorAll('.aw .nt')].filter(e => e.getClientRects().length).map(e => e.id || e.className)")      # noqa: E731
    G1, G2, T, E = f"en:{g1}", f"en:{g2}", f"pc:{torin}", f"pc:{elara}"
    last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC LIMIT 1")[0]["text"]      # noqa: E731

    p = enter("pl")
    go(p, T)
    ok(not seen(p, "#aw-picked") and not p.locator("[data-sel][aria-checked=true]").count() and p.is_disabled("#action-submit"), "ничего не выбрано заранее, записать нечего")
    src(p, "src-weapon", axe)
    ok(say(p) == "Выберите цель" and seen(p, f'[data-sel=src-weapon][data-v="{sword}"]'), "выбрали оружие — просит цель, список ещё на виду")
    aim(p, G2)
    ok(p.inner_text(".aw-way").split() == ["Секира", "→", "Гоблин", "2"] and not seen(p, "[data-sel=src-weapon]"), "чем и кого — одна строка")
    act(p, "pick", "t"); aim(p, G1)
    ok("Гоблин 1" in p.inner_text(".aw-way") and "Секира" in p.inner_text(".aw-way"), "нажали на цель — сменилась только цель")
    p.click("#action-submit")
    ok("Впишите к20" in say(p) and "запишите так" in say(p) and p.inner_text("#action-submit").strip() == "Записать так", "не хватает к20 — говорит чего и предлагает записать так")
    act(p, "info", "reckless"); p.wait_for_timeout(500)
    ok("преимуществом" in p.inner_text(".aw-info:visible"), "«?» — коротко")
    p.click(".aw-info .linkbtn:visible")
    ok(len(p.inner_text(".aw-info:visible")) > 250, "«?» — полный текст"); act(p, "info", "reckless")
    ok(not seen(p, ".aw-info"), "и закрылось")
    p.fill("#atk-d1", "14"); p.click("#atk-go"); p.wait_for_selector(".atk-verdict"); p.wait_for_timeout(300)
    ok(p.evaluate("document.activeElement.id") == "aw-n", "попал — курсор в уроне")
    p.keyboard.type("7")
    ok(p.inner_text("#aw-tot") == "11" and val(p, "amount") == "11", "7 + 4 = 11 складывает сайт")
    p.fill("#aw-n", "15")
    ok("от 1 до 12" in p.inner_text("#aw-range"), "больше, чем бывает на к12, — подсказка"); p.fill("#aw-n", "7")
    p.click("#ko-row label")
    if OUT:
        p.screenshot(path=f"{OUT}/aw-attack.png")
    with p.expect_navigation():
        p.click("#action-submit")
    p.wait_for_function("document.querySelector('.aw.is-ready')"); p.wait_for_timeout(700)
    ok("Удар: Секира" in last() and "11" in last(), "в логе: " + last())
    ok("Атака 2 из 2" in p.inner_text(".aw-chain") and "Гоблин 1" in p.inner_text(".aw-way"), "вторая атака помнит оружие и цель")

    p.click('[data-a=pick][data-v=all]:visible'); src(p, "src-weapon", sword)
    ok(say(p) == "Выберите цель", "«Сменить» — и оружие, и цель"); aim(p, G2)
    p.fill("#atk-d1", "20"); p.click("#atk-go"); p.wait_for_selector(".atk-verdict"); p.wait_for_timeout(500)
    ok(p.inner_text("#aw-nl") == "Выпало на 2к8" and "Выпало на 2к6" in p.inner_text(".dmg-part"), "крит удваивает кости и основного урона, и огня")
    act(p, "alt", "1")
    ok(p.inner_text("#aw-nl") == "Выпало на 2к10", "двумя руками — 2к10")
    p.click("[data-turn-slot=line]:visible [data-g=reaction]"); p.wait_for_selector(".aw-pan")
    r = p.evaluate("(() => { const r = document.querySelector('.aw-pan').getBoundingClientRect(); return [Math.round(r.right) === innerWidth, r.left > innerWidth / 3]; })()")
    ok(r == [True, True] and "Атака по возможности" in p.inner_text(".aw-pan"), "список реакций — сбоку, бросок остаётся на виду")
    if OUT:
        p.screenshot(path=f"{OUT}/aw-line.png")
    p.keyboard.press("Escape")
    ok(not p.locator(".aw-pan").count(), "Esc закрывает список")

    go(p, T)
    ok(seen(p, "#repeat-last") and "Гоблин 1" in p.inner_text("#repeat-last"), "«Как в прошлый раз» предлагает прошлый удар")
    p.click("#repeat-last"); p.wait_for_timeout(700)
    ok("Секира" in p.inner_text(".aw-way") and "Гоблин 1" in p.inner_text(".aw-way") and seen(p, "#atk-d1"), "и заполняет всё, кроме чисел")
    tab(p, "item")
    p.fill('.aw-list:not(.nt) [data-find]', "отвар") if seen(p, "[data-find]") else None
    src(p, "src-item", brew); aim(p, E); p.fill("#aw-n", "6")
    ok(say(p).startswith("Бабушкин отвар → Элара") and "7 хитов" in say(p) and val(p, "use_item") == str(brew), "своё зелье: 6 + 1 = 7 хитов: " + say(p))
    tab(p, "attack")
    ok(p.is_disabled("#action-submit") and val(p, "amount") == "" and not p.locator("input[name=target]:checked").count(), "другая вкладка — с чистого листа")
    src(p, "src-weapon", "")
    ok(p.evaluate("document.activeElement.id") == "own-weapon", "«Своё» — курсор в названии")
    p.keyboard.type("ножка стула"); aim(p, G1); act(p, "man", "hit"); p.fill("#aw-n", "4")
    ok("ножка стула" in val(p, "desc") and val(p, "amount") == "4", "своё оружие без броска на сайте")
    tab(p, "other"); src(p, "src-env", "lava")
    ok(val(p, "econ") == "free", "лава: хода не тратит")

    x("UPDATE combats SET turn=1")
    p = enter("pl2")
    go(p, E); tab(p, "spell"); src(p, "src-spell", "fireball"); aim(p, G1, G2); p.fill("#aw-n", "27")
    ok("Кто провалит: 27. Кто спасётся: 13." in p.inner_text(".aw-main") and p.is_checked("#gs_on"), "огненный шар: кому сколько")
    p.click('label:has(input[name=gs_how][value="0"])'); p.click(f'.aw-row[data-k="{G2}"] .aw-half')
    ok([t.strip() for t in p.locator(".aw-got:visible").all_inner_texts()] == ["27", "13"] and not p.is_checked("#gs_on"), "уже бросили: спасся — половина")
    act(p, "pick", "src"); src(p, "src-spell", "magic-missile"); aim(p, G1, G2)
    act(p, "dart", f"{G1}:1"); act(p, "dart", f"{G1}:1"); act(p, "dart", f"{G2}:1")
    ok(p.locator(f'[data-a=dart][data-v="{G1}:1"]').is_disabled(), "стрел всего три")
    ok(p.inner_text("#aw-nl") == "Выпало на 1к4" and p.locator("[data-per]:visible").count() == 0 and say(p) == "Впишите, сколько выпало", "бросок один на все стрелы")
    p.fill("#aw-n", "3"); p.wait_for_timeout(150)
    ok((val(p, f"amt_{G1}"), val(p, f"amt_{G2}"), val(p, "amount")) == ("8", "4", "") and p.inner_text("#aw-tot") == "4", "3 + 1 = 4 каждая: две стрелы — 8, одна — 4")
    ok([t.strip() for t in p.locator(".aw-got:visible").all_inner_texts()] == ["8", "4"] and "Гоблин 1: 8, Гоблин 2: 4 урона" in p.inner_text(".aw-right"), "у каждой цели — готовая сумма")
    p.fill("#aw-n", "5"); ok("от 1 до 4" in p.inner_text("#aw-range"), "на к4 пять не выпадает"); p.fill("#aw-n", "3")
    act(p, "slot", "2")
    ok("из 4" in p.inner_text(".aw-main") and p.input_value("#aw-n") == "3", "ячейка выше — стрел четыре, бросок остался")
    ok(not seen(p, ".aw-x[data-x=res]") and val(p, "slot") == "2", "кнопка ячейки не раскрывает «Трату»")
    act(p, "add", "res")
    ok(not seen(p, "#f-slot") and seen(p, ".aw-x[data-x=res] .aw-f"), "в «Трате» нет второго списка ячеек")
    act(p, "rm", "res")
    ok(val(p, "slot") == "2" and "из 4" in p.inner_text(".aw-main") and not seen(p, ".aw-x[data-x=res]"), "убрали «Трату» — ячейка и стрелы на месте")
    act(p, "pick", "src"); src(p, "src-spell", "hold-person"); aim(p, G1)
    ok(p.locator(".aw-x.brief:visible").count() == 2 and val(p, "cond") == "paralyzed" and val(p, "cond_save_ab") == "wis", "удержание: состояние с повторным спасброском и концентрация — сами")
    act(p, "rm", "cond")
    ok(not seen(p, ".aw-x[data-x=cond]") and val(p, "cond") == "" and val(p, "cond_save_ab") == "", "× у «Состояния» — раздел закрыт, поля пустые")
    act(p, "add", "cond"); ok(seen(p, ".aw-x[data-x=cond] .aw-f"), "«Добавить» — снова поля"); act(p, "rm", "cond"); act(p, "add", "note"); act(p, "rm", "note")
    ok([e.get_attribute("data-x") for e in p.locator(".aw-x:visible").all()] == ["conc"], "× закрывает и пустой раздел")
    act(p, "pick", "src"); src(p, "src-spell", "misty-step")
    ok(val(p, "econ") == "bonus" and not p.is_disabled("#action-submit") and "is-todo" not in p.get_attribute("#action-submit", "class"), "туманный шаг: бонусное, больше ничего не нужно")
    act(p, "pick", "src"); src(p, "src-spell", "fire-bolt"); aim(p, G1); p.wait_for_selector("#atk-d1:visible"); p.fill("#atk-d1", "15"); p.click("#atk-go"); p.wait_for_selector(".atk-verdict"); p.wait_for_timeout(300)
    ok(p.inner_text("#aw-nl") == "Выпало на 2к10", "атака заклинанием: бросок и 2к10 на 5 уровне")
    act(p, "pick", "src"); src(p, "src-spell", "ice-knife"); aim(p, G1); act(p, "slot", "2"); p.wait_for_selector("#atk-d1:visible")
    ok(not seen(p, "#aw-boom") and p.is_disabled("[name=boom_n]"), "ледяной кинжал: до броска атаки о взрыве не спрашивает")
    p.fill("#atk-d1", "2"); p.click("#atk-go"); p.wait_for_selector(".atk-miss"); p.wait_for_timeout(300)
    ok(not seen(p, "#aw-n") and p.inner_text("#boom-nl") == "Выпало на 3к6" and say(p) == "Впишите, сколько выпало на взрыв", "промах: урона нет, а взрыв есть; ячейка 2 круга — 3к6")
    act(p, "pick", "t"); aim(p, G2); p.wait_for_selector("#atk-d1:visible"); p.fill("#atk-d1", "15"); p.click("#atk-go"); p.wait_for_selector(".atk-hit"); p.wait_for_timeout(300)
    ok(p.locator("[name=boom_t]:checked").count() == 1 and p.is_checked(f'[name=boom_t][value="{G2}"]') and val(p, "boom_n") == "", "сменили цель — взрыв вокруг новой, прежнее число стёрто")
    p.fill("#aw-n", "7"); p.click(f'#boom-t label:has([value="{G1}"])'); p.fill("[name=boom_n]", "9"); p.wait_for_timeout(200)
    ok(p.locator("[name=boom_t]:checked").count() == 2 and "7 колющий · взрыв 9" in say(p) and p.inner_text("#aw-nl") == "Выпало на 1к10", "попал: удар одному, взрыв обоим: " + say(p))
    act(p, "pick", "src"); src(p, "src-spell", "ray-of-sickness"); aim(p, G1); p.wait_for_selector("#atk-d1:visible")
    ok(not seen(p, "#aw-boom") and p.is_disabled("[name=boom_n]"), "другое заклинание — взрыва нет")
    p.fill("#atk-d1", "2"); p.click("#atk-go"); p.wait_for_selector(".atk-miss"); p.wait_for_timeout(300)
    ok(not seen(p, "#aw-n") and not p.is_checked("#gs_on") and "отравлен" not in p.inner_text(".aw-right").lower(), "промах «Лучом болезни»: ни урона, ни спасброска, ни яда")
    go(p, E); tab(p, "spell"); src(p, "src-spell", "ray-of-sickness"); aim(p, G1)
    p.click("#atk-manual"); act(p, "man", "hit"); p.fill("#aw-n", "9"); p.wait_for_timeout(200)
    ok(p.is_checked("#gs_on") and val(p, "gs_half") == "all" and val(p, "cond") == "poisoned" and "Кто провалит: 9. Кто спасётся: 9." in p.inner_text(".aw-main"), "попал: урон весь, а спасбросок решает только яд")
    ok(not ghosts(p), f"скрытое не просвечивает: {ghosts(p)}")
    act(p, "pick", "src"); src(p, "src-spell", "summon-fey"); ok(not seen(p, "#targets-fs"), "призыв: «По кому» не спрашивает")
    act(p, "add", "aim"); ok(seen(p, "#targets-fs"), "но цель можно добавить")
    act(p, "pick", "src"); src(p, "src-spell", "scorching-ray"); aim(p, G1, G2)
    ok("Лучей: 3" in p.inner_text(".aw-spell") and p.locator(".aw-row:visible .aw-stp:visible").count() == 2 and say(p) == "Отметьте, сколько попало", "палящий луч: сколько лучей попало в каждую цель")
    act(p, "dart", f"{G1}:1"); act(p, "dart", f"{G1}:1"); p.fill(f'[data-per="{G1}"]', "15"); p.wait_for_timeout(200)
    ok("4к6" in p.inner_text(f'.aw-row[data-k="{G1}"]') and (val(p, f"amt_{G1}"), val(p, f"amt_{G2}")) == ("15", "0") and "Гоблин 1: 15 урона" in p.inner_text(".aw-right"), "два луча в одного: 4к6, во второго — ни одного")
    act(p, "pick", "src"); src(p, "src-spell", "counterspell"); p.fill("[name=cs_level]", "5"); p.wait_for_timeout(200)
    ok("Нужно 15" in p.inner_text("#cs-note"), "контрзаклинание против 5 круга: нужна проверка")
    p.fill("[name=cs_d]", "11")
    ok("Прервано" in p.inner_text("#cs-note") and p.inner_text("#cs-tot") == "15", "11 + 4 = 15 — прервано")
    ok(p.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, "ничего не вылезает вбок")
    x("UPDATE combats SET turn=2")
    drake = q("SELECT id FROM combatants WHERE name LIKE '%дракон%'")[0]["id"]
    p = enter("gm")
    go(p, f"en:{drake}"); src(p, "src-monster", 7)
    ok("проверку Мудрости" in p.inner_text(".aw-main") and not seen(p, "#targets-fs") and not seen(p, "#atk-in") and "is-todo" not in p.get_attribute("#action-submit", "class"), "«Обнаружение» дракона: текст, без цели и броска")
    act(p, "pick", "src"); src(p, "src-monster", 8); aim(p, T); p.wait_for_selector("#atk-d1:visible")
    ok("2к8+8" in p.inner_text(".aw-main"), "«Атака хвостом» — числа «Хвоста»")
    b.close()
ok(not errors, f"ошибок JavaScript нет: {errors[:3]}")
print("ALL OK")
