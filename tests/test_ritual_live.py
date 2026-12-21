"""Walk four independent browser sessions through the campaign gathering."""

import json
import re
from common import A, client, q, tok, x
from turntables import learn

gm = client("master", admin=True)
cid = q("SELECT id FROM campaigns")[0]["id"]


def manage(action, **values):
    return gm.post("/admin/ritual", data=dict(action=action, csrf_token=gm.t, **values))


names = ["Федя", "Тоня", "Зоя", "Нина"]
invalid = manage("prepare", cid=cid, names="master\nТоня\nЗоя\nНина")
assert invalid.status_code == 400 and "Эти имена уже заняты: master" in invalid.text
assert all(f'name="names" value="{name}"' in invalid.text for name in ("master", "Тоня", "Зоя", "Нина"))
page = manage("prepare", cid=cid, names="\n".join(names))
assert page.status_code == 302
def credentials():
    page = gm.get("/admin/ritual")
    return re.findall(r'<code>(r-[a-z0-9]+)</code>.*?<code>([A-Za-z0-9_-]+)</code>', page.text, re.S)
tickets = credentials()
assert len(tickets) == 4
rid = q("SELECT id FROM ritual_run")[0]["id"]
assert manage("start", rid=rid, hold="1").status_code == 302
assert credentials() == tickets
uid = q("SELECT uid FROM ritual_seat ORDER BY uid")[0]["uid"]
manage("rename", rid=rid, uid=uid, name=names[0], hint="У входа")
assert q("SELECT hint FROM ritual_seat WHERE uid=?", (uid,))[0]["hint"] == "У входа"
manage("reset", rid=rid, uid=uid)
renewed = credentials()
assert renewed[0][0] == tickets[0][0] and renewed[0][1] != tickets[0][1]
assert renewed[1:] == tickets[1:]
tickets = renewed
clients = []
for alias, pw in tickets:
    c = A.app.test_client()
    assert c.get("/register").location.endswith("/login")
    token = tok(c.get("/login").text)
    response = c.post(
        "/login",
        data=dict(csrf_token=token, username=alias, password=pw),
        follow_redirects=True,
    )
    assert response.request.path == "/ritual" and response.status_code == 200
    c.t = tok(response.text)
    clients.append(c)
    c.get("/ritual")
phrases = [r["phrase"] for r in q("SELECT phrase FROM ritual_seat ORDER BY uid")]
assert (
    phrases[0] == 13
    and phrases[1] in {3, 4, 5, 7, 8, 9, 10, 11, 12, 15, 16, 18}
    and len(set(phrases)) == 4
)
# Logins stay as printed on the scrolls until each player confirms a name after the finale.
assert [
    r["username"]
    for r in q("SELECT username FROM users JOIN ritual_seat ON users.id=uid ORDER BY uid")
] == [alias for alias, _ in tickets]
x("UPDATE ritual_run SET finale=0")
assert clients[0].get("/ritual/state").json["phase"] == "finale"
alias, password = tickets[0]
reconnected = A.app.test_client()
token = tok(reconnected.get("/login").text)
response = reconnected.post(
    "/login",
    data=dict(username=alias, password=password, csrf_token=token),
    follow_redirects=True,
)
assert response.request.path == "/ritual"
assert q("SELECT phrase FROM ritual_seat ORDER BY uid")[0]["phrase"] == 13
manage("hold", rid=rid)
assert clients[0].get("/ritual/state").json["phase"] == "learn"
for c in clients:
    assert (
        c.post("/ritual", data=dict(action="learn", csrf_token=c.t)).status_code == 302
    )
    assert c.get("/").status_code == 200
    assert c.get("/tutorial/state").json["on"]
    assert q("SELECT username FROM users WHERE id=?", (q("SELECT uid FROM ritual_seat ORDER BY uid")[clients.index(c)]["uid"],))[0]["username"] == names[clients.index(c)]
    assert (
        c.post("/tutorial/step", data=dict(csrf_token=c.t, action="finish")).status_code
        == 409
    )
    last = learn.PLAYER[-1]
    x(
        "UPDATE users SET learn=?, tutorial_step=? WHERE tutorial_on=1",
        (json.dumps({"run": "all", "ch": last["key"]}), len(learn.steps_of(last)) - 1),
    )
    assert (
        c.post("/tutorial/step", data=dict(csrf_token=c.t, action="finish")).json["on"]
        is False
    )
    assert c.get("/ritual/state").json["stage"] == "password"
    c.post(
        "/ritual",
        data=dict(
            action="password",
            csrf_token=c.t,
            login=f"hero{clients.index(c)}",
            password="new-secret",
            confirm="new-secret",
        ),
    )
assert clients[0].get("/ritual/state").json["phase"] == "leaving"
x("UPDATE ritual_run SET finale=0")
assert clients[0].get("/ritual/state").json["phase"] == "done"
assert len(q("SELECT * FROM campaign_members WHERE campaign_id=?", (cid,))) == 4
assert [(r["username"], r["login"]) for r in q("SELECT username, login FROM users JOIN ritual_seat ON users.id=uid ORDER BY uid")] == [
    (name, f"hero{i}") for i, name in enumerate(names)]
# Cancelling after one arrival removes this entire set, including its credentials.
partial = ["Тест А", "Тест Б", "Тест В", "Тест Г"]
for start in (False, True):
    assert manage("prepare", cid=cid, names="\n".join(partial)).status_code == 302
    run_id = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
    ids = [r["uid"] for r in q("SELECT uid FROM ritual_seat WHERE rid=?", (run_id,))]
    if start:
        manage("start", rid=run_id)
        manage("admit", rid=run_id, uid=ids[0])
    manage("cancel", rid=run_id)
    for uid in ids:
        assert not q("SELECT id FROM users WHERE id=?", (uid,))
        assert not q("SELECT uid FROM ritual_invite WHERE uid=?", (uid,))
    assert not q("SELECT uid FROM ritual_seat WHERE rid=?", (run_id,))

# Cancelling is always explicit and total: every account of the run goes, whatever the banners show.
# (Leaving nobody behind is the job of "finish" — see test_ritual_finish.)
for last_stage in ("password", "ready"):
    manage("prepare", cid=cid, names="\n".join(partial))
    run_id = q("SELECT id FROM ritual_run WHERE phase='draft'")[0]["id"]
    ids = [r["uid"] for r in q("SELECT uid FROM ritual_seat WHERE rid=?", (run_id,))]
    manage("start", rid=run_id, hold="1")
    for uid in ids:
        manage("admit", rid=run_id, uid=uid)
    x("UPDATE ritual_run SET phase='learn' WHERE id=?", (run_id,))
    x("UPDATE ritual_seat SET stage='ready' WHERE rid=?", (run_id,))
    x("UPDATE ritual_seat SET stage=? WHERE uid=?", (last_stage, ids[-1]))
    manage("cancel", rid=run_id)
    for uid in ids:
        assert not q("SELECT id FROM users WHERE id=?", (uid,))
        assert not q("SELECT 1 FROM campaign_members WHERE campaign_id=? AND user_id=?", (cid, uid))

old = [r["uid"] for r in q("SELECT uid FROM ritual_seat WHERE rid=?", (rid,))]
own = q("SELECT id FROM users WHERE username='master'")[0]["id"]
def delete_many(ids):
    return gm.post("/admin", data=dict(action="delete_selected", csrf_token=gm.t, selected_uid=ids))
assert delete_many([old[0], own]).status_code == 400
assert len(q("SELECT uid FROM ritual_seat WHERE rid=?", (rid,))) == 4
assert delete_many(old[:2]).status_code == 302
assert [r["uid"] for r in q("SELECT uid FROM ritual_seat WHERE rid=? ORDER BY uid", (rid,))] == old[2:]
print("ALL OK")
