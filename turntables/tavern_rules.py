"""Игры в таверне: правила без базы и Flask.

Стол — один словарь t: игра, ставка, места, фаза (lobby → play → over → lobby), банк (put: кто сколько положил) и g — то, что нужно самой
игре. Кости настоящие: сюда приходят уже выпавшие числа. Случай на стороне сайта — только колода карт, напёрстки и чья крыса споткнулась. Деньги двигает ctx: purse(k), take(k, cp), give(k, cp) —
у героя это кошелёк, у НПС сумма в кармане. Что из стола кому можно показать, решает view(): остальные части сайта в t не заглядывают.

Правила взяты из настоящих источников; откуда именно и что пришлось решить самим — GAMES[…]["src"], его видят и за столом.
Большие игры лежат отдельно: tavern_ante.py («Ставка трёх драконов»), tavern_more.py (шахматы, бега, напёрстки, кулачный круг).
"""
from math import comb


class Stop(Exception):
    """Так нельзя; текст — человеку."""


GAMES = {
    "liar": {"n": "Лжец", "ic": "u-eye-off", "seats": (2, 8), "what": "Врать или поймать на вранье", "dice": "к6 под ладонью",
             "rules": ["Все бросают кости под ладонью и тайно вписывают.",
                       "По кругу называют, сколько костей одной грани лежит на всём столе. Следующий повышает: больше костей или столько же, но грань выше.",
                       "Единица сходит за любую грань, если Мастер это не выключил.",
                       "«Не верю» поднимает ладони. Костей хватило — ошибся тот, кто не поверил. Не хватило — тот, кто назвал.",
                       "Ошибся — минус одна кость, и следующий круг начинаете вы. Последний с костями забирает банк."],
             "src": "Настоящая игра Liar's Dice, она же «Дудо»: пять костей, единицы за любую грань, за ошибку теряют кость."},
    "poker": {"n": "Покер на костях", "ic": "u-dice", "seats": (2, 8), "what": "Поднять ставку или бросить руку", "dice": "5к6 под ладонью",
              "rules": ["Пять к6 тайно. После первого броска можно дважды перебросить любые кости, остальные отложив.",
                        "Старшинство: пять одинаковых, каре, фулл-хаус, стрит, тройка, две пары, пара, старшая кость.",
                        "Единица — туз, старше шестёрки. Стрит — от 2 до 6 или от 3 до туза.",
                        "После каждого броска круг ставок. Поднять можно на размер ставки, до трёх раз за круг.",
                        "Не хватает монет — кладёте всё, что есть, и играете только на свою часть банка."],
              "src": "Настоящий покер на костях: три броска, руки и старшинство оттуда. Круги ставок взяты из карточного покера."},
    "twenty": {"n": "Двадцать одно", "ic": "u-flame", "seats": (2, 8), "what": "Ещё или хватит", "dice": "3к6, потом по одной к6",
               "rules": ["Все открыто бросают 3к6.", "Ходят по кругу. В свой ход добавляете по одной к6, сколько хотите, или говорите «хватит».",
                         "Больше 21 — перебор, вы вне игры.", "Ведущий ходит последним: он уже видит чужие счета.", "Самый большой счёт забирает банк, поровну — делят."],
               "src": "«Кости Балдура» из приключения «Врата Балдура: Нисхождение в Авернус». Делёж при равном счёте добавлен здесь: книга о нём молчит."},
    "arm": {"n": "Армрестлинг", "ic": "u-hand", "seats": (2, 2), "what": "Кто дожмёт первым", "dice": "к20 + Атлетика", "back": True,
            "rules": ["Оба бросают Атлетику. Сл у каждого своя: 10 + модификатор Силы соперника.", "Один справился, другой нет — рука на столе.", "Справились оба или никто — руки стоят, бросают ещё раз."],
            "src": "Приключение «Critical Role: Зов Незердипа»."},
    "drink": {"n": "Кто кого перепьёт", "ic": "u-food", "seats": (2, 8), "what": "Кто останется на ногах", "dice": "к20 + спасбросок Телосложения", "back": True,
              "rules": ["Каждый круг все пьют по кружке залпом: спасбросок Телосложения, Сл 12.", "Не справились — вы под столом.", "Преимущество против яда здесь тоже действует.", "Банк забирает последний на ногах. Упали разом — делят."],
              "src": "Состязание «Чемпион кружки» из набора «Герои Пограничья». Там всего три круга; здесь пьют, пока не останется один."},
    "knives": {"n": "Ножи в стену", "ic": "u-aoe", "seats": (2, 8), "what": "С каждым кругом мишень меньше", "dice": "к20 + Ловкость и мастерство", "back": True,
               "rules": ["Первый круг — попасть в доску, КД 10. Второй — в кольцо, КД 15. Дальше — в яблочко, КД 20.", "Промах — вы выбыли. Кто попал в яблочко, бросает, пока кто-то не промахнётся.",
                         "20 на кости всегда попадание, 1 всегда мимо.", "Промахнулись все — круг бросают заново."],
               "src": "Состязание из «Эпохи червей», журнал Dungeon №124. КД кругов поставлены здесь: в журнале их найти не удалось."},
    "ante": {"n": "Ставка трёх драконов", "ic": "u-flame", "seats": (2, 6), "what": "Карты, драконы и общий банк", "dice": "колода из 70 карт, раздаёт сайт",
             "rules": ["Ставка — ваш взнос: за него дают 50 фишек и шесть карт. В конце фишки меняются обратно на монеты.",
                       "Гамбит начинается со взноса: каждый тайно кладёт карту. Старшая карта — сколько фишек платит каждый. Ведёт тот, чья карта старше и ни с кем не совпала.",
                       "Три круга кладут по карте в свою стаю. Сила карты срабатывает у ведущего всегда, у остальных — если карта не сильнее предыдущей.",
                       "Сильнейшая стая забирает банк. Поровну — играют ещё круг. Потом все берут по две карты.",
                       "Три дракона одного цвета: каждый соперник платит силу второго из них. Три дракона одной силы: столько же из банка и карты взноса.",
                       "Осталась одна карта — покупаете новые: верхняя карта колоды назовёт цену, рука добирается до четырёх. Больше десяти карт не держат.",
                       "Игра кончается, когда у кого-то после гамбита нет фишек. Кто богаче, тот и победил."],
             "src": "Настоящая карточная игра Three-Dragon Ante, Wizards of the Coast, 2005: та же колода и те же силы карт."},
    "chess": {"n": "Драконьи шахматы", "ic": "u-layers", "seats": (2, 2), "what": "Три доски: небо, земля, подземелье", "dice": "без костей", "back": True,
              "rules": ["Три доски 12 на 8. У каждого 42 фигуры. Золотые ходят первыми, цвета меняются каждую партию.", "Цель — мат королю. Рокировки нет.",
                        "Нажмите на фигуру: сайт покажет, куда она ходит и на каком уровне.", "Дракон бьёт с неба на землю, не сходя с места. Василиск замораживает чужую фигуру над собой.",
                        "Ничья: пат, трижды одна позиция, пятьдесят ходов без взятий или по согласию."],
              "src": "Правила Гэри Гайгэкса, журнал Dragon №100, 1985. Партия длинная, её можно отложить и доиграть."},
    "rats": {"n": "Крысиные бега", "ic": "u-run", "seats": (2, 8), "what": "Чья крыса прибежит первой", "dice": "к20 + Уход за животными", "back": True,
             "rules": ["Дорожка 480 футов. Крыса сама пробегает 80 за круг.", "Каждый круг погоняете: Сл 12. Справились — ещё 10 футов, с запасом в 5 — ещё 20. Нет — на столько же меньше.",
                       "Со второго круга кто-то бросает к8. 1–3: ничего. 4: у чьей-то крысы колет в боку. 5: сырная корка, стоит. 6–7: толпа подгоняет. 8: крыса рвётся из рук, Ловкость Сл 15, иначе дальше бежит без вас.",
                       "Финишировали разом — к20, у кого больше."],
             "src": "Улиточные бега из приключения «Дикая местность за Колдовским Светом». Числа те же, улитки заменены крысами: для крыс правил в книгах нет."},
    "shell": {"n": "Напёрстки", "ic": "u-eye", "seats": (2, 8), "what": "Уследить за горошиной", "dice": "к20: Ловкость рук против Внимательности",
              "rules": ["Ведущий прячет горошину и бросает Ловкость рук. На телевизоре крутятся напёрстки: можно следить глазами.", "Можно один раз бросить Внимательность. Больше, чем у ведущего, — вы точно знаете, где горошина.",
                        "Угадали — получаете вдвое от ставки, платит ведущий. Нет — ставка его.", "Честно в напёрстки играют редко. Подозреваете ведущего — обвините, пока банк не отдан."],
              "src": "Настоящие напёрстки: три стаканчика, горошина, выигрыш вдвое. Проверка — обычное состязание из Книги игрока."},
    "fist": {"n": "Кулачный круг", "ic": "u-combat", "seats": (2, 2), "what": "Пять раундов или нокаут", "dice": "к20 + Атлетика или Акробатика", "back": True,
             "rules": ["Пять раундов. В каждом оба выбирают, брать силой или ловкостью, и бросают. Больше — раунд ваш.", "20 на кости или перевес больше 5 — тяжёлый удар. Пропустивший бросает спасбросок Телосложения, Сл 15, иначе нокаут.",
                       "Нокаута нет — побеждает тот, кто взял три раунда.", "Поровну — раунд заново.", "Хиты в круге не тратятся."],
             "src": "Правила кулачных боёв Лу Андерса, Kobold Press. У Wizards боёв один на один нет: в «Руководстве Занатара» бои идут только между приключениями."},
}
DRINK_DC = 12
AIMS = (("Доска", 10), ("Кольцо", 15), ("Яблочко", 20))
OPTS = {"dice": 5, "wild": 1, "rolls": 3, "gambits": 0, "host": ""}
HANDS = ("старшая кость", "пара", "две пары", "тройка", "стрит", "фулл-хаус", "каре", "пять одинаковых")
OUT = {"fold": "пас", "bust": "перебор", "fell": "под столом", "lost": "проигрыш", "left": "вне игры", "caught": "пойман за руку", "miss": "промах", "mate": "мат", "yield": "сдача", "ko": "нокаут"}
# чем хитрят: (ключ проверки, как называется, что делает игрок, что это даёт)
CHEATS = {
    "liar": ("sleight", "Ловкость рук", "Повернуть кость", "Одну свою кость можно повернуть любой гранью"),
    "poker": ("sleight", "Ловкость рук", "Повернуть кость", "Одну свою кость можно повернуть любой гранью"),
    "twenty": ("sleight", "Ловкость рук", "Подтолкнуть кость", "Следующую кость можно сдвинуть на 1 или 2"),
    "arm": ("deception", "Обман", "Отвлечь соперника", "Следующий бросок с преимуществом"),
    "ante": ("sleight", "Ловкость рук", "Подсмотреть карты", "Можно один раз увидеть руку соперника"),
    "rats": ("sleight", "Ловкость рук", "Дать крысе перцу", "Следующий бросок с преимуществом"),
    "shell": ("sleight", "Ловкость рук", "Спрятать горошину", "Горошина окажется у ведущего в ладони, и не угадает никто"),
    "fist": ("sleight", "Ловкость рук", "Камень в перчатку", "Следующий бросок с преимуществом"),
    "drink": ("sleight", "Ловкость рук", "Вылить под стол", "Одну кружку можно не пить"),
    "knives": ("stealth", "Скрытность", "Заступить за черту", "Следующий бросок с преимуществом"),
}
WHISPERS = {"liar": "рука задержалась над костями", "poker": "рука задержалась над костями", "twenty": "палец будто задел кость", "arm": "локоть сошёл со своего места",
            "drink": "кружка опустела слишком быстро", "knives": "сапог стоял за чертой",
            "ante": "взгляд скользнул по чужим картам", "rats": "крыса чихнула, а в воздухе перец", "shell": "ладонь сжата, будто в ней что-то есть", "fist": "перчатка тяжелее, чем должна быть"}
TEMPERS = {
    "careful": ("Осторожный", "Рискует, только когда уверен. Долго думает, часто вздыхает."),
    "bold": ("Рисковый", "Повышает на пустом месте, смеётся, когда проигрывает."),
    "cold": ("Холодный", "Считает шансы и молчит. Уходит из-за стола в плюсе."),
    "sly": ("Хитрый", "Много говорит, следит за чужими руками, может схитрить сам."),
    "hot": ("Вспыльчивый", "После проигрыша играет злее и громче."),
    "simple": ("Простак", "Верит на слово и радуется каждой паре."),
}
MODS = (("str", "Сила"), ("ath", "Атлетика"), ("acr", "Акробатика"), ("con", "Телосложение"), ("thr", "Метание"), ("slt", "Ловкость рук"), ("dec", "Обман"), ("han", "Животные"), ("pas", "Внимательность"))
# готовые соперники: имя, характер, примета, деньги в медных, числа
FOLK = [
    {"id": "guido", "n": "Гвидо Монетка", "who": "шулер в чистых манжетах", "temper": "sly", "tell": "когда врёт, крутит перстень", "cash": 6000, "m": {"str": 0, "acr": 5, "han": 0, "ath": 0, "con": 1, "thr": 5, "slt": 7, "dec": 6, "pas": 14}},
    {"id": "marta", "n": "Старая Марта", "who": "вдова мельника, полвека за этим столом", "temper": "cold", "tell": "когда врёт, перестаёт вязать", "cash": 4000, "m": {"str": -1, "acr": 0, "han": 4, "ath": 0, "con": 3, "thr": 1, "slt": 2, "dec": 5, "pas": 16}},
    {"id": "bruno", "n": "Бруно Две Бочки", "who": "грузчик с пристани", "temper": "bold", "tell": "когда врёт, хлопает по столу", "cash": 1500, "m": {"str": 4, "acr": 0, "han": 1, "ath": 6, "con": 5, "thr": 2, "slt": 0, "dec": 0, "pas": 10}},
    {"id": "osvin", "n": "Освин", "who": "писарь, пришёл с жалованьем", "temper": "careful", "tell": "когда врёт, поправляет воротник", "cash": 9000, "m": {"str": -1, "acr": 1, "han": 1, "ath": -1, "con": 0, "thr": 1, "slt": 1, "dec": 1, "pas": 12}},
    {"id": "holt", "n": "Дядька Хольт", "who": "отставной наёмник", "temper": "hot", "tell": "когда врёт, говорит тише обычного", "cash": 3000, "m": {"str": 3, "acr": 2, "han": 2, "ath": 5, "con": 6, "thr": 5, "slt": 1, "dec": 2, "pas": 12}},
    {"id": "ket", "n": "Рыжая Кэт", "who": "бросает ножи на ярмарках", "temper": "simple", "tell": "когда врёт, первой тянется к кружке", "cash": 2500, "m": {"str": 1, "acr": 5, "han": 3, "ath": 1, "con": 2, "thr": 7, "slt": 4, "dec": 1, "pas": 11}},
]
FOLK_BY = {x["id"]: x for x in FOLK}
MAX_STAKE = 10 ** 6
MAX_RAISES = 3


def cash(cp):
    """Медные → «5 зм 2 см»."""
    out, left = [], int(cp)
    for name, v in (("зм", 100), ("см", 10), ("мм", 1)):
        n, left = divmod(left, v)
        if n:
            out.append(f"{n:,}".replace(",", "\u00a0") + "\u00a0" + name)
    return " ".join(out) or "0\u00a0мм"


def new_table(game="liar", stake=100):
    return {"game": game, "stake": stake, "opts": dict(OPTS), "tv": 1, "phase": "lobby", "party": 0, "seq": 0, "seats": [],
            "put": {}, "play": [], "back": {}, "out": {}, "banned": [], "turn": None, "n": 0, "round": 1, "g": {}, "feed": [], "res": None, "last": None,
            "asks": [], "hints": {}, "perk": {}, "tried": [], "sly": {}, "acc": None, "told": {}, "ops": []}


# ------------------------------------------------------------------ общее
def seat(t, k):
    return next((s for s in t["seats"] if s["k"] == k), None)


def alive(t):
    return [k for k in t["play"] if k not in t["out"]]


def after(t, k, pool):
    """Следующий по кругу после k из pool."""
    order = t["play"]
    i = order.index(k) if k in order else -1
    return next((x for x in order[i + 1:] + order[:i + 1] if x in pool), None)


def host_of(t, play, first):
    """Кто ведёт: выбранный Мастером, иначе НПС, иначе по очереди."""
    pick = t["opts"].get("host")
    if pick in play:
        return pick
    return next((k for k in play if seat(t, k)["t"] == "npc"), first)


def bank(t):
    return sum(t["put"].values())


def say(t, k, text, kind=""):
    """Строка «Хода партии»: имя подставляет тот, кто показывает, — у тайного героя оно разное для разных глаз."""
    t["seq"] += 1
    t["feed"] = (t["feed"] + [{"i": t["seq"], "k": k, "t": text, "s": kind}])[-12:]


def whisper(t, k, text, kind=""):
    t["seq"] += 1
    t["hints"][k] = (t["hints"].get(k, []) + [{"i": t["seq"], "t": text, "s": kind}])[-4:]


def number(f, name, lo, hi, what):
    try:
        v = int(str(f.get(name, "")).strip())
    except ValueError:
        raise Stop(f"{what}: впишите число от {lo} до {hi}.")
    if not lo <= v <= hi:
        raise Stop(f"{what}: от {lo} до {hi}.")
    return v


def dice_in(f, name, count, side=6):
    raw = [x for x in str(f.get(name) or "").split(",") if x.strip()]
    if len(raw) != count or any(not x.strip().isdigit() or not 1 <= int(x) <= side for x in raw):
        raise Stop(f"Впишите все кости: {count}.")
    return [int(x) for x in raw]


def my_turn(t, k):
    if t["turn"] != k:
        raise Stop("Сейчас не этот ход.")


def split_pot(put, ranks, banned=()):
    """Банк по слоям: кто положил меньше других, претендует только на свою часть. ranks — группы от лучшей к худшей.
    Поровну не делится — лишние медяки первым по списку. Претендентов на слой нет — он возвращается положившим."""
    pay, prev = {}, 0
    for level in sorted({v for v in put.values() if v > 0}):
        inside = [k for k in put if put[k] >= level]
        amount, prev = (level - prev) * len(inside), level
        win = next((w for w in ([k for k in grp if k in inside and k not in banned] for grp in ranks) if w), None)
        win = win or [k for k in inside if k not in banned] or inside
        share, rest = divmod(amount, len(win))
        for i, k in enumerate(win):
            pay[k] = pay.get(k, 0) + share + (1 if i < rest else 0)
    return {k: v for k, v in pay.items() if v}


def with_backers(t, ranks):
    """Зритель делит место с тем, на кого поставил."""
    return [[x for k in grp for x in [k] + [b for b, on in t["back"].items() if on == k]] for grp in ranks]


def finish(t, ranks):
    """Партия сыграна: кто выиграл и кому сколько. Деньги пока в банке — их отдаёт settle()."""
    t["phase"], t["turn"] = "over", None
    t["n"] += 1
    recount(t, ranks)


def recount(t, ranks):
    good = [g for g in ([k for k in grp if k not in t["banned"]] for grp in ranks) if g]
    own = getattr(PLAY[t["game"]], "pay", None)          # фишки и напёрстки считают выигрыш по-своему
    t["res"] = {"ranks": ranks, "win": good[0] if good else [], "pay": own(t, good) if own and good else split_pot(t["put"], with_backers(t, ranks), t["banned"])}
    if t["res"]["win"]:
        say(t, t["res"]["win"][0] if len(t["res"]["win"]) == 1 else None, "победа" if len(t["res"]["win"]) == 1 else "Ничья: банк поровну", "win")


def fallen(t):
    """Выбывшие от последнего к первому: если победителя поймали, банк достаётся следующему."""
    return [[k] for k in reversed(list(t["out"])) if t["out"][k] not in ("left", "caught")]


def last_standing(t):
    """Остался один (или никого) — партия кончена."""
    live = alive(t)
    if len(live) > 1:
        return False
    finish(t, ([live] if live else []) + fallen(t))
    return True


# ------------------------------------------------------------------ партия
def start(t, ctx):
    spec = GAMES[t["game"]]
    if t["phase"] != "lobby":
        raise Stop("Партия уже идёт.")
    keys = {s["k"] for s in t["seats"]}
    back = {s["k"]: s["on"] for s in t["seats"] if s.get("on") in keys and spec.get("back")}
    play = [s["k"] for s in t["seats"] if s["k"] not in back and not (spec.get("back") and s.get("on"))]       # on: "" играет, "-" смотрит, иначе ставит на
    lo, hi = spec["seats"]
    if len(play) < lo:
        raise Stop("Нужно хотя бы двое играющих.")
    if len(play) > hi:
        raise Stop("Здесь играют двое. Остальные могут поставить на одного из них." if hi == 2 else f"За столом помещается {hi}.")
    if any(on in back for on in back.values()):
        raise Stop("Зритель поставил на зрителя. Пусть выберет участника.")
    first, rule = play[t["party"] % len(play)], PLAY[t["game"]]
    cost = {k: rule.cost(t, k, play, first) if hasattr(rule, "cost") else t["stake"] for k in play + list(back)}
    short = [k for k in cost if ctx.purse(k) < cost[k]]
    if short:
        raise Stop("Не хватает на ставку: " + ", ".join(ctx.name(k) for k in short) + ".")
    t.update(phase="play", party=t["party"] + 1, play=play, back=back, put={}, out={}, banned=[], n=t["n"] + 1, round=1, feed=[], res=None, asks=[], hints={}, perk={}, tried=[], sly={}, acc=None)
    for k in play + list(back):
        if cost[k]:
            ctx.take(k, cost[k])
        t["put"][k] = cost[k]
    t["turn"] = None
    t["g"] = rule.begin(t, first)
    say(t, None, f"Партия {t['party']}. " + (f"Банк {cash(bank(t))}" if t["stake"] else "Играют на интерес"), "start")


def act(t, k, a, f, ctx, gm=False):
    """Ход места k: a — действие игры, f — поля формы."""
    if t["phase"] != "play":
        raise Stop("Партия не идёт.")
    if k not in t["play"] or k in t["out"]:
        raise Stop("Это место сейчас не играет.")
    PLAY[t["game"]].act(t, k, a, f, ctx, gm)
    t["n"] += 1


def leave(t, k, why="left"):
    """Встать из-за стола, пас, поимка. Ставка остаётся в банке."""
    if why == "caught" and k not in t["banned"]:
        t["banned"].append(k)
    if t["phase"] == "over":
        if why == "caught":
            t["out"][k] = why
            recount(t, t["res"]["ranks"])
        return
    if t["phase"] != "play":
        return
    if k in t["back"]:
        t["banned"] = list(dict.fromkeys(t["banned"] + [k]))        # ушедший зритель выигрыша не ждёт
        return
    if k not in t["play"] or k in t["out"]:
        return
    was = t["turn"] == k
    t["out"][k] = why
    t["n"] += 1
    if not last_standing(t):
        PLAY[t["game"]].left(t, k, was)


def close_party(t):
    """Стол снова собирается: места, счёт и деньги НПС остаются."""
    t.update(phase="lobby", put={}, play=[], back={}, out={}, banned=[], turn=None, g={}, res=None, asks=[], perk={}, tried=[], sly={}, acc=None, n=t["n"] + 1, hints={})


def settle(t, ctx):
    """Отдать банк. Возвращает, кому сколько."""
    if t["phase"] != "over":
        raise Stop("Банк уже отдан.")
    pay, put = t["res"]["pay"], t["put"]
    for k, cp in pay.items():
        ctx.give(k, cp)
    for k in put:
        s = seat(t, k)
        if s:
            s["net"] = s.get("net", 0) + pay.get(k, 0) - put[k]
    t["last"] = {"game": t["game"], "win": t["res"]["win"], "pay": pay, "bank": bank(t), "party": t["party"], "shown": {k: ctx.public(k) for k in put}}
    close_party(t)
    return pay


def refund(t, ctx):
    """Партия не доиграна: каждому то, что он положил."""
    if t["phase"] == "lobby":
        raise Stop("Партия не идёт.")
    back = {k: v for k, v in t["put"].items() if v}
    for k, cp in back.items():
        ctx.give(k, cp)
    close_party(t)
    return back


# ------------------------------------------------------------------ игры
class Liar:
    """Лжец. stage: roll — вписывают кости, bid — называют, show — ладони подняты. left — сколько костей у кого осталось."""
    @staticmethod
    def begin(t, first):
        return {"stage": "roll", "dice": {}, "bid": None, "left": dict.fromkeys(t["play"], t["opts"]["dice"]), "show": None, "first": first}

    @staticmethod
    def ready(t):
        g = t["g"]
        if all(k in g["dice"] for k in alive(t)):
            g["stage"] = "bid"
            t["turn"] = g["first"] if g["first"] in alive(t) else after(t, g["first"], alive(t))

    @staticmethod
    def total(t):
        return sum(t["g"]["left"][k] for k in alive(t))

    @staticmethod
    def fits(t, d, face):
        """Засчитывается ли кость d за грань face: единица сходит за любую."""
        return d == face or bool(t["opts"].get("wild")) and d == 1

    @classmethod
    def act(cls, t, k, a, f, ctx, gm):
        g = t["g"]
        if a == "dice":
            if g["stage"] != "roll" and not (gm and g["stage"] == "bid"):
                raise Stop("Кости уже под ладонями.")
            new = k not in g["dice"]
            g["dice"][k] = dice_in(f, "dice", g["left"][k])
            if new:
                say(t, k, "кости под ладонью", "cup")
            if g["stage"] == "roll":
                cls.ready(t)
        elif a == "swap":
            swap_die(t, k, f)
        elif a == "bid":
            if g["stage"] != "bid":
                raise Stop("Сначала все вписывают кости.")
            my_turn(t, k)
            n, face, old = number(f, "count", 1, cls.total(t), "Сколько костей"), number(f, "face", 1, 6, "Грань"), g["bid"]
            if old and not (n > old["n"] or n == old["n"] and face > old["f"]):
                raise Stop("Нужно назвать больше: ещё кость или грань выше.")
            g["bid"] = {"n": n, "f": face, "by": k}
            say(t, k, f"не меньше {n} × {face}", "bid")
            t["turn"] = after(t, k, alive(t))
        elif a == "doubt":
            my_turn(t, k)
            bid = g["bid"]
            if g["stage"] != "bid" or not bid:
                raise Stop("Ещё никто ничего не назвал.")
            got = sum(cls.fits(t, d, bid["f"]) for x in alive(t) for d in g["dice"][x])
            loser = k if got >= bid["n"] else bid["by"]
            g["show"] = dict(bid, got=got, loser=loser, doubt=k, dice={x: g["dice"][x] for x in alive(t)}, wild=bool(t["opts"].get("wild")))
            g["left"][loser] -= 1
            g["stage"], t["turn"] = "show", None
            say(t, k, f"«Не верю». На столе {got} × {bid['f']}", "doubt")
            say(t, loser, "теряет кость", "miss")
            g["first"] = loser
            if not g["left"][loser]:
                t["out"][loser] = "lost"
                last_standing(t)
        elif a == "next":
            if g["stage"] != "show":
                raise Stop("Новые кости уже бросают.")
            g.update(stage="roll", dice={}, bid=None, show=None)
            t["round"] += 1
        else:
            raise Stop("Такого хода в этой игре нет.")

    @classmethod
    def left(cls, t, k, was):
        g = t["g"]
        g["dice"].pop(k, None)
        if g["stage"] == "roll":
            cls.ready(t)
        elif g["stage"] == "bid":
            if g["bid"] and g["bid"]["by"] == k:
                g["bid"] = None
            if was:
                t["turn"] = after(t, k, alive(t))
            if g["bid"] and g["bid"]["n"] > cls.total(t) and t["turn"] == g["bid"]["by"]:
                g["bid"] = None

    @staticmethod
    def waits(t):
        g = t["g"]
        return [k for k in alive(t) if k not in g["dice"]] if g["stage"] == "roll" else [t["turn"]] if g["stage"] == "bid" else []

    @classmethod
    def pub(cls, t):
        g = t["g"]
        return {"stage": g["stage"], "in": [k for k in alive(t) if k in g["dice"]], "bid": g["bid"], "total": cls.total(t), "left": g["left"], "wild": bool(t["opts"].get("wild")), "show": g["show"]}


def swap_die(t, k, f):
    """Удачная хитрость: повернуть одну свою кость."""
    g = t["g"]
    if not t["perk"].get(k):
        raise Stop("Сейчас повернуть кость нельзя.")
    if k not in g["dice"] or g["stage"] == "show":
        raise Stop("Сначала впишите кости.")
    i, v = number(f, "i", 0, len(g["dice"][k]) - 1, "Кость"), number(f, "face", 1, 6, "Грань")
    g["dice"][k][i] = v
    t["perk"].pop(k)


def hand(dice):
    """Рука покера: (старшинство, по чему сравнивать). Единица — туз, она старше шестёрки."""
    dice = [7 if v == 1 else v for v in dice]
    cnt = sorted(((dice.count(v), v) for v in set(dice)), reverse=True)
    shape, vals = [c for c, _ in cnt], [v for _, v in cnt]
    if shape[0] == 5:
        rank = 7
    elif shape[0] == 4:
        rank = 6
    elif shape[:2] == [3, 2]:
        rank = 5
    elif len(vals) == 5 and max(vals) - min(vals) == 4:
        rank = 4
    elif shape[0] == 3:
        rank = 3
    elif shape[:2] == [2, 2]:
        rank = 2
    else:
        rank = 1 if shape[0] == 2 else 0
    return rank, vals


class Poker:
    """Покер на костях. stage: roll → bet → (swap → bet) по числу перебросов → show. lap — который круг ставок."""
    @staticmethod
    def begin(t, first):
        return {"stage": "roll", "lap": 0, "dice": {}, "to": t["stake"], "acted": [], "ups": 0, "swap": {}, "show": None, "first": first}

    @staticmethod
    def owes(t, ctx):
        """Кому ещё отвечать в этом круге ставок."""
        g = t["g"]
        return [k for k in alive(t) if ctx.purse(k) > 0 and (k not in g["acted"] or t["put"][k] < g["to"])]

    @classmethod
    def bets(cls, t, ctx):
        g = t["g"]
        g.update(stage="bet", lap=g["lap"] + 1, acted=[], ups=0)
        live = alive(t)
        rich = [k for k in live if ctx.purse(k) > 0]
        if not t["stake"] or len(rich) < 2:          # на интерес или торговаться уже не с кем
            return cls.onward(t, ctx)
        t["turn"] = g["first"] if g["first"] in rich else after(t, g["first"], rich)

    @classmethod
    def onward(cls, t, ctx):
        g = t["g"]
        t["turn"] = None
        if g["lap"] < t["opts"].get("rolls", 3):
            g.update(stage="swap", swap={})
            t["round"] += 1
        else:
            cls.show(t)

    @staticmethod
    def show(t):
        g, live = t["g"], alive(t)
        g["stage"] = "show"
        g["show"] = {k: {"dice": g["dice"][k], "name": HANDS[hand(g["dice"][k])[0]]} for k in live}
        best = sorted({tuple([hand(g["dice"][k])[0]] + hand(g["dice"][k])[1]) for k in live}, reverse=True)
        finish(t, [[k for k in live if tuple([hand(g["dice"][k])[0]] + hand(g["dice"][k])[1]) == b] for b in best] + fallen(t))

    @classmethod
    def act(cls, t, k, a, f, ctx, gm):
        g = t["g"]
        if a == "dice":
            if g["stage"] != "roll" and not (gm and g["stage"] in ("bet", "swap")):
                raise Stop("Кости уже под ладонями.")
            new = k not in g["dice"]
            g["dice"][k] = dice_in(f, "dice", 5)
            if new:
                say(t, k, "кости под ладонью", "cup")
            if g["stage"] == "roll" and all(x in g["dice"] for x in alive(t)):
                cls.bets(t, ctx)
        elif a == "swap":
            swap_die(t, k, f)
        elif a == "reroll":
            if g["stage"] != "swap" or k in g["swap"]:
                raise Stop("Переброс уже был." if k in g["swap"] else "Перебрасывают после круга ставок.")
            idx = [int(x) for x in str(f.get("idx") or "").split(",") if x.strip().isdigit()]
            if len(set(idx)) != len(idx) or any(not 0 <= i < 5 for i in idx):
                raise Stop("Выберите кости для переброса.")
            for i, v in zip(idx, dice_in(f, "dice", len(idx)) if idx else []):
                g["dice"][k][i] = v
            g["swap"][k] = len(idx)
            say(t, k, f"переброс: {len(idx)}" if idx else "без переброса", "swap")
            if all(x in g["swap"] for x in alive(t)):
                cls.bets(t, ctx)
        elif a in ("call", "raise", "fold"):
            if g["stage"] != "bet":
                raise Stop("Сейчас не круг ставок.")
            my_turn(t, k)
            if a == "fold":
                t["out"][k] = "fold"
                say(t, k, "пас", "fold")
                if last_standing(t):
                    return
            else:
                owe, have = g["to"] - t["put"][k], ctx.purse(k)
                if a == "raise":
                    if g["ups"] >= MAX_RAISES:
                        raise Stop("Больше в этом круге не поднимают.")
                    if have < owe + t["stake"]:
                        raise Stop("Не хватает монет, чтобы поднять.")
                    owe += t["stake"]
                    g["to"] += t["stake"]
                    g["ups"] += 1
                    g["acted"] = []
                pay = min(owe, have)
                if pay:
                    ctx.take(k, pay)
                    t["put"][k] += pay
                say(t, k, f"поднимает до {cash(g['to'])}" if a == "raise" else f"кладёт всё, {cash(pay)}" if pay < owe else f"уравнивает, {cash(pay)}" if pay else "дальше", "coin" if pay else "")
                g["acted"].append(k)
            owes = cls.owes(t, ctx)
            if owes:
                t["turn"] = after(t, k, owes)
            else:
                cls.onward(t, ctx)
        else:
            raise Stop("Такого хода в этой игре нет.")

    @classmethod
    def left(cls, t, k, was):
        g, live = t["g"], alive(t)
        g["dice"].pop(k, None)
        if g["stage"] == "roll" and all(x in g["dice"] for x in live):
            cls.bets(t, CTX(t))
        elif g["stage"] == "swap" and all(x in g["swap"] for x in live):
            cls.bets(t, CTX(t))
        elif was:
            owes = cls.owes(t, CTX(t))
            if owes:
                t["turn"] = after(t, k, owes)
            else:
                cls.onward(t, CTX(t))

    @staticmethod
    def waits(t):
        g = t["g"]
        return [k for k in alive(t) if k not in g[{"roll": "dice", "swap": "swap"}[g["stage"]]]] if g["stage"] in ("roll", "swap") else [t["turn"]] if t["turn"] else []

    @staticmethod
    def pub(t):
        g = t["g"]
        return {"stage": g["stage"], "lap": g["lap"], "laps": t["opts"].get("rolls", 3), "in": [k for k in alive(t) if k in g["dice"]], "to": g["to"], "ups": g["ups"], "swap": g["swap"], "show": g["show"], "max": MAX_RAISES}


class Twenty:
    """Двадцать одно («Кости Балдура»). stage: deal — все бросают 3к6, turn — по одному, пока не скажут «хватит». Ведущий ходит последним."""
    @staticmethod
    def begin(t, first):
        host = host_of(t, t["play"], first)
        return {"stage": "deal", "host": host, "sum": dict.fromkeys(t["play"], 0), "rolls": {k: [] for k in t["play"]}, "done": []}

    @classmethod
    def act(cls, t, k, a, f, ctx, gm):
        g = t["g"]
        if a == "dice":
            if g["stage"] != "deal" or g["rolls"][k]:
                raise Stop("Первые кости уже на столе.")
            g["rolls"][k] = dice_in(f, "dice", 3)
            g["sum"][k] = sum(g["rolls"][k])
            say(t, k, f"на столе {g['sum'][k]}", "roll")
            return cls.check(t)
        if g["stage"] != "turn":
            raise Stop("Сначала все бросают по 3к6.")
        my_turn(t, k)
        if a == "roll":
            v = number(f, "val", 1, 6, "На к6")
            shift = number(f, "shift", -2, 2, "Сдвиг") if t["perk"].get(k) and str(f.get("shift") or "").strip() else 0
            if shift:
                v = max(1, min(6, v + shift))
                t["perk"].pop(k)
            g["rolls"][k].append(v)
            g["sum"][k] += v
            s = g["sum"][k]
            say(t, k, f"ещё {v}, всего {s}", "roll")
            if s > 21:
                t["out"][k] = "bust"
                say(t, k, "перебор", "bust")
                if last_standing(t):
                    return
            elif s == 21:
                g["done"].append(k)
                say(t, k, "ровно 21", "best")
            else:
                return
        elif a == "stop":
            g["done"].append(k)
            say(t, k, f"хватит, {g['sum'][k]}", "stop")
        else:
            raise Stop("Такого хода в этой игре нет.")
        cls.onward(t, k)

    @classmethod
    def check(cls, t):
        g = t["g"]
        if g["stage"] == "deal" and all(g["rolls"][x] for x in alive(t)):
            g["stage"] = "turn"
            cls.onward(t, g["host"])

    @staticmethod
    def onward(t, k):
        g = t["g"]
        pool = [x for x in alive(t) if x not in g["done"]]
        if pool:
            t["turn"] = after(t, k, [x for x in pool if x != g["host"]] or pool)
        else:
            live = alive(t)
            finish(t, [[k for k in live if g["sum"][k] == s] for s in sorted({g["sum"][k] for k in live}, reverse=True)] + fallen(t))

    @classmethod
    def left(cls, t, k, was):
        if t["g"]["stage"] == "deal":
            cls.check(t)
        elif was or all(x in t["g"]["done"] for x in alive(t)):
            cls.onward(t, k)

    @staticmethod
    def waits(t):
        return [k for k in alive(t) if not t["g"]["rolls"][k]] if t["g"]["stage"] == "deal" else [t["turn"]] if t["turn"] else []

    @staticmethod
    def pub(t):
        return t["g"]


class Arm:
    """Армрестлинг: каждый бросает против 10 + Сила соперника; решает круг, где справился ровно один. lean — чья рука тяжелее, только для рисунка."""
    @staticmethod
    def begin(t, first):
        return {"in": {}, "last": None, "lean": 0, "dc": {}}

    @staticmethod
    def act(t, k, a, f, ctx, gm):
        g = t["g"]
        if a != "push":
            raise Stop("Такого хода в этой игре нет.")
        if k in g["in"]:
            raise Stop("Бросок уже есть, ждём соперника.")
        raw = number(f, "raw", 1, 20, "На к20")
        foe = after(t, k, alive(t))
        dc = 10 + ctx.mods(foe)["str"]
        g["in"][k] = {"raw": raw, "sum": raw + ctx.mods(k)["ath"], "dc": dc}
        t["perk"].pop(k, None)
        if len(g["in"]) < 2:
            return
        x, y = t["play"]
        got = g["in"]
        for v in got.values():
            v["ok"] = v["sum"] >= v["dc"]
        win = None if got[x]["ok"] == got[y]["ok"] else x if got[x]["ok"] else y
        edge = (got[x]["sum"] - got[x]["dc"]) - (got[y]["sum"] - got[y]["dc"])
        g["lean"] = 3 if win == x else -3 if win == y else (edge > 0) - (edge < 0)
        g["last"], g["in"] = {"by": got, "win": win}, {}
        t["round"] += 1
        if win:
            say(t, win, "дожимает", "push")
            t["out"][y if win == x else x] = "lost"
            last_standing(t)
        else:
            say(t, None, "Оба держат. Ещё раз" if got[x]["ok"] else "Оба сдают. Ещё раз", "push")

    @staticmethod
    def left(t, k, was):
        last_standing(t)

    @staticmethod
    def waits(t):
        return [k for k in alive(t) if k not in t["g"]["in"]]

    @staticmethod
    def pub(t):
        g = t["g"]
        return {"in": list(g["in"]), "last": g["last"], "lean": g["lean"]}

    @staticmethod
    def own(t, k):
        return {"in": t["g"]["in"].get(k)}


class Drink:
    """Кто кого перепьёт: каждый круг по кружке, спасбросок Телосложения против 12. mugs — сколько кто выпил."""
    @staticmethod
    def begin(t, first):
        return {"in": {}, "mugs": dict.fromkeys(t["play"], 0), "last": None}

    @classmethod
    def act(cls, t, k, a, f, ctx, gm):
        g = t["g"]
        if a != "save":
            raise Stop("Такого хода в этой игре нет.")
        if k in g["in"]:
            raise Stop("Кружка уже пуста.")
        if f.get("spill"):
            if not t["perk"].pop(k, None):
                raise Stop("Вылить сейчас нельзя.")
            g["in"][k] = {"raw": 0, "sum": DRINK_DC}
        else:
            raw = number(f, "raw", 1, 20, "На к20")
            g["in"][k] = {"raw": raw, "sum": raw + ctx.mods(k)["con"]}
        cls.check(t)

    @staticmethod
    def check(t):
        g, live = t["g"], alive(t)
        if any(k not in g["in"] for k in live):
            return
        got, down = {}, []
        for k in live:
            v = g["in"][k]["sum"]
            got[k] = {"sum": v, "ok": v >= DRINK_DC}
            if v >= DRINK_DC:
                g["mugs"][k] += 1
                say(t, k, f"{v} против {DRINK_DC}: кружка пуста", "pour")
            else:
                down.append(k)
                say(t, k, f"{v} против {DRINK_DC}: под столом", "fell")
        g["last"], g["in"] = {"by": got, "round": t["round"]}, {}
        before = fallen(t)
        for k in down:
            t["out"][k] = "fell"
        rest = alive(t)
        if len(rest) <= 1:
            finish(t, ([rest] if rest else []) + ([down] if down else []) + before)
            return
        t["round"] += 1

    @classmethod
    def left(cls, t, k, was):
        t["g"]["in"].pop(k, None)
        cls.check(t)

    @staticmethod
    def waits(t):
        return [k for k in alive(t) if k not in t["g"]["in"]]

    @staticmethod
    def pub(t):
        g = t["g"]
        return {"in": list(g["in"]), "mugs": g["mugs"], "last": g["last"], "dc": DRINK_DC}

    @staticmethod
    def own(t, k):
        return {"in": t["g"]["in"].get(k)}


class Knives:
    """Ножи в стену: круг за кругом мишень меньше, промах — выбыл. lvl — которая мишень, hits — все броски места."""
    @staticmethod
    def begin(t, first):
        t["turn"] = first
        return {"lvl": 0, "hits": {k: [] for k in t["play"]}, "thrown": [], "good": [], "first": first}

    @classmethod
    def act(cls, t, k, a, f, ctx, gm):
        g = t["g"]
        my_turn(t, k)
        if a != "throw":
            raise Stop("Такого хода в этой игре нет.")
        raw = number(f, "raw", 1, 20, "На к20")
        t["perk"].pop(k, None)
        name, ac = AIMS[g["lvl"]]
        total = raw + ctx.mods(k)["thr"]
        hit = raw == 20 or raw != 1 and total >= ac
        g["hits"][k].append({"lvl": g["lvl"], "sum": total, "ok": hit})
        g["thrown"].append(k)
        if hit:
            g["good"].append(k)
        say(t, k, f"{name.lower()}, {total} против {ac}: " + ("попадание" if hit else "мимо"), "hit" if hit else "wide")
        cls.onward(t, k)

    @staticmethod
    def onward(t, k):
        g, live = t["g"], alive(t)
        left = [x for x in live if x not in g["thrown"]]
        if left:
            t["turn"] = after(t, k, left)
            return
        good = [x for x in g["good"] if x in live]
        g["thrown"], g["good"] = [], []
        if good:
            for x in live:
                if x not in good:
                    t["out"][x] = "miss"
            if last_standing(t):
                return
            g["lvl"] = min(g["lvl"] + 1, len(AIMS) - 1)
        else:
            say(t, None, "Мимо все. Этот круг заново", "extra")
        t["round"] += 1
        live = alive(t)
        t["turn"] = g["first"] if g["first"] in live else after(t, g["first"], live)

    @classmethod
    def left(cls, t, k, was):
        if was or not [x for x in alive(t) if x not in t["g"]["thrown"]]:
            cls.onward(t, k)

    @staticmethod
    def waits(t):
        return [t["turn"]] if t["turn"] else []

    @staticmethod
    def pub(t):
        g = t["g"]
        return {"lvl": g["lvl"], "hits": g["hits"], "good": g["good"], "thrown": g["thrown"]}


PLAY = {"liar": Liar, "poker": Poker, "twenty": Twenty, "arm": Arm, "drink": Drink, "knives": Knives}          # остальные — в конце модуля
_ctx = []


def CTX(t):
    """Кошельки для left(): он зовётся и из leave(), где ctx не передают. Ставит его use()."""
    return _ctx[-1]


class use:
    """with use(ctx): — все действия со столом идут внутри."""
    def __init__(self, ctx):
        self.ctx = ctx

    def __enter__(self):
        _ctx.append(self.ctx)
        return self.ctx

    def __exit__(self, *_):
        _ctx.pop()


# ------------------------------------------------------------------ хитрости, шёпот, обвинения
def can_cheat(t, k):
    """В шахматах всё на виду; в напёрстках хитрит только ведущий."""
    return t["game"] in CHEATS and (t["game"] != "shell" or t["g"].get("host") == k)


def cheat_ask(t, k, f, ctx):
    """Игрок просит схитрить. Решает Мастер (answer)."""
    if t["phase"] != "play" or k not in t["play"] or k in t["out"]:
        raise Stop("Схитрить можно, только пока играете.")
    if not can_cheat(t, k):
        raise Stop("В этой игре хитрить нечем.")
    if k in t["tried"]:
        raise Stop("В этой партии вы уже пробовали.")
    raw = number(f, "raw", 1, 20, "На к20")
    skill, name, _, _ = CHEATS[t["game"]]
    t["tried"].append(k)
    t["seq"] += 1
    t["asks"].append({"i": t["seq"], "k": k, "kind": "cheat", "skill": name, "sum": raw + ctx.mods(k)[skill]})


def read_ask(t, k, f, ctx):
    """«Присмотреться» к НПС: Проницательность против его Обмана."""
    s = seat(t, f.get("to"))
    if s is None or s["t"] != "npc":
        raise Stop("Выберите, к кому присмотреться.")
    if seat(t, k) is None:
        raise Stop("Сначала сядьте за стол.")
    if any(x["k"] == k and x["kind"] == "read" for x in t["asks"]):
        raise Stop("Мастер ещё не ответил.")
    if s["k"] in t["told"].get(k, {}):
        raise Stop("К этому сопернику вы уже присматривались.")
    raw = number(f, "raw", 1, 20, "На к20")
    t["seq"] += 1
    t["asks"].append({"i": t["seq"], "k": k, "kind": "read", "to": s["k"], "skill": "Проницательность", "sum": raw + ctx.mods(k)["insight"]})


def answer(t, i, v):
    """Ответ Мастера на просьбу: ok | no | caught."""
    ask = next((x for x in t["asks"] if x["i"] == i), None)
    if ask is None:
        raise Stop("На эту просьбу вы уже ответили.")
    t["asks"].remove(ask)
    k = ask["k"]
    if ask["kind"] == "read":
        t["told"].setdefault(k, {})[ask["to"]] = seat(t, ask["to"])["tell"] if v == "ok" and seat(t, ask["to"]) else ""
        whisper(t, k, "Вы разгадали соперника: примета под его именем." if v == "ok" else "Ничего особенного вы не заметили.", "read")
    elif v == "ok":
        t["perk"][k] = 1
        t["sly"][k] = t["sly"].get(k, 0) + 1
        whisper(t, k, "Сошло с рук. " + CHEATS[t["game"]][3] + ".", "ok")
    elif v == "caught":
        say(t, k, OUT["caught"], "caught")
        leave(t, k, "caught")
    else:
        whisper(t, k, "Не вышло: пришлось убрать руку.", "no")


def npc_cheat(t, k, f, ctx):
    """Мастер: НПС хитрит. Удача записана, кто из героев заметил бы — видно во view(gm)."""
    s = seat(t, k)
    if s is None or s["t"] != "npc" or t["phase"] != "play" or k not in alive(t):
        raise Stop("Этот соперник сейчас не играет.")
    if not can_cheat(t, k):
        raise Stop("В этой игре хитрить нечем.")
    raw = number(f, "raw", 1, 20, "На к20")
    m = ctx.mods(k)
    total = raw + m[CHEATS[t["game"]][0]]
    t["sly"][k] = t["sly"].get(k, 0) + 1
    t["perk"][k] = 1
    s["slysum"] = total
    s["slyparty"] = t["party"]


def accuse(t, k, to):
    if t["phase"] == "lobby":
        raise Stop("Партия уже кончилась.")
    if t["acc"]:
        raise Stop("За столом уже идёт разбирательство.")
    if to == k or to not in t["play"] or t["out"].get(to) in ("left", "caught"):
        raise Stop("Выберите, кого обвинить.")
    t["acc"] = {"by": k, "to": to}
    say(t, k, "обвиняет в жульничестве", "accuse")


def verdict(t, guilty):
    if not t["acc"]:
        raise Stop("Никого не обвиняют.")
    to, t["acc"] = t["acc"]["to"], None
    if guilty:
        say(t, to, OUT["caught"], "caught")
        leave(t, to, "caught")
    else:
        say(t, to, "честная игра", "clear")


# ------------------------------------------------------------------ совет за НПС
def chance(need, dice, p=1 / 6):
    """Шанс, что среди dice чужих костей не меньше need нужных; p — шанс одной кости (с единицами за любую грань — 1/3)."""
    return 1.0 if need <= 0 else sum(comb(dice, i) * p ** i * (1 - p) ** (dice - i) for i in range(need, dice + 1)) if need <= dice else 0.0


def advise(t, k, purse):
    """Как сходил бы этот НПС: (слова, действие для кнопки «Сделать так» или None). Видит только свои кости и общее."""
    s, g = seat(t, k), t["g"]
    temper, hot = s["temper"], s["temper"] == "hot" and s.get("net", 0) < 0
    bold = {"careful": 0, "cold": 1, "simple": 1, "sly": 2, "hot": 3 if hot else 1, "bold": 3}[temper]
    if t["phase"] != "play" or k not in PLAY[t["game"]].waits(t):
        return None
    if t["game"] == "liar":
        if g["stage"] != "bid":
            return None
        mine, total, bid = g["dice"][k], Liar.total(t), g["bid"]
        other = total - len(mine)

        def have(face):
            return sum(Liar.fits(t, d, face) for d in mine)

        def odds(n, face):
            return chance(n - have(face), other, 1 / 3 if t["opts"].get("wild") and face != 1 else 1 / 6)
        if bid:
            p = odds(bid["n"], bid["f"])
            if p < (.42, .34, .27, .18)[bold] or bid["n"] >= total and bid["f"] == 6:
                return f"Не поверит: шанс, что столько есть, {round(p * 100)}%", {"a": "doubt"}
        picks = [(n, f) for n in range(bid["n"] if bid else 1, min(total, (bid["n"] if bid else 1) + 1) + 1) for f in range(1, 7) if not bid or n > bid["n"] or f > bid["f"]]
        best = max(picks, key=lambda x: (min(odds(*x), (1, .8, .6, .45)[bold]), x[0], have(x[1]), x[1]))
        real = odds(*best)
        return f"Назовёт {best[0]} × {best[1]}" + (", это блеф" if real < .4 else ""), {"a": "bid", "count": best[0], "face": best[1]}
    if t["game"] == "poker":
        if g["stage"] == "swap":
            dice, rank = g["dice"][k], hand(g["dice"][k])[0]
            keep = [i for i, v in enumerate(dice) if dice.count(v) > 1] if rank not in (4, 5, 7) else list(range(5))
            idx = [i for i in range(5) if i not in keep]
            return ("Перебросит: " + ", ".join(str(dice[i]) for i in idx) if idx else "Оставит всё как есть"), {"a": "reroll", "idx": idx}
        if g["stage"] != "bet":
            return None
        rank, owe = hand(g["dice"][k])[0], g["to"] - t["put"][k]
        if g["ups"] < MAX_RAISES and purse >= owe + t["stake"] and rank >= (5, 3, 3, 1)[bold]:
            return f"Поднимет: у него {HANDS[rank]}", {"a": "raise"}
        if owe and rank <= (1, 0, 0, -1)[bold] and (g["lap"] > 1 or bold == 0):
            return f"Пас: у него {HANDS[rank]}", {"a": "fold"}
        return ("Уравняет" if owe else "Скажет «дальше»") + f": у него {HANDS[rank]}", {"a": "call"}
    if t["game"] == "twenty":
        if g["stage"] == "deal":
            return None
        s_, best = g["sum"][k], max([g["sum"][x] for x in alive(t) if x != k and (x in g["done"] or k == g["host"])] or [0])
        if s_ >= (15, 16, 17, 18)[bold] and s_ >= best or s_ > best and k == g["host"]:
            return f"Хватит, {s_}", {"a": "stop"}
        return "Ещё одну к6", {"a": "roll"}
    own = getattr(PLAY[t["game"]], "advise", None)
    return own(t, k, bold) if own else None


# ------------------------------------------------------------------ глазами смотрящего
def view(t, mine=(), gm=False):
    """Общее всем плюс своё: mine — места этого игрока, gm — всё. Имена, портреты и деньги добавляет сайт."""
    out = {"game": t["game"], "stake": t["stake"], "opts": t["opts"], "phase": t["phase"], "party": t["party"], "round": t["round"], "n": t["n"], "turn": t["turn"], "play": t["play"], "back": t["back"],
           "bank": bank(t), "put": t["put"], "out": t["out"], "feed": t["feed"], "acc": t["acc"], "g": PLAY[t["game"]].pub(t) if t["phase"] != "lobby" else None,
           "waits": PLAY[t["game"]].waits(t) if t["phase"] == "play" else [], "res": {"win": t["res"]["win"], "pay": t["res"]["pay"]} if t["res"] else None, "last": t["last"] and {k: v for k, v in t["last"].items()}}
    keys = [s["k"] for s in t["seats"]] if gm else [k for k in mine if seat(t, k)]
    dice = t["g"].get("dice", {}) if t["phase"] != "lobby" else {}
    own = getattr(PLAY[t["game"]], "own", None) if t["phase"] != "lobby" else None
    out["own"] = {k: {"dice": dice.get(k), "perk": bool(t["perk"].get(k)), "tried": k in t["tried"], "hints": t["hints"].get(k, []), "told": t["told"].get(k, {}), "cheat": t["phase"] == "play" and can_cheat(t, k),
                      "ask": [x["kind"] for x in t["asks"] if x["k"] == k], "hand": HANDS[hand(dice[k])[0]] if t["game"] == "poker" and k in dice else "", **(own(t, k) if own and k in t["play"] else {})} for k in keys}
    if gm:
        out["asks"], out["sly"] = t["asks"], t["sly"]
    return out


# большие игры опираются на всё, что выше, поэтому подключаются последними
from turntables import tavern_ante, tavern_more  # noqa: E402

PLAY.update(ante=tavern_ante.Ante, chess=tavern_more.Chess, rats=tavern_more.Rats, shell=tavern_more.Shell, fist=tavern_more.Fist)
