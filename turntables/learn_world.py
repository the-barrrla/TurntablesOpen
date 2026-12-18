"""Учебный мир главы «Обучения»: выдуманная кампания, которую видит только тот, кто учится.

World собирает её перед главой, проводит действия «за Мастера» и отвечает на вопрос «сделал ли человек то, о чём просит
шаг». Действия идут через настоящие страницы сайта (gm(...) вызывает ту же функцию, что и кнопка Мастера), поэтому в учебном
мире всё происходит ровно так, как будет в игре, и не расходится с сайтом, когда сайт меняется.
"""
import json
import os
import shutil
import uuid

from flask import g
from werkzeug.datastructures import MultiDict

from turntables import inventory

with open(os.path.join(os.path.dirname(__file__), "learn_heroes.json"), encoding="utf-8") as _fh:
    HEROES = json.load(_fh)         # готовые листы по классам, собирает tools/learn_heroes.py

# Во что герой одет и чем бьёт, если глава не просит другого: название из справочника, «*» — надето или в руке
KIT = {
    "fighter": ["Кольчуга*", "Щит*", "Длинный меч*", "Ручной топор"],
    "rogue": ["Кожаный доспех*", "Короткий меч*", "Короткий лук", "Воровские инструменты"],
    "wizard": ["Боевой посох*", "Кинжал"],
    "cleric": ["Кольчужная рубаха*", "Щит*", "Булава*"],
    "barbarian": ["Секира*", "Ручной топор"],
    "druid": ["Кожаный доспех*", "Щит*", "Скимитар*"],
    "ranger": ["Кожаный доспех*", "Длинный лук*", "Короткий меч"],
    "bard": ["Кожаный доспех*", "Рапира*", "Лютня"],
}


MAP = os.path.join(os.path.dirname(__file__), "learn_map.webp")      # карта мира: рисует tools/learn_map.py


class World:
    def __init__(self, a, cid, info):
        self.a, self.cid, self.info = a, cid, info
        self.uid = a.current_user()["id"]
        self.keep = {}          # что мир просит запомнить до следующего запроса (users.learn)
        self.born = a.now()
        self.path = ""          # адрес страницы, на которой сейчас человек

    # ---------------- база ----------------
    @property
    def db(self):
        return self.a.get_db()

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def has(self, sql, *args):
        return self.one(sql, *args) is not None

    def count(self, sql, *args):
        return self.one(sql, *args)[0]

    def insert(self, table, **cols):
        return self.db.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                               list(cols.values())).lastrowid

    # ---------------- действия через страницы сайта ----------------
    def call(self, master, endpoint, data=None, method="POST", query=None, **view_args):
        """Вызывает страницу сайта от лица того, кто учится (master — с правами Мастера), в отдельном запросе."""
        a = self.a
        self.db.commit()
        user = dict(a.current_user(), is_admin=1 if master else 0)
        with a.app.app_context(), a.app.test_request_context("/", method=method, data=MultiDict(_pairs(data)), query_string=query):
            g.user = user
            rv = a.app.make_response(a.app.view_functions[endpoint](**view_args))
            if rv.status_code >= 400:
                raise RuntimeError(f"Обучение: {endpoint} ответила {rv.status_code}: {rv.get_data(as_text=True)[:300]}")
        return rv

    def gm(self, endpoint, data=None, **view_args):
        """Мастер нажал кнопку. cid подставляется сам, если страница — кампании (другой номер передайте явно)."""
        return self.call(True, endpoint, data, **(view_args or {"cid": self.cid}))

    # ---------------- герои ----------------
    @property
    def hero(self):
        """Герой того, кто учится (в главах Мастера — первый герой отряда)."""
        row = self.one("SELECT id FROM characters WHERE campaign_id = ? ORDER BY owner_id IS NOT ?, id LIMIT 1", self.cid, self.uid)
        return row["id"] if row else None

    def ch(self, chid=None):
        chid = chid or self.hero
        return self.a.get_character(chid) if chid else None

    def state(self, chid=None):
        return self.a.load_char_state(chid or self.hero)

    def change(self, chid=None, **values):
        """Меняет состояние героя напрямую — только при сборке мира."""
        st = self.state(chid)
        st.update(values)
        self.a.save_char_state(chid or self.hero, st)

    def hp(self, chid=None):
        ch = self.ch(chid)
        return self.a.tracker.current_hp(self.state(ch["id"]), self.a.char_ctx(ch)) if ch else None

    def add_hero(self, cls, name, mine=True, kit=True, gold=15, approval="approved", **data):
        """Готовый герой. mine=False — товарищ по отряду: им никто не управляет, но он виден в отряде и в бою."""
        a, ts = self.a, self.a.now()
        blob = a.clean_character_data(dict(HEROES[cls], **data))
        chid = self.insert("characters", campaign_id=self.cid, owner_id=self.uid if mine else None, name=name,
                           data=json.dumps(blob, ensure_ascii=False), created_at=ts, updated_at=ts, updated_by=self.uid, approval=approval)
        for item in KIT[cls] if kit else []:
            self.give(item.rstrip("*"), chid, worn=item.endswith("*"))
        self.change(chid, coins={"pp": 0, "gp": gold, "ep": 0, "sp": 5, "cp": 0})
        return chid

    def item_data(self, name, **extra):
        form = inventory.catalog_form(name) or {"name": name, "kind": "other", "weight": "0"}
        name, kind, qty, weight, data = inventory.clean_item(MultiDict(_pairs(form)))
        data.update(extra)
        return name, kind, qty, weight, data

    def give(self, name, chid=None, worn=False, qty=None, title=None, **extra):
        """Вещь из справочника в инвентарь. title — своё название, extra — свойства поверх справочника."""
        found, kind, n, weight, data = self.item_data(name, **extra)
        data["equipped"] = worn
        if kind == "weapon":
            data["proficient"] = True
        return self.insert("items", owner_kind="pc", owner_id=chid or self.hero, name=title or found, kind=extra.get("kind", kind),
                           qty=qty or n, weight=weight, data=json.dumps(data, ensure_ascii=False), sort=1000, created_at=self.a.now())

    def items(self, chid=None):
        return self.a.load_items(chid or self.hero)

    def item(self, name, chid=None):
        return next((i for i in self.items(chid) if i["name"] == name), None)

    # ---------------- мир ----------------
    def npc(self, name, race, occupation, attitude="Нейтрально", known=("name", "race", "occupation", "attitude"), place="scene", listed=1,
            **data):
        ts = self.a.now()
        return self.insert("npcs", campaign_id=self.cid, name=name, revealed=json.dumps(list(known)), listed=listed,
                           data=json.dumps(dict(data, race=race, occupation=occupation, attitude=attitude), ensure_ascii=False),
                           in_scene=int(place == "scene"), companion=int(place == "party"), created_at=ts, updated_at=ts)

    def session(self, number=1, title=""):
        """Мастер начал сессию."""
        if not self.a.running_session(self.cid):
            self.gm("session_live", {"action": "start", "number": number, "no_intro": 1, "title": title, "chapter_for": number})

    def stop(self):
        if self.a.running_session(self.cid):
            self.gm("session_live", {"action": "stop", "end_combat": 1})

    def combat(self):
        return self.one("SELECT * FROM combats WHERE campaign_id = ?", self.cid)

    def fighters(self, kind=None):
        rows = self.db.execute("SELECT b.* FROM combatants b JOIN combats c ON c.id = b.combat_id WHERE c.campaign_id = ?"
                               " ORDER BY b.position, b.id", (self.cid,)).fetchall()
        return [r for r in rows if kind in (None, r["kind"])]

    def fight(self, enemies, ini=None, party=True, npcs=(), **form):
        """Мастер начал бой. enemies — [(существо бестиария, сколько)]; ini — {«pc» | «npc» | «enemy»: инициатива}:
        кого нет в словаре, тот бросает сам."""
        if self.combat():
            return
        pcs = [r["id"] for r in self.db.execute("SELECT id FROM characters WHERE campaign_id = ? AND status = 'alive' ORDER BY id", (self.cid,))]
        mine = self.hero
        queue = [{"enemy_ref": ref, "enemy_count": str(n), "hp_mode": "std"} for ref, n in enemies]
        self.gm("combat", dict(form, action="start", pc=pcs if party else [mine], npc=list(npcs), enemies=json.dumps(queue)))
        order = {}
        for i, f in enumerate(self.fighters()):
            kind = "hero" if f["kind"] == "pc" and f["ref_id"] == mine else f["kind"]
            if ini and kind in ini:
                order[f"ini_{f['id']}"] = ini[kind] - (i if kind == "enemy" else 0)
        if order:
            self.gm("combat_initiative", order)

    def next_turn(self, to=None, limit=12):
        """Мастер ведёт ход дальше: один раз или пока не дойдёт до нужного участника (to — «hero» или вид)."""
        for _ in range(limit):
            if not self.combat():
                return
            self.gm("combat", {"action": "next"})
            if to is None or self.turn_is(to):
                return

    def turn_row(self):
        cb = self.combat()
        order = self.a.combat_order(cb["id"]) if cb else []
        return order[cb["turn"]] if cb and 0 <= cb["turn"] < len(order) else None

    def turn_is(self, who):
        row = self.turn_row()
        return bool(row) and (row["kind"] == "pc" and row["ref_id"] == self.hero if who == "hero" else row["kind"] == who)

    def enemy(self, name=None):
        return next((f for f in self.fighters("enemy") if name in (None, f["name"])), None)

    def track(self, op, chid=None, **form):
        """Мастер правит героя на его карточке: урон, лечение, состояния…"""
        self.gm("character_track", dict(form, op=op), cid=chid or self.hero)

    def hit(self, n, chid=None, dsrc=""):
        self.track("damage", chid, n=n, dsrc=dsrc)

    def ask_roll(self, check, dc="", note="", adv=""):
        """Мастер просит бросить кубик."""
        self.gm("gm_rolls", {"check": check, "dc": dc, "note": note, "adv": adv, "hero": [self.hero]})

    def rolled(self):
        return self.has("SELECT 1 FROM roll_request_to t JOIN roll_requests r ON r.id = t.request_id"
                        " WHERE r.campaign_id = ? AND t.die1 IS NOT NULL", self.cid)

    def handout(self, title, body, session=1, **replay):
        return self.insert("handouts", campaign_id=self.cid, session_number=session, title=title, kind="text", body=body,
                           replay=json.dumps(dict({"allow": True, "limit_mode": "each", "limit": 3, "time_mode": "same"}, **replay)),
                           created_at=self.a.now())

    def message(self, body, style="letter", sign="", **form):
        """Мастер шлёт тайное послание."""
        self.gm("gm_messages", dict({"to_0": [self.uid], "body_0": body, "style": style, "sign_mode": "npc" if sign else "none", "sign": sign}, **form))

    def loot(self, names=(), gp=0, sp=0):
        """Мастер положил находки в общую добычу."""
        for name in names:
            found, kind, qty, weight, data = self.item_data(name)
            self.insert("loot", campaign_id=self.cid, name=found, kind=kind, qty=qty, weight=weight,
                        data=json.dumps(data, ensure_ascii=False), created_at=self.a.now())
        if gp or sp:
            self.a.save_loot_coins(self.cid, {"pp": 0, "gp": gp, "ep": 0, "sp": sp, "cp": 0})
        self.a.log_event(self.cid, "В общую добычу: " + ", ".join([f"«{n}»" for n in names] + ([f"{gp} зм"] if gp else []) + ([f"{sp} см"] if sp else [])),
                         kind="item")
        self.a.bump(self.cid)

    def world_map(self, title, places=(), path=(), shown=True):
        """Карта мира: places — [(x, y, название, вид, заметка, скрыто)], path — [(x, y, подпись)], доли ширины и высоты."""
        name = uuid.uuid4().hex + ".webp"
        shutil.copyfile(MAP, os.path.join(self.a.MAP_DIR, name))
        mid = self.insert("campaign_maps", campaign_id=self.cid, title=title, file=name, w=1200, h=800, published=int(shown), created_at=self.a.now())
        for x, y, name, kind, note, hidden in places:
            self.gm("map_place", {"action": "add", "x": x, "y": y, "title": name, "kind": kind, "note": note, "hidden": 1 if hidden else ""}, mid=mid)
        for x, y, label in path:
            self.gm("map_path", {"action": "add", "x": x, "y": y, "label": label}, mid=mid)
        return mid

    def field(self, title, tokens=(), cols=16, rows=12, pattern="stone", shown=True):
        """Поле боя с фишками: tokens — [(что поставить, x, y)], например ("hero", 3, 6) или (["mon", "srd:goblin", 2], 12, 6),
        x и y — клетки."""
        self.gm("vtt_fields", {"mode": "empty", "cols": cols, "rows": rows, "pattern": pattern, "title": title}, cid=self.cid)
        mid = self.field_id
        for what, x, y in tokens:
            self.put(what, x, y)
        if shown:
            self.gm("map_edit", {"action": "publish", "on": 1}, mid=mid)
        return mid

    def put(self, what, x, y):
        """Ставит фишку в клетку последнего поля (сервер считает в точках карты, а не в клетках)."""
        px = self.one("SELECT grid_px FROM campaign_maps WHERE id = ?", self.field_id)["grid_px"] or 70
        self.gm("vtt_token", {"action": "add", "items": json.dumps([["pc", self.hero] if what == "hero" else what]),
                              "x": (x + .5) * px, "y": (y + .5) * px}, mid=self.field_id)

    @property
    def world_map_id(self):
        row = self.one("SELECT id FROM campaign_maps WHERE campaign_id = ? AND kind = 'world' ORDER BY id LIMIT 1", self.cid)
        return row["id"] if row else None

    def thread(self, kind, title, body="", author="Мастер"):
        ts = self.a.now()
        return self.insert("journal_threads", campaign_id=self.cid, kind=kind, title=title, body=body, as_name=author, created_at=ts, updated_at=ts)

    def rules(self, **rules):
        """Правила кампании поверх обычных."""
        row = self.one("SELECT rules FROM campaigns WHERE id = ?", self.cid)
        self.db.execute("UPDATE campaigns SET rules = ? WHERE id = ?",
                        (json.dumps(dict(json.loads(row["rules"] or "{}"), **rules), ensure_ascii=False), self.cid))

    # ---------------- что изменилось за главу ----------------
    def log(self, needle="", kind=None):
        """Появилась ли с начала главы запись лога с таким текстом."""
        return self.has("SELECT 1 FROM log_entries WHERE campaign_id = ? AND id > ? AND undone = 0 AND text LIKE ?"
                        + (" AND kind = ?" if kind else ""),
                        *([self.cid, self.info.get("log0", 0), f"%{needle}%"] + ([kind] if kind else [])))

    def did(self, key):
        """Сделано ли уже действие «за Мастера» этого шага («глава.шаг»)."""
        return key in self.info.get("acted", [])

    def undone(self):
        """Отменил ли человек хоть что-то с начала главы."""
        return self.has("SELECT 1 FROM log_entries WHERE campaign_id = ? AND id > ? AND undone = 1", self.cid, self.info.get("log0", 0))

    def noted(self, kind, target):
        """Есть ли у учащегося своя заметка к герою, НПС, сессии…"""
        return self.has("SELECT 1 FROM notes WHERE user_id = ? AND target_kind = ? AND target_id = ? AND text != ''", self.uid, kind, target)

    def here(self, page):
        return self.a.learn_here(page, self.path)

    # ---------------- ссылки ----------------
    @property
    def session_id(self):
        row = self.one("SELECT id FROM sessions WHERE campaign_id = ? ORDER BY status = 'running' DESC, number DESC, id DESC LIMIT 1", self.cid)
        return row["id"] if row else None

    @property
    def npc_id(self):
        row = self.one("SELECT id FROM npcs WHERE campaign_id = ? ORDER BY id LIMIT 1", self.cid)
        return row["id"] if row else None

    @property
    def field_id(self):
        row = self.one("SELECT id FROM campaign_maps WHERE campaign_id = ? AND kind = 'field' ORDER BY id DESC LIMIT 1", self.cid)
        return row["id"] if row else None

    @property
    def rest_id(self):
        row = self.one("SELECT id FROM rests WHERE campaign_id = ? AND kind = 'short' ORDER BY id DESC LIMIT 1", self.cid)
        return row["id"] if row else None

    @property
    def levelup_id(self):
        row = self.one("SELECT id FROM levelups WHERE campaign_id = ? AND status = 'pending' ORDER BY id LIMIT 1", self.cid)
        return row["id"] if row else None


def _pairs(data):
    """Поля формы: списки — несколькими одинаковыми полями, числа — строками."""
    out = []
    for k, v in (data or {}).items():
        out += [(k, str(x)) for x in v] if isinstance(v, (list, tuple)) else [(k, "" if v is None else str(v))]
    return out
