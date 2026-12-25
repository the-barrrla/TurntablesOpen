"""Ступень отношения в других разделах: чья лавка и с кем договор.

Лавка фракции. Мастер выбирает, чья она, и сайт подсказывает наценку по ступени; ставит её Мастер кнопкой. Игроки, которые знают фракцию,
видят над товарами её герб и ступень. Число подсказки игрокам не уходит.
Договор. Вторая сторона совпала с названием фракции — когда договор исполнен или нарушен, Мастер получает вопрос «Кому это важно?».
Подключение: install(a) после shop.install, contracts.install и faction_deeds.install.
"""
MARKUP = {3: -20, 2: -10, 1: 0, 0: 0, -1: 10, -2: 25, -3: 50}          # наценка по ступени, %
DEAL = {"done": ("исполнен", 1), "broken": ("нарушен", -2)}


def upgrade(db):
    if "faction_id" not in {r[1] for r in db.execute("PRAGMA table_info(shops)")}:
        db.execute("ALTER TABLE shops ADD COLUMN faction_id INTEGER REFERENCES factions(id) ON DELETE SET NULL")


def install(a):
    fac, get_db = a.fac, a.get_db

    def shop_set(shop, form):
        """Чья лавка: пусто — ничья."""
        fid = form.get("v", type=int)
        if fid and fid not in fac.book(shop["campaign_id"]):
            fid = None
        get_db().execute("UPDATE shops SET faction_id = ? WHERE id = ?", (fid or None, shop["id"]))

    def shop_gm(shop):
        """Для окна Мастера: список фракций, своя, подсказанная наценка."""
        book = fac.book(shop["campaign_id"])
        f, own = book.get(shop["faction_id"]), None
        if f is not None:
            g = fac.gm(f)
            v = MARKUP[g["t"]]
            own = dict(g, markup=v, fits=v == shop["markup"], say=f"скидка {-v}%" if v < 0 else f"наценка {v}%" if v else "обычные цены")
        return {"list": [(x.id, x.name) for x in book.values()], "own": own}

    def shop_pub(shop):
        """Для игроков: герб, имя и ступень — то же, что в их списке фракций. Не знают фракцию — ничего."""
        f = fac.book(shop["campaign_id"]).get(shop["faction_id"])
        p = fac.pub(f) if f is not None else None
        return {k: p[k] for k in ("name", "crest", "t", "word", "url")} if p else None

    def contract(ct, act):
        """Договор закончился: вторая сторона — фракция."""
        if act not in DEAL:
            return
        side = " ".join((ct["party"] or "").split()).casefold()
        word, d = DEAL[act]
        for f in fac.book(ct["campaign_id"]).values():
            if side and side in (f.name.casefold(), (f.row["mask_name"] or "").casefold()):
                text = f"Договор «{ct['title']}» {word}"
                fac.ask(ct["campaign_id"], f"contract:{ct['id']}", "contract", text, text, hint={f.id: d}, show="none" if ct["secret"] else "all")
                return

    a.faction_shop_set, a.faction_contract = shop_set, contract
    a.app.jinja_env.globals.update(faction_shop_gm=shop_gm, faction_shop=shop_pub, faction_names=lambda cid: [{"v": f.name, "a": []} for f in fac.book(cid).values()])
