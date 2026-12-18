"""Черты по уровням: бесплатная на 1 уровне (хоумрул), «вместо повышения характеристик», настройки кампании Мастера."""
from common import *
import seed
from turntables import dnd_data
import re

gm = client('gm', admin=True, create=False)
pl = client('pl', create=False)
tor = q("SELECT id FROM characters WHERE name='Торин'")[0]['id']

# --- подсчёт слотов -------------------------------------------------------
s = dnd_data.feat_slots({"level": 1, "class": "wizard", "race": "elf"})
ok(s["free"] == 1 and s["asi"] == [] and s["total"] == 1, f"1 уровень: одна бесплатная черта ({s})")
s = dnd_data.feat_slots({"level": 8, "class": "wizard", "race": "elf"})
ok(s["asi"] == [4, 8] and s["total"] == 3, f"волшебник 8: бесплатная и две вместо повышений ({s})")
s = dnd_data.feat_slots({"level": 6, "class": "fighter", "race": "human", "subrace": "variant"})
ok(s["free"] == 2 and s["asi"] == [4, 6] and s["total"] == 4, f"воин 6, вариант человека: 1 бесплатная + черта варианта + 4 и 6 ({s})")
s = dnd_data.feat_slots({"level": 10, "class": "rogue"})
ok(s["asi"] == [4, 8, 10], f"у плута повышение на 10 уровне ({s})")
s = dnd_data.feat_slots({"level": 20, "class": "wizard"}, off={1, 4, 8, 12, 16, 19})
ok(s["total"] == 0 and s["free"] == 0, "всё выключено — черт нет")
s = dnd_data.feat_slots({"level": 8, "class": "wizard"}, off={4})
ok(s["asi"] == [8] and s["free1"] == 1, "выключен один уровень — остальные работают")
ok(dnd_data.feats_off_set("6, 10; 99,x") == {6, 10}, "строка выключенных уровней читается, лишнее отбрасывается")
ok(dnd_data.feats_off_text(l for l in (19, 4, 6)) == "4,6,19", "строка собирается по порядку, в том числе из генератора")

# --- настройки кампании ---------------------------------------------------
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]['id']
camp = q("SELECT * FROM campaigns WHERE id=?", (cid,))[0]
page = gm.get(f'/campaign/{cid}/edit').get_data(as_text=True)
ok(page.count('name="feat_on"') == len(dnd_data.FEAT_LEVELS) and len(re.findall(r'name="feat_on" value="\d+" checked', page)) == len(dnd_data.FEAT_LEVELS), "в настройках кампании — переключатель на каждый уровень, по умолчанию все включены")
ok(q("SELECT feats_off FROM campaigns WHERE id=?", (cid,))[0]['feats_off'] == '', "по умолчанию ничего не выключено")
form = {"csrf_token": gm.t, "number": camp['number'], "name": camp['name'], "status": "current", "summary": "",
        "feat_on": ["1", "4", "8", "12", "16", "19", "14"]}      # выключены 6 и 10
r = gm.post(f'/campaign/{cid}/edit', data=form)
ok(r.status_code == 302, "настройки сохранились")
ok(q("SELECT feats_off FROM campaigns WHERE id=?", (cid,))[0]['feats_off'] == '6,10', "в базе выключены именно 6 и 10")
page = gm.get(f'/campaign/{cid}/edit').get_data(as_text=True)
import re
on = sorted(int(v) for v in re.findall(r'name="feat_on" value="(\d+)" checked', page))
ok(on == [1, 4, 8, 12, 14, 16, 19], f"после сохранения выключенные 6 и 10 остались выключенными ({on})")
form["feat_on"] = ["1", "4", "6", "8", "10", "12", "14", "16", "19"]
gm.post(f'/campaign/{cid}/edit', data=form)
ok(q("SELECT feats_off FROM campaigns WHERE id=?", (cid,))[0]['feats_off'] == '', "включили всё обратно")

# --- чек готовности: бесплатная черта -------------------------------------
def problems(ch_id):
    with A.app.test_request_context():
        A.g.user = None
        ch = A.load_characters('c.id = ?', (ch_id,))[0]
        return A.character_problems(ch)


texts = [p for p in problems(tor) if p['sec'] == 'feats']
ok(len(texts) == 1 and texts[0]['level'] == 'warn', f"у согласованного героя без черты — только предупреждение ({texts})")
x("UPDATE characters SET approval='draft' WHERE id=?", (tor,))
texts = [p for p in problems(tor) if p['sec'] == 'feats']
ok(len(texts) == 1 and texts[0]['level'] == 'error', f"у черновика без черты — ошибка, красное «нужно выбрать» ({texts})")
x("UPDATE characters SET data=json_set(data, '$.feats', json('[\"alert\"]')), updated_at=? WHERE id=?", (A.now() + 'a', tor))
ok(not [p for p in problems(tor) if p['sec'] == 'feats'], "выбрана бесплатная черта — проблемы нет")
x("UPDATE characters SET data=json_set(data, '$.feats', json('[\"alert\",\"lucky\",\"tough\"]')), updated_at=? WHERE id=?", (A.now() + 'b', tor))
texts = [p for p in problems(tor) if p['sec'] == 'feats']
ok(len(texts) == 1 and texts[0]['level'] == 'warn' and 'больше' in texts[0]['text'], f"черт больше положенного (3 лишних для воина 3 уровня) ({texts})")
# Мастер выключил бесплатную черту — недостающей больше нет, а лишняя считается лишней
x("UPDATE campaigns SET feats_off='1' WHERE id=?", (cid,))
x("UPDATE characters SET data=json_set(data, '$.feats', json('[]')), updated_at=? WHERE id=?", (A.now() + 'c', tor))
ok(not [p for p in problems(tor) if p['sec'] == 'feats'], "бесплатная черта выключена — пустой список черт в порядке")
x("UPDATE characters SET data=json_set(data, '$.feats', json('[\"alert\"]')), updated_at=? WHERE id=?", (A.now() + 'd', tor))
ok([p for p in problems(tor) if p['sec'] == 'feats'], "бесплатная черта выключена, а у героя 1 лишняя — предупреждение")

# --- повышение уровня: выключенный уровень не даёт взять черту ---------------
x("UPDATE campaigns SET feats_off='' WHERE id=?", (cid,))
x("UPDATE characters SET data=json_set(data, '$.level', 3, '$.subclass', 'champion', '$.fighting_style', 'defense'), updated_at=? WHERE id=?", (A.now() + 'e', tor))
x("UPDATE characters SET approval='approved' WHERE id=?", (tor,))
with A.app.test_request_context():
    A.g.user = None
    ch = A.load_characters('c.id = ?', (tor,))[0]
    plan = A.levelup_plan(ch)
ok(plan["new"] == 4 and plan["asi"] and plan["feat_ok"], "на 4 уровне воин выбирает: характеристики или черта")
x("UPDATE campaigns SET feats_off='4' WHERE id=?", (cid,))
with A.app.test_request_context():
    A.g.user = None
    ch = A.load_characters('c.id = ?', (tor,))[0]
    ok(not A.levelup_plan(ch)["feat_ok"], "Мастер выключил черты на 4 уровне — повышение уровня их не предлагает")

print("ALL OK")
