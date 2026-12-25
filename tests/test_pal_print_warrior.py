"""Печать листа напарника-бойца (F-056): со 2 уровня у него есть счётчик «Второе дыхание», с 11 — «Упорство»;
страница печати открывается и показывает их кружками."""
import re

from common import *
import seed

from turntables import bestiary as B

gm, pl = seed.gm, client("pl", create=False)
cid, uid = seed.cid, seed.uid
nid = q("SELECT id FROM npcs WHERE name = 'Гоблин-проводник'")[0]["id"]
WOLF = next(m for m in B.SRD if m["name"] == "Волк")
text = lambda c, url: c.get(url).get_data(as_text=True)      # noqa: E731


def make(lv):
    ref = WOLF["id"] if str(WOLF["id"]).startswith("srd:") else "srd:" + str(WOLF["id"])
    r = gm.post("/pal/make", data={"csrf_token": gm.t, "npc": nid, "pick": "Волк", "pick_was": "Волк", "ref": ref, "cls": "warrior", "cls_was": "warrior",
                                   "role": "attacker", "lv": str(lv), "lead": uid["pl"], "save": "dex", "skills": ["acrobatics", "athletics"], "show": "1"}).get_json()
    ok(r["ok"], f"волк — боец {lv} уровня: {r.get('error', '')}")


def rows(html):
    """{название счётчика: число кружков} из блока «Умения класса»."""
    return {n: line.count("○") for n, line in re.findall(r'<b class="sb-fn">([^<.]+)\.</b> <span class="sb-line">([^<]*)<', html)}


make(1)
r = gm.get(f"/npc/{nid}/pal/print")
ok(r.status_code == 200 and "Второе дыхание" not in rows(r.get_data(as_text=True)), "боец 1 уровня: печать открывается, счётчиков ещё нет")
make(5)
for c, who in ((gm, "Мастер"), (pl, "ведущий игрок")):
    r = c.get(f"/npc/{nid}/pal/print")
    ok(r.status_code == 200, f"{who}: печать бойца 5 уровня открывается ({r.status_code})")
    got = rows(r.get_data(as_text=True))
    ok(got.get("Второе дыхание") == 1 and "Упорство" not in got, f"{who}: «Второе дыхание» — один кружок: {got}")
make(20)
got = rows(text(gm, f"/npc/{nid}/pal/print"))
ok(got.get("Второе дыхание") == 2 and got.get("Упорство") == 2, f"боец 20 уровня: по два кружка у обоих счётчиков: {got}")
ok(gm.get(f"/npc/{nid}/pal").status_code == 200 and gm.get(f"/npc/{nid}/pal/block").status_code == 200, "лист и статблок открываются по-прежнему")
print("ALL OK")
