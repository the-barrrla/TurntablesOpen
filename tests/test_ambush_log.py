"""Засада в логе: пока фишка врага спрятана на поле, игрокам и телевизору его не называют (LK-05). Действие спрятанного
и удар по нему идут в общий лог, в уведомление владельцу героя, в спасброски по области и в итоги боя как «Кто-то»;
вопроса «Контрзаклинание?» о заклинании спрятанного нет вовсе — по книге прервать можно только того, кого видишь.
Мастеру отдельной строкой сказано, кто это был. Показал Мастер фишку — имя возвращается."""
import re
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
WZ = {"race": "elf", "subrace": "high", "class": "wizard", "subclass": "", "background": "sage", "level": 5,
      "abilities_base": {"str": 8, "dex": 14, "con": 13, "int": 17, "wis": 12, "cha": 10}, "skills": ["arcana", "history"],
      "spell_ids": ["fire-bolt", "mage-hand", "shield", "magic-missile", "fireball", "counterspell"],
      "prepared_ids": ["shield", "magic-missile", "fireball", "counterspell"]}
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(WZ, ensure_ascii=False), elara))          # у Элары есть «Контрзаклинание», у Торина нет
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
if not q("SELECT players_act FROM campaigns WHERE id = ?", (cid,))[0]["players_act"]:
    gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
mid = new_field(gm, cid, "Склеп", name="Склеп 10x7.png", publish=True)
h1, h2 = add(gm, mid, [["pc", torin], ["pc", elara]], x=140, y=175)
g1, g2 = add(gm, mid, [["mon", "srd:goblin", 2]], x=420, y=280)
(o1,) = add(gm, mid, [["mon", "srd:ogre", 1]], x=490, y=350)
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([g2, o1]), hidden="1")        # засада: Гоблин 2 и Огр спрятаны
ok(J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, g1, g2, o1]))["ok"], "бой начат с поля: двое героев, гоблин на виду, гоблин и огр в засаде")
rows = {r["name"]: r for r in q("SELECT * FROM combatants ORDER BY position")}
E = lambda n: f"en:{rows[n]['id']}"      # noqa: E731
NAMES = ("Гоблин 2", "Огр")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{rows[n]['id']}": str(v) for n, v in
                                                         {"Торин": 18, "Элара": 15, "Гоблин 1": 12, "Гоблин 2": 9, "Огр": 5}.items()}, csrf_token=gm.t))
tv = tv_client(gm)
P(gm, "/tv/remote", action="page", page="party", arg="")
x("UPDATE campaigns SET log_public = 1 WHERE id = ?", (cid,))          # Мастер открыл лог игрокам
page = lambda c, url: c.get(url).get_data(as_text=True)      # noqa: E731
named = lambda text: [n for n in NAMES if n in text]      # noqa: E731


def act(c, actor, **data):
    r = c.post(f"/campaign/{cid}/action", data=dict({"csrf_token": c.t, "actor": actor, "econ": "action", "effect": "none"}, **data))
    ok(r.status_code in (200, 302), f"действие записано: {r.status_code}")
    return r


def lines(only=0, like="%"):
    return [e["text"] for e in q("SELECT text FROM log_entries WHERE campaign_id = ? AND gm_only = ? AND undone = 0 AND text LIKE ? ORDER BY id", (cid, only, like))]


def seen_by_players():
    """Всё, что видят игроки и телевизор: (место, текст)."""
    yield "общие строки лога", " | ".join(lines(0))
    yield "«Отряд» игрока", page(pl2, f"/campaign/{cid}/party")
    yield "открытый лог", page(pl2, f"/campaign/{cid}/log/public")
    yield "таблица боя игрока", page(pl2, f"/campaign/{cid}/combat")
    yield "окно «Действие» Элары", page(pl2, f"/campaign/{cid}/action?actor=pc:{elara}")
    yield "окно «Действие» Торина", page(pl, f"/campaign/{cid}/action?actor=pc:{torin}")
    yield "лист Элары", page(pl2, f"/character/{elara}")
    yield "лист Торина", page(pl, f"/character/{torin}")
    yield "приложение игрока: бой", text_of(pl2.get(f"/api/player/campaigns/{cid}/combat"))
    yield "телевизор: кадр", tv.get("/tv/frame").get_json()["html"]
    yield "телевизор: состояние", text_of(tv.get("/tv/state"))
    yield "вопросы о реакции героям", " | ".join(r["data"] for r in q("SELECT data FROM reaction_asks WHERE campaign_id = ? AND target LIKE 'pc:%'", (cid,)))
    yield "итоги боя: чей ход, кто и по кому", " | ".join(f"{r['turn_name']}: {r['actor']} → {r['target']}" for r in q("SELECT turn_name, actor, target FROM combat_events WHERE campaign_id = ?", (cid,)))
    yield "«Как в прошлый раз» у героев", " | ".join(r["label"] for r in q("SELECT label FROM last_actions WHERE campaign_id = ? AND actor LIKE 'pc:%'", (cid,)))
    yield "заклинания раунда", " | ".join(json.loads(r["data"])["who"] for r in q("SELECT data FROM spell_casts WHERE campaign_id = ?", (cid,)))


def clean(what):
    found = [(place, n) for place, text in seen_by_players() for n in named(text)]
    ok(not found, f"{what}: спрятанных игрокам и телевизору никто не назвал: {found}")


def live(c):
    r = c.get("/live", headers=FETCH)
    return r.get_json(), text_of(r)


clean("до первого удара")

# ---------- спрятанный бьёт героя; герой бьёт наугад по спрятанному ----------
act(gm, E("Гоблин 2"), type="other", desc="Удар из засады", effect="damage", target=[f"pc:{elara}"], amount="5",
    cond="frightened", cond_dur="end")
ok(lines(0, "%Удар из засады%") and lines(0, "%Удар из засады%")[-1].startswith("Кто-то: Удар из засады"), f"действие спрятанного в общем логе подписано «Кто-то»: {lines(0, '%Удар из засады%')}")
ok(any("Гоблин 2" in t and "Кто-то" in t for t in lines(1)), f"Мастеру отдельной строкой сказано, кто это: {lines(1)[-3:]}")
j, text = live(pl2)
ok("Удар из засады" in text and "Кто-то" in text and not named(text), f"владельцу героя пришло уведомление без имени: {[t.get('text') for t in j.get('toasts') or []]}")
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (elara,))[0]["data"])
ok(any("Кто-то" in json.dumps(c, ensure_ascii=False) for c in st.get("conditions") or []) and not named(json.dumps(st, ensure_ascii=False)),
   f"срок состояния на листе героя — «до конца след. хода: Кто-то»: {st.get('conditions')}")
act(gm, f"pc:{torin}", type="other", desc="Наугад в темноту", effect="damage", target=[E("Огр")], amount="7")
last = lines(0, "%Наугад в темноту%")[-1]
ok(last.startswith("Торин: Наугад в темноту") and "→ Кто-то — 7 урона" in last, f"удар по спрятанному: цель в общем логе — «Кто-то»: {last}")
ok(any("Огр" in t for t in lines(1)), "а Мастер знает, по кому попали")
ok(q("SELECT hp FROM combatants WHERE id = ?", (rows["Огр"]["id"],))[0]["hp"] == rows["Огр"]["hp"] - 7, "сам удар записан как раньше")
clean("после ударов из засады и по засаде")

# ---------- спрятанный колдует: вопроса «Контрзаклинание?» нет ----------
asks = lambda: [(r["target"], json.loads(r["data"])["text"]) for r in q("SELECT target, data FROM reaction_asks WHERE campaign_id = ? AND status = 'wait'", (cid,))]      # noqa: E731
act(gm, E("Огр"), type="spell", desc="Тёмный шёпот")
ok(not asks(), f"спрятанный колдует — героям вопроса о реакции нет: {asks()}")
ok(lines(0, "%Тёмный шёпот%")[-1].startswith("Кто-то: Тёмный шёпот"), "строка о заклинании спрятанного — тоже «Кто-то»")
cast = lambda c, hero: json.loads(re.search(r"cast: (\{.*?\}|null), last:", page(c, f"/campaign/{cid}/action?actor=pc:{hero}")).group(1))      # noqa: E731
ok(cast(pl2, elara) is None and cast(pl, torin) is None, f"в окне «Действие» заклинание спрятанного игрокам не предлагается: {cast(pl2, elara)}")
act(gm, E("Огр"), type="spell", desc="Кара предателю", econ="bonus", effect="damage", target=[E("Гоблин 2")], amount="2", cond="frightened")
ok(cast(pl2, elara) is None and cast(pl, torin) is None, "и когда спрятанный бьёт заклинанием спрятанного — тоже")
clean("после заклинаний спрятанного")

# ---------- видимый враг колдует: вопрос есть, окно знает заклинание; цель в засаде не названа ----------
act(gm, E("Гоблин 1"), type="spell", desc="Гнилое исцеление", effect="heal", target=[E("Огр")], amount="4")
ok([a for a in asks() if a[0] == f"pc:{elara}" and "Гоблин 1" in a[1] and "Контрзаклинание" in a[1]], f"видимый враг колдует — Эларе вопрос «Контрзаклинание?»: {asks()}")
c = cast(pl2, elara)
ok(c and c["who"] == "Гоблин 1" and c["name"] == "Гнилое исцеление" and "Кто-то" in c["did"] and not named(json.dumps(c, ensure_ascii=False)),
   f"окно «Действие» Элары знает это заклинание, цель в засаде — «Кто-то»: {c}")
ok(cast(pl, torin) is None, "Торину, у которого «Контрзаклинания» нет, чужое заклинание в окно не кладётся")
clean("после заклинания видимого врага по спрятанному")

# ---------- спасброски по области: спрятанная цель ----------
act(gm, E("Гоблин 1"), type="other", desc="Горшок с огнём", effect="damage", target=[f"pc:{torin}", E("Огр")], amount="6",
    gs_on="1", gs_ab="dex", gs_dc="13", gs_half="1")
gs = q("SELECT id, data FROM group_saves WHERE campaign_id = ? AND status = 'open' ORDER BY id DESC LIMIT 1", (cid,))[0]
ok({r["name"] for r in json.loads(gs["data"])["rows"]} == {"Торин", "Огр"}, "в окне спасбросков у Мастера цели названы как есть")
ok(re.search(r"спасбросок ЛОВ Сл 13: Торин, Кто-то$", lines(0, "%Горшок с огнём%")[-1]), f"в общей строке спрятанная цель — «Кто-то»: {lines(0, '%Горшок с огнём%')[-1]}")
P(gm, f"/gsave/{gs['id']}/gm", action="all_fail")
P(gm, f"/gsave/{gs['id']}/gm", action="fail", row=f"pc:{torin}")
P(gm, f"/gsave/{gs['id']}/gm", action="apply")
done = lines(0, "Горшок с огнём — спасбросок%")[-1]
ok("Торин" in done and "Кто-то" in done and not named(done), f"итог спасбросков в общем логе: {done}")
clean("после спасбросков по области")

# ---------- реакция и конец хода спрятанного ----------
P(gm, f"/campaign/{cid}/combat/econ", cb=str(rows["Огр"]["id"]), slot="reaction")
ok(not lines(0, "%тратит реакцию%") and any("Огр тратит реакцию" in t for t in lines(1)), f"«тратит реакцию» о спрятанном — строка только Мастеру: {lines(0, '%тратит реакцию%')}")
P(gm, f"/campaign/{cid}/combat/econ", cb=str(rows["Гоблин 1"]["id"]), slot="reaction")
ok(lines(0, "%тратит реакцию%") == ["Гоблин 1 тратит реакцию"], "о том, кого видно, — общая, как и была")
for _ in range(6):          # полный круг ходов: спрятанные ходят тоже
    cur = q("SELECT turn FROM combats WHERE campaign_id = ?", (cid,))[0]["turn"]
    order = [r["id"] for r in q("SELECT id FROM combatants ORDER BY initiative DESC")]
    P(gm, f"/campaign/{cid}/turn/end", cb=str(order[min(cur, len(order) - 1)]))
ok(any("Ход: Кто-то" in t or "Кто-то заканчивает ход" in t for t in lines(0)), f"ходы спрятанных в общем логе — «Кто-то»: {lines(0, '%Ход:%')[-4:]}")
clean("после реакции и круга ходов")

# ---------- атака с броском: окно «попадает по вам» ----------
x("UPDATE reaction_asks SET status = 'skipped' WHERE campaign_id = ?", (cid,))
roll = gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": E("Гоблин 2"), "target": f"pc:{elara}", "src": "src-monster=1", "d1": "19", "d2": "18"}).get_json()
ok(roll["ok"] and roll["hit"], "Мастер бросил атаку спрятанного гоблина по Эларе: попал")
ok([a for a in asks() if a[0] == f"pc:{elara}" and a[1].startswith("Кто-то попадает по вам")], f"Эларе окно «Использовать реакцию?» — без имени: {asks()}")
act(gm, E("Гоблин 2"), type="attack", desc="Выстрел из темноты", effect="damage", target=[f"pc:{elara}"], amount="4", roll=str(roll["id"]))
ok(lines(0, "%Выстрел из темноты%")[-1].startswith("Кто-то: Выстрел из темноты"), f"и запись о попадании — «Кто-то»: {lines(0, '%Выстрел из темноты%')[-1]}")
clean("после атаки спрятанного с броском")

# ---------- спрятанный повержен ----------
act(gm, f"pc:{torin}", type="other", desc="Добивающий наугад", effect="damage", target=[E("Гоблин 2")], amount="40")
ok(q("SELECT hp FROM combatants WHERE id = ?", (rows["Гоблин 2"]["id"],))[0]["hp"] == 0, "спрятанный гоблин повержен")
clean("после гибели спрятанного")

# ---------- Мастер показал фишку: имя возвращается ----------
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([o1]), hidden="0")
act(gm, E("Огр"), type="other", desc="Удар дубиной", effect="damage", target=[f"pc:{torin}"], amount="3")
ok(lines(0, "%Удар дубиной%")[-1].startswith("Огр: Удар дубиной"), f"фишку показали — действие подписано именем: {lines(0, '%Удар дубиной%')[-1]}")
act(gm, E("Огр"), type="spell", desc="Рык великана")
ok([a for a in asks() if a[0] == f"pc:{elara}" and "Огр накладывает" in a[1]], "и вопрос «Контрзаклинание?» о его заклинании приходит")
old = [t for t in lines(0) if "Удар из засады" in t or "Наугад в темноту" in t]
ok(old and all("Кто-то" in t and not named(t) for t in old), "прежние строки остались какими были — «Кто-то»")

# ---------- отряд не прячется: герой со спрятанной фишкой остаётся собой ----------
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([h1]), hidden="1")
act(gm, f"pc:{torin}", type="other", desc="Шаг из тени", effect="damage", target=[E("Гоблин 1")], amount="1")
ok(lines(0, "%Шаг из тени%")[-1].startswith("Торин: Шаг из тени"), "герой, чью фишку спрятал Мастер, в логе назван")

# ---------- бой окончен: итоги. Гоблин 2 пал в засаде и так и не показан; огра игроки уже видели ----------
fid = int(J(gm, f"/campaign/{cid}/factions/edit", action="new", name="Клан Кривого Клыка")["url"].rsplit("/", 1)[1])
J(gm, f"/faction/{fid}/edit", action="set", name="Клан Кривого Клыка", ranks="Гоблин")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
rep = q("SELECT * FROM combat_reports WHERE campaign_id = ? ORDER BY id DESC", (cid,))[0]
mine, theirs = page(gm, f"/combat-report/{rep['id']}"), page(pl2, f"/combat-report/{rep['id']}")
ok("Участвовали" in mine and "Гоблин 2" in mine, "в итогах боя у Мастера участники названы как есть")
ok("Участвовали" in theirs and "Гоблин 2" not in theirs and "Гоблин 1" in theirs and "Огр" in theirs and "Кто-то" in theirs,
   "в итогах боя у игрока спрятанного нет ни среди участников, ни в ходах; тот, кого показали, назван")
after = dict(seen_by_players(), **{"итоги сессий": page(pl2, f"/campaign/{cid}/stats"), "список боёв": page(pl2, f"/campaign/{cid}/combats")})
ok(not [k for k, v in after.items() if "Гоблин 2" in v], f"после боя: павшего в засаде игрокам и телевизору никто не назвал: {[k for k, v in after.items() if 'Гоблин 2' in v]}")
ask = q("SELECT * FROM faction_asks WHERE campaign_id = ? AND kind = 'fight'", (cid,))
ok(len(ask) == 1 and json.loads(ask[0]["hint"]) == {str(fid): -2}, f"фракция гоблинов знает, что её боец пал, хотя в итогах он без имени: {[dict(a) for a in ask]}")
print("ALL OK")
