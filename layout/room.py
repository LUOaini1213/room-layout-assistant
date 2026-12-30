"""房间和矩形。原点在西南角，x 往东，y 往北，单位是 5 厘米一格。"""
from . import catalog as C

OPP = {'N': 'S', 'S': 'N', 'E': 'W', 'W': 'E'}


def hit(a, b):
    """两个矩形有没有实打实压在一起（贴边不算）。"""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def gap(a, b):
    """两个矩形之间最近的距离，单位格。"""
    dx = max(a[0] - b[2], b[0] - a[2], 0)
    dy = max(a[1] - b[3], b[1] - a[3], 0)
    return (dx * dx + dy * dy) ** 0.5


class Room:
    def __init__(self, spec):
        self.spec = spec
        self.W, self.D = C.u_floor(spec['w']), C.u_floor(spec['d'])
        n = spec.get('notch')
        self.notch = None
        if n:
            nw, nd = C.u(n['w']), C.u(n['d'])
            c = n['corner'].upper()
            x0 = self.W - nw if 'E' in c else 0
            y0 = self.D - nd if 'N' in c else 0
            self.notch = (x0, y0, x0 + nw, y0 + nd)
        self.doors = [self._opening(o) for o in spec.get('doors') or []]
        self.windows = [self._opening(o) for o in spec.get('windows') or []]
        self.segments = self._segments()

    def _opening(self, o):
        a = C.u_floor(o['offset'])
        w = C.u(o['width'])
        side = o['wall'].upper()
        length = self.W if side in 'NS' else self.D
        a = max(0, min(a, length - w))
        line = {'S': 0, 'W': 0, 'N': self.D, 'E': self.W}[side]
        if self.notch:        # 门窗正好开在凹角里面那段墙上时，把它挪到真正的墙线上
            nx0, ny0, nx1, ny1 = self.notch
            lo, hi = (nx0, nx1) if side in 'NS' else (ny0, ny1)
            touches = {'S': ny0 == 0, 'N': ny1 == self.D, 'W': nx0 == 0, 'E': nx1 == self.W}[side]
            if touches and a >= lo and a + w <= hi:
                line = {'S': ny1, 'N': ny0, 'W': nx1, 'E': nx0}[side]
        return {'wall': side, 'a': a, 'b': a + w, 'line': line, 'swing': o.get('swing', 'in'),
                'sill': float(C.SILL if o.get('sill') is None else o['sill'])}

    def _segments(self):
        """每一段直墙：(在哪一边, 墙线位置, 起点, 终点)。凹角里面的两段也算。"""
        segs = []
        nt = self.notch
        for side in C.WALLS:
            length = self.W if side in 'NS' else self.D
            line = {'S': 0, 'W': 0, 'N': self.D, 'E': self.W}[side]
            if not nt:
                segs.append((side, line, 0, length))
                continue
            touches = {'S': nt[1] == 0, 'N': nt[3] == self.D, 'W': nt[0] == 0, 'E': nt[2] == self.W}[side]
            if not touches:
                segs.append((side, line, 0, length))
                continue
            lo, hi = (nt[0], nt[2]) if side in 'NS' else (nt[1], nt[3])
            if lo > 0:
                segs.append((side, line, 0, lo))
            if hi < length:
                segs.append((side, line, hi, length))
            inner = {'S': nt[3], 'N': nt[1], 'W': nt[2], 'E': nt[0]}[side]
            segs.append((side, inner, lo, hi))
        return segs

    def inside(self, r):
        return r[0] >= 0 and r[1] >= 0 and r[2] <= self.W and r[3] <= self.D and \
            not (self.notch and hit(r, self.notch))

    def strip(self, o, depth):
        """从门洞或窗洞往屋里伸 depth 格的一条。"""
        a, b, line = o['a'], o['b'], o['line']
        return {'S': (a, line, b, line + depth), 'N': (a, line - depth, b, line),
                'W': (line, a, line + depth, b), 'E': (line - depth, a, line, b)}[o['wall']]

    def door_zone(self, o):
        return self.strip(o, o['b'] - o['a'] if o['swing'] == 'in' else C.u(C.DOOR_FRONT))

    def wall_gap(self, r, side):
        """矩形的某一边离那一侧的墙有几格；对着的墙不到一半宽就不算。返回 (距离, 墙段)。"""
        lo, hi = (r[0], r[2]) if side in 'NS' else (r[1], r[3])
        edge = {'S': r[1], 'N': r[3], 'W': r[0], 'E': r[2]}[side]
        best = (10 ** 6, None)
        for seg in self.segments:
            if seg[0] != side or 2 * (min(hi, seg[3]) - max(lo, seg[2])) < hi - lo:
                continue
            g = edge - seg[1] if side in 'SW' else seg[1] - edge
            if 0 <= g < best[0]:
                best = (g, seg)
        return best


def turn_walls(room, ref):
    """把「窗户那面墙」「进门左手边」这类说法换成东南西北，返回列表；any 返回 None。"""
    door = room.doors[0]['wall'] if room.doors else 'S'
    wins = [w['wall'] for w in room.windows]
    left = {'S': 'W', 'N': 'E', 'W': 'N', 'E': 'S'}[door]
    if ref in C.WALLS:
        return [ref]
    if ref == 'window_wall':
        return sorted(set(wins)) or None
    if ref == 'opposite_window':
        return sorted({OPP[w] for w in wins}) or None
    if ref == 'door_wall':
        return [door]
    if ref == 'opposite_door':
        return [OPP[door]]
    if ref == 'left_of_door':
        return [left]
    if ref == 'right_of_door':
        return [OPP[left]]
    if ref in ('long_wall', 'short_wall'):
        ns_long = room.W >= room.D
        return ['N', 'S'] if ns_long == (ref == 'long_wall') else ['E', 'W']
    return None
