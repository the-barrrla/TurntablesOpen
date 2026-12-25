"""Настройки кампании «Дорога», «Напарники» и «Еда и вода» (разделы настроек кампании).

Лежат в campaigns.party_rules одной строкой JSON по разделам: {"road": {…}, "pals": {…}}. Не сохранено — по умолчанию (ответы Мастера
от 24.12.2026). Читают через campaign_rules(cid)["road"] (app.rules_of). Сами правила — turntables/journey_rules.py и journey.py,
turntables/sidekick_rules.py и sidekicks.py, turntables/food_rules.py и food.py.
"""
import json

# раздел → {ключ: по умолчанию}; у выбора из нескольких — первый в CHOICES
DEFAULTS = {
    "road": {"show": "goal",            # что видят игроки: goal — путь и цель, path — только пройденный путь
             "nav": "leg",              # когда искать дорогу: leg — раз на отрезок, day — каждый день
             "rest": "auto",            # ночёвки: auto — спокойный долгий отдых сам, ask — каждый раз решает Мастер
             "jobs": True,              # дела в пути и порядок движения
             "weather": True},          # погода каждого дня: на карте, на телевизоре и на поле
    "food": {"mode": "pot",             # как считать еду: pot — общий котёл очков, off — не считать, rations — рацион в день, own — очки у каждого
             "water": "none",           # когда считать воду: none — где её нет, off — никогда, hot — где нет и вдвое в жару, day — всегда видно
             "rot": True,               # еда портится
             "rot_sky": False,          # погода влияет на порчу: в жару вдвое быстрее, в мороз не портится
             "quality": True,           # качество блюд
             "good": True,              # отличная еда — временные хиты, равные бонусу мастерства
             "bad": "save",             # съел испорченное: save — спасбросок Телосложения, no — есть нельзя, ask — решает Мастер
             "pals": True, "npcs": True,        # кто ещё ест: напарники, НПС в отряде
             "short_days": True,        # недоели: дни без еды, потом истощение
             "short_rest": False},      # недоели: отдых неполный — половина хитов и ячеек
    "pals": {"on": True,                # напарники из «Котла Таши»: боец, эксперт, заклинатель
             "turn": "own"},            # когда ходят: own — своя инициатива, after — сразу после своего игрока, ask — выбор в начале боя
}
CHOICES = {"road": {"show": ("goal", "path"), "nav": ("leg", "day"), "rest": ("auto", "ask")}, "food": {"mode": ("pot", "off", "rations", "own"),
           "water": ("none", "off", "hot", "day"), "bad": ("save", "no", "ask")}, "pals": {"turn": ("own", "after", "ask")}}


def rules_from(raw):
    """Строка из базы → все разделы с настройками; чего нет или испорчено — по умолчанию."""
    try:
        d = json.loads(raw or "{}")
    except (TypeError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    out = {}
    for part, defaults in DEFAULTS.items():
        got = d.get(part) if isinstance(d.get(part), dict) else {}
        out[part] = {}
        for k, default in defaults.items():
            v, choice = got.get(k, default), CHOICES.get(part, {}).get(k)
            out[part][k] = (v if v in choice else default) if choice else bool(v)
    return out


def clean_form(form, was="{}"):
    """Поля формы настроек («pr_road_show») → строка для базы. Раздела нет в форме (нет «pr_road_form») — он не меняется."""
    out = rules_from(was)
    for part, defaults in DEFAULTS.items():
        if not form.get(f"pr_{part}_form"):
            continue
        for k, default in defaults.items():
            v, choice = form.get(f"pr_{part}_{k}"), CHOICES.get(part, {}).get(k)
            out[part][k] = (v if v in choice else default) if choice else bool(v)
    return json.dumps(out, ensure_ascii=False)


def upgrade(db):
    if "party_rules" not in {r[1] for r in db.execute("PRAGMA table_info(campaigns)")}:
        db.execute("ALTER TABLE campaigns ADD COLUMN party_rules TEXT NOT NULL DEFAULT '{}'")
