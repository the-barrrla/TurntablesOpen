"""Поиск по сайту: героя находят по имени, расе, классу и игроку — а по слову из предыстории только те, кто эту
предысторию видит: владелец и Мастер (LK-13). Иначе чужую тайну можно проверять догадками: слово есть — герой в выдаче."""
import json

from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
out = client("stranger")                      # учётка вне кампании
torin = q("SELECT id, data FROM characters WHERE name = 'Торин'")[0]
x("UPDATE characters SET data = ? WHERE id = ?",
  (json.dumps(dict(json.loads(torin["data"]), backstory="Десять лет тайно служит культу ЗЗКУЛЬТА."), ensure_ascii=False), torin["id"]))


def found(c, word, **kw):
    """Есть ли герой в выдаче поиска по этому слову."""
    r = c.get("/search", query_string=dict(q=word, **kw))
    return r.status_code == 302 or f'/character/{torin["id"]}"' in r.get_data(as_text=True)


ok(found(gm, "ЗЗКУЛЬТА") and found(pl, "ЗЗКУЛЬТА"), "по слову из предыстории героя находят Мастер и владелец")
ok(not found(pl2, "ЗЗКУЛЬТА") and not found(out, "ЗЗКУЛЬТА"), "другой игрок и учётка вне кампании по слову из чужой предыстории героя не находят")
ok(not found(pl2, "ЗЗКУЛЬТА", go="1"), "и «перейти сразу» к нему не ведёт")
ok(not found(pl2, "ЗЗНЕТТАКОГО") and found(pl2, "Торин"), "по имени героя находят как раньше")
print("ALL OK")
