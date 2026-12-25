"""Ритуал сбора в «Подготовке сессии»: блок по умолчанию выключен; включённый готовит сбор для этой сессии — игроки
с аккаунтом галочками, новички с именами, знак, заставка, комната, подсказки, тихие планшеты; правка подготовленного
оставляет прежние свитки; на сайте одновременно один ритуал."""
import html
import re

from common import A, client, ok, q, x

gm = client("master", admin=True)
anna = client("Анна", password="anna-pass")
boris = client("Борис", password="boris-pass")
ANNA = q("SELECT id FROM users WHERE username='Анна'")[0]["id"]
BORIS = q("SELECT id FROM users WHERE username='Борис'")[0]["id"]
cid = q("SELECT id FROM campaigns")[0]["id"]
x("INSERT INTO sessions (campaign_id, number, title, updated_at, status) VALUES (?, 1, 'Начало', ?, 'finished')", (cid, A.now()))
x("INSERT OR IGNORE INTO campaign_members(campaign_id, user_id) VALUES (?, ?)", (cid, ANNA))

r = gm.post(f"/campaign/{cid}/prep", data={"csrf_token": gm.t, "ritual": "1"})
ok(r.status_code == 302 and "ritual=1" in r.location and r.location.endswith("#ritual"), "«С ритуалом» ведёт на подготовку с раскрытым блоком")
sid = int(re.search(r"/session/(\d+)/prep", r.location).group(1))
PREP = f"/campaign/{cid}/session/{sid}/prep"
page = gm.get(PREP).text
ok('id="ritual-on"' in page and "checked" not in re.search(r'id="ritual-on"[^>]*>', page).group(0), "блок «Ритуал сбора» по умолчанию выключен")
ok(f'name="player" value="{ANNA}" checked' in page and f'value="{BORIS}"' not in page,
   "в идущей кампании на выбор — её игроки, и они отмечены заранее")
ok(gm.get(PREP + "?ritual=1").text.count('id="ritual-on" checked') == 1, "с ritual=1 блок раскрыт")


def setup(action, **values):
    data = dict(action=action, csrf_token=gm.t, cid=cid, sid=sid, back=PREP + "#ritual", setup_form="1",
                intro="glass", room="masks", sign="vrata", hints="Первому\nВторому", quiet="1")
    data.update(values)
    return gm.post("/admin/ritual", data=data)


# --- подготовка: игрок галочкой и три новичка
r = setup("prepare", player=[str(ANNA)], names=["Ева", "Нина", "Ника"], gender1="f")
ok(r.status_code == 302 and r.location.endswith(PREP + "#ritual"), "после подготовки — обратно в «Подготовку сессии»")
run = q("SELECT * FROM ritual_run WHERE phase='draft'")[0]
ok(run["sid"] == sid and run["cid"] == cid and run["intro"] == "glass" and run["room"] == "masks", "сбор подготовлен для этой сессии с выбранными заставкой и комнатой")
ok(run["hints"] == "Первому\nВторому" and run["quiet"] == 1, "подсказки и тихие планшеты сохранены")
seats = q("SELECT * FROM ritual_seat WHERE rid=? ORDER BY id", (run["id"],))
ok([s["name"] for s in seats] == ["Анна", "Ева", "Нина", "Ника"] and seats[2]["gender"] == "f", "места: игрок и новички с их полом")
page = gm.get(PREP).text
ok("Сохранить ритуал" in page and "подготовлен" in page and 'id="ritual-on"' not in page, "подготовленный ритуал виден сразу, без переключателя")
nuids = dict(re.findall(r'name="nuid(\d)" value="(\d+)"', page))
ok(len(nuids) == 3, "у каждого новичка — его место")
ok("Пульт сбора" in page and "Свитки-приглашения" in page and 'target="_blank"' in page, "пульт и свитки открываются в новой вкладке")

# --- правка: новичок переименован, другой убран, третий добавлен, игрок снят
aliases = {s["uid"]: s["alias"] for s in seats}
removed = int(nuids["1"])
r = setup("setup", rid=run["id"], player=[], names=["Ирина", "", "Ника", "Вера", "Лина"], nuid0=nuids["0"], nuid1=nuids["1"], nuid2=nuids["2"])
ok(r.status_code == 302, "подготовленный ритуал сохранён")
seats = q("SELECT * FROM ritual_seat WHERE rid=? ORDER BY id", (run["id"],))
ok(sorted(s["name"] for s in seats) == ["Вера", "Ирина", "Лина", "Ника"], "места — как в форме")
ok(next(s for s in seats if s["name"] == "Ирина")["alias"] == aliases[int(nuids["0"])], "переименованный новичок сохранил свой свиток")
ok(not q("SELECT 1 FROM users WHERE id=?", (removed,)), "убранный новичок удалён вместе с аккаунтом")
ok(q("SELECT 1 FROM users WHERE id=?", (ANNA,)) and ANNA not in [s["uid"] for s in seats], "снятый игрок просто не за столом, аккаунт цел")

# --- ошибка: введённое остаётся в форме, причина — сверху
r = setup("setup", rid=run["id"], player=[], names=["Вера", "вера", "Лина", "Ника"])
ok(r.status_code == 302 and len(q("SELECT * FROM ritual_seat WHERE rid=?", (run["id"],))) == 4, "одинаковые имена не сохраняются")
page = html.unescape(gm.get(PREP).text)
ok("указано несколько раз" in page and 'value="вера"' in page, "причина видна, введённое осталось в форме")
r = setup("setup", rid=run["id"], player=[], names=["Вера", "Лина"])
ok("от 3 до 8 мест" in html.unescape(gm.get(PREP).text), "мест мало — сказано, сколько нужно")

# --- один ритуал на сайте: в другой кампании — объяснение и ссылка на пульт
other = x("INSERT INTO campaigns(name, number, created_at) VALUES ('Вторая', 2, '')")
r = gm.post(f"/campaign/{other}/prep", data={"csrf_token": gm.t})
page = html.unescape(gm.get(r.location).text)
ok("уже подготовлен ритуал кампании" in page and 'id="ritual-on"' not in page, "пока подготовлен другой ритуал, второй не готовится")
r = gm.post("/admin/ritual", data=dict(action="prepare", csrf_token=gm.t, cid=other, sid=0, back="/", names="А1\nБ2\nВ3\nГ4"))
ok(len(q("SELECT * FROM ritual_run WHERE phase!='done'")) == 1, "и в обход страницы тоже")

# --- «Убрать ритуал»: новички удалены, игроки как были
gm.post("/admin/ritual", data=dict(action="cancel", csrf_token=gm.t, rid=run["id"], back=PREP + "#ritual"))
ok(not q("SELECT 1 FROM ritual_run WHERE phase!='done'") and not q("SELECT 1 FROM users WHERE username IN ('Вера','Лина','Ника','Ирина')"),
   "ритуал убран, аккаунты новичков удалены")
ok('id="ritual-on"' in gm.get(PREP).text, "блок снова выключен")
ok(f"/campaign/{cid}/prep?ritual=1" in gm.get("/admin/ritual").text, "на странице «Ритуал сбора» — ссылки на подготовку сессий")

# --- новая кампания: на выбор любые игроки сайта, никто не отмечен заранее
r = gm.post(f"/campaign/{other}/prep", data={"csrf_token": gm.t})
page = gm.get(r.location).text
ok(f'name="player" value="{BORIS}"' in page and f'name="player" value="{ANNA}"' in page and 'name="player" value="%d" checked' % ANNA not in page,
   "в новой кампании — любые игроки сайта, без отметок")
print("ALL OK")
