"""«Скрыть название от игроков»: карта по кускам, карта мира, поле, книга.

Настоящее название всегда видит только Мастер. Игроки и телевизор читают то, что он вписал вместо него, а если не вписал ничего —
«Неизвестная карта», «Неизвестное место», «Книга без названия». Запись лежит в своей таблице, а не в строке карты или книги:
«Отменить» возвращает эти строки целиком и вместе с ними вернула бы и открытое название.

Кто показывает название игроку, берёт его через veil_name() или eyes(); само по себе title наружу не уходит.
"""
import json

from flask import g

SCHEMA = """
CREATE TABLE IF NOT EXISTS name_veils (            -- есть строка — название скрыто от игроков
    kind TEXT NOT NULL,                            -- torn | map | book (поле — тоже map: это одна таблица)
    ref  INTEGER NOT NULL,
    name TEXT NOT NULL DEFAULT '',                 -- что игроки видят вместо него; пусто — BLANK
    PRIMARY KEY (kind, ref)
);
"""
BLANK = {"torn": "Неизвестная карта", "map": "Неизвестная карта", "field": "Неизвестное место", "book": "Книга без названия"}
HOME = {"torn": "torn_maps", "map": "campaign_maps", "book": "books"}
NAME_MAX = 100


def upgrade(db):
    """Таблица и уборка записей, чьи карты и книги удалены. Из init_db, после таблиц самих карт и книг."""
    db.executescript(SCHEMA)
    for kind, table in HOME.items():
        db.execute(f"DELETE FROM name_veils WHERE kind = ? AND ref NOT IN (SELECT id FROM {table})", (kind,))
    db.commit()


def install(a):
    get_db = a.get_db

    def every():
        if "name_veils" not in g:
            g.name_veils = {(r["kind"], r["ref"]): r["name"] for r in get_db().execute("SELECT * FROM name_veils")}
        return g.name_veils

    def veil_of(kind, ref):
        """None — название открыто; строка (может быть пустой) — скрыто, это имя для игроков."""
        return every().get((kind, ref))

    def veil_name(kind, ref, title, blank=""):
        """Название для игроков и телевизора."""
        v = veil_of(kind, ref)
        return title if v is None else v or BLANK[blank or kind]

    def veil_set(kind, ref, on, name=""):
        name = " ".join(str(name or "").split())[:NAME_MAX]
        if on:
            get_db().execute("INSERT INTO name_veils (kind, ref, name) VALUES (?, ?, ?) ON CONFLICT(kind, ref) DO UPDATE SET name = excluded.name", (kind, ref, name))
        else:
            get_db().execute("DELETE FROM name_veils WHERE kind = ? AND ref = ?", (kind, ref))
        g.pop("name_veils", None)

    def veil_copy(kind, old, new):
        """Копия карты или книги: скрытое остаётся скрытым."""
        v = veil_of(kind, old)
        if v is not None:
            veil_set(kind, new, True, v)

    def map_name(m):
        """Карта мира или поле глазами игроков."""
        return veil_name("map", m["id"], m["title"], "field" if m["kind"] == "field" else "map")

    def eyes(m):
        """Строка campaign_maps для того, кто смотрит: Мастеру как есть, остальным — с названием для игроков."""
        return m if a.is_admin() or veil_of("map", m["id"]) is None else dict(m, title=map_name(m))

    def map_form(m, f):
        """Галочка и имя из окна «Название» карты или поля. Возвращает, открылось ли название только что."""
        if "veil" not in f:                       # правка пришла не из этого окна
            return False
        was, on = veil_of("map", m["id"]), f.get("hide") == "1"
        veil_set("map", m["id"], on, f.get("alias"))
        return was is not None and not on

    a.veil_of, a.veil_name, a.veil_set, a.veil_copy, a.map_name, a.eyes, a.veil_map_form = veil_of, veil_name, veil_set, veil_copy, map_name, eyes, map_form

    # вещь зовётся так же, как карта или книга. «Отменить» возвращает вещь с прежним именем — подправляем его на нынешнее
    was_restore = a.restore_snapshot

    def restore(raw):
        was_restore(raw)
        db = get_db()
        for it in json.loads(raw or "[]"):
            kind, _, key = it["k"].partition(":")
            table, _, rid = key.partition(":") if kind == "row" else ("items", "", key)
            if kind not in ("item", "row") or table not in ("items", "loot", "handouts"):
                continue
            row = db.execute(f"SELECT * FROM {table} WHERE id = ?", (int(rid),)).fetchone()
            if row is None:
                continue
            if table == "handouts":
                a.torn_handout_name(row)
                continue
            try:
                data = json.loads(row["data"] or "{}")
            except ValueError:
                continue
            name = a.torn_item_name(data["torn"]) if data.get("torn") else a.book_item_name(data["book"]) if data.get("book") else None
            if name and name != row["name"]:
                db.execute(f"UPDATE {table} SET name = ? WHERE id = ?", (name, row["id"]))

    a.restore_snapshot = restore
