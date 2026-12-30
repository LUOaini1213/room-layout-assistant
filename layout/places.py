"""给每件家具列出所有「单看自己没问题」的候选位置，求解器和写死的规则共用这一份。"""
from . import catalog as C
from .check import grow, hit, rect, single_ok, zones
from .room import OPP

FREE = C.TABLES + ('coffee_table', 'side_table', 'armchair', 'sofa_2', 'sofa_3')
MAX_FREE = 600       # 能放在屋子中间的家具，位置太多时把间隔放大到不超过这个数


class Place:
    __slots__ = ('r', 'back', 'zones', 'item', 'free', '_d')

    def __init__(self, item, r, back, zs, free=False):
        self.item, self.r, self.back, self.zones, self.free = item, r, back, zs, free
        self._d = None

    def dict(self):
        if self._d is None:
            self._d = {**self.item, 'x': C.m(self.r[0]), 'y': C.m(self.r[1]), 'back': self.back}
        return self._d


def _fits(room, item, r):
    if not room.inside(r):
        return False
    if any(hit(r, room.door_zone(o)) for o in room.doors):
        return False
    return not any(item['h'] > o['sill'] + 1e-9 and hit(r, room.strip(o, C.u(C.WINDOW_FRONT)))
                   for o in room.windows)


def _add(out, room, item, r, back, free=False):
    if not _fits(room, item, r):
        return
    options = zones(item['type'], r, back)
    if not options:
        out.append(Place(item, r, back, [], free))
    for zs in options:                      # 床的左右两边各算一种
        if all(room.inside(z) for z in zs):
            out.append(Place(item, r, back, zs, free))


def places(room, item, near=None, step=None):
    """near=(x, y, 半径) 时只列附近的位置，间隔 5 厘米，用来做最后的微调。"""
    w, d = C.u(item['w']), C.u(item['d'])
    out = []
    backs = ('N', 'E') if item['type'] in C.TABLES + ('coffee_table', 'side_table') else C.WALLS
    for back in backs:
        bw, bd = (w, d) if back in 'NS' else (d, w)
        if item['type'] not in FREE:
            for side, line, lo, hi in room.segments:
                if side != back:
                    continue
                for a in range(lo, hi - (bw if side in 'NS' else bd) + 1):
                    x, y = {'S': (a, line), 'N': (a, line - bd), 'W': (line, a), 'E': (line - bw, a)}[side]
                    if near and max(abs(x - near[0]), abs(y - near[1])) > near[2]:
                        continue
                    _add(out, room, item, (x, y, x + bw, y + bd), back)
            continue
        if near:
            for x in range(near[0] - near[2], near[0] + near[2] + 1):
                for y in range(near[1] - near[2], near[1] + near[2] + 1):
                    _add(out, room, item, (x, y, x + bw, y + bd), back, True)
            continue
        st = step or 2
        while not step and ((room.W - bw) // st + 2) * ((room.D - bd) // st + 2) * len(backs) > MAX_FREE:
            st += 1
        for x in sorted({*range(0, room.W - bw + 1, st), room.W - bw}):
            for y in sorted({*range(0, room.D - bd + 1, st), room.D - bd}):
                _add(out, room, item, (x, y, x + bw, y + bd), back, True)
    return out


def comfort(room, p, items):
    """舒服分里只看自己就能算的部分，几分到十几分。用户没提的事按常理来。"""
    t, d = p.item['type'], p.dict()
    s = 0.0

    def ok(kind, **kw):
        return single_ok(room, {'kind': kind, 'item': t, **kw}, d, p.r)
    types = {i['type'] for i in items}
    if t in C.BEDS:
        s += 4 * ok('not_facing_door') + 2 * ok('not_under_window') + ok('centered')
        s += 2 * (room.doors[0]['wall'] != p.back)
    elif t in ('desk', 'dresser', 'plant', 'piano'):
        s += 3 * (bool(room.windows) and ok('near', target='window')) + ok('in_corner')
    elif t in ('wardrobe', 'bookshelf', 'storage', 'chest', 'fridge', 'other'):
        s += 3 * ok('in_corner')
    elif t == 'shoe_cabinet':
        s += 5 * ok('near', target='door')
    elif t in C.SOFAS + ('tv_stand',):
        s += 3 * ok('against_wall') + 2 * ok('centered') + ok('not_facing_door')
        if t == 'tv_stand':
            s += 2 * ok('not_under_window')
    elif t in C.TABLES:
        s += 2 * (not ok('in_corner'))
    if t not in C.TABLES and p.free and 'tv_stand' not in types and t != 'coffee_table':
        s -= 2 * (not ok('against_wall'))
    if p.zones and room.doors:                # 少绕路：离门每米扣一点
        door = room.strip(room.doors[0], 1)
        z = p.zones[0]
        s -= 0.6 * C.CELL * (abs((z[0] + z[2]) - (door[0] + door[2])) + abs((z[1] + z[3]) - (door[1] + door[3]))) / 2
    return s


def pair_comfort(items):
    """两件之间的常理：(甲, 乙, 分数, 判断)。"""
    from .check import ahead, beside_head, facing, gap
    beds = [i for i, a in enumerate(items) if a['type'] in C.BEDS]
    sofas = [i for i, a in enumerate(items) if a['type'] in ('sofa_2', 'sofa_3')] or \
        [i for i, a in enumerate(items) if a['type'] == 'armchair']
    out = []

    def table_fits(p, q):                      # 茶几在沙发正前方 0.3 到 0.5 米，左右对正
        side = OPP[q.back]
        if not ahead(q.r, side, p.r):
            return False
        g = gap(p.r, q.r)
        a, c = (0, 1) if q.back in 'NS' else (1, 0)          # a 是沙发的长边方向
        return 6 <= g <= 10 and p.r[a + 2] - p.r[a] >= p.r[c + 2] - p.r[c] and \
            abs(p.r[a] + p.r[a + 2] - q.r[a] - q.r[a + 2]) <= 6

    def lined_up(p, q):                        # 沙发和电视的中心大致在一条线上
        a = 0 if q.back in 'NS' else 1
        return facing(p.dict(), p.r, q.dict(), q.r) and abs(p.r[a] + p.r[a + 2] - q.r[a] - q.r[a + 2]) <= 6

    for i, a in enumerate(items):
        if a['type'] in ('nightstand',) and beds:
            out.append((i, beds, 14, lambda p, q: beside_head(p.r, q.r, q.back)))
        if a['type'] == 'coffee_table' and sofas:
            out.append((i, sofas[:1], 12, table_fits))
        if i in sofas:
            tv = [j for j, b in enumerate(items) if b['type'] == 'tv_stand']
            if tv:
                out.append((i, tv, 12, lambda p, q: facing(p.dict(), p.r, q.dict(), q.r)))
                out.append((i, tv, 6, lined_up))
    return out


__all__ = ['Place', 'places', 'comfort', 'pair_comfort', 'rect', 'grow']
