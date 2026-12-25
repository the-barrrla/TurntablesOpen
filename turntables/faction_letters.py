"""Письмо от фракции: подпись и её герб на сургуче.

Тайное послание (app.py, gm_messages) можно подписать фракцией. Подпись и герб — под которыми фракцию знают (маска, если она надета): даже если отряд с ней
ещё не знаком, получатель узнаёт ровно то, что стоит в письме. Герб у письма вдавлен в печать, у записки стоит рядом с подписью.
Вид — static/faction-note.css, сцена — static/live.js (msgScene).
Подключение: install(a) после factions.install.
"""


def upgrade(db):
    if "faction_id" not in {r[1] for r in db.execute("PRAGMA table_info(gm_messages)")}:
        db.execute("ALTER TABLE gm_messages ADD COLUMN faction_id INTEGER REFERENCES factions(id) ON DELETE SET NULL")


def install(a):
    fac, get_db, was_view = a.fac, a.get_db, a.message_view

    def picked(cid, form):
        return fac.book(cid).get(form.get("faction", type=int)) if form.get("sign_mode") == "faction" else None

    def sign(cid, form):
        """Подпись, если письмо от фракции; иначе None — подпись как обычно."""
        f = picked(cid, form)
        return f.face if f is not None else "" if form.get("sign_mode") == "faction" else None

    def seal(cid, mid, form, who):
        """Послание записано: чьё оно. В истории фракции это видит только Мастер."""
        f = picked(cid, form)
        if f is not None:
            get_db().execute("UPDATE gm_messages SET faction_id = ? WHERE id = ?", (f.id, mid))
            fac.add_event(f, "letter", "", why=f"Письмо: {who}", show="none")

    def crest(m):
        f = fac.book(m["campaign_id"]).get(m["faction_id"]) if m["faction_id"] else None
        return f.crest() if f is not None else ""

    def view(m, to=None):
        return dict(was_view(m, to), seal=crest(m))

    def may_see(f, raw):
        """Своя картинка герба: получатель письма видит её, даже если с фракцией отряд ещё не знаком."""
        u = a.current_user()
        return bool(u) and get_db().execute("SELECT 1 FROM gm_messages m JOIN gm_message_to t ON t.message_id = m.id WHERE m.faction_id = ? AND t.user_id = ?", (f.id, u["id"])).fetchone() is not None

    a.message_view, a.faction_sign, a.faction_seal = view, sign, seal
    fac.pics.append(may_see)
    fac.looks["letter"] = ("u-mail", "")
    fac.news["letter"] = lambda e: ""
    a.app.jinja_env.globals.update(faction_letters=lambda cid: [{"id": f.id, "name": f.name, "face": f.face, "crest": f.crest(), "known": f.known} for f in fac.book(cid).values()],
                                   faction_seal_of=crest)
