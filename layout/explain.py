"""把布置说成人话。理由不是编的：把主要那件换到别的墙重新解一次，看会丢掉什么。"""
from . import catalog as C
from .check import shallow, wish_ok
from .places import places
from .room import Room


def cn(kind, wish=None):
    if kind == 'window':
        return '窗'
    if kind == 'door':
        return '门'
    return C.FURNITURE[kind][0] if kind in C.FURNITURE else '房间'


def wall_text(wall):
    if wall in (None, 'any'):
        return '墙'
    walls = [wall] if isinstance(wall, str) else wall
    return '或'.join(C.WALL_CN[w] for w in walls)


def wish_text(w, names=None):
    """一条要求说成一句短话。"""
    k = w['kind']
    a = (names or {}).get(w.get('item')) or cn(w.get('item'))
    b = cn(w.get('target'))
    head = '床头' if w.get('item') in C.BEDS else ''
    return {
        'against_wall': lambda: f"{a}{head}靠{wall_text(w.get('wall'))}",
        'not_against_wall': lambda: f"{a}{head}不靠{wall_text(w.get('wall'))}",
        'in_corner': lambda: f'{a}放墙角',
        'near': lambda: f'{a}靠近{b}',
        'far': lambda: f'{a}离{b}远一点（至少 1.5 米）',
        'facing': lambda: f'{a}对着{b}',
        'not_facing_door': lambda: f'{a}不正对着门',
        'not_under_window': lambda: f'{a}{head}不在窗下',
        'beside_head': lambda: f'{a}放床头旁边',
        'sides_free': lambda: f"{a}{'两边' if w.get('n', 2) == 2 else '一边'}留 {w.get('min') or C.SIDES_FREE:g} 米能下床",
        'centered': lambda: f'{a}靠墙居中',
        'open_area': lambda: f"留一块 {w['w']:g} × {w['d']:g} 米的空地",
        'aisle': lambda: f"过道至少 {w['min']:g} 米",
    }[k]()


PROOF = {
    'proved': '放在任何位置都试算过，证明放不下。',
    'wall': '靠墙的摆法里没有一种能放下。',
    'walk': '家具能放进去，但人走不到每件跟前。',
    'timeout': '规定时间内没找到能放下的摆法。',
    'greedy': '按固定规则一件件放，放到{drop}时没地方了（不代表真的没办法）。',
    'search': '换着顺序试了几百次都没放下（不代表真的没办法）。',
    'empty': '没听出来要放什么家具。',
}


def main_item(items):
    """最值得解释的那件：床优先，其次沙发、餐桌，再其次最大的。"""
    for group in (C.BEDS[:4], ('sofa_3', 'sofa_2'), C.TABLES):
        for i, p in enumerate(items):
            if p['type'] in group:
                return i
    return max(range(len(items)), key=lambda i: items[i]['w'] * items[i]['d'])


def why_here(room, items, wishes, seconds=2):
    """主要那件为什么放这边：逐面墙换过去重解，记下丢了哪些要求。

    只拿现在做到的那几条去比；本来就没做到的不参加，免得求解器拿它去换别的，把理由说错。
    """
    from .solve import _try
    i = main_item(items)
    me = items[i]
    kept = [w for w in wishes if wish_ok(room, items, w)]
    walk = max([C.WALK] + [w['min'] for w in kept if w['kind'] == 'aisle'])
    cands = [places(room, it) for it in items]
    found = {}
    for back in C.WALLS:
        if back == me['back']:
            continue
        mine = [p for p in cands[i] if p.back == back and room.wall_gap(p.r, back)[0] <= 1]
        if not mine:
            found[back] = ('no_room', [])
            continue
        trial = list(cands)
        trial[i] = mine
        state, got = _try(room, items, kept, walk, seconds, comfort_on=False, cands=trial)
        if not got:
            found[back] = ('unknown' if state == 'timeout' else 'no_fit', [])
            continue
        out = [p.dict() for p in got]
        lost = [w for w in kept if not wish_ok(room, out, w)]
        how = 'same' if not lost else 'lost' if state == 'best' else 'maybe'
        if how == 'lost' and len(kept) > 1:        # 单独留这一条能不能做到：能，就只是要少做到几条，不是这条做不到
            alone = _try(room, items, lost[:1], walk, seconds, comfort_on=False, cands=trial)
            if not (alone[1] is None and alone[0] == 'none' or
                    alone[0] == 'best' and not wish_ok(room, [p.dict() for p in alone[1]], lost[0])):
                how = 'fewer'
        found[back] = (how, lost)
    return i, found


def why_text(room, items, wishes):
    i = main_item(items)
    me = items[i]
    part = '床头' if me['type'] in C.BEDS else '背面' if me['type'] not in C.NO_BACK else ''
    at = room.wall_gap(_rect(me), me['back'])[0] <= 1
    where = f"{me['label']}{part}靠{C.WALL_CN[me['back']]}" if at else f"{me['label']}没有靠墙，朝{C.DIR_CN[_opp(me['back'])]}"
    for w in wishes:                           # 用户自己指定了哪面墙，就不用再找理由
        walls = w.get('wall')
        if w['kind'] == 'against_wall' and walls and walls != 'any' and (isinstance(walls, str) or len(walls) == 1) \
                and C.same_kind(w['item'], me['type']) and wish_ok(room, items, w):
            return f'{where}，是照你说的放的。'
    if me['type'] in C.NO_BACK:
        return f"{me['label']}放在离门、离墙都留得出椅子位置的地方。"
    _, found = why_here(room, items, wishes)
    bits, same = [], []
    for back, (how, lost) in found.items():
        w = C.WALL_CN[back]
        if how == 'no_room':
            bits.append(f'{w}那边放不下它')
        elif how == 'no_fit':
            bits.append(f'换到{w}，别的家具就摆不开')
        elif how == 'lost':
            bits.append(f"换到{w}，「{wish_text(lost[0])}」就做不到")
        elif how == 'fewer':
            bits.append(f"换到{w}，就要少做到 {len(lost)} 条，比如「{wish_text(lost[0])}」")
        elif how in ('maybe', 'unknown'):       # 限时内没证明的，不说死
            bits.append(f'换到{w}，没试出' + (f'能保住「{wish_text(lost[0])}」的摆法' if lost else '能摆下的办法'))
        elif how == 'same':
            same.append(w)
    text = where
    if bits:
        text += '，因为' + '；'.join(bits)
    if same:
        text += ('；' if bits else '。') + f"靠{'、'.join(same)}也行，这里选了更顺手的一种"
    return text + '。'


def why_not(room, items, wishes, w):
    """一条没做到的要求：单独提它能不能做到；能的话是和哪条冲突。"""
    from .solve import _try
    if w['kind'] == 'aisle':
        got = _try(room, items, [], w['min'], 3, comfort_on=False)[1]
        return '和别的要求冲突' if got else '这些家具都放下以后，过道留不出这么宽'
    if w.get('item') and not any(C.same_kind(w['item'], p['type']) for p in items):
        return '清单里没有这件家具'
    state, got = _try(room, items, [w], C.WALK, 3, comfort_on=False)
    if not got or not wish_ok(room, [p.dict() for p in got], w):
        return '这些家具都要放的话，怎么摆都做不到这一条' if state in ('best', 'none') else '规定时间内没找到能做到的摆法'
    # 能单独做到：找出是哪一条和它顶上了
    for v in wishes:
        if v is w or v['kind'] == 'aisle':
            continue
        state, got = _try(room, items, [w, v], C.WALK, 3, comfort_on=False)
        if got and not all(wish_ok(room, [p.dict() for p in got], x) for x in (w, v)):
            return f'和「{wish_text(v)}」不能同时做到' if state == 'best' else f'没试出能和「{wish_text(v)}」同时做到的摆法'
    return '和其他几条加在一起时没能做到'


def unused_text(left):
    """没用上的原话放在最前面说：听漏了，程序自己不知道，只有用户看得出来。"""
    return '话里这几处没用上，请看一眼是不是听漏了：' + '；'.join(f"「{x['text']}」" for x in left) + '。'


def explain(room, spec, out, why=True):
    """返回几句话的列表。"""
    room = room if isinstance(room, Room) else Room(room)
    wishes = spec['wishes']
    lines = []
    if out['status'] == 'impossible':
        lines.append('摆不下。' + PROOF.get(out['proof'], '').format(drop=out.get('drop')))
        if spec['furniture']:
            lines.append('听到要放的是：' + '、'.join(p['label'] for p in C.expand(spec['furniture'])) + '。')
        for x in out.get('alone') or []:
            lines.append(f'{x}单独放进来都不行，它比这间房能用的地方还大。')
        if out.get('drop') and out['proof'] != 'greedy':
            lines.append(f"去掉{out['drop']}，其余的就能摆下。")
        elif out['proof'] not in ('greedy', 'empty'):
            one = sum(f.get('count') or 1 for f in spec['furniture']) == 1
            lines.append('得换小一号的。' if one else '只去掉一件还不够，得再少放几件或者换小一号的。')
    else:
        done = out['done']
        n = sum(done)
        if not wishes:
            lines.append('都摆下了，每件都走得到跟前。')
        elif n == len(wishes):
            lines.append(f'都摆下了，听到的 {n} 条要求全做到了。' if n > 1 else '都摆下了，听到的 1 条要求做到了。')
        else:
            lines.append(f'都摆下了，听到的 {len(wishes)} 条要求做到了 {n} 条。')
        if why:
            lines.append(why_text(room, out['items'], wishes))
            for w, ok in zip(wishes, done):
                if not ok:
                    lines.append(f"没做到：{wish_text(w)}。原因：{why_not(room, out['items'], wishes, w)}。")
        else:
            for w, ok in zip(wishes, done):
                if not ok:
                    lines.append(f'没做到：{wish_text(w)}。')
        for name, got in shallow(room, out['items']):
            lines.append(f'{name}跟前要空出的地方，人只能踏进去 {got:g} 米，用起来会挤。')
    if spec.get('unused'):
        lines.insert(1, unused_text(spec['unused']))
    for x in spec.get('unsupported') or []:
        lines.append(f'这句我管不了，没有处理：「{x}」。')
    if spec.get('filled'):
        lines.append(f"模型没听到「{'、'.join(spec['filled'])}」，程序按原话补上了。")
    if spec.get('lost'):
        lines.append('有一条要求说到了清单里没有的东西，没有处理。')
    return lines


def _rect(p):
    from .check import rect
    return rect(p)


def _opp(b):
    from .room import OPP
    return OPP[b]
