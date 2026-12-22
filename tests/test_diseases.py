"""«Недуги»: окно Мастера и болезни (turntables/afflictions_win.py, diseases.py)."""
import json

from common import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
F = {"X-Requested-With": "fetch"}
DAY = 1440


def upd(ch, **kw):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (ch,))[0]["data"])
    d.update(kw)
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), ch))


upd(torin, level=5)
bron = seed.char("Брон", q("SELECT id FROM users WHERE username='pl'")[0]["id"], {"class": "paladin", "race": "human", "level": 5, "abilities_base": {"str": 16, "dex": 10, "con": 14, "int": 8, "wis": 12, "cha": 15}})
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (100 * DAY + 19 * 60, cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})


def post(c, url, **kw):
    return c.post(url, data=dict(kw, csrf_token=c.t), headers=F)


def win(view="now"):
    return gm.get(f"/campaign/{cid}/afflictions?view={view}").get_data(as_text=True)


def state(ch):
    return json.loads((q("SELECT data FROM character_state WHERE character_id=?", (ch,)) or [{"data": "{}"}])[0]["data"])


def aff(ch=None):
    r = q("SELECT * FROM afflictions WHERE character_id = ? ORDER BY id DESC", (ch or torin,))
    return dict(r[0], d=json.loads(r[0]["data"])) if r else None


def notes(c):
    return [p for p in c.get("/live").get_json()["prompts"] if p["type"] == "affnote"]


def seen_all(c):
    for p in notes(c):
        post(c, p["url"])


rolls = lambda c: c.get("/live").get_json()["rolls"]
party = lambda c=gm: c.get(f"/campaign/{cid}/party").get_data(as_text=True)
marks = lambda ch: [m for m in state(ch).get("marks") or [] if (m.get("src") or "").startswith("aff:")]
clock = lambda mins: post(gm, f"/campaign/{cid}/time", action="add", minutes=str(mins))

# ---------- окно ----------
ok(pl.get(f"/campaign/{cid}/afflictions").status_code in (302, 403), "окно «Недуги» — только Мастеру")
ok("Все здоровы" in win() and "Недуги" in party() and "Недуги" not in party(pl), "кнопка и пустое окно; у игрока кнопки нет")
h = win("ill")
ok("Сточная чума" in h and "Хохочущая лихорадка" in h and "не болеет: Божественное здоровье" in h, "«Заразить»: список болезней, паладин не болеет")
ok("Гниль отиуга" in win("list:ill") and "Своя болезнь" in win("list:ill"), "«Список»: болезни существ и кнопка «Своя болезнь»")

# ---------- заражение спасброском ----------
ok(post(gm, f"/campaign/{cid}/afflictions/infect", ill="sewer-plague", how="ask").status_code == 400, "никого не отметили")
r = post(gm, f"/campaign/{cid}/afflictions/infect", ill="sewer-plague", how="ask", src="Канал", hero=[torin, bron], others="1").get_json()
rid = int(r["go"].split(":")[1])
mine = rolls(pl)
ok(len(mine) == 2 and all(m["hidden"] and not m.get("bonus") for m in mine) and "Телосложение" not in json.dumps(mine, ensure_ascii=False), f"игроку — просто «Спасбросок»: {mine[0]}")
ok(len(rolls(pl2)) == 1, "Эларе — окно для вида")
w = win(f"save:{rid}")
ok("ждём" in w and "окно для вида" in w and "не болеет" in w and "Вписать за игрока" in w, "Мастер ждёт ответов")
for m in rolls(pl):
    post(pl, m["url"], die1="2")
r = post(pl2, rolls(pl2)[0]["url"], die1="1")
ok("чум" not in json.dumps(r.get_json(), ensure_ascii=False).lower() and "total" not in r.get_json(), f"ответ после броска без подробностей: {r.get_json()}")
w = win(f"save:{rid}")
ok("заражение" in w and "для вида" in w and "Заразить" in w and "1к4, дней" in w, "итоги: заражение у Торина, срок 1к4 дней")
ok("Посмотреть итог" in party(), "полоса: ответили все")
ok(post(gm, f"/campaign/{cid}/afflictions/save/{rid}", do="apply").status_code == 400, "без срока не заражаем")
ok(post(gm, f"/campaign/{cid}/afflictions/save/{rid}", do="apply", n="3").get_json()["go"] == "now", "заразили")
a1 = aff()
ok(a1["stage"] == "hidden" and a1["due"] == 103 * DAY + 19 * 60 and aff(elara) is None and aff(bron) is None, f"болезнь только у Торина, срок через 3 дня: {a1['due']}")
ok(not marks(torin) and not notes(pl), "скрытая болезнь на героя ничего не ставит, карточек нет")
w = win()
ok("скрыто" in w and "через 3 дня" in w and "Игрок видит" in w and "Канал" in w and "Здоровы: Брон, Элара" in w.replace("Элара, Брон", "Брон, Элара"), "«Кто чем болен»: срок, что видит игрок, кто здоров")
hidden_party = party(pl)
ok("чума" not in hidden_party and "Болен" not in hidden_party, "у игрока на «Отряде» — ни слова")

# ---------- срок подошёл, симптомы ----------
ok("пора симптомам" not in party(), "раньше срока не напоминаем")
clock(3 * DAY)
ok("Торин: пора симптомам" in party() and "пора симптомам" not in party(pl), "срок вышел — полоса у Мастера")
w = win(f"show:{a1['id']}")
ok("Кости хитов вполовину" in w and "Вам нездоровится" in w, "окно симптомов с примером")
hp0 = state(torin).get("hp")
r = post(gm, f"/affliction/{a1['id']}/symptoms", feel="Ноги ватные.", fx=["exh", "hdh", "nohp"], vis="all").get_json()
ok(r["ok"], f"симптомы показаны: {r}")
s, m = state(torin), marks(torin)
ok(s["exhaustion"] == 1 and len(m) == 1 and m[0]["t"] == "Болен" and m[0]["hdh"] == 1 and m[0]["nohp"] == 1 and "чума" not in json.dumps(s, ensure_ascii=False).lower(), f"истощение 1, метка «Болен» без названия: {m}")
n = notes(pl)
ok(len(n) == 1 and n[0]["title"] == "Вам нездоровится" and n[0]["text"] == "Ноги ватные." and "чума" not in json.dumps(n, ensure_ascii=False).lower(), "карточка игроку без названия")
ok(q("SELECT text, gm_only FROM log_entries WHERE gm_only = 0 ORDER BY id DESC")[0]["text"] == "🤒 Торин: нездоровится", "общий лог — «нездоровится»")
page = lambda c, ch: c.get(f"/character/{ch}").get_data(as_text=True)
ok("Болен" in party(pl) and "Болен" in page(pl2, torin) and "Сточная" not in party(pl) + page(pl2, torin), "«Болен» видят все, названия нет")
seen_all(pl)
sheet = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("Болен" in sheet and "чем, пока неизвестно" in sheet and "Сточная" not in sheet and f'data-mark-remove="{m[0]["id"]}"' not in sheet, "лист: «Болен», креста у чипа нет")

# ---------- долгий отдых и утренний спасбросок ----------
st = state(torin)
st["hp"] = 5
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(st, ensure_ascii=False), torin))
post(gm, f"/campaign/{cid}/rest", kind="long", pc=[torin, elara])
post(gm, f"/rest/{q('SELECT id FROM rests ORDER BY id DESC')[0]['id']}/close")
s = state(torin)
if s.get("hp") == 5 and s["exhaustion"] == 1:
    ok(True, "долгий отдых: ни хитов, ни снятого истощения")
else:
    ok(False, f"отдых: {s.get('hp')}, {s['exhaustion']}")
ok("Торин: спасбросок от болезни" in party(), "утром — полоса про спасбросок")
r = post(gm, f"/campaign/{cid}/afflictions/day", ids=str(a1["id"])).get_json()
rid = int(r["go"].split(":")[1])
rr = rolls(pl)[0]
ok(rr["hidden"] and rr["note"] == "Из-за болезни", "после симптомов в окне сказано, что из-за болезни")
ok("спасбросок от болезни" not in party() and "ждём бросок" in party(), "полоса сменилась на «ждём бросок»")
post(pl, rr["url"], die1="1")
w = win(f"save:{rid}")
ok("хуже" in w and "истощение +1" in w, "итог: хуже")
post(gm, f"/campaign/{cid}/afflictions/save/{rid}", do="apply")
ok(state(torin)["exhaustion"] == 2 and "спасбросок от болезни" not in party(), "провал: истощение 2, утро отработано")
ok(notes(pl)[-1]["title"] == "Вам хуже" and "Истощение 2" in json.dumps(notes(pl), ensure_ascii=False), "игроку — «Вам хуже»")
seen_all(pl)

# ---------- раскрыть: выбор игроков ----------
w = win(f"reveal:{a1['id']}")
ok("Кто узнаёт" in w and "Сл 11" in w and "Показать на телевизоре" in w, "окно «Раскрыть»")
ok(post(gm, f"/affliction/{a1['id']}/reveal", tell_name="1").status_code == 400, "никого не отметили — подсказка")
post(gm, f"/affliction/{a1['id']}/reveal", who=[elara], tell_name="1", tell_cure="1", words="Серый налёт на языке.")
n2 = notes(pl2)
ok(n2 and n2[0]["title"] == "Сточная чума" and n2[0]["about"] == "Торин" and not notes(pl), f"знает только Элара: {n2}")
ok("Сточная" not in party(pl) and "Сточная" not in pl.get(f"/character/{torin}").get_data(as_text=True), "сам Торин названия ещё не видит")
ok("знают: Элара" in win(), "на карточке — кто знает")
ok("Сточная" not in json.dumps([dict(r) for r in q("SELECT text FROM log_entries WHERE gm_only = 0")], ensure_ascii=False), "в общем логе названия нет")
post(gm, f"/affliction/{a1['id']}/reveal", who=[torin, elara, bron], tell_name="1", tell_does="1", tell_cure="1", tv="1")
ok("Сточная чума" in party(pl) and "Сточная чума" in pl.get(f"/character/{torin}").get_data(as_text=True) and "Сл 11" not in pl.get(f"/character/{torin}").get_data(as_text=True), "раскрыто всем: название в листе, сложности нет")
seen_all(pl), seen_all(pl2)

# ---------- вылечить и вернуть ----------
w = win("cure")
ok("Торин" in w and "Сточная чума" in w and "Истощение 2" not in w, "«Вылечить»: болезнь в списке, её истощение отдельно не предлагаем")
r = post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{a1['id']}", tv="1").get_json()
s = state(torin)
ok(r["ok"] and aff()["stage"] == "cured" and not marks(torin) and s["exhaustion"] == 2, "вылечено: метки нет, истощение осталось")
ok(notes(pl)[0]["title"] == "Болезнь прошла", "игроку — «Болезнь прошла»")
ok(q("SELECT text FROM log_entries WHERE gm_only = 0 ORDER BY id DESC")[0]["text"] == "Торин: болезнь прошла", "общий лог")
w = win()
ok("вылечено" in w and "Вернуть болезнь" in w and "истощение 2, проходит за долгий отдых" in w, "карточка: чем вылечено и что осталось")
post(gm, f"/affliction/{a1['id']}/back")
ok(aff()["stage"] == "known" and len(marks(torin)) == 1 and marks(torin)[0]["hdh"] == 1, "«Вернуть болезнь» — всё как было")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(aff()["stage"] == "cured" and not marks(torin), "«Отменить» возвращает как было")
post(gm, f"/affliction/{a1['id']}/past")
ok("вылечено" not in win(), "«Убрать в прошлые»")
seen_all(pl)

# ---------- скрытую лечим молча ----------
post(gm, f"/campaign/{cid}/afflictions/infect", ill="sight-rot", how="now", hero=[elara], n="1")
b = aff(elara)
post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{b['id']}", tv="1")
ok(aff(elara)["stage"] == "cured" and not notes(pl2) and "гниль" not in json.dumps([dict(r) for r in q("SELECT text FROM log_entries WHERE gm_only = 0")], ensure_ascii=False).lower(), "скрытую сняли — герой не узнал")
post(gm, f"/affliction/{b['id']}/back")
post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{b['id']}", words="Старик касается каждого.", tv="1")
n = notes(pl2)
ok(n and n[0]["title"] == "Исцеление" and n[0]["text"] == "Старик касается каждого." and "болез" not in json.dumps(n, ensure_ascii=False).lower(), "со словами Мастера — только слова")
seen_all(pl2)

# ---------- глазная гниль: число к броскам, без спасброска ----------
post(gm, f"/campaign/{cid}/afflictions/infect", ill="sight-rot", how="now", hero=[elara], n="0")
b = aff(elara)
post(gm, f"/affliction/{b['id']}/symptoms", fx=["eyes"], vis="hero")
m = marks(elara)[0]
ok(m["pl"] == "atk:-1 sk:perception:-1" and m["eye"] == "own", f"−1 к атакам и Внимательности, чип только у хозяина: {m}")
ok("Болен" in page(pl2, elara) and "Болен" not in page(pl, elara), "«Только герой»: другие не видят")
with A.app.test_request_context():
    A.session["user_id"] = q("SELECT id FROM users WHERE username='gm'")[0]["id"]
    src = A.attack_sources(f"pc:{elara}", cid)[0]
    was, got = src["bonus"], A.attack_setup(cid, f"pc:{elara}", f"pc:{torin}", src["sel"])["src"]
    ok(got["bonus"] == was - 1 and "Болен: −1 к атаке, уже в бонусе" in got["notes"], f"атака оружием: −1 с объяснением {got['notes']}")
    ok(A.actor_options(f"pc:{elara}", cid)["atk_minus"] == [("Болен", -1)], "и для атак заклинанием")
post(gm, f"/affliction/{b['id']}/worse")
ok(marks(elara)[0]["pl"] == "atk:-2 sk:perception:-2", "утром ещё −1")
for _ in range(3):
    post(gm, f"/affliction/{b['id']}/worse")
ok(any(c["key"] == "blinded" for c in state(elara)["conditions"]) and not any(m.get("pl") for m in marks(elara)), "на −5 слепота")
post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{b['id']}")
ok(not any(c["key"] == "blinded" for c in state(elara)["conditions"]), "вылечили — слепоты нет")

# ---------- раз в сутки: пёс смерти, симптомы сразу ----------
r = post(gm, f"/campaign/{cid}/afflictions/infect", ill="death-dog", how="now", hero=[torin]).get_json()
d = aff()
ok(r["go"] == f"show:{d['id']}", "симптомы сразу — открывается следующее окно")
post(gm, f"/affliction/{d['id']}/symptoms", fx=["cond:poisoned"], vis="all")
ok(any(c["key"] == "poisoned" for c in state(torin)["conditions"]) and aff()["due"] is not None, "отравление, срок — сутки")
ok("Отравлен" not in [i for i in win("cure").split("<small>")][-1], "связанное отравление отдельно не лечат")
clock(2 * DAY)
ok("прошли сутки" in party(), "прошли сутки — полоса")
r = post(gm, f"/campaign/{cid}/afflictions/day", ids=str(d["id"]), do="self").get_json()
rid = int(r["go"].split(":")[1])
ok(not rolls(pl), "«Впишу сам» — у игрока окна нет")
ok("Вписать</button>" in win(f"save:{rid}"), "поле для броска у Мастера")
post(gm, f"/roll/{rid}/{torin}", die1="1")
ok("1к10" in win(f"save:{rid}") and post(gm, f"/campaign/{cid}/afflictions/save/{rid}", do="apply").status_code == 400, "провал: нужно 1к10")
post(gm, f"/campaign/{cid}/afflictions/save/{rid}", do="apply", **{f"n{torin}": "7"})
ok([m for m in marks(torin) if m.get("mhp") == -7], "максимум хитов −7")
ok("прошли сутки" in party(), "вторые пропущенные сутки — ещё один спасбросок")
post(gm, f"/campaign/{cid}/afflictions/day", ids=str(d["id"]), do="skip")
ok("прошли сутки" not in party(), "«Пропустить»")
post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{d['id']}")
ok(not any(c["key"] == "poisoned" for c in state(torin)["conditions"]) and not any(m.get("mhp") for m in marks(torin)), "вылечили: ни отравления, ни потери хитов")

# ---------- своя болезнь ----------
r = post(gm, f"/campaign/{cid}/afflictions/ill", name="Болотная хворь", who="топь", ab="con", dc="12", delay="2к4", unit="1", feel="Знобит.", fx=["dis-ab", "mhp"], mhp="1к4", again="day", bad="mhp", good="well", do="infect").get_json()
ok(r["go"].startswith("ill:own-"), f"своя болезнь сохранена: {r}")
key = r["go"][4:]
ok("Болотная хворь" in win("list:ill") and f'value="{key}" selected' in win(r["go"]), "в списке и в форме")
post(gm, f"/campaign/{cid}/afflictions/infect", ill=key, how="now", hero=[torin], n="5")
o = aff()
post(gm, f"/campaign/{cid}/afflictions/ill", own=key[4:], do="drop")
ok("Болотная хворь" not in win("list:ill") and "Болотная хворь" in win(), "удалили из списка — у героя осталась")
ok(post(gm, f"/affliction/{o['id']}/symptoms", fx=["dis-ab", "mhp:1к4"], vis="all").status_code == 400, "без числа максимум хитов не меняем")
post(gm, f"/affliction/{o['id']}/symptoms", fx=["dis-ab", "mhp:1к4"], vis="all", n="3")
ok(marks(torin)[0]["rf"] == "dis:ab:*" and marks(torin)[0]["mhp"] == -3, "штрафы своей болезни")
post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{o['id']}")

# ---------- заразный укус в бою ----------
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, bron], "enemies": json.dumps([
    {"enemy_pick": "Гигантская крыса (заразная)", "enemy_count": "1", "hp_mode": "std"}, {"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
en = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants WHERE kind='enemy'")}
ok("Гигантская крыса" in en, f"имя для стола — без «(заразная)»: {en}")
rat = en["Гигантская крыса"]


def hit(actor, target, amount="3"):
    j = gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": f"en:{actor}", "target": f"pc:{target}", "src": "src-monster=1", "d1": "19", "picked": "1"}).get_json()
    gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{actor}", "type": "attack", "src_sel": "src-monster=1", "desc": "Укус", "econ": "", "effect": "damage",
                                             "amount": amount, "dtype": "колющий", "atk_id": str(j["id"]), "targets": f"pc:{target}", "target": f"pc:{target}"})


hints = lambda: [json.loads(r["data"]) for r in q("SELECT data FROM gm_hints WHERE kind = 'ill-hit' AND status = 'open'")]
hit(en["Гоблин"], torin)
ok(not hints(), "обычный удар болезнью не грозит")
hit(rat, torin)
ok([(h["ch"], h["ill"], h["src"]) for h in hints()] == [(torin, "rat-fever", "Гигантская крыса")], f"укус крысы — подсказка Мастеру: {hints()}")
ok("Торин: возможно заражение" in party() and "Крысиная лихорадка" in party(), "полоса и метка у крысы")
for c in (pl, pl2):
    ok(not any(w in party(c) + c.get(f"/campaign/{cid}/log").get_data(as_text=True) for w in ("заражение", "заразная", "лихорадка")), "игроки ничего не видят")
hit(rat, torin)
ok(len(hints()) == 1 and hints()[0]["n"] == 2 and "попаданий: 2" in party(), "второй укус — та же полоса")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(hints()[0]["n"] == 1, "отменили второй удар")
hit(rat, bron)
ok(len(hints()) == 1, "паладин не болеет — и подсказки нет")
r = post(gm, f"/campaign/{cid}/afflictions/infect", ill="rat-fever", how="ask", src="Гигантская крыса", hero=torin).get_json()
ok(r["go"].startswith("save:") and not hints(), "попросили спасбросок — полоса ушла")
post(gm, f"/campaign/{cid}/afflictions/save/{r['go'].split(':')[1]}", do="cancel")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# ---------- «Скрытое в сцене» ----------
secret = lambda **kw: gm.post(f"/campaign/{cid}/secret", data=dict({"csrf_token": gm.t, "action": "add", "kind": "harm", "harm": "ill:sewer-plague"}, **kw))
secret(title="Сточный канал")
sc = json.loads(q("SELECT data FROM scene_secrets ORDER BY id DESC")[0]["data"])
ok(sc["harm"] == "ill:sewer-plague" and not sc["dc"], f"болезнь в сцене без Сл обнаружения {sc}")
html = party()
ok("ill:sewer-plague|Сточный канал|" in html and "Болезнь или яд «Сточный канал»" in html, "кнопка «Заразить» откроет окно с болезнью и местом")
ok("Сточный канал" not in party(pl) and "Сточная чума" not in party(pl), "игроку её не видно")
w = win("ill:sewer-plague|Сточный канал|")
ok('value="Сточный канал"' in w and "Сточная чума" in w, "болезнь и место уже выбраны")
n = len(q("SELECT id FROM scene_secrets"))
secret(harm="ill:нет-такой")
ok(len(q("SELECT id FROM scene_secrets")) == n, "без болезни скрытое не добавить")

# ---------- пустое окно ----------
r = post(gm, f"/campaign/{cid}/afflictions/ask", hero=[torin], ab="con", note="По спине пробегает холод.").get_json()
rid = int(r["go"].split(":")[1])
rr = rolls(pl)[0]
ok(rr["hidden"] and rr["note"] == "По спине пробегает холод.", "тайный спасбросок без повода")
post(pl, rr["url"], die1="9")
post(gm, f"/campaign/{cid}/afflictions/save/{rid}", do="apply")
ok(not q("SELECT 1 FROM roll_requests WHERE closed = 0"), "просьба закрыта")

print("ALL OK")
