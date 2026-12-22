"""Как выполнить каждый шаг обучения: «глава.шаг» → что человек делает на сайте. Этим пользуются test_learn.py (запросами)
и browser_learn.py (в настоящем браузере).

Решение получает руку h: h.post(url, **поля) — отправить форму, h.q(sql, args) — заглянуть в базу, h.cid, h.hero — учебная
кампания и герой. Шаги, которые засчитываются нажатием, кнопкой «Дальше» или действием «за Мастера», решений не требуют.
"""
import json


class Hand:
    def __init__(self, post, q, uid):
        self.post, self.q, self.uid = post, q, uid

    @property
    def cid(self):
        return self.q("SELECT id FROM campaigns WHERE sandbox_user = ? ORDER BY id DESC LIMIT 1", (self.uid,))[0]["id"]

    def one(self, sql, *args):
        rows = self.q(sql, args)
        return rows[0] if rows else None

    def last(self, table, where="campaign_id = ?", *args):
        return self.one(f"SELECT * FROM {table} WHERE {where} ORDER BY id DESC LIMIT 1", *(args or (self.cid,)))

    @property
    def hero(self):
        return self.one("SELECT id FROM characters WHERE campaign_id = ? AND owner_id = ? ORDER BY id LIMIT 1", self.cid, self.uid)["id"]

    def item(self, name):
        return self.one("SELECT * FROM items WHERE owner_kind = 'pc' AND owner_id = ? AND name LIKE ?", self.hero, name + "%")

    def npc(self):
        return self.last("npcs", "campaign_id = ?", self.cid)["id"]

    def track(self, op, **kw):
        return self.post(f"/character/{self.hero}/track", op=op, **kw)

    def party(self, tail, **kw):
        return self.post(f"/campaign/{self.cid}/{tail}", **kw)

    def note(self, kind, tid, text="Запомнить это."):
        return self.post("/notes/save", kind=kind, id=tid, text=text)

    def row(self, side):
        """Строка боя: pc — герой, enemy — первый враг."""
        kind, ref = side, self.hero if side == "pc" else None
        sql = "SELECT b.* FROM combatants b JOIN combats c ON c.id = b.combat_id WHERE c.campaign_id = ? AND b.kind = ?"
        rows = self.q(sql + (" AND b.ref_id = ?" if ref else "") + " ORDER BY b.id", (self.cid, kind) + ((ref,) if ref else ()))
        return rows[0]["id"] if rows else None

    def attack(self, weapon="", amount=6):
        en = self.row("enemy")
        return self.party("action", actor=f"pc:{self.hero}", type="attack", desc=weapon or "Удар", effect="damage", amount=amount, econ="action",
                          src_sel=f"src-weapon={self.item(weapon)['id']}" if weapon else "", **({"target": f"en:{en}"} if en else {}))


def use_potion(h):
    it = h.item("Зелье лечения")
    h.party("action", actor=f"pc:{h.hero}", type="item", desc="Зелье лечения", effect="heal", amount=5, econ="action",
            src_sel=f"src-item={it['id']}", use_item=it["id"], use_n=1, target=f"pc:{h.hero}")


def rest_die(h):
    r = h.last("rests")
    h.post(f"/rest/{r['id']}/{h.hero}", action="add")
    h.post(f"/rest/{r['id']}/{h.hero}", action="lock", value=6)


def answer_roll(h):
    r = h.last("roll_requests")
    h.post(f"/roll/{r['id']}/{h.hero}", die1=12)


def group_save(h):
    g = h.last("group_saves")
    h.post(f"/gsave/{g['id']}/roll", row=f"pc:{h.hero}", d1=12)


def chase_answer(h):
    if h.last("roll_requests"):
        answer_roll(h)
    if h.last("group_saves"):
        group_save(h)


def new_hero(h):
    from turntables.learn_world import HEROES
    data = {k: v for k, v in HEROES["fighter"].items() if k != "kit"}
    h.post("/character/new", name="Новичок", campaign_id=h.cid, data=json.dumps(data, ensure_ascii=False))


def deposit(h):
    it = h.item("Ручной топор") or h.q("SELECT * FROM items WHERE owner_kind = 'pc' AND owner_id = ? ORDER BY id DESC LIMIT 1", (h.hero,))[0]
    h.post(f"/item/{it['id']}/deposit", qty=1, expected_qty=it["qty"])


def ring(h):
    return (h.item("Странное кольцо") or h.item("Кольцо защиты"))["id"]


def level(h):
    lid = h.last("levelups")["id"]
    h.post(f"/levelup/{lid}", hp_mode="avg", asi_mode="plus2", a1="int", defer_choices=1)


def deploy(h):
    h.party("companion/deploy", ch=h.hero, key="familiar", ref="raven")


def move_token(h):
    t = h.one("SELECT t.* FROM vtt_tokens t JOIN campaign_maps m ON m.id = t.map_id WHERE m.campaign_id = ? AND t.actor = ?", h.cid, f"pc:{h.hero}")
    h.post(f"/map/{t['map_id']}/token", action="move", ids=json.dumps([t["id"]]), to=json.dumps({t["id"]: [t["x"] + 70, t["y"]]}))


def ask_rulings(h):
    h.post(f"/character/{h.hero}/rulings/ask", comment="Договорились за столом.")


# Шаги, которые засчитываются переходом на страницу: браузер открывает её сам
VISITS = {"style.all": "appearance", "create.add": "edit", "start.party": "party", "scene.look": "npc", "field.open": "field", "wiki.search": "search", "level.open": "levelup"}

SOLVE = {
    "create.save": new_hero,
    "sheet.note": lambda h: h.note("character", h.hero),
    "inventory.add": lambda h: h.post(f"/character/{h.hero}/items", name="Верёвка", kind="gear", qty=1, weight=10),
    "inventory.off": lambda h: h.post(f"/item/{h.item('Щит')['id']}", action="equip"),
    "inventory.on": lambda h: h.post(f"/item/{h.item('Щит')['id']}", action="equip"),
    "inventory.coins": lambda h: h.post(f"/character/{h.hero}/coins", gp=35),
    "inventory.give": deposit,
    "checks.roll": lambda h: h.post(f"/character/{h.hero}/check", key="sk:stealth", d1=14),
    "checks.ask": answer_roll, "checks.spend": lambda h: h.track("inspiration"),
    "health.hit": lambda h: h.track("damage", n=5), "health.heal": lambda h: h.track("heal", n=3), "health.undo": lambda h: h.party("undo"),
    "health.temp": lambda h: h.track("temp", n=5), "health.cond": lambda h: h.track("effects", cond="poisoned"),
    "health.off": lambda h: h.track("cond_remove", key="poisoned"), "health.res": lambda h: h.track("res_presets"),
    "magic.slot": lambda h: h.track("slot", level=1, idx=0), "magic.back": lambda h: h.track("slot", level=1, idx=0),
    "magic.cast": lambda h: h.party("action", actor=f"pc:{h.hero}", type="spell", desc="Волшебная стрела", slot="1", econ="action", effect="none"),
    "magic.conc": lambda h: h.track("conc_start", spell="Обнаружение магии"), "magic.hit": lambda h: h.track("conc_ok"),
    "scene.note": lambda h: h.note("npc", h.npc()),
    "loot.take": lambda h: h.party("loot", action="take", lid=h.one("SELECT id FROM loot WHERE campaign_id = ? AND name = 'Зелье лечения'", h.cid)["id"], chid=h.hero, qty=1),
    "loot.split": lambda h: h.party("loot", action="split", chid=[r["id"] for r in h.q("SELECT id FROM characters WHERE campaign_id = ?", (h.cid,))]),
    "loot.drink": use_potion,
    "relics.light": lambda h: h.post(f"/item/{h.item('Факел')['id']}/light"),
    "relics.charge": lambda h: h.post(f"/item/{h.item('Палочка')['id']}/charge", d=-1),
    "relics.ask": lambda h: h.post(f"/item/{ring(h)}/identify", how="spell"),
    "relics.attune": lambda h: h.post(f"/item/{ring(h)}", action="attune"),
    "journal.new": lambda h: h.party("journal/new", kind="clue", title="Царапины на балке", body="Колокол сняли изнутри."),
    "journal.note": lambda h: h.post(f"/journal/{h.last('journal_threads')['id']}/note", text="Звонарь врёт.", kind="theory"),
    "journal.track": lambda h: h.post(f"/journal/{h.last('journal_threads')['id']}", action="track"),
    "letters.again": lambda h: h.post(f"/handout/{h.last('handouts')['id']}/view"),
    "letters.secret": lambda h: h.post(f"/message/{h.last('gm_messages')['id']}/read"),
    "rest.die": rest_die, "rest.done": lambda h: h.post(f"/rest/{h.last('rests')['id']}/{h.hero}", action="done"),
    "level.pick": level,
    "together.vote": lambda h: h.party("vote/cast", option=1), "together.break": lambda h: h.party("break/ready", ready=1),
    "fight.ini": lambda h: h.party("combat/initiative", **{f"ini_{h.row('pc')}": 18}), "fight.hit": lambda h: h.attack(amount=4),
    "turn.res": lambda h: h.track("res_presets"), "turn.rage": lambda h: h.party("toggle", actor=f"pc:{h.hero}", key="rage", on=1),
    "turn.hit": lambda h: h.attack(), "turn.end": lambda h: h.party("turn/end", cb=h.row("pc")),
    "react.ask": lambda h: h.post(f"/reaction/{h.last('reaction_asks')['id']}/answer", choice="no"), "react.save": group_save,
    "dying.roll": lambda h: h.track("death", kind="s", value=1),
    "chase.trouble": chase_answer, "friends.deploy": deploy,
    "shape.pick": lambda h: h.post(f"/character/{h.hero}/shape", ref="srd:wolf", mode="wild"),
    "shape.back": lambda h: h.party("shape/end", who=f"pc:{h.hero}"),
    "field.move": move_token,
    "chat.write": lambda h: h.post("/chat/api", cid=h.cid, action="new", to="gm", text="Дворецкий не отражается."),
    "rules.ask": ask_rulings,
    "after.rate": lambda h: h.post(f"/session/{h.last('sessions')['id']}/rate", mood=4, comment="Песня!"),
}


# ------------------------------------------------------------------------------------------------ главы Мастера
def undo(h):
    h.party("undo")


def approve(h):
    h.post(f"/character/{h.hero}/approval", action="approve")


def save_npc(h):
    h.post("/npc/new", campaign_id=h.cid, name="Придворный Шелест", race="Человек", occupation="шут", place="none")


def king(h):
    return h.one("SELECT id FROM npcs WHERE campaign_id = ? ORDER BY id LIMIT 1", h.cid)["id"]


def start_fight(h):
    h.party("combat", action="start", pc=[h.hero], enemies=json.dumps([{"enemy_ref": "srd:goblin", "enemy_count": "1", "hp_mode": "std"}]))


def prep_title(h):
    s = h.last("sessions")
    h.party(f"session/{s['id']}/prep", number=s["number"], title="Занавес", action="save")


def ask_roll(h):
    h.party("rolls", check="skill:perception", dc=14, hero=h.hero)


def whole_party(h):
    return [r["id"] for r in h.q("SELECT id FROM characters WHERE campaign_id = ?", (h.cid,))]


def give_all(h):
    for r in h.q("SELECT id FROM loot WHERE campaign_id = ?", (h.cid,)):
        h.party("loot", action="give", lid=r["id"], chid=h.hero, qty=1)


def next_turn(h):
    h.party("combat", action="next")


def initiative(h):
    rows = h.q("SELECT b.id FROM combatants b JOIN combats c ON c.id = b.combat_id WHERE c.campaign_id = ? ORDER BY b.kind != 'pc', b.id", (h.cid,))
    h.party("combat/initiative", **{f"ini_{r['id']}": 18 - i for i, r in enumerate(rows)})


def spend_legend(h):
    h.party("combat/legend", cb=h.row("enemy"), what="la", d=1)


def world_map(h):
    return h.last("campaign_maps", "campaign_id = ? AND kind = 'world'", h.cid)["id"]


def field(h):
    return h.last("campaign_maps", "campaign_id = ? AND kind = 'field'", h.cid)["id"]


def save_recap(h):
    s = h.last("sessions")
    h.party(f"session/{s['id']}", number=s["number"], title="Эпилог", recap="Все вернулись домой.", npcs="", action="save")


VISITS_GM = {"look.all": "appearance", "start.party": "party", "bestiary.open": "monster", "bestiary.go": "party", "ref.find": "search"}

SOLVE_GM = {
    "start.act": lambda h: h.party("players-act"), "start.wound": lambda h: h.track("damage", n=4), "start.undo": undo,
    "campaign.sign": lambda h: h.party("sign", sign="moon"),
    "heroes.ok": approve, "heroes.status": lambda h: h.post(f"/character/{h.hero}/status", status="dead"),
    "npcs.save": save_npc, "npcs.scene": lambda h: h.post(f"/npc/{king(h)}/scene", place="scene"),
    "npcs.open": lambda h: h.post(f"/npc/{king(h)}/quick", name="Король Ворон", show_name=1, listed=1),
    "npcs.att": lambda h: h.post(f"/npc/{king(h)}/attitude", who="all", to="friendly", why="Подарили ложку"),
    "bestiary.fight": start_fight, "prep.name": prep_title,
    "tables.roll": lambda h: h.party("tables/madness-short/roll", roll=12, show="gm"),
    "session.start": lambda h: h.party("session/live", action="start", number=1), "session.note": lambda h: h.party("note", text="Колокол бьёт."),
    "session.public": lambda h: h.party("log/public"), "session.stop": lambda h: h.party("session/live", action="stop", end_combat=1),
    "checks.ask": ask_roll, "checks.secret": lambda h: h.party("secret", action="add", kind="trap", title="Леска", dc=13, text="Леска у самого пола."),
    "checks.inspo": lambda h: h.track("inspiration"),
    "messages.send": lambda h: h.party("messages", to_0=h.uid, body_0="Смотри вверх.", style="whisper", sign_mode="none"),
    "handouts.new": lambda h: h.party("handouts", title="Карта", body="Берег, три скалы, крест.", replay_allow=1, limit_mode="none", time_mode="same"),
    "handouts.show": lambda h: h.post(f"/handout/{h.last('handouts')['id']}/show", audience="all", seconds=5),
    "loot.add": lambda h: h.party("loot", action="add", row="1", r1_name="Зелье лечения", r1_qty=1),
    "loot.coins": lambda h: h.party("loot", action="coins", c_gp=31, c_sp=8),
    "loot.split": lambda h: h.party("loot", action="split", chid=whole_party(h)), "loot.give": give_all,
    "loot.unid": lambda h: h.post(f"/item/{h.item('Холодное кольцо')['id']}/reveal", action="reveal"),
    "rest.short": lambda h: h.party("rest", kind="short", pc=whole_party(h)), "rest.close": lambda h: h.post(f"/rest/{h.last('rests')['id']}/close"),
    "rest.long": lambda h: (h.party("rest", kind="long", pc=whole_party(h)), h.post(f"/rest/{h.last('rests')['id']}/close")), "rest.xp": lambda h: h.party("xp", pc=h.hero, total=300, why="Дожили до утра"),
    "rest.up": lambda h: h.party("levelup", pc=h.hero),
    "journal.new": lambda h: h.party("journal/new", kind="quest", title="Помирить дома", body="Начать с вина."),
    "journal.vote": lambda h: h.party("vote", action="start", q="С кого начнём?", opt=["С севера", "С юга"], names=1),
    "journal.close": lambda h: h.party("vote", action="close"),
    "journal.break": lambda h: h.party("break", action="start", minutes=10, note="Чай"),
    "fight.ini": initiative, "fight.hit": lambda h: h.attack(amount=6), "fight.next": next_turn, "fight.end": lambda h: h.party("combat", action="end"),
    "turns.timer": lambda h: h.party("combat", action="timer_set", turn_limit=120),
    "boss.legend": spend_legend, "boss.end": lambda h: h.party("combat", action="end"),
    "calendar.set": lambda h: h.party("time", action="set", day=3, month=2, year=1200, time="09:00"),
    "map.place": lambda h: h.post(f"/map/{world_map(h)}/place", action="add", x=.6, y=.4, title="Обрыв", kind="poi"),
    "map.step": lambda h: h.post(f"/map/{world_map(h)}/path", action="add", x=.6, y=.4, label="К обрыву"),
    "map.show": lambda h: h.post(f"/map/{world_map(h)}/edit", action="publish", on=1),
    "field.pub": lambda h: h.post(f"/map/{field(h)}/edit", action="publish", on=1),
    "rulings.decide": lambda h: [h.post(f"/rulings/{r['id']}/decide", action="accept") for r in h.q("SELECT id FROM rulings WHERE campaign_id = ? AND status = 'pending'", (h.cid,))],
    "after.stop": lambda h: h.party("session/live", action="stop", end_combat=1), "after.recap": save_recap,
}


def book(gm):
    """(решения, переходы) для роли: у глав Мастера и игрока ключи шагов могут совпадать."""
    return (SOLVE_GM, VISITS_GM) if gm else (SOLVE, VISITS)
