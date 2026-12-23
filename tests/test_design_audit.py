"""Правки по аудиту дизайна: бой у Мастера сразу под ширмой, значки записи журнала в её углу,
«Новое» у материалов, «Проверьте» и «Герой готов» в конструкторе, низ листа героя в две колонки."""
import json
from datetime import datetime, timedelta

from common import *
import seed
from seed import cid, uid

gm = client("gm", create=False); pl = client("pl", create=False)
torin, elara = (q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара"))
party = f"/campaign/{cid}/party"
page = lambda who, url=party: who.get(url).get_data(as_text=True)  # noqa: E731


def order(html, *marks):
    at = [html.index(m) for m in marks]
    return at == sorted(at)


# ---- бой у Мастера ----
SCREEN, FIGHT, HEROES, CHASE = 'class="card gm-panel"', 'id="combat-wrap"', 'id="members"', "Начать погоню"
h = page(gm)
ok(order(h, SCREEN, HEROES, FIGHT) and h.count(FIGHT) == 1, "без боя раздел боя стоит на прежнем месте, под отрядом")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                          "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
h = page(gm)
ok(order(h, SCREEN, FIGHT, HEROES) and h.count(FIGHT) == 1, "идёт бой: у Мастера он сразу под ширмой, над отрядом, и один раз")
ok(order(h, 'id="combat"', "chase-start", HEROES), "«Начать погоню» во время боя — под боем, а не между ним и ширмой")
h = page(pl)
ok(order(h, 'id="hero"', HEROES, FIGHT) and h.count(FIGHT) == 1, "у игрока порядок прежний: сначала свой герой")

# ---- журнал: значки записи — в шапке, внизу только статусы и свои заметки ----
gm.post(f"/campaign/{cid}/journal/new", data={"csrf_token": gm.t, "kind": "quest", "title": "Найти барона", "body": ""})
tid = q("SELECT id FROM journal_threads ORDER BY id DESC")[0]["id"]
pl.post(f"/journal/{tid}/note", data={"csrf_token": pl.t, "kind": "note", "text": "Шрам на руке"})
h = page(pl, f"/campaign/{cid}/journal")
head, foot = h[h.index('class="jt-head"'):h.index("</header>", h.index('class="jt-head"'))], h[h.index('class="jt-tools"'):h.index("</footer>", h.index('class="jt-tools"'))]
ok(all(x in head for x in ('value="pin"', "jt-edit", 'value="delete"')) and head.count("jn-act") == 3, "закрепить, править, удалить — в шапке записи")
ok(not any(x in foot for x in ('value="pin"', "jt-edit", 'value="delete"')) and 'value="done"' in foot, "внизу записи этих значков нет, статусы на месте")
note = h[h.index('class="jn-tools"'):h.index("</li>", h.index('class="jn-tools"'))]
ok(note.count("jn-act") == 3 and all(x in note for x in ('value="visibility"', "jn-edit", 'value="delete"')), "у заметки — глаз, карандаш и крестик")
pl.post(f"/journal/{tid}", data={"csrf_token": pl.t, "action": "pin"})
ok('aria-pressed="true" title="Открепить"' in page(pl, f"/campaign/{cid}/journal"), "закреплённая запись видна по булавке")

# ---- материалы: «Новое» ----
stamp = lambda days=0: (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")  # noqa: E731


def handout(title, allow=True, days=0):
    hid = x("INSERT INTO handouts (campaign_id, session_number, title, kind, body, replay, created_at) VALUES (?, 1, ?, 'text', 'Текст', ?, ?)",
            (cid, title, json.dumps({"allow": allow}), stamp(days)))
    x("INSERT INTO handout_shows (handout_id, started_at, seconds, countdown, audience, ended_at) VALUES (?, ?, 5, 1, ?, ?)",
      (hid, stamp(days), json.dumps([uid["pl"]]), stamp(days)))
    return hid


def fresh(who="pl"):
    with A.app.test_request_context():
        return {i["title"]: i["new"] for i in A.handout_items(cid, uid[who], admin=False)}


letter, _, _ = handout("Письмо", days=1), handout("Портрет", allow=False, days=1), handout("Старая карта", days=40)
ok(fresh() == {"Письмо": True, "Портрет": False, "Старая карта": False}, "«Новое» — только у недавнего, что можно открыть")
ok(page(pl).count("ho-new-tag") == 1 and "ho-new-tag" not in page(gm), "метка у игрока одна, у Мастера её нет")
pl.post(f"/handout/{letter}/view", data={"csrf_token": pl.t})
ok(not fresh()["Письмо"] and "ho-new-tag" not in page(pl), "игрок открыл материал — метки больше нет")
x("INSERT INTO handout_shows (handout_id, started_at, seconds, countdown, audience, ended_at) VALUES (?, ?, 5, 1, ?, ?)",
  (letter, (datetime.now() + timedelta(seconds=5)).strftime("%Y-%m-%d %H:%M:%S"), json.dumps([uid["pl"]]), stamp()))
ok(fresh()["Письмо"], "Мастер показал его ещё раз — снова «Новое»")

# ---- конструктор ----
h = page(pl, f"/character/{torin}/edit")
ok(all(t in h for t in ("✓ Герой готов", "`Заполнено: ${total - nn} из ${total}`", "'Проверьте'", "const RULED = []")) and "Не заполнено" not in h,
   "внизу конструктора: «Заполнено N из M», «Герой готов» или «Проверьте»")

# ---- лист героя ----
h = page(pl, f"/character/{torin}")
ok('id="sheet-pack"' in h and "sheet-pack.js" in h and order(h, 'id="sheet-pack"', 'id="sheet-saves"', "sheet-pack.js"), "низ листа раскладывает sheet-pack.js")
ok(pl.get("/static/sheet-pack.js").status_code == 200, "скрипт раскладки отдаётся")
print("ALL OK")
