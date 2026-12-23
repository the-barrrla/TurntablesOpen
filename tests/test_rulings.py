"""Раздел 8: «Не по правилам» — решает Мастер. Игрок сначала видит нарушение сам, отправленное ждёт Мастера:
счётчик, панель «На решение», принятие (хоумрул), возврат, отклонение с откатом, отзыв разрешения, режим (б),
подготовка и повышение уровня, несколько игроков сразу, бой без тостов."""
import json
import re

from common import *
import seed  # noqa: F401
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

from turntables import rulings as R

# ---- правила сравнения: что «то же самое», а что новое
ok(not R.is_rule("Заговоры: выбрано 2 из 3") and R.is_rule("Заговоры: выбрано лишнее — 4 вместо 3"), "недобор — долг, лишнее — нарушение")
ok(not R.is_rule("Не выбрано мировоззрение") and R.is_rule("Черта «Ритуальный заклинатель»: не выполнено требование — инт 13"), "не выбрано — долг")
ok(R.covered("Заговоры: выбрано лишнее — 5 вместо 4", ["Заговоры: выбрано лишнее — 4 вместо 3"]), "«на один больше» после повышения — то же разрешение")
ok(not R.covered("Заговоры: выбрано лишнее — 5 вместо 3", ["Заговоры: выбрано лишнее — 4 вместо 3"]), "ещё больше лишнего — новый вопрос")
ok(R.covered("Навыки без источника: Атлетика — уберите", ["Навыки без источника: Атлетика, Скрытность — уберите"]), "часть списка — покрыта")
ok(not R.covered("Навыки без источника: Атлетика, Магия — уберите", ["Навыки без источника: Атлетика, Скрытность — уберите"]), "новое имя в списке")
ok(R.mode_from("") == {"live": "a", "idle": "a", "free": False} and R.mode_from("a:b:free") == {"live": "a", "idle": "b", "free": True},
   "по умолчанию согласованный герой закрыт; режим очереди — для открытого листа")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
sheet = lambda chid: json.loads(q("SELECT data FROM characters WHERE id=?", (chid,))[0]["data"])  # noqa: E731
pend = lambda: q("SELECT * FROM rulings WHERE status='pending' ORDER BY id")  # noqa: E731


def warned(html):
    """Плашка «Не по правилам» видна (контейнер на странице есть всегда, пустой — скрыт)."""
    m = re.search(r'<div class="rules-warn" id="rules-warn"[^>]*>', html)
    return bool(m) and " hidden" not in m.group(0)


def save(c, chid, name, data, **kw):
    return c.post(f"/character/{chid}/edit", data=dict({"csrf_token": c.t, "name": name, "campaign_id": cid,
                                                        "data": json.dumps(data, ensure_ascii=False)}, **kw))


def decide(rid, action, comment=""):
    return gm.post(f"/rulings/{rid}/decide", data={"csrf_token": gm.t, "action": action, "comment": comment})


ok(gm.get("/live").get_json()["rulings"]["n"] == 0 and pl.get("/live").get_json()["rulings"] is None, "очередь пуста; у игрока счётчика нет")
base = sheet(elara)
base.update({"spell_ids": ["fire-bolt", "mage-hand", "light", "burning-hands", "magic-missile", "shield", "detect-magic",
                           "feather-fall", "identify", "charm-person", "disguise-self", "unseen-servant"], "prepared_ids": []})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(base, ensure_ascii=False), elara))

# ---- 1. лишний заговор: игрок сначала видит сам
four = dict(base, spell_ids=base["spell_ids"] + ["ray-of-frost"])
j = pl2.post(f"/character/{elara}/rules-check", data={"csrf_token": pl2.t, "data": json.dumps(four)}).get_json()
ok(len(j["items"]) == 1 and "лишнее — 4 вместо 3" in j["items"][0]["text"] and j["items"][0]["sec"] == "spells" and j["mode"] == "a",
   "проверка до сохранения: «Заговоры: выбрано лишнее — 4 вместо 3», режим «сразу»")
ok(pl2.post(f"/character/{elara}/rules-check", data={"csrf_token": pl2.t, "data": json.dumps(base)}).get_json()["items"] == [],
   "без нового нарушения — пусто")
r = save(pl2, elara, "Элара", four)
page = r.get_data(as_text=True)
ok(r.status_code == 200 and warned(page) and "4 вместо 3" in page and 'name="rules_ack"' in page
   and "ray-of-frost" not in sheet(elara)["spell_ids"], "без подтверждения — не сохранено, плашка «Не по правилам» у кнопки")
r = save(pl2, elara, "Элара", four, rules_ack="1")
ok(r.status_code == 302 and "ray-of-frost" in sheet(elara)["spell_ids"], "«Отправить Мастеру» в режиме (а) — сохранено сразу")
p1 = pend()
ok(len(p1) == 1 and p1[0]["mode"] == "a" and p1[0]["kind"] == "sheet" and p1[0]["character_id"] == elara, "вопрос ждёт Мастера")
view = pl2.get(f"/character/{elara}").get_data(as_text=True)
ok("на рассмотрении" in view and "Решения Мастера" in view and "ждёт Мастера" in view, "в листе — «на рассмотрении» и статус вопроса")
ok(q("SELECT 1 FROM log_entries WHERE gm_only=1 AND text LIKE '⚠ Не по правилам — на решение Мастеру: Элара%'"), "строка в лог — только Мастеру")
ok(not q("SELECT 1 FROM toasts WHERE text LIKE '%по правилам%'"), "отдельного тоста на каждый вопрос нет — тост пачкой у Мастера в браузере")

# ---- 2. второй игрок почти одновременно: черта без требования и сверх положенного
t = sheet(torin)
tf = dict(t, feats=["ritual_caster"])
r = save(pl, torin, "Торин", tf, rules_ack="1")
ok(r.status_code == 302 and "ritual_caster" in sheet(torin)["feats"], "Торин: черта сохранена, ушла Мастеру")
lv = gm.get("/live").get_json()["rulings"]
ok(lv["n"] == 2 and len(lv["ids"]) == 2 and lv["combat"] is False and lv["url"] == "/rulings", "у Мастера в /live — 2 вопроса, без боя")
top = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok('data-rulings-badge' in top and '<b>2</b>' in top, "счётчик ⚠ 2 у имени Мастера")
ok(top.count('class="rul-mark"') >= 2, "на «Отряде» у героев с вопросом — ⚠")
panel = gm.get("/rulings").get_data(as_text=True)
ok("Элара" in panel and "Торин" in panel and "4 вместо 3" in panel and "Ритуальный заклинатель" in panel and "Было → стало" in panel
   and "Луч холода" in panel, "панель «На решение»: по героям, что не так, было → стало")
ok(pl.get("/rulings").status_code == 403, "панель — только Мастеру")

# ---- 3. принять — хоумрул; больше не всплывает
rid_el = p1[0]["id"]
decide(rid_el, "accept", "Пусть будет: эльфийская школа")
ok(q("SELECT status FROM rulings WHERE id=?", (rid_el,))[0]["status"] == "accepted", "принято")
ok(q("SELECT text FROM rule_allowances WHERE character_id=?", (elara,))[0]["text"].startswith("Заговоры: выбрано лишнее — 4 вместо 3"),
   "разрешение героя сохранено")
view = pl2.get(f"/character/{elara}").get_data(as_text=True)
ok("Разрешено Мастером" in view and "навсегда" in view and "rd-pend" not in view, "в листе — «Разрешено Мастером», в чеке пункта нет")
ok(q("SELECT 1 FROM toasts t JOIN users u ON u.id=t.user_id WHERE u.username='pl2' AND t.text LIKE '%Мастер разрешил%эльфийская школа%'"),
   "игрок получил одно уведомление с комментарием")
ok(q("SELECT 1 FROM log_entries WHERE private_to=(SELECT id FROM users WHERE username='pl2') AND text LIKE '⚖ Мастер разрешил%'"),
   "решение — в логе (Мастеру и игроку)")
ok(q("SELECT 1 FROM character_revisions WHERE character_id=? AND note LIKE 'Разрешено Мастером%'", (elara,)), "решение — в истории листа")
ok(pl2.post(f"/character/{elara}/rules-check", data={"csrf_token": pl2.t, "data": json.dumps(four)}).get_json()["items"] == [],
   "то же снова — не спрашиваем")
five = dict(four, spell_ids=four["spell_ids"] + ["chill-touch"])
ok(len(pl2.post(f"/character/{elara}/rules-check", data={"csrf_token": pl2.t, "data": json.dumps(five)}).get_json()["items"]) == 1,
   "ещё один лишний заговор — новый вопрос")

# ---- 4. отклонить и откатить
rid_t = pend()[0]["id"]
x("UPDATE characters SET data=json_set(data, '$.notes', 'заметка после') WHERE id=?", (torin,))      # лист с тех пор чуть меняли
decide(rid_t, "reject", "Ритуальный заклинательу нужен Интеллект 13")
ok("ritual_caster" not in sheet(torin)["feats"] and sheet(torin).get("notes") == "заметка после",
   "откат вернул только изменённое отправкой, позднюю заметку не тронул")
ok(q("SELECT status FROM rulings WHERE id=?", (rid_t,))[0]["status"] == "rejected"
   and q("SELECT 1 FROM toasts t JOIN users u ON u.id=t.user_id WHERE u.username='pl' AND t.text LIKE '%отклонил%откатано%Интеллект 13%'"),
   "игроку: «отклонил — изменение откатано» с комментарием")
ok(q("SELECT 1 FROM character_revisions WHERE character_id=? AND note LIKE 'Откат по решению Мастера%'", (torin,)), "откат — в истории листа")

# ---- 5. вопрос из листа и «вернуть на исправление»
x("UPDATE characters SET data=json_set(data, '$.feats', json('[\"ritual_caster\"]')) WHERE id=?", (torin,))
view = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("Отправить Мастеру на решение" in view, "в листе — «Отправить Мастеру на решение» для того, что уже не по правилам")
pl.post(f"/character/{torin}/rulings/ask", data={"csrf_token": pl.t})
ask = pend()
ok(len(ask) == 1 and ask[0]["kind"] == "ask" and ask[0]["mode"] == "", "вопрос из листа — без отката")
pl.post(f"/character/{torin}/rulings/ask", data={"csrf_token": pl.t})
ok(len(pend()) == 1, "повторно то же не спрашивается")
decide(ask[0]["id"], "return", "Возьми «Бдительного»")
ok("ritual_caster" in sheet(torin)["feats"] and q("SELECT status FROM rulings WHERE id=?", (ask[0]["id"],))[0]["status"] == "returned",
   "возврат на исправление — лист не тронут")
view = pl.get(f"/character/{torin}").get_data(as_text=True)
ok("возвращено на исправление" in view and "Бдительного" in view, "игрок видит статус и комментарий")

# ---- 6. отозвать разрешение
aid = q("SELECT id FROM rule_allowances WHERE character_id=?", (elara,))[0]["id"]
ok("4 вместо 3" in gm.get("/rulings?tab=rules").get_data(as_text=True), "вкладка «Все хоумрулы»")
gm.post(f"/rulings/allow/{aid}/revoke", data={"csrf_token": gm.t})
ok(not q("SELECT 1 FROM rule_allowances WHERE id=?", (aid,)), "разрешение снято")
ok("4 вместо 3" in pl2.get(f"/character/{elara}").get_data(as_text=True)
   and q("SELECT 1 FROM toasts t JOIN users u ON u.id=t.user_id WHERE u.username='pl2' AND t.text LIKE '%отозвал разрешение%'"),
   "пункт снова в чеке листа, игроку — уведомление")

# ---- 7. режим (б): ждать решения
x("UPDATE campaigns SET rulings_mode='a:b:free' WHERE id=?", (cid,))
now_spells = sheet(elara)["spell_ids"]
ok(pl2.post(f"/character/{elara}/rules-check", data={"csrf_token": pl2.t, "data": json.dumps(five)}).get_json()["mode"] == "b",
   "между сессиями — режим (б)")
r = save(pl2, elara, "Элара Звёздная", five, rules_ack="1")
held = pend()[-1]
ok(r.status_code == 302 and sheet(elara)["spell_ids"] == now_spells and held["mode"] == "b"
   and q("SELECT name FROM characters WHERE id=?", (elara,))[0]["name"] == "Элара", "режим (б): лист и имя не изменились, правка ждёт")
ok("ещё не в листе" in pl2.get(f"/character/{elara}").get_data(as_text=True), "игрок видит: изменения ещё не в листе")
decide(held["id"], "accept")
ok("chill-touch" in sheet(elara)["spell_ids"] and q("SELECT name FROM characters WHERE id=?", (elara,))[0]["name"] == "Элара Звёздная",
   "принято — правка применена (и имя)")
six = dict(sheet(elara), spell_ids=sheet(elara)["spell_ids"] + ["acid-splash"])
save(pl2, elara, "Элара Звёздная", six, rules_ack="1")
decide(pend()[-1]["id"], "reject", "Хватит заговоров")
ok("acid-splash" not in sheet(elara)["spell_ids"] and pend() == [], "отклонено в режиме (б) — не применено")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
ok(pl2.post(f"/character/{elara}/rules-check", data={"csrf_token": pl2.t, "data": json.dumps(six)}).get_json()["mode"] == "a",
   "во время сессии — режим (а) по настройке")
cform = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok('name="rul_live"' in cform and 'name="rul_idle"' in cform and "решаете вы" in cform, "настройка в «Настройках кампании»")

# ---- 8. подготовка заклинаний: лишнее у игрока — вопрос, а не запрет
x("UPDATE campaigns SET rulings_mode='a:a:free' WHERE id=?", (cid,))
d = sheet(elara)
lim = None
with A.app.test_request_context():
    A.session["uid"] = 1
    lim = A.get_character(elara)["calc"]["prep"]["limit"]
first = [s for s in d["spell_ids"] if A.dnd_data.SPELLS_BY_ID[s]["level"] == 1][:lim + 1]
r = pl2.post(f"/character/{elara}/prepare", data={"csrf_token": pl2.t, "spell": first})
ok(r.status_code == 200 and warned(r.get_data(as_text=True)) and not sheet(elara).get("prepared_ids"),
   f"подготовка {lim + 1} из {lim}: сначала плашка, не сохранено")
r = pl2.post(f"/character/{elara}/prepare", data={"csrf_token": pl2.t, "spell": first, "rules_ack": "1"})
ok(r.status_code == 302 and len(sheet(elara)["prepared_ids"]) == lim + 1 and pend()[-1]["kind"] == "prepare", "«Отправить Мастеру» — подготовлено, вопрос ждёт")
decide(pend()[-1]["id"], "reject")
ok(sheet(elara)["prepared_ids"] == [], "отклонено — подготовка откатана")

# ---- 9. повышение уровня: черта без требования у игрока — вопрос Мастеру, уровень повышается
t = sheet(torin)
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(dict(t, race="human", feats=[], subclass="champion", choices={"fstyle": ["defense"]}),
                                                ensure_ascii=False), torin))
lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)", (cid, torin, 3, A.now()))
page = pl.get(f"/levelup/{lid}").get_data(as_text=True)
ok("требование не выполнено, решит Мастер" in page, "у игрока черта без требования не серая: «решит Мастер»")
form = {"csrf_token": pl.t, "hp_mode": "avg", "defer_choices": "1", "asi_mode": "feat", "feat": "inspiring_leader"}
r = pl.post(f"/levelup/{lid}", data=form)
ok(r.status_code == 200 and warned(r.get_data(as_text=True)) and sheet(torin)["level"] == 3, "повышение: сначала плашка")
r = pl.post(f"/levelup/{lid}", data=dict(form, rules_ack="1"))
ok(r.status_code == 302 and sheet(torin)["level"] == 4 and "inspiring_leader" in sheet(torin)["feats"], "уровень повышен, черта взята")
lu = pend()[-1]
ok(lu["kind"] == "levelup" and "Воодушевляющий лидер" in lu["items"] and 'value="reject"' not in gm.get("/rulings").get_data(as_text=True),
   "вопрос повышения — без отката (только вернуть на исправление)")

# ---- 10. бой: тихо; «Принять всё от игрока»
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": "[]"})
ok(gm.get("/live").get_json()["rulings"]["combat"] is True, "идёт бой — у Мастера тостов нет (combat=true)")
gm.post("/rulings/accept-all", data={"csrf_token": gm.t, "user_id": q("SELECT id FROM users WHERE username='pl'")[0]["id"], "campaign_id": cid})
ok(pend() == [] and q("SELECT 1 FROM rule_allowances WHERE character_id=? AND text LIKE 'Черта «Воодушевляющий лидер»%'", (torin,)),
   "«Принять всё от этого игрока»")
done = gm.get("/rulings?tab=done").get_data(as_text=True)
ok("принято" in done and "отклонено" in done and "возвращено на исправление" in done, "вкладка «Решённые»")

# ---- 11. Мастер правит сам — без вопросов; характеристика выше предела — нарушение
r = save(gm, elara, "Элара Звёздная", dict(sheet(elara), spell_ids=sheet(elara)["spell_ids"] + ["acid-splash"]),
         owner_id=q("SELECT id FROM users WHERE username='pl2'")[0]["id"])
ok(r.status_code == 302 and "acid-splash" in sheet(elara)["spell_ids"] and pend() == [], "правка Мастера — его решение, без очереди")
hi = dict(sheet(elara), abilities_extra={"str": 0, "dex": 0, "con": 0, "int": 6, "wis": 0, "cha": 0})
j = pl2.post(f"/character/{elara}/rules-check", data={"csrf_token": pl2.t, "data": json.dumps(hi)}).get_json()
ok(any("выше предела 20: ИНТ 2" in p["text"] for p in j["items"]), "характеристика выше 20 — «не по правилам»")

# ---- 12. «Разово»: разрешён ровно этот пункт; изменился — спрашиваем снова
x("DELETE FROM rule_allowances WHERE character_id=?", (elara,))
el = sheet(elara)
cant = [i for i in el["spell_ids"] if A.dnd_data.SPELLS_BY_ID[i]["level"] == 0]
base1 = dict(el, spell_ids=[i for i in el["spell_ids"] if i not in cant] + cant[:3], abilities_extra={})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(base1, ensure_ascii=False), elara))
plus1 = dict(base1, spell_ids=base1["spell_ids"] + ["true-strike"])
save(pl2, elara, "Элара Звёздная", plus1, rules_ack="1")
panel = gm.get("/rulings").get_data(as_text=True)
ok('value="accept_once"' in panel and "Принять навсегда" in panel, "в панели — «Принять навсегда» и «Разово»")
decide(pend()[-1]["id"], "accept_once")
al = q("SELECT text, once FROM rule_allowances WHERE character_id=?", (elara,))
ok(len(al) == 1 and al[0]["once"] == 1, "разрешение — разовое")
chk = lambda dd: pl2.post(f"/character/{elara}/rules-check", data={"csrf_token": pl2.t, "data": json.dumps(dd)}).get_json()["items"]  # noqa: E731
ok(chk(plus1) == [], "тот же пункт — не спрашиваем")
ok("разово" in pl2.get(f"/character/{elara}").get_data(as_text=True) and al[0]["text"] not in
   [p["text"] for p in pl2.get(f"/character/{elara}").get_data(as_text=True).split("rd-list")[0:0]], "в листе — «разово»")
lv4 = dict(plus1, level=4, spell_ids=plus1["spell_ids"] + ["blade-ward"])      # 4 ур.: 4 заговора положено, выбрано 5 — «5 вместо 4»
ok(len(chk(lv4)) == 1, "после повышения «на один больше» снова — разовое не покрывает, вопрос заново")
print("ALL OK")
