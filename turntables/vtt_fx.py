"""Поле: что видно на самих фишках — удар, лечение, состояние, гибель — и путь, которым фишку провели.

Ролики — готовые, общие для сайта (static/fx*.js): они сравнивают снимок существа с прошлым и играют разницу. Здесь — тот же снимок,
что у строк боя (templates/_macros.html → fx_attrs), только в данных фишки; рисует static/vtt-fx.js.
  K.fx_line(...)       — снимок; хиты в нём есть, только если зритель их и так видит;
  K.way_keep(...)      — запомнить путь фишки: остальные экраны проведут её по тем же клеткам, а не по прямой;
  K.way_of(...)        — путь для зрителя: у существа, часть пути которого скрыта туманом, пути нет вовсе.

Подключается из turntables/vtt.py: install(a, K).
"""
import time

WAY_TTL = 6             # секунд: опоздавший экран просто поставит фишку на место
WAY_MAX = 80            # точек в пути


def line(hp=None, mx=None, temp=0, conds=(), conc="", check=False, death=None, status="", exh=0, roll=None, hit=None):
    """Тот же порядок полей, что у fx_attrs: хиты;макс;врем;состояния;концентрация;проверка;вдохн;провалы;успехи;статус;уровень;истощение;бросок;удар."""
    r = f"{roll.get('n')}.{roll.get('k')}.{roll.get('r') or ''}.{1 if roll.get('ok') else 0}" if roll else ""
    h = f"{hit.get('n')}.{hit.get('k')}.{hit.get('s')}.{hit.get('t')}.{1 if hit.get('c') else 0}.{hit.get('m')}" if hit else ""
    d = death or {}
    return ";".join(str(v) for v in ("" if hp is None else hp, mx or "", temp or 0, ",".join(sorted(c["k"] for c in conds or ())), 1 if conc else "", 1 if check else 0, 0,
                                     d.get("f") or 0, d.get("s") or 0, status, "", exh or 0, r, h))


def install(a, K):
    ways = {}           # фишка → (ревизия, точки, когда)

    def way_keep(tid, rev, pts):
        now = time.time()
        for k in [k for k, v in ways.items() if now - v[2] > WAY_TTL]:
            del ways[k]
        if 2 < len(pts) <= WAY_MAX:
            ways[tid] = (rev, [[round(x, 1), round(y, 1)] for x, y in pts], now)

    def way_of(t, m, role):
        w = ways.get(t["id"])
        if not w or w[0] != t["rev"] or time.time() - w[2] > WAY_TTL:
            return None
        if role != "gm" and any(not K.visible(dict(t, x=x, y=y), m, role) for x, y in w[1]):
            return None
        return w[1]

    K.fx_line, K.way_keep, K.way_of = line, way_keep, way_of
