"""①大模型直接给坐标。给它的信息和②一样多：房间、门窗、尺寸表、五条规矩，也允许它说摆不下。"""
from . import catalog as C
from .hear import _said, again, gaps
from .llm import ask
from .room import Room
from . import words

SPACE = {'front': '正面空 {:g}', 'side': '一条长边外空 {:g}', 'both': '前后各空 {:g}', 'none': ''}
TABLE = '\n'.join(f'- {k} {v[0]} {v[1]:g}x{v[2]:g} 高{v[3]:g} ' + SPACE[v[4]].format(v[5])
                  for k, v in C.FURNITURE.items() if k != 'other')
SYSTEM = f"""你是摆家具的助手。根据房间和用户的话，给出每件家具的位置，只输出 JSON。

坐标：原点在房间西南角，x 往东，y 往北，单位米。x、y 写家具占地的西南角。
back 是家具背面朝哪边（N 北、S 南、E 东、W 西），床的背面是床头。
back 是 N 或 S 时，占地东西向是宽、南北向是深；back 是 E 或 W 时反过来，东西向是深、南北向是宽。
例：双人床 1.5x2 靠北墙，房间深 3 米，那么 back=N，y=3-2=1，占地 x 到 x+1.5。

家具尺寸（宽x深，米）：
{TABLE}
没说多大的床用 bed_double，双人沙发用 sofa_2，没说几人的沙发用 sofa_3，没说几人的餐桌用 dining_table_4，电视用 tv_stand。表里没有的用 other，写 name、w、d。用户说了尺寸就写 w、d，否则不写。

五条规矩：
1 家具不能重叠，每件要空出的地方里不能有别的家具。
2 不能超出房间，也不能进缺掉的角。
3 门扇扫过的地方不能放东西。
4 窗前 0.6 米以内不能放比窗台高的家具。
5 从门口到每件家具跟前，要有 0.75 米宽的路。

用户点名的家具都要摆，没说的不要加，同样的家具有几件就写几条。用户的要求尽量满足，做不到的写进 not_done。
如果怎么摆都放不下，fits 写 false，items 写空列表。"""

_types = list(C.FURNITURE)
SCHEMA = {'type': 'object', 'required': ['fits', 'items', 'not_done'], 'properties': {
    'fits': {'type': 'boolean'},
    'items': {'type': 'array', 'maxItems': 12, 'items': {'type': 'object', 'required': ['type', 'back', 'x', 'y'], 'properties': {
        'type': {'type': 'string', 'enum': _types}, 'name': {'type': 'string'},
        'w': {'type': 'number'}, 'd': {'type': 'number'},
        'back': {'type': 'string', 'enum': list(C.WALLS)}, 'x': {'type': 'number'}, 'y': {'type': 'number'}}}},
    'not_done': {'type': 'array', 'maxItems': 6, 'items': {'type': 'object', 'required': ['item', 'why'], 'properties': {
        'item': {'type': 'string', 'enum': _types + ['room']}, 'why': {'type': 'string'}}}}}}


def tell_room(spec):
    """把房间说成文字。门窗都给出具体坐标，免得它算错墙。"""
    w, d = spec['w'], spec['d']
    out = [f'房间东西 {w:g} 米，南北 {d:g} 米（x 从 0 到 {w:g}，y 从 0 到 {d:g}）。']
    if spec.get('notch'):
        r = Room(spec).notch
        out.append('缺一个角，不能放东西：x 从 {:g} 到 {:g}，y 从 {:g} 到 {:g}。'.format(
            C.m(r[0]), C.m(r[2]), C.m(r[1]), C.m(r[3])))

    def where(o):
        axis = 'x' if o['wall'] in 'NS' else 'y'
        return f"在{C.WALL_CN[o['wall']]}，{axis} 从 {o['offset']:g} 到 {round(o['offset'] + o['width'], 2):g}"
    for o in spec.get('doors') or []:
        how = {'in': '往屋里开', 'out': '往外开', 'slide': '推拉门'}[o.get('swing', 'in')]
        out.append(f'门{where(o)}，{how}。')
    for o in spec.get('windows') or []:
        sill = C.SILL if o.get('sill') is None else o['sill']
        out.append(f'窗{where(o)}，窗台高 {sill:g}。')
    if not spec.get('windows'):
        out.append('没有窗。')
    return ''.join(out)


def arrange_direct(spec, text):
    say = f'{tell_room(spec)}\n话：{text}'
    raw, sec, cached = ask(SYSTEM, say, SCHEMA, 900)
    if raw and raw.get('fits'):               # 和②一样，漏了家具就提醒一次
        have = {'furniture': [{'type': p['type']} for p in raw.get('items') or []], 'wishes': []}
        notes = gaps(text, have, wishes=False)
        if notes:
            raw2, sec2, c2 = ask(SYSTEM, tell_room(spec) + '\n' + again(text, raw, notes), SCHEMA, 900)
            raw, sec, cached = raw2 or raw, round(sec + sec2, 2), cached and c2
    if not raw:
        return {'status': 'broken', 'items': [], 'not_done': [], 'llm_seconds': sec, 'cached': cached, 'seconds': 0}
    heard = words.lengths(text)
    items, seen = [], {}
    for p in raw.get('items') or []:
        t = p['type']
        base = C.FURNITURE[t]
        w = _said(p.get('w'), heard) or base[1]
        d = _said(p.get('d'), heard) or base[2]
        it = {'type': t, 'w': C.m(C.u(w)), 'd': C.m(C.u(d)), 'h': base[3],
              'x': float(p['x']), 'y': float(p['y']), 'back': p['back']}
        if t == 'other':
            it['name'] = p.get('name') or '其他'
        seen[t] = seen.get(t, 0) + 1
        it['n'], it['name'] = seen[t], C.name_of(it)
        items.append(it)
    for it in items:
        it['label'] = f"{it['name']}{it['n']}" if seen[it['type']] > 1 else it['name']
    fits = bool(raw.get('fits')) and bool(items)
    return {'status': 'ok' if fits else 'impossible', 'items': items if fits else [],
            'not_done': raw.get('not_done') or [], 'llm_seconds': sec, 'cached': cached, 'seconds': 0}


def push_in(room, out):
    """出了房间的家具推回到最近的墙边。只当对照用：看①的错是不是只差这一步。"""
    items = []
    for p in out['items']:
        w, d = (p['w'], p['d']) if p['back'] in 'NS' else (p['d'], p['w'])
        items.append({**p, 'x': round(min(max(p['x'], 0), max(0, C.m(room.W) - w)), 2),
                      'y': round(min(max(p['y'], 0), max(0, C.m(room.D) - d)), 2)})
    return {**out, 'items': items}


__all__ = ['arrange_direct', 'push_in', 'tell_room']
