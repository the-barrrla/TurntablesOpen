"""Тайные яды (turntables/poison_secret.py) и флаконы у героев (turntables/poison_items.py)."""
import json
import re

from common import *
import seed  # noqa: F401
from turntables import poisons_data as P

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # дварф: преимущество и половина урона ядом
uid = q("SELECT id FROM users WHERE username='pl2'")[0]["id"]
mirra = seed.char("Мирра", uid, {"class": "cleric", "race": "human", "level": 17, "abilities_base": {"str": 10, "dex": 12, "con": 14, "int": 10, "wis": 17, "cha": 13},
                                 "spell_ids": ["protection-from-poison", "lesser-restoration"]})
F = {"X-Requested-With": "fetch"}
DAY = 1440
EVE = 100 * DAY + 20 * 60
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (EVE, cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})


def post(c, url, code=200, **kw):
    r = c.post(url, data=dict(kw, csrf_token=c.t), headers=F)
    assert r.status_code == code, (url, r.status_code, r.get_data(as_text=True)[:300])
    return r.get_json() if r.is_json else {}


plain = lambda s: re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), s)          # JSON в разметке: русские слова закодированы
win = lambda view="now": plain(gm.get(f"/campaign/{cid}/afflictions?view={view}").get_data(as_text=True))
party = lambda c=gm: c.get(f"/campaign/{cid}/party").get_data(as_text=True)
prompts = lambda c, kind: [p for p in c.get("/live").get_json()["prompts"] if p["type"] == kind]
aff = lambda ch: dict(q("SELECT * FROM afflictions WHERE character_id = ? ORDER BY id DESC", (ch,))[0])
data = lambda ch: json.loads(aff(ch)["data"])
conds = lambda ch: {c["key"] for c in state(ch)["conditions"]}
now = lambda: q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"]
undo = lambda: gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})


def state(ch):
    with A.app.test_request_context():
        return A.load_char_state(ch)


def hp(ch):
    with A.app.test_request_context():
        c = A.get_character(ch)
        return A.tracker.current_hp(A.load_char_state(ch), A.char_ctx(c))


def seen(c):
    for p in prompts(c, "affnote"):
        post(c, p["url"])


def answer(rid, ch, die, die2=None):
    post(gm, f"/roll/{rid}/{ch}", **({"die1": str(die), "die2": str(die2)} if die2 else {"die1": str(die)}))


def rid():
    return q("SELECT MAX(id) m FROM roll_requests")[0]["m"]


def forward(mins):
    """Часы мира — настоящей кнопкой: сроки ядов идут вместе с ними."""
    was = now()
    gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": str(mins)})
    assert now() == was + mins, "часы не сдвинулись"


# ---------- вино старосты: полуночные слёзы ----------
page = win("psn")
ok("Полуночные слёзы" in page and "Преимущество" not in page and "Как попал" in page and "Отравить" in page, "вкладка «Отравить»")
ok("преимущество" in page and "половина урона ядом" in win("psn:midnight-tears"), "у дварфа видно и преимущество, и половину урона")
post(gm, f"/campaign/{cid}/afflictions/poison", 400, psn="midnight-tears", at="midnight")
hp0 = {torin: hp(torin), mirra: hp(mirra)}
r = post(gm, f"/campaign/{cid}/afflictions/poison", psn="midnight-tears", at="midnight", hero=[torin, mirra], src="Вино старосты", way="ingested")
a_ = aff(torin)
ok(r["go"] == "now" and (a_["stage"], a_["due"], a_["kind"]) == ("hidden", 101 * DAY, "psn"), "яд ждёт полуночи")
page = win()
ok("Полуночные слёзы" in page and "Раскрыть яд" in page and "Вино старосты" in page and "через 4 ч" in page, "на карточке — срок и «Раскрыть яд»")
ok(not prompts(pl, "affnote") and not pl.get("/live").get_json()["rolls"] and "слёзы" not in party(pl).lower() + party(pl2).lower(), "игроки ничего не видят")
ok("яд подействовал" not in party(), "до полуночи полосы нет")
forward(4 * 60)
page = party()
ok("Полночь: яд подействовал" in page and "Пили: Торин, Мирра" in page.replace("Мирра, Торин", "Торин, Мирра"), "в полночь — полоса")
ids = ",".join(str(r["id"]) for r in q("SELECT id FROM afflictions WHERE stage = 'hidden'"))
post(gm, f"/campaign/{cid}/afflictions/dose", ids=ids, do="later")
ok("Полночь: яд подействовал" not in party(), "«Позже»: полоса ушла")
forward(10)
ok("Полночь: яд подействовал" in party(), "часы сдвинулись — напомнили снова")
go = post(gm, f"/campaign/{cid}/afflictions/dose", ids=ids)["go"]
w = pl.get("/live").get_json()["rolls"]
raw = json.dumps(pl.get("/live").get_json(), ensure_ascii=False)
ok(w and "слёзы" not in raw.lower() and "Сл 17" not in raw and "Телослож" not in raw, "окно у игрока безымянное")
ok("яд подействовал" not in party(), "пока ждём бросок, полосы нет")
answer(rid(), torin, 19, 9)
answer(rid(), mirra, 8)
page = win(go)
ok("9к6" in page and "Половина за успех; ещё половина за стойкость к яду" in page and "Весь урон" in page, f"доли урона посчитаны")
ok('data-cut="2,2"' in page and 'data-cut=""' in page, "и доедут до счёта в окне")
e = post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", 400, do="apply")
ok("Впишите" in e["error"], "без урона не применить")
post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="apply", **{f"a{torin}": "7", f"a{mirra}": "31"}, feel="Живот скручивает.")
ok(hp0[torin] - hp(torin) == 7 and hp0[mirra] - hp(mirra) == 31, "урон нанесён")
c = prompts(pl2, "affnote")
ok(c and c[-1]["title"] == "Вам плохо" and "−31" in json.dumps(c, ensure_ascii=False) and "слёзы" not in json.dumps(c, ensure_ascii=False).lower(), "у игрока «Вам плохо» без названия")
ok(aff(mirra)["stage"] == "cured" and data(mirra)["end"] == "подействовал", "яд отработал")
page = win()
ok("подействовал" in page and "Раскрыть яд" in page and "Вернуть яд" not in page, "раскрыть можно и после")
ok("слёзы" not in party(pl2).lower() and "слёзы" not in pl2.get(f"/character/{mirra}").get_data(as_text=True).lower(), "в листе и логе названия нет")
seen(pl), seen(pl2)
post(gm, f"/affliction/{aff(mirra)['id']}/reveal", who=[mirra], tell_name="1", tell_does="1", words="На дне кубка осадок.")
c = prompts(pl2, "affnote")
ok(c and c[0]["title"] == "Полуночные слёзы" and not prompts(pl, "affnote"), "раскрыли одной Мирре")
ok(aff(mirra)["stage"] == "cured", "и действовать заново яд не начал")
undo(), undo()
ok(hp(mirra) == hp0[mirra] and aff(mirra)["stage"] == "hidden", "отмена вернула хиты и ждущий яд")

# ---------- успели снять до полуночи ----------
x("UPDATE afflictions SET stage = 'past'"), x("DELETE FROM hero_notices"), x("DELETE FROM roll_requests")
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (EVE, cid))
post(gm, f"/campaign/{cid}/afflictions/poison", psn="midnight-tears", at="midnight", hero=[torin])
d = {"csrf_token": pl2.t, "actor": f"pc:{mirra}", "type": "spell", "src_sel": "src-spell=protection-from-poison", "src_spell": "protection-from-poison", "econ": "", "slot": "",
     "effect": "none", "target": [f"pc:{torin}"], "targets": [f"pc:{torin}"], "desc": "protection-from-poison"}
pl2.post(f"/campaign/{cid}/action", data=d)
ok(aff(torin)["stage"] == "cured", "«Защита от яда» обезвредила тайный яд")
ok("Торин: тайный яд" in party() or "тайн" in party(), "Мастеру — полоса")
x("UPDATE gm_hints SET status = 'closed'")
x("UPDATE character_state SET data = json_set(data, '$.marks', json('[]'))")

# ---------- сейчас, тайно: кровь ассасина на сутки ----------
hp0 = {torin: hp(torin), mirra: hp(mirra)}
go = post(gm, f"/campaign/{cid}/afflictions/poison", psn="assassins-blood", at="now", how="self", hero=[mirra])["go"]
ok(go == f"save:{rid()}", "сразу — к окну броска")
answer(rid(), mirra, 2)
page = win(go)
ok("Отравление на сутки" in page or "отравление на сутки" in page, "что будет при провале")
post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="apply", **{f"a{mirra}": "9"}, feel="Пальцы холодеют.")
ok("poisoned" in conds(mirra) and aff(mirra)["stage"] == "shown" and aff(mirra)["due"] == EVE + DAY, "отравление на сутки по часам мира")
sheet = pl2.get(f"/character/{mirra}").get_data(as_text=True)
ok("чем, пока неизвестно" in sheet and "Пальцы холодеют" in sheet and "Кровь ассасина" not in sheet, "в листе «Отравлен» без названия")
ok("Пальцы холодеют" not in pl.get(f"/character/{mirra}").get_data(as_text=True), "самочувствие — только хозяину")
seen(pl2)
forward(DAY)
ok("poisoned" not in conds(mirra) and aff(mirra)["stage"] == "cured", "через сутки прошло само")
ok(prompts(pl2, "affnote")[0]["title"] == "Отпустило", "игроку — карточка")
ok(party(gm).count("яд больше не действует") >= 1 and not [m for m in state(mirra)["marks"] if (m.get("sp") or "").startswith("aff")], "меток не осталось")

x("UPDATE afflictions SET stage = 'past'")
post(gm, f"/campaign/{cid}/afflictions/poison", psn="assassins-blood", at="now", how="self", hero=[mirra])
answer(rid(), mirra, 2)
post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="apply", **{f"a{mirra}": "1"})
ok("poisoned" in conds(mirra) and "ends" not in [m for m in state(mirra)["marks"] if m["sp"] == "aff-psn"][0], "срок игроку не показан")

# ---------- «Малое восстановление» снимает отравление — и яд, которому больше нечего держать ----------
seen(pl2)
d.update(src_sel="src-spell=lesser-restoration", src_spell="lesser-restoration", desc="lesser-restoration", target=[f"pc:{mirra}"], targets=[f"pc:{mirra}"], restore="poisoned")
pl2.post(f"/campaign/{cid}/action", data=d)
ok("poisoned" not in conds(mirra) and aff(mirra)["stage"] == "cured", "снято")

# ---------- бледная настойка: каждый день, урон не лечится ----------
x("UPDATE afflictions SET stage = 'past'"), x("DELETE FROM hero_notices")
go = post(gm, f"/campaign/{cid}/afflictions/poison", psn="pale-tincture", at="now", how="self", hero=[mirra])["go"]
answer(rid(), mirra, 2)
post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="apply", **{f"a{mirra}": "4"})
m = [m for m in state(mirra)["marks"] if m.get("mhp")]
ok(m and m[0]["mhp"] == -4 and data(mirra)["mhp"] == 4 and "poisoned" in conds(mirra), "максимум хитов меньше на 4, пока яд действует")
forward(DAY)
ok("Мирра: спасбросок от яда" in party() and aff(mirra)["stage"] == "shown", "через сутки — новый спасбросок")
post(gm, f"/campaign/{cid}/afflictions/dose", ids=str(aff(mirra)["id"]), do="self")
answer(rid(), mirra, 2)
post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="apply", **{f"a{mirra}": "5"})
ok(data(mirra)["mhp"] == 9 and data(mirra)["hit"] == 9, "провал: ещё 5")
for n in range(7):
    forward(DAY)
    post(gm, f"/campaign/{cid}/afflictions/dose", ids=str(aff(mirra)["id"]), do="self")
    answer(rid(), mirra, 20)
    post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="apply")
ok(aff(mirra)["stage"] == "cured" and not [m for m in state(mirra)["marks"] if m.get("mhp")], "седьмой успех — прошло, хиты снова лечатся")

# ---------- ступор: срок на костях, успех ничего не выдаёт ----------
x("UPDATE afflictions SET stage = 'past'"), x("DELETE FROM hero_notices")
post(gm, f"/campaign/{cid}/afflictions/poison", psn="torpor", at="now", how="self", hero=[mirra, torin])
answer(rid(), mirra, 2)
answer(rid(), torin, 20, 20)
e = post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", 400, do="apply")
ok("4к6" in e["error"], "нужны часы")
post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="apply", hours="14")
ok(conds(mirra) >= {"poisoned", "incapacitated"} and aff(mirra)["due"] == now() + 14 * 60, "ступор на 14 часов")
ok(aff(torin)["stage"] == "cured" and data(torin)["end"] == "не подействовал" and not prompts(pl, "affnote"), "у кого успех, тот ничего не узнал")
post(gm, f"/campaign/{cid}/afflictions/cure", item=[f"aff:{aff(mirra)['id']}"])
ok(not conds(mirra) & {"poisoned", "incapacitated"}, "«Вылечить» сняло всё")

# ---------- эссенция эфира: растолкать ----------
x("UPDATE afflictions SET stage = 'past'")
post(gm, f"/campaign/{cid}/afflictions/poison", psn="essence-of-ether", at="now", how="self", hero=[mirra])
answer(rid(), mirra, 2)
post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="apply")
ok(conds(mirra) >= {"poisoned", "unconscious"} and "Растолкать" in win(), "без сознания")
post(gm, f"/affliction/{aff(mirra)['id']}/wake")
ok("unconscious" not in conds(mirra) and "poisoned" in conds(mirra), "растолкали: в сознании, но отравлен")
post(gm, f"/campaign/{cid}/afflictions/cure", item=[f"aff:{aff(mirra)['id']}"])

# ---------- облако открыто: два состояния, окно с названием ----------
x("DELETE FROM hero_notices")
post(gm, f"/campaign/{cid}/afflictions/poison", psn="malice", at="now", how="open", hero=[mirra], src="Склеп")
p = prompts(pl2, "poison")[0]
ok(p["poison"] == "Злоба" and p["dc"] == 15 and "отравление, ослепление" in p["text"], "игрок видит название и сложность")
post(pl2, p["url"], result="fail", roll="3", total="5")
ok(conds(mirra) >= {"poisoned", "blinded"}, "и отравление, и слепота")
e = post(gm, f"/campaign/{cid}/afflictions/poison", 400, psn="pale-tincture", at="now", how="open", hero=[mirra])
ok("тайно" in e["error"], "ежедневный яд открытым окном не дать")
x("UPDATE character_state SET data = json_set(data, '$.marks', json('[]'), '$.conditions', json('[]'))")

# ---------- дым жжёного отура: спасбросок за спасброском до трёх успехов ----------
post(gm, f"/campaign/{cid}/afflictions/poison", psn="othur-fumes", at="now", how="open", hero=[mirra], dmg="10")
h0 = hp(mirra)
post(pl2, prompts(pl2, "poison")[0]["url"], result="fail", roll="3", total="5")
ok(h0 - hp(mirra) == 10, "3к6 сразу")
for n, (res, dmg) in enumerate([("ok", ""), ("fail", "4"), ("ok", ""), ("ok", "")]):
    p = prompts(pl2, "poison")
    ok(len(p) == 1 and p[0]["dice"] == "1к6", f"следующий спасбросок {n + 1}")
    post(pl2, p[0]["url"], result=res, roll="10", total="12", dmg=dmg)
ok(not prompts(pl2, "poison") and h0 - hp(mirra) == 14 and not [m for m in state(mirra)["marks"] if m.get("sp") == "psn-fume"], "три успеха — дым больше не жжёт")

# в бою — в начале своего хода
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [str(torin), str(mirra)], "enemies": json.dumps([{"enemy_pick": "Капитан бандитов", "enemy_count": "1", "hp_mode": "std"}])})
post(gm, f"/campaign/{cid}/afflictions/poison", psn="othur-fumes", at="now", how="open", hero=[mirra], dmg="3")
post(pl2, prompts(pl2, "poison")[0]["url"], result="fail", roll="3", total="5")
ok(not prompts(pl2, "poison"), "в бою следующий спасбросок ждёт своего хода")
for _ in range(4):
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
    if prompts(pl2, "poison"):
        break
ok(len(prompts(pl2, "poison")) == 1, "ход начался — окно пришло")
ok("Капитан бандитов" in win("psn:malice"), "в бою облаком можно накрыть и врагов")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
x("UPDATE poison_saves SET status = 'done'")
x("UPDATE character_state SET data = json_set(data, '$.marks', json('[]'), '$.conditions', json('[]'), '$.hp', NULL)")

# ---------- свой яд ----------
e = post(gm, f"/campaign/{cid}/afflictions/own-poison", 400, name="Пустышка", dc="12", ab="con", kind="contact")
ok("урон или отметьте состояние" in e["error"], "пустой яд не сохранить")
post(gm, f"/campaign/{cid}/afflictions/own-poison", name="Слёзы вдовы", kind="contact", ab="wis", dc="19", dice="2d8", half="1", conds=["blinded"], n="2", unit="1", low="unconscious", price="333",
     feel="Глаза жжёт.")
own = q("SELECT * FROM affliction_own WHERE kind = 'psn'")[0]
spec = json.loads(own["data"])
ok((spec["dice"], spec["mins"], spec["ab"], spec["low"], spec["price"]) == ("2к8", 120, "wis", "unconscious", 333), "свой яд сохранён")
page = win("list:psn")
ok("Слёзы вдовы" in page and "Яд дроу" in page and "Дварф" not in page, "и он в списке")
ok("Яд дроу" not in win("list:psn/contact") and "Масло таггита" in win("list:psn/contact"), "список по видам")
ok("Слёзы вдовы" in win(f"own-psn:{own['id']}") and "Мудрость, Сл 19" in win("psn"), "правка и выбор")
post(gm, f"/campaign/{cid}/afflictions/poison", psn=f"own-{own['id']}", at="now", how="self", hero=[mirra])
ok("Мудрость" in q("SELECT label FROM roll_requests ORDER BY id DESC")[0]["label"], "спасбросок своей характеристики")
answer(rid(), mirra, 1)
page = win(f"save:{rid()}")
ok("Глаза жжёт" in page and "без сознания" in page.lower(), "провал на 5 и больше — ещё и без сознания")
post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="apply", **{f"a{mirra}": "6"})
ok(conds(mirra) == {"blinded", "unconscious"} | conds(mirra) & {"prone"}, "оба состояния")
post(gm, f"/campaign/{cid}/afflictions/cure", item=[f"aff:{aff(mirra)['id']}"])

# ---------- выдать, проверить набором, отпить ----------
post(gm, f"/campaign/{cid}/afflictions/flask", psn="torpor", to=mirra, qty="2", shut="1", shown="Мутный флакон")
it = dict(q("SELECT * FROM items WHERE owner_id = ? AND name = 'Мутный флакон'", (mirra,))[0])
page = pl2.get(f"/character/{mirra}").get_data(as_text=True)
ok("Мутный флакон" in page and "Ступор" not in page and "true_psn" not in page and "torpor" not in page, "неопознанный флакон себя не выдаёт")
ok("набором отравителя" not in page.lower(), "набора нет — нет и кнопки")
post(pl2, f"/item/{it['id']}/assay")
ok(not q("SELECT 1 FROM roll_requests WHERE meta LIKE '%assay%'"), "и без набора не проверить")
x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Набор отравителя', 'other', 1, 0, '{}', 9, '')", (mirra,))
ok("набором отравителя" in pl2.get(f"/character/{mirra}").get_data(as_text=True).lower(), "с набором — есть")
post(pl2, f"/item/{it['id']}/assay")
answer(rid(), mirra, 12)
seen_ = json.dumps(prompts(pl2, "affnote"), ensure_ascii=False)
ok("Это яд" in seen_ and "Ступор" not in seen_, "10 и больше: это яд, но какой — неизвестно")
ok("Это яд. Какой, пока неизвестно." in pl2.get(f"/character/{mirra}").get_data(as_text=True), "и в описании флакона")
seen(pl2)
post(pl2, f"/item/{it['id']}/identify", how="sip")
h = q("SELECT * FROM gm_hints WHERE kind = 'sip' AND status = 'open'")
ok(len(h) == 1 and "глоток из флакона «Мутный флакон»" in party() and "глоток из флакона" not in party(pl2), "«Отпить»: Мастеру полоса")
ok(f'value="{it["id"]}"' in win(f"psn:torpor|Мутный флакон|{mirra}|{it['id']}"), "форма «Отравить» помнит флакон")
post(gm, f"/campaign/{cid}/afflictions/poison", psn="torpor", at="now", how="self", hero=[mirra], item=it["id"])
ok(q("SELECT qty FROM items WHERE id = ?", (it["id"],))[0]["qty"] == 1 and not q("SELECT 1 FROM gm_hints WHERE kind = 'sip' AND status = 'open'"), "доза потрачена, полоса ушла")
post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="cancel")
x("UPDATE afflictions SET stage = 'past'")
n = rid()
post(pl2, f"/item/{it['id']}/assay")
ok(rid() == n, "второй раз за день тот же флакон не проверить")
forward(DAY)
post(pl2, f"/item/{it['id']}/assay")
answer(rid(), mirra, 20)
card = prompts(pl2, "affnote")[0]
sheet = plain(pl2.get(f"/character/{mirra}").get_data(as_text=True))
ok(card["title"] == "Это яд" and "недееспособен 4к6 часов" in card["text"] and "недееспособен 4к6 часов" in sheet, "20 и больше: видно, что яд делает")
ok("Ступор" not in json.dumps(card, ensure_ascii=False) + sheet + party(pl2) and "true_psn" not in sheet, "названия игрок не видит")
ok("набором отравителя" not in sheet.lower(), "проверять больше нечего — кнопки нет")
n = rid()
forward(DAY)
post(pl2, f"/item/{it['id']}/assay")
ok(rid() == n, "и напрямую второй раз не проверить")
seen(pl2)
h = q("SELECT * FROM gm_hints WHERE kind = 'psnname' AND status = 'open'")[0]["id"]
ok("Мирра: свойства яда ясны" in party() and "Назвать яд" in party() and "свойства яда ясны" not in party(pl2), "название — решение Мастера: полоса только у него")
post(pl2, f"/hint/{h}/poison-name", 403)
post(gm, f"/hint/{h}/poison-name")
name_ = lambda: q("SELECT name FROM items WHERE id = ?", (it["id"],))[0]["name"]
ok(name_() == "Ступор" and prompts(pl2, "affnote")[0]["title"] == "Ступор" and "свойства яда ясны" not in party(), "«Назвать яд»: название у игрока, полосы нет")
undo()
ok(name_() == "Мутный флакон" and not prompts(pl2, "affnote") and "свойства яда ясны" in party(), "отмена вернула тайну и полосу")
post(gm, f"/hint/{h}/poison-name")
ok("psn_fx" not in q("SELECT data FROM items WHERE id = ?", (it["id"],))[0]["data"], "у названного яда лишних пометок нет")
seen(pl2)
ok(all(p["name"].lower() not in P.deed(p).lower() and "змеи" not in P.deed(p) for p in P.POISONS), "описание действия ни одного яда не называет")
own = P.clean({"name": "Слеза вдовы", "text": "Слезу вдовы варят из трав.", "dice": "2к6", "half": True})
ok(P.deed(own) == "Провал: 2к6, при успехе половина.", "свой яд, где название попало в текст, описан по полям")

# ---------- «Подсыпать» ----------
page = pl2.get(f"/character/{mirra}").get_data(as_text=True)
ok("Подсыпать" in page and "Подсыпать" not in gm.get(f"/character/{mirra}").get_data(as_text=True), "кнопка — у хозяина флакона")
ok(pl2.get(f"/item/{it['id']}/slip").get_json()["field"], "окно с вопросом")
post(pl2, f"/item/{it['id']}/slip", text="в кружку стражнику")
hid = q("SELECT id FROM gm_hints WHERE kind = 'slip' AND status = 'open'")[0]["id"]
ok("Мирра: подсыпать «Ступор»" in party() and "в кружку стражнику" in party(), "Мастеру — полоса")
post(gm, f"/hint/{hid}/slip", do="ask")
answer(rid(), mirra, 11)
ok("Ловкость рук: 1" in party(), "итог броска — в той же полосе")
post(gm, f"/hint/{hid}/slip", do="spend")
ok(q("SELECT qty FROM items WHERE id = ?", (it["id"],))[0]["qty"] == 0 and prompts(pl2, "affnote")[0]["title"] == "Получилось", "доза ушла")
undo()
ok(q("SELECT qty FROM items WHERE id = ?", (it["id"],))[0]["qty"] == 1 and "подсыпать «Ступор»" in party(), "отмена вернула дозу и просьбу")
seen(pl2)

# ---------- противоядие ----------
x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Противоядие', 'consumable', 2, 0, '{\"srd\": \"antitoxin\"}', 10, '')", (mirra,))
anti = q("SELECT id FROM items WHERE name = 'Противоядие'")[0]["id"]
page = pl2.get(f"/character/{mirra}").get_data(as_text=True)
ok("Выпить" in page and "Дать другому" in page, "у флакона две кнопки")
ok([t["name"] for t in pl2.get(f"/item/{anti}/antidote").get_json()["targets"]].count("Торин") == 1, "кому дать")
post(pl2, f"/item/{anti}/antidote")
ok([m for m in state(mirra)["marks"] if m.get("sp") == "antitoxin"][0]["ends"] == now() + 60, "час по часам мира")
ok("преимущество: противоядие" in win("psn:torpor").lower(), "и преимущество учтено")
post(pl2, f"/item/{anti}/antidote", target=torin)
ok(any(m.get("sp") == "antitoxin" for m in state(torin)["marks"]) and q("SELECT qty FROM items WHERE id = ?", (anti,))[0]["qty"] == 0, "дали другому")
forward(60)
ok(not any(m.get("sp") == "antitoxin" for m in state(mirra)["marks"]), "через час прошло")

# ---------- «Скрытое в сцене» и общая добыча ----------
ok("Масло таггита" in party() and 'value="psn:oil-of-taggit"' in party(), "яд можно спрятать в сцене")
post(gm, f"/campaign/{cid}/afflictions/flask", psn="serpent-venom", to="loot", qty="1")
ok("Змеиный яд" in party(pl), "флакон в общей добыче")
ok(len(P.POISONS) == 16 and all(P.FEEL.get(p["id"]) for p in P.POISONS if p["kind"] != "injury"), "у каждого тайного яда есть самочувствие")

# ---------- «Шёпот Иваны»: ни урона, ни состояний, но яд действует ----------
x("UPDATE afflictions SET stage = 'past'")
seen(pl2)
was = hp(mirra)
page = win("psn:ivanas-whisper")
ok("Шёпот Иваны" in page and "«Вещий сон»" in page, "яд есть в «Отравить»")
post(gm, f"/campaign/{cid}/afflictions/poison", psn="ivanas-whisper", at="now", hero=[mirra], src="Букет", way="inhaled")
answer(rid(), mirra, 2)
page = win(f"save:{rid()}")
ok("в ближайшем сне" in page.lower() and "Что чувствует герой" in page and "не подействовал" not in page, "провал: Мастер видит, что будет во сне")
post(gm, f"/campaign/{cid}/afflictions/save/{rid()}", do="apply", feel="Во сне пахнет духами.")
c = prompts(pl2, "affnote")
raw = json.dumps(c, ensure_ascii=False)
ok(c and c[-1]["title"] == "Что-то не так" and "пахнет духами" in raw and "Иван" not in raw and hp(mirra) == was, "игроку — сон без названия яда, хиты целы")
ok(aff(mirra)["stage"] == "cured" and data(mirra)["end"] == "подействовал", "яд отработал")

# ---------- «Известные яды и болезни»: рассказанное остаётся в листе ----------
x("UPDATE afflictions SET stage = 'past'")
post(gm, f"/affliction/{aff(mirra)['id']}/reveal", who=[mirra], tell_name="1", tell_does="1", words="На дне кубка осадок.")
x("UPDATE afflictions SET stage = 'past'")
sheet = pl2.get(f"/character/{mirra}").get_data(as_text=True)
ok("Известные яды и болезни" in sheet and "На дне кубка осадок." in sheet, "что узнал герой, осталось в листе, хотя яд прошёл")
ok("Известные яды и болезни" not in pl.get(f"/character/{mirra}").get_data(as_text=True), "другие игроки этого списка не видят")
print("ALL OK")
