"""Игры в таверне в настоящем браузере: Мастер, два игрока на планшетах и телевизор проходят все одиннадцать игр от «Открыть стол» до «Отдать банк».
После каждой партии деньги сверяются, на экранах соседей нет чужих костей, ничего не вылезает за край.
Запускается отдельно: python tests/browser_tavern_games.py [папка для снимков или -] [liar,poker… или sly — только эти части] [порт]
Части независимы: их можно пустить рядом, каждую на своём порту.
"""
import json
import logging
import random
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import money
from turntables import tracker as T

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT = int(sys.argv[3]) if len(sys.argv) > 3 else 5211
PARTS = sys.argv[2].split(",") if len(sys.argv) > 2 else ["liar", "poker", "twenty", "arm", "drink", "knives", "ante", "chess", "rats", "shell", "fist", "sly"]
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{PORT}", (sys.argv[1] if len(sys.argv) > 1 else "").strip("-")
client("tv-screen")
x("UPDATE users SET role='spectator' WHERE username='tv-screen'")
cid = seed.cid
x("INSERT OR IGNORE INTO campaign_members VALUES (?, ?)", (cid, q("SELECT id FROM users WHERE username='tv-screen'")[0]["id"]))
torin, elara = (q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара"))
rnd, errors = random.Random(7), []


def purse(chid, gp):
    s = T.normalize({})
    s["coins"] = {**dict.fromkeys(money.VALUE, 0), "gp": gp}
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data", (chid, json.dumps(s, ensure_ascii=False)))


def whole():
    t = json.loads(q("SELECT data FROM tavern_games WHERE campaign_id=?", (cid,))[0]["data"])
    cash = sum(money.total(json.loads(r["data"])["coins"]) for r in q("SELECT data FROM character_state WHERE character_id IN (?, ?)", (torin, elara)))
    return cash + sum(s["cash"] for s in t["seats"] if s["t"] == "npc") + sum(t["put"].values())


purse(torin, 30)
purse(elara, 30)

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def enter(who, w, h, **kw):
        ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block", **kw)
        p = ctx.new_page()
        p.set_default_timeout(8000)
        p.set_default_navigation_timeout(40000)
        p.on("pageerror", lambda e: errors.append(f"{who}: {e}") if "Transition" not in str(e) else None)
        p.goto(BASE + "/login")
        p.fill("[name=username]", who); p.fill("[name=password]", "secret12"); p.press("[name=password]", "Enter")
        p.wait_for_load_state("load")
        return p

    TAB = {"has_touch": True, "is_mobile": True}
    gm, pl, pl2 = enter("gm", 1180, 820, **TAB), enter("pl", 1180, 820, **TAB), enter("pl2", 820, 1180, **TAB)
    tv = enter("tv-screen", 1920, 1080)
    P = {"Торин": pl, "Элара": pl2}
    for p in (gm, pl, pl2):
        p.goto(f"{BASE}/campaign/{cid}/table")
        if PARTS != ["sly"]:          # опрос раз в 1,5 с растянул бы проверку на минуты; настоящий опрос проверяет часть sly
            p.evaluate("setInterval(() => document.dispatchEvent(new CustomEvent('live-data', {detail: {v: {[document.getElementById('tg-root').dataset.cid]: Math.random()}}})), 250)")
    tv.goto(BASE + "/tv")
    tv.click("#tv-start-btn")

    def shot(p, name, full=True):
        if OUT:
            p.evaluate("scrollTo({top: 0, behavior: 'instant'})")
            size = p.viewport_size          # окно в рост страницы: иначе липкая панель Мастера ляжет поперёк снимка
            if full:
                p.set_viewport_size({"width": size["width"], "height": max(size["height"], p.evaluate("Math.ceil((document.querySelector('.site-footer, footer') || document.body).getBoundingClientRect().top)"))})
            p.wait_for_timeout(350)
            p.screenshot(path=f"{OUT}/{name}.png")
            p.set_viewport_size(size)

    def flat(p, what):
        w = p.evaluate("[document.documentElement.scrollWidth, innerWidth]")
        ok(w[0] <= w[1] + 1, f"{what}: экран шире на {w[0] - w[1]}")

    def state(p):
        return p.evaluate(f"fetch('/campaign/{cid}/table?json=1').then(r => r.json())")

    def ready(p, js, what):
        try:
            p.wait_for_function(js, timeout=9000)
        except Exception:
            raise AssertionError(what)

    def synced():
        n = state(gm)
        sig = json.dumps([n["phase"], n["n"], n["party"]])
        for p in (gm, pl, pl2):
            ready(p, f"document.getElementById('tg-root').dataset.phase === '{n['phase']}'", f"экран не догнал фазу {sig}")
        return n

    def nm(s, k):
        return next(z["name"] for z in s["seats"] if z["k"] == k)

    def tap(p, sel):
        """Нажать, когда экран догонит: ход приходит опросом раз в 1,5 с."""
        p.locator(sel).first.click()
        p.wait_for_function("!document.getElementById('tg-root').hasAttribute('aria-busy')", timeout=20000)

    def at(s, k):
        """Экран, с которого ходит место k: у игрока свой, за НПС — Мастер, выбрав место."""
        name = nm(s, k)
        if name in P:
            return P[name]
        el = gm.locator(f"[data-sel={k}]").first
        if el.get_attribute("aria-pressed") != "true":
            el.click()
        return gm

    def faces(p, vals, what="face"):
        for v in vals:
            tap(p, f"[data-{what}='{v}']")

    def d(n):
        return rnd.randint(1, n)

    def move(s, k):
        g, p = s["g"], at(s, k)
        ready(p, f"document.querySelector('#tg-my .tg-h.on')", f"{s['game']}: экран не показал ход места {nm(s, k)}")
        if s["game"] in ("liar", "poker") and g["stage"] == "roll":
            faces(p, [d(6) for _ in range(g["left"][k] if s["game"] == "liar" else 5)])
            tap(p, "[data-go=dice]")
        elif s["game"] == "liar":
            if g["bid"] and (g["bid"]["n"] >= min(3, g["total"]) or rnd.random() < .3):
                tap(p, "[data-go=doubt]")
            else:
                if g["bid"]:
                    tap(p, "#tg-my [data-n='1']")
                tap(p, "[data-bidface='5']")
                tap(p, "[data-go=bid]")
        elif s["game"] == "poker" and g["stage"] == "swap":
            if rnd.random() < .7:
                tap(p, "[data-cut='0']"); tap(p, "[data-cut='3']"); faces(p, [d(6), d(6)])
            tap(p, "[data-go=reroll]")
        elif s["game"] == "poker":
            tap(p, "[data-go=raise]" if g["ups"] == 0 and p.locator("[data-go=raise]").count() else "[data-go=call]")
        elif s["game"] == "twenty":
            if g["stage"] == "deal":
                faces(p, [d(6) for _ in range(3)]); tap(p, "[data-go=dice]")
            elif g["sum"][k] >= 16:
                tap(p, "[data-go=stop]")
            else:
                faces(p, [d(6)], "val"); tap(p, "[data-go=roll]")
        elif s["game"] in ("arm", "drink", "knives"):
            p.fill("#tg-raw", str(d(20))); tap(p, "[data-go={}]".format({"arm": "push", "drink": "save", "knives": "throw"}[s["game"]]))
        elif s["game"] == "ante":
            q_ = state(p)["own"][k].get("q")
            if g["stage"] == "gap":
                tap(p, "[data-send*=next]")
            elif q_ and q_["kind"] in ("who", "blue"):
                tap(p, "#tg-my [data-send*=pick]")
            else:
                if p.locator("#tg-my [data-pick=card]").count():
                    p.locator("#tg-my [data-pick=card]").nth(d(p.locator("#tg-my [data-pick=card]").count()) - 1).click()
                tap(p, "#tg-my .tg-acts [data-send]:not([disabled])")
        elif s["game"] == "chess":
            moves = state(p)["own"][k]["moves"]
            a = rnd.choice(sorted(moves)); to = rnd.choice(moves[a])
            for cell in (a, to):
                if not p.locator(f"[data-cell='{cell}']").count():
                    tap(p, f"[data-lvl='{int(cell[0]) - 1}']")
                tap(p, f"[data-cell='{cell}']")
                if cell == a and OUT and len(moves[a]) > 4:
                    shot(p, f"1-chess-pick-{p.viewport_size['width']}")
        elif s["game"] == "rats":
            if g["stage"] == "luck":
                faces(p, [d(8)], "val"); tap(p, "[data-send*=luck]")
            else:
                p.fill("#tg-raw", str(d(20))); tap(p, "[data-go=hold]" if g["stage"] == "hold" else "[data-go=run]")
        elif s["game"] == "shell":
            tap(p, f"[data-pick=cup][data-v='{d(3) - 1}']")
            if g["stage"] == "hide":
                p.fill("#tg-raw", str(d(20))); tap(p, "[data-go=hide]")
            else:
                if p.locator("#tg-look").count():
                    p.fill("#tg-look", str(d(20))); tap(p, "[data-go=look]")
                    tap(p, f"[data-pick=cup][data-v='1']") if p.locator("[data-pick=cup][aria-pressed=true]").count() == 0 else None
                tap(p, "[data-go=cup]")
        elif g["stage"] == "save":
            p.fill("#tg-raw", str(d(20))); tap(p, "[data-go=fsave]")
        else:
            tap(p, f"[data-pick=style][data-v={rnd.choice(['ath', 'acr'])}]"); p.fill("#tg-raw", str(d(20))); tap(p, "[data-go=hit]")

    # ---------- открыть стол, сесть
    shot(gm, "01-gm-open"); shot(pl, "02-pl-empty")
    ok("Стол пуст" in pl.inner_text("#tg-seats"), "игрок видит, что стола нет")
    gm.fill("#tg-stake", "1 зм"); tap(gm, "[data-go=open]")
    ready(pl, "document.querySelector('[data-sit]')", "у игрока появилось «Сесть за стол»")
    shot(pl, "03-pl-sit")
    tap(pl, "[data-sit]"); ready(pl2, "document.querySelector('[data-sit]')", "у второго игрока тоже"); tap(pl2, "[data-sit]")
    tap(gm, "[data-folk=guido]"); tap(gm, "[data-folk=bruno]")
    ready(gm, "document.querySelectorAll('.tg-seat').length === 4", "четверо за столом")
    shot(gm, "04-gm-lobby"); shot(pl, "05-pl-lobby")
    total = whole()
    ready(tv, "document.querySelector('.tgv')", "стол на телевизоре")

    # ---------- игры
    for game in [g_ for g_ in PARTS if g_ != "sly"]:
        gm.locator(f".tg-games label:has([value={game}])").click()
        ready(gm, f"document.getElementById('tg-root').dataset.game === '{game}'", "игра сменилась")
        gm.wait_for_function("!document.querySelector('[data-go=start]').disabled")
        if game == "ante":
            tap(gm, "[data-tune=gambits]:last-child")
        tap(gm, "[data-go=start]")
        s, steps, seen = synced(), 0, set()
        while s["phase"] == "play":
            steps += 1
            ok(steps < 260, f"{game}: партия не кончается")
            if game == "chess" and steps > 24:          # до мата случайными ходами далеко: сдаёмся
                p = at(s, s["turn"]); tap(p, "#tg-my [data-sure*=Сдать]"); p.locator("dialog[open] .btn:has-text('Сдаться')").last.click()
                ready(gm, "document.getElementById('tg-root').dataset.phase === 'over'", "сдача")
                s = state(gm)
                break
            stage = f"{game}-{(s['g'] or {}).get('stage', '')}"
            if stage not in seen and steps > 1 or steps == 6:
                seen.add(stage)
                tv.wait_for_timeout(1700 if OUT else 100)
                for who, p in (("gm", gm), ("pl", pl), ("pl2", pl2)):
                    shot(p, f"1-{stage}-{steps}-{who}"); flat(p, f"{stage} {who}")
                shot(tv, f"1-{stage}-{steps}-tv", False)
            if game == "liar" and s["g"]["stage"] == "show":
                ready(pl2, "document.querySelector('.tg-seat .tg-hand')", "после «Не верю» кости видят все")
                p = next(P[n] for n in ("Торин", "Элара") if not any(nm(s, k) == n for k in s["out"])) if len([1 for k in s["out"] if nm(s, k) in P]) < 2 else gm
                if p is gm:
                    gm.locator(f"[data-sel={next(k for k in s['play'] if k not in s['out'])}]").click()
                ready(p, "document.querySelector('[data-go=next]')", "кнопка нового круга")
                tap(p, "[data-go=next]")
            else:
                if OUT and game == "liar" and s["g"]["bid"] and "tip" not in seen and gm.locator("[data-tip-do]").count():
                    seen.add("tip"); shot(gm, "10-gm-tip")
                move(s, s["waits"][0])
                if game in ("liar", "poker"):
                    me, hidden = state(pl2), [v["dice"] for k, v in state(gm)["own"].items() if v["dice"] and nm(s, k) != "Элара"]
                    if not (me["g"] or {}).get("show"):
                        ok(all(v["dice"] is None or nm(me, k) == "Элара" for k, v in me["own"].items()), "чужие кости в ответе соседу")
                        ready(pl2, "!document.querySelector('.tg-seat .tg-hand')", "чужие кости на экране соседа")
            ok(whole() == total, f"{game}: деньги разошлись")
            s = state(gm)
        s = synced()
        tv.wait_for_timeout(8200 if OUT and game in ('liar', 'poker') else 3800 if OUT else 100)
        for who, p in (("gm", gm), ("pl", pl), ("pl2", pl2)):
            shot(p, f"2-{game}-over-{who}"); flat(p, f"{game}, итог, {who}")
        shot(tv, f"2-{game}-over-tv", False)
        ok(sum(s["res"]["pay"].values()) == s["bank"], f"{game}: банк раздаётся целиком")
        tap(gm, "[data-go=pay]")
        synced()
        ok(whole() == total and state(gm)["bank"] == 0, f"{game}: после расчёта всё до медяка")
        print("   ", game, "ходов:", steps)

    if "sly" in PARTS:
        # ---------- хитрость, ответ Мастера, обвинение
        gm.locator(".tg-games label:has([value=liar])").click()
        ready(gm, "document.getElementById('tg-root').dataset.game === 'liar'", "снова «Лжец»")
        tap(gm, "[data-go=start]")
        s = synced()
        ready(pl, "document.querySelector('[data-face]')", "кости Торина")
        faces(pl, [1] * 5); tap(pl, "[data-go=dice]")
        tap(pl, "[data-tool=cheat]"); pl.fill("#tg-sly", "17"); shot(pl, "30-pl-cheat"); tap(pl, "[data-go=cheat]")
        ready(gm, "document.querySelector('[data-answer=ok]')", "просьба у Мастера")
        shot(gm, "31-gm-ask")
        ok(pl2.locator("text=Мастер решает").count() == 0, "сосед о хитрости не знает")
        tap(gm, "[data-answer=ok]")
        ready(pl, "document.querySelector('#tg-my .tg-tools') && document.querySelector('[data-tool=swap]')", "преимущество у игрока")
        tap(pl, "[data-tool=swap]"); tap(pl, "[data-which='0']"); faces(pl, [6], "swapto"); shot(pl, "32-pl-swap"); tap(pl, "[data-go=swap]")
        ok(next(iter(state(pl)["own"].values()))["dice"] == [6, 1, 1, 1, 1], "кость повёрнута")
        tap(pl2, "[data-tool=read]"); pl2.fill("#tg-read", "19"); shot(pl2, "33-pl2-read"); tap(pl2, "[data-go=read]")
        ready(gm, "document.querySelector('[data-answer=ok]')", "просьба присмотреться"); tap(gm, "[data-answer=ok]")
        ready(pl2, "document.querySelector('#tg-my').innerText.includes('когда врёт')", "примета у Элары")
        guido = next(z["k"] for z in s["seats"] if z["name"] == "Гвидо Монетка")
        gm.locator(f"[data-sel={guido}]").click(); tap(gm, "[data-tool=cheat]"); gm.fill("#tg-sly", "1"); tap(gm, "[data-go=sly]")
        ready(gm, "document.querySelector('[data-whisper]')", "Мастер видит, кто заметил бы"); shot(gm, "34-gm-spy"); tap(gm, "[data-whisper]")
        tap(pl2, "[data-tool=accuse]"); pl2.select_option("#tg-to", guido, force=True); shot(pl2, "35-pl2-accuse"); tap(pl2, "[data-go=accuse]")
        ready(gm, "document.querySelector('[data-verdict]')", "обвинение у Мастера")
        tv.wait_for_timeout(2200); shot(gm, "36-gm-accuse"); shot(tv, "36-tv-accuse", False); shot(pl, "37-pl-hints")
        tap(gm, "[data-verdict='1']")
        ok(state(gm)["out"][guido] == "caught", "пойман")
        tap(gm, "[data-go=refund]"); gm.locator("dialog[open] .btn:has-text('Прервать')").last.click()
        ready(gm, "document.getElementById('tg-root').dataset.phase === 'lobby'", "партия прервана")
        ok(whole() == total, "ставки вернулись")
        gm.locator(f"[data-sel={guido}]").click(); shot(gm, "38-gm-npc")

        # ---------- «Отряд» и бой
        for p, n in ((gm, "40-gm-party"), (pl, "41-pl-party")):
            p.goto(f"{BASE}/campaign/{cid}/party"); p.wait_for_timeout(500); shot(p, n, False)
            ok(p.locator(f"a[href*='/campaign/{cid}/table']").count() > 0, "дверь к столу на «Отряде»")
        x("INSERT INTO combats (campaign_id, round, started_at, updated_at) VALUES (?, 2, ?, ?)", (cid, A.now(), A.now()))
        ready(tv, "!document.querySelector('.tgv:not(.out)')", "бой убрал стол с телевизора")
        x("DELETE FROM combats WHERE campaign_id=?", (cid,))
        ready(tv, "document.querySelector('.tgv:not(.out)')", "после боя стол вернулся")
    b.close()
ok(not errors, "ошибки на страницах: " + "; ".join(errors[:5]))
print("ALL OK")
