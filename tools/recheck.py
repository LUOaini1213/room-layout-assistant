"""第二份检查程序：考完之后另写的，只照 docs/exam-format.md 写，不引用 layout/ 里的任何代码。

和 layout/check.py 的不同：这里用毫米算，不取整到 5 厘米；走路用「把所有边线排好序、逐段逐点看能不能站」的精确办法，不是走小网格。
用法：python tools/recheck.py data/exam.jsonl results/exam/rows.jsonl [写到哪个 json]
"""
import json
import math
import sys
from collections import Counter

BED = {'bed_single', 'bed_double', 'bed_king', 'bunk_bed', 'crib'}
# 种类: (宽, 深, 高, 哪里要空, 空多深)，单位毫米，照 docs/exam-format.md 第三节的表抄
SIZE = {
    'bed_single': (900, 1900, 450, 'bed', 750), 'bed_double': (1500, 2000, 450, 'bed', 750),
    'bed_king': (1800, 2000, 450, 'bed', 750), 'bunk_bed': (900, 1900, 1700, 'bed', 750),
    'crib': (650, 1250, 900, 'bed', 750), 'nightstand': (400, 400, 500, '', 0),
    'wardrobe': (1200, 600, 2000, 'front', 600), 'chest': (750, 450, 800, 'front', 600),
    'dresser': (800, 450, 750, 'front', 600), 'desk': (1050, 500, 750, 'front', 750),
    'bookshelf': (800, 300, 1800, 'front', 600), 'storage': (1000, 500, 1800, 'front', 600),
    'sofa_2': (1300, 850, 800, 'front', 300), 'sofa_3': (1850, 850, 800, 'front', 300),
    'armchair': (850, 850, 800, 'front', 300), 'coffee_table': (1050, 500, 450, '', 0),
    'side_table': (450, 450, 500, '', 0), 'tv_stand': (1200, 400, 500, '', 0),
    'dining_table_2': (800, 800, 750, 'both', 750), 'dining_table_4': (1200, 800, 750, 'both', 750),
    'dining_table_6': (1500, 800, 750, 'both', 750), 'shoe_cabinet': (800, 350, 1000, 'front', 600),
    'fridge': (600, 650, 1700, 'front', 750), 'piano': (1500, 600, 1200, 'front', 750),
    'plant': (400, 400, 1200, '', 0), 'other': (0, 0, 1000, 'front', 600)}
SAME = [{'bed_single', 'bed_double', 'bed_king'}, {'sofa_2', 'sofa_3', 'armchair'},
        {'dining_table_2', 'dining_table_4', 'dining_table_6'}]
ANY_BACK = {'dining_table_2', 'dining_table_4', 'dining_table_6', 'coffee_table', 'side_table', 'plant'}
FLIP = {'N': 'S', 'S': 'N', 'E': 'W', 'W': 'E'}
RULES = ('overlap', 'inside', 'door', 'window', 'walk')
DISPUTED = {'b59': 'aisle'}      # 话里只说「过道比平常宽一些」，没说数，标准答案却定了 0.80 米；去掉这一条再算一遍


def mm(v):
    return int(round(float(v) * 1000))


def cross(a, b):
    """真的压在一起（有面积）才算。"""
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def apart(a, b):
    return math.hypot(max(0, a[0] - b[2], b[0] - a[2]), max(0, a[1] - b[3], b[1] - a[3]))


def side_box(r, s, depth, a=None, b=None):
    """矩形 r 在 s 那一边外面 depth 深的一条；a、b 给出时只取那一段。"""
    lo, hi = (r[0], r[2]) if s in 'NS' else (r[1], r[3])
    lo, hi = (lo if a is None else a), (hi if b is None else b)
    if s == 'N':
        return (lo, r[3], hi, r[3] + depth)
    if s == 'S':
        return (lo, r[1] - depth, hi, r[1])
    if s == 'E':
        return (r[2], lo, r[2] + depth, hi)
    return (r[0] - depth, lo, r[0], hi)


class Plan:
    def __init__(self, spec):
        self.w, self.d = mm(spec['w']), mm(spec['d'])
        self.cut = None
        n = spec.get('notch')
        if n:
            w, d, c = mm(n['w']), mm(n['d']), n['corner']
            x = self.w - w if 'E' in c else 0
            y = self.d - d if 'N' in c else 0
            self.cut = (x, y, x + w, y + d)
        self.doors = [self.hole(o) for o in spec.get('doors') or []]
        self.windows = [self.hole(o) for o in spec.get('windows') or []]
        self.walls = self.wall_list()

    def hole(self, o):
        s, a, b = o['wall'], mm(o['offset']), mm(o['offset']) + mm(o['width'])
        at = {'S': 0, 'W': 0, 'N': self.d, 'E': self.w}[s]
        return {'s': s, 'a': a, 'b': b, 'at': at, 'swing': o.get('swing', 'in'), 'sill': mm(o.get('sill', 0.9))}

    def wall_list(self):
        """每一段墙：(朝哪边的墙, 墙线, 起点, 终点)。"""
        out = []
        for s in 'NSEW':
            at = {'S': 0, 'W': 0, 'N': self.d, 'E': self.w}[s]
            full = self.w if s in 'NS' else self.d
            c = self.cut
            if not c or not {'S': c[1] == 0, 'N': c[3] == self.d, 'W': c[0] == 0, 'E': c[2] == self.w}[s]:
                out.append((s, at, 0, full))
                continue
            lo, hi = (c[0], c[2]) if s in 'NS' else (c[1], c[3])
            out += [(s, at, a, b) for a, b in ((0, lo), (hi, full)) if b > a]
            out.append((s, {'S': c[3], 'N': c[1], 'W': c[2], 'E': c[0]}[s], lo, hi))
        return out

    def into(self, h, depth):
        s = h['s']
        if s == 'S':
            return (h['a'], h['at'], h['b'], h['at'] + depth)
        if s == 'N':
            return (h['a'], h['at'] - depth, h['b'], h['at'])
        if s == 'W':
            return (h['at'], h['a'], h['at'] + depth, h['b'])
        return (h['at'] - depth, h['a'], h['at'], h['b'])

    def swing(self, h):
        return self.into(h, h['b'] - h['a'] if h['swing'] == 'in' else 750)

    def holds(self, r):
        return r[0] >= 0 and r[1] >= 0 and r[2] <= self.w and r[3] <= self.d and not (self.cut and cross(r, self.cut))

    def against(self, r, s, slack=50):
        """r 的 s 那边离墙不超过 slack，且一半以上对着这段墙。返回贴着的墙段。"""
        lo, hi = (r[0], r[2]) if s in 'NS' else (r[1], r[3])
        edge = {'S': r[1], 'N': r[3], 'W': r[0], 'E': r[2]}[s]
        for w in self.walls:
            away = edge - w[1] if s in 'SW' else w[1] - edge
            if w[0] == s and 0 <= away <= slack and 2 * (min(hi, w[3]) - max(lo, w[2])) >= hi - lo:
                return w
        return None


def body(p):
    w, d = mm(p['w']), mm(p['d'])
    if p['back'] in 'EW':
        w, d = d, w
    x, y = mm(p['x']), mm(p['y'])
    return (x, y, x + w, y + d)


def needs(kind, r, back):
    """要空出的地方：几种办法，任一种就行。"""
    how, depth = SIZE[kind][3:]
    if how == 'front':
        return [[side_box(r, FLIP[back], depth)]]
    if how == 'both':
        return [[side_box(r, back, depth), side_box(r, FLIP[back], depth)]]
    if how == 'bed':
        return [[flank(r, back, s, depth)] for s in ('EW' if back in 'NS' else 'NS')]
    return []


def flank(r, back, s, depth):
    """床的一条长边外面，去掉靠床头的 0.45 米。"""
    lo, hi = (r[1], r[3]) if back in 'NS' else (r[0], r[2])
    lo, hi = (lo, hi - 450) if back in 'NE' else (lo + 450, hi)
    return side_box(r, s, depth, lo, hi)


class Reach:
    """p 见方的人从第一扇门出发能到哪。人的西南角 (x, y) 能站的地方，是大矩形挖掉若干个开的小矩形。

    把所有边线排好序，横竖都分成「线」和「线之间的空当」，每一格里要么全能站、要么全不能站，
    所以不用取整就能准确判断连不连得上；刚好 p 宽的过道对应一条线，也算走得过。
    """

    def __init__(self, plan, blocks, p):
        self.p = p
        blocks = [b for b in blocks + ([plan.cut] if plan.cut else [])]
        self.no = [(b[0] - p, b[1] - p, b[2], b[3]) for b in blocks]
        self.maxx, self.maxy = plan.w - p, plan.d - p
        self.start = self.at_door(plan.doors[0]) if plan.doors else None
        self.xs = self.ticks(0, self.maxx, [v for b in self.no for v in (b[0], b[2])] + ([self.start[0], self.start[2]] if self.start else []))
        self.ys = self.ticks(0, self.maxy, [v for b in self.no for v in (b[1], b[3])] + ([self.start[1], self.start[3]] if self.start else []))
        self.got = set()
        if not self.start or self.maxx < 0 or self.maxy < 0:
            return
        todo = [(i, j) for i, x in enumerate(self.xs) for j, y in enumerate(self.ys)
                if self.start[0] <= x <= self.start[2] and self.start[1] <= y <= self.start[3] and self.free(x, y)]
        self.got = set(todo)
        while todo:
            i, j = todo.pop()
            for n in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if n not in self.got and 0 <= n[0] < len(self.xs) and 0 <= n[1] < len(self.ys) and self.free(self.xs[n[0]], self.ys[n[1]]):
                    self.got.add(n)
                    todo.append(n)

    @staticmethod
    def ticks(lo, hi, vs):
        v = sorted({lo, hi, *(x for x in vs if lo <= x <= hi)})
        return [x for a, b in zip(v, v[1:]) for x in (a, (a + b) / 2)] + v[-1:]

    def free(self, x, y):
        return not any(b[0] < x < b[2] and b[1] < y < b[3] for b in self.no)

    def at_door(self, h):
        """站在门口：贴着门那条墙线，把门洞盖住一个人宽（门比人窄就盖住整个门）。"""
        p, cover = self.p, min(self.p, h['b'] - h['a'])
        lo, hi = h['a'] + cover - p, h['b'] - cover
        if h['s'] in 'NS':
            y = h['at'] if h['s'] == 'S' else h['at'] - p
            return (max(0, lo), y, min(self.maxx, hi), y)
        x = h['at'] if h['s'] == 'W' else h['at'] - p
        return (x, max(0, lo), x, min(self.maxy, hi))

    def box(self, i, vs):
        """第 i 格盖住的范围。"""
        return (vs[i], vs[i]) if i % 2 == 0 else (vs[i - 1], vs[i + 1])

    def to(self, z, deep=1):
        """人能不能踏进这块空地至少 deep 毫米（两个方向都要）。"""
        p = self.p
        lo = (z[0] - p + deep, z[1] - p + deep)
        hi = (z[2] - deep, z[3] - deep)
        for i, j in self.got:
            (a, b), (c, d) = self.box(i, self.xs), self.box(j, self.ys)
            if b >= lo[0] and a <= hi[0] and d >= lo[1] and c <= hi[1]:
                return True
        return False


def rules(plan, items, wide=750, deep=50):
    """五条规矩。返回 {规矩: 有没有守住}。deep：踏进空地多深算「走到跟前」。"""
    rs = [body(p) for p in items]
    ok = dict.fromkeys(RULES, True)
    walk = Reach(plan, rs, wide)
    for i, (p, r) in enumerate(zip(items, rs)):
        rest = rs[:i] + rs[i + 1:]
        ok['inside'] &= plan.holds(r)
        ok['overlap'] &= not any(cross(r, x) for x in rest)
        ok['door'] &= not any(cross(r, plan.swing(h)) for h in plan.doors)
        ok['window'] &= not any(mm(p['h']) > h['sill'] and cross(r, plan.into(h, 600)) for h in plan.windows)
        ways = needs(p['type'], r, p['back'])
        if not ways:
            continue
        empty = [w for w in ways if all(plan.holds(z) and not any(cross(z, x) for x in rest) for z in w)]
        if not empty:
            ok['overlap'] = False
        elif not any(all(walk.to(z, deep) for z in w) for w in empty):
            ok['walk'] = False
    for h in plan.doors[1:]:
        s = walk.at_door(h)
        ok['walk'] &= any(walk.box(i, walk.xs)[1] >= s[0] and walk.box(i, walk.xs)[0] <= s[2] and
                          walk.box(j, walk.ys)[1] >= s[1] and walk.box(j, walk.ys)[0] <= s[3] for i, j in walk.got)
    return ok


def alike(a, b):
    return a == b or any(a in s and b in s for s in SAME)


def named(items, kind):
    return [i for i, p in enumerate(items) if p['type'] == kind] or [i for i, p in enumerate(items) if alike(p['type'], kind)]


def in_front(r, s, t):
    """t 整个在 r 的 s 方向，左右对得上一半以上（按较窄的那个算）。"""
    ahead = {'N': t[1] >= r[3], 'S': t[3] <= r[1], 'E': t[0] >= r[2], 'W': t[2] <= r[0]}[s]
    a, b = (0, 2) if s in 'NS' else (1, 3)
    return ahead and 2 * (min(r[b], t[b]) - max(r[a], t[a])) >= min(r[b] - r[a], t[b] - t[a])


def has_space(plan, rs, w, d):
    """有没有一块 w×d 的空地：空地的西边、南边总能推到某条边线上，挨个试。"""
    no = rs + [plan.swing(h) for h in plan.doors if h['swing'] == 'in'] + ([plan.cut] if plan.cut else [])
    for a, b in {(w, d), (d, w)}:
        for x in {0, *(r[2] for r in no)}:
            for y in {0, *(r[3] for r in no)}:
                z = (x, y, x + a, y + b)
                if z[0] >= 0 and z[1] >= 0 and z[2] <= plan.w and z[3] <= plan.d and not any(cross(z, r) for r in no):
                    return True
    return False


def wish(plan, items, w):
    k, rs = w['kind'], [body(p) for p in items]
    if k == 'open_area':
        return has_space(plan, rs, mm(w['w']), mm(w['d']))
    if k == 'aisle':
        return rules(plan, items, wide=mm(w['min']))['walk']
    mine = named(items, w['item'])
    good = [one(plan, items, rs, i, w) for i in mine]
    return bool(mine) and (any(good) if w.get('which') == 'any' else all(good))


def one(plan, items, rs, i, w):
    k, p, r, t = w['kind'], items[i], rs[i], w.get('target')
    backs = 'NSEW' if p['type'] in ANY_BACK else p['back']
    if k in ('against_wall', 'not_against_wall'):
        walls = w.get('wall') or 'NSEW'
        on = any(plan.against(r, s) for s in backs if s in walls)
        return on == (k == 'against_wall')
    if k == 'in_corner':
        return any(plan.against(r, s) for s in 'NS') and any(plan.against(r, s) for s in 'EW')
    if k == 'centered':
        for s in backs:
            seg = plan.against(r, s)
            if seg and abs((r[0] + r[2] if s in 'NS' else r[1] + r[3]) - seg[2] - seg[3]) <= 300:
                return True
        return False
    if k == 'not_facing_door':
        return not any(cross(r, plan.into(h, 10 ** 5)) for h in plan.doors)
    if k == 'not_under_window':
        lo = lambda s: (r[0], r[2]) if s in 'NS' else (r[1], r[3])
        return not any(plan.against(r, s) and h['s'] == s and min(lo(s)[1], h['b']) > max(lo(s)[0], h['a'])
                       for s in backs for h in plan.windows)
    if k == 'sides_free':
        need, n = mm(w.get('min') or 0.6), int(w.get('n') or 2)
        strips = [flank(r, p['back'], s, need) for s in ('EW' if p['back'] in 'NS' else 'NS')]
        return sum(plan.holds(z) and not any(cross(z, x) for j, x in enumerate(rs) if j != i) for z in strips) >= n
    look = p['back'] if p['type'] in ('desk', 'dresser') else FLIP[p['back']]
    if t in ('window', 'door'):
        holes = [plan.into(h, 0) for h in (plan.windows if t == 'window' else plan.doors)]
        if k == 'near':
            return any(apart(r, h) <= (500 if t == 'window' else 1000) for h in holes)
        if k == 'far':
            return all(apart(r, h) >= 1500 for h in holes)
        return any(in_front(r, look, h) for h in holes)
    others = [j for j in named(items, t) if j != i]
    if k == 'near':
        return any(apart(r, rs[j]) <= 500 for j in others)
    if k == 'far':
        return bool(others) and all(apart(r, rs[j]) >= 1500 for j in others)
    if k == 'facing':
        return any(in_front(r, look, rs[j]) and (items[j]['type'] != 'tv_stand' or items[j]['back'] == look) for j in others)
    if k == 'beside_head':
        return any(by_head(r, rs[j], items[j]['back']) for j in others)
    raise ValueError(k)


def by_head(r, bed, back):
    a, b = (0, 2) if back in 'NS' else (1, 3)               # 床宽方向
    c, d = (1, 3) if back in 'NS' else (0, 2)               # 床长方向
    beside = max(bed[a] - r[b], r[a] - bed[b])
    head = (bed[d] - 500, bed[d]) if back in 'NE' else (bed[c], bed[c] + 500)
    deepest = head[0] <= r[c] if back in 'NE' else r[d] <= head[1]      # 整件都在靠床头的 0.5 米里
    return 0 <= beside <= 100 and deepest and min(r[d], bed[d]) > max(r[c], bed[c])


def list_ok(asked, items):
    want = []
    for f in asked:
        w, d = mm(f.get('w') or SIZE[f['type']][0] / 1000), mm(f.get('d') or SIZE[f['type']][1] / 1000)
        want += [(f['type'], sorted((w, d)))] * int(f.get('count') or 1)
    have = [(p['type'], sorted((mm(p['w']), mm(p['d'])))) for p in items]
    for t, s in want:
        hit = next((h for h in have if alike(h[0], t) and all(abs(a - b) < 50 for a, b in zip(h[1], s))), None)
        if not hit:
            return False
        have.remove(hit)
    return not have


def judge(q, out, deep=50):
    m, plan = q['must'], Plan(q['room'])
    if not m.get('fits', True):
        return {'pass': out['status'] == 'impossible'}
    items = out.get('items') or []
    if out['status'] == 'impossible' or not items:
        return {'pass': False}
    r = rules(plan, items, deep=deep)
    ws = [wish(plan, items, w) for w in m.get('wishes') or []]
    listed = list_ok(m['furniture'], items)
    return {'pass': listed and all(r.values()) and all(k for k, w in zip(ws, m.get('wishes') or []) if w.get('possible', True)),
            'list': listed, 'rules': r, 'wishes': ws}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    qs = {q['id']: q for q in map(json.loads, open(sys.argv[1], encoding='utf-8'))}
    rows = [json.loads(x) for x in open(sys.argv[2], encoding='utf-8')]
    n, diff, strict, passed, softer = Counter(), [], [], {}, Counter()
    for r in rows:
        mine, g = judge(qs[r['id']], r['out']), r['grade']
        n['rows'] += 1
        passed.setdefault(r['method'], [0, 0])
        passed[r['method']][0] += g['pass']
        passed[r['method']][1] += mine['pass']
        q = qs[r['id']]
        if r['id'] in DISPUTED:
            keep = [w for w in q['must']['wishes'] if w['kind'] != DISPUTED[r['id']]]
            softer[r['method']] += judge({**q, 'must': {**q['must'], 'wishes': keep}}, r['out'])['pass']
        else:
            softer[r['method']] += mine['pass']
        what = [] if mine['pass'] == g['pass'] else ['整题']
        if 'rules' in mine:
            n['layouts'] += 1
            n['judgements'] += 6 + len(mine['wishes'])
            what += [k for k in RULES if mine['rules'][k] != g['rules'][k]]
            what += ['家具清单'] * (mine['list'] != (not g['missing'] and not g['extra']))
            what += [f"要求{i + 1} {x['kind']}" for i, (a, x) in enumerate(zip(mine['wishes'], g['wishes'])) if a != x['ok']]
            if mine['rules']['walk'] and not judge(qs[r['id']], r['out'], deep=300)['rules']['walk']:
                strict.append([r['id'], r['method']])
        if what:
            diff.append({'id': r['id'], 'method': r['method'], 'differs': what})
    res = {'rows': n['rows'], 'layouts': n['layouts'], 'judgements': n['judgements'], 'differences': diff,
           'passed_by_layout_check': {k: v[0] for k, v in passed.items()}, 'passed_by_recheck': {k: v[1] for k, v in passed.items()},
           'passed_without_disputed_answers': dict(softer), 'walk_fails_if_30cm_deep': strict}
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if len(sys.argv) > 3:
        with open(sys.argv[3], 'w', encoding='utf-8', newline='\n') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
