"""求解器摆放：每件家具从候选位置里挑一个，用 OR-Tools CP-SAT。做法见 DESIGN.md。"""
import time

import numpy as np
from ortools.sat.python import cp_model

from . import catalog as C
from .check import RULES, Walk, bed_strip, flanks, hard, pair_ok, rect, single_ok, steps, wish_ok
from .places import comfort, pair_comfort, places
from .room import Room

WISH = 1000
THREADS = 2


def _boxes(rs):
    return np.array(rs, dtype=np.int32).reshape(-1, 4)


def _hits(a, b):
    """a 里每个矩形和 b 里每个矩形压没压上，返回真假表。"""
    a, b = a[:, None, :], b[None, :, :]
    return (a[..., 0] < b[..., 2]) & (b[..., 0] < a[..., 2]) & (a[..., 1] < b[..., 3]) & (b[..., 1] < a[..., 3])


def same(items, kind):
    exact = [i for i, a in enumerate(items) if a['type'] == kind]
    return exact or [i for i, a in enumerate(items) if C.same_kind(kind, a['type'])]


class Tables:
    """候选位置之间的关系先算成表：谁和谁打架、谁挨着谁算做到要求。求解和找起点都查这几张表。"""

    def __init__(self, room, items, wishes, cands):
        self.room, self.items, self.wishes, self.cands = room, items, wishes, cands
        self.boxes = [_boxes([p.r for p in cs]) for cs in cands]
        self.zone = []
        for cs in cands:
            depth = max((len(p.zones) for p in cs), default=0)
            self.zone.append([_boxes([p.zones[q] if q < len(p.zones) else (0, 0, 0, 0) for p in cs]) for q in range(depth)])
        self.comfort = [np.array([comfort(room, p, items) for p in cs]) for cs in cands]
        self.likes = pair_comfort(items)
        self._clash, self._pair, self._one = {}, {}, {}

    def clash(self, i, j):
        if (i, j) not in self._clash:
            bad = _hits(self.boxes[i], self.boxes[j])
            for z in self.zone[i]:
                bad = bad | _hits(z, self.boxes[j])
            for z in self.zone[j]:
                bad = bad | _hits(self.boxes[i], z)
            self._clash[i, j], self._clash[j, i] = bad, bad.T
        return self._clash[i, j]

    def pair(self, key, i, j, test):
        k = (key, i, j)
        if k not in self._pair:
            self._pair[k] = np.array([[bool(test(p, q)) for q in self.cands[j]] for p in self.cands[i]], dtype=bool)
        return self._pair[k]

    def one(self, n, i):
        """第 n 条要求只看第 i 件自己：每个位置做没做到；要看别的家具的返回 None。"""
        if (n, i) not in self._one:
            w = self.wishes[n]
            v = [single_ok(self.room, w, p.dict(), p.r) for p in self.cands[i]]
            self._one[n, i] = None if v and v[0] is None else np.array(v, dtype=bool)
        return self._one[n, i]

    def wish_pair(self, n, i, j):
        w = self.wishes[n]
        return self.pair(('w', n), i, j, lambda p, q: pair_ok(w, p.dict(), p.r, q.dict(), q.r))


class Model:
    """rows[i] 是第 i 件家具这次用到的候选编号（全用或者抽掉一部分）。"""

    def __init__(self, tab, walk=None, comfort_on=True, grid=5, rows=None):
        self.tab, self.room, self.items, self.wishes = tab, tab.room, tab.items, tab.wishes
        self.rows = rows or [np.arange(len(cs)) for cs in tab.cands]
        self.cands = [[tab.cands[i][k] for k in r] for i, r in enumerate(self.rows)]
        self.boxes = [tab.boxes[i][r] for i, r in enumerate(self.rows)]
        m = self.m = cp_model.CpModel()
        self.c = [[m.NewBoolVar('') for _ in cs] for cs in self.cands]
        self.net = None
        for v in self.c:
            m.AddExactlyOne(v)
        self.obj = []
        for i in range(len(self.items)):
            for j in range(i):
                self._forbid(i, j, tab.clash(i, j)[np.ix_(self.rows[i], self.rows[j])])
        for n, w in enumerate(self.wishes):
            self.obj.append(WISH * self._wish(n, w))
        if comfort_on:
            self._comfort()
        if walk:
            self._walk(walk, grid)
        if self.obj:
            m.Maximize(sum(self.obj))

    def _forbid(self, i, j, bad):
        """bad[k][l] 为真：第 i 件的第 k 个位置和第 j 件的第 l 个位置不能同时选。"""
        if bad.shape[0] > bad.shape[1]:
            i, j, bad = j, i, bad.T
        for k, row in enumerate(bad):
            hits = np.flatnonzero(row)
            if len(hits):
                self.m.AddAtMostOne([self.c[i][k]] + [self.c[j][x] for x in hits])

    def _pair(self, i, tables):
        """第 i 件和别的某一件配得上。tables 是 [(第几件, 配不配表)]，返回 0/1 变量。"""
        m, s = self.m, self.m.NewBoolVar('')
        tables = [(j, t[np.ix_(self.rows[i], self.rows[j])]) for j, t in tables]
        for k in range(len(self.cands[i])):
            good = [self.c[j][x] for j, t in tables for x in np.flatnonzero(t[k])]
            m.Add(self.c[i][k] + s <= 1 + sum(good))
        return s

    def _wish(self, n, w):
        m, k = self.m, w['kind']
        s = m.NewBoolVar(k)
        if k == 'aisle':                       # 在外层换净宽处理
            m.Add(s == 0)
            return s
        if k == 'open_area':
            W, D = C.u(w['w']), C.u(w['d'])
            spots = []
            blocks = [self.room.door_zone(o) for o in self.room.doors if o['swing'] == 'in']
            from .room import hit
            for a, b in {(W, D), (D, W)}:
                for x in range(0, self.room.W - a + 1, 2):
                    for y in range(0, self.room.D - b + 1, 2):
                        r = (x, y, x + a, y + b)
                        if self.room.inside(r) and not any(hit(r, q) for q in blocks):
                            spots.append(r)
            v = [m.NewBoolVar('') for _ in spots]
            m.Add(sum(v) == s)
            if spots:
                for i in range(len(self.items)):
                    bad = _hits(self.boxes[i], _boxes(spots))
                    for q, row in enumerate(bad):
                        hits = np.flatnonzero(row)
                        if len(hits):
                            m.AddAtMostOne([self.c[i][q]] + [v[x] for x in hits])
            return s
        mine = same(self.items, w.get('item'))
        if not mine:
            m.Add(s == 0)
            return s
        lits = []
        for i in mine:
            lits.append(self._wish_one(n, w, i))
        if w.get('which') == 'any':
            m.Add(sum(lits) >= s)
        else:
            for x in lits:
                m.AddImplication(s, x)
        return s

    def _wish_one(self, n, w, i):
        m, k = self.m, w['kind']
        s = m.NewBoolVar('')
        cs = self.cands[i]
        if k == 'sides_free':
            need, sides = C.u(w.get('min') or C.SIDES_FREE), int(w.get('n') or 2)
            for q, p in enumerate(cs):
                strips = [bed_strip(p.r, p.back, a, need) for a in flanks(p.back)]
                free = []
                for z in strips:
                    f = m.NewBoolVar('') if self.room.inside(z) else 0
                    if self.room.inside(z):
                        for j in range(len(self.items)):
                            if j != i:
                                hits = np.flatnonzero(_hits(_boxes([z]), self.boxes[j])[0])
                                if len(hits):
                                    m.AddAtMostOne([f] + [self.c[j][x] for x in hits])
                    free.append(f)
                m.Add(sum(free) >= sides).OnlyEnforceIf([s, self.c[i][q]])
            return s
        ok = self.tab.one(n, i)
        if ok is None:
            others = [j for j in same(self.items, w.get('target')) if j != i]
            if not others:
                m.Add(s == 0)
            elif k == 'far':
                for j in others:
                    m.AddImplication(s, self._pair(i, [(j, self.tab.wish_pair(n, i, j))]))
            else:
                m.AddImplication(s, self._pair(i, [(j, self.tab.wish_pair(n, i, j)) for j in others]))
            return s
        m.Add(sum(self.c[i][q] for q in np.flatnonzero(ok[self.rows[i]])) >= s)
        return s

    def _comfort(self):
        for i, rows in enumerate(self.rows):
            for q, v in enumerate(np.rint(self.tab.comfort[i][rows] * 4).astype(int)):
                if v:
                    self.obj.append(int(v) * self.c[i][q])
        for n, (i, others, score, test) in enumerate(self.tab.likes):
            self.obj.append(4 * score * self._pair(i, [(j, self.tab.pair(('c', n), i, j, test)) for j in others]))

    def _walk(self, p, g):
        """人站的位置连成网。r=1 表示能走到；每个能走到的点都要有一个更早走到的邻居。"""
        room, m = self.room, self.m
        W, D = room.W - p, room.D - p
        if W < 0 or D < 0:
            m.AddBoolOr([])
            return
        xs, ys = {*range(0, W + 1, g), W}, {*range(0, D + 1, g), D}
        for o in room.doors:
            mid = (o['a'] + o['b'] - p) // 2
            if o['wall'] in 'NS':
                xs.add(max(0, min(W, mid)))
                ys.add(min(D, max(0, o['line'] if o['wall'] == 'S' else o['line'] - p)))
            else:
                ys.add(max(0, min(D, mid)))
                xs.add(min(W, max(0, o['line'] if o['wall'] == 'W' else o['line'] - p)))
        if room.notch:
            for x in (room.notch[0] - p, room.notch[2]):
                xs |= {x} if 0 <= x <= W else set()
            for y in (room.notch[1] - p, room.notch[3]):
                ys |= {y} if 0 <= y <= D else set()
        xs, ys = sorted(xs), sorted(ys)
        from .room import hit
        node = {}
        for a, x in enumerate(xs):
            for b, y in enumerate(ys):
                if not (room.notch and hit((x, y, x + p, y + p), room.notch)):
                    node[a, b] = (x, y, x + p, y + p)
        keys = list(node)
        r = {k: m.NewBoolVar('') for k in keys}
        sq = _boxes([node[k] for k in keys])
        for i in range(len(self.items)):
            cover = _hits(sq, self.boxes[i])
            for q, k in enumerate(keys):
                hits = np.flatnonzero(cover[q])
                if len(hits):
                    m.AddAtMostOne([r[k]] + [self.c[i][x] for x in hits])
        empty = Walk(room, [], p)
        roots = {s for s in empty.starts(room.doors[0])}
        order = {k: m.NewIntVar(0, len(keys), '') for k in keys}
        self.net = (node, r, order, roots, {})
        for a, b in keys:
            if node[a, b][:2] in roots:
                continue
            arcs = []
            for q in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                if q in node:
                    v = m.NewBoolVar('')
                    m.AddImplication(v, r[q])
                    m.Add(order[a, b] >= order[q] + 1).OnlyEnforceIf(v)
                    arcs.append(v)
                    self.net[4][q, (a, b)] = v
            m.AddBoolOr(arcs + [r[a, b].Not()])
        for o in room.doors[1:]:
            goal = {s for s in empty.starts(o)}
            m.AddBoolOr([r[k] for k in keys if node[k][:2] in goal])
        for i, cs in enumerate(self.cands):
            depth = max((len(c.zones) for c in cs), default=0)
            for z in range(depth):
                touch = _hits(_boxes([c.zones[z] for c in cs]), sq)
                for q in range(len(cs)):
                    m.AddBoolOr([r[keys[x]] for x in np.flatnonzero(touch[q])] + [self.c[i][q].Not()])

    def _hint(self, hint):
        for i, h in enumerate(hint):
            for q, p in enumerate(self.cands[i]):
                self.m.AddHint(self.c[i][q], int(p is h or (p.r == h.r and p.back == h.back and p.zones == h.zones)))
        if not self.net:
            return
        from .room import hit
        node, r, order, roots, arcs = self.net
        free = {k for k, s in node.items() if not any(hit(s, h.r) for h in hint)}
        level = {k: 0 for k in free if node[k][:2] in roots}
        todo, parent = list(level), {}
        for k in todo:
            for q in ((k[0] + 1, k[1]), (k[0] - 1, k[1]), (k[0], k[1] + 1), (k[0], k[1] - 1)):
                if q in free and q not in level:
                    level[q], parent[q] = level[k] + 1, k
                    todo.append(q)
        for k in node:
            self.m.AddHint(r[k], int(k in level))
            self.m.AddHint(order[k], level.get(k, 0))
        for (q, k), v in arcs.items():
            self.m.AddHint(v, int(parent.get(k) == q))

    def run(self, seconds, hint=None):
        s = cp_model.CpSolver()
        s.parameters.max_time_in_seconds = seconds
        s.parameters.num_workers = THREADS
        s.parameters.random_seed = 7
        s.parameters.relative_gap_limit = 0.0
        if hint:
            self._hint(hint)
        code = s.Solve(self.m)
        if code not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return ('none' if code == cp_model.INFEASIBLE else 'timeout'), None, s
        got = [next(p for v, p in zip(self.c[i], self.cands[i]) if s.Value(v)) for i in range(len(self.items))]
        return ('best' if code == cp_model.OPTIMAL else 'ok'), got, s


def thin(tab, start):
    """加上走路以后模型大得多：候选位置先隔 10 厘米留一个（顶到墙角的、起点用到的都留），最后再按 5 厘米微调。"""
    out = []
    for i, cs in enumerate(tab.cands):
        W, D = tab.room.W, tab.room.D
        keep = [k for k, p in enumerate(cs) if len(cs) <= 60 or (start and k == start[i]) or
                all(v % 2 == 0 or v == 0 or e == end for v, e, end in ((p.r[0], p.r[2], W), (p.r[1], p.r[3], D)))
                or p.back in 'NS' and p.r[0] % 2 == 0 or p.back in 'EW' and p.r[1] % 2 == 0]
        out.append(np.array(keep))
    return out


def find_start(tab, walk, seconds, enough, seed=7):
    """找一个走得开的起点：换着顺序一件件放，放很多遍，记下做到要求最多的一次。

    返回 (做到几条, 每件的候选编号)。enough 条就提前停。求解器从这里往上改进，所以不会比它差。
    """
    rnd, t0, best = np.random.default_rng(seed), time.time(), None
    n = len(tab.items)
    area = np.array([it['w'] * it['d'] for it in tab.items])
    base = [c.copy() for c in tab.comfort]
    links = []                                    # (甲, 乙, 分, 表)：甲选第 k 个、乙选第 l 个时加分
    for k, (i, others, v, test) in enumerate(tab.likes):
        links += [(i, j, v, tab.pair(('c', k), i, j, test)) for j in others]
    for k, w in enumerate(tab.wishes):
        for i in same(tab.items, w.get('item')) if w.get('item') else []:
            if w['kind'] == 'sides_free':
                for q, p in enumerate(tab.cands[i]):
                    free = [bed_strip(p.r, p.back, s, C.u(w.get('min') or C.SIDES_FREE)) for s in flanks(p.back)]
                    base[i][q] += 100 * (sum(tab.room.inside(z) for z in free) >= int(w.get('n') or 2))
                continue
            ok = tab.one(k, i)
            if ok is not None:
                base[i] += 100 * ok
            else:
                links += [(i, j, 100, tab.wish_pair(k, i, j)) for j in same(tab.items, w.get('target')) if j != i]
    tries = 0
    while time.time() - t0 < seconds and tries < 1500:
        heat = 0 if not tries and seed == 7 else rnd.uniform(.3, 1)
        order = np.argsort(-area * (1 + heat * rnd.uniform(-1.5, 1.5, n)))
        tries += 1
        put = {}
        for i in order:
            s = base[i] + heat * 14 * rnd.random(len(base[i]))
            for j, q in put.items():
                s[tab.clash(i, j)[:, q]] = -1e9
            for a, b, v, t in links:
                if a == i and b in put:
                    s += v * t[:, put[b]]
                elif b == i and a in put:
                    s += v * t[put[a]]
            q = int(np.argmax(s))
            if s[q] < -1e8:
                break
            put[i] = q
        if len(put) < n:
            continue
        out = [tab.cands[i][put[i]].dict() for i in range(n)]
        if any(hard(tab.room, out, walk)[k] for k in RULES):
            continue
        v = sum(wish_ok(tab.room, out, w) for w in tab.wishes if w['kind'] != 'aisle')
        if best is None or v > best[0]:
            best = (v, [put[i] for i in range(n)])
        if v >= enough:
            break
    return best


def anywhere_infeasible(room, items, seconds=8):
    """换一个模型核实「摆不下」：家具可以放在任何位置（不要求靠墙），不管走路，只看放不放得进。

    返回 True 表示证明了无解。
    """
    m = cp_model.CpModel()
    boxes, zoned = [], []
    from .check import zones
    for it in items:
        w, d = C.u(it['w']), C.u(it['d'])
        x, y = m.NewIntVar(0, room.W, ''), m.NewIntVar(0, room.D, '')
        modes = []
        for back in C.WALLS:
            bw, bd = (w, d) if back in 'NS' else (d, w)
            for zs in zones(it['type'], (0, 0, bw, bd), back) or [[]]:
                all_r = [(0, 0, bw, bd)] + list(zs)
                lo_x, lo_y = -min(r[0] for r in all_r), -min(r[1] for r in all_r)
                hi_x, hi_y = room.W - max(r[2] for r in all_r), room.D - max(r[3] for r in all_r)
                if lo_x > hi_x or lo_y > hi_y:
                    continue
                v = m.NewBoolVar('')
                m.Add(x >= lo_x).OnlyEnforceIf(v)
                m.Add(x <= hi_x).OnlyEnforceIf(v)
                m.Add(y >= lo_y).OnlyEnforceIf(v)
                m.Add(y <= hi_y).OnlyEnforceIf(v)
                modes.append((v, bw, bd, zs))
        if not modes:
            return True
        m.AddExactlyOne([v for v, *_ in modes])
        bx = [m.NewOptionalFixedSizeIntervalVar(x, bw, v, '') for v, bw, bd, _ in modes]
        by = [m.NewOptionalFixedSizeIntervalVar(y, bd, v, '') for v, bw, bd, _ in modes]
        boxes.append((bx, by))
        zoned.append([(m.NewOptionalFixedSizeIntervalVar(x + z[0], z[2] - z[0], v, ''),
                       m.NewOptionalFixedSizeIntervalVar(y + z[1], z[3] - z[1], v, ''))
                      for v, _, _, zs in modes for z in zs])
    fixed = [room.door_zone(o) for o in room.doors] + ([room.notch] if room.notch else [])
    fx = [m.NewFixedSizeIntervalVar(r[0], r[2] - r[0], '') for r in fixed]
    fy = [m.NewFixedSizeIntervalVar(r[1], r[3] - r[1], '') for r in fixed]
    # 门前的空地和凹角可能互相压着，各自单独和家具比
    for a, b in zip(fx, fy):
        m.AddNoOverlap2D([a] + [v for bx, _ in boxes for v in bx], [b] + [v for _, by in boxes for v in by])
    if not fixed:
        m.AddNoOverlap2D([v for bx, _ in boxes for v in bx], [v for _, by in boxes for v in by])
    for i, zs in enumerate(zoned):
        for zx, zy in zs:
            m.AddNoOverlap2D([zx] + [v for j, (bx, _) in enumerate(boxes) if j != i for v in bx],
                             [zy] + [v for j, (_, by) in enumerate(boxes) if j != i for v in by])
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = seconds
    s.parameters.num_workers = THREADS
    s.parameters.random_seed = 7
    return s.Solve(m) == cp_model.INFEASIBLE


def _try(room, items, wishes, walk, seconds, comfort_on=True, cands=None):
    """先不管走路解一次；走不开再把走路加进去。返回 (状态, 位置)。"""
    cands = cands or [places(room, it) for it in items]
    if any(not c for c in cands):
        return 'none', None
    tab = Tables(room, items, wishes, cands)
    real = [w for w in wishes if w['kind'] != 'aisle']

    def met(ps):
        out = [p.dict() for p in ps]
        return sum(wish_ok(room, out, w) for w in real)

    def pick(start):
        return start and [cs[k] for cs, k in zip(cands, start[1])]
    start = find_start(tab, walk, seconds * 0.5, len(real))        # 先找个能用的给求解器垫底，全做到就提前停
    if start and start[0] == len(real) and not comfort_on:
        return 'ok', pick(start)
    state, got, _ = Model(tab, None, comfort_on).run(seconds, pick(start))
    if state == 'none':
        return state, None
    if got and not hard(room, [p.dict() for p in got], walk)['walk'] and (not start or met(got) >= start[0]):
        return state, got
    most = met(got) if got else len(real)         # 不管走路时能做到几条，这是上限
    sure = state == 'best' and not comfort_on     # 上限是证明过的：够到它就是最好

    def tag(n):
        return 'best' if sure and n >= most else 'ok'
    if not start or start[0] < most:
        more = find_start(tab, walk, seconds * 0.5, most, seed=11)
        start = more if more and (not start or more[0] > start[0]) else start
    if start and start[0] >= most and not comfort_on:
        return tag(start[0]), pick(start)
    state, got, _ = Model(tab, C.u(walk), comfort_on, 5, thin(tab, start and start[1])).run(
        seconds / 2 if start and start[0] >= most else seconds, pick(start))
    if got and not hard(room, [p.dict() for p in got], walk)['walk'] and (not start or met(got) >= start[0]):
        return tag(met(got)), got
    if start:
        return tag(start[0]), pick(start)
    state, got, _ = Model(tab, C.u(walk), comfort_on, 3).run(seconds)
    if got:
        return 'ok', got
    return ('walk' if state == 'none' else 'timeout'), None


def arrange(spec, furniture, wishes, seconds=5, polish=True, keep=None):
    """摆一间房。keep 是锁住不动的家具（下标: 摆好的样子）。返回结果字典。"""
    t0 = time.time()
    room = spec if isinstance(spec, Room) else Room(spec)
    items = C.expand(furniture)
    if not items:
        return {'status': 'impossible', 'items': [], 'done': [], 'proof': 'empty', 'drop': None, 'seconds': 0}
    cands = None
    if keep:
        cands = [[p for p in places(room, it) if i not in keep or (p.r == rect(keep[i]) and p.back == keep[i]['back'])]
                 or places(room, it) for i, it in enumerate(items)]
    aisle = [w for w in wishes if w['kind'] == 'aisle']
    best = None
    widths = [max([C.WALK] + [w['min'] for w in aisle])] + ([C.WALK] if aisle else [])
    state = 'none'
    for walk in dict.fromkeys(widths):
        state, got = _try(room, items, wishes, walk, seconds, cands=cands)
        if not got:
            continue
        done = [wish_ok(room, [p.dict() for p in got], w) for w in wishes]
        if best is None or sum(done) > sum(best[1]):
            best = (got, done, state, walk)
        if all(done):
            break
    if best is None:
        return dict(_impossible(room, items, state, seconds), seconds=round(time.time() - t0, 2))
    got, done, state, walk = best
    if polish and not keep:
        got, done = _polish(room, items, wishes, got, done, walk, seconds)
    out = [p.dict() for p in got]
    bad = hard(room, out)
    return {'status': 'ok' if not any(bad[k] for k in RULES) else 'broken', 'items': out, 'done': done,
            'optimal': state == 'best', 'proof': None, 'drop': None, 'steps': steps(room, out),
            'seconds': round(time.time() - t0, 2)}


def _polish(room, items, wishes, got, done, walk, seconds):
    """在附近 20 厘米里按 5 厘米一格再调一次，把大间隔列位置带来的歪斜收回来。"""
    near = [places(room, it, near=(p.r[0], p.r[1], 4)) for it, p in zip(items, got)]
    near = [n if any(q.r == p.r and q.back == p.back for q in n) else n + [p] for n, p in zip(near, got)]
    state, got2 = _try(room, items, wishes, walk, min(seconds, 3), cands=near)
    if not got2:
        return got, done
    done2 = [wish_ok(room, [p.dict() for p in got2], w) for w in wishes]
    if sum(done2) < sum(done) or any(hard(room, [p.dict() for p in got2])[k] for k in RULES):
        return got, done
    return got2, done2


def _impossible(room, items, state, seconds):
    """摆不下：核实一遍，再试试去掉哪一件就能摆下。"""
    proof = 'timeout' if state == 'timeout' else 'walk' if state == 'walk' else 'wall'
    if state == 'none' and anywhere_infeasible(room, items):
        proof = 'proved'
    drop, t0 = None, time.time()
    size = sorted(range(len(items)), key=lambda i: items[i]['w'] * items[i]['d'])
    if len(items) > 1:
        for i in size:
            rest = [it for j, it in enumerate(items) if j != i]
            if time.time() - t0 < 2 * seconds and _try(room, rest, [], C.WALK, 2, comfort_on=False)[1]:
                drop = items[i]['label']
                break
    alone = [it['label'] for it in items if not places(room, it)]
    return {'status': 'impossible', 'items': [], 'done': [], 'proof': proof, 'drop': drop, 'alone': alone}
