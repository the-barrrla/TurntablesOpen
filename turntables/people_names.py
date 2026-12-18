"""Имена людей и их пол — для Ритуала сбора: пол участника по имени («готов» или «готова» на телевизоре).

Сам список — в static/people-names.js: он один и для сервера, и для подсказок в браузере (static/ritual-names.js).
Имя, которое стоит в обоих списках (Саша, Женя, Валя), подходит обоим: по умолчанию берётся мужской пол, Мастер меняет
его переключателем. Тот же поиск в браузере делает static/ritual-names.js — правила менять вместе."""

import os
import re

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "people-names.js"), encoding="utf-8") as _f:
    _LISTS = {sex: names.split() for sex, names in re.findall(r"^([mf]): `([^`]*)`", _f.read(), re.M)}
MALE, FEMALE = _LISTS["m"], _LISTS["f"]


def fold(name):
    """Ключ сравнения: без регистра, «ё» и «е» — одна буква (Артём и Артем — одно имя)."""
    return (name or "").strip().casefold().replace("ё", "е")


_MALE, _FEMALE = set(map(fold, MALE)), set(map(fold, FEMALE))


def known(name):
    """Пол имени по базе: «m», «f» или «mf» (подходит обоим); пусто — такого имени в базе нет.
    «Катя Б.» и «Катя-2» ищутся ещё и по первому слову."""
    key = fold(name)
    for k in (key, re.split(r"[\s._\-\d]", key, maxsplit=1)[0]):
        sex = ("m" if k in _MALE else "") + ("f" if k in _FEMALE else "")
        if sex:
            return sex
    return ""


def gender(name):
    """«m» или «f». Имя подходит обоим — мужской; имени нет в базе — догадка по окончанию (Тенебра — женский)."""
    return (known(name) or ("f" if fold(name).endswith(("а", "я", "a")) else "m"))[0]
