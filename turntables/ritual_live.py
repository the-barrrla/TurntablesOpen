"""Campaign gathering, persisted independently of browser sessions.

Этапы сбора (ritual_run.phase): draft → gather → finale → learn → leaving → done.
Состояние места (ritual_seat.stage): wait — ждёт; learning — проходит обучение; password — придумывает логин и пароль;
ready — готов; absent — не пришёл (аккаунт новичка удаляется при завершении); away — отпущен Мастером на этапе обучения
(аккаунт остаётся, игрок попадает в кампанию вместе со всеми).

Место принадлежит одному сбору (ritual_seat: rid + uid): человек может прийти на сколько угодно сборов. Новичок входит
по свитку — у его места есть логин приглашения (alias), сайт создал его аккаунт и может его удалить. У игрока с
аккаунтом alias пуст: он входит своим логином, и сайт его аккаунт никогда не удаляет и не меняет."""

import base64
import json
import hmac
import random
import re
import secrets
import time

from flask import abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from turntables import accounts, learn, people_names, qr
from turntables.accounts import fold

SCHEMA = """
CREATE TABLE IF NOT EXISTS ritual_invite(uid INTEGER PRIMARY KEY, nonce TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ritual_run(id INTEGER PRIMARY KEY, cid INTEGER NOT NULL,
 phase TEXT NOT NULL, hold INTEGER DEFAULT 0, finale REAL DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS ritual_one ON ritual_run((1)) WHERE phase!='done';
CREATE TABLE IF NOT EXISTS ritual_seat(id INTEGER PRIMARY KEY, uid INTEGER NOT NULL, rid INTEGER NOT NULL,
 name TEXT NOT NULL, alias TEXT NOT NULL, hint TEXT DEFAULT '', phrase INTEGER,
 joined REAL DEFAULT 0, seen REAL DEFAULT 0, stage TEXT DEFAULT 'wait', gender TEXT DEFAULT '', UNIQUE(rid, uid));
CREATE TABLE IF NOT EXISTS ritual_sign(id INTEGER PRIMARY KEY, name TEXT NOT NULL, strokes TEXT NOT NULL, created REAL DEFAULT 0);
"""
# Столбцы, появившиеся позже: добавляются и в новые, и в прежние базы (upgrade вызывается при запуске сайта).
COLUMNS = (
    ("ritual_run", "rehearsal", "INTEGER DEFAULT 0"),    # репетиция: в конце аккаунты удаляются, кампания не меняется
    ("ritual_run", "epoch", "INTEGER DEFAULT 0"),        # растёт при возврате к началу: прежние входы на планшетах гаснут
    ("ritual_run", "quiet", "INTEGER DEFAULT 0"),        # тихие планшеты: звук идёт только с телевизора
    ("ritual_run", "hints", "TEXT DEFAULT ''"),          # подсказки по порядку входа: строка N — тому, кто вошёл N-м
    ("ritual_run", "sign", "TEXT DEFAULT ''"),           # знак кампании из библиотеки static/ritual-signs.js; пусто — первый
    ("ritual_run", "intro", "TEXT DEFAULT ''"),          # заставка сбора (INTROS); пусто — созвездие
    ("ritual_run", "room", "TEXT DEFAULT ''"),           # комната ожидания (ROOMS); пусто — знамёна
    ("ritual_run", "scroll", "TEXT DEFAULT ''"),         # настройка свитков-приглашений (scroll_clean); пусто — обычный свиток
    ("ritual_run", "go", "TEXT DEFAULT ''"),             # куда игрокам после сбора: «Отряд» идущей кампании; пусто — «Кампании»
    ("ritual_run", "sid", "INTEGER DEFAULT 0"),          # сессия, которую начинает сбор (подготовлен в «Подготовке сессии»); 0 — без сессии
    ("ritual_run", "start", "TEXT DEFAULT ''"),          # окно «Начать сессию» (JSON): сессия начнётся, когда отряд собран
    ("ritual_seat", "gender", "TEXT DEFAULT ''"),        # пол участника, m или f: «готов» или «готова»; пусто — по имени
    ("ritual_sign", "mark", "TEXT DEFAULT ''"),          # рисунок своего знака для сайта (turntables/campaign_sign.py); пусто — ещё не прислан
    ("users", "ritual_names", "TEXT DEFAULT ''"),        # свои имена человека для сбора, по строке на имя; пусто — случайные
)
# Заготовки имён для подготовки сбора и репетиции, если своих нет: обычные имена.
SAMPLE_NAMES = ("Саша", "Женя", "Миша", "Даша", "Катя", "Маша", "Паша", "Дима", "Лиза", "Аня", "Таня", "Костя",
                "Юля", "Полина", "Артём", "Ника", "Егор", "Вика", "Рома", "Соня", "Гоша", "Варя", "Лёша", "Кира")

# Заставки сбора и комнаты ожидания: имя → (название, что происходит на экране). Мастер выбирает их отдельно, любая
# заставка работает с любой комнатой. Первая заставка и первая комната встроены в static/ritual.js, остальные лежат
# в static/ritual-intro-<имя>.js и static/ritual-room-<имя>.js и подключаются на телевизоре сами (scene_files).
INTROS = {
    "stars": ("Созвездие", "Звёзды игроков зажигаются и складываются в знак"),
    "glass": ("Витраж", "Стёкла круглого окна загораются цветом каждого игрока"),
    "map": ("Разорванная карта", "Обрывки старой карты слетаются на стол и срастаются золотом"),
    "circle": ("Круг призыва", "Камни с рунами встают над полом, кольца вспыхивают, в финале магический круг поднимается навстречу отряду"),
    "tavern": ("Ночная таверна", "В окнах загорается свет, на вывеске проступает знак, в финале распахивается дверь"),
    "beacons": ("Сигнальные огни", "На вершинах загораются костры, искры чертят знак, в финале встаёт рассвет"),
    "loom": ("Ткацкий стан", "Челноки ткут гобелен по куску на игрока, знак в финале вышивается золотом"),
    "gate": ("Врата подземелья", "Отряд с фонарями собирается у огромных врат, каждый открывает свой замок, в конце на створках загорается знак и они расходятся"),
    "lake": ("Озеро перевозчика", "На ночной воде загораются огоньки в бумажных корабликах, рябь стихает, и в отражении проступает знак"),
    "forest": ("Светящийся лес", "В траве у старого дерева просыпаются светлячки игроков, в конце они слетаются в крону и складываются в знак"),
    "forge": ("Кузница", "Игроки льют металл своего цвета в закрытую форму, в конце её раскалывают — внутри горячий знак"),
    "cauldron": ("Котёл алхимика", "Каждый льёт в котёл зелье своего цвета, над ним вьётся цветной дым и в конце складывается в знак"),
    "dragon": ("Логово дракона", "Отряд с факелами выходит на скалы вокруг спящего дракона, с последним он просыпается, поджигает край луны, и внутри огненного кольца горит знак"),
    "ship": ("Корабль", "Лодки привозят огни к кораблю в ночном море, с последним огнём опускается парус и на нём загорается знак, в финале светает"),
}
ROOMS = {
    "banners": ("Знамёна", "Знамя игрока разворачивается по шагам обучения"),
    "windows": ("Стрельчатые окна", "Окно игрока собирается из цветных стёкол снизу вверх, у готового сияет целиком"),
    "road": ("Дорога отряда", "Печати игроков идут по дороге на карте от деревни к лагерю под знаменем"),
    "shadows": ("Тени на стене", "У свечи игрока растёт тень героя: с каждым шагом у неё прибавляется снаряжение"),
    "table": ("Длинный стол", "У каждого место за столом в таверне: кружка наполняется по шагам, у готового пена идёт через край"),
    "pass": ("Подъём к перевалу", "Путник с факелом поднимается своей тропой от лагеря к гребню, готовые разжигают маяк перевала"),
    "frieze": ("Вышитый фриз", "У каждого полоса сукна в пяльцах: игла вышивает значки пройденных дел, у готового — золотой знак"),
    "garden": ("Сад отряда", "Из огонька игрока растёт его дерево: с каждым шагом выше и гуще, у готового зацветает"),
    "castle": ("Строим замок", "Каждый игрок строит свою башню: шаг — этаж, готов — крыша и флаг, готовы все — стены"),
    "cards": ("Карты судьбы", "Карта каждого лежит рубашкой вверх и обрастает золотым узором; готов — переворачивается"),
    "bards": ("Оркестр бардов", "У каждого игрока свой инструмент: чем дальше, тем полнее музыка и ярче сияние в небе"),
    "inn": ("Таверна в разрезе", "У каждого игрока своя комната: с шагами она обживается, а герой занят тем же, чем игрок"),
    "portraits": ("Мастерская портретов", "Кисть мазок за мазком пишет героя каждого игрока, готовый портрет получает золотую раму"),
    "masks": ("Маски", "В лунном зале маскарада у каждого своя маска на трости: она собирается по частям, у готового над ней вырастает перо"),
}
# Значки плиток выбора: линии 64×64, как значки шагов обучения.
SCENE_ICONS = {
    "stars": '<path d="M14 46 L26 30 L40 36 L50 16"/><path d="M26 30 L22 14"/><circle cx="14" cy="46" r="3"/><circle cx="26" cy="30" r="4"/>'
             '<circle cx="40" cy="36" r="3"/><circle cx="50" cy="16" r="4"/><circle cx="22" cy="14" r="3"/>',
    "glass": '<circle cx="32" cy="32" r="23"/><circle cx="32" cy="32" r="7"/><path d="M32 9 L32 25"/><path d="M32 39 L32 55"/><path d="M9 32 L25 32"/>'
             '<path d="M39 32 L55 32"/><path d="M16 16 L27 27"/><path d="M48 16 L37 27"/><path d="M16 48 L27 37"/><path d="M48 48 L37 37"/>',
    "map": '<path d="M9 15 L27 10 L31 23 L25 35 L30 54 L9 49 Z"/><path d="M37 10 L55 15 L55 49 L39 54 L33 36 L39 24 Z"/><path d="M15 24 L22 27"/>'
           '<path d="M14 38 L20 36"/><path d="M43 27 L49 25"/><path d="M42 41 L48 43"/>',
    "circle": '<ellipse cx="32" cy="44" rx="25" ry="11"/><ellipse cx="32" cy="44" rx="16" ry="6.5"/><path d="M28 27 V13 L32 8 L36 13 V27 Z"/>'
              '<path d="M9 33 V19 L13 14 L17 19 V31"/><path d="M47 31 V19 L51 14 L55 19 V33"/>',
    "tavern": '<path d="M9 56 V26 L32 9 L55 26 V56 Z"/><path d="M27 56 V45 a5 5 0 0 1 10 0 V56"/><rect x="15" y="32" width="9" height="11"/>'
              '<rect x="40" y="32" width="9" height="11"/><rect x="26" y="20" width="12" height="9" rx="2"/>',
    "beacons": '<path d="M6 54 L24 28 L33 40 L43 30 L58 54 Z"/><path d="M24 28 V22"/><path d="M24 7 c5 5 5 10 0 13 c-5 -3 -5 -8 0 -13 Z"/>',
    "loom": '<rect x="12" y="9" width="40" height="46" rx="2"/><path d="M12 18 H52 M12 46 H52"/><path d="M20 18 V46 M28 18 V46 M36 18 V46 M44 18 V46"/>'
            '<path d="M16 36 H40 M16 41 H52"/>',
    "banners": '<path d="M12 12 L52 12"/><path d="M18 12 L18 50 L25 44 L32 50 L32 12"/><path d="M38 12 L38 38 L42 34 L46 38 L46 12"/>',
    "windows": '<path d="M19 55 V31 A26 26 0 0 1 32 8 A26 26 0 0 1 45 31 V55 Z"/><circle cx="32" cy="25" r="5"/><path d="M19 37 H45 M19 46 H45 M32 37 V55"/>',
    "road": '<path d="M11 52 C26 52 20 36 32 35 S40 20 50 18"/><circle cx="11" cy="52" r="4"/><circle cx="32" cy="35" r="3"/><path d="M50 22 V6 L59 10 L50 14"/>',
    "shadows": '<path d="M8 56 H56"/><path d="M13 56 V41 H21 V56"/><path d="M17 26 c5 5 5 9 0 12 c-5 -3 -5 -7 0 -12 Z"/><circle cx="40" cy="16" r="6"/>'
               '<path d="M30 56 L34 28 H46 L50 56"/><path d="M53 8 V42"/>',
    "table": '<path d="M14 20 H40 V50 a4 4 0 0 1 -4 4 H18 a4 4 0 0 1 -4 -4 Z"/><path d="M40 27 h6 a6 6 0 0 1 6 6 v6 a6 6 0 0 1 -6 6 h-6"/>'
             '<path d="M14 31 H40"/><path d="M17 20 a5 5 0 0 1 8 -5 a6 6 0 0 1 11 1 a4 4 0 0 1 3 4"/>',
    "pass": '<path d="M5 54 L25 18 L35 34 L43 24 L59 54 Z"/><path d="M25 18 V7 L33 10 L25 13"/><path d="M21 54 L29 45 L23 37 L28 29"/>',
    "frieze": '<path d="M5 24 H59 V46 H5 Z"/><path d="M23 24 V46"/><path d="M41 24 V46"/><path d="M14 30 V40"/><path d="M9 35 H19"/>'
              '<path d="M32 29 L37 35 L32 41 L27 35 Z"/><path d="M57 6 L47 37"/><path d="M57 6 C49 9 48 17 54 21"/>',
    "gate": '<path d="M11 56 V28 A21 21 0 0 1 53 28 V56 Z"/><path d="M32 7 V56"/><path d="M18 32 H46 M18 44 H46"/>'
            '<circle cx="25" cy="38" r="2.5"/><circle cx="39" cy="38" r="2.5"/><path d="M5 56 H59"/>',
    "lake": '<path d="M32 9 L20 31 H44 Z"/><path d="M8 25 L24 34 H40 L56 25 L45 42 H19 Z"/>'
            '<path d="M22 48 H42 M27 54 H37"/><path d="M5 46 q5 -4 10 0 M49 46 q5 -4 10 0"/>',
    "forest": '<path d="M27 56 C29 50 29 46 29 40 M37 56 C35 50 35 46 35 40"/><path d="M22 41 A11 11 0 0 1 13 25 A12 12 0 0 1 26 11 A13 13 0 0 1 46 16 A11 11 0 0 1 50 33 A10 10 0 0 1 42 41 Z"/><circle cx="32" cy="26" r="3"/><path d="M14 56 H50"/>',
    "forge": '<path d="M8 20 H42 C50 20 55 22 58 26 C52 31 44 32 40 33 C37 35 37 41 45 44 V50 H15 V44 C23 41 22 35 20 32 L8 30 Z"/>'
             '<path d="M14 8 H30 M22 4 V15 M38 12 L41 9 M46 14 L50 12"/>',
    "cauldron": '<path d="M10 28 C6 48 18 57 32 57 C46 57 58 48 54 28"/><ellipse cx="32" cy="27" rx="25" ry="6"/><path d="M17 56 L13 61 M47 56 L51 61"/>'
                '<path d="M24 15 C20 11 28 8 24 3 M39 17 C35 12 43 9 39 4"/><circle cx="30" cy="27" r="2.5"/><circle cx="41" cy="26" r="1.6"/>',
    "dragon": '<path d="M16 22 C6 20 4 10 6 5 C10 14 16 15 22 17 C28 14 36 14 42 17 C48 15 54 14 58 5 C60 10 58 20 48 22 C50 32 44 38 42 44 C42 54 38 59 32 59 C26 59 22 54 22 44 C20 38 14 32 16 22 Z"/>'
              '<path d="M21 30 q5 4 9 1 M43 30 q-5 4 -9 1 M28 50 v2 M36 50 v2"/>',
    "ship": '<path d="M32 6 V42 M14 12 H50 M16 12 Q12 24 15 36 Q32 30 49 36 Q52 24 48 12"/><path d="M14 42 H50 L46 52 H18 Z"/>'
            '<path d="M5 57 q5 -4 10 0 t10 0 t10 0 t10 0 t10 0"/><path d="M27 47 h.1 M37 47 h.1"/>',
    "garden": '<path d="M32 56 V34 M32 46 L22 38 M32 42 L42 34"/><path d="M32 8 C42 8 48 15 47 22 C55 24 56 36 46 38 C42 42 36 40 32 36 C28 40 22 42 18 38 C8 36 9 24 17 22 C16 15 22 8 32 8 Z"/>'
              '<path d="M20 56 H44"/>',
    "castle": '<path d="M8 56 V30 H14 V24 H22 V30 H26 V56 M38 56 V30 H42 V24 H50 V30 H56 V56 M8 56 H56"/>'
              '<path d="M26 40 H38 M29 56 V50 A3 3 0 0 1 35 50 V56 M18 24 V10 L27 14 L18 18 M46 24 V10 L55 14 L46 18"/>',
    "cards": '<rect x="20" y="10" width="24" height="40" rx="3"/><path d="M18 16 L10 19 L19 52 L24 50 M46 16 L54 19 L45 52 L40 50"/>'
             '<circle cx="32" cy="30" r="5"/><path d="M32 19 V22 M32 38 V41 M22.5 30 H24 M40 30 H41.5"/>',
    "bards": '<path d="M24 50 C16 50 12 44 14 38 C16 32 22 32 26 28 C30 24 36 26 38 30 C40 34 38 38 34 40 C30 42 32 50 24 50 Z M34 30 L52 12 M48 10 L54 16"/>'
             '<circle cx="26" cy="39" r="3.4"/><path d="M44 44 V30 L54 27 V41 M44 44 A3 2.4 0 1 1 41 42 M54 41 A3 2.4 0 1 1 51 39"/>',
    "inn": '<path d="M6 26 L32 8 L58 26 M11 24 V56 H53 V24 M11 41 H53 M32 25 V41"/>'
           '<path d="M17 35 H26 M17 31 V38 M26 33 V38 M39 38 V31 H46 V38 M20 56 V49 A4 4 0 0 1 28 49 V56 M36 49 H48 M39 49 V56 M45 49 V56"/>',
    "portraits": '<path d="M18 8 H46 V40 H18 Z M12 40 H52 M22 40 L14 58 M42 40 L50 58 M32 40 V54"/>'
                 '<path d="M32 16 A5.5 5.5 0 1 1 31.9 16 M23 36 C24 29 28 28 32 28 C36 28 40 29 41 36"/>',
    "masks": '<path d="M8 22 C16 15 26 17 32 22 C38 17 48 15 56 22 C57 34 49 42 40 39 C37 38 35 34 32 34 C29 34 27 38 24 39 C15 42 7 34 8 22 Z"/>'
             '<path d="M15 27 Q20 22 26 27 Q20 31 15 27 Z"/><path d="M38 27 Q44 22 49 27 Q44 31 38 27 Z"/><path d="M46 39 L50 58"/>',
}
# Фразы планшета про звёзды (их номера в PHRASES) у другой заставки заменяются её собственными — по порядку.
STAR_PHRASES = (0, 1, 2, 6, 13, 17)
THEMED_PHRASES = {
    "glass": ("Ваши стёкла загорелись. Остальные ещё в пути…",
              "Окно запомнило ваш цвет. Ждём остальных…",
              "Ваш цвет лёг в витраж. Узор ещё собирается…",
              "Витраж складывается не сразу. Устраивайтесь поудобнее…",
              "Витражу нужно каждое стекло. Ваши уже светятся…",
              "Узор окна ещё складывается. Вы уже стали его частью…"),
    "map": ("Ваш обрывок лёг на стол. Остальные ещё в пути…",
            "Карта запомнила ваш край. Ждём остальных…",
            "Ваш обрывок встал на место. Карта ещё собирается…",
            "Карта складывается не сразу. Устраивайтесь поудобнее…",
            "Карте нужен каждый обрывок. Ваш уже на столе…",
            "Карта ещё складывается. Вы уже стали её частью…"),
    "circle": ("Ваша руна зажглась. Остальные ещё в пути…",
               "Камень запомнил ваше имя. Ждём остальных…",
               "Ваша дуга круга горит. Он ещё не замкнут…",
               "Круг замыкается не сразу. Устраивайтесь поудобнее…",
               "Кругу нужен каждый камень. Ваш уже проснулся…",
               "Круг ещё собирается. Вы уже стали его частью…"),
    "tavern": ("В вашем окне зажёгся свет. Остальные ещё в пути…",
               "Таверна запомнила ваше имя. Ждём остальных…",
               "Ваше место у окна занято. Таверна ещё собирает гостей…",
               "Таверна наполняется не сразу. Устраивайтесь поудобнее…",
               "Таверне нужен каждый гость. Ваш свет уже горит…",
               "Вывеска ещё дописывается. Вы уже стали её частью…"),
    "beacons": ("Ваш огонь зажжён. Остальные ещё в пути…",
                "Вершина запомнила ваше имя. Ждём остальных…",
                "Ваш огонь виден издалека. Остальные вершины ещё темны…",
                "Огни загораются не сразу. Устраивайтесь поудобнее…",
                "Знаку нужен каждый огонь. Ваш уже горит…",
                "Знак ещё складывается из искр. Вы уже стали его частью…"),
    "loom": ("Ваша нить вплетена. Остальные ещё в пути…",
             "Полотно запомнило ваш цвет. Ждём остальных…",
             "Ваш кусок полотна соткан. Гобелен ещё на стане…",
             "Гобелен ткётся не сразу. Устраивайтесь поудобнее…",
             "Узору нужна каждая нить. Ваша уже в полотне…",
             "Гобелен ещё ткётся. Вы уже стали его частью…"),
    "gate": ("Ваш замок открыт. Остальные ещё в пути…",
             "Врата запомнили ваше имя. Ждём остальных…",
             "Ваш фонарь горит у самых ступеней. Врата ещё заперты…",
             "Врата открываются не сразу. Устраивайтесь поудобнее…",
             "Каменные стражи молчат. Они ждут весь отряд…",
             "Из щели между створками уже пробивается свет. Ждём остальных…"),
    "lake": ("Огонёк в вашем кораблике горит. Остальные ещё в пути…",
             "Перевозчик запомнил ваше имя. Ждём остальных…",
             "Ваш кораблик уже на воде. Озеро ещё не успокоилось…",
             "Вода стихает не сразу. Устраивайтесь поудобнее…",
             "Озеру нужен каждый огонёк. Ваш уже светится…",
             "Отражение ещё складывается. Вы уже стали его частью…"),
    "forest": ("Ваши светлячки проснулись. Остальные ещё в пути…",
               "Старое дерево запомнило ваше имя. Ждём остальных…",
               "Сова вас заметила. Лес ещё не весь проснулся…",
               "Лес просыпается не сразу. Устраивайтесь поудобнее…",
               "Дереву нужна каждая стайка. Ваша уже кружит над травой…",
               "В кроне пока темно. Светлячки взлетят, когда придут все…"),
    "forge": ("Ваш металл уже в форме. Ждём остальных…",
              "Форма закрыта, отливка ещё не полная…",
              "Ваш тигель опустел. Остальные ещё на огне…",
              "Угли горячие, кузнец ждёт. Осталось дождаться всех…",
              "Кузнец никуда не торопится. Нужны все металлы…",
              "Форму раскалывают один раз — когда нальёт последний…"),
    "cauldron": ("Ваша склянка в котле. Варево закрутилось быстрее…",
                 "Не хватает ещё нескольких капель. Ждём…",
                 "Варево поменяло цвет. Так и должно быть. Ждём остальных…",
                 "Алхимик помешивает и посматривает на дверь…",
                 "Рецепт простой: нужны все. Осталось дождаться…",
                 "Дым пока не складывается ни во что понятное…"),
    "dragon": ("Ваш факел горит. Дракон не проснулся. Пока…",
               "Тихо… Он дышит ровно. Ждём остальных…",
               "Камешки под ногами сыплются. Ступайте тише…",
               "Факелов всё больше, а он спит себе и спит…",
               "Говорите вполголоса. Ещё не все на месте…",
               "Он откроет глаза, когда загорится последний факел…"),
    "ship": ("Ваш огонь уже на канате. Ждём остальных…",
             "Капитан внёс вас в список. Корабль ещё на якоре…",
             "Лодка возвращается за следующим. Устраивайтесь…",
             "Парус пока свёрнут. Его опустят, когда соберутся все…",
             "Море спокойное, ветер попутный. Осталось дождаться остальных…",
             "На корме горит свет, место для вас готово…"),
}
# Что видит на планшете тот, кто закончил обучение и ждёт остальных, — по комнате ожидания.
READY_TEXT = {
    "banners": "Ваше знамя поднято. Ждём остальных…",
    "windows": "Ваше окно сияет целиком. Ждём остальных…",
    "road": "Вы дошли до лагеря. Ждём остальных у костра…",
    "shadows": "Ваша тень подняла оружие. Ждём остальных…",
    "table": "Ваша кружка полна. Ждём остальных за столом…",
    "pass": "Вы поднялись на перевал. Ждём остальных у маяка…",
    "frieze": "Ваша полоса вышита до конца. Ждём остальных…",
    "garden": "Ваше дерево зацвело. Ждём остальных…",
    "castle": "Ваша башня достроена, над ней ваш флаг. Ждём остальных…",
    "cards": "Ваша карта открыта. Ждём остальных…",
    "bards": "Ваша партия готова. Ждём остальных…",
    "inn": "Ваш герой спустился в общий зал. Ждём остальных…",
    "portraits": "Ваш портрет готов. Ждём остальных…",
    "masks": "Ваша маска готова. Ждём остальных…",
}


def finale_delay(intro):
    """Секунд от последнего входа до финала — столько же, сколько у сцены (TIMING в static/ritual.js): у созвездия
    знак складывается в самом финале, у остальных заставок части знака ложатся до него, когда вошли все."""
    return 4.3 if intro in (None, "", next(iter(INTROS))) else 6.5


def scene_id(value, known):
    """Заставка или комната, как её прислала форма: имя из списка known или пусто (тогда берётся первая)."""
    value = (value or "").strip()
    return value if value in known and value != next(iter(known)) else ""


def scene_tiles(known):
    return [{"id": key, "name": name, "note": note, "icon": SCENE_ICONS.get(key, "")} for key, (name, note) in known.items()]


def scene_files():
    """Скрипты заставок и комнат для телевизора — все, кроме встроенных в ritual.js."""
    return ([f"ritual-intro-{key}.js" for key in list(INTROS)[1:]] + [f"ritual-room-{key}.js" for key in list(ROOMS)[1:]])


def phrase_for(intro, index):
    """Фраза на планшете вошедшего: у заставки без звёзд «звёздные» фразы заменены её собственными."""
    themed = THEMED_PHRASES.get(intro or "stars")
    if themed and index in STAR_PHRASES:
        return themed[STAR_PHRASES.index(index) % len(themed)]
    return PHRASES[index]


SEAT_COLUMNS = "uid,rid,name,alias,hint,phrase,joined,seen,stage,gender"


def upgrade(db):
    for table, col, ddl in COLUMNS:
        if col not in {row[1] for row in db.execute(f"PRAGMA table_info({table})")}:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
    if any(row[1] == "uid" and row[5] for row in db.execute("PRAGMA table_info(ritual_seat)")):
        # прежде место было ключом человека — побывать на сборе можно было один раз в жизни; теперь место — у сбора
        db.execute("ALTER TABLE ritual_seat RENAME TO ritual_seat_old")
        db.executescript(SCHEMA)
        db.execute(f"INSERT INTO ritual_seat({SEAT_COLUMNS}) SELECT {SEAT_COLUMNS} FROM ritual_seat_old")
        db.execute("DROP TABLE ritual_seat_old")


def novice(seat):
    """Место новичка: он входит по свитку, его аккаунт создал сбор. У игрока с аккаунтом логина со свитка нет."""
    return bool(seat["alias"])


PHRASES = """Ваша звезда зажглась. Остальные ещё в пути…
Небо запомнило ваше имя. Ждём остальных…
Ваша нить вплетена в созвездие. История ещё собирается…
Путь привёл вас сюда. Другие дороги ещё петляют…
Вы уже здесь. Значит, история скоро начнётся…
Ваша глава пока пуста. Скоро на первой странице появятся спутники…
Звёзды сходятся не сразу. Устраивайтесь поудобнее…
Огонь разожжён. Места у костра ждут остальных…
Ваше место за столом приготовлено. Отряд ещё собирается…
Где-то открывается дверь. Кто-то уже идёт навстречу…
До начала истории осталось несколько шагов. Пока их делают другие…
Сегодня ваши дороги пересекутся. Осталось дождаться перекрёстка…
Туман ещё скрывает спутников. Но их шаги уже близко…
Созвездию нужна каждая звезда. Ваша уже сияет…
Кто-то ещё ищет дорогу. Хорошо, что ваш свет уже виден…
Пока можно перевести дух. Приключение подождёт ещё немного…
Ваша история уже здесь. Осталось встретить тех, кто разделит её с вами…
Звёздная карта ещё складывается. Вы уже стали её частью…
Пока остальные в пути, можно загадать, чем всё закончится…""".splitlines()


# Логины и пароли приглашений набирают с бумажки: только строчные латинские буквы и цифры, без похожих (i, l, o, 0, 1).
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


def sign_id(value):
    """Знак кампании, как его прислала форма: имя из библиотеки знаков (она живёт в static/ritual-signs.js) или пусто.
    Незнакомое имя сцена сама заменит первым знаком."""
    value = (value or "").strip()
    return value if re.fullmatch(r"[a-z0-9-]{1,32}", value) else ""


def drawn_strokes(text):
    """Линии знака, начерченного Мастером: список путей SVG (только M, L, C, Q, Z и числа). None — если это не они."""
    try:
        strokes = json.loads(text or "")
    except ValueError:
        return None
    if not isinstance(strokes, list) or not 1 <= len(strokes) <= 48:
        return None
    for d in strokes:
        if not isinstance(d, str) or not re.fullmatch(r"M[MLCQZ\d .\-]{2,3000}", d):
            return None
    return strokes


def drawn_mark(text):
    """Рисунок знака из браузера (RitualSigns.mark): {"paths": [пути SVG], "dots": [[x, y, r], …]}. None — если это не он."""
    try:
        made = json.loads(text or "")
    except (TypeError, ValueError):
        return None
    if not isinstance(made, dict):
        return None
    paths, dots = made.get("paths"), made.get("dots")
    if not isinstance(paths, list) or not 1 <= len(paths) <= 96:
        return None
    if not all(isinstance(d, str) and re.fullmatch(r"M[MLCQZ\d .\-]{2,6000}", d) for d in paths):
        return None
    if not isinstance(dots, list) or len(dots) > 12:
        return None
    for dot in dots:
        if not (isinstance(dot, list) and len(dot) == 3
                and all(isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) <= 1000 for v in dot)):
            return None
    return {"paths": paths, "dots": [[round(float(v), 1) for v in dot] for dot in dots]}


def drawn_signs(db, only=None):
    """Знаки, начерченные Мастером, в виде, понятном static/ritual-signs.js; only — один знак по имени «u<номер>»."""
    if only is not None:
        if not re.fullmatch(r"u\d{1,9}", only or ""):
            return None
        row = db.execute("SELECT * FROM ritual_sign WHERE id=?", (int(only[1:]),)).fetchone()
        return {"id": only, "name": row["name"], "strokes": json.loads(row["strokes"])} if row else None
    # marked — сайт уже знает рисунок знака; без него страница с библиотекой знаков пришлёт его сама
    return [{"id": f"u{row['id']}", "name": row["name"], "strokes": json.loads(row["strokes"]), "marked": bool(row["mark"])}
            for row in db.execute("SELECT * FROM ritual_sign ORDER BY id")]


# Настройка свитков-приглашений: панель «Настроить свиток» на странице свитков (static/ritual-scroll-editor.js).
# Тексты — {"on": показывать ли, "text": свой текст или None — тогда текст заставки или обычный}. Рисунок: part — кусочек
# знака по заставке, sign — знак кампании целиком, none — без рисунка. Свои надписи (boxes) стоят где угодно на свитке:
# x, y — левый верхний угол, w — ширина, всё в процентах свитка, size — кегль в пунктах; seat — место (uid), если надпись
# только на его свитке. Пустая настройка — свиток как был.
SCROLL_TEXTS = {"title": 60, "lead": 240, "caption": 60, "foot": 240}
SCROLL_SHOW = ("creds", "qr", "addr", "number")
SCROLL_PICTURES = ("part", "sign", "none")
SCROLL_BOXES = 24
SCROLL_RAW = 65536


def _scroll_number(value, default, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        return default
    return round(max(low, min(high, float(value))), 2)


def scroll_clean(data, seats=()):
    """Настройка свитков из браузера: только известные поля, длины обрезаны, числа в пределах. seats — места этого сбора;
    надпись чужого или удалённого места выбрасывается, а не становится общей: личное не должно попасть на чужой свиток."""
    data = data if isinstance(data, dict) else {}
    out = {}
    for key, limit in SCROLL_TEXTS.items():
        item = data.get(key) if isinstance(data.get(key), dict) else {}
        text = item.get("text")
        out[key] = {"on": item.get("on") is not False, "text": " ".join(text.split())[:limit] if isinstance(text, str) else None}
    for key in SCROLL_SHOW:
        out[key] = data.get(key) is not False
    out["picture"] = data.get("picture") if data.get("picture") in SCROLL_PICTURES else "part"
    boxes, ids, seats = [], set(), {int(s) for s in seats}
    for box in data.get("boxes") if isinstance(data.get("boxes"), list) else []:
        if not isinstance(box, dict) or len(boxes) >= SCROLL_BOXES:
            continue
        seat = box.get("seat")
        if seat is not None and (isinstance(seat, bool) or not isinstance(seat, int) or seat not in seats):
            continue
        bid = box.get("id") if isinstance(box.get("id"), str) and re.fullmatch(r"[a-z0-9]{1,12}", box["id"]) else ""
        while not bid or bid in ids:
            bid = secrets.token_hex(4)
        ids.add(bid)
        text = box.get("text") if isinstance(box.get("text"), str) else ""
        x = _scroll_number(box.get("x"), 10, 0, 95)
        boxes.append({
            "id": bid,
            "text": "\n".join(" ".join(line.split()) for line in text.replace("\r", "").split("\n")[:12])[:600],
            "x": x, "y": _scroll_number(box.get("y"), 10, 0, 95), "w": _scroll_number(box.get("w"), 40, 5, 100 - x),
            "size": _scroll_number(box.get("size"), 12, 6, 40),
            "align": box.get("align") if box.get("align") in ("left", "center", "right") else "left",
            "bold": box.get("bold") is True, "italic": box.get("italic") is True, "seat": seat,
        })
    out["boxes"] = boxes
    return out


def scroll_read(text, seats=()):
    """Сохранённая настройка свитков сбора (ritual_run.scroll) — всегда полная, с обычными значениями там, где пусто."""
    try:
        data = json.loads(text or "{}")
    except ValueError:
        data = {}
    return scroll_clean(data, seats)


def scroll_carry(db):
    """Заготовка свитков для нового сбора — настройка прошлого сбора без надписей его мест (у нового места другие)."""
    row = db.execute("SELECT scroll FROM ritual_run WHERE scroll!='' ORDER BY id DESC LIMIT 1").fetchone()
    return json.dumps(scroll_read(row["scroll"]), ensure_ascii=False) if row else ""


def typed(password):
    """Пароль приглашения, как его могли набрать: без пробелов и чёрточек, строчными."""
    return re.sub(r"[\s-]", "", password or "").lower()


def invite_login(db, user, password):
    """Подходит ли набранный пароль к приглашению: чёрточку, пробелы и заглавные буквы прощаем."""
    row = db.execute("SELECT nonce FROM ritual_invite WHERE uid=?", (user["id"],)).fetchone()
    return bool(row and row["nonce"].startswith("2:") and check_password_hash(user["password_hash"], typed(password)))


SEATS = (3, 8)
# поля окна «Начать сессию», которые сбор хранит до конца (сессия начнётся по ним, когда отряд собран)
START_FIELDS = ("number", "chapter_for", "title", "chapter", "world_date", "epigraph", "book_title", "no_intro")                          # сколько мест в сборе: на столько мест раскладывается знак (static/ritual-signs.js)
DONE = ("ready", "absent", "away")      # места, которых сбор больше не ждёт
# hero — новичок идущей кампании после пароля создаёт героя прямо в комнате; «готов» — герой отправлен Мастеру
ROOM_SHOW = 4                           # секунд комната на экране, даже если ждать в ней некого (сбор без новичков)

# Что игрок делает прямо сейчас — для знамени на телевизоре. Подпись, значок и настроение знамени стоят у самих шагов обучения
# (поле doing, главы — learn_player.py): fight — рамка «в бою», loot — сыплются монеты, rest — тёплый свет костра.
def activity(steps, index, stage):
    """Подпись, значок, настроение и доля пройденного (0–1) для места: по шагу обучения и состоянию места."""
    if stage == "password":
        return "Выбирает пароль", "key", "", 1.0
    if stage == "hero":
        return "Создаёт героя", "journal", "", 1.0
    if stage == "wait":
        return "Выбирает имя", "key", "", 0.0
    index = max(0, min(index or 0, len(steps) - 1))
    label, icon, mood = steps[index]["doing"]
    return label, icon, mood, index / max(1, len(steps) - 1)


def trail(steps, parts=8):
    """Значок на каждое деление обучения — чем этот отрезок запомнится. Берётся самое частое дело отрезка;
    соседние деления по возможности не повторяются, а общий значок «мир» остаётся только там, где больше ничего нет."""
    last = max(1, len(steps) - 1)
    chosen = []
    for part in range(parts):
        icons = [activity(steps, i, "")[1] for i in range(len(steps)) if min(parts - 1, int(i / last * parts + 1e-6)) == part]
        special = [icon for icon in icons if icon != "world"] or icons or ["world"]
        ranked = sorted(dict.fromkeys(special), key=lambda icon: -special.count(icon))
        fresh = [icon for icon in ranked if not chosen or icon != chosen[-1]]
        chosen.append((fresh or ranked)[0])
    return chosen


def lab_path(steps):
    """Этапы для репетиции ритуала в лаборатории: «Выбирает имя», начало каждой главы игрока, «Выбирает пароль» —
    с теми же подписью, значком, настроением и долей пройденного, что получит телевизор (activity), и со значками делений."""
    stops = [dict(title="Выбирает имя", **dict(zip(("label", "icon", "mood", "progress"), activity(steps, 0, "wait"))))]
    for number, ch in enumerate(learn.PLAYER, 1):
        label, icon, mood, share = activity(steps, learn.START[False][ch["key"]], "learning")
        stops.append(dict(title=f"{number}. {ch['title']}", label=label, icon=icon, mood=mood, progress=round(share, 3)))
    stops.append(dict(title="Выбирает пароль", **dict(zip(("label", "icon", "mood", "progress"), activity(steps, 0, "password")))))
    return {"stops": stops, "trail": trail(steps)}


NATIVE_NOTE = "Идёт Ритуал сбора. Откройте сайт в браузере планшета и войдите там. Приложение заработает после сбора."


def too_early(db, uid):
    """Приглашение найдено раньше времени: пока Мастер не начал сбор, по нему не войти."""
    return db.execute(
        "SELECT 1 FROM ritual_seat s JOIN ritual_run r ON r.id=s.rid WHERE s.uid=? AND r.phase='draft'", (uid,)
    ).fetchone()


def own_names(user):
    """Свои имена человека для сбора (users.ritual_names); пустой список — своих нет."""
    raw = (user["ritual_names"] if user is not None and "ritual_names" in user.keys() else "") or ""
    return [x.strip() for x in raw.splitlines() if x.strip()]


def sample_names(db, user, count):
    """Заготовка имён на count мест: сначала свои имена человека, недостающие — случайные из SAMPLE_NAMES,
    без повторов и без уже занятых имён (в любом регистре)."""
    own = own_names(user)[:count]
    taken = {fold(n) for n in own} | {fold(row["username"]) for row in db.execute("SELECT username FROM users")}
    free = [n for n in SAMPLE_NAMES if fold(n) not in taken]
    return own + random.sample(free, min(count - len(own), len(free)))


def seat_gender(seat):
    """Пол участника: выбранный Мастером, а у мест без выбора (созданных раньше) — по имени."""
    return seat["gender"] or people_names.gender(seat["name"])


def picked_gender(value, seat, name):
    """Пол после правки места: выбранный в форме, иначе по новому имени из базы. Имя незнакомое, прежнее или подходит
    обоим — остаётся тот, что был."""
    if value in ("m", "f"):
        return value
    sex = people_names.known(name) if fold(name) != fold(seat["name"]) else ""
    return sex if len(sex) == 1 else seat_gender(seat)


def reserved(db, name):
    """Имя задумано для места идущего сбора: до конца сбора его не может занять никто другой."""
    rows = db.execute(
        "SELECT s.name FROM ritual_seat s JOIN ritual_run r ON r.id=s.rid JOIN users u ON u.id=s.uid"
        " WHERE r.phase!='done' AND u.username!=s.name"
    ).fetchall()
    return any(fold(row["name"]) == fold(name) for row in rows)


def in_open_run(db, uid):
    return db.execute(
        "SELECT 1 FROM ritual_seat s JOIN ritual_run r ON r.id=s.rid WHERE s.uid=? AND r.phase!='done'",
        (uid,),
    ).fetchone()


def delete_account(db, uid):
    """Удаляет аккаунт, созданный сбором для новичка. Аккаунт игрока сайт не удаляет — это делает только Мастер в «Участниках»."""
    db.execute("DELETE FROM ritual_invite WHERE uid=?", (uid,))
    db.execute("DELETE FROM ritual_seat WHERE uid=?", (uid,))
    return db.execute("DELETE FROM users WHERE id=?", (uid,)).rowcount


def install(a):
    app, db = a.app, a.get_db

    def invite_password(nonce):
        digest = hmac.digest(app.secret_key.encode(), ("ritual-invite-v1:" + nonce).encode(), "sha256")
        if not nonce.startswith("2:"):      # приглашения, выданные до смены формата
            return base64.urlsafe_b64encode(digest[:9]).decode()
        n, chars = int.from_bytes(digest[:8], "big"), []
        for _ in range(10):
            n, k = divmod(n, len(ALPHABET))
            chars.append(ALPHABET[k])
        return "".join(chars[:5]) + "-" + "".join(chars[5:])

    def invite_hash(nonce):
        pw = invite_password(nonce)
        return generate_password_hash(typed(pw) if nonce.startswith("2:") else pw)

    def new_invite(uid):
        """Новый пароль приглашения: в базе — только случайное число, пароль вычисляется из него и ключа сайта."""
        nonce = "2:" + secrets.token_hex(16)
        db().execute("INSERT OR REPLACE INTO ritual_invite VALUES (?,?)", (uid, nonce))
        return invite_hash(nonce)

    def new_alias():
        while True:
            alias = "r-" + "".join(secrets.choice(ALPHABET) for _ in range(5))
            if not accounts.name_error(db(), alias) and not accounts.login_error(db(), alias):
                return alias

    def run():
        return db().execute("SELECT * FROM ritual_run WHERE phase!='done'").fetchone()

    def hints_for(r, s, rows=None):
        """Подсказки внизу экрана игрока: общая — по порядку входа (вошёл третьим — третья строка из списка Мастера),
        и личная — та, что Мастер вписал именно этому месту."""
        out = []
        if s["joined"] and s["stage"] != "absent":
            came = sorted((p for p in (rows or seats(r)) if p["joined"] and p["stage"] != "absent"), key=lambda p: (p["joined"], p["uid"]))
            lines = [x.strip() for x in (r["hints"] or "").splitlines() if x.strip()]
            order = next((i for i, p in enumerate(came) if p["uid"] == s["uid"]), None)
            if order is not None and order < len(lines):
                out.append(lines[order])
        if (s["hint"] or "").strip():
            out.append(s["hint"].strip())
        return out

    def quiet(r):
        """Планшеты молчат: так решил Мастер для этого сбора или на сайте включено «звук только на телевизоре»."""
        return bool(r["quiet"] or a.tv_common_sound_only())

    def seats(r):
        return (
            db()
            .execute(
                "SELECT s.*,u.tutorial_step,u.learn FROM ritual_seat s JOIN users u ON u.id=s.uid WHERE rid=? ORDER BY uid",
                (r["id"],),
            )
            .fetchall()
        )

    def seat():
        return (
            db()
            .execute(
                "SELECT s.* FROM ritual_seat s JOIN ritual_run r ON r.id=s.rid WHERE uid=? AND phase!='done'",
                (session.get("uid"),),
            )
            .fetchone()
        )

    def valid(name, uid=0):
        """Имя подходит: от двух знаков и не занято другим человеком — в любом регистре."""
        return not accounts.name_error(db(), name, uid)

    def fresh(cid):
        """Кампания ещё не начиналась (ни одной сыгранной сессии): новичок создаст героя после сбора, вместе со всеми."""
        return not db().execute("SELECT 1 FROM sessions WHERE campaign_id=? AND status IN ('running','finished')", (cid,)).fetchone()

    def hero_of(r, uid, states=("pending", "approved")):
        """Герой новичка в кампании сбора, уже отправленный Мастеру (или согласованный): строка или None."""
        return db().execute("SELECT id, approval FROM characters WHERE campaign_id=? AND owner_id=? AND approval IN (%s)"
                            " ORDER BY id DESC" % ",".join("?" * len(states)), (r["cid"], uid, *states)).fetchone()

    def hero_check(r, rows):
        """Новичок отправил героя Мастеру — его место в комнате «готово»."""
        for p in rows:
            if p["stage"] == "hero" and hero_of(r, p["uid"]):
                db().execute("UPDATE ritual_seat SET stage='ready' WHERE id=?", (p["id"],))

    def own_name(s):
        """Имя игрока с аккаунтом — то, под которым его знает сайт сейчас."""
        return db().execute("SELECT username FROM users WHERE id=?", (s["uid"],)).fetchone()[0]

    def clash(r, name, uid):
        """То же имя (в любом регистре) уже задумано для другого места этого сбора."""
        return any(p["uid"] != uid and fold(p["name"]) == fold(name) for p in seats(r))

    def claim(s):
        """Задуманное имя становится именем на сайте (если свободно). Обычно это делает сам игрок в окне
        «Как к вам обращаться?»; здесь — за тех, кто до окна не дошёл: пропущенных и отпущенных Мастером.
        Занятое имя сбор не ломает: игрок просто остаётся подписан логином со свитка. Сам логин здесь не меняется.
        Игрока с аккаунтом это не касается: его имя на сайте — его собственное."""
        if novice(s) and valid(s["name"], s["uid"]):
            db().execute("UPDATE OR IGNORE users SET username=? WHERE id=?", (s["name"], s["uid"]))

    def advance(r):
        if r["phase"] == "learn":
            hero_check(r, seats(r))
        rows = seats(r)
        if r["phase"] == "gather" and all(s["joined"] for s in rows):
            # Имя каждый подтвердит сам после финала.
            # Leave time for queued entrances on the television.
            end = 0
            for s in sorted(rows, key=lambda p: p["joined"]):
                end = max(end + 3.2, s["joined"])
            db().execute(
                "UPDATE ritual_run SET phase='finale',finale=? WHERE id=?",
                (end + finale_delay(r["intro"]), r["id"]),
            )
        elif (
            r["phase"] == "finale" and not r["hold"] and time.time() >= r["finale"] + 10
        ):
            db().execute("UPDATE ritual_run SET phase='learn' WHERE id=?", (r["id"],))
            # огоньки прилетели в комнату: места игроков с аккаунтом заполняются сразу до конца — обучение им не нужно
            db().execute("UPDATE ritual_seat SET stage='ready' WHERE rid=? AND alias='' AND stage IN ('wait','learning','password')",
                         (r["id"],))
        elif (
            r["phase"] == "learn"
            and not r["hold"]
            and all(s["stage"] in DONE for s in rows)
            and time.time() >= r["finale"] + 10 + ROOM_SHOW     # комната успевает показать заполненные места
        ):
            db().execute(
                "UPDATE ritual_run SET phase='leaving',finale=? WHERE id=?",
                (time.time(), r["id"]),
            )
        elif r["phase"] == "leaving" and time.time() > r["finale"] + 6.5:
            finish(r, rows)

    def purge(uid):
        """Удаляет аккаунт приглашения вместе с его учебной кампанией. Только для мест новичков (novice)."""
        for sandbox in db().execute("SELECT id FROM campaigns WHERE sandbox_user=?", (uid,)).fetchall():
            a.tutorial_delete(sandbox["id"])
        delete_account(db(), uid)

    def restore(r):
        """«Вернуть к началу» и конец генеральной репетиции: места — как подготовлены. Те же логины и пароли со свитков
        (перепечатывать не нужно), обучение и учебные кампании новичков стёрты, герои, созданные в комнате ожидания, удалены,
        в кампанию новички не попадают. Аккаунты игроков сайта не трогаются: их места просто снова «в пути»."""
        for p in seats(r):
            db().execute("UPDATE ritual_seat SET joined=0,seen=0,stage='wait',phrase=NULL WHERE id=?", (p["id"],))
            if not novice(p):
                continue
            for sandbox in db().execute("SELECT id FROM campaigns WHERE sandbox_user=?", (p["uid"],)).fetchall():
                a.tutorial_delete(sandbox["id"])
            for ch in db().execute("SELECT id, portrait FROM characters WHERE owner_id=? AND campaign_id=?", (p["uid"], r["cid"])).fetchall():
                db().execute("DELETE FROM characters WHERE id=?", (ch["id"],))
                a.remove_portrait_file(ch["portrait"])
            db().execute("DELETE FROM campaign_members WHERE campaign_id=? AND user_id=?", (r["cid"], p["uid"]))
            inv = db().execute("SELECT nonce FROM ritual_invite WHERE uid=?", (p["uid"],)).fetchone()
            db().execute(
                "UPDATE users SET username=?,login=?,password_hash=?,tutorial_on=0,tutorial_step=0 WHERE id=?",
                (p["alias"], p["alias"], invite_hash(inv["nonce"]) if inv else new_invite(p["uid"]), p["uid"]),
            )
        db().execute("UPDATE ritual_run SET phase='draft',hold=0,finale=0,rehearsal=0,start='',epoch=epoch+1 WHERE id=?", (r["id"],))

    def finish(r, rows):
        """Сбор окончен: пришедшие попадают в кампанию (и готовые, и отпущенные Мастером), не пришедшие — удаляются.
        Генеральная репетиция кампанию и сессию не трогает: места возвращаются к подготовленному виду, а вступление
        сессии идёт на телевизоре предпросмотром."""
        if r["rehearsal"]:
            restore(r)
            if r["sid"] and a.session_preview_tv(r["cid"], r["sid"]):
                a.tv_screen_set(campaign_id=r["cid"], page="party", arg="", scroll=0)
            return
        for s in rows:
            if not novice(s):
                # игрок с аккаунтом: пропустил вечер — ничего страшного; отмеченный Мастером всё равно в кампании
                db().execute("INSERT OR IGNORE INTO campaign_members(campaign_id,user_id) VALUES (?,?)", (r["cid"], s["uid"]))
                continue
            if s["stage"] == "absent":
                purge(s["uid"])
                continue
            if s["stage"] == "ready":       # свой пароль выбран — стартовый больше не нужен
                db().execute("DELETE FROM ritual_invite WHERE uid=?", (s["uid"],))
            claim(s)
            db().execute(
                "INSERT OR IGNORE INTO campaign_members(campaign_id,user_id) VALUES (?,?)",
                (r["cid"], s["uid"]),
            )
        a.tv_screen_set(campaign_id=r["cid"], page="party", arg="", scroll=0)
        # идущая кампания — все в «Отряде»; новая — на «Кампаниях» (или в нулевой сессии, если у неё пролог)
        go = "" if fresh(r["cid"]) else url_for("party", cid=r["cid"])
        db().execute("UPDATE ritual_run SET phase='done',go=? WHERE id=?", (go, r["id"]))
        a.zero_after_ritual(r["cid"])       # кампания с прологом: после сбора игроков ждут записки (turntables/zero_flow.py)
        if r["start"]:
            # запущен из «Начать сессию»: отряд собран — сессия начинается (копия базы, журнал, «Новая глава», вступление)
            try:
                form = json.loads(r["start"])
            except ValueError:
                form = {}
            a.session_begin(r["cid"], form if isinstance(form, dict) else {})

    def arrive(r, s):
        used = {p["phrase"] for p in seats(r) if p["joined"]}
        pool = (
            {3, 4, 5, 7, 8, 9, 10, 11, 12, 15, 16, 18}
            if len(used) == 1
            else set(range(19))
        )
        phrase = secrets.choice(sorted(pool - used)) if used else 13
        db().execute(
            "UPDATE ritual_seat SET joined=?,seen=?,phrase=? WHERE uid=? AND rid=?",
            (time.time(), time.time(), phrase, s["uid"], r["id"]),
        )
        advance(r)

    @app.before_request
    def ritual_gate():
        ep = request.endpoint
        if ep in ("static", "logout", "manifest") or not ep:
            return
        r = run()
        if not r:
            return
        s = seat() if session.get("uid") else None
        if s and ep.startswith(("native_player.", "player_api_")):
            # нативное приложение ритуал не показывает: ему — понятный ответ, а не страница сайта
            return {"error": NATIVE_NOTE, "ritual": True}, 409
        if s and novice(s) and session.get("ritual_epoch", 0) != r["epoch"]:
            session.clear()         # сбор вернули к началу — прежний вход по свитку на планшете больше не действует
            return redirect(url_for("login"))
        if ep.startswith("ritual_") or r["phase"] == "draft":
            return
        if ep == "register":
            return redirect(url_for("login"))
        if s and s["stage"] == "hero" and hero_of(r, s["uid"]):
            hero_check(r, [s])          # герой отправлен Мастеру — новичок «готов» и ждёт остальных
            db().commit()
            s = seat()
        if s and not (r["phase"] == "learn" and s["stage"] in ("learning", "hero")):
            return redirect(url_for("ritual_player"))
        if s and ep == "tutorial_state_view":
            db().execute(
                "UPDATE ritual_seat SET seen=? WHERE id=?", (time.time(), s["id"])
            )
            db().commit()
        if s and ep == "tutorial_step" and request.form.get("action") == "pause":
            abort(409)

    def locked():
        db().execute("BEGIN IMMEDIATE")

    def account_players(ids):
        """Игроки с аккаунтом, которых Мастер отметил для сбора: существующие, не Мастер, без повторов."""
        wanted = list(dict.fromkeys(int(x) for x in ids if str(x).isdigit()))
        rows = {row["id"]: row for row in db().execute(
            "SELECT * FROM users WHERE is_admin=0 AND id IN (%s)" % ",".join("?" * len(wanted)), wanted)} if wanted else {}
        return [rows[i] for i in wanted if i in rows]

    def safe_back(url):
        """Куда вернуться после действия: только страница этого сайта."""
        return url if url and url.startswith("/") and not url.startswith("//") else ""

    def setup_plan(r, f):
        """Места сбора из формы: игроки с аккаунтом (player) и новички — имя на строку (names), пол (gender<строка>),
        место уже подготовленного новичка (nuid<строка>). Возвращает (игроки, [(место или None, имя, пол)], ошибки)."""
        mine = {p["uid"]: p for p in seats(r) if novice(p)} if r else {}
        people = []
        for i, name in enumerate("\n".join(f.getlist("names")).split("\n")):
            name, sex, nuid = name.strip(), f.get(f"gender{i}"), f.get(f"nuid{i}", type=int)
            if name:
                people.append((nuid if nuid in mine else None, name, sex if sex in ("m", "f") else people_names.gender(name)))
        players = account_players(f.getlist("player"))
        errors, seen, names = [], set(), [n for _, n, _ in people]
        total = len(names) + len(players)
        if not SEATS[0] <= total <= SEATS[1]:
            errors.append(f"В сборе от {SEATS[0]} до {SEATS[1]} мест: игроков и новичков вместе. Сейчас: {total}.")
        folded = [fold(n) for n in names]
        for nuid, name, _ in dict((n, (u, n, x)) for u, n, x in people).values():
            if folded.count(fold(name)) > 1:
                errors.append(f"Имя «{name}» указано несколько раз (заглавные и строчные буквы не различаются).")
            if not accounts.FORM.fullmatch(name):
                errors.append(f"«{name}»: нужно {accounts.RULE}.")
            elif not valid(name, nuid or 0):
                seen.add(name)
        if seen:
            errors.append("Эти имена уже заняты: " + ", ".join(n for n in dict.fromkeys(names) if n in seen) + ". Выберите другие.")
        return players, people, errors

    def setup_apply(rid, players, people):
        """Места сбора — как в форме: лишние убираются (аккаунт новичка удаляется, игрока — нет), новые добавляются,
        у оставшихся новичков меняются имя и пол, а логин и пароль со свитка остаются прежними."""
        cur = db().execute("SELECT * FROM ritual_seat WHERE rid=?", (rid,)).fetchall()
        want = {u["id"] for u in players}
        for p in cur:
            if not novice(p) and p["uid"] not in want:
                db().execute("DELETE FROM ritual_seat WHERE id=?", (p["id"],))
        have = {p["uid"] for p in cur if not novice(p)}
        for u in players:
            if u["id"] not in have:
                db().execute("INSERT INTO ritual_seat(uid,rid,name,alias,gender) VALUES (?,?,?,'',?)",
                             (u["id"], rid, u["username"], people_names.gender(u["username"])))
        kept = {nuid for nuid, _, _ in people if nuid}
        for p in cur:
            if novice(p) and p["uid"] not in kept:
                purge(p["uid"])
        for nuid, name, sex in people:
            if nuid:
                db().execute("UPDATE ritual_seat SET name=?,gender=? WHERE rid=? AND uid=?", (name, sex, rid, nuid))
                continue
            alias = new_alias()
            uid = db().execute("INSERT INTO users(username,login,password_hash,created_at) VALUES (?,?,'',?)",
                               (alias, alias, a.now())).lastrowid
            db().execute("UPDATE users SET password_hash=? WHERE id=?", (new_invite(uid), uid))
            db().execute("INSERT INTO ritual_seat(uid,rid,name,alias,gender) VALUES (?,?,?,?,?)", (uid, rid, name, alias, sex))

    @app.route("/admin/ritual", methods=["GET", "POST"])
    @a.admin_required
    def ritual_admin():
        if request.method == "POST":
            locked()
            r = run()
            act = request.form["action"]
            if act == "sign_save":
                # свой знак: линии начерчены в окне редактора (здесь или в репетиции лаборатории); sign — правка прежнего
                strokes = drawn_strokes(request.form.get("strokes"))
                name = " ".join(request.form.get("name", "").split())[:40] or "Свой знак"
                if strokes is None:
                    db().rollback()
                    return {"error": "Знак не сохранён: его линии не удалось прочитать."}, 400
                sid = request.form.get("sign", "")
                if sid:
                    if not drawn_signs(db(), sid):
                        db().rollback()
                        return {"error": "Такого знака уже нет."}, 404
                    if r and r["sign"] == sid and r["phase"] != "draft":
                        db().rollback()
                        return {"error": "Этот знак занят идущим сбором: изменить его можно, когда сбор закончится."}, 409
                    db().execute("UPDATE ritual_sign SET name=?,strokes=? WHERE id=?", (name, json.dumps(strokes), int(sid[1:])))
                    db().commit()
                    return {"id": sid, "name": name, "strokes": strokes}
                new = db().execute("INSERT INTO ritual_sign(name,strokes,created) VALUES (?,?,?)",
                                   (name, json.dumps(strokes), time.time())).lastrowid
                db().commit()
                return {"id": f"u{new}", "name": name, "strokes": strokes}
            if act == "sign_mark":
                # рисунок своего знака для сайта: считает браузер сразу после сохранения линий (ritual-sign-editor.js)
                sid, made = request.form.get("sign", ""), drawn_mark(request.form.get("mark"))
                if not drawn_signs(db(), sid) or made is None:
                    db().rollback()
                    return {"error": "Рисунок знака не сохранён."}, 400
                db().execute("UPDATE ritual_sign SET mark=? WHERE id=?", (json.dumps(made), int(sid[1:])))
                db().commit()
                return {"ok": True}
            if act == "sign_delete":
                sid = request.form.get("sign", "")
                if not drawn_signs(db(), sid):
                    db().rollback()
                    return {"error": "Такого знака уже нет."}, 404
                if r and r["sign"] == sid and r["phase"] != "draft":
                    db().rollback()
                    return {"error": "Этот знак занят идущим сбором."}, 409
                db().execute("DELETE FROM ritual_sign WHERE id=?", (int(sid[1:]),))
                db().execute("UPDATE ritual_run SET sign='' WHERE sign=? AND phase='draft'", (sid,))
                db().execute("UPDATE campaigns SET sign='' WHERE sign=?", (sid,))      # на сайте у них снова заглушка
                db().commit()
                return {"ok": True}
            back = safe_back(request.form.get("back"))
            if act in ("prepare", "setup"):
                # подготовка сбора — на странице «Ритуал сбора» (prepare) или в «Подготовке сессии» (prepare и setup —
                # правка подготовленного: те же места остаются, их свитки печатать заново не нужно)
                f = request.form
                cid = r["cid"] if act == "setup" and r else f.get("cid", type=int)
                sid = f.get("sid", type=int) or 0
                if act == "setup" and not (r and r["phase"] == "draft" and r["id"] == f.get("rid", type=int)):
                    errors = ["Ритуал уже начат или убран: обновите страницу."]
                elif act == "prepare" and r:
                    errors = ["На сайте уже подготовлен другой ритуал: сначала уберите его. Одновременно идёт один ритуал."]
                else:
                    players, people, errors = setup_plan(r if act == "setup" else None, f)
                    if not db().execute("SELECT 1 FROM campaigns WHERE id=? AND sandbox_user IS NULL", (cid,)).fetchone():
                        errors.insert(0, "Выберите доступную кампанию.")
                if errors:
                    db().rollback()
                    if back:            # из «Подготовки сессии»: введённое возвращается в форму вместе с причиной
                        session["ritual_form"] = {"sid": sid, "names": f.getlist("names"), "player": f.getlist("player"),
                                                  "genders": {k: v for k, v in f.items() if k.startswith("gender")}}
                        for e in errors:
                            flash(e, "error")
                        return redirect(back)
                    people = [(n, sex) for _, n, sex in people] if "people" in locals() else []
                    return render_template("ritual_admin.html", r=None, camps=a.tv_campaigns(),
                                           errors=errors, people=people, name_base=True, selected_cid=cid,
                                           drawn=drawn_signs(db()), intros=scene_tiles(INTROS), rooms=scene_tiles(ROOMS)), 400
                sign = sign_id(f.get("sign"))
                if act == "prepare":
                    rid = db().execute(
                        "INSERT INTO ritual_run(cid,phase,sign,intro,room,scroll,sid) VALUES (?,'draft',?,?,?,?,?)",
                        (cid, sign, scene_id(f.get("intro"), INTROS), scene_id(f.get("room"), ROOMS),
                         scroll_carry(db()), sid),      # свитки — как настроены в прошлый раз
                    ).lastrowid
                else:
                    rid = r["id"]
                    db().execute("UPDATE ritual_run SET sign=?,intro=?,room=?,sid=? WHERE id=?",
                                 (sign, scene_id(f.get("intro"), INTROS), scene_id(f.get("room"), ROOMS), sid or r["sid"], rid))
                if f.get("setup_form"):     # подсказки и тихие планшеты — в форме «Подготовки сессии»
                    db().execute("UPDATE ritual_run SET hints=?,quiet=? WHERE id=?", (f.get("hints", "")[:4000], int(bool(f.get("quiet"))), rid))
                if sign or act == "setup":
                    # знак сбора — это знак кампании: он же встанет на сайте (turntables/campaign_sign.py)
                    db().execute("UPDATE campaigns SET sign=? WHERE id=?", (sign, cid))
                setup_apply(rid, players, people)
                if back:
                    db().commit()
                    flash("Ритуал сбора подготовлен." if act == "prepare" else "Ритуал сбора сохранён.", "ok")
                    return redirect(back)
            elif not r or request.form.get("rid", type=int) != r["id"]:
                abort(409)
            elif act == "scroll":
                # настройка свитков сохраняется сразу после правки на странице свитков: ответ — сама настройка, без перехода
                raw = request.form.get("scroll", "")
                try:
                    data = json.loads(raw) if len(raw) <= SCROLL_RAW else None
                except ValueError:
                    data = None
                if not isinstance(data, dict):
                    db().rollback()
                    return {"error": "Настройка свитка не сохранена: её не удалось прочитать."}, 400
                made = scroll_clean(data, [p["uid"] for p in seats(r)])
                db().execute("UPDATE ritual_run SET scroll=? WHERE id=?", (json.dumps(made, ensure_ascii=False), r["id"]))
                db().commit()
                return {"ok": True, "scroll": made}
            elif act == "start" and r["phase"] == "draft":
                rows = seats(r)
                names = [
                    request.form.get("name" + str(s["uid"]), s["name"]).strip() if novice(s) else own_name(s)
                    for s in rows
                ]
                if len(set(map(fold, names))) != len(names):
                    abort(400, "Имена должны различаться (заглавные и строчные буквы не различаются).")
                for s, name in zip(rows, names):
                    if novice(s) and not valid(name, s["uid"]):
                        abort(409, "Имя занято или недопустимо")
                    db().execute(
                        "UPDATE ritual_seat SET name=?,gender=? WHERE id=?",
                        (name, picked_gender(request.form.get("gender" + str(s["uid"])), s, name), s["id"]),
                    )
                    db().execute(
                        "UPDATE ritual_seat SET hint=? WHERE id=?",
                        (request.form.get("hint" + str(s["uid"]), ""), s["id"]),
                    )
                db().execute(
                    "UPDATE ritual_run SET phase='gather',hold=?,quiet=?,hints=?,start=? WHERE id=?",
                    ("hold" in request.form, "quiet" in request.form, request.form.get("hints", r["hints"] or "")[:4000],
                     own_start(r), r["id"]),
                )
            elif act == "sign" and r["phase"] == "draft":
                # знак меняют только до начала: от него зависят созвездие на свитках и на телевизоре
                db().execute("UPDATE ritual_run SET sign=? WHERE id=?", (sign_id(request.form.get("sign")), r["id"]))
                if not r["rehearsal"]:
                    db().execute("UPDATE campaigns SET sign=? WHERE id=?", (sign_id(request.form.get("sign")), r["cid"]))
            elif act == "scenes" and r["phase"] == "draft":
                # заставку и комнату тоже меняют только до начала: от заставки зависит рисунок на свитках
                db().execute("UPDATE ritual_run SET intro=?,room=? WHERE id=?",
                             (scene_id(request.form.get("intro"), INTROS), scene_id(request.form.get("room"), ROOMS), r["id"]))
            elif act == "hold":
                db().execute("UPDATE ritual_run SET hold=1-hold WHERE id=?", (r["id"],))
            elif act == "quiet":
                db().execute("UPDATE ritual_run SET quiet=1-quiet WHERE id=?", (r["id"],))
            elif act == "hints":
                db().execute("UPDATE ritual_run SET hints=? WHERE id=?", (request.form.get("hints", "")[:4000], r["id"]))
            elif act == "cancel":
                # отмена — только явная: удаляются аккаунты новичков этого сбора, в кампанию никто не попадает;
                # игроки с аккаунтом просто больше не в сборе
                for p in seats(r):
                    if novice(p):
                        purge(p["uid"])
                db().execute("DELETE FROM ritual_seat WHERE rid=?", (r["id"],))
                db().execute("UPDATE ritual_run SET phase='done' WHERE id=?", (r["id"],))
            elif act == "rewind" and r["phase"] != "draft":
                restore(r)
            elif act == "rehearse" and r["phase"] == "draft":
                # генеральная репетиция на подготовленном ритуале: те же места, свитки, заставка, комната и знак;
                # в конце ни кампания, ни сессия не меняются, места возвращаются к подготовленному виду (restore)
                for p in seats(r):
                    if not novice(p):
                        db().execute("UPDATE ritual_seat SET name=? WHERE id=?", (own_name(p), p["id"]))
                db().execute("UPDATE ritual_run SET phase='gather',rehearsal=1,start='' WHERE id=?", (r["id"],))
            elif act == "start_without" and r["phase"] == "gather":
                # «Начать без остальных»: не пришедшие загораются сами, финал идёт полностью, они считаются отсутствующими.
                # Опоздавший может войти, пока ритуал идёт: новичок — по свитку, игрок — касанием своей звезды
                for p in seats(r):
                    if not p["joined"]:
                        db().execute("UPDATE ritual_seat SET stage='absent' WHERE id=?", (p["id"],))
                        arrive(run(), p)
            elif act == "finish" and r["phase"] == "learn":
                # «Завершить сбор» — только в комнате ожидания: никого не ждём и никого из пришедших не теряем
                for p in seats(r):
                    if p["stage"] not in DONE:
                        db().execute("UPDATE ritual_seat SET stage=? WHERE id=?",
                                     ("away" if p["joined"] else "absent", p["id"]))
                db().execute("UPDATE ritual_run SET phase='leaving',hold=0,finale=? WHERE id=?", (time.time(), r["id"]))
            elif act == "admit" and r["phase"] == "gather":
                s = next(
                    (
                        s
                        for s in seats(r)
                        if s["uid"] == request.form.get("uid", type=int)
                    ),
                    None,
                )
                if s and not s["joined"]:
                    arrive(r, s)
            elif act == "rename" and r["phase"] in ("draft","gather"):
                uid = request.form.get("uid", type=int)
                s = next((p for p in seats(r) if p["uid"] == uid), None)
                if not s:
                    abort(404)
                name = request.form.get("name", "").strip() if novice(s) else s["name"]     # у игрока имя его собственное
                if novice(s) and (not valid(name, uid) or clash(r, name, uid)):
                    abort(400, "Имя занято или недопустимо")
                db().execute(
                    "UPDATE ritual_seat SET name=?,hint=?,gender=? WHERE id=?",
                    (name, request.form.get("hint", ""), picked_gender(request.form.get("gender"), s, name), s["id"]),
                )
            elif act == "gender":
                # пол меняют и посреди обучения, когда имя уже не правится: «готов» на телевизоре станет «готова»
                if request.form.get("gender") not in ("m", "f"):
                    abort(400)
                db().execute("UPDATE ritual_seat SET gender=? WHERE uid=? AND rid=?",
                             (request.form["gender"], request.form.get("uid", type=int), r["id"]))
            elif act == "reset":
                s = next(
                    (
                        p
                        for p in seats(r)
                        if p["uid"] == request.form.get("uid", type=int)
                    ),
                    None,
                )
                if not s:
                    abort(404)
                if not novice(s):
                    abort(400, "У игрока свой аккаунт: его пароль сбор не меняет.")
                db().execute("UPDATE users SET password_hash=? WHERE id=?", (new_invite(s["uid"]), s["uid"]))
            elif act == "absent" and r["phase"] == "gather":
                s = next(
                    (
                        p
                        for p in seats(r)
                        if p["uid"] == request.form.get("uid", type=int)
                    ),
                    None,
                )
                if s and not s["joined"]:
                    db().execute(
                        "UPDATE ritual_seat SET stage='absent' WHERE id=?", (s["id"],)
                    )
                    arrive(r, s)
            elif act == "absent" and r["phase"] == "learn":
                # планшет сломался посреди обучения: место отпускается, аккаунт и место в кампании остаются за игроком
                db().execute(
                    "UPDATE ritual_seat SET stage='away' WHERE uid=? AND rid=? AND stage NOT IN ('ready','absent','away')",
                    (request.form.get("uid", type=int), r["id"]),
                )
                advance(r)
            elif act == "skip" and r["phase"] == "learn":
                uid = request.form.get("uid", type=int)
                db().execute(
                    "UPDATE ritual_seat SET stage='password' WHERE uid=? AND rid=? AND stage!='ready' AND alias!=''",
                    (uid, r["id"]),
                )
                for p in seats(r):
                    if p["uid"] == uid and p["stage"] != "ready" and novice(p):
                        claim(p)
                        # обучение за игрока закончено по-настоящему: карточка туториала выключена, учебная кампания убрана
                        for sandbox in db().execute("SELECT id FROM campaigns WHERE sandbox_user=?", (uid,)).fetchall():
                            a.tutorial_delete(sandbox["id"])
                        db().execute("UPDATE users SET tutorial_on=0,tutorial_step=0,tutorial_seen=1 WHERE id=?", (uid,))
            db().commit()
            return redirect(back or url_for("ritual_admin"))
        r = run()
        # после завершённого сбора: кто ушёл в кампанию со стартовым паролем (отпущенные Мастером) — пока не сменят его
        left = []
        for row in db().execute(
            "SELECT u.id,u.username,u.login,u.password_hash,i.nonce FROM ritual_invite i JOIN users u ON u.id=i.uid"
            " JOIN ritual_seat s ON s.uid=i.uid JOIN ritual_run x ON x.id=s.rid WHERE x.phase='done'"
        ).fetchall() if not r else ():
            pw = invite_password(row["nonce"])
            if check_password_hash(row["password_hash"], typed(pw) if row["nonce"].startswith("2:") else pw):
                left.append({"username": row["username"], "login": row["login"], "password": pw})
            else:
                db().execute("DELETE FROM ritual_invite WHERE uid=?", (row["id"],))
        db().commit()
        return render_template(
            "ritual_admin.html",
            r=r,
            leftovers=left,
            sound_only=a.tv_common_sound_only(),
            rows=seats(r) if r else [],
            passwords={row["uid"]:invite_password(row["nonce"]) for row in db().execute(
                "SELECT i.* FROM ritual_invite i JOIN ritual_seat s ON s.uid=i.uid WHERE s.rid=?", (r["id"],)
            )} if r else {},
            camps=a.tv_campaigns(),
            # заготовка «Скрытых имён»: свои имена Мастера, а нет своих — шесть случайных
            people=[] if r else [(n, people_names.gender(n)) for n in sample_names(db(), a.current_user(), 6)],
            genders={p["uid"]: seat_gender(p) for p in seats(r)} if r else {},
            name_base=not r or r["phase"] in ("draft", "gather"),        # имена вписывают только до начала обучения
            drawn=drawn_signs(db()),
            intros=scene_tiles(INTROS),
            rooms=scene_tiles(ROOMS),
        )

    @app.get("/admin/ritual/invites")
    @a.admin_required
    def ritual_invites():
        """Свитки-приглашения для печати: по одному на место, с логином, паролем, QR-кодом входа и фрагментом
        созвездия со звездой этого места. Скрытое имя на свитке не печатается — только номер места."""
        r = run()
        if not r:
            return redirect(url_for("ritual_admin"))
        base = (request.args.get("base") or a.site_url()).strip().rstrip("/")     # 127.0.0.1 → адрес компьютера в сети
        if not re.match(r"https?://", base):
            base = "http://" + base
        nonces = {row["uid"]: row["nonce"] for row in db().execute(
            "SELECT i.* FROM ritual_invite i JOIN ritual_seat s ON s.uid=i.uid WHERE s.rid=?", (r["id"],))}
        cards = []
        rows = seats(r)
        for i, s in enumerate(rows):
            if not novice(s):
                continue        # игрок с аккаунтом входит своим логином: свиток ему не нужен (номер места — общий)
            link = f"{base}/login?u={s['alias']}"
            cards.append({"n": i + 1, "uid": s["uid"], "alias": s["alias"], "name": s["name"], "link": link, "qr": qr.svg(link),
                          "password": invite_password(nonces[s["uid"]]) if s["uid"] in nonces else ""})
        return render_template("ritual_invites.html", r=r, cards=cards, base=base, sign_def=drawn_signs(db(), r["sign"]),
                               intro=r["intro"] or next(iter(INTROS)),
                               scroll=scroll_read(r["scroll"], [s["uid"] for s in rows]))

    @app.route("/ritual", methods=["GET", "POST"])
    @a.login_required
    def ritual_player():
        locked()
        r, s = run(), seat()
        if not r or not s or r["phase"] == "draft":
            return redirect("/")
        if s["stage"] == "absent" and r["phase"] != "leaving" and novice(s):
            # опоздавший новичок вошёл по свитку (игрок с аккаунтом приходит, коснувшись своей звезды)
            db().execute("UPDATE ritual_seat SET stage='wait' WHERE id=?", (s["id"],))
            s = seat()
        if s["stage"] == "away" and r["phase"] == "learn":      # отпущенный вернулся, пока остальные ещё учатся
            db().execute("UPDATE ritual_seat SET stage=? WHERE id=?",
                         ("learning" if a.current_user()["tutorial_on"] else "wait", s["id"]))
            s = seat()
        if not s["joined"] and r["phase"] == "gather" and novice(s):
            arrive(r, s)
        if request.method == "POST":
            act = request.form["action"]
            if act == "touch" and not novice(s):
                # игрок с аккаунтом коснулся своей звезды: место загорается; опоздавший — тоже, пока сбор идёт
                if not s["joined"] and r["phase"] == "gather":
                    arrive(r, s)
                elif s["stage"] == "absent" and r["phase"] in ("gather", "finale", "learn"):
                    db().execute("UPDATE ritual_seat SET stage=? WHERE id=?", ("ready" if r["phase"] == "learn" else "wait", s["id"]))
                    advance(r)
            elif act == "rename" and novice(s) and (
                r["phase"] == "gather"
                or (r["phase"] == "finale" and time.time() < r["finale"])
            ):
                name = request.form["name"].strip()
                if not valid(name, s["uid"]) or clash(r, name, s["uid"]):
                    abort(400, "Имя занято или недопустимо")
                db().execute(
                    "UPDATE ritual_seat SET name=?,gender=? WHERE id=?", (name, picked_gender(None, s, name), s["id"])
                )
            elif act == "learn" and r["phase"] == "learn" and s["stage"] == "wait" and novice(s):
                # «Как к вам обращаться?» — игрок оставляет задуманное имя или правит его; логин пока со свитка
                name = request.form.get("name", s["name"]).strip()
                if not valid(name, s["uid"]) or clash(r, name, s["uid"]):
                    db().rollback()
                    return f"Это имя занято или не подходит. Нужно {accounts.RULE}.", 400
                db().execute(
                    "UPDATE ritual_seat SET name=?,gender=?,stage='learning' WHERE id=?",
                    (name, picked_gender(None, s, name), s["id"]),
                )
                db().execute("UPDATE users SET username=? WHERE id=?", (name, s["uid"]))
                return a.tutorial_start()
            elif act == "password" and s["stage"] == "password":
                # свой логин и пароль вместо тех, что на свитке; отказ показывается прямо у поля (ritual-player.js)
                me, login, pw = a.current_user(), request.form.get("login", "").strip(), request.form.get("password", "")
                checks = (
                    ("login", accounts.login_error(db(), login, s["uid"])),
                    ("password", len(pw) < 6 and "Пароль должен быть не короче 6 символов."),
                    ("password", (check_password_hash(me["password_hash"], pw) or invite_login(db(), me, pw))
                     and "Это пароль со свитка. Придумайте свой."),
                    ("confirm", pw != request.form.get("confirm") and "Пароли не совпадают."),
                )
                refusal = next(({"field": field, "error": error} for field, error in checks if error), None)
                if refusal:
                    db().rollback()
                    return refusal, 400
                db().execute(
                    "UPDATE users SET login=?,password_hash=? WHERE id=?",
                    (login, generate_password_hash(pw), s["uid"]),
                )
                if fresh(r["cid"]):
                    db().execute("UPDATE ritual_seat SET stage='ready' WHERE id=?", (s["id"],))
                else:
                    # идущая кампания: новичок сразу создаёт героя, а комната ждёт, пока герой уйдёт Мастеру
                    db().execute("UPDATE ritual_seat SET stage='hero' WHERE id=?", (s["id"],))
                    db().execute("INSERT OR IGNORE INTO campaign_members(campaign_id,user_id) VALUES (?,?)", (r["cid"], s["uid"]))
                advance(r)
            db().commit()
            return redirect(url_for("ritual_player"))
        db().commit()
        s = seat()
        if not s or s["stage"] == "learning":
            return redirect("/")
        if s["stage"] == "hero":
            return redirect(url_for("character_edit"))      # новый герой — в кампании сбора, где новичок уже участник
        return render_template(
            "ritual_player.html",
            s=s,
            r=run(),
            quiet=quiet(r),
            hints=hints_for(r, s),
            phrase=phrase_for(r["intro"], s["phrase"]) if s["phrase"] is not None else "",
            ready_text=READY_TEXT.get(r["room"] or "banners", READY_TEXT["banners"]),
            novice=novice(s),
            # игрок с аккаунтом ещё не коснулся своей звезды (или опоздал): небо сбора и его звезда
            touch=not novice(s) and (not s["joined"] and r["phase"] == "gather" or s["stage"] == "absent" and r["phase"] != "leaving"),
            star=[p["uid"] for p in seats(r)].index(s["uid"]),
            count=len(seats(r)),
            sign_def=drawn_signs(db(), r["sign"]),
            camp=db()
            .execute("SELECT name FROM campaigns WHERE id=?", (r["cid"],))
            .fetchone()[0],
        )

    def done_state():
        """Сбор окончен: куда идти этому участнику после него (ritual_run.go)."""
        last = db().execute("SELECT r.go FROM ritual_run r JOIN ritual_seat s ON s.rid=r.id WHERE s.uid=? AND r.phase='done'"
                            " ORDER BY r.id DESC LIMIT 1", (session.get("uid"),)).fetchone()
        return {"phase": "done", "go": (last["go"] if last else "") or "/"}

    @app.get("/ritual/state")
    @a.login_required
    def ritual_state():
        r = run()
        if not r:
            return done_state()
        s = seat()
        if not (a.is_admin() or a.is_spectator() or s):
            abort(403)
        if s or r["phase"] in ("finale", "learn", "leaving"):
            locked()
            r = run()
            if not r:
                return done_state()
            if s:
                db().execute(
                    "UPDATE ritual_seat SET seen=? WHERE id=?", (time.time(), s["id"])
                )
            advance(r)
            db().commit()
            r = run()
            if not r:
                return done_state()
        rows = seats(r)
        doing = {p["uid"]: activity(a.TUTORIAL_PLAYER, learn.position(p), p["stage"]) for p in rows}
        return dict(
            id=r["id"],
            title=db().execute("SELECT name FROM campaigns WHERE id=?", (r["cid"],)).fetchone()[0],
            phase=r["phase"],
            sign=r["sign"] or "",
            sign_def=drawn_signs(db(), r["sign"]),
            intro=r["intro"] or next(iter(INTROS)),
            room=r["room"] or next(iter(ROOMS)),
            hold=r["hold"],
            quiet=quiet(r),
            trail=trail(a.TUTORIAL_PLAYER),
            elapsed=time.time() - r["finale"],
            stage=s["stage"] if s else "",
            hints=hints_for(r, s, rows) if s else [],
            players=[
                dict(
                    id=str(p["uid"]),
                    name=p["name"] if p["joined"] or a.is_admin() else "",
                    gender=seat_gender(p) if p["joined"] or a.is_admin() else "",
                    joined=p["joined"],
                    ready=p["stage"] in DONE,
                    stage=p["stage"],
                    step=learn.position(p),
                    chapter=doing[p["uid"]][0],
                    icon=doing[p["uid"]][1],
                    mood=doing[p["uid"]][2],
                    progress=round(doing[p["uid"]][3], 3),
                    online=time.time() - p["seen"] < 20,
                    novice=novice(p),
                    # Мастеру — герой новичка, отправленный на согласование: «Одобрить» прямо на пульте
                    hero=(h["id"] if a.is_admin() and p["stage"] == "ready" and (h := hero_of(r, p["uid"], ("pending",))) else None),
                )
                for p in rows
            ],
        )

    a.TV_OPEN_ENDPOINTS.add("ritual_state")
    app.jinja_env.globals["ritual_active"] = lambda: bool(
        (r := run()) and r["phase"] != "draft"
    )
    app.jinja_env.globals["ritual_member"] = seat
    app.jinja_env.globals["ritual_novice"] = novice

    def novice_seat():
        """Место новичка в идущем сборе (его обучение — часть сбора) или None. Игрок с аккаунтом учится как обычно."""
        s = seat() if session.get("uid") else None
        return s if s and novice(s) else None

    def sandboxed():
        """Новичок посреди сбора видит на сайте только свою учебную кампанию (а создавая героя — настоящую).
        Игрок с аккаунтом — как обычно."""
        s = novice_seat()
        return bool(s and s["stage"] != "hero")

    a.ritual_sandboxed, a.ritual_novice_seat = sandboxed, novice_seat

    def prepared(cid):
        """Подготовленный (ещё не начатый) ритуал кампании или None — для отметки в окне «Начать сессию»."""
        r = run()
        return r if r and r["cid"] == cid and r["phase"] == "draft" else None

    def setup_view(cid, sid):
        """Блок «Ритуал сбора» в «Подготовке сессии»: что подготовлено для этой сессии и из кого выбирать."""
        r, c = run(), db().execute("SELECT * FROM campaigns WHERE id=?", (cid,)).fetchone()
        mine = r if r and r["cid"] == cid and r["sid"] in (sid, 0) else None
        rows = seats(mine) if mine else []
        new = fresh(cid)
        # новая кампания — любые игроки сайта; идущая — её игроки. Новички этого сбора (у них свиток) — отдельно
        novices = {p["uid"] for p in rows if novice(p)}
        people = db().execute(
            "SELECT u.id, u.username FROM users u WHERE u.is_admin=0 AND COALESCE(u.role,'')!='spectator'"
            + ("" if new else " AND u.id IN (SELECT user_id FROM campaign_members WHERE campaign_id=?)")
            + " AND u.id NOT IN (SELECT uid FROM ritual_invite) ORDER BY u.username COLLATE NOCASE",
            () if new else (cid,)).fetchall()
        people = [p for p in people if p["id"] not in novices]
        if mine:
            checked = {p["uid"] for p in rows if not novice(p)}
        else:
            checked = set() if new else {p["id"] for p in people}
        nov = [{"uid": p["uid"], "name": p["name"], "gender": seat_gender(p), "alias": p["alias"]} for p in rows if novice(p)]
        again = session.pop("ritual_form", None)
        if again and again.get("sid") == sid:      # форма вернулась с ошибкой — введённое остаётся на месте
            names = [n for n in "\n".join(again.get("names") or []).split("\n")]
            nov = [{"uid": None, "name": n.strip(), "gender": again.get("genders", {}).get(f"gender{i}", "m"), "alias": ""}
                   for i, n in enumerate(names) if n.strip()]
            checked = {int(x) for x in again.get("player") or [] if str(x).isdigit()}
        return {
            "run": mine, "busy": r if r and not mine else None, "fresh": new, "people": people, "checked": checked,
            "novices": nov, "sign": (mine["sign"] if mine else (c["sign"] if c is not None and "sign" in c.keys() else "")) or "",
            "intro": mine["intro"] if mine else "", "room": mine["room"] if mine else "",
            "hints": mine["hints"] if mine else "", "quiet": bool(mine["quiet"]) if mine else a.tv_common_sound_only(),
            "intros": scene_tiles(INTROS), "rooms": scene_tiles(ROOMS), "drawn": drawn_signs(db()), "seats": SEATS,
            "busy_title": db().execute("SELECT name FROM campaigns WHERE id=?", (r["cid"],)).fetchone()[0] if r and not mine else "",
        }

    def own_start(r):
        """Сбор для сессии начат с пульта, а не из «Начать сессию»: сессия всё равно начнётся, когда отряд собран, —
        с её номером и подготовленным вступлением. Сбор без сессии и репетиция сессию не начинают."""
        ses = db().execute("SELECT number FROM sessions WHERE id=? AND campaign_id=? AND status='planned'",
                           (r["sid"], r["cid"])).fetchone() if r["sid"] and not r["rehearsal"] else None
        return json.dumps({"number": str(ses["number"])}) if ses else ""

    def launch(cid, form):
        """«Начать сессию» с отметкой «Начать с ритуала сбора»: подготовленный сбор начинается, окно запоминается —
        сессия начнётся, когда отряд собран (finish). Мастеру — пульт сбора."""
        r = prepared(cid)
        keep = {k: form.get(k) for k in START_FIELDS if k in form}
        for s in seats(r):
            if not novice(s):
                db().execute("UPDATE ritual_seat SET name=? WHERE id=?", (own_name(s), s["id"]))
        db().execute("UPDATE ritual_run SET phase='gather',start=? WHERE id=?",
                     (json.dumps(keep, ensure_ascii=False), r["id"]))
        db().commit()
        return redirect(url_for("ritual_admin"))

    a.ritual_setup, a.ritual_prepared, a.ritual_launch = setup_view, prepared, launch
    app.jinja_env.globals["ritual_prepared"] = prepared
    app.jinja_env.globals["ritual_scene_files"] = scene_files

    def login_arrival():
        s = seat()
        if s:
            session["ritual_epoch"] = run()["epoch"]
        if s and not s["joined"] and novice(s):        # новичок вошёл по свитку — его место загорается само
            locked()
            r, s = run(), seat()
            if r and r["phase"] == "gather" and s and not s["joined"]:
                arrive(r, s)
            db().commit()

    return seat, login_arrival
