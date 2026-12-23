"""Раздел 23: «Дикий облик» и «Превращение» (1.2), призванные существа в бою (1.12), скакун (1.33)."""
import json

from common import *
import seed  # noqa: F401

from turntables import shapes as SH
from turntables import tracker

ok(SH.wild_limit({"cls": {"id": "druid"}, "subclass": None, "level": 2}) == (0.25, True, True)
   and SH.wild_limit({"cls": {"id": "druid"}, "subclass": {"id": "moon"}, "level": 2})[0] == 1.0
   and SH.wild_limit({"cls": {"id": "druid"}, "subclass": {"id": "moon"}, "level": 9})[0] == 3.0
   and SH.wild_limit({"cls": {"id": "wizard"}, "level": 9}) is None, "пределы «Дикого облика»: по уровню, у Круга Луны — свои")
B = {b["name"]: b for b in SH.beasts(0.25, True, True)}
ok(B["Волк"]["ok"] and not B["Бурый медведь"]["ok"] and "ПО 1" in B["Бурый медведь"]["why"], "медведь — ПО 1, больше 1/4: серый с причиной")
ok(not B["Ястреб"]["ok"] and "полёт" in B["Ястреб"]["why"], "летающий — серый до 8 уровня")
st = tracker.normalize({"form": {"name": "Волк", "hp": 11, "hp_max": 11, "ac": 13}})
notes = []
tracker.damage(st, tracker.Ctx("Борин", hp_max=30), 15, notes)
ok(st["form"] is None and st["hp"] == 26 and "форма «Волк» спала, 4 урона переходят на Борин" in notes[0], "урон снимает хиты формы, излишек — друиду")
st = tracker.normalize({"form": {"name": "Волк", "hp": 5, "hp_max": 11, "ac": 13}})
tracker.heal(st, tracker.Ctx("Борин", hp_max=30), 4, [])
ok(st["form"]["hp"] == 9 and st["hp"] is None, "лечение в облике — хитам формы")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"class": "druid", "subclass": "moon", "level": 2})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
e = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
e.update({"class": "wizard", "level": 7, "spell_ids": ["polymorph", "summon-beast"], "prepared_ids": ["polymorph", "summon-beast"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(e, ensure_ascii=False), elara))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
R = lambda: {r_["name"]: r_ for r_ in q("SELECT * FROM combatants")}
rows = R()
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{rows[n]['id']}": str(v) for n, v in {"Торин": 20, "Элара": 15, "Гоблин": 10}.items()}, csrf_token=gm.t))
stt = lambda ch: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])

# Дикий облик
ok(SH.glyph("srd:brown-bear") == "🐻" and SH.glyph("srd:giant-wolf-spider") == "🕷" and SH.glyph("srd:sea-horse") != "🐎" and SH.glyph("x") == "🐾",
   "силуэт зверя для телевизора по ссылке бестиария")
bonus = {g_["name"]: g_ for g_ in pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").get_json()["groups"]["bonus"]}
ok(bonus["Дикий облик"]["ok"] and bonus["Дикий облик"]["href"].endswith(f"/character/{torin}/shape"), "панель хода: «Дикий облик» (Круг Луны — бонусным)")
ok("Дикий облик: выбрать зверя" in pl.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True), "«⚡ Действие»: «Дикий облик» во вкладке «Умение»")
html = pl.get(f"/character/{torin}/shape").get_data(as_text=True)
ok("Бурый медведь" in html and "<small>ПО до</small> 1</p>" in html, "у друида Круга Луны 2 ур. — звери до ПО 1")
ok(pl2.get(f"/character/{torin}/shape").status_code == 403, "чужой облик не выбрать")
pl.post(f"/character/{torin}/shape", data={"csrf_token": pl.t, "ref": "srd:brown-bear", "mode": "wild"})
f = stt(torin)["form"]
ok(f["name"] == "Бурый медведь" and f["hp"] == 34 and f["ac"] == 11 and next(r_["cur"] for r_ in stt(torin)["resources"] if r_["key"] == "wildshape") == 1,
   "облик бурого медведя: хиты формы 34, КД 11, использование потрачено")
ok(json.loads(q("SELECT econ FROM combatants WHERE id=?", (rows["Торин"]["id"],))[0]["econ"]).get("bonus"), "в бою облик Круга Луны тратит бонусное действие")
P = pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").get_json()["groups"]["bonus"]
ok(any(g_["name"] == "Выйти из облика «Бурый медведь»" and g_["post"]["who"] == f"pc:{torin}" for g_ in P), "в облике на панели — «Выйти из облика»")
html = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("shape-bars" in html and "Хиты формы" in html and "<b>34</b>" in html and "Хиты друида" in html, "в листе — две полосы: хиты формы и хиты друида")
with A.app.test_request_context("/"):
    A.g.user = q("SELECT * FROM users WHERE username='gm'")[0]
    th = A.tv_hero(A.get_character(torin))
ok(th["form_glyph"] == "🐻", "телевизор: силуэт медведя вместо портрета")
ac = gm.get(f"/campaign/{cid}/attack/info?actor=en:{rows['Гоблин']['id']}&target=pc:{torin}&src=src-monster=1").get_json()["ac"]
ok(ac == 11, "КД героя в облике — КД зверя")
html = pl.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True)
ok("src-monster" in html and "Когти" in html, "в облике атаки — зверя")
mv = pl.get(f"/campaign/{cid}/turn/panel?actor=pc:{torin}").get_json()["econ"]["move"]
ok(mv["ft"] == 40 and ("лазание", 30) in [tuple(o) for o in mv["other"]], "скорости — зверя")
ok("хиты формы" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "в трекере — хиты формы и хиты героя")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"en:{rows['Гоблин']['id']}", "type": "attack", "econ": "action",
                                         "effect": "damage", "amount": "40", "target": f"pc:{torin}", "hitmod": "n"})
s1 = stt(torin)
ok(s1["form"] is None and any("спала, 6 урона" in r_["text"] for r_ in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 5")), "форма спала — 6 урона переходят на друида")
revs = lambda: [json.loads(r_["data"]) for r_ in q("SELECT data FROM fx_events WHERE kind='shape-revert' ORDER BY id")]
ok(revs() == [{"who": "Торин", "form": "Бурый медведь", "mode": "wild"}], "хиты формы на нуле — сцена «Облик спал» одна, у всех")
ents = lambda: [json.loads(r_["data"]) for r_ in q("SELECT data FROM fx_events WHERE kind='shape-enter' ORDER BY id")]
ok(ents() == [{"who": "Торин", "form": "Бурый медведь", "mode": "wild"}], "«Дикий облик» — сцена входа в облик, одна")
ok("shape-enter" in A.FX_MOMENTS, "вход в облик — сцена мгновения: опоздавшим её не показывают")
live_kinds = lambda c_: [e["kind"] for e in c_.get("/live").get_json().get("fx", [])]
from vtt_util import tv_client  # noqa: E402
ok("shape-revert" in live_kinds(pl) and "shape-revert" in live_kinds(gm) and "shape-revert" in [e["kind"] for e in tv_client(gm, "tvshape").get("/tv/state").get_json()["fx"]],
   "сцена приходит игрокам, Мастеру и на телевизор")
pl.post(f"/character/{torin}/shape", data={"csrf_token": pl.t, "ref": "srd:wolf", "mode": "wild"})
with A.app.test_request_context("/"):
    A.g.user = q("SELECT * FROM users WHERE username='gm'")[0]
    ok(A.tv_hero(A.get_character(torin))["form"] == "Волк", "телевизор получает облик: «Торин — в облике: волк»")
pl.post(f"/campaign/{cid}/shape/end", data={"csrf_token": pl.t, "who": f"pc:{torin}"})
ok(stt(torin)["form"] is None and "выходит из облика «Волк»" in q("SELECT text FROM log_entries ORDER BY id DESC")[0]["text"], "«Выйти из облика»")
ok(len(revs()) == 2 and revs()[-1]["form"] == "Волк", "«Выйти из облика» — та же сцена")
html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok('class="shape-fx"' in html and "--age:" in html and "облик спал" in html, "только что спала форма — «возвращение» на блоке хитов (с поправкой на прошедшее время)")

# выход из облика по окончании времени (1.2): часы мира дошли до конца облика
x("UPDATE campaigns SET world_time = 1000 WHERE id = ?", (cid,))
x("UPDATE combatants SET econ = '{}' WHERE id = ?", (rows["Торин"]["id"],))
s_ = stt(torin)
for r_ in s_["resources"]:
    if r_["key"] == "wildshape":
        r_["cur"] = r_["max"]          # короткий отдых: применения облика вернулись
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s_, ensure_ascii=False), torin))
pl.post(f"/character/{torin}/shape", data={"csrf_token": pl.t, "ref": "srd:wolf", "mode": "wild"})
ok(stt(torin)["form"]["ends"] == 1060, "облик друида 2 ур. — на час (до 1060 мин.)")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": "30"})
ok(stt(torin)["form"] is not None, "полчаса — облик держится")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": "31"})
ok(stt(torin)["form"] is None and any("время вышло" in r_["text"] for r_ in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 4")),
   "часы мира прошли час — облик спал сам, запись в логе")
ok(len(revs()) == 3, "облик спал по времени — сцена тоже")

# Превращение: держится концентрацией
pl2.post(f"/character/{elara}/shape", data={"csrf_token": pl2.t, "ref": "srd:giant-ape", "mode": "poly", "target": f"pc:{torin}"})
ok(stt(torin).get("form") is None, "гигантская обезьяна (ПО 7) — больше уровня цели: нельзя")
pl2.post(f"/character/{elara}/shape", data={"csrf_token": pl2.t, "ref": "srd:wolf", "mode": "poly", "target": f"pc:{torin}"})
ok(stt(torin)["form"]["kind"] == "poly" and stt(elara)["conc"]["spell"] == "Превращение", "«Превращение» Торина в волка; Элара концентрируется")
ok(ents()[-1] == {"who": "Торин", "form": "Волк", "mode": "poly"}, "«Превращение» — та же сцена входа, со своим светом")
pl2.post(f"/character/{elara}/track", data={"csrf_token": pl2.t, "op": "conc_end"})
html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("trk-form" not in html, "концентрация сорвалась — форма снялась (в трекере только хиты героя)")
# «Превращение» на враге: концентрация сорвалась — облик спадает и у него (1.2)
pl2.post(f"/character/{elara}/shape", data={"csrf_token": pl2.t, "ref": "srd:rat", "mode": "poly", "target": f"en:{rows['Гоблин']['id']}"})
gob_st = lambda: json.loads(q("SELECT state FROM combatants WHERE id=?", (rows["Гоблин"]["id"],))[0]["state"] or "{}")
ok((gob_st().get("form") or {}).get("name") == "Крыса", "гоблин превращён в крысу")
pl2.post(f"/character/{elara}/track", data={"csrf_token": pl2.t, "op": "conc_end"})
gm.get(f"/campaign/{cid}/combat")
ok(not gob_st().get("form") and any("Гоблин" in r_["text"] and "концентрация" in r_["text"] for r_ in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 4")),
   "концентрация Элары сорвалась — гоблин снова гоблин, запись в логе")
ok(revs()[-1]["form"] == "Крыса", f"враг вернулся из облика — сцена «Облик спал» ({revs()[-1]})")

# Призванное существо: «Вывести в бой» сразу после хозяйки, действует владелица, исчезает с концентрацией
html = pl2.get(f"/character/{elara}").get_data(as_text=True)
ok("Вывести в бой" in html, "в листе у призыва — «Вывести в бой»")
pl2.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl2.t, "ch": elara, "key": "summon-beast"})
rows = R()
spirit = next(r_ for n, r_ in rows.items() if "спутник Элара" in n)
ok(json.loads(spirit["extra"])["after"] == rows["Элара"]["id"] and spirit["initiative"] == 15, "дух зверя — сразу после Элары")
ok(stt(elara)["conc"]["spell"] == "Призыв духа зверя", "призыв держится концентрацией — она началась сама")
html = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok(html.index("Элара") < html.index(spirit["name"]) < html.index("Гоблин") and "спутник" in html, "в порядке ходов дух — между Эларой и гоблином, подписан «спутник»")
ok(pl2.get(f"/campaign/{cid}/turn/panel?actor=en:{spirit['id']}").status_code == 200 and pl.get(f"/campaign/{cid}/turn/panel?actor=en:{spirit['id']}").status_code == 403,
   "духом действует его хозяйка, а не другой игрок")
n_before = len(q("SELECT id FROM combatants"))
pl2.post(f"/character/{elara}/track", data={"csrf_token": pl2.t, "op": "conc_end"})
gm.get(f"/campaign/{cid}/combat")
ok(len(q("SELECT id FROM combatants")) < n_before and any("исчез: концентрация сорвана" in r_["text"] for r_ in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 5")),
   "концентрация сорвалась — дух исчез с записью в логе")

# Фамильяр: у него нет своего статблока в листе, облик берётся из справочника (раньше — ошибка сервера)
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(dict(d, spell_ids=list(d.get("spell_ids", [])) + ["find-familiar"]), ensure_ascii=False), elara))
r = pl2.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl2.t, "ch": elara, "key": "familiar", "ref": "raven"})
raven = next((r_ for n, r_ in R().items() if "Ворон" in n), None)
ok(r.status_code == 302 and raven and raven["monster"] == "srd:raven" and raven["hp_max"] == 1, "фамильяр в облике ворона — в бою, хиты и статблок из справочника")
x("DELETE FROM combatants WHERE id=?", (raven["id"],))
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))

# скакун
rows = R()
gm.post(f"/campaign/{cid}/combat/mount", data={"csrf_token": gm.t, "cb": rows["Элара"]["id"], "action": "mount", "mount": rows["Гоблин"]["id"]}, headers={"X-Requested-With": "fetch"})
g = json.loads(q("SELECT extra FROM combatants WHERE id=?", (rows["Гоблин"]["id"],))[0]["extra"])
ok(g["rider"] == rows["Элара"]["id"] and g["after"] == rows["Элара"]["id"] and any(m["k"] == "mount" for m in stt(elara)["marks"]), "Элара верхом: скакун ходит за ней")
html = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok("верхом: Гоблин" in html and "под всадником: Элара" in html, "в строках — «верхом» и «под всадником»")
# в ход управляемого скакуна — только Рывок, Отход, Уклонение (1.33); «Сесть» отняло половину скорости всадника
P = gm.get(f"/campaign/{cid}/turn/panel?actor=en:{rows['Гоблин']['id']}").get_json()
acts = {x["name"]: x for x in P["groups"]["action"]}
ok(all(acts[n]["ok"] for n in ("Рывок", "Отход", "Уклонение")) and not acts["Засада"]["ok"]
   and not next(x for n, x in acts.items() if n not in ("Рывок", "Отход", "Уклонение") and not x.get("common"))["ok"]
   and acts["Засада"]["why"] == "управляемый скакун: только Рывок, Отход или Уклонение", "панель скакуна: доступны только Рывок, Отход, Уклонение")
w = gm.post(f"/campaign/{cid}/action/warnings", data={"csrf_token": gm.t, "actor": f"en:{rows['Гоблин']['id']}", "type": "attack", "econ": "action"},
            headers={"X-Requested-With": "fetch"}).get_json()["warnings"]
ok(any(x["code"] == "mount" for x in w), "атака скакуном — предупреждение «только Рывок, Отход или Уклонение»")
w = gm.post(f"/campaign/{cid}/action/warnings", data={"csrf_token": gm.t, "actor": f"en:{rows['Гоблин']['id']}", "type": "common", "common": "dodge", "econ": "action"},
            headers={"X-Requested-With": "fetch"}).get_json()["warnings"]
ok(not any(x["code"] == "mount" for x in w), "Уклонение скакуном — без предупреждения")
mv = pl2.get(f"/campaign/{cid}/turn/panel?actor=pc:{elara}").get_json()["econ"]["move"]
ok(mv["ft"] == 15 and any("сел верхом" in l and "−15" in l for l in mv["lines"]), f"всадник сел — движение 30 − 15: {mv}")
gm.post(f"/campaign/{cid}/combat/mount", data={"csrf_token": gm.t, "cb": rows["Элара"]["id"], "action": "fall"})
ok([p for p in pl2.get("/live").get_json()["prompts"] if p.get("type") == "gsave" and p["dc"] == 10], "скакуна сдвинули — у Элары спасбросок ЛОВ Сл 10")
gm.post(f"/campaign/{cid}/combat/mount", data={"csrf_token": gm.t, "cb": rows["Элара"]["id"], "action": "dismount"})
ok(not any(m["k"] == "mount" for m in stt(elara)["marks"]) and "слезает" in q("SELECT text FROM log_entries WHERE kind='combat' ORDER BY id DESC")[0]["text"], "«Слезть»")
mv = pl2.get(f"/campaign/{cid}/turn/panel?actor=pc:{elara}").get_json()["econ"]["move"]
ok(mv["ft"] == 0 and any("×2 −30" in l for l in mv["lines"]), f"сесть и слезть в один ход — вся скорость: {mv}")
print("ALL OK")
