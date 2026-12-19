"""Заметки статблоков: разделы и пункты вместо сплошного текста, вступление легендарных действий над их списком,
действия логова из заметок в бою, длинные заметки своего врага без обрезки, склеенные дыхания и слабости — отдельно."""
import json
import re

from common import *
import seed  # noqa: F401  (Мастер gm)

from turntables import bestiary as B

M = B.SRD_BY_ID

# ---------- данные: размеченные заметки, ничего сплошного не осталось
for m in M.values():
    n = m.get("notes") or ""
    if not n:
        continue
    ok(n.startswith("## "), f"{m['id']}: заметка начинается с заголовка раздела")
    ok(not re.search(r"^## (Действия логова|Местные эффекты)\n\1 |^## Логово\nЛогово Логов", n, re.M), f"{m['id']}: заголовок не повторяется в тексте")
    ok("простран стве" not in n and "фт.." not in n, f"{m['id']}: разорванные слова и «фт..» починены")

sb = B.statblock(M["adult-bronze-dragon"])
ok([s["title"] for s in sb["notes_secs"]] == ["Логово", "Действия логова", "Местные эффекты", "Опционально: Драконы и врождённое колдовство",
                                             "Опционально: Драконы и врождённое колдовство", "Персонализация дракона"],
   "бронзовый дракон: разделы заметок по порядку, «Легендарные действия» ушли к списку")
ok([s["fold"] for s in sb["notes_secs"]] == [False, False, False, True, True, True], "необязательные правила свёрнуты, логово — нет")
ok(sb["notes_secs"][3]["src"] == "Источник: «Monster Manual»", "источник — под заголовком")
ok(sb["leg_intro"] and "3 легендарных действия" in str(sb["leg_intro"][0][1]), "вступление легендарных действий — над их списком")
lair = B.lair_actions(M["adult-bronze-dragon"])
ok(len(lair) == 2 and lair[0].startswith("Дракон создаёт туман") and lair[1].startswith("Раскат грома"), "действия логова из заметок — по пунктам")
ok(B.lair_actions(M["goblin"]) == [], "у гоблина действий логова нет")

acts = [a["n"] for a in M["adult-bronze-dragon"]["actions"]]
ok(acts[acts.index("Электрическое дыхание") + 1] == "Отталкивающее дыхание", "второе дыхание — отдельным действием")
ok(all("дыхание." not in a["d"] for a in M["adult-gold-dragon"]["actions"]), "у золотого дыхания не склеены")
tr = [t["n"] for t in M["vampire-spawn"]["traits"]]
ok(tr[-4:] == ["Запрет", "Урон от текущей воды", "Кол в сердце", "Гиперчувствительность к солнечному свету"], "слабости отродья — по пунктам")

r = M["giant-rat-diseased"]
ok(not r["notes"] and r["actions"][0]["l"].endswith("она умирает.") and "Сл 10, иначе заболеет" in r["actions"][0]["l"],
   "заразная крыса: укус с болезнью из заметок встал на место обычного, заметка не повторяет статблок")
ok(not M["vampire-mist"]["notes"] and not B.statblock(M["vampire-mist"])["notes_secs"],
   "вампир в облике тумана: без вступления к легендарным действиям, которых у него нет")

# ---------- разбор заметок своего врага: экранирование и списки
secs = B.note_sections("## Тактика\n- прячется <script>\n- **бьёт** из засады\nпросто текст")
ok(secs[0]["title"] == "Тактика" and secs[0]["body"][0][0] == "ul" and "&lt;script&gt;" in str(secs[0]["body"][0][1][0]), "список и экранирование")
ok("<b>бьёт</b>" in str(secs[0]["body"][0][1][1]) and secs[0]["body"][1] == ("p", "просто текст"), "**жирное** и абзац")
ok(B.note_sections("Старая заметка\nвторая строка")[0]["title"] == "", "старые заметки без разметки — абзацами под «Заметки»")

# ---------- страница монстра
gm = client("gm", admin=True, create=False)
h = gm.get("/bestiary/m/srd:adult-bronze-dragon").get_data(as_text=True)
ok("текст SRD" not in h and "SRD" not in h.split('class="statblock"')[1], "надписи про SRD в статблоке нет")
ok(re.search(r'Легендарные действия</h3>\s*<div class="sb-notes sb-intro"><p>Дракон может совершить 3', h), "вступление — сразу под заголовком легендарных действий")
ok('<h3 class="sb-h">Действия логова</h3>' in h and "<li>Раскат грома" in h, "действия логова — пунктами")
ok(h.count('<details class="sb-opt">') == 3 and "Персонализация дракона" in h, "три необязательных раздела свёрнуты")
ok('<b class="sb-fn">Отталкивающее дыхание' in h, "отталкивающее дыхание в списке действий")
h = gm.get("/bestiary").get_data(as_text=True)
ok("System Reference Document" not in h and "существ из SRD" not in h and ">SRD <" not in h, "в списке бестиария SRD не упоминается")

# ---------- свой враг: длинные заметки не обрезаются, копия дракона сохраняет разделы
form = gm.get("/bestiary/new?from=srd:ancient-green-dragon").get_data(as_text=True)
notes = re.search(r'<textarea name="notes"[^>]*>([^<]*)</textarea>', form).group(1)
ok("maxlength" not in re.search(r'<textarea name="notes"[^>]*>', form).group(0), "у поля заметок нет предела")
notes = notes.replace("&#34;", '"').replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
ok(len(notes) > 9000, f"в копию попадают все заметки древнего зелёного дракона ({len(notes)} знаков)")
r = gm.post("/bestiary/new", data={"csrf_token": gm.t, "name": "Зелёный (свой)", "cr": "22", "hp": "385", "ac": "21", "notes": notes,
                                   "lair": "Обвал: камни с потолка"})
mid = int(r.headers["Location"].rsplit(":", 1)[1])
saved = json.loads(q("SELECT data FROM monsters WHERE id=?", (mid,))[0]["data"])
ok(saved["notes"] == notes.strip(), "заметки своего врага сохранены целиком, без обрезки на 3000")
mon = B.custom_from_row(q("SELECT * FROM monsters WHERE id=?", (mid,))[0])
la = B.lair_actions(mon)
ok(la[0] == "Обвал: камни с потолка" and len(la) == 4 and la[1].startswith("Цепкие корни"), "в бою: своё действие логова и три из заметок")
h = gm.get(f"/bestiary/m/my:{mid}").get_data(as_text=True)
ok(h.count('<h3 class="sb-h">Действия логова</h3>') == 2 and "Обвал" in h, "своё поле «Действия логова» тоже видно в статблоке")
print("ALL OK")
