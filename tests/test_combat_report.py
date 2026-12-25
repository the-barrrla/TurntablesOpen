"""Итоги боя: удары и лечение пишутся из «⚡ Действие», после конца боя — разбор по раундам и ходам; игрокам хиты врагов — по настройке."""
import json
import re
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
enemies = json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": enemies})
rows = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants")}
g1 = rows["Гоблин 1"]


def act(actor, target, effect, amount, **extra):
    d = {"csrf_token": gm.t, "actor": actor, "type": "attack", "desc": "Удар", "effect": effect, "econ": "action", "target": target, "amount": str(amount)}
    d.update(extra)
    return gm.post(f"/campaign/{cid}/action", data=d)


# раунд 1: Элара бьёт гоблина, гоблин — Торина, Торин лечится
ok(act(f"pc:{elara}", f"en:{g1}", "damage", 4).status_code == 302, "удар записан")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
act(f"pc:{torin}", f"pc:{torin}", "heal", 1)
for _ in range(3):
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
# раунд 2: добиваем гоблина критом
hp = q("SELECT hp FROM combatants WHERE id = ?", (g1,))[0]["hp"]
act(f"pc:{elara}", f"en:{g1}", "damage", hp, crit="1")
evs = q("SELECT * FROM combat_events ORDER BY id")
ok(len(evs) >= 3 and evs[0]["effect"] == "damage" and evs[0]["amount"] == 4 and evs[0]["target_side"] == "enemy", "события: урон по врагу записан")
ok(any(e["effect"] == "heal" for e in evs) and any(e["crit"] for e in evs) and any(e["defeated"] for e in evs), "лечение, крит и «повержен» отмечены")
ok(any(e["round"] == 2 for e in evs), "раунды различаются")
ok(not q("SELECT 1 FROM combat_reports"), "пока бой идёт, итогов нет")

gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
rep = q("SELECT * FROM combat_reports")
ok(len(rep) == 1 and rep[0]["rounds"] >= 2 and len(json.loads(rep[0]["parts"])) == 4, "бой завершён: итог с четырьмя участниками")
rid = rep[0]["id"]

# Мастер видит всё
h = gm.get(f"/combat-report/{rid}").get_data(as_text=True)
ok("Итоги боя" in h and 'data-panel="1"' in h and 'data-panel="2"' in h, "страница: разбор по раундам")
ok(">4</span>" in h and "Элара" in h and "Гоблин 1" in h, "у Мастера — точные числа и имена")
ok("крит" in h and "повержен" in h, "метки крита и добивания")
ok("Итоги боёв" in gm.get("/").get_data(as_text=True), "плитка у Мастера")
ok(f"/combat-report/{rid}" in gm.get(f"/campaign/{cid}/combats").get_data(as_text=True), "список боёв")

# игроку: хиты врагов скрыты по умолчанию — чисел урона по врагам нет
x("UPDATE campaigns SET enemy_hp_vis = 'hidden' WHERE id = ?", (cid,))
h = pl.get(f"/combat-report/{rid}").get_data(as_text=True)
ok("Хиты врагов скрыты" in h and '<span class="cr-n">4</span>' not in h, "скрытые хиты: чисел урона по врагам нет")
ok("попадание" in h, "вместо числа — «попадание»")
ok('class="cr-line party"' in h, "график виден и игроку")
# «никак» — значит и без шкалы: свой урон игрок знает, процент «после удара» выдал бы хиты врага (LK-12)
ok('class="cr-hp enemy"' in gm.get(f"/combat-report/{rid}").get_data(as_text=True) and 'class="cr-hp enemy"' not in h and "Хиты после: 0%" not in h,
   "при «никак» у ударов по врагам нет ни числа, ни процента хитов после удара")
ok('class="cr-hp party"' in h, "хиты своих после удара и лечения игрок видит как раньше")
x("UPDATE campaigns SET enemy_hp_vis = 'bar' WHERE id = ?", (cid,))
h = pl.get(f"/combat-report/{rid}").get_data(as_text=True)
ok('class="cr-hp enemy"' in h and '<span class="cr-n">4</span>' not in h, "при «шкале» — шкала хитов врага есть, чисел урона нет")
x("UPDATE campaigns SET enemy_hp_vis = 'numbers' WHERE id = ?", (cid,))
h = pl.get(f"/combat-report/{rid}").get_data(as_text=True)
ok('<span class="cr-n">4</span>' in h and "Хиты врагов скрыты" not in h, "если Мастер показывает хиты — числа видны")

# уведомление участникам и после «отмены» бой не показывается как завершённый
ok(q("SELECT 1 FROM toasts WHERE url = ?", (f"/combat-report/{rid}",)), "участникам пришло уведомление об итогах")

# отменённое действие в итоги не идёт; отменённое и возвращённое («Повторить») — идёт
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
g2 = q("SELECT id FROM combatants WHERE kind = 'enemy'")[0]["id"]
act(f"pc:{elara}", f"en:{g2}", "damage", 2, desc="Кинжал")
act(f"pc:{torin}", f"en:{g2}", "damage", 3, desc="Боевой топор")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
act(f"pc:{elara}", f"pc:{torin}", "heal", 1, desc="Лечащее слово")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/redo", data={"csrf_token": gm.t})
ev = {e["label"]: e for e in q("SELECT e.label, l.undone FROM combat_events e JOIN log_entries l ON l.id = e.log_id WHERE e.combat_id ="
                                " (SELECT MAX(combat_id) FROM combat_events)")}
ok(ev["Боевой топор"]["undone"] == 1 and ev["Кинжал"]["undone"] == 0 and ev["Лечащее слово"]["undone"] == 0,
   "событие боя связано со своей записью в логе")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
rid2 = q("SELECT id FROM combat_reports ORDER BY id DESC LIMIT 1")[0]["id"]
h = re.sub(r'<div class="flash[^>]*>.*?</div>', "", gm.get(f"/combat-report/{rid2}").get_data(as_text=True))   # без всплывших «Отменено: …»
ok("Кинжал" in h and "Боевой топор" not in h and "Лечащее слово" in h, "итоги: отменённое действие не показано, повторённое — показано")
lst = gm.get(f"/campaign/{cid}/combats").get_data(as_text=True)
ok(re.search(r'/combat-report/%d".*?записанных действий: 2<' % rid2, lst, re.S), "список боёв: отменённое действие не в счёт (2 из 3)")
print("ALL OK")
