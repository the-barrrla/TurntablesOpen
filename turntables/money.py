"""Оплата из кошелька героя с разменом: сколько каких монет останется. Монеты — словарь {"pp", "gp", "ep", "sp", "cp"},
цены — в медных. Без базы и Flask: пригодится и ночлегу (lodging.py), и лавке."""
VALUE = {"pp": 1000, "gp": 100, "ep": 50, "sp": 10, "cp": 1}
CHANGE = ("gp", "sp", "cp")          # сдачу дают ходовыми монетами


def total(coins):
    return sum(max(0, int(coins.get(k, 0) or 0)) * v for k, v in VALUE.items())


def pay(coins, price):
    """Кошелёк после оплаты или None, если денег не хватает. Сначала идут подходящие монеты без сдачи, от крупных к мелким;
    чего не хватает — разменивается самая мелкая из оставшихся монет."""
    left = {k: max(0, int(coins.get(k, 0) or 0)) for k in VALUE}
    if total(left) < price:
        return None
    for k, v in VALUE.items():
        n = min(left[k], price // v)
        left[k], price = left[k] - n, price - n * v
    if price:       # всё, что осталось в кошельке, крупнее остатка цены: иначе оно уже ушло бы в оплату
        big = min((k for k in VALUE if left[k]), key=VALUE.get)
        left[big], back = left[big] - 1, VALUE[big] - price
        for k in CHANGE:
            n, back = divmod(back, VALUE[k])
            left[k] += n
    return left
