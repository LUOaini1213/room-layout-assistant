"""大模型只听懂要求：一句话进，家具清单和要求出。不让它碰坐标。

模型说的每个尺寸都要在原话里找得到，找不到就按标准尺寸；方位词由程序换成东南西北。
"""
import json
import re

from . import catalog as C
from . import words
from .llm import ask
from .room import turn_walls
from .unused import unused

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
斗柜、五斗橱、抽屉柜写 chest；化妆台写 dresser；写字台、电脑桌写 desk；小圆桌写 side_table。
没说多大的床写 bed_double；1.8 米的床写 bed_king；双人沙发写 sofa_2；没说几人的沙发写 sofa_3；没说几人的餐桌写 dining_table_4；电视、放电视的柜子都写 tv_stand。
furniture：话里提到的每一种家具都要写，一种一项，count 是件数。话里说了这件家具多宽才写 w（米），说了多深才写 d，没说就不写。

要求 wishes 的 kind：
""" + '\n'.join(f'- {k}：{a}。例：{b}' for k, a, b in KIND_HELP) + """

item 是主语家具，target 是另一样东西：window、door 或某种家具。
wall 只能取：N 北、S 南、E 东、W 西；window_wall 有窗的墙；door_wall 有门的墙；opposite_door 门对面的墙；opposite_window 窗对面的墙；left_of_door 进门左手边的墙；right_of_door 进门右手边的墙；long_wall 长的墙；short_wall 短的墙；any 随便哪面墙。
一件家具有几个要求就分开写几条；后半句没说主语，就接着说前面那件。没有要求就写空列表。
下面这些不要写成要求，也不要写进 unsupported：房间多大、是什么房间、门口别挡、别挡窗户、要走得开。
unsupported：只写和摆放位置无关的话（风格、价格、颜色、灯光、心情），照抄原话；没有就写空列表。

例子一
话：进门右手边那面墙正中放斗柜，离窗远点，电视对着双人沙发，衣柜别挡窗，预算紧。
{"furniture":[{"type":"chest","count":1},{"type":"tv_stand","count":1},{"type":"sofa_2","count":1},{"type":"wardrobe","count":1}],"wishes":[{"kind":"against_wall","item":"chest","wall":"right_of_door"},{"kind":"centered","item":"chest"},{"kind":"far","item":"chest","target":"window"},{"kind":"facing","item":"tv_stand","target":"sofa_2"}],"unsupported":["预算紧"]}
例子二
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


ROOM_TALK = re.compile(r'[\d一二两三四五六七八九十半]\s*米|米\s*\d|面积|平方|门|窗|过道|阳台|(?:房间?|卧|客厅?|餐厅?|书房|厅|室|屋|间)(?:里|内)?$|缺.{0,3}角')
VAGUE = ('沙发', '餐桌', '饭桌', '大床', '小床')      # 这些词本身没说清是哪种，不拿来挑模型的错


def missed(text, spec):
    """原话里点了名、清单里却没有的家具：[(原词, 种类)]。「不要电视」这种不算。"""
    have = {f['type'] for f in spec['furniture']}
    return [(text[a:b], kind) for a, b, kind in words.mentions(text)
            if kind != 'bed' and text[a:b] not in VAGUE and kind not in have
            and not re.search(r'(?:不要|不放|不用|不摆|没有|别放|不买|不需要|拿走|扔掉).{0,3}$', text[max(0, a - 7):a])]


def gaps(text, spec, wishes=True):
    """拿关键词表核对模型的回答：原话里白纸黑字的家具、要求，它有没有漏。返回要提醒它的话。"""
    out = [f'话里提到了「{said}」，清单里没有 {kind}' for said, kind in missed(text, spec)]
    if wishes:
        got = {(w['kind'], w.get('item')) for w in spec['wishes']}
        for w in words.listen(text)['wishes']:
            if (w['kind'], w.get('item')) in got:
                continue
            if any(k == w['kind'] and i and w.get('item') and C.same_kind(i, w['item']) for k, i in got):
                continue
            name = C.FURNITURE[w['item']][0] if w.get('item') else '整个房间'
            out.append(f"{name}可能还有一条 {w['kind']} 的要求没写")
    return list(dict.fromkeys(out))[:5]


HINT = {'wish': '像是一条摆放要求，没有对应的 wishes', 'size': '里的尺寸没写进清单', 'count': '里的件数没写对', 'thing': '里的东西没写进清单'}


def left(text, spec):
    """所有要提醒模型的话：点了名却漏掉的，加上原话里没用上的半句。房间多大这时还不知道，跟房间有关的数不查。"""
    return (gaps(text, spec) + [f"「{x['text']}」{HINT[x['why']]}" for x in unused(text, None, spec)])[:6]


def again(text, raw, notes):
    """把核对结果告诉模型，请它看着原话重写一次。改不改由它定。"""
    return f"话：{text}\n你刚才的回答：{json.dumps(raw, ensure_ascii=False)}\n核对发现：{'；'.join(notes)}。请对照原话重新输出完整的 JSON；核对得不对的就不用改。"


def listen(text, recheck=True):
    """返回 (要求, 秒, 是不是缓存)；要求格式和 words.listen 一样。漏了东西就提醒一次，最多一次。"""
    raw, sec, cached = ask(SYSTEM, f'话：{text}', SCHEMA, 500)
    if not raw:
        return {'furniture': [], 'wishes': [], 'unsupported': [], 'broken': True}, sec, cached
    spec = tidy(raw, text)
    notes = left(text, spec) if recheck else []
    if notes:
        raw2, sec2, cached2 = ask(SYSTEM, again(text, raw, notes), SCHEMA, 500)
        sec, cached = round(sec + sec2, 2), cached and cached2
        if raw2:
            new = tidy(raw2, text)
            if len(left(text, new)) <= len(notes):
                spec = {**new, 'rechecked': notes}
        clear = {k for a, b, k in words.mentions(text) if text[a:b] not in VAGUE}
        for kind, said in {k: s for s, k in missed(text, spec)}.items():      # 提醒过还是漏，就由程序补上，并且说出来
            twin = next((f for f in spec['furniture'] if f['type'] not in clear and C.same_kind(f['type'], kind)), None)
            if twin:                         # 「小沙发」听成了三人沙发：改对那一张，不是再添一张
                twin['type'] = kind
            else:
                spec['furniture'].append({'type': kind, 'count': 1})
            spec.setdefault('filled', []).append(said)
    return spec, sec, cached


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
    wide = words.lengths('，'.join(c for c in re.split(r'[，。；;,！!？?\n]', text) if not re.search(r'[离距]', c)))      # 「离沙发 40 公分」不是家具的宽
    furn = {}
    for f in raw.get('furniture') or []:
        t = f.get('type')
        if t not in C.FURNITURE:
            continue
        n = max(1, min(int(f.get('count') or 1), 6))
        g = {'type': t, 'count': n}
        for k in ('w', 'd'):
            v = _said(f.get(k), wide)
            if v and 0.2 <= v <= 4:
                g[k] = v
        if t == 'other':
            g['name'] = str(f.get('name') or '其他')[:12]
        if g.get('d') and g['d'] == g.get('w') and heard.count(g['d']) < 2 and t != 'other':
            g.pop('d')                       # 只说了一个数，算宽
        if t == 'bed_single' and g.get('w', 0) >= 1.3:       # 种类和宽度打架时信宽度，和关键词表一个规矩
            t = g['type'] = 'bed_king' if g['w'] >= 1.75 else 'bed_double'
        key = (t, g.get('name'), g.get('w'), g.get('d'))
        if key in furn:
            furn[key]['count'] = min(6, furn[key]['count'] + n) if n else n
        else:
            furn[key] = g
    out = {'furniture': list(furn.values()), 'wishes': [],
           'unsupported': [str(x).strip('，。 ') for x in raw.get('unsupported') or []
                           if str(x).strip() and not ROOM_TALK.search(str(x).strip('，。 ')) and not words.mentions(str(x))]}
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
