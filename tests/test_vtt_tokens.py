"""Поле: фишки героя, НПС и существ — размер, скорость, чувства, нумерация, «номер при появлении», одна фишка на героя,
перемещение, замок, правка, удаление, отмена и повтор, история."""
from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
guide = q("SELECT id FROM npcs WHERE name='Гоблин-проводник'")[0]["id"]
mid = new_field(gm, cid, "Склеп", name="Склеп 10x7.png")         # клетка 70 px
other = new_field(gm, cid, "Двор", name="Двор 10x7.png")

# ---------- герой и НПС ----------
(tid,) = add(gm, mid, [["pc", torin]], x=180, y=180)
t = tokens(gm, mid)[tid]
ok((t["kind"], t["key"], t["name"], t["side"], t["size"]) == ("pc", f"pc:{torin}", "Торин", "ally", "medium"), "фишка героя: союзник, Средний, имя из листа")
ok(t["speed"] == {"walk": 25} and t["senses"] == {"darkvision": 60}, "скорость и тёмное зрение дварфа — из листа")
ok((t["x"], t["y"]) == (175, 175), "фишка встаёт в центр клетки")
ok(t["live"]["hp"] == t["live"]["max"] > 0 and t["links"]["sheet"].endswith(f"/character/{torin}"), "хиты — из трекера героя; есть ссылка на лист")
(nid,) = add(gm, mid, [["npc", guide]], x=320, y=180)
n = tokens(gm, mid)[nid]
ok((n["kind"], n["side"], n["name"], n["live"]["hp"]) == ("npc", "neutral", "Гоблин-проводник", 7), "фишка НПС: нейтральный, хиты из карточки")

(t2,) = add(gm, other, [["pc", torin]], x=100, y=100)
ok(not q("SELECT 1 FROM vtt_tokens WHERE id = ?", (tid,)) and q("SELECT map_id FROM vtt_tokens WHERE actor = ?", (f"pc:{torin}",)) == [{"map_id": other}],
   "у героя одна фишка на все поля: поставили на другое — с прежнего она ушла")
ok(q("SELECT label FROM vtt_ops WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,))[0]["label"].startswith("Торин: переведён"), "уход записан в историю прежнего поля")
(tid,) = add(gm, mid, [["pc", torin]], x=180, y=180)
(tid_again,) = add(gm, mid, [["pc", torin]], x=250, y=250)
ok(len(q("SELECT 1 FROM vtt_tokens WHERE actor = ?", (f"pc:{torin}",))) == 1, "повторная постановка героя на то же поле не плодит фишки")
tid = tid_again

# ---------- существа из бестиария ----------
gob = add(gm, mid, [["mon", "srd:goblin", 6]], x=420, y=280)
ts = tokens(gm, mid)
g1 = ts[gob[0]]
ok([ts[i]["label"] for i in gob] == ["1", "2", "3", "4", "5", "6"] and g1["name"] == "Гоблин 1", "«Гоблин × 6» — шесть пронумерованных фишек")
ok((g1["size"], g1["side"], g1["speed"], g1["senses"], g1["live"]["hp"]) == ("small", "enemy", {"walk": 30}, {"darkvision": 60}, 7),
   "гоблин: Маленький, враг, 30 фт., тёмное зрение 60 фт., 7 хитов")
ok(len({(ts[i]["x"], ts[i]["y"]) for i in gob}) == 6 and all((ts[i]["x"] - 35) % 70 == 0 and (ts[i]["y"] - 35) % 70 == 0 for i in gob),
   "фишки встают строем, каждая в центре своей клетки")
(ab,) = add(gm, mid, [["mon", "srd:aboleth"]], x=300, y=400)
a_ = tokens(gm, mid)[ab]
ok((a_["size"], a_["cells"], a_["speed"]) == ("large", 2, {"walk": 10, "swim": 40}) and a_["x"] % 70 == 0 and a_["y"] % 70 == 0 and a_["label"] == "",
   "аболет: Большой (2 × 2), 10 фт. и плавая 40 фт.; встаёт на пересечение линий; одиночке номер не нужен")
(ab2,) = add(gm, mid, [["mon", "srd:aboleth"]], x=500, y=400)
ts = tokens(gm, mid)
ok((ts[ab]["label"], ts[ab2]["label"]) == ("1", "2"), "появился второй такой же — первый получает номер 1, второй — 2")
(g7,) = add(gm, mid, [["mon", "srd:goblin"]], x=100, y=420)
ok(tokens(gm, mid)[g7]["label"] == "7", "новый гоблин продолжает нумерацию")
ok(J(gm, f"/map/{mid}/token", action="add", items=json.dumps([["mon", "srd:nope"]]), x="10", y="10")["ok"] is False, "неизвестное существо не ставится")

# ---------- номер при появлении ----------
amb = add(gm, mid, [["mon", "srd:orc", 3]], x=600, y=100, hidden="1")
ts = tokens(gm, mid)
ok(all(ts[i]["hidden"] and ts[i]["label"] == "" and ts[i]["wait"] for i in amb), "скрытые враги (засада) стоят без номеров")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([amb[2]]), hidden="0")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([amb[0]]), hidden="0")
ts = tokens(gm, mid)
ok((ts[amb[2]]["label"], ts[amb[0]]["label"], ts[amb[1]]["label"]) == ("1", "2", ""), "номер получает тот, кто первым показался игрокам")
keep = add(gm, mid, [["mon", "srd:wolf", 2]], x=600, y=420, hidden="1", wait="0")
ok([tokens(gm, mid)[i]["label"] for i in keep] == ["1", "2"], "без «номера при появлении» скрытые нумеруются сразу")

# ---------- перемещение, замок, правка ----------
rev = q("SELECT rev FROM campaign_maps WHERE id = ?", (mid,))[0]["rev"]
j = J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([tid, gob[0]]), to=json.dumps({tid: [385, 105], gob[0]: [455, 105]}), since=str(rev))
ts = {t["id"]: t for t in j["data"]["tokens"]}
ok(j["rev"] > rev and set(ts) == {tid, gob[0]} and (ts[tid]["x"], ts[tid]["y"]) == (385, 105), "несколько фишек двигаются одной операцией; в ответе — только они")
J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([tid]), to=json.dumps({tid: [99999, -99999]}))
t = tokens(gm, mid)[tid]
ok(t["x"] == 700 + 700 and t["y"] == -700, "фишку нельзя унести дальше закулисья (10 клеток за краем)")
J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([tid]), to=json.dumps({tid: [385, 105]}))
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob[1]]), locked="1")
r = P(gm, f"/map/{mid}/token", action="move", ids=json.dumps([gob[1]]), to=json.dumps({gob[1]: [35, 35]}))
ok(r.status_code == 409 and r.get_json()["code"] == "locked", "запертую фишку случайно не сдвинуть")
ok(J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([gob[1]]), to=json.dumps({gob[1]: [35, 35]}), force="1")["ok"], "Мастер может сдвинуть и запертую — явно")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob[2], gob[3]]), side="neutral")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob[2]]), size="large", note="у главаря ключ", name="Вожак", label="")
t = tokens(gm, mid)[gob[2]]
ok((t["side"], t["size"], t["cells"], t["note"], t["name"]) == ("neutral", "large", 2, "у главаря ключ", "Вожак") and tokens(gm, mid)[gob[3]]["side"] == "neutral",
   "сторона, размер, имя и заметка Мастера меняются; сторона — сразу у нескольких")
ok(t["x"] % 70 == 0 and t["y"] % 70 == 0, "Большая фишка после смены размера встаёт на пересечение")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob[4]]), hp="-3")
ok(tokens(gm, mid)[gob[4]]["live"]["hp"] == 4, "«-3» в поле хитов — урон")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob[4]]), hp="+100")
ok(tokens(gm, mid)[gob[4]]["live"]["hp"] == 7, "«+100» — лечение не выше максимума")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob[4]]), hp="0")
ok({k: v for k, v in tokens(gm, mid)[gob[4]]["live"].items() if k != "fx"} == {"dead": True, "hp": 0, "max": 7}, "0 хитов — фишка становится телом")
ok(P(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([gob[4]]), hp="abc").status_code == 400, "непонятная запись хитов отклоняется")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([tid]), name="Не Торин")
ok(tokens(gm, mid)[tid]["name"] == "Торин", "имя героя на фишке — всегда из листа")

# ---------- удаление, отмена, повтор, история ----------
j = J(gm, f"/map/{mid}/token", action="del", ids=json.dumps([gob[5], g7]))
ok(gob[5] not in tokens(gm, mid) and j["data"]["undo"], "фишки удаляются")
j = J(gm, f"/map/{mid}/undo")
ts = tokens(gm, mid)
ok(j["ok"] and gob[5] in ts and g7 in ts and ts[gob[5]]["label"] == "6" and j["data"]["redo"], "отмена возвращает удалённые фишки с теми же номерами")
J(gm, f"/map/{mid}/redo")
ok(gob[5] not in tokens(gm, mid), "повтор снова удаляет")
J(gm, f"/map/{mid}/undo")
J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([g7]), to=json.dumps({g7: [35, 455]}))
r = P(gm, f"/map/{mid}/redo")
ok(r.status_code == 409 and tokens(gm, mid)[g7]["x"] == 35, "после нового действия повторять нечего")
J(gm, f"/map/{mid}/undo")
ok(tokens(gm, mid)[g7]["x"] == 105, "отмена перемещения возвращает фишку на место")
hist = gm.get(f"/map/{mid}/history").get_json()["ops"]
ok(len(hist) <= 50 and hist[0]["undone"] and "перемещение" in hist[0]["label"] and any("Поставлено: Гоблин ×6" in h["label"] for h in hist),
   "история поля: последние действия с понятными подписями")
target = next(h["id"] for h in hist if "хиты 7 → 0" in h["label"])
j = J(gm, f"/map/{mid}/undo", to=str(target))
ok(j["count"] >= 2 and tokens(gm, mid)[gob[4]]["live"]["hp"] == 7, "«Вернуть к этому» отменяет все действия до выбранного")
hp_before = tokens(gm, mid)[tid]["live"]["hp"]
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "damage", "n": "5"})
J(gm, f"/map/{mid}/undo")
ok(tokens(gm, mid)[tid]["live"]["hp"] == hp_before - 5, "отмена поля не трогает хиты героя")

# ---------- права ----------
P(gm, f"/map/{mid}/edit", action="publish", on="1")
for url, data in ((f"/map/{mid}/token", {"action": "move", "ids": json.dumps([tid]), "to": json.dumps({tid: [35, 35]})}),
                  (f"/map/{mid}/token", {"action": "add", "items": json.dumps([["mon", "srd:goblin"]]), "x": "10", "y": "10"}),
                  (f"/map/{mid}/undo", {}), (f"/map/{mid}/redo", {}), (f"/map/{mid}/tv", {"action": "show"}),
                  (f"/map/{mid}/combat", {"action": "start"}), (f"/map/{mid}/edit", {"action": "delete"})):
    ok(P(pl, url, **data).status_code == 403, f"игроку нельзя: {url} {data.get('action', '')}")
ok(pl.get(f"/map/{mid}/history").status_code == 403 and pl.get(f"/map/{mid}/palette").status_code == 403, "история и список для постановки — только Мастеру")
pal = gm.get(f"/map/{mid}/palette").get_json()
ok([h["name"] for h in pal["heroes"]] == ["Торин", "Элара"] and pal["heroes"][0]["here"] and not pal["heroes"][1]["here"],
   "в списке «Отряд» видно, кто уже на поле")
ok(len(pal["monsters"]) >= 300 and any(mm["ref"] == "srd:goblin" for mm in pal["monsters"]) and len(pal["npcs"]) == 2, "бестиарий и НПС — в списке для постановки")
print("ALL OK")
