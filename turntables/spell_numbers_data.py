"""Числа заклинаний, сверенные с текстом (23.12.2026): все 514 книжных карточек прочитаны, ошибки разбора исправлены здесь.
244 заклинания homebrew не разбираются вовсе: их числа заданы целиком в turntables/spell_numbers_homebrew.py.

Разбор по словам (spell_numbers.parse) ловит «невидимый барьер» у «Щита» как состояние «невидимый», не видит трёх стрел
«Волшебной стрелы» и половины урона, если она сказана другими словами. Состояния по словам не угадываются вовсе:
они перечислены в COND. Остальное — поправки к разбору в FIX. Правка Мастера (таблица spell_numbers) важнее всего этого.

Поля сверх обычных (spell_numbers.FIELDS):
  keep    урон и при успешном спасброске весь: спасбросок только от состояния («Луч болезни»);
  mod     прибавка к костям: число или "cast" — модификатор заклинателя;  step — «за каждые N кругов ячейки»;
  darts   стрелы, которые попадают сами и раздаются целям (dartup — за круг выше);
  rays    лучи, каждому свой бросок атаки (rayup — за круг выше; "level" — растут с уровнем героя, как у заговора);
  alt     другие кости по условию: [[когда, кости]];  parts — второй вид урона того же удара: [[кости, вид]];
  again   повторный спасбросок: end | start | hurt;  resave — его характеристика, если первого спасброска нет;
  crounds, until — срок состояния: раунды или до начала (start) / конца (end) следующего хода заклинателя;
  when    когда это случается, если не сразу: later — потом или кто войдёт в область, hit — вместе с попаданием оружием;
  aim     self — цели нет, one — одна, many — сколько отметят, area — кто в области;  side — ally: достаётся своим;
  note    что ещё случится: строка в окне «Действие»;  ask — что бросить и вписать, если это не урон и не лечение («Усыпление»);
  burst   взрыв сверх удара: {save, dmg, dt, up, ft} — цели и всем рядом, попали или нет («Ледяной кинжал», turntables/spell_burst.py);
  each    каждой цели своё число («Множественное полное исцеление» делит 700 хитов).
"""
from turntables.spell_numbers_homebrew import HB

# состояние, которое заклинание накладывает: (состояние, повторный спасбросок, срок)
C10 = {"crounds": 10}
COND = {
    "sapping-sting": ("prone", "", {}), "ray-of-sickness": ("poisoned", "", {"until": "end"}), "mental-prison": ("restrained", "", C10),
    "cause-fear": ("frightened", "end", C10), "wrathful-smite": ("frightened", "", C10), "thunderous-smite": ("prone", "", {}), "hideous-laughter": ("incapacitated", "end", C10),
    "animal-friendship": ("charmed", "", {}), "charm-person": ("charmed", "", {}), "entangle": ("restrained", "", C10),
    "ensnaring-strike": ("restrained", "", C10), "earth-tremor": ("prone", "", {}), "grease": ("prone", "", {}), "snare": ("restrained", "end", {}),
    "blindness-deafness": ("blinded", "end", C10), "maximilians-earthen-grasp": ("restrained", "", C10), "crown-of-madness": ("charmed", "end", C10),
    "invisibility": ("invisible", "", {}), "web": ("restrained", "", {}), "pyrotechnics": ("blinded", "", {"until": "end"}),
    "spray-of-cards": ("blinded", "", {"crounds": 1}), "hold-person": ("paralyzed", "end", C10),
    "fast-friends": ("charmed", "", {}), "hypnotic-pattern": ("charmed", "", C10), "catnap": ("unconscious", "", {"crounds": 100}),
    "sleet-storm": ("prone", "", {}), "blinding-smite": ("blinded", "end", C10), "tidal-wave": ("prone", "", {}), "feign-death": ("incapacitated", "", {}),
    "incite-greed": ("charmed", "end", C10), "fear": ("frightened", "", C10),
    "watery-sphere": ("restrained", "end", C10), "phantasmal-killer": ("frightened", "end", C10), "greater-invisibility": ("invisible", "", C10),
    "banishment": ("incapacitated", "", C10), "charm-monster": ("charmed", "", {}), "dominate-beast": ("charmed", "hurt", C10),
    "raulothims-psychic-lance": ("incapacitated", "", {"until": "start"}), "black-tentacles": ("restrained", "", C10),
    "modify-memory": ("charmed", "", C10), "geas": ("charmed", "", {}), "dominate-person": ("charmed", "hurt", C10),
    "transmute-rock": ("restrained", "", {}), "destructive-wave": ("prone", "", {}), "wall-of-light": ("blinded", "end", C10),
    "hold-monster": ("paralyzed", "end", C10), "mislead": ("invisible", "", {}),
    "investiture-of-stone": ("prone", "", {}), "flesh-to-stone": ("restrained", "end", C10), "eyebite": ("frightened", "end", C10),
    "sunbeam": ("blinded", "", {"until": "start"}), "sequester": ("invisible", "", {}),
    "antipathy-sympathy": ("frightened", "", {}), "earthquake": ("prone", "", {}), "illusory-dragon": ("frightened", "", C10),
    "dominate-monster": ("charmed", "hurt", {}), "sunburst": ("blinded", "end", C10),
    "storm-of-vengeance": ("deafened", "", {"crounds": 50}), "imprisonment": ("restrained", "", {}), "psychic-scream": ("stunned", "end", {}),
    "prismatic-wall": ("blinded", "", C10), "ravenous-void": ("restrained", "", {}), "weird": ("frightened", "end", C10),
}

# заклинания, у которых цели нет: призывы, стены, свет, вещи, иллюзии — окно не спрашивает «По кому» («Добавить» → «Цель», если нужна)
NOBODY = frozenset((
    "alarm animal-messenger animate-dead animate-objects arcane-eye arcane-gate arcane-lock awaken clairvoyance clone conjure-animals conjure-celestial conjure-elemental conjure-fey "
    "conjure-minor-elementals conjure-woodland-beings continual-flame control-flames create-food-and-water create-homunculus create-or-destroy-water create-undead "
    "creating-spelljamming-helm creation dancing-lights danse-macabre darkness daylight demiplane dimension-door distort-value druid-grove druidcraft elemental-weapon fabricate "
    "find-familiar find-greater-steed find-steed find-traps flame-arrows floating-disk fog-cloud forcecage gate gate-seal gentle-repose giant-insect goodberry guards-and-wards hallow "
    "hallucinatory-terrain holy-weapon identify illusory-script immovable-object infernal-calling instant-summons knock light mage-hand magic-circle magic-mouth magic-weapon "
    "magnificent-mansion major-image meld-into-stone mending mighty-fortress minor-illusion mirage-arcane mold-earth move-earth passwall phantom-steed planar-ally plant-growth "
    "prestidigitation private-sanctum programmed-illusion project-image purify-food-and-drink rope-trick secret-chest sending shape-water shillelagh silence silent-image simulacrum "
    "skywrite soul-cage speak-with-dead spirit-of-death stone-shape summon-aberration summon-beast summon-celestial summon-construct summon-draconic-spirit summon-elemental summon-fey "
    "summon-fiend summon-greater-demon summon-lesser-demons summon-shadowspawn summon-undead swift-quiver teleportation-circle temple-of-the-gods thaumaturgy tiny-servant "
    "transport-via-plants tree-stride unseen-servant wall-of-force wall-of-sand wall-of-stone wall-of-water "
).split()) | {sid for sid, n in HB.items() if n.get("nobody")}

NO = {"save": "", "half": False, "dmg": "", "dt": "", "up": ""}          # чисел в момент накладывания нет
LATER, HIT = {"when": "later"}, {"when": "hit"}
FIRST_ONLY = frozenset({"witch-bolt"})          # круг ячейки усиливает только первый урон: на следующих ходах — обычные кости
HALF = {"half": True}
FIX = {
    # ---------- заговоры ----------
    "magic-stone": {"dt": "bludg", "mod": "cast", "when": "later", "note": "Камнем бьёт тот, у кого он в руке: дальнобойная атака заклинанием."},
    "sword-burst": {"shape": "sphere", "ft": 5}, "thunderclap": {"shape": "sphere", "ft": 5}, "word-of-radiance": {"shape": "sphere", "ft": 5},
    "booming-blade": {**HIT, "note": "Удар оружием — во вкладке «Атака». Цель, которая сама отойдёт на 5 фт., получит 1к8 звуком (2к8 с 5 уровня, 3к8 с 11, 4к8 с 17)."},
    "green-flame-blade": {**HIT, "note": "Удар оружием — во вкладке «Атака». Второй цели рядом — огонь: модификатор заклинателя (с 5 уровня ещё 1к8, с 11 — 2к8, с 17 — 3к8)."},
    "eldritch-blast": {"rays": 1, "rayup": "level"},
    "toll-the-dead": {"cantrip": True, "alt": [["Цель ранена", "1к12"]]},
    "mind-sliver": {"cantrip": True}, "light": {"save": ""},
    "produce-flame": {"shape": "", "ft": 0, "when": "later"},
    # ---------- 1 круг ----------
    "divine-favor": HIT, "wrathful-smite": HIT, "thunderous-smite": HIT, "searing-smite": HIT, "ensnaring-strike": HIT, "hail-of-thorns": HIT,
    "zephyr-strike": HIT, "absorb-elements": {**HIT, "note": "Сопротивление этому урону до начала вашего следующего хода. Первый рукопашный удар после этого: ещё 1к6 того же вида (за круг выше ещё 1к6)."},
    "hunters-mark": {**HIT, "aim": "one", "note": "+1к6 к каждому вашему попаданию оружием по этой цели: сайт предложит сам."},
    "hex": {**HIT, "aim": "one", "note": "+1к6 некротической к каждому вашему попаданию по этой цели: сайт предложит сам."},
    "thunderwave": HALF, "dissonant-whispers": HALF, "arms-of-hadar": {**HALF, "shape": "sphere", "ft": 10}, "magnify-gravity": HALF,
    "earth-tremor": {"shape": "sphere", "ft": 10},
    "magic-missile": {"mod": 1, "darts": 3, "dartup": 1}, "jims-magic-missile": {"rays": 3, "rayup": 1},
    "tashas-caustic-brew": {"dmg": "", "dt": "", "up": "", "note": "Кто провалил, получает 2к4 кислотой в начале каждого своего хода (за круг выше ещё 2к4)."},
    "ice-knife": {"save": "", "up": "", "burst": {"save": "dex", "dmg": "2к6", "dt": "cold", "up": "1к6", "ft": 5}, "note": "Взрыв будет, даже если вы промахнулись."},
    "ray-of-sickness": {"keep": True},
    "chaos-bolt": {"dmg": "2к8+1к6", "up": "1к6", "note": "Вид урона решает к8. Выпали две одинаковые — молния перескочит на другую цель."},
    "grease": {"shape": "cube", "ft": 10}, "entangle": {"shape": "cube", "ft": 20}, "hideous-laughter": {"note": "И падает ничком. Урон даёт новый спасбросок, с преимуществом."},
    "snare": LATER, "sanctuary": {"save": ""}, "sleep": {"shape": "sphere", "ft": 20, "ask": "5к8", "up": "2к8"}, "color-spray": {"ask": "6к10", "up": "2к10"}, "witch-bolt": {"note": "Дальше каждый ваш ход действием: те же 1к12 без броска атаки."},
    "catapult": {}, "protection-from-evil-and-good": {}, "shield": {},
    # ---------- 2 круг ----------
    "spiritual-weapon": {"mod": "cast", "up": "1к8", "step": 2}, "flame-blade": {"up": "1к6", "step": 2, "when": "later"},
    "phantasmal-force": {"dmg": "", "dt": "", "shape": "", "ft": 0, "note": "Пока цель верит, иллюзия может наносить ей 1к6 психической каждый ваш ход."},
    "dragons-breath": {"half": True, "when": "later"}, "cordon-of-arrows": LATER, "protection-from-poison": {},
    "blindness-deafness": {"note": "Или глухота: выберите её в «Состоянии»."},
    "maximilians-earthen-grasp": {"half": False, "note": "Действием рука сдавливает опутанную цель: спасбросок СИЛ, 2к6 дробящего, спаслась — половина."},
    "healing-spirit": {"heal": "1к6", "up": "1к6"}, "branding-smite": HIT, "moonbeam": LATER, "cloud-of-daggers": LATER, "zone-of-truth": LATER, "levitate": {"note": "Согласной цели спасбросок не нужен."},
    "ray-of-enfeeblement": {"save": "", "note": "Попали — удары оружием от СИЛ у цели вполовину слабее; в конце её ходов спасбросок ТЕЛ."},
    "acid-arrow": {"note": "В конце следующего хода цели ещё 2к4 кислотой (за круг выше ещё 1к4). Промах — половина первого урона."},
    "nathairs-mischief": {"note": "Что случится, решает к4: 1 — очарованы (МДР), 2 — ослеплены (ЛОВ), 3 — смеются (МДР), 4 — труднопроходимо."},
    "detect-thoughts": {"save": ""}, "scorching-ray": {"rays": 3, "rayup": 1}, "web": {"dmg": "", "dt": "", "ft": 20, "when": "later", "note": "Паутину подожгли — 2к4 огнём тому, кто начинает ход в огне."},
    "aganazzars-scorcher": {"shape": "line", "ft": 30}, "pyrotechnics": {"shape": "sphere", "ft": 10}, "gust-of-wind": {"shape": "line", "ft": 60, "when": "later"},
    "mind-spike": {"up": "1к8"}, "tashas-mind-whip": HALF, "flaming-sphere": {"shape": "sphere", "ft": 5, "when": "later"}, "dust-devil": {"half": True, "ft": 5, "when": "later"},
    "spray-of-cards": HALF, "heat-metal": {"save": "", "note": "Держит предмет — спасбросок ТЕЛ, провал — роняет. Дальше бонусным действием: тот же урон снова."},
    "rimes-binding-ice": HALF, "alter-self": NO, "shadow-blade": {**HIT, "note": "Это оружие: бейте им во вкладке «Атака». Круг ячейки 3–4 — 3к8, 5–6 — 4к8, 7 и выше — 5к8."},
    "enlarge-reduce": {"dmg": "", "note": "Согласной цели спасбросок не нужен. Увеличенная бьёт на 1к4 сильнее, уменьшенная — на 1к4 слабее."}, "spike-growth": LATER,
    "calm-emotions": {}, "see-invisibility": {},
    # ---------- 3 круг ----------
    "ashardalons-stride": LATER, "antagonize": {**HALF, "note": "Провал — цель тут же бьёт реакцией того, на кого вы укажете."}, "gaseous-form": {"save": ""},
    "hunger-of-hadar": {"save": "", "when": "later", "note": "Кто начинает ход внутри — 2к6 холодом. Кто заканчивает — спасбросок ЛОВ, провал — 2к6 кислотой. Внутри все ослеплены."},
    "spirit-guardians": {"half": True, "shape": "sphere", "ft": 15, "when": "later"}, "slow": {"again": "end"}, "stinking-cloud": LATER, "enemies-abound": {}, "intellect-fortress": {"save": ""},
    "magic-circle": {"save": ""}, "crusaders-mantle": HIT, "beacon-of-hope": {"save": ""}, "melfs-minute-meteors": {"shape": "sphere", "ft": 5, "when": "later"}, "sleet-storm": LATER,
    "mass-healing-word": {"up": "1к4"}, "lightning-arrow": {**HIT, "note": "Стрелой — во вкладке «Атака»: 4к8 электричеством вместо урона оружия, промах — половина. Все в 10 фт. от цели: спасбросок ЛОВ, 2к8, спаслись — половина."},
    "motivational-speech": {"save": ""}, "blinding-smite": HIT, "glyph-of-warding": {"dt": "", "when": "later"}, "spirit-shroud": {**HIT, "up": "1к8", "step": 2},
    "life-transference": {"heal": "", "up": "1к8"}, "call-lightning": {"ft": 5}, "tidal-wave": {"half": True, "shape": "line", "ft": 30}, "bestow-curse": {"dmg": "", "dt": ""},
    "flame-arrows": HIT, "pulse-wave": {"up": "1к6"}, "meld-into-stone": NO, "elemental-weapon": HIT, "haste": {"save": ""},
    "fear": {"note": "Повторный спасбросок — только если цель в конце хода вас не видит."}, "wind-wall": {"shape": "line", "ft": 50},
    "hypnotic-pattern": {"note": "Очарованный недееспособен, скорость 0. Урон или встряска снимают."},
    "counterspell": {"aim": "self"},
    # ---------- 4 круг ----------
    "sickening-radiance": {"when": "later", "note": "Провал — ещё и степень истощения."}, "faithful-hound": LATER, "control-water": {"half": True, "when": "later"},
    "phantasmal-killer": {"dmg": "", "dt": "", "up": "", "note": "Каждый провал в конце хода цели — 4к10 психической (за круг выше ещё 1к10)."},
    "ice-storm": {"parts": [["4к6", "cold"]]}, "vitriolic-sphere": {"note": "Кто провалил, в конце своего следующего хода получит ещё 5к4 кислотой."},
    "shadow-of-moil": {"when": "later", "note": "Кто попадёт по вам с 10 фт. и ближе, получит 2к8 некротической."}, "staggering-smite": HIT, "fire-shield": {"when": "later", "note": "Кто попадёт по вам в ближнем бою, получит 2к8 огнём, у прохладного щита — холодом."},
    "dimension-door": NO, "summon-greater-demon": {"save": ""}, "elemental-bane": {"dmg": "", "note": "Провал — первый урон выбранного вида за ход: ещё 2к6, сопротивление ему пропало."},
    "raulothims-psychic-lance": HALF, "confusion": {"again": "end"}, "guardian-of-faith": {"dmg": "20", "dt": "radiant", "when": "later"}, "guardian-of-nature": {**HIT, "save": ""},
    "storm-sphere": {"atk": "", "note": "Бонусным действием — молния: дальнобойная атака заклинанием, 4к6 электричеством."}, "blight": HALF, "gravity-sinkhole": {**HALF, "up": "1к10"},
    "black-tentacles": {"shape": "cube", "ft": 20, "when": "later"}, "wall-of-fire": {"shape": "line", "ft": 60}, "compulsion": {"again": "end"}, "polymorph": {"note": "Согласной цели спасбросок не нужен."},
    # ---------- 5 круг ----------
    "dream": {"when": "later", "dmg": "3к6"}, "control-winds": LATER, "maelstrom": LATER, "wrath-of-nature": {"atk": "", "shape": "cube", "ft": 60, "when": "later"},
    "arcane-hand": {"up": "2к8"}, "contagion": {"save": ""}, "banishing-smite": HIT, "immolation": {"note": "Пока горит, в конце каждого хода цели спасбросок ЛОВ: провал — 4к6 огнём."},
    "wall-of-stone": {"save": ""}, "mass-cure-wounds": {"up": "1к8"}, "scrying": LATER, "flame-strike": {"parts": [["4к6", "fire"]]}, "enervation": {"dmg": "4к8", "half": True},
    "geas": {"dmg": "", "dt": "", "note": "Ослушается — 5к10 психической, не чаще раза в день."}, "cloudkill": {"half": True, "when": "later"}, "animate-objects": NO,
    "transmute-rock": {**NO, "save": "str", "note": "Это грязь. Обратный вариант: каменный потолок падает — спасбросок ЛОВ, 4к8 дробящего, спаслись — половина."},
    "seeming": {"save": ""}, "destructive-wave": {**HALF, "shape": "sphere", "ft": 30, "parts": [["5к6", "radiant"]], "note": "Второй урон — излучение или некротическая энергия, на выбор."}, "dispel-evil-and-good": {"atk": "", "save": ""},
    "contact-other-plane": {**NO, "note": "Спасбросок ИНТ Сл 15 делаете вы: провал — 6к6 психической и безумие до долгого отдыха."}, "hallow": {"save": ""},
    "holy-weapon": {**HIT, "save": "", "half": False, "note": "Бонусным действием вспышка: все в 30 фт. — спасбросок ТЕЛ, 4к8 излучением и слепота на минуту, спаслись — половина."},
    "wall-of-light": {"atk": "", "half": True, "up": "1к8", "note": "Дальше действием — луч: дальнобойная атака заклинанием, 4к8 излучением."}, "steel-wind-strike": {"rays": 5},
    # ---------- 6 круг ----------
    "magic-jar": LATER, "gravity-fissure": {"up": "1к8", "shape": "line", "ft": 100}, "forbiddance": LATER, "bones-of-the-earth": {"dmg": "", "dt": "", "note": "Столб упёрся в потолок — 6к6 дробящего, и цель опутана."},
    "wall-of-ice": {"up": "2к6"}, "mental-prison": {"keep": True, "note": "Опутанная цель выйдет из заклинания или ударит сквозь него — ещё 10к10."},
    "irresistible-dance": {"save": "", "note": "Пляшет сразу, без спасброска. Действием цель делает спасбросок МДР, чтобы перестать."},
    "investiture-of-wind": LATER, "investiture-of-stone": LATER, "investiture-of-ice": LATER, "investiture-of-flame": {"dmg": "4к8", "shape": "line", "ft": 15, "when": "later", "note": "Кто подойдёт на 5 фт. или закончит там ход — 1к10 огнём."},
    "flesh-to-stone": {"note": "Три провала — цель каменеет, три успеха — свободна."}, "heroes-feast": {"save": "", "ask": "2к10"}, "fizbans-platinum-shield": {"save": "", "half": False}, "chain-lightning": HALF,
    "eyebite": {"note": "Или сон, или тошнота: выберите в «Состоянии»."}, "disintegrate": {"mod": 40, "shape": "", "ft": 0}, "sunbeam": {**HALF, "shape": "line", "ft": 60},
    "create-homunculus": NO, "blade-barrier": LATER, "wall-of-thorns": {"up": "1к8"}, "tensers-transformation": {**HIT, "save": "", "note": "И 50 временных хитов: впишите их в «Урон или лечение»."},
    # ---------- 7 круг ----------
    "draconic-transformation": LATER, "delayed-blast-fireball": {"half": True, "dt": "fire", "when": "later", "note": "Каждый ваш ход, пока шарик не взорвался, ещё 1к6."},
    "symbol": {"save": "con", "when": "later", "note": "Это «Смерть». У других знаков свой спасбросок и состояние вместо урона."}, "crown-of-stars": LATER, "finger-of-death": {"mod": 30},
    "prismatic-spray": {"dt": "", "note": "Луч для каждой цели решает к8: 1 огонь, 2 кислота, 3 электричество, 4 яд, 5 холод — урон; 6 опутывает, 7 слепит, 8 — два луча."},
    "regenerate": {"mod": 15}, "power-word-pain": {"save": "", "note": "Действует на цель со 100 хитами или меньше: скорость 10 фт., помеха на всё, кроме спасбросков ТЕЛ. В конце её ходов спасбросок ТЕЛ."},
    "whirlwind": {"note": "Провал — ещё спасбросок СИЛ, иначе цель опутана смерчем."}, "teleport": NO, "forcecage": {"save": ""}, "plane-shift": {"atk": "", "save": "", "side": "ally", "note": "Врага — против воли: рукопашная атака заклинанием, попали — спасбросок ХАР."},
    "temple-of-the-gods": {"save": ""},
    # ---------- 8 и 9 круг ----------
    "antipathy-sympathy": LATER, "holy-aura": {"save": ""}, "reality-break": {"dmg": "", "dt": "", "half": False, "note": "В начале каждого хода цели — к10 по таблице заклинания: урон 6к12 психической, 8к12 силовым полем, 10к12…"},
    "earthquake": {"save": "dex", "half": False, "dmg": "", "dt": ""}, "illusory-dragon": {"dmg": "", "half": False, "note": "Дыхание бонусным действием: конус 60 фт., спасбросок ИНТ, 7к6, спаслись — половина."},
    "maddening-darkness": LATER, "feeblemind": {"keep": True, "note": "Кто провалит: ИНТ и ХАР становятся 1."}, "power-word-stun": {"save": ""}, "sunburst": HALF, "dark-star": {"when": "later", "shape": "sphere", "ft": 40},
    "tsunami": {"shape": "line", "ft": 300}, "storm-of-vengeance": {"half": False}, "wish": NO, "blade-of-disaster": {"rays": 2, "note": "Крит на 18–20 добавляет 8к12."},
    "mass-heal": {"each": True}, "meteor-swarm": {"parts": [["20к6", "bludg"]]}, "psychic-scream": HALF,
    "prismatic-wall": {"dmg": "", "dt": "", "half": False, "when": "later", "note": "Каждый слой — свой спасбросок ЛОВ: 10к6 огнём, кислотой, электричеством, ядом, холодом."},
    "ravenous-void": LATER, "weird": {"dmg": "", "dt": "", "note": "Каждый провал в конце хода цели — 4к10 психической."},
}

# одна цель (чужая или ничья)
ONE = """acid-splash vicious-mockery sapping-sting lightning-lure infestation frostbite toll-the-dead mind-sliver sacred-flame gust poison-spray hellish-rebuke compelled-duel cause-fear
dissonant-whispers animal-friendship hideous-laughter catapult charm-person command suggestion phantasmal-force blindness-deafness maximilians-earthen-grasp crown-of-madness levitate mind-spike
tashas-mind-whip heat-metal enlarge-reduce hold-person earthbind fast-friends antagonize enemies-abound bestow-curse phantasmal-killer banishment resilient-sphere charm-monster dominate-beast polymorph
elemental-bane raulothims-psychic-lance guardian-of-faith blight grasping-vine dream temporal-shunt modify-memory immolation scrying enervation geas planar-binding dominate-person negative-energy-flood
telekinesis hold-monster magic-jar mental-prison irresistible-dance flesh-to-stone harm eyebite disintegrate finger-of-death power-word-pain reality-break maze dominate-monster feeblemind power-word-stun
imprisonment true-polymorph power-word-kill time-ravage dispel-magic primal-savagery magic-stone hunters-mark hex watery-sphere sequester shadow-of-moil fire-shield faithful-hound produce-flame flame-blade""".split()
# одна своя цель
ALLY = """resistance guidance spare-the-dying message healing-word cure-wounds protection-from-evil-and-good gift-of-alacrity mage-armor heroism jump longstrider sanctuary goodberry shield-of-faith fortunes-favor
barkskin dragons-breath protection-from-poison healing-spirit lesser-restoration invisibility warding-bond enhance-ability darkvision spider-climb aura-of-vitality revivify gaseous-form protection-from-energy
intellect-fortress life-transference feign-death remove-curse haste fly tongues greater-invisibility death-ward stoneskin freedom-of-movement greater-restoration raise-dead mislead reincarnate skill-empowerment
heal true-seeing fizbans-platinum-shield resurrection regenerate mind-blank foresight true-resurrection power-word-heal nondetection gentle-repose light ceremony tree-stride""".split()
# сколько отметят: чужие
MANY = "bane enthrall jims-glowing-coin incite-greed compulsion mass-suggestion scatter chain-lightning divine-word tether-essence mass-polymorph psychic-scream sleep color-spray".split()
# сколько отметят: свои
ALLIES = """bless feather-fall aid prayer-of-healing catnap water-breathing water-walk beacon-of-hope mass-healing-word motivational-speech mass-cure-wounds seeming heroes-feast wind-walk animal-shapes holy-aura
mass-heal telepathic-bond air-bubble""".split()
# «Удвоенное заклинание» (Книга игрока, с. 102): заклинание нацелено только на одно существо. Окно отмечает одну цель и у этих, но по тексту они
# не про одно существо: «одно или два», вещь или труп, создание или область, которые потом бьют кого угодно, молния с перескоком, лучи по уровню
TWIN_NO = frozenset("""acid-splash catapult heat-metal light magic-stone goodberry gentle-repose ceremony chaos-bolt dragons-breath eldritch-blast arcane-hand arcane-sword faithful-hound
grasping-vine guardian-of-faith spiritual-weapon maximilians-earthen-grasp watery-sphere healing-spirit gaeas-hand blazing-chariot grim-siphon ringstrike stellar-bodies machine-sacrifice""".split())
# а эти на базовом круге — про одно существо, хотя окно даёт отметить нескольких (цели прибавляет ячейка выше) или числа у них пустые
TWIN_YES = frozenset("air-bubble arcanists-magic-aura beast-bond beast-sense telepathy true-strike".split())


def fixed(sid, n):
    """Разобранные из текста числа с поправками сверки; своё заклинание (own-…) остаётся как разобрано."""
    n = dict(n)
    if sid.startswith("own-"):
        return n
    if sid in HB:
        blank = {"atk": "", "save": "", "half": False, "dmg": "", "dt": "", "heal": "", "up": "", "cantrip": False, "shape": "", "ft": 0, "cond": ""}
        return dict(blank, **{k: v for k, v in HB[sid].items() if k != "nobody"})
    n["cond"] = ""
    n.update(FIX.get(sid) or {})
    if sid in COND:
        cond, again, term = COND[sid]
        n.update(term, cond=cond)
        if again:
            n["again"] = again
    if sid in NOTES and not n.get("note"):
        n["note"] = NOTES[sid]
    if sid in ONE or sid in ALLY:
        n["aim"] = "one"
    elif sid in MANY or sid in ALLIES:
        n["aim"] = "many"
    if sid in ALLY or sid in ALLIES:
        n["side"] = "ally"
    return n


# что ещё случится — строкой под числами и в окне «Действие»; пометка из FIX важнее
NOTES = {
    "mind-sliver": "Провал — ещё −1к4 к следующему спасброску цели.", "sanctuary": "Спасбросок Мудрости делает тот, кто нападает на цель.",
    "snare": "Ловушка сработает — спасбросок Ловкости.", "zephyr-strike": "Одна атака оружием — с преимуществом и +1к8 силовым полем.",
    "jims-magic-missile": "У каждого дротика своя атака; крит — 5к4 вместо 4к4.", "chromatic-orb": "Вид урона выбираете вы.",
    "ensnaring-strike": "Когда попадёте оружием — спасбросок СИЛ: провал — опутана, и 1к6 колющего в начале каждого её хода (за круг выше ещё 1к6).",
    "searing-smite": "Когда попадёте оружием — ещё 1к6 огнём, и цель горит: в начале её хода спасбросок ТЕЛ, провал — 1к6 огнём.",
    "hail-of-thorns": "Дальнобойным оружием: цель и все в 5 футах от неё, спаслись — половина.", "warding-wind": "Все внутри оглохли, и вы тоже.", "silence": "Все внутри оглохли.",
    "detect-thoughts": "Глубже в мысли — спасбросок Мудрости.", "pyrotechnics": "Спасбросок — только от «Фейерверка».", "gust-of-wind": "Кто начинает ход в линии.",
    "flame-blade": "Удар клинком — отдельным действием.", "dragons-breath": "Дышит тот, кого вы коснулись, действием; вид урона выбираете вы.",
    "cordon-of-arrows": "При входе в область и в конце хода внутри, по одному снаряду.", "moonbeam": "При входе в область и в начале хода внутри.",
    "cloud-of-daggers": "При входе в область и в начале хода внутри.", "flaming-sphere": "Кто заканчивает ход рядом с шаром или в кого вы его вкатили.",
    "dust-devil": "Кто заканчивает ход в 5 футах от вихря.", "alter-self": "«Естественное оружие»: безоружный удар 1к6, +1 к атаке и урону.",
    "spike-growth": "За каждые 5 футов движения внутри.", "wall-of-sand": "Внутри стены существо ослеплено.", "feign-death": "Ещё цель ослеплена, скорость 0.",
    "stinking-cloud": "Кто начинает ход в облаке.", "sleet-storm": "При входе в область и в начале хода внутри.", "ashardalons-stride": "Кого вы миновали в 5 футах, раз за ход.",
    "crusaders-mantle": "+1к4 излучением к попаданиям оружием — вам и союзникам в 30 футах.", "flame-arrows": "+1к6 огнём к попаданию заряженным боеприпасом.",
    "elemental-weapon": "+1 к атаке и +1к4 выбранного вида; ячейка 5–6 круга — +2 и 2к4, 7 и выше — +3 и 3к4.",
    "spirit-shroud": "+1к8 к попаданиям по тем, кто в 10 футах; +1к8 за два круга выше.", "melfs-minute-meteors": "За метеор; каждый ход бонусным действием — один или два.",
    "glyph-of-warding": "Взрыв — когда руна сработает; вид урона выбираете вы.", "conjure-barrage": "Вид урона — как у оружия.",
    "call-lightning": "Потом каждый ход действием — ещё одна молния.", "bestow-curse": "Если выбрали урон — +1к8 некротической энергией к вашим атакам и заклинаниям по цели.",
    "meld-into-stone": "Выгнали из камня — 6к6 дробящего и ничком.", "spirit-guardians": "При входе в область и в начале хода внутри.",
    "summon-greater-demon": "Демон в конце каждого своего хода делает спасбросок Харизмы.", "guardian-of-faith": "При входе в 10 футов от стража и в начале хода там.",
    "faithful-hound": "Кусает в начале вашего хода: атака как у ваших заклинаний, 4к8 колющего.", "dimension-door": "Место занято — 4к6 силовым полем каждому, переноса нет.",
    "guardian-of-nature": "«Первобытный зверь»: +1к6 силовым полем к рукопашным попаданиям.", "control-water": "Только «Водоворот»: при входе в область и в начале хода внутри.",
    "wall-of-fire": "Потом 5к8 без спасброска: у горячей стороны в конце хода и при входе в стену.",
    "black-tentacles": "При входе в область и в начале хода внутри; уже опутанной — без спасброска.",
    "control-winds": "«Нисходящий поток»: летающие делают спасбросок Силы, провал — сбиты с ног.", "wall-of-stone": "Окружили существо — спасбросок Ловкости, чтобы выскочить.",
    "seeming": "Согласной цели спасбросок не нужен.", "hallow": "Дополнительный эффект — спасбросок Харизмы у вошедших.",
    "dispel-evil-and-good": "Изгнать — рукопашная атака заклинанием, потом спасбросок Харизмы.",
    "telekinesis": "Сначала состязание: ваша базовая характеристика против Силы цели.", "dream": "«Кошмар»: спасбросок Мудрости, провал — 3к6 психической энергией и отдыха нет.",
    "maelstrom": "Кто начинает ход в воронке.", "banishing-smite": "У цели осталось 50 хитов или меньше — она изгнана.",
    "insect-plague": "Потом — при входе в область и в конце хода внутри.", "cloudkill": "При входе в область и в начале хода внутри.",
    "dawn": "Потом — кто заканчивает ход внутри.", "conjure-volley": "Вид урона — как у оружия.",
    "wrath-of-nature": "Деревья — спасбросок Ловкости, 4к6 рубящего; камень — дальнобойная атака, 3к8 дробящего.",
    "arcane-hand": "Это «Сжатый кулак»; сжать схваченную цель — 2к6 + модификатор.", "enervation": "Кто провалил: действием каждый ваш ход ещё 4к8, и вы лечитесь на половину.",
    "magic-jar": "Занять чужое тело — спасбросок Харизмы.", "scatter": "Согласной цели спасбросок не нужен.",
    "investiture-of-stone": "Землетрясение действием: спасбросок Ловкости, провал — сбит с ног.",
    "investiture-of-ice": "Конус холода действием: спасбросок Телосложения, 4к6, успех — половина.",
    "investiture-of-wind": "Вихрь действием: спасбросок Телосложения, 2к10 дробящего, успех — половина.",
    "forbiddance": "Существам выбранного вида: при входе и в начале хода; излучение или некротическая энергия.", "create-homunculus": "Вы получаете 2к4 колющего.",
    "blade-barrier": "При входе в область и в начале хода внутри.", "wall-of-ice": "Потом холод на месте разбитой плиты: спасбросок Телосложения, 5к6, успех — половина.",
    "wall-of-thorns": "Потом — вход в стену и конец хода в ней: 7к8 рубящего.", "forcecage": "Уйти магией — спасбросок Харизмы.",
    "reverse-gravity": "Успех — удержался за опору.", "teleport": "Неудача при переносе — 3к10 силовым полем каждому.",
    "draconic-transformation": "Дыхание — сразу и потом бонусным действием.", "crown-of-stars": "Звезда — бонусным действием, у каждой своя атака.",
    "antipathy-sympathy": "Кто видит цель или подошёл на 60 футов — спасбросок Мудрости.",
    "holy-aura": "Исчадие или нежить попали рукопашной — спасбросок Телосложения, иначе ослеплены.", "maddening-darkness": "Кто начинает ход в темноте.",
    "dark-star": "При входе в область и в начале хода внутри.", "earthquake": "Сразу и в конце каждого вашего хода; кто концентрируется — ещё спасбросок Телосложения.",
    "tsunami": "Потом волна движется: спасбросок Силы, 5к10, с каждым раундом на 1к10 меньше.", "true-polymorph": "Согласной цели спасбросок не нужен.",
    "mass-polymorph": "Согласной цели спасбросок не нужен.", "ravenous-void": "При входе в область и в начале хода внутри — 5к10 силовым полем и опутан.",
    "storm-of-vengeance": "Потом каждый раунд — свой удар по карточке.",
}
# второй вид урона справочных заклинаний: своё «на основе» берёт его отсюда
PARTS2 = {sid: {"dmg": n["parts"][0][0], "dt": n["parts"][0][1]} for sid, n in FIX.items() if n.get("parts")}
PARTS2.update({sid: {k: n["burst"][k] for k in ("dmg", "dt")} for sid, n in FIX.items() if n.get("burst")})
