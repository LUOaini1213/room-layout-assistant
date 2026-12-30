"""裁判。所有做法摆出来的结果都用这一份检查，只看结果，不管是谁摆的。

一件摆好的家具：{'type','w','d','h','x','y','back'}，x、y 是西南角（米），
back 是背面朝哪边（床是床头那边）。
"""
from collections import deque

from . import catalog as C
from .room import OPP, Room, gap, hit

RULES = ('overlap', 'inside', 'door', 'window', 'walk')
RULE_CN = {'overlap': '不重叠', 'inside': '不出房间', 'door': '不挡门', 'window': '不挡窗', 'walk': '走得开'}


def rect(p):
    w, d = C.u(p['w']), C.u(p['d'])
    if p['back'] in 'EW':
        w, d = d, w
    x, y = round(p['x'] / C.CELL), round(p['y'] / C.CELL)
    return (x, y, x + w, y + d)


def grow(r, side, depth):
    """矩形某一边外面 depth 格深的一条。"""
    x0, y0, x1, y1 = r
    return {'N': (x0, y1, x1, y1 + depth), 'S': (x0, y0 - depth, x1, y0),
            'E': (x1, y0, x1 + depth, y1), 'W': (x0 - depth, y0, x0, y1)}[side]


def bed_strip(r, back, side, depth):
    """床边空地：从离床头 0.45 米处到床尾。"""
    s = list(grow(r, side, depth))
    cut = C.u(C.BED_HEAD)
    if back == 'N':
        s[3] -= cut
    elif back == 'S':
        s[1] += cut
    elif back == 'E':
        s[2] -= cut
    else:
        s[0] += cut
    return tuple(s)


def flanks(back):
    return ('W', 'E') if back in 'NS' else ('S', 'N')


def zones(kind, r, back):
    """使用空间。返回若干种方案，满足任一种即可；每种方案是一组矩形，都要空着。"""
    style, depth = C.FURNITURE[kind][4], C.u(C.FURNITURE[kind][5])
    if style == 'front':
        return [[grow(r, OPP[back], depth)]]
    if style == 'side':
        return [[bed_strip(r, back, s, depth)] for s in flanks(back)]
    if style == 'both':
        return [[grow(r, back, depth), grow(r, OPP[back], depth)]]
    return []


class Walk:
    """p 格见方的人能站在哪、从门口能走到哪。"""

    def __init__(self, room, bodies, p):
        self.p = p
        W, D = room.W, room.D
        self.nx, self.ny = W - p + 1, D - p + 1
        blocks = list(bodies) + ([room.notch] if room.notch else [])
        self.ok = [[True] * max(0, self.nx) for _ in range(max(0, self.ny))]
        for b in blocks:
            for y in range(max(0, b[1] - p + 1), min(self.ny, b[3])):
                row = self.ok[y]
                for x in range(max(0, b[0] - p + 1), min(self.nx, b[2])):
                    row[x] = False
        self.seen = {}
        if not room.doors:
            return
        todo = deque(self.starts(room.doors[0]))
        for s in todo:
            self.seen[s] = 0
        while todo:
            x, y = todo.popleft()
            for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= a < self.nx and 0 <= b < self.ny and self.ok[b][a] and (a, b) not in self.seen:
                    self.seen[(a, b)] = self.seen[(x, y)] + 1
                    todo.append((a, b))

    def starts(self, door):
        p, a, b, line = self.p, door['a'], door['b'], door['line']
        need = min(p, b - a)
        out = []
        for s in range(max(0, a - p), b + 1):
            if min(b, s + p) - max(a, s) < need:
                continue
            x, y = {'S': (s, line), 'N': (s, line - p), 'W': (line, s), 'E': (line - p, s)}[door['wall']]
            if 0 <= x < self.nx and 0 <= y < self.ny and self.ok[y][x]:
                out.append((x, y))
        return out

    def dist(self, zone):
        """走到这块空地跟前要几格；走不到返回 None。"""
        best = None
        for y in range(max(0, zone[1] - self.p + 1), min(self.ny, zone[3])):
            for x in range(max(0, zone[0] - self.p + 1), min(self.nx, zone[2])):
                d = self.seen.get((x, y))
                if d is not None and (best is None or d < best):
                    best = d
        return best

    def deep(self, zone):
        """人最多能站进这块空地多少：(站进去的比例, 踏进去几格)。整个人站得进、或者把空地占满了都算 1。"""
        best = (0, 0)
        for x, y in self.seen:
            a, b = min(x + self.p, zone[2]) - max(x, zone[0]), min(y + self.p, zone[3]) - max(y, zone[1])
            if a > 0 and b > 0:
                best = max(best, min((a / min(self.p, zone[2] - zone[0]), a), (b / min(self.p, zone[3] - zone[1]), b)))
        return best


def free_zones(room, bodies, i, kind, back):
    """第 i 件家具真正空着、也在屋里的使用空间方案。"""
    out = []
    for option in zones(kind, bodies[i], back):
        if all(room.inside(z) and not any(hit(z, b) for j, b in enumerate(bodies) if j != i) for z in option):
            out.append(option)
    return out


def hard(room, items, walk=C.WALK):
    """五条硬规矩。返回 {'overlap': [问题...], ...}，空列表就是过了。"""
    if not isinstance(room, Room):
        room = Room(room)
    bodies = [rect(p) for p in items]
    names = [p.get('label') or C.name_of(p) for p in items]
    bad = {k: [] for k in RULES}
    for i, a in enumerate(bodies):
        if not room.inside(a):
            bad['inside'].append(f'{names[i]}超出了房间')
        for j in range(i):
            if hit(a, bodies[j]):
                bad['overlap'].append(f'{names[j]}和{names[i]}叠在一起')
        for o in room.doors:
            if hit(a, room.door_zone(o)):
                bad['door'].append(f'{names[i]}挡住了门')
        for o in room.windows:
            if items[i]['h'] > o['sill'] + 1e-9 and hit(a, room.strip(o, C.u(C.WINDOW_FRONT))):
                bad['window'].append(f'{names[i]}挡住了窗')
    w = Walk(room, bodies, C.u(walk))
    for i, p in enumerate(items):
        if C.FURNITURE[p['type']][4] == 'none':
            continue
        options = free_zones(room, bodies, i, p['type'], p['back'])
        if not options:
            bad['overlap'].append(f'{names[i]}面前要用的空地被占了')
        elif not any(all(w.dist(z) is not None for z in o) for o in options):
            bad['walk'].append(f'走不到{names[i]}跟前')
    for k, o in enumerate(room.doors[1:], 2):
        if not any(s in w.seen for s in w.starts(o)):
            bad['walk'].append(f'走不到第 {k} 扇门')
    return bad


def shallow(room, items):
    """空着、也走得到，但人连一半都站不进去的：[(名字, 能踏进去几米)]。不影响算不算过，只用来提醒。"""
    bodies = [rect(p) for p in items]
    w = Walk(room, bodies, C.u(C.WALK))
    out = []
    for i, p in enumerate(items):
        options = [min(w.deep(z) for z in o) for o in free_zones(room, bodies, i, p['type'], p['back'])]
        if options and 0 < max(options)[0] < 0.5:
            out.append((p.get('label') or C.name_of(p), C.m(max(options)[1])))
    return out


def steps(room, items):
    """从门口走到每件家具跟前的路程，单位米。"""
    bodies = [rect(p) for p in items]
    w = Walk(room, bodies, C.u(C.WALK))
    out = []
    for i, p in enumerate(items):
        ds = [max(w.dist(z) or 0 for z in o) for o in free_zones(room, bodies, i, p['type'], p['back'])
              if all(w.dist(z) is not None for z in o)]
        out.append(C.m(min(ds)) if ds else None)
    return out


# ---- 用户的要求 ----

def look(p):
    """「对着」的方向：沙发、床看正面；书桌、梳妆台看坐着的人，也就是背面。"""
    return p['back'] if p['type'] in C.SEATED else OPP[p['back']]


def ahead(r, side, t):
    """目标 t 是不是整个在 r 的 side 方向上，而且左右对得上一半以上。"""
    if side in 'NS':
        lap, need = min(r[2], t[2]) - max(r[0], t[0]), min(r[2] - r[0], t[2] - t[0])
        front = t[1] >= r[3] if side == 'N' else t[3] <= r[1]
    else:
        lap, need = min(r[3], t[3]) - max(r[1], t[1]), min(r[3] - r[1], t[3] - t[1])
        front = t[0] >= r[2] if side == 'E' else t[2] <= r[0]
    return front and 2 * lap >= need


def facing(p, r, q, t):
    """p 对着家具 q。q 是电视柜时，电视也要朝着 p。"""
    side = look(p)
    if not ahead(r, side, t):
        return False
    return q['type'] != 'tv_stand' or OPP[q['back']] == OPP[side]


def beside_head(r, bed, back):
    """r 贴着床的长边，而且在床头 0.5 米以内。"""
    reach, close = C.u(C.HEAD_ZONE), C.u(C.BESIDE_GAP)
    if back in 'NS':
        side_gap = max(bed[0] - r[2], r[0] - bed[2])
        along = bed[3] - r[1] if back == 'N' else r[3] - bed[1]
        over = min(r[3], bed[3]) - max(r[1], bed[1])
    else:
        side_gap = max(bed[1] - r[3], r[1] - bed[3])
        along = bed[2] - r[0] if back == 'E' else r[2] - bed[0]
        over = min(r[2], bed[2]) - max(r[0], bed[0])
    return 0 <= side_gap <= close and 0 < along <= reach and over > 0


def single_ok(room, w, p, r):
    """只看这一件就能判断的要求。返回 True/False；要看别的家具的返回 None。"""
    k, t = w['kind'], w.get('target')
    touch = C.u(C.TOUCH)
    backs = C.WALLS if p['type'] in C.NO_BACK else (p['back'],)
    if k in ('against_wall', 'not_against_wall'):
        walls = w.get('wall')
        walls = C.WALLS if walls in (None, 'any') else ([walls] if isinstance(walls, str) else list(walls))
        on = any(s in walls and room.wall_gap(r, s)[0] <= touch for s in backs)
        return on if k == 'against_wall' else not on
    if k == 'in_corner':
        on = {s for s in C.WALLS if room.wall_gap(r, s)[0] <= touch}
        return bool(on & {'N', 'S'}) and bool(on & {'E', 'W'})
    if k == 'centered':
        for s in backs:
            g, seg = room.wall_gap(r, s)
            mid = (r[0] + r[2]) / 2 if s in 'NS' else (r[1] + r[3]) / 2
            if g <= touch and abs(mid - (seg[2] + seg[3]) / 2) <= C.u(C.CENTRE):
                return True
        return False
    if k == 'not_facing_door':
        far = max(room.W, room.D)
        return not any(hit(r, room.strip(o, far)) for o in room.doors)
    if k == 'not_under_window':
        for s in backs:
            g, seg = room.wall_gap(r, s)
            lo, hi = (r[0], r[2]) if s in 'NS' else (r[1], r[3])
            if g <= touch and any(o['wall'] == s and o['line'] == seg[1] and min(hi, o['b']) > max(lo, o['a'])
                                  for o in room.windows):
                return False
        return True
    if t in ('window', 'door') and k in ('near', 'far', 'facing'):
        holes = [room.strip(o, 0) for o in (room.windows if t == 'window' else room.doors)]
        if k == 'near':
            limit = C.u(C.NEAR if t == 'window' else C.NEAR_DOOR)
            return any(gap(r, h) <= limit for h in holes)
        if k == 'far':
            return all(gap(r, h) >= C.u(C.FAR) for h in holes)
        return any(ahead(r, look(p), h) for h in holes)
    return None


def pair_ok(w, p, r, q, t):
    """两件家具之间的要求。"""
    k = w['kind']
    if k == 'near':
        return gap(r, t) <= C.u(C.NEAR)
    if k == 'far':
        return gap(r, t) >= C.u(C.FAR)
    if k == 'facing':
        return facing(p, r, q, t)
    if k == 'beside_head':
        return beside_head(r, t, q['back'])
    return False


def open_area(room, bodies, w, d):
    blocks = list(bodies) + [room.door_zone(o) for o in room.doors if o['swing'] == 'in']
    blocks += [room.notch] if room.notch else []
    grid = [[0] * (room.W + 1) for _ in range(room.D + 1)]
    for b in blocks:
        for y in range(max(0, b[1]), min(room.D, b[3])):
            for x in range(max(0, b[0]), min(room.W, b[2])):
                grid[y + 1][x + 1] = 1
    for y in range(1, room.D + 1):
        for x in range(1, room.W + 1):
            grid[y][x] += grid[y - 1][x] + grid[y][x - 1] - grid[y - 1][x - 1]
    for a, b in {(w, d), (d, w)}:
        for y in range(room.D - b + 1):
            for x in range(room.W - a + 1):
                if grid[y + b][x + a] - grid[y][x + a] - grid[y + b][x] + grid[y][x] == 0:
                    return (x, y, x + a, y + b)
    return None


def wish_ok(room, items, w):
    """这条要求做到没有。清单里没有它说的家具，算没做到。"""
    bodies = [rect(p) for p in items]
    k = w['kind']
    if k == 'open_area':
        return open_area(room, bodies, C.u(w['w']), C.u(w['d'])) is not None
    if k == 'aisle':
        return not hard(room, items, walk=w['min'])['walk']
    mine = pick(items, w.get('item'))
    if not mine:
        return False
    results = []
    for i in mine:
        p, r = items[i], bodies[i]
        if k == 'sides_free':
            need = C.u(w.get('min') or C.SIDES_FREE)
            free = 0
            for s in flanks(p['back']):
                z = bed_strip(r, p['back'], s, need)
                free += room.inside(z) and not any(hit(z, b) for j, b in enumerate(bodies) if j != i)
            results.append(free >= int(w.get('n') or 2))
            continue
        one = single_ok(room, w, p, r)
        if one is None:
            others = [j for j in pick(items, w.get('target')) if j != i]
            rs = [pair_ok(w, p, r, items[j], bodies[j]) for j in others]
            one = bool(rs) and (all(rs) if k == 'far' else any(rs))
        results.append(bool(one))
    return any(results) if w.get('which') == 'any' else all(results)


def pick(items, kind):
    """要求里点名的家具是哪几件。种类完全一样的优先；没有再找同一类的（沙发、床、餐桌）。"""
    exact = [i for i, p in enumerate(items) if p['type'] == kind]
    if exact or kind not in C.FURNITURE:
        return exact
    return [i for i, p in enumerate(items) if C.same_kind(kind, p['type'])]


def furniture_diff(asked, have):
    """清单对不对：返回 (少了什么, 多了什么)。同一类家具按尺寸配对。"""
    asked, have = C.expand(asked), [dict(p) for p in have]
    missing = []
    for a in asked:
        for h in have:
            if C.same_kind(a['type'], h['type']) and {C.u(a['w']), C.u(a['d'])} == {C.u(h['w']), C.u(h['d'])}:
                have.remove(h)
                break
        else:
            missing.append(a['label'])
    return missing, [C.name_of(h) for h in have]
