"""话里说过、却没用到布置上的地方：把那半句原话找出来，请用户看一眼。

听漏了什么，程序自己不知道；但它知道自己用上了什么。所以拿原话里的每个长度、件数、摆放说法，
去和「听到的家具和要求」对账，对不上的就提醒。只提醒，不替用户改。
下面几张表导出给网页用（docs/catalog.js），docs/listen.js 里的 unused 和这里一一对应。
"""
import re

from . import catalog as C
from . import words

# 说法；说的是正话时该听到哪种要求；前面带「不要」「别」时该听到哪种。空着表示没有对应的要求，一定提醒
CUES = [
    (r'墙角|角落|拐角', ('in_corner',), ()),
    (r'居中|正中|正当中|(?:放|摆)(?:在|到)?(?:房间|屋子)?(?:的)?中间', ('centered', 'not_against_wall'), ()),
    (r'对着|正对|面对|朝着|朝向|面朝|冲着', ('facing', 'against_wall'), ('not_facing_door',)),
    (r'离.{0,8}?(?:远|以上|开外)|远离|隔开|分开', ('far', 'beside_head'), ('near',)),
    (r'离.{0,6}?近|旁边|边上|附近|挨着|挨在|靠近|跟前|贴着|靠窗|临窗|靠门|(?<!靠)边(?:有|放|摆|搁)|窗(?:户|子|台)?(?:边|旁|前|下|底|口)|(?:放|摆|搁)(?:在)?门(?:口|边|旁)|门(?:口|边|旁)(?:放|摆|搁|弄|来)|前(?:面|头)(?!.{0,3}(?:留|空))',
     ('near', 'beside_head', 'in_corner'), ('far', 'not_under_window', 'not_against_wall', 'not_facing_door')),
    (r'(?:靠|贴|挨|顶|抵)(?:着|住|到|在)?墙', ('against_wall', 'in_corner', 'centered', 'beside_head'), ('not_against_wall', 'not_under_window', 'far')),
    (r'[东南西北](?:边|面|侧)?(?:的|那面|那边)?墙|靠[东南西北]|那(?:面|堵|边)?墙|对面(?:的)?墙|[左右]手(?:边|侧)', ('against_wall',), ('not_against_wall', 'not_under_window', 'far')),
    (r'一边一个|一左一右|床边(?:配|放|摆|加)|床头(?:旁|边|两)', ('beside_head', 'near', 'sides_free'), ()),
    (r'(?:过道|通道|走道).{0,10}?(?:宽|窄|留|至少|不小于|得有|\d)|留.{0,4}(?:过道|通道|走道)', ('aisle', 'sides_free'), ('aisle', 'sides_free')),
    (r'空出|空地|腾出|留出(?!走)|留块|留一块|活动(?:区|空间)', ('open_area', 'sides_free', 'aisle'), ()),
    (r'两(?:边|侧|头).{0,8}?(?:下床|上下|下人|下地|过人|走人|留|空)|左右.{0,4}(?:留|空)|(?:一边|一侧).{0,4}(?:留|空)',
     ('sides_free', 'beside_head', 'aisle', 'open_area'), ()),
]
_SIDE = rf'{words.NUM}(?:\s*米\s*[\d一二两三四五六七八九半]?)?'
PATTERNS = {
    'split': r'[，。；;,！!？?\n]|而且|并且|然后|另外|但是?|不过|可是|(?<=[^\d\s])\s+(?=[^\d\s])',
    'skip': r'挡|堵|遮|绊|碍',                          # 「别挡门」这些本来就是必须守的规矩
    'neg': words.NEG,
    'not_neg': r'特别|分别|差不多|要不',                 # 里面有「别」「不」，但不是「不要」的意思
    'room': r'房|屋|卧|厅|书斋|面积|开间|进深|[平㎡]',
    'pair': rf'({_SIDE})\s*(厘米|公分|cm|CM)?\s*(?:乘以?|[xX×*])\s*({_SIDE})\s*(厘米|公分|cm|CM)?',
    'area': rf'({words.NUM})\s*(?:个)?\s*(?:平方米|平方|平米|平|㎡)',
    'wall': r'([东南西北])(?:边|面|侧)?(?:的|那面|那边)?墙',
    'gone': r'不要|没有|不用|不放|不摆|不买|不需要|别放|卖|扔|送人|拿走|搬走',        # 「不要电视」「以前有个大沙发，都卖掉了」
    'so': r'^(?:都|全|已经|早就|后来)',
    'thing': r'(?:放|摆|加|塞|添|搬)(?:进|上|入|来|下|在)?(?:一|两|几|\d)?(?:个|张|台|把|架|只|盏|块|组|套|件)(?!人|位|娃|孩子)[\u4e00-\u9fa5]',
    'hole': r'窗|门',
    'place': r'窗|门|地方|空',
}


def _has(name, s):
    return re.search(PATTERNS[name], s) is not None


def sizes(c):
    """半句里说到的长度：([(几米, 几米)…], [单个长度…])。"""
    def side(s, unit):
        return words.metres(s) if '米' in s else words.number(s) * (.01 if unit else 1)
    pairs = []
    for a, ua, b, ub in re.findall(PATTERNS['pair'], c):
        a, b = side(a, ua or ub), side(b, ub or ua)
        k = .01 if max(a, b) > 20 else 1
        pairs.append((round(a * k, 3), round(b * k, 3)))
    rest = re.sub(PATTERNS['pair'], '，', c)
    return pairs, [v for v in map(words.metres, re.findall(words.LEN, rest)) if v] + words.bare(rest)


def _close(v, xs):
    return any(abs(v - x) < 0.051 for x in xs if x)


def _both(pair, w, d):
    """「1.2 乘 0.6」这样一对数，和一件东西的长宽对不对得上（横竖都行）。"""
    a, b = pair
    return _close(a, [w]) and _close(b, [d]) or _close(a, [d]) and _close(b, [w])


def _own(f):
    b = C.FURNITURE[f['type']]
    return [f.get('w') or b[1], f.get('d') or b[2]]


def _named(said, have):
    """话里的叫法（bed 是没说清哪种床）和清单、要求里的种类对不对得上。"""
    return bool(have) and (have in C.BEDS if said == 'bed' else C.same_kind(said, have))


def _wish_kinds(c, ms, wishes):
    """半句里像要求的说法，却没有对得上的要求：返回该有哪几种。"""
    if _has('skip', c):
        return []
    holes = [t for t, p in (('window', '窗'), ('door', '门')) if p in c]
    plain = re.sub(PATTERNS['not_neg'], lambda t: '〇' * len(t.group()), c)
    side = re.search(PATTERNS['wall'], c)
    side = side and {'东': 'E', '南': 'S', '西': 'W', '北': 'N'}[side.group(1)]
    several = len(set(ms)) > 1
    out = []
    for pat, yes, no in CUES:
        t = re.search(pat, c)
        if not t:
            continue
        neg = _has('neg', plain[max(0, t.start() - 8):t.end()])
        want = no if neg else yes + (('against_wall', 'centered') if '墙' in c and 'near' in yes else ())

        def fits(w, who):
            if w['kind'] not in want:
                return False
            if w['kind'] in ('aisle', 'open_area'):
                return True
            item, target = any(_named(k, w.get('item')) for k in who), any(_named(k, w.get('target')) for k in ms)
            if ms and not (item or target) or several and w.get('target') in C.FURNITURE and not (item and target):
                return False                            # 说的是另一件，或者挨着的对象不对
            if side and w['kind'] in ('against_wall', 'not_against_wall') and side not in (w.get('wall') or ''):
                return False                            # 说了北墙，听到的不是北墙
            return not (w['kind'] in ('near', 'far') and holes and w.get('target') in ('window', 'door') and w['target'] not in holes)
        if not all(any(fits(w, who) for w in wishes) for who in ([[k] for k in set(ms)] if several and '都' in c else [ms])):      # 「沙发和电视柜都靠墙」每件都要有
            out += [k for k in want or ('none',) if k not in out]
    return out


def _uses(v, w, c):
    """这条要求用上了话里的这个数没有。「离门一米以上」这种，程序按固定的远近算，够得上就行。"""
    if w['kind'] in ('near', 'far'):
        return '离' in c and (v <= C.FAR if w['kind'] == 'far' else v >= C.NEAR)
    return _close(v, [w.get('min'), w.get('w'), w.get('d')])


def _size_left(c, ms, mine, wishes, room, dims):
    """半句里有没有哪个长度、面积，既不是家具的，也不是要求的，也不是房间的。"""
    about_room = not ms or _has('room', c)
    if not room and about_room:
        return False                                    # 不知道房间多大，没法判断
    pairs, singles = sizes(c)
    for p in pairs:
        if not (any(_both(p, *_own(f)) for f in mine) or _close(p[0], dims) and _close(p[1], dims) or
                any(w['kind'] == 'open_area' and _both(p, w['w'], w['d']) for w in wishes)):
            return True
    for v in singles:
        if not (any(_close(v, _own(f)) for f in mine) or any(_uses(v, w, c) for w in wishes) or about_room and _close(v, dims)):
            return True
    if room:
        cut = room.spec.get('notch') or {'w': 0, 'd': 0}
        size = room.spec['w'] * room.spec['d'] - cut['w'] * cut['d']
        return any(abs(words.number(x) - size) > max(1, .1 * size) for x in re.findall(PATTERNS['area'], c))
    return False


def unused(text, room, spec):
    """返回 [{'text': 原话, 'why': 'size'|'wish'|'count'|'thing', 'kinds': [...], 'items': [...]}]。room 可以是 None。"""
    furniture, wishes, out = spec['furniture'], spec['wishes'], []
    told = [x for x in (re.sub(r'\s', '', s) for s in spec.get('unsupported') or []) if x]      # 已经说过管不了的，不再重复
    dims = []
    if room:
        s = room.spec
        cut = s.get('notch') or {}
        dims = [s['w'], s['d'], cut.get('w'), cut.get('d')]
    holes = [v for o in (room.spec.get('doors') or []) + (room.spec.get('windows') or []) for v in (o['width'], o.get('sill'))] if room else []
    counted = {f['type']: f['count'] for f in words.listen(text)['furniture'] if f['count'] > 1}
    everywhere = [k for _, _, k in words.mentions(text)]
    odd = any(not any(_named(k, f['type']) for k in everywhere) for f in furniture)      # 清单里有词表不认得的叫法，例如「四个人吃饭的桌子」
    parts = [c.strip() for c in re.split(PATTERNS['split'], text) if c.strip()]
    for n, c in enumerate(parts):
        ms = [k for _, _, k in words.mentions(c)]
        ms += ['other'] * any(f['type'] == 'other' and f.get('name') and f['name'] in c for f in furniture)
        mine = [f for f in furniture if any(_named(k, f['type']) for k in ms)] if ms else furniture
        after = parts[n + 1] if n + 1 < len(parts) and _has('so', parts[n + 1]) else ''
        kinds = _wish_kinds(c, ms, wishes)
        if kinds:
            why = 'wish'
        elif _size_left(c, ms, mine, wishes, room, dims + holes * _has('hole', c)):
            why = 'size'
        elif any(k in counted and sum(f.get('count') or 1 for f in furniture if C.same_kind(k, f['type'])) < counted[k] for k in ms):
            why = 'count'
        elif any(not any(_named(k, f['type']) for f in furniture) for k in ms) and not _has('gone', c + after) or \
                not ms and not odd and _has('thing', c) and not _has('place', c):
            why = 'thing'
        else:
            continue
        bare = re.sub(r'\s', '', c)
        if not any(bare in x or x in bare for x in told):
            out.append({'text': c, 'why': why, 'kinds': kinds, 'items': list(dict.fromkeys(ms))})
    return out
