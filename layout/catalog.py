"""家具表和各种净宽。单位米；出处见 DESIGN.md。内部一律换算成 5 厘米一格的整数。"""
import math

CELL = 0.05


def u(metres):
    """米换成格，往上取整（家具宁可算大一点）。"""
    return int(math.ceil(metres / CELL - 1e-6))


def u_floor(metres):
    return int(math.floor(metres / CELL + 1e-6))


def m(cells):
    return round(cells * CELL, 2)


WALK = 0.75          # 走得开的净宽
BED_SIDE = 0.75      # 床边空地
BED_HEAD = 0.45      # 床头这一段可以放床头柜，不算空地
DOOR_FRONT = 0.75    # 往外开的门和推拉门前面
WINDOW_FRONT = 0.60  # 窗前这么深以内不放高家具
SILL = 0.90
SIDES_FREE = 0.60
TOUCH = 0.05
NEAR, NEAR_DOOR, FAR = 0.5, 1.0, 1.5
BESIDE_GAP, HEAD_ZONE = 0.10, 0.50
CENTRE = 0.15

# 种类: 中文名, 宽, 深, 高, 使用空间的样子, 使用空间深度
# 样子：front 正面一条；side 左右长边任一条；both 前后各一条；none 不要求
FURNITURE = {
    'bed_single': ('单人床', 0.90, 1.90, 0.45, 'side', BED_SIDE),
    'bed_double': ('双人床', 1.50, 2.00, 0.45, 'side', BED_SIDE),
    'bed_king': ('1.8米大床', 1.80, 2.00, 0.45, 'side', BED_SIDE),
    'bunk_bed': ('上下铺', 0.90, 1.90, 1.70, 'side', BED_SIDE),
    'crib': ('婴儿床', 0.65, 1.25, 0.90, 'side', BED_SIDE),
    'nightstand': ('床头柜', 0.40, 0.40, 0.50, 'none', 0),
    'wardrobe': ('衣柜', 1.20, 0.60, 2.00, 'front', 0.60),
    'chest': ('斗柜', 0.75, 0.45, 0.80, 'front', 0.60),
    'dresser': ('梳妆台', 0.80, 0.45, 0.75, 'front', 0.60),
    'desk': ('书桌', 1.05, 0.50, 0.75, 'front', 0.75),
    'bookshelf': ('书架', 0.80, 0.30, 1.80, 'front', 0.60),
    'storage': ('储物柜', 1.00, 0.50, 1.80, 'front', 0.60),
    'sofa_2': ('双人沙发', 1.30, 0.85, 0.80, 'front', 0.30),
    'sofa_3': ('三人沙发', 1.85, 0.85, 0.80, 'front', 0.30),
    'armchair': ('单人沙发', 0.85, 0.85, 0.80, 'front', 0.30),
    'coffee_table': ('茶几', 1.05, 0.50, 0.45, 'none', 0),
    'side_table': ('边几', 0.45, 0.45, 0.50, 'none', 0),
    'tv_stand': ('电视柜', 1.20, 0.40, 0.50, 'none', 0),
    'dining_table_2': ('两人餐桌', 0.80, 0.80, 0.75, 'both', 0.75),
    'dining_table_4': ('四人餐桌', 1.20, 0.80, 0.75, 'both', 0.75),
    'dining_table_6': ('六人餐桌', 1.50, 0.80, 0.75, 'both', 0.75),
    'shoe_cabinet': ('鞋柜', 0.80, 0.35, 1.00, 'front', 0.60),
    'fridge': ('冰箱', 0.60, 0.65, 1.70, 'front', 0.75),
    'piano': ('立式钢琴', 1.50, 0.60, 1.20, 'front', 0.75),
    'plant': ('绿植', 0.40, 0.40, 1.20, 'none', 0),
    'other': ('其他', 0.60, 0.50, 1.00, 'front', 0.60),
}
BEDS = ('bed_single', 'bed_double', 'bed_king', 'bunk_bed', 'crib')
SOFAS = ('sofa_2', 'sofa_3', 'armchair')
TABLES = ('dining_table_2', 'dining_table_4', 'dining_table_6')
NO_BACK = TABLES + ('coffee_table', 'side_table', 'plant')   # 不分前后，任一边贴墙就算靠墙
SEATED = ('desk', 'dresser')      # 「对着」按坐着的人脸朝哪边算，也就是背面那边
FAMILIES = [('bed_single', 'bed_double', 'bed_king'), ('sofa_2', 'sofa_3', 'armchair'), TABLES]

KINDS = ('against_wall', 'not_against_wall', 'in_corner', 'near', 'far', 'facing',
         'not_facing_door', 'not_under_window', 'beside_head', 'sides_free', 'centered',
         'open_area', 'aisle')
WALLS = ('N', 'S', 'E', 'W')
WALL_CN = {'N': '北墙', 'S': '南墙', 'E': '东墙', 'W': '西墙'}
DIR_CN = {'N': '北', 'S': '南', 'E': '东', 'W': '西'}


def family(kind):
    for f in FAMILIES:
        if kind in f:
            return f[0]
    return kind


def same_kind(asked, have):
    """要求里写的种类和实际家具是不是同一类。1.5 米床写成大床这种不算错，尺寸另外比。"""
    return family(asked) == family(have)


def name_of(item):
    if item['type'] == 'other':
        return item.get('name') or '其他'
    base = FURNITURE[item['type']][0]
    if item['type'] == 'bed_double' and abs(item['w'] - 1.5) > 0.01:
        return f"{item['w']:g}米床"
    return base


def expand(furniture):
    """家具清单展开成一件一条，补上尺寸。返回 [{type,name,w,d,h,n}]，n 是同类里的第几件。"""
    out, seen = [], {}
    for f in furniture:
        t = f['type']
        base = FURNITURE[t]
        for _ in range(max(1, int(f.get('count') or 1))):
            it = {'type': t, 'w': m(u(float(f.get('w') or base[1]))),
                  'd': m(u(float(f.get('d') or base[2]))),
                  'h': float(f.get('h') or base[3])}
            if t == 'other':
                it['name'] = f.get('name') or '其他'
            seen[t] = seen.get(t, 0) + 1
            it['n'] = seen[t]
            it['name'] = name_of(it)
            out.append(it)
    for it in out:
        if seen[it['type']] > 1:
            it['label'] = f"{it['name']}{it['n']}"
        else:
            it['label'] = it['name']
    return out
