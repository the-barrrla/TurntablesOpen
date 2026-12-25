"""«Ледяной кинжал»: удар — одной цели, взрыв — всем отмеченным по спасброску, попали или нет (turntables/spell_burst.py)."""
import json

from common import *
import seed  # noqa: F401

from turntables import metamagic as M, own_spell_rules as R, own_spells as OS, spell_burst as B, spell_numbers as N

D, ik = N.D, N.AUTO["ice-knife"]
ok(N.line(ik, 1, 15) == "Дальнобойная атака заклинанием | 1к10 колющего | взрыв 5 фт.: спасбросок ЛОВ, Сл 15, 2к6 холодом | +1к6 к взрыву за круг выше", "строка чисел: удар и взрыв отдельно")
ok(N.dice_at(ik, 1, 3)["dmg"] == "1к10" and B.dice("ice-knife", 3) == "4к6" and B.dice("ice-knife") == "2к6", "ячейка 3 круга усиливает взрыв, а не удар")
ok({i for i in N.AUTO if N.burst_of(i)} == {"ice-knife", "explosive-seed"}, "взрыв сверх удара — у «Ледяного кинжала» и homebrew «Взрывного семени»")
seed_ = N.AUTO["explosive-seed"]
ok(N.dice_at(seed_, 2, 3)["dmg"] == "5к4" and B.dice("explosive-seed", 3) == "4к4", "«Взрывное семя»: ячейка усиливает и удар, и взрыв")
ok("половина при успехе" in N.line(seed_, 2) and "половина" not in N.line(ik, 1), "взрыв семени: спасся — половина, у кинжала — ничего")
mm = M.fits(D.SPELLS_BY_ID["ice-knife"], ik)
ok({"careful", "heightened", "seeking", "transmuted"} <= set(mm) and "twinned" not in mm, "метамагия: спасбросок взрыва учтён, «Удвоенное» не подходит — взрыв задевает нескольких")

gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
elara, torin = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Элара", "Торин")]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
SP = ["ice-knife", "fireball"]
d.update({"class": "wizard", "level": 5, "spell_ids": SP, "prepared_ids": SP})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [elara, torin],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])})
rows = {r["name"]: r["id"] for r in q("SELECT * FROM combatants")}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{i}": str(20 - i) for i in rows.values()}, csrf_token=gm.t))
A1, B1, T = f"en:{rows['Гоблин 1']}", f"en:{rows['Гоблин 2']}", f"pc:{torin}"
hp = lambda k: q("SELECT hp FROM combatants WHERE id=?", (int(k[3:]),))[0]["hp"]      # noqa: E731
last = lambda: q("SELECT * FROM group_saves ORDER BY id DESC LIMIT 1")[0]      # noqa: E731
count = lambda: q("SELECT COUNT(*) n FROM group_saves")[0]["n"]      # noqa: E731
log = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC LIMIT 1")[0]["text"]      # noqa: E731


def cast(**kw):
    x("UPDATE combatants SET hp=40, hp_max=40 WHERE kind='enemy'")
    form = {"csrf_token": gm.t, "actor": f"pc:{elara}", "type": "spell", "src_sel": "src-spell=ice-knife", "desc": "Ледяной кинжал", "effect": "damage", "econ": "free",
            "dtype": "колющий", "gs_dc": "14", "target": A1, "slot": "", "boom": "1", "boom_t": [A1, B1], "boom_n": "9", "amount": "7"}
    form.update(kw)
    r = gm.post(f"/campaign/{cid}/action", data=form)
    ok(r.status_code in (200, 302), "действие записано")
    return json.loads(last()["data"])


gs = cast()
ok(hp(A1) == 33 and hp(B1) == 40, "удар — только своей цели и сразу")
ok([r["key"] for r in gs["rows"]] == [A1, B1] and gs["parts"] == [{"n": 9, "dt": "cold"}] and (gs["ab"], gs["dc"], gs["half"]) == ("dex", 14, False), "взрыв — обеим, спасбросок ЛОВ Сл 14, без половины")
ok("взрыв" in log() and "7 урона" in log().replace("—", "").replace("  ", " "), f"в логе и удар, и взрыв: {log()}")
gid = last()["id"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "ok", "row": A1})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": B1})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(hp(A1) == 33 and hp(B1) == 31, "спаслась — без урона, провалила — 9 холодом")

gs = cast(man="miss", effect="none", amount="")
ok(hp(A1) == hp(B1) == 40 and gs["parts"] == [{"n": 9, "dt": "cold"}] and "промах" in log(), f"промах: удара нет, взрыв есть: {log()}")
gs = cast(boom_n="", amount="5", slot="2", override="1")
ok(hp(A1) == 35 and not gs["parts"] and gs["need"] == [{"dice": "3к6", "dt": "cold"}], "кости взрыва не вписаны — их впишет Мастер, ячейка 2 круга — 3к6")
x("UPDATE campaigns SET combat_rules=? WHERE id=?", (json.dumps({"crit": "double"}), cid))
gs = cast(amount="5", boom_n="6", crit="1")
ok(hp(A1) == 30 and gs["parts"] == [{"n": 6, "dt": "cold"}], "крит удваивает удар, но не взрыв")
was = count()
cast(boom_t=[]); cast(boom=""); cast(src_sel="src-spell=fireball", desc="Огненный шар")
ok(count() == was, "никого не отметили, другое заклинание — взрыва нет")

# «Осторожное заклинание»: свой, задетый взрывом, спасается сам
d.update({"class": "sorcerer", "subclass": "", "level": 5})
d["choices"] = dict(d.get("choices") or {})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
with A.app.test_request_context():
    from werkzeug.datastructures import MultiDict
    seen = []
    real, A.group_save_create = A.group_save_create, lambda *a, **k: (seen.append((a, k)), (1, "ЛОВ"))[1]
    f = MultiDict([("boom", "1"), ("boom_t", A1), ("boom_t", T), ("boom_t", "en:99999"), ("boom_n", "9"), ("gs_dc", "14"), ("mm_dt", "fire")])
    meta = {"keys": ["careful", "transmuted"], "spare": [T], "dis": ""}
    out = A.spell_burst_ask(cid, f, {}, f"pc:{elara}", "Элара", "Ледяной кинжал", "ice-knife", 1, {A1: "Гоблин 1", T: "Торин"}, meta)
    A.spell_burst_ask(cid, f, {}, f"pc:{elara}", "Элара", "Взрывное семя", "explosive-seed", 2, {A1: "Гоблин 1"})
    A.group_save_create = real
a, k = seen[0]
ok(seen[1][0][6] is True and a[6] is False, "спасся — половина: только у взрыва семени")
ok(out == (1, "взрыв, ЛОВ") and a[10] == [A1, T], "незнакомых участников взрыв не задевает")
ok(a[7] == [{"n": 9, "dt": "fire"}] and k["tweak"][T]["ok"], "метамагия: взрыв огнём, свой проходит спасбросок сам")

html = gm.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
by = {s["id"]: s for s in json.loads(html.split("AWD.SP = ", 1)[1].split(";\n", 1)[0])}
ok(by["ice-knife"]["nums"]["burst"]["dmg"] == "2к6" and "burst" not in by["fireball"]["nums"] and 'id="aw-boom"' in html, "окно знает про удар и взрыв")
ok('id="aw-boom"' not in gm.get(f"/campaign/{cid}/action?actor={T}").get_data(as_text=True), "у кого «Ледяного кинжала» нет, нет и шага")

own = {"id": "own-901", "own": True, "base": "ice-knife", "name": "Огненный шип", "level": 1, "part2": {"dmg": "3к6", "dt": "fire"}, "rules": []}
D.SPELLS_BY_ID["own-901"] = own
ok(N.burst_of("own-901") == dict(ik["burst"], dmg="3к6", dt="fire") and B.dice("own-901", 2) == "4к6", "своё на основе «Ледяного кинжала»: взрыв — второй вид урона карточки")
h = R.hint(own, {"dmg": "1к10"})
ok("взрыв 3к6 огнём" in h["text"] and "part" not in h, "подсказка про взрыв, второй строки урона у удара нет")
ok(OS.full_line(own, {"dmg": "1к10", "dt": "pierce"}).startswith("1к10 колющего | взрыв 5 фт.: спасбросок ЛОВ, 3к6 огнём"), "и в списке своих — удар и взрыв")
own["part2"] = {}
ok(N.burst_of("own-901") is None, "убрали второй урон — взрыва нет")
D.SPELLS_BY_ID.pop("own-901")
print("ALL OK")
