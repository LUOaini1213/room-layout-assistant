"""大模型只听懂要求：一句话进，家具清单和要求出。不让它碰坐标。

模型说的每个尺寸都要在原话里找得到，找不到就按标准尺寸；方位词由程序换成东南西北。
"""
from . import catalog as C
from . import words
from .llm import ask
from .room import turn_walls

WALL_WORDS = ['any', 'N', 'S', 'E', 'W', 'window_wall', 'door_wall', 'opposite_door', 'opposite_window',
              'left_of_door', 'right_of_door', 'long_wall', 'short_wall']
KIND_HELP = [
    ('against_wall', '背面靠墙，床是床头靠墙。wall 写哪面墙', '床头靠北墙'),
    ('not_against_wall', '不要靠某面墙，wall 必写', '沙发别靠西边那面墙'),
    ('in_corner', '放墙角', '衣柜塞角落里'),
    ('near', '靠近 target', '书桌放窗边；鞋柜放门口；边几挨着沙发'),
    ('far', '离 target 远一点', '婴儿床离窗远点'),
    ('facing', '正面对着 target', '沙发对着电视'),
    ('not_facing_door', '不要正对着门', '床别对着门'),
    ('not_under_window', '床头或背面不要在窗下', '床头别靠窗'),
    ('beside_head', '床头柜放在床头旁边，target 是床', '床两边各一个床头柜'),
    ('sides_free', '床边留空能下床，n 是几边，value 是米数', '两边都能下床'),
    ('centered', '靠墙居中', '电视柜摆在墙正中'),
    ('open_area', '留一块空地，value 和 value2 是长宽（米）', '空出 1.5 乘 2 米给孩子玩'),
    ('aisle', '过道至少多宽，value 是米数', '过道不能小于 80 公分'),
]
TYPES = '；'.join(f'{k}={v[0]}' for k, v in C.FURNITURE.items() if k != 'other')
SYSTEM = f"""你把用户的一句话变成家具清单和摆放要求，只输出 JSON。不要自己加东西，不要给坐标。

家具种类：{TYPES}；other=表里没有的东西（写 name、w、d）。
没说多大的床写 bed_double；1.8 米的床写 bed_king；只说沙发写 sofa_3；只说餐桌写 dining_table_4；放电视的柜子、电视都写 tv_stand。
furniture：每种一项，count 是件数。话里说了这件家具多宽才写 w（米），说了多深才写 d，没说就不写。

要求 wishes 的 kind：
""" + '\n'.join(f'- {k}：{a}。例：{b}' for k, a, b in KIND_HELP) + """

item 是主语家具，target 是另一样东西：window、door 或某种家具。
wall 只能取：N 北、S 南、E 东、W 西；window_wall 有窗的墙；door_wall 有门的墙；opposite_door 门对面的墙；opposite_window 窗对面的墙；left_of_door 进门左手边的墙；right_of_door 进门右手边的墙；long_wall 长的墙；short_wall 短的墙；any 随便哪面墙。
一句里有几个要求就写几条，没有就写空列表。
下面这些不用写成要求：房间多大、门口别挡、别挡窗户、要走得开。
unsupported：和摆放位置无关、上面写不下的话（风格、价格、颜色、灯光、心情），照抄原话；没有就写空列表。

例子
话：儿童房放一张小床和 1.2 米宽的写字台，写字台挨着窗，床靠墙角放，颜色活泼点。
{"furniture":[{"type":"bed_single","count":1},{"type":"desk","count":1,"w":1.2}],"wishes":[{"kind":"near","item":"desk","target":"window"},{"kind":"in_corner","item":"bed_single"}],"unsupported":["颜色活泼点"]}"""

_types = list(C.FURNITURE)
SCHEMA = {'type': 'object', 'required': ['furniture', 'wishes', 'unsupported'], 'properties': {
    'furniture': {'type': 'array', 'maxItems': 12, 'items': {'type': 'object', 'required': ['type', 'count'], 'properties': {
        'type': {'type': 'string', 'enum': _types}, 'count': {'type': 'integer'},
        'w': {'type': 'number'}, 'd': {'type': 'number'}, 'name': {'type': 'string'}}}},
    'wishes': {'type': 'array', 'maxItems': 10, 'items': {'type': 'object', 'required': ['kind'], 'properties': {
        'kind': {'type': 'string', 'enum': list(C.KINDS)}, 'item': {'type': 'string', 'enum': _types},
        'target': {'type': 'string', 'enum': ['window', 'door'] + _types},
        'wall': {'type': 'string', 'enum': WALL_WORDS},
        'n': {'type': 'integer'}, 'value': {'type': 'number'}, 'value2': {'type': 'number'}}}},
    'unsupported': {'type': 'array', 'maxItems': 5, 'items': {'type': 'string'}}}}


def listen(text):
    """返回 (要求, 秒, 是不是缓存)；要求格式和 words.listen 一样。"""
    raw, sec, cached = ask(SYSTEM, f'话：{text}', SCHEMA, 500)
    return (tidy(raw, text) if raw else {'furniture': [], 'wishes': [], 'unsupported': [], 'broken': True}), sec, cached


def _said(v, heard):
    """模型说的长度在原话里有没有；厘米写成 120 这种顺手换算。没有就返回 None。"""
    if not isinstance(v, (int, float)) or v <= 0:
        return None
    for x in heard:
        if any(abs(v * k - x) < 0.011 for k in (1, .01, .001)):
            return x
    return None


def tidy(raw, text):
    heard = words.lengths(text)
    furn = {}
    for f in raw.get('furniture') or []:
        t = f.get('type')
        if t not in C.FURNITURE:
            continue
        n = max(1, min(int(f.get('count') or 1), 6))
        g = {'type': t, 'count': n}
        for k in ('w', 'd'):
            v = _said(f.get(k), heard)
            if v and 0.2 <= v <= 4:
                g[k] = v
        if t == 'other':
            g['name'] = str(f.get('name') or '其他')[:12]
        if g.get('d') and g['d'] == g.get('w') and heard.count(g['d']) < 2 and t != 'other':
            g.pop('d')                       # 只说了一个数，算宽
        key = (t, g.get('name'), g.get('w'), g.get('d'))
        if key in furn:
            furn[key]['count'] = min(6, furn[key]['count'] + n) if n else n
        else:
            furn[key] = g
    out = {'furniture': list(furn.values()), 'wishes': [],
           'unsupported': [str(x) for x in raw.get('unsupported') or [] if str(x).strip()]}
    for w in raw.get('wishes') or []:
        k = w.get('kind')
        g = {'kind': k}
        if k == 'open_area':
            a, b = _said(w.get('value'), heard), _said(w.get('value2'), heard)
            if a or b:
                out['wishes'].append({**g, 'w': a or b, 'd': b or a})
            continue
        if k == 'aisle':
            v = _said(w.get('value'), heard)
            if v:
                out['wishes'].append({**g, 'min': v})
            continue
        if not w.get('item'):
            continue
        g['item'] = w['item']
        if k in ('near', 'far', 'facing', 'beside_head'):
            if not w.get('target') or w['target'] == w['item']:
                continue
            g['target'] = w['target']
        if k in ('against_wall', 'not_against_wall'):
            g['wall'] = w.get('wall') or 'any'
        if k == 'sides_free':
            g['n'] = 1 if w.get('n') == 1 else 2
            v = _said(w.get('value'), heard)
            if v:
                g['min'] = v
        out['wishes'].append(g)
    return out


def settle(room, spec):
    """把听到的东西落到这间房上：方位词换成东南西北；要求里点名的家具清单里没有，就改成同类的或者老实放弃。"""
    have = [f['type'] for f in spec['furniture']]
    wishes, lost, seen = [], [], set()

    def match(t):
        if t in have or t in ('window', 'door', None):
            return t
        return next((x for x in have if C.same_kind(x, t)), None)
    for w in spec['wishes']:
        w = dict(w)
        if 'item' in w:
            w['item'] = match(w['item'])
            if not w['item']:
                lost.append(w['kind'])
                continue
        if w['kind'] == 'beside_head' and w.get('target') not in have:
            w['target'] = next((x for x in have if x in C.BEDS), None)
        if 'target' in w:
            w['target'] = match(w['target'])
            if not w['target'] or (w['target'] == 'window' and not room.windows):
                lost.append(w['kind'])
                continue
        if 'wall' in w:
            walls = turn_walls(room, w['wall'])
            if walls:
                w['wall'] = walls
            elif w['kind'] == 'not_against_wall':
                continue
            else:
                w.pop('wall')
        if w['kind'] in ('sides_free', 'beside_head') and w['item'] in C.BEDS and w['kind'] == 'beside_head':
            continue
        if w['kind'] == 'sides_free' and w['item'] not in C.BEDS:
            continue
        key = repr(sorted(w.items(), key=lambda kv: kv[0]))
        if key not in seen:
            seen.add(key)
            wishes.append(w)
    return {**spec, 'wishes': wishes, 'lost': lost}
