"""Большие сцены стола (static/fx-moments.js): «Критическое попадание!» из окна броска атаки — у всех и на телевизоре;
натуральные 20 и 1 — у того, кто вписал бросок, и на телевизоре."""
import json
import os

from common import *
import seed  # noqa: F401

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]

# телевизор — аккаунт-наблюдатель
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvuser", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "tvuser", "password": "secret12"})


def fx(c, kind=None):
    return [e for e in c.get("/live").get_json()["fx"] if kind is None or e["kind"] == kind]


def tv_fx(kind):
    return [e for e in tv.get("/tv/state").get_json()["fx"] if e["kind"] == kind]


# ---------- 1. «Критическое попадание!» ----------
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1", "no_intro": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id, name FROM combatants WHERE kind='enemy'")[0]


def roll(c, actor, target, d1, src="src-monster=1"):
    return c.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": c.t, "actor": actor, "target": target, "src": src, "d1": str(d1)}).get_json()


j = roll(gm, f"en:{gob['id']}", f"pc:{torin}", 2)
ok(j["ok"] and not j["crit"] and "fx" not in j and not fx(pl, "crit-hit"), "обычный бросок атаки — сцены крита нет")
j = roll(gm, f"en:{gob['id']}", f"pc:{torin}", 20)
ok(j["crit"] and j["fx"]["kind"] == "crit-hit" and j["fx"]["data"] == {"who": gob["name"], "target": "Торин"},
   "20 на к20 в окне атаки — сервер отдаёт сцену «Критическое попадание!» с именами")
for who, c in (("игрока-цели", pl), ("другого игрока", pl2), ("Мастера", gm)):
    ev = fx(c, "crit-hit")
    ok(len(ev) == 1 and ev[0]["key"] == j["fx"]["key"] and ev[0]["data"]["target"] == "Торин", f"сцена крита приходит на страницу {who} — тем же ключом")
ok([e["key"] for e in tv_fx("crit-hit")] == [j["fx"]["key"]], "и на телевизор")
j2 = roll(gm, f"en:{gob['id']}", f"pc:{torin}", 20)
ok(j2["fx"]["key"] == j["fx"]["key"] and len(fx(pl, "crit-hit")) == 1, "тот же бросок, вписанный повторно, вторую сцену не заводит")
x("UPDATE fx_events SET created_at = datetime('now', 'localtime', '-30 seconds')")
ok(not fx(pl, "crit-hit") and not tv_fx("crit-hit") and fx(pl, "session-start"),
   "крит — сцена одного мгновения: через полминуты опоздавшим её уже не показывают (начало сессии ещё ждёт)")
j3 = roll(gm, f"en:{gob['id']}", f"pc:{elara}", 20)
ok(j3["fx"]["key"] != j["fx"]["key"] and j3["fx"]["data"]["target"] == "Элара" and [e["key"] for e in fx(pl, "crit-hit")] == [j3["fx"]["key"]],
   "новый крит — новая сцена")
sel = f"src-melee={A.fx_hits.MELEE[0][0]}"            # рукопашный приём есть у любого героя
j4 = roll(pl, f"pc:{torin}", f"en:{gob['id']}", 20, sel)
ok(j4["crit"] and j4["fx"]["data"] == {"who": "Торин", "target": gob["name"]} and "gm" not in j4, "крит игрока — сцена «Торин → враг», без сведений для Мастера")
ok(fx(pl2, "crit-hit")[-1]["key"] == j4["fx"]["key"], "её видит и другой игрок")

# спрятанная на поле фишка: игрокам её имя не показывается
real = A.hidden_combatants
A.hidden_combatants = lambda c: {gob["id"]}
x("UPDATE fx_events SET created_at = datetime('now', 'localtime', '-30 seconds')")
j5 = roll(gm, f"en:{gob['id']}", f"pc:{torin}", 20)
A.hidden_combatants = real
ok(j5["fx"]["data"] == {"who": "", "target": "Торин"}, "крит спрятанного врага — сцена без его имени")

# файлы сцены подключены сайтом, телевизором и лабораторией
js, css = read("static/fx-moments.js"), read("static/fx-moments.css")
ok("FX.SCENES['crit-hit']" in js and "T['crit-hit']" in js and ".fxs-crit" in css, "сцена крита и её звук описаны в fx-moments")
for name, page in (("сайт", pl.get(f"/campaign/{cid}/party").get_data(as_text=True)), ("телевизор", tv.get("/tv").get_data(as_text=True))):
    ok("fx-moments.js" in page and "fx-moments.css" in page, f"{name} подключает сцены больших моментов")
    ok(page.index("fx-moments.js") > page.index("fx.js"), f"{name}: сцены подключены после библиотеки анимаций")
lab = read("animation-lab/index.html")
ok("fx-moments.js" in lab and "fx-moments.css" in lab and "'crit-hit'" in read("animation-lab/lab.js"), "сцена крита есть в лаборатории")
live, atk = read("static/live.js"), read("static/attack.js")
ok("window.liveFx" in live and "'crit-hit'" in live.split("COMMON_SOUNDS = new Set", 1)[1].split("]);", 1)[0], "звук крита — общий: слушается настроек звука стола")
ok("rollScene(j)" in atk and "window.FX && !j.fx" in atk, "окно атаки играет сцену вместо мини-карточки — без повтора")

# ---------- 2. Натуральные 20 и 1 ----------
x("DELETE FROM fx_events")


def nat(c, n, who, what="спасбросок Мудрости"):
    return c.post("/fx/natural", data={"csrf_token": c.t, "n": str(n), "who": who, "what": what})


r = nat(pl, 20, "Торин").get_json()
ok(r["ok"] and r["fx"]["kind"] == "nat20" and r["fx"]["data"] == {"who": "Торин", "what": "спасбросок Мудрости"},
   "игрок вписал 20 за своего героя — сервер отдаёт его странице сцену с костью")
ok([e["key"] for e in tv_fx("tv-nat20")] == [r["fx"]["key"]] and tv_fx("tv-nat20")[0]["data"]["who"] == "Торин", "та же сцена уходит на телевизор")
ok(not fx(pl2) and not fx(gm) and not fx(pl), "остальным игрокам и Мастеру через опрос она не приходит — только бросившему и телевизору")
ok(nat(pl, 20, "Торин").get_json()["fx"]["key"] == r["fx"]["key"] and len(tv_fx("tv-nat20")) == 1, "повтор того же броска вторую сцену не заводит")
r1 = nat(pl, 1, "Торин", "инициатива").get_json()
ok(r1["fx"]["kind"] == "nat1" and len(tv_fx("tv-nat1")) == 1, "натуральная 1 — своя сцена")
ok(nat(pl, 7, "Торин").status_code == 400 and nat(pl, 20, "").status_code == 400, "сцена бывает только у 20 и 1 и только с именем героя")
n0 = len(q("SELECT id FROM fx_events"))
ok(nat(pl, 20, "Элара").get_json() == {"ok": False} and nat(pl, 20, gob["name"]).get_json() == {"ok": False} and len(q("SELECT id FROM fx_events")) == n0,
   "за чужого героя, врага или НПС сцена не заводится")
ok(nat(gm, 20, "Элара", "проверка концентрации").get_json()["fx"]["data"]["who"] == "Элара", "Мастер может вписать бросок за любого героя")
long = nat(pl, 1, "Торин", "очень " * 40 + "длинная подпись\nв две строки").get_json()["fx"]["data"]["what"]
ok(len(long) <= 60 and "\n" not in long, "подпись под сценой — одна короткая строка")
ok(A.app.test_client().post("/fx/natural", data={"n": "20", "who": "Торин"}).status_code in (302, 400, 403), "без входа сцену не завести")
x("UPDATE fx_events SET created_at = datetime('now', 'localtime', '-30 seconds')")
ok(not tv_fx("tv-nat20") and not tv_fx("tv-nat1"), "через полминуты телевизор эти сцены уже не показывает")

# окно броска атаки: натуральная 1 героя — сцена с костью; у врага — нет
x("DELETE FROM fx_events")
j = roll(pl, f"pc:{torin}", f"en:{gob['id']}", 1, sel)
ok(j["nat1"] and not j["hit"] and j["fx"]["kind"] == "nat1" and j["fx"]["data"] == {"who": "Торин", "what": f"атака → {gob['name']}"},
   "герой выбросил 1 в окне атаки — сцена «Натуральная 1» с подписью, по кому била атака")
ok([e["key"] for e in tv_fx("tv-nat1")] == [j["fx"]["key"]] and not fx(pl2), "она идёт на телевизор, но не другим игрокам")
j = roll(gm, f"en:{gob['id']}", f"pc:{torin}", 1)
ok(j["nat1"] and "fx" not in j and len(tv_fx("tv-nat1")) == 1, "единица врага большой сцены не вызывает")
j = roll(pl, f"pc:{torin}", f"en:{gob['id']}", 20, sel)
ok(j["fx"]["kind"] == "crit-hit" and not tv_fx("tv-nat20"), "двадцатка в окне атаки — это сцена крита, без второй сцены с костью")

ok("FX.SCENES.nat20" in js and "FX.SCENES.nat1" in js and "T.nat20" in js and "T.nat1" in js and ".fxs-nat1" in css, "сцены натуральных 20 и 1 и их звуки описаны в fx-moments")
labjs = read("animation-lab/lab.js")
ok("'scene', 'nat20'" in labjs and "'scene', 'nat1'" in labjs, "обе сцены есть в лаборатории")
live = read("static/live.js")
ok("'nat20', 'nat1'" in live.split("COMMON_SOUNDS = new Set", 1)[1].split(";", 1)[0] and "window.liveNatural" in live, "звуки сцен — общие; сцену может вызвать и окно своей проверки")
ok("FX.float('nat20'" not in live and "FX.float('nat1'" not in live, "мини-карточки в окнах бросков заменены сценой")
ok(live.count("who: c.name") >= 5 and "спасбросок от смерти');" in live and "liveNatural" in read("static/checks.js"),
   "сцена подключена к окнам бросков (концентрация, спасброски, состязание, инициатива, смерть) и к проверке с листа")

# лаборатория: ролик урона, финал или эффект играет с одного щелчка по строке списка, без «выбрать → Показать»;
# переключателя степени удара нет; страница не шире экрана телефона (ряд вкладок прокручивается внутри себя)
labcss = read("animation-lab/lab.css")
ok('name="tier"' not in lab and "dp.tier" not in labjs and 'id="dmg-play"' not in lab and 'id="fin-play"' not in lab,
   "лаборатория: без переключателя степени и форм «выбрать → Показать»")
ok('role="tablist"' in lab and 'id="q"' in lab and "select(b.dataset.id, true)" in labjs and "ArrowDown" in labjs,
   "лаборатория: вкладки, поиск, щелчок по строке играет, стрелки — соседняя")
ok(".lab-main { box-sizing: border-box; width: 100%; min-width: 0;" in labcss and ".lab-tabs {" in labcss and "overflow-x: auto" in labcss,
   "лаборатория: ряд вкладок не раздвигает страницу")
print("ALL OK")
