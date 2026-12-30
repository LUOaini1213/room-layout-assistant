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


class Model:
    def __init__(self, room, items, wishes, cands, walk=None, comfort_on=True, grid=5):
        self.room, self.items, self.wishes, self.cands = room, items, wishes, cands
        m = self.m = cp_model.CpModel()
        self.c = [[m.NewBoolVar('') for _ in cs] for cs in cands]
        for v in self.c:
            m.AddExactlyOne(v)
        self.boxes = [_boxes([p.r for p in cs]) for cs in cands]
        self.obj = []
        self._no_clash()
        self.wish_vars = [self._wish(w) for w in wishes]
        for s in self.wish_vars:
            self.obj.append(WISH * s)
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

    def _no_clash(self):
        n = len(self.items)
        zone = []
        for cs in self.cands:
            depth = max((len(p.zones) for p in cs), default=0)
            zone.append([_boxes([p.zones[q] if q < len(p.zones) else (0, 0, 0, 0) for p in cs]) for q in range(depth)])
        for i in range(n):
            for j in range(i):
                bad = _hits(self.boxes[i], self.boxes[j])
                for z in zone[i]:
                    bad |= _hits(z, self.boxes[j])
                for z in zone[j]:
                    bad |= _hits(self.boxes[i], z)
                self._forbid(i, j, bad)

    def _pick(self, kind):
        exact = [i for i, a in enumerate(self.items) if a['type'] == kind]
        return exact or [i for i, a in enumerate(self.items) if C.same_kind(kind, a['type'])]

    def _pair(self, i, others, test):
        """第 i 件和 others 里某一件满足 test，返回 0/1 变量。"""
        m, s = self.m, self.m.NewBoolVar('')
        for k, p in enumerate(self.cands[i]):
            good = [self.c[j][x] for j in others for x, q in enumerate(self.cands[j]) if test(p, q)]
            m.Add(self.c[i][k] + s <= 1 + sum(good))
        return s

    def _wish(self, w):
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
        mine = self._pick(w.get('item'))
        if not mine:
            m.Add(s == 0)
            return s
        lits = []
        for i in mine:
            lits.append(self._wish_one(w, i))
        if w.get('which') == 'any':
            m.Add(sum(lits) >= s)
        else:
            for x in lits:
                m.AddImplication(s, x)
        return s

    def _wish_one(self, w, i):
        m, k = self.m, w['kind']
        s = m.NewBoolVar('')
        cs = self.cands[i]
        if k == 'sides_free':
            need, n = C.u(w.get('min') or C.SIDES_FREE), int(w.get('n') or 2)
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
                m.Add(sum(free) >= n).OnlyEnforceIf([s, self.c[i][q]])
            return s
        ok = [single_ok(self.room, w, p.dict(), p.r) for p in cs]
        if ok and ok[0] is None:
            others = [j for j in self._pick(w.get('target')) if j != i]
            if not others:
                m.Add(s == 0)
                return s

            def test(p, q):
                return pair_ok(w, p.dict(), p.r, q.dict(), q.r)
            if k == 'far':
                for j in others:
                    m.AddImplication(s, self._pair(i, [j], test))
            else:
                m.AddImplication(s, self._pair(i, others, test))
            return s
        m.Add(sum(self.c[i][q] for q, good in enumerate(ok) if good) >= s)
        return s

    def _comfort(self):
        for i, cs in enumerate(self.cands):
            for q, p in enumerate(cs):
                v = int(round(comfort(self.room, p, self.items) * 4))
                if v:
                    self.obj.append(v * self.c[i][q])
        for i, others, score, test in pair_comfort(self.items):
            self.obj.append(4 * score * self._pair(i, others, test))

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

    def run(self, seconds, hint=None):
        s = cp_model.CpSolver()
        s.parameters.max_time_in_seconds = seconds
        s.parameters.num_workers = THREADS
        s.parameters.random_seed = 7
        s.parameters.relative_gap_limit = 0.0
        if hint:
            for i, h in enumerate(hint):
                for q, p in enumerate(self.cands[i]):
                    self.m.AddHint(self.c[i][q], int(p.r == h[0] and p.back == h[1]))
        code = s.Solve(self.m)
        if code not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return ('none' if code == cp_model.INFEASIBLE else 'timeout'), None, s
        got = [next(p for v, p in zip(self.c[i], self.cands[i]) if s.Value(v)) for i in range(len(self.items))]
        return ('best' if code == cp_model.OPTIMAL else 'ok'), got, s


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
    state, got, _ = Model(room, items, wishes, cands, None, comfort_on).run(seconds)
    if got is None:
        return state, None
    if not hard(room, [p.dict() for p in got], walk)['walk']:
        return state, got
    last = 'none'
    for g in (5, 3):
        state, got2, _ = Model(room, items, wishes, cands, C.u(walk), comfort_on, g).run(seconds)
        if got2:
            return state, got2
        if state == 'timeout':
            last = 'timeout'
    return ('walk' if last == 'none' else 'timeout'), None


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
    drop = None
    size = sorted(range(len(items)), key=lambda i: items[i]['w'] * items[i]['d'])
    if len(items) > 1:
        for i in size:
            rest = [it for j, it in enumerate(items) if j != i]
            if _try(room, rest, [], C.WALK, min(seconds, 3), comfort_on=False)[1]:
                drop = items[i]['label']
                break
    alone = [it['label'] for it in items if not places(room, it)]
    return {'status': 'impossible', 'items': [], 'done': [], 'proof': proof, 'drop': drop, 'alone': alone}
