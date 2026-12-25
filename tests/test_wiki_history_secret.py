"""История правок статьи, которая раньше была тайной (охота за багами, LK-01): версии, сохранённые пока статья (доска)
была тайной, игрок не видит ни в списке истории, ни по прямому номеру — в них прежнее название, прежний текст и
примечания Мастера. Версии, сохранённые открытыми, видны как раньше; Мастер видит всё."""
import re
from common import *  # noqa: F401,F403
import seed  # noqa: F401

gm = seed.gm
pl = client("pl", create=False)
guest = client("гость")                 # вошёл, но ни в одной кампании не состоит: вики у сайта общая
text = lambda r: r.get_data(as_text=True)      # noqa: E731
OLD, NEW = "Заговор барона", "Барон Штейн"
SPOILER, NOTE, CLEAN = "Барон — оборотень и убил бургомистра.", "черновик с разгадкой", "Барон правит городом."


def save(old, **form):
    r = gm.post(f"/edit/{old}", data={"csrf_token": gm.t, "category": "", "action": "save", **form})
    assert r.status_code == 302, (r.status_code, text(r)[:300])


def revs(title):
    return q("SELECT r.id, r.is_secret, r.comment FROM revisions r JOIN articles a ON a.id = r.article_id WHERE a.title = ? ORDER BY r.id", (title,))


def rows(who, title):
    """Номера версий в списке истории, как их видит этот человек (сначала новые)."""
    return [int(n) for n in re.findall(r'href="/revision/(\d+)"', text(who.get(f"/history/{title}")))]


# ---- Мастер ведёт статью тайной, потом вычищает спойлеры, переименовывает и открывает игрокам ----
save("", title=OLD, content=SPOILER, is_secret="1", comment=NOTE)
ok(pl.get(f"/wiki/{OLD}").status_code == 404 and pl.get(f"/history/{OLD}").status_code == 404, "тайную статью и её историю игрок не видит")
save(OLD, title=OLD, content=SPOILER + " Улики в подвале.", is_secret="1", comment="ещё разгадка")
save(OLD, title=NEW, content=CLEAN, comment="открыта игрокам")
r1, r2, r3 = [r["id"] for r in revs(NEW)]
ok([r["is_secret"] for r in revs(NEW)] == [1, 1, 0], "у статьи три версии: две тайные и открытая")

for who, name in ((pl, "игрок"), (guest, "игрок не из кампании")):
    page = text(who.get(f"/history/{NEW}"))
    ok(rows(who, NEW) == [r3], f"{name}: в истории только версия, сохранённая открытой")
    ok(OLD not in page and NOTE not in page and "ещё разгадка" not in page, f"{name}: прежнего названия и примечаний Мастера в списке нет")
    ok(who.get(f"/revision/{r1}").status_code == 404 and who.get(f"/revision/{r2}").status_code == 404,
       f"{name}: тайная версия по прямому номеру — «нет такой страницы»")
    page = text(who.get(f"/revision/{r3}"))
    ok(CLEAN in page and "оборотень" not in page, f"{name}: открытая версия читается как раньше")
ok(rows(gm, NEW) == [r3, r2, r1] and OLD in text(gm.get(f"/history/{NEW}")), "Мастер видит всю историю, с прежним названием")
ok("оборотень" in text(gm.get(f"/revision/{r1}")), "и открывает тайную версию")

# ---- статью снова спрятали и снова открыли: тайный отрезок игроку не достаётся ----
save(NEW, title=NEW, content=CLEAN + " Тайный ход ведёт в склеп.", is_secret="1", comment="снова тайная")
r4 = revs(NEW)[-1]["id"]
ok(pl.get(f"/history/{NEW}").status_code == 404 and pl.get(f"/revision/{r3}").status_code == 404, "пока статья тайная, игроку закрыта вся история")
aid = q("SELECT id FROM articles WHERE title = ?", (NEW,))[0]["id"]
x("UPDATE articles SET content = ? WHERE id = ?", (CLEAN, aid))
r = gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "publish", "aid": str(aid)})
r5 = revs(NEW)[-1]["id"]
ok(revs(NEW)[-1]["is_secret"] == 0 and rows(pl, NEW) == [r5, r3], "«Опубликовать» в панели Мастера: игрок видит открытые версии — новую и прежнюю")
ok(pl.get(f"/revision/{r4}").status_code == 404 and "склеп" not in text(pl.get(f"/history/{NEW}")), "версия тайного отрезка ему не показана")
ok(pl.get(f"/revision/{r5}").status_code == 200 and pl.post(f"/revision/{r5}", data={"csrf_token": pl.t}).status_code == 403, "вернуть версию может только Мастер")

# ---- доска создаётся тайной: её версии до публикации игрок не откроет ----
r = gm.post("/board/new", data={"csrf_token": gm.t, "title": "Расклад сил", "category": "", "is_secret": "1"})
bid = q("SELECT id FROM articles WHERE title = 'Расклад сил'")[0]["id"]
gm.post("/wiki/publish", data={"csrf_token": gm.t, "action": "publish", "aid": str(bid)})
b1, b2 = [r["id"] for r in revs("Расклад сил")]
ok(rows(pl, "Расклад сил") == [b2] and pl.get(f"/revision/{b1}").status_code == 404 and pl.get(f"/revision/{b2}").status_code == 200,
   "доска: игрок видит версию с публикации, а версию тайной доски — нет")
ok(rows(gm, "Расклад сил") == [b2, b1], "Мастер видит обе")
print("ALL OK")
