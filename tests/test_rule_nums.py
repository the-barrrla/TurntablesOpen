"""«Числа правил» (turntables/rule_nums.py): число меняется на ширме или в настройках — и сайт считает по нему везде;
общее и своё, учебная кампания, идущие погоня и простой, «Взять из другой», «Что изменено», старые правки текста."""
import html as H
import json
import re
from common import *  # noqa: F401,F403
import seed
from turntables import chase_rules, downtime_rules as R, explore_plus as EP, items_plus as IP, resource_help, rule_nums as RN, rules_screen as RS
from turntables import tracker as T
from turntables import travel

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
x("INSERT INTO campaigns (number, name, status, created_at) VALUES (77, 'Другая', 'planned', '2026-01-01')")
other = q("SELECT id FROM campaigns WHERE number = 77")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]


def rule(who, rid, c=cid):
    return who.get(f"/ref/rules/{rid}?frag=1&c={c}").get_data(as_text=True)


def words(html):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", html)))


def was(c=cid):
    form = gm.get(f"/screen/nums?c={c}").get_data(as_text=True)
    return H.unescape(re.search(r'name="rn_was" value="([^"]*)"', form)[1])


def put(c=cid, all="", **nums):
    """Как из окна: все поля формы, поменялись только nums."""
    w = was(c)
    return gm.post("/screen/nums", data={"csrf_token": gm.t, "c": c, "rn_form": "1", "rn_was": w, "all": all,
                                         **{"rn_" + k: str(v) for k, v in {**json.loads(w), **nums}.items() if not (RN.NUMS[k]["kind"] == "bool" and str(v) == "0")}})


def nums(c=cid):
    with A.app.test_request_context():
        return A.campaign_rules(c)["nums"]


# ---------------------------------------------------------------- по книге
ok(len(RN.NUMS) == len({n["id"] for b in RN.BLOCKS for n in b["items"]}) >= 150, f"чисел: {len(RN.NUMS)}")
ok(all(n["lo"] <= n["book"] <= n["hi"] and RN.clean(k, RN.num_text(n["book"]) if n["kind"] != "bool" else "1") == n["book"] for k, n in RN.NUMS.items()), "книжное число каждого поля — в его пределах")
ok(not RN.disorder(RN.BOOK) and nums() == RN.BOOK, "без правок — книга")
used = {i for s in RS.SECTIONS for p in s["parts"] for i in RS.inserts(p["text"])} | {i for t in RS.GLOSSARY for i in RS.inserts(t["text"])}
ok(used <= set(RS.INSERTS) and set(RN.INSERTS) <= used, "все вставки известны и все нужны")
ok("8 часов" in words(rule(pl, "travel")) and "{" not in words(rule(pl, "travel")), "у игрока вставок не видно")

# ---------------------------------------------------------------- числа на ширме — кнопки, и только у Мастера
page = rule(gm, "travel")
ok('data-rule-num="day_hours"' in page and "is-changed" not in page, "у Мастера число — кнопка")
ok(not re.search("[\ue000-\uf8ff]", page), "служебных меток в странице нет")
for sec in [s["id"] for s in RS.SECTIONS]:
    a_, b_ = rule(gm, sec), rule(pl, sec)
    ok(not re.search("[\ue000-\uf8ff]", a_ + b_) and "data-rule-num" not in b_, f"раздел «{sec}»: меток нет, у игрока кнопок нет")
ok(not re.search("[\ue000-\uf8ff]", gm.get("/ref/rules?q=темп").get_data(as_text=True)), "в поиске меток нет")
gm.post("/tv/remote", data={"csrf_token": gm.t, "action": "page", "page": "ref", "arg": "rules/travel"}, headers={"X-Requested-With": "fetch"})
frame = gm.get("/tv/frame").get_json()["html"]
ok("Темп" in frame and "data-rule-num" not in frame and not re.search("[\ue000-\uf8ff]", frame), "на телевизоре — простой текст")

# ---------------------------------------------------------------- окно
dlg = gm.get(f"/screen/nums?c={cid}&n=fall_ft").get_data(as_text=True)
ok('data-focus="fall_ft"' in dlg and re.search(r'data-rn-block="body" open', dlg) and dlg.count(" open>") == 1, "окно открыто на блоке нужного числа")
ok("по книге 3, плюс Телосложение" in dlg and "Взять из другой" not in dlg, "под полем — книга; брать пока неоткуда")
ok(gm.get("/screen/nums?n=nope").status_code == 404 and pl.get("/screen/nums").status_code in (302, 403), "чужого числа нет, игроку окна нет")
ok(put().status_code == 200 and not q("SELECT * FROM rule_nums"), "ничего не поменяли — ничего не записано")
r = put(day_hours="10", dash_free="5", food_lb="1,5")
ok(r.status_code == 200 and r.get_json()["changed"] == 3, f"записано, «Что изменено» — три блока: {r.get_json()}")
ok(json.loads(q("SELECT data FROM rule_nums WHERE cid = ?", (cid,))[0]["data"]) == {"day_hours": 10, "dash_free": 5, "food_lb": 1.5}, "лежит только изменённое")
ok("10 часов" in words(rule(pl, "travel")) and "10 часов" in words(rule(gm, "travel")) and "rn-num is-changed" in rule(gm, "travel"), "ширма показывает новое число всем, у Мастера оно выделено")
ok("8 часов" in words(rule(gm, "travel", other)), "в другой кампании — книга")
ok("Часов пути в день — 10, по книге 8" in words(rule(gm, "changes")), "«Что изменено» называет число и книгу")
ok(put(work1="30").status_code == 400 and "должно быть больше" in put(work1="30").get_json()["error"], "перепутанные пороги не записать")
ok(put(day_hours="999").status_code == 200 and nums()["day_hours"] == 24, "больше предела — предел")
put(day_hours="ерунда")
ok(nums()["day_hours"] == 8, "не число — как в книге")
put(day_hours="10")

# ---------------------------------------------------------------- все кампании
put(all="1")
ok(nums(other)["dash_free"] == 5 and set(json.loads(q("SELECT data FROM rule_nums WHERE cid = 0")[0]["data"])) == {"day_hours", "dash_free", "food_lb"}
   and not q("SELECT * FROM rule_nums WHERE cid = ?", (cid,)), "галочка: всё настроенное стало общим")
put(other, day_hours="8")
ok(nums(other)["day_hours"] == 8 and nums()["day_hours"] == 10, "другая кампания вернула себе книгу поверх общего")
ok("для всех кампаний 10" in gm.get(f"/screen/nums?c={other}").get_data(as_text=True), "под полем сказано про общее число")
got = gm.get(f"/screen/nums/from?src={other}").get_json()["nums"]
ok(got["day_hours"] == "8" and got["food_lb"] == "1,5" and "Взять из другой" in gm.get(f"/screen/nums?c={cid}").get_data(as_text=True), "числа другой кампании можно взять")
x("INSERT INTO campaigns (number, name, status, created_at, sandbox_user) VALUES (78, 'Учебная', 'planned', '2026-01-01', 1)")
sand = q("SELECT id FROM campaigns WHERE number = 78")[0]["id"]
ok(nums(sand) == RN.BOOK and gm.get(f"/screen/nums?c={sand}").status_code == 409, "учебная — всегда по книге")

# ---------------------------------------------------------------- настройки кампании
page = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok('id="nums-rules"' in page and 'name="rn_day_hours" value="10"' in page, "в настройках есть раздел")
w = H.unescape(re.search(r'name="rn_was" value="([^"]*)"', page)[1])
base = {"csrf_token": gm.t, "number": "1", "name": "Проверка", "status": "active", "rn_form": "1", "rn_was": w}
same = {"rn_" + k: v for k, v in json.loads(w).items() if not (RN.NUMS[k]["kind"] == "bool" and v == "0")}
gm.post(f"/campaign/{cid}/edit", data={**base, **same, "rn_conc_dc": "12", "rn_death_dc": "11"})
ok(nums()["conc_dc"] == 12 and nums(other)["conc_dc"] == 10, "настройки записали свои числа")
gm.post(f"/campaign/{cid}/edit", data={**base, **same, "rn_res1": "40"}, follow_redirects=True)
ok(nums()["res1"] == 6, "перепутанные пороги настройки не записали")
gm.post(f"/campaign/{cid}/edit", data={"csrf_token": gm.t, "number": "1", "name": "Проверка", "status": "active"})
ok(nums()["conc_dc"] == 12, "старая форма без раздела чисел не трогает")

# ---------------------------------------------------------------- сайт считает по числам
put(all="", pace_normal="4", carry="10", jump_hi="5", fall_ft="5", breath="2", stab_dc="12", torch_b="30", torch_d="10", torch_h="2", candle_h="0,5",
    ask_f1="13", life_modest="3", dash_dc="14", train_gp="40", train_w="4", week="7", act_carouse="0", cold_at="−25")
N = nums()
ok(travel.plan(40, nums=N)["days"] < travel.plan(41, nums=N)["days"], "дорога: 10 часов по 4 мили — 40 миль в день")
ok(chase_rules.free_dashes(2, N) == 7, "погоня: 5 рывков плюс Телосложение")
hero = client("pl", create=False).get(f"/character/{torin}").get_data(as_text=True)
ok("Сила × 10" in hero and "1к6 за каждые 5 фт." in hero, "лист героя: грузоподъёмность и падение")
ok('class="trk-fall" data-ft="5" data-max="20" hidden' in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "калькулятор падения у «вида урона» — по тем же числам")
ok(EP.request_dc(N)["friendly"][1][1] == 13, "просьбы к НПС")
ok(IP.light_minutes("Факел", N) == 120 and IP.light_minutes("Свеча", N) == 30 and IP.light_minutes("Лампа", N) == 360, "свет в сумке")
sug = json.dumps(resource_help.suggestions_for(N), ensure_ascii=False)
ok("Свет на 2 часа: яркий 30 фт. и тусклый ещё 10 фт." in sug and "Свет на 1 час: яркий 20" in json.dumps(resource_help.suggestions(), ensure_ascii=False), "подсказка «Свой ресурс»; книжная не испорчена")
room = A.app.test_request_context()
room.push()
ctx = A.char_ctx(A.get_character(torin))
s = T.normalize({})
s["conc"] = {"spell": "Огненный клинок"}
T.damage(s, ctx, 4, [])
ok(s["conc_check"] == 12, "концентрация: Сл не меньше 12")
s = T.normalize({"hp": 0})
T.apply(s, ctx, A._OpForm(op="death_roll", roll="10"), [])
ok(s["death"] == {"s": 0, "f": 1}, "спасбросок от смерти: 10 — уже провал")
s = T.normalize({"hp": 0})
T.apply(s, T.Ctx("Гость", hp_max=10), A._OpForm(op="death_roll", roll="10"), [])
ok(s["death"] == {"s": 1, "f": 0}, "а по книге 10 — успех")
room.pop()
x("INSERT INTO items (owner_kind, owner_id, name, qty, weight, kind, data, created_at) VALUES ('pc', ?, 'Факел', 2, 1, 'gear', '{}', '')", (torin,))
it = q("SELECT id FROM items ORDER BY id DESC LIMIT 1")[0]["id"]
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (144000, cid))
gm.post(f"/item/{it}/light", data={"csrf_token": gm.t})
ok(json.loads(q("SELECT data FROM items WHERE id = ?", (it,))[0]["data"])["lit_until"] == 144120, "факел из сумки горит два часа")
climate = words(rule(pl, "environment"))
ok("−25" in climate, "порог мороза на ширме")

# ---------------------------------------------------------------- идущие погоня и простой доживают со своими числами
gm.post(f"/campaign/{cid}/chase", data={"csrf_token": gm.t, "action": "start", "pc": str(torin), f"side_pc_{torin}": "quarry", "terrain": "city", "foe_name": "Вор", "foe_count": "1", "foe_side": "pursuer"})
chase = lambda: json.loads((q("SELECT data FROM chases WHERE campaign_id=?", (cid,)) or [{"data": "null"}])[0]["data"])
c0 = chase()
ok(c0["nums"].get("dash_dc") == 14, "погоня запомнила числа")
gm.post(f"/campaign/{cid}/downtime", data={"csrf_token": gm.t, "action": "start", "days": "14", "place": "Морвен", "pc": [str(torin)]}, headers={"X-Requested-With": "fetch"})
did = q("SELECT id FROM downtimes ORDER BY id DESC LIMIT 1")[0]["id"]
form = pl.get(f"/downtime/{did}/hero/{torin}/form").get_data(as_text=True)
ok("Кутёж" not in form and "Обучение" in form, "выключенного занятия в списке нет")
ok(pl.post(f"/downtime/{did}/hero/{torin}", data={"csrf_token": pl.t, "op": "add", "act": "carouse", "sent": "1"}).status_code == 400, "и добавить его нельзя")
put(act_carouse="1", dash_dc="16", train_gp="50")
form = pl.get(f"/downtime/{did}/hero/{torin}/form").get_data(as_text=True)
ok("Кутёж" not in form, "идущий простой живёт с начальными числами")
ok(chase()["nums"].get("dash_dc") == 14, "идущая погоня — тоже")
page = pl.get(f"/campaign/{cid}/downtime").get_data(as_text=True)
ok("Простой: Торин" in page, "страница простоя открывается")

# начатое дело: срок и цена прежние, пока Мастер не нажмёт «Пересчитать»
def dt(c, op, **f):
    return c.post(f"/downtime/{did}/hero/{torin}", data={"csrf_token": c.t, "op": op, **f})


works = lambda: json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (torin,))[0]["data"]).get("works") or []
rate = lambda gp: round(gp * 100 / 7)
smart = next(int(a_["mod"].replace("−", "-")) for a_ in ctx.calc["abilities"] if a_["id"] == "int")
s = T.normalize({"coins": {"gp": 5000}})
s["works"] = [{"id": 1, "a": "train", "n": "Обучение: Эльфийский", "done": 7, "all": 7 * (4 - smart), "p": {"what": "language:elvish", "rate": rate(40)}}]
x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
  (torin, json.dumps(s, ensure_ascii=False)))
ok("Пересчитать" not in gm.get(f"/campaign/{cid}/downtime?hero={torin}").get_data(as_text=True), "числа этого простоя те же — пересчитывать нечего")
gm.post(f"/campaign/{cid}/downtime", data={"csrf_token": gm.t, "action": "cancel"}, headers={"X-Requested-With": "fetch"})
x("UPDATE downtimes SET status = 'cancelled'")
put(train_w="6", train_gp="50")
gm.post(f"/campaign/{cid}/downtime", data={"csrf_token": gm.t, "action": "start", "days": "14", "place": "Морвен", "pc": [str(torin)]}, headers={"X-Requested-With": "fetch"})
did = q("SELECT id FROM downtimes ORDER BY id DESC LIMIT 1")[0]["id"]
page = gm.get(f"/campaign/{cid}/downtime?hero={torin}").get_data(as_text=True)
ok("Пересчитать" in page and "Пересчитать" not in pl.get(f"/campaign/{cid}/downtime").get_data(as_text=True), "у Мастера — «Пересчитать» начатое дело, у игрока нет")
ok(works()[0]["all"] == 7 * (4 - smart), "пока не нажал — срок прежний")
ok(dt(pl, "rework", work="1").status_code in (400, 403) and works()[0]["all"] == 7 * (4 - smart), "игрок пересчитать не может")
ok(dt(gm, "rework", work="1").status_code == 200, "пересчитано")
w1 = works()[0]
ok(w1["all"] == 7 * (6 - smart), f"новый срок по числам кампании: {w1['all']}")
ok(w1["p"]["rate"] == rate(50) and w1["done"] == 7, "и новая цена; пройденное осталось")
ok("Пересчитать" not in gm.get(f"/campaign/{cid}/downtime?hero={torin}").get_data(as_text=True), "больше пересчитывать нечего")
sheet = json.loads(q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"])
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps({**sheet, "abilities_base": {**sheet["abilities_base"], "int": 4}}, ensure_ascii=False), torin))
ok(dt(gm, "rework", work="1").status_code == 200 and works()[0]["all"] == 7 * 6, "низкий Интеллект учёбу не удлиняет и при пересчёте")
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(sheet, ensure_ascii=False), torin))

# ---------------------------------------------------------------- тексты: число, ставшее вставкой, — не обновление сайта
key = "chase/course"
site = RS.site_text(key)
old = RS.fill(site, RS.BOOK)
x("INSERT INTO screen_texts (key, cid, text, base, rev, updated_at) VALUES (?, ?, ?, ?, 1, '')", (key, cid, "Мой текст: рывков 3.", old))
ok("Сайт обновил" not in rule(gm, "changes") and "сайт обновил свой текст" not in rule(gm, "changes"), "старая правка не помечена «сайт обновил»")
j = gm.get(f"/screen/text?key={key}&c={cid}").get_json()
ok(not j["fields"][0]["fresh"] and any(i.get("num") == "dash_free" and i["label"] == "Рывков без усталости" for i in j["inserts"]), "окно знает, какое число текст потерял")
x("UPDATE screen_texts SET base = 'Совсем другой текст' WHERE key = ?", (key,))
ok(gm.get(f"/screen/text?key={key}&c={cid}").get_json()["fields"][0]["fresh"], "а настоящая правка сайта видна")

# ---------------------------------------------------------------- удаление кампании
gm.post(f"/campaign/{other}/delete", data={"csrf_token": gm.t, "confirm": "1", "name": "Другая"})
if not q("SELECT 1 FROM campaigns WHERE id = ?", (other,)):
    ok(not q("SELECT 1 FROM rule_nums WHERE cid = ?", (other,)), "вместе с кампанией ушли её числа")
print("ALL OK")
