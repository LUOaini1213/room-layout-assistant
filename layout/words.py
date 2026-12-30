"""不用大模型的听法：关键词表加正则。③和④用它，网页里也用同一套思路。"""
import re

from . import catalog as C

DIGIT = {'零': 0, '一': 1, '二': 2, '两': 2, '俩': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '半': 5}
NUM = r'(?:\d+(?:\.\d+)?|[零一二两三四五六七八九十]+(?:点[零一二三四五六七八九]+)?)'
LEN = rf'(?:{NUM}\s*米\s*[\d一二两三四五六七八九半]?(?![\d一二三四五六七八九]*\s*[乘xX×*])|{NUM}\s*(?:厘米|公分|cm|CM|m|M|mm|毫米))'
# 没写单位的宽度：「至少 120」「80 宽」，按厘米算。后面跟着别的单位的（32 寸、100 块）不算
BARE = r'(?<![\d.])(?:(?<=至少)|(?<=至少\s)|(?<=起码)|(?=\d{2,3}\s*(?:宽|长|深|以上|左右)))\d{2,3}(?![\d.]|\s*(?:米|厘米|公分|毫米|[cm]|元|块|平|本|寸|斤|岁|人|个|把|张|件))'
# 说在家具后面的尺寸：「衣柜要两米的」「书桌大概 120 宽」。整个半句只说这一件事才算
AFTER = rf'\s*(?:的话|也|就|要|得|最好|大概|大约|差不多|至少|起码|宽度|长度|宽|长|是|有|做|来|个)*\s*({LEN}|{BARE})\s*(?:宽|长|的|左右|以上|就行|就够了|吧)*\s*'
WORDS = [
    ('nightstand', r'床头柜|床头小柜'), ('bunk_bed', r'上下铺|高低床|双层床|上下床|子母床'),
    ('crib', r'婴儿床|宝宝床'), ('bed_king', r'大床|king\s*size'), ('bed_double', r'双人床'),
    ('bed_single', r'单人床|小床|儿童床'), ('wardrobe', r'衣柜|衣橱|大衣柜'),
    ('chest', r'斗柜|五斗橱|五斗柜|抽屉柜'), ('dresser', r'梳妆台|化妆台|化妆桌'),
    ('desk', r'书桌|写字台|电脑桌|办公桌|写字桌|学习桌|工作台'), ('bookshelf', r'书架|书柜|书橱'),
    ('storage', r'储物柜|收纳柜|杂物柜|置物柜'), ('sofa_3', r'三人(?:位)?(?:的)?沙发|大沙发'),
    ('sofa_2', r'(?:双人|两人)(?:位)?(?:的)?沙发|小沙发'), ('armchair', r'单人(?:位)?(?:的)?沙发|扶手椅|休闲椅|躺椅'),
    ('coffee_table', r'茶几|咖啡桌'), ('side_table', r'边几|小圆桌|小边桌'), ('tv_stand', r'电视柜|电视机?'),
    ('dining_table_6', r'六人(?:位)?(?:的)?(?:餐|饭)桌|6\s*人(?:位)?(?:的)?(?:餐|饭)桌'),
    ('dining_table_2', r'(?:两|双|二|2)\s*人(?:位)?(?:的)?(?:小)?(?:餐|饭)桌'),
    ('dining_table_4', r'(?:四人|4\s*人)?(?:位)?(?:的)?(?:餐桌|饭桌)'), ('shoe_cabinet', r'鞋柜|鞋架'),
    ('fridge', r'冰箱'), ('piano', r'钢琴'), ('plant', r'绿植|盆栽|花盆|大盆植物'), ('sofa_3', r'沙发'),
]
# 件数：前面不能紧挨着小数点、「米」「宽」「乘」这些字，免得把「宽 3.1」「米八」听成 3 件、8 件
MEASURE = r'(?:个|张|把|台|组|套|盆|只|架|件|条)'
COUNT = r'(?<![\d.点米宽长深乘xX×*零一二两三四五六七八九十])(?:\d{1,2}|[一二两三四五六七八九十]+)'
NEG = r'(?:不要|别|不能|不想|不可以|勿|避免|不可|不许|不)'


def number(s):
    s = s.strip()
    if re.fullmatch(r'\d+(?:\.\d+)?', s):
        return float(s)
    whole, _, frac = s.partition('点')
    if '十' in whole:
        a, _, b = whole.partition('十')
        v = (DIGIT.get(a, 1) if a else 1) * 10 + (DIGIT.get(b, 0) if b else 0)
    else:
        v = 0
        for ch in whole:
            v = v * 10 + DIGIT.get(ch, 0)
    return v + (float('0.' + ''.join(str(DIGIT.get(c, 0)) for c in frac)) if frac else 0)


def metres(s):
    """一段长度文字换成米：1米8、一米八、80公分、1.8m。"""
    t = re.fullmatch(rf'\s*({NUM})\s*米\s*([\d一二两三四五六七八九半]?)\s*', s)
    if t:
        tail = t.group(2)
        extra = 0 if not tail else (int(tail) if tail.isdigit() else DIGIT[tail]) / 10
        return round(number(t.group(1)) + extra, 3)
    t = re.fullmatch(rf'\s*({NUM})\s*(厘米|公分|cm|CM|m|M|mm|毫米)\s*', s)
    if not t:
        return None
    k = {'厘米': .01, '公分': .01, 'cm': .01, 'm': 1, 'mm': .001, '毫米': .001}[t.group(2).lower()]
    return round(number(t.group(1)) * k, 3)


def size_of(s):
    """一段尺寸文字换成米，没写单位的按厘米。"""
    return int(s) / 100 if s.strip().isdigit() else metres(s)


def bare(text):
    """没写单位的宽度，只收 20 到 400 厘米之间的。"""
    return [int(x) / 100 for x in re.findall(BARE, text) if 20 <= int(x) <= 400]


def lengths(text):
    """话里出现过的所有长度（米），包括「3.6 乘 3 米」里没带单位的那个。"""
    out = [metres(x) for x in re.findall(LEN, text)]
    for a, b in re.findall(rf'({NUM})\s*(?:米)?\s*(?:乘以?|[xX×*])\s*({NUM})', text):
        a, b = number(a), number(b)
        k = .01 if max(a, b) > 20 else 1
        out += [round(a * k, 3), round(b * k, 3)]
    return [x for x in out if x] + bare(text)


def room_size(text):
    """从话里找房间长宽。"""
    t = re.search(rf'({NUM})\s*(米?)\s*(?:乘以?|[xX×*])\s*({NUM})\s*(米|厘米|公分)?', text)
    if not t:
        t = re.search(rf'长\s*({NUM})\s*(米?)[，,\s]*宽\s*({NUM})\s*(米)?', text)
    if not t:
        return None
    a, b = number(t.group(1)), number(t.group(3))
    k = .01 if max(a, b) > 20 else 1
    return round(a * k, 2), round(b * k, 2)


def mentions(text):
    """找出话里提到的家具：[(起点, 终点, 种类)]，长词优先，不重复占字。"""
    used, out = [False] * len(text), []
    for kind, pat in WORDS:
        for t in re.finditer(pat, text):
            if t.end() > t.start() and not any(used[t.start():t.end()]):
                out.append((t.start(), t.end(), kind))
                for i in range(t.start(), t.end()):
                    used[i] = True
    for t in re.finditer(r'床(?![垫单边尾上])', text):
        if not used[t.start()]:
            out.append((t.start(), t.end(), 'bed'))
    return sorted(out)


def listen(text):
    """返回 {'furniture', 'wishes', 'unsupported'}，格式和大模型那边一样。"""
    found = mentions(text)
    furn = {}
    for a, b, kind in found:
        before = text[max(0, a - 14):a]
        before = re.split(r'[，。；、,;！!]|和|跟|再', before)[-1]
        size = None
        t = re.search(rf'({LEN})\s*(?:宽|长)?\s*(?:的|大)?\s*(?:小|双人|单人)?$', before)
        if t:
            size = metres(t.group(1))
        t = re.search(r'(?<![\d零一二两三四五六七八九十])米([五八])\s*(?:宽)?\s*的?$', before)
        if t and not size:                          # 「米八大床」就是一米八
            size = 1 + DIGIT[t.group(1)] / 10
        t = re.fullmatch(AFTER, re.split(r'[，。；;,！!？?\n]', text[b:])[0])
        if t and not size and not re.search(r'[离距隔]', re.split(r'[，。；;,！!？?\n]', text[:a])[-1]):      # 「茶几离沙发 40 公分」说的是远近
            size = size_of(t.group(1))
        if kind == 'bed':
            if size:
                kind = 'bed_king' if size >= 1.75 else 'bed_double' if size >= 1.3 else 'bed_single'
            elif any(k in C.BEDS for k in furn):
                continue
            elif re.match(r'床头', text[a:a + 2]) or a == 0:
                kind = 'bed_double' if not any(k in C.BEDS for _, _, k in found) else None
            else:
                kind = 'bed_double'
            if kind is None:
                continue
        plain = re.sub(rf'{LEN}\s*(?:宽|长)?\s*的?', '', before)
        t = re.search(rf'({COUNT}|一对|几)\s*{MEASURE}?\s*(?:单人|双人|小|大)*$', plain) or \
            re.match(rf'\s*(?:({COUNT}|一对)\s*{MEASURE}|(俩))', text[b:b + 6])        # 「床头柜两个」「书架俩」
        n = 1
        if t:
            said = next(x for x in t.groups() if x)
            n = 2 if said in ('一对', '俩') else 1 if said == '几' else int(number(said) or 1)
        fam = next((k for k in furn if k != kind and C.same_kind(k, kind) and
                    text[a:b] in ('沙发', '餐桌', '饭桌', '大床', '小床', '电视')), None)
        if fam:
            continue
        f = furn.setdefault(kind, {'type': kind, 'count': 1})
        f['count'] = max(f['count'], min(n, 6))
        if size and abs(size - C.FURNITURE[kind][1]) > 0.01 and 0.3 <= size <= 4:
            f['w'] = size
    # 表里没有、但说了长宽的东西
    for t in re.finditer(rf'([\u4e00-\u9fa5]{{2,4}}?)(?:是|大概|大约)?长\s*({LEN})[，,\s]*宽\s*({LEN})', text):
        if not re.search(r'房|室|厅|间', t.group(1)) and not mentions(t.group(1)):
            furn['other'] = {'type': 'other', 'count': 1, 'name': t.group(1), 'w': metres(t.group(2)), 'd': metres(t.group(3))}
    wishes, unknown = [], []
    subject = None
    for clause in re.split(r'[，。；;,！!？?\n]|而且|并且|然后|另外|(?<=[^\d\s])\s+(?=[^\d\s])', text):
        clause = clause.strip()
        if not clause:
            continue
        got, subject = _clause(clause, subject, furn)
        if got is None:
            unknown.append(clause)
        else:
            wishes += got
    return {'furniture': list(furn.values()), 'wishes': wishes, 'unsupported': unknown}


def _wall(c):
    t = re.search(r'([东南西北])(?:边|侧|面|头)?(?:的|那面|那堵)?(?:墙|边|侧|面)', c)
    if t:
        return {'东': 'E', '南': 'S', '西': 'W', '北': 'N'}[t.group(1)]
    if re.search(r'门(?:口)?(?:的)?(?:正)?对面', c):
        return 'opposite_door'
    if re.search(r'窗(?:户|子)?(?:的)?(?:正)?对面', c):
        return 'opposite_window'
    if re.search(r'窗(?:户|子)?(?:那|这|所在)?(?:一)?(?:面|边|侧)?(?:的)?墙', c):
        return 'window_wall'
    if re.search(r'左(?:手)?(?:边|侧|面)?(?:的|那面)?(?:墙|边|手)', c):
        return 'left_of_door'
    if re.search(r'右(?:手)?(?:边|侧|面)?(?:的|那面)?(?:墙|边|手)', c):
        return 'right_of_door'
    if re.search(r'长(?:的|边)?(?:的|那面|那边)?(?:那面)?墙', c):
        return 'long_wall'
    if re.search(r'短(?:的|边)?(?:的|那面|那边)?(?:那面)?墙', c):
        return 'short_wall'
    return None


def _clause(c, subject, furn):
    ms = [(a, b, k) for a, b, k in mentions(c)]
    bed = next((k for k in furn if k in C.BEDS), None)
    ms = [(a, b, bed if k == 'bed' else k) for a, b, k in ms if k != 'bed' or bed]
    ms = [(a, b, next((x for x in furn if x == k), next((x for x in furn if C.same_kind(x, k)), k))) for a, b, k in ms]
    if not ms and re.search(r'床(?:尾|边|头)', c) and bed:
        ms = [(0, 0, bed)]
    if 'other' in furn and furn['other']['name'] in c:
        ms.insert(0, (0, 0, 'other'))
    out = []
    item = ms[0][2] if ms else subject
    other = next((k for _, _, k in ms[1:] if k != item), None)
    neg = bool(re.search(NEG, c))
    wall = _wall(c)
    ls = lengths(c)

    def add(kind, **kw):
        if kind in ('open_area', 'aisle') or item in furn:
            out.append({'kind': kind, **({} if kind in ('open_area', 'aisle') else {'item': item}), **kw})

    if re.search(r'空地|空出|留出?.{0,8}(?:空间|地方|区域|位置)|活动区|玩耍|瑜伽|垫子', c) and len(ls) >= 1:
        add('open_area', w=ls[-2] if len(ls) > 1 else ls[0], d=ls[-1])
        return out, item
    if re.search(r'过道|通道|走道|走路的地方', c) and ls:
        add('aisle', min=ls[-1])
        return out, item
    if re.search(r'两(?:边|侧|头)|左右', c) and re.search(r'下床|上下|过人|走人|留|空', c) and (bed or item):
        item = bed or item
        add('sides_free', n=2, **({'min': ls[-1]} if ls else {}))
        return out, item
    if re.search(rf'{NEG}.{{0,6}}(?:对|冲|朝|正对)(?:着|到)?.{{0,3}}门', c):
        item = bed if re.search(r'床', c) and bed else item
        add('not_facing_door')
    elif neg and re.search(r'窗', c) and re.search(r'床头|靠|贴|下|背', c) and not re.search(r'挡|遮', c):
        add('not_under_window')
    elif neg and wall and re.search(r'靠|贴|挨|放|摆', c):
        add('not_against_wall', wall=wall)
    elif re.search(r'挡|堵|走得开|走得过去|别碍|不碍', c) and not re.search(r'靠|旁|边放', c):
        return out, item
    else:
        if item == 'nightstand' and re.search(r'床(?:头)?(?:的)?(?:两|左|右|旁|边|侧)|两(?:边|侧)|一边一个|各(?:放)?一', c) and bed:
            add('beside_head', target=bed)
            return out, item
        if re.search(r'远离|离.{0,6}远', c):
            add('far', target='window' if re.search(r'窗', c) else 'door' if '门' in c else other or 'door')
            return out, item
        if re.search(r'墙角|角落|拐角', c):
            add('in_corner')
        if re.search(r'居中|正中', c):
            add('centered')
        if re.search(r'对着|正对|面对|朝着|朝向|面朝|冲着', c):
            if other:
                add('facing', target=other)
            elif re.search(r'窗', c) and not re.search(r'窗(?:户)?对面', c):
                add('facing', target='window')
            elif re.search(r'电视', c) and 'tv_stand' in furn:
                add('facing', target='tv_stand')
        elif wall and re.search(r'靠|贴|挨|放|摆|在|顶|抵|挪', c):
            add('against_wall', wall=wall)
        elif re.search(r'(?:靠|贴|挨|顶|抵)(?:着|住|到)?墙', c):
            for k in dict.fromkeys([k for _, _, k in ms if k in furn] or [item]):
                if k in furn:
                    out.append({'kind': 'against_wall', 'item': k})
        elif re.search(r'窗(?:户|子|台)?(?:的)?(?:旁|边|下|底|前|口|跟)|(?:靠|临|挨|近)(?:着|近)?窗', c):
            add('near', target='window')
        elif re.search(r'进门(?:处|口|的地方|就|放|位置)|门(?:口|边|旁)(?:边|旁)?(?:放|摆|的|有|附近)|(?:靠|挨|近)(?:着|近)?门', c):
            add('near', target='door')
        elif other and re.search(r'旁|边上|附近|挨|靠近|紧|边|前面|前头|跟前', c):
            add('near', target=other)
    if out or ms or re.search(rf'房|室|厅|厨|书斋|客餐|{NUM}\s*米|平方?|门|走', c):
        return out, item
    return None, item
