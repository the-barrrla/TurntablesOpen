"""Раздел 23: числа у заклинаний (1.1) — разбор из текста карточек, проверка Мастером, подсказка в карточке и форме."""
import os
import json

from common import *
import seed  # noqa: F401

from turntables import spell_numbers as N
from turntables.spell_numbers_data import COND, FIX, NOBODY, PARTS2

A_ = N.AUTO
fb = A_["fireball"]
ok(fb["save"] == "dex" and fb["half"] and fb["dmg"] == "8к6" and fb["dt"] == "fire" and fb["up"] == "1к6" and fb["shape"] == "sphere" and fb["ft"] == 20,
   "«Огненный шар»: спасбросок ЛОВ, 8к6 огнём, половина при успехе, +1к6 за круг, сфера 20 фт.")
ok(A_["fire-bolt"]["atk"] == "ranged" and A_["fire-bolt"]["cantrip"] and A_["fire-bolt"]["dmg"] == "1к10", "«Огненный снаряд»: дальнобойная атака, заговор растёт")
ok(A_["inflict-wounds"]["atk"] == "melee" and A_["inflict-wounds"]["dt"] == "necrotic", "«Нанесение ран»: рукопашная атака, некротическая энергия")
ok(A_["cure-wounds"]["heal"] == "1к8+мод" and A_["cure-wounds"]["up"] == "1к8" and not A_["cure-wounds"]["dmg"], "«Лечение ран»: 1к8 + модификатор, +1к8 за круг")
ok(A_["hold-person"]["save"] == "wis" and A_["hold-person"]["cond"] == "paralyzed", "«Удержание личности»: спасбросок МДР, паралич")
ok(A_["burning-hands"]["shape"] == "cone" and A_["burning-hands"]["ft"] == 15 and A_["lightning-bolt"]["shape"] == "line", "области: конус и линия")
ok(N.dice_at(fb, 3, 5)["dmg"] == "10к6" and N.dice_at(A_["fire-bolt"], 0, None, 11)["dmg"] == "3к10" and N.dice_at(A_["cure-wounds"], 1, 3)["heal"] == "3к8+мод",
   "кости с ячейкой выше и по уровню заговора")
ok(N.line(fb, 3, 15) == "Спасбросок ЛОВ | Сл 15 | 8к6 огнём | половина при успехе | сфера 20 фт. | +1к6 за круг выше", "строка чисел в карточке")
ok(sum(1 for n in A_.values() if N.has_numbers(n)) >= 260, "числа найдены у всех заклинаний с уроном, лечением, спасброском или состоянием")
ok(not A_["shield"]["cond"] and not A_["see-invisibility"]["cond"] and A_["invisibility"]["cond"] == "invisible", "«невидимый барьер» «Щита» — не состояние «невидимый»")
ok((A_["magic-missile"]["darts"], A_["magic-missile"]["mod"]) == (3, 1) and A_["scorching-ray"]["rays"] == 3 and A_["disintegrate"]["mod"] == 40, "три стрелы по 1к4 + 1, три луча, 10к6 + 40")
ok(all(A_[i]["half"] for i in ("thunderwave", "blight", "cloudkill", "enervation", "psychic-scream")) and not A_["disintegrate"]["half"], "половина урона при успехе — и там, где она сказана другими словами")
ok(A_["spiritual-weapon"]["step"] == 2 and N.dice_at(A_["spiritual-weapon"], 2, 5)["dmg"] == "2к8" and N.dice_at(A_["spiritual-weapon"], 2, 3)["dmg"] == "1к8", "«за каждые два круга выше»")
ok("стрел: 3, каждая 1к4 + 1 силовым полем" in N.line(A_["magic-missile"], 1), "строка чисел: " + N.line(A_["magic-missile"], 1))
ok(all(not n.get(k) or N.DICE_RX.fullmatch(n[k]) for n in A_.values() for k in ("dmg", "heal", "up")) and all(len(n.get("note") or "") <= 160 for n in A_.values()),
   "кости у всех заклинаний читаются, пометки влезают в поле")
ok(set(FIX) | set(COND) | set(NOBODY) | set(PARTS2) <= set(A_), "поправки — только к заклинаниям справочника")
ln = lambda i: N.line(A_[i], N.D.SPELLS_BY_ID[i]["level"])
ok(ln("disintegrate") == "Спасбросок ЛОВ | 10к6 + 40 силовым полем | +3к6 за круг выше" and N.shown(A_["disintegrate"])["dmg"] == "10к6+40", "«Распад»: 10к6 + 40, и в поле формы тоже")
ok(ln("magic-missile") == "стрел: 3, каждая 1к4 + 1 силовым полем | ещё стрела за круг выше", "«Волшебная стрела»: " + ln("magic-missile"))
ok(ln("flame-strike").startswith("Спасбросок ЛОВ | 4к6 излучением + 4к6 огнём"), "«Небесный огонь»: оба вида урона")
ok("1к8 + модификатор силовым полем" in ln("spiritual-weapon") and "за два круга выше" in ln("spiritual-weapon"), "«Божественное оружие»: +1к8 за каждые два круга")
ok(A_["hex"]["when"] == "hit" and A_["hex"]["note"] and not A_["phantasmal-killer"]["dmg"] and "4к10" in A_["phantasmal-killer"]["note"],
   "урон не в момент накладывания («Сглаз», «Воображаемый убийца») — с пометкой, когда он случится")
ok(N.can_crit("storm-sphere") and N.can_crit("ice-knife") and not N.can_crit("fireball"), "крит остаётся у заклинаний, чья атака — потом, отдельным действием")
halves = ("thunderwave", "arms-of-hadar", "dissonant-whispers", "spirit-guardians", "blight", "cloudkill", "sunbeam", "sunburst", "tidal-wave", "chain-lightning",
          "dragons-breath", "wall-of-light", "psychic-scream", "gravity-sinkhole", "tashas-mind-whip",
          "destructive-wave")
ok(all(A_[i]["save"] and A_[i]["half"] for i in halves) and not any(A_[i]["half"] for i in ("sacred-flame", "disintegrate", "black-tentacles", "phantasmal-killer")),
   "половина при успехе — как бы это ни было записано в карточке: " + ", ".join(i for i in halves if not A_[i]["half"]))
c = N.clean({"atk": "", "save": "dex", "half": "1", "dmg": "8 к6", "dt": "огонь", "up": "1d6", "per": "2", "note": " три  луча ", "shape": "sphere", "ft": "20", "cond": "nope"})
ok(c["dmg"] == "8к6" and c["dt"] == "fire" and c["up"] == "1к6" and c["cond"] == "" and c["half"], "форма Мастера: кости «8 к6» и «1d6» понимаются, мусор — нет")
ok(c["step"] == 2 and c["note"] == "три луча" and N.shown(N.clean({"dmg": "10к6 + 40", "up": "восемь"}))["dmg"] == "10к6+40"
   and N.clean({"heal": "1к8 + модификатор"})["heal"] == "1к8+мод" and not N.clean({"up": "восемь", "per": "2"})["step"], "…и «10к6 + 40», «1к8 + мод», прибавка за два круга, пометка")

keep = sorted(i for i in A_ if N.save_keeps(i))
ok(keep == ["blinding-smite", "cloying-darkness", "deadly-sting", "feeblemind", "heat-metal", "ley-leech", "ley-whip", "mental-prison", "ray-of-sickness", "ringstrike",
            "staggering-smite", "stellar-bodies", "thunderous-smite", "wrathful-smite"]
   and all((A_[i]["save"] or i == "heat-metal") and A_[i]["dmg"] and not A_[i]["half"] for i in keep), f"урон и при успехе — где спасбросок только от эффекта: {keep}")
ok(not N.save_keeps("ray-of-sickness", dict(A_["ray-of-sickness"], half=True)), "Мастер указал половину — слушаемся его")
N.D.SPELLS_BY_ID.update({"own-901": {"own": True, "base": "ray-of-sickness"}, "own-902": {"own": True, "base": ""}, "own-903": {"own": True, "base": "ice-knife"}})
hit_ = {"atk": "ranged", "save": "con", "dmg": "2к6"}
ok(N.save_keeps("own-901", hit_) and N.save_keeps("own-902", hit_) and not N.save_keeps("own-902", dict(hit_, atk="")) and not N.save_keeps("own-903", hit_),
   "своё заклинание: копия — как основа, с нуля — если урон от броска атаки")
for i in ("own-901", "own-902", "own-903"):
    N.D.SPELLS_BY_ID.pop(i)

gm, pl = client("gm", admin=True, create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"level": 5, "spell_ids": ["fireball", "fire-bolt", "magic-missile", "ray-of-sickness"], "prepared_ids": ["fireball", "magic-missile", "ray-of-sickness"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))

html = gm.get("/spells/numbers").get_data(as_text=True)
ok("Огненный шар" in html and "✓ Проверено" in html and "Числа не проверены" in html, "страница Мастера: фильтр «Числа не проверены» и кнопка «✓ Проверено»")
ok(pl.get("/spells/numbers").status_code in (302, 403), "страница чисел — только Мастеру")
html = pl.get("/spell/fireball").get_data(as_text=True)
nums_ = html.split('id="nums"')[1].split("</section>")[0]
ok("8к6 огнём" in nums_ and "не проверено" in nums_ and "верьте тексту" in nums_ and "Числа ещё не заданы" not in html, "игрок видит и непроверенные числа, рядом — «не проверено»")
rec_ = pl.get("/ref/spells/fireball?frag=1").get_data(as_text=True)
ok("8к6 огнём" in rec_ and "не проверено" in rec_, "…и в справочнике")
ok("лучей: 3, каждый 2к6 огнём | ещё луч за круг выше" in pl.get("/spell/scorching-ray").get_data(as_text=True) and A_["contagion"].get("note", "") in pl.get("/spell/contagion").get_data(as_text=True)
   and A_["web"]["note"] in pl.get("/spell/web").get_data(as_text=True), "лучи — в строке чисел, пометка — отдельной строкой под ними")
ok("не проверено" in gm.get("/spell/fireball").get_data(as_text=True), "у Мастера на странице заклинания — «не проверено» и числа для сверки")
r = gm.post("/spell/fireball/numbers", data={"csrf_token": gm.t, "action": "check", "next": "/spells/numbers"})
ok(r.status_code == 302 and q("SELECT checked FROM spell_numbers WHERE spell_id='fireball'")[0]["checked"] == 1, "«✓ Проверено» сохраняет числа")
html = pl.get("/spell/fireball").get_data(as_text=True)
ok("не проверено" not in html.split('id="nums"')[1].split("</section>")[0], "проверенные числа — без пометки")
ok("не проверено" not in pl.get("/ref/spells/fireball?frag=1").get_data(as_text=True), "…и в справочнике")
ok("Спасбросок ЛОВ | Сл" in html and "8к6 огнём" in html and "Элара" in html, "игрок видит строку чисел с Сл из своего листа")
ok(">Огненный шар</a>" not in gm.get("/spells/numbers").get_data(as_text=True), "проверенное уходит из фильтра «не проверены»")
ok(">Огненный шар</a>" in gm.get("/spells/numbers?f=ok").get_data(as_text=True), "…и есть в «Проверены»")
gm.post("/spell/magic-missile/numbers", data={"csrf_token": gm.t, "action": "save", "dmg": "3к4", "dt": "силовое поле", "up": "1к4"})
mm = json.loads(q("SELECT data FROM spell_numbers WHERE spell_id='magic-missile'")[0]["data"])
ok(mm["dmg"] == "3к4" and mm["up"] == "1к4" and mm["dt"] == "force", "Мастер исправил числа «Волшебной стрелы» — сразу проверены")
gm.post("/spell/magic-missile/numbers", data={"csrf_token": gm.t, "action": "reset"})
ok(not q("SELECT 1 FROM spell_numbers WHERE spell_id='magic-missile'"), "«сбросить к тексту» — снова не проверено")

# форма «⚡ Действие»: числа приходят в форму у всех заклинаний, правка Мастера важнее
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
html = gm.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
spells = json.loads(html.split("SP = ", 1)[1].split(";\n", 1)[0])
by = {s["id"]: s for s in spells}
ok(by["fireball"]["nums"]["dmg"] == "8к6" and by["fire-bolt"]["nums"]["dmg"] == "1к10" and by["magic-missile"]["nums"]["darts"] == 3, "в форме: числа есть и без отметки Мастера")
ok(by["ray-of-sickness"]["keep"] and by["ray-of-sickness"]["nums"]["cond"] == "poisoned" and not by["fireball"]["keep"], "«Луч болезни»: урон и при успехе, спасбросок — от отравления")
ok("spell-nums-hint" in html and "applyNums" in open(os.path.join(os.path.dirname(A.__file__), "static", "action-form.js"), encoding="utf-8").read(), "форма подсказывает кости и заполняет вид урона")
print("ALL OK")
