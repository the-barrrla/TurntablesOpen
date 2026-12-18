"""Отмена и повтор действия героя: «↶» возвращает состояние, «↷» — снова применяет; новое действие очищает повтор."""
import json
from common import *
import seed  # noqa: F401
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
chid = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
def insp():
    r = q("SELECT data FROM character_state WHERE character_id = ?", (chid,))
    return bool(r and json.loads(r[0]["data"]).get("inspiration"))
def track(**kw):
    return pl.post(f"/character/{chid}/track", data=dict(csrf_token=pl.t, **kw), headers={"X-Requested-With": "fetch"})
h = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok('class="icon-btn undo-btn" disabled' in h and 'class="icon-btn redo-btn" disabled' in h, "кнопки-иконки видны всегда, пока нечего — неактивны")
track(op="inspiration")
ok(insp(), "вдохновение получено")
pl.post(f"/campaign/{cid}/undo", data={"csrf_token": pl.t})
ok(not insp(), "отмена вернула прежнее")
h = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok('class="icon-btn redo-btn" title="Повторить' in h, "после отмены «Повторить» доступно")
pl.post(f"/campaign/{cid}/redo", data={"csrf_token": pl.t})
ok(insp(), "повтор снова применил действие")
pl.post(f"/campaign/{cid}/undo", data={"csrf_token": pl.t})
ok(not insp(), "и его снова можно отменить")
track(op="conc_start", spell="Тест", rounds="3")
ok(not q("SELECT 1 FROM log_entries WHERE redo IS NOT NULL"), "новое действие очищает повтор")
r = pl.post(f"/campaign/{cid}/redo", data={"csrf_token": pl.t})
ok(r.status_code == 302 and not insp(), "повторять нечего — ничего не меняется")
h = pl.get(f"/campaign/{cid}/party?char={chid}").get_data(as_text=True)
ok(f'name="next" value="/campaign/{cid}/party?char={chid}"' in h, "после отмены и повтора остаётся выбранный герой")
print("ALL OK")
