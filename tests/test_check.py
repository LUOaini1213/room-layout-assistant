"""裁判：每条规矩、每种要求都用手算得出的例子，一对一错。"""
import pytest

from layout import catalog as C
from layout.check import RULES, furniture_diff, hard, wish_ok
from layout.room import Room, turn_walls

ROOM = {'w': 4.0, 'd': 3.0, 'doors': [{'wall': 'S', 'offset': 0.0, 'width': 0.9, 'swing': 'in'}],
        'windows': [{'wall': 'N', 'offset': 2.0, 'width': 1.5, 'sill': 0.9}]}


def put(t, x, y, back, **k):
    b = C.FURNITURE[t]
    return {'type': t, 'w': k.get('w', b[1]), 'd': k.get('d', b[2]), 'h': k.get('h', b[3]), 'x': x, 'y': y, 'back': back}


def broken(items, room=ROOM, **k):
    return [r for r in RULES if hard(room, items, **k)[r]]


def test_good_layout_passes():
    assert broken([put('bed_double', 2.5, 0.0, 'S'), put('desk', 1.4, 2.5, 'N')]) == []


@pytest.mark.parametrize('items,rule', [
    ([put('bed_double', 2.5, 0.0, 'S'), put('desk', 2.0, 1.9, 'N')], 'overlap'),            # 身子压身子
    ([put('desk', 2.0, 2.5, 'N'), put('plant', 2.3, 1.9, 'N')], 'overlap'),                 # 压着书桌前的空地
    ([put('desk', 2.0, 2.55, 'N')], 'inside'),
    ([put('plant', 0.5, 0.5, 'N')], 'door'),
    ([put('wardrobe', 2.5, 2.4, 'N')], 'window'),
])
def test_each_rule_catches(items, rule):
    assert rule in broken(items)


def test_low_furniture_may_stand_under_window():
    assert 'window' not in broken([put('desk', 2.0, 2.5, 'N')])
    floor = {**ROOM, 'windows': [{**ROOM['windows'][0], 'sill': 0}]}
    assert 'window' in broken([put('desk', 2.0, 2.5, 'N')], floor)


def test_walk_needs_the_full_width():
    """两件柜子之间留 0.70 米走不到后面的斗柜，留 0.75 米就走得到。"""
    left, chest = put('plant', 0.0, 1.0, 'W', w=1.0, d=0.5), put('chest', 0.5, 2.55, 'N', w=0.7)
    assert broken([left, put('plant', 1.2, 1.0, 'W', w=0.9, d=2.8), chest]) == ['walk']
    assert broken([left, put('plant', 1.25, 1.0, 'W', w=0.9, d=2.75), chest]) == []


def test_second_door_must_be_reachable():
    two = {**ROOM, 'windows': [], 'doors': ROOM['doors'] + [{'wall': 'N', 'offset': 0.0, 'width': 0.9, 'swing': 'slide'}]}
    block = put('plant', 0.0, 1.2, 'W', w=0.4, d=4.0)
    assert 'walk' in broken([block], two)
    assert broken([], two) == []


def test_notch_counts_as_wall_and_as_blocked():
    room = {**ROOM, 'windows': [], 'notch': {'corner': 'NE', 'w': 1.0, 'd': 1.0}}
    assert 'inside' in broken([put('plant', 3.2, 2.2, 'N')], room)
    assert wish_ok(Room(room), [put('chest', 3.1, 1.55, 'N')], {'kind': 'against_wall', 'item': 'chest', 'wall': 'N'})


BED = put('bed_double', 1.25, 1.0, 'N')
CASES = [
    ({'kind': 'against_wall', 'item': 'bed_double', 'wall': 'N'}, [BED], True),
    ({'kind': 'against_wall', 'item': 'bed_double', 'wall': 'N'}, [put('bed_double', 1.25, 0.9, 'N')], False),
    ({'kind': 'against_wall', 'item': 'bed_double', 'wall': 'E'}, [BED], False),
    ({'kind': 'not_against_wall', 'item': 'bed_double', 'wall': 'N'}, [BED], False),
    ({'kind': 'in_corner', 'item': 'plant'}, [put('plant', 3.6, 0.0, 'S')], True),
    ({'kind': 'in_corner', 'item': 'plant'}, [put('plant', 3.4, 0.0, 'S')], False),
    ({'kind': 'near', 'item': 'desk', 'target': 'window'}, [put('desk', 2.0, 2.0, 'N')], True),
    ({'kind': 'near', 'item': 'desk', 'target': 'window'}, [put('desk', 2.0, 1.9, 'N')], False),
    ({'kind': 'near', 'item': 'shoe_cabinet', 'target': 'door'}, [put('shoe_cabinet', 1.9, 0.0, 'S')], True),
    ({'kind': 'near', 'item': 'shoe_cabinet', 'target': 'door'}, [put('shoe_cabinet', 2.0, 0.0, 'S')], False),
    ({'kind': 'far', 'item': 'plant', 'target': 'door'}, [put('plant', 2.4, 0.0, 'S')], True),
    ({'kind': 'far', 'item': 'plant', 'target': 'door'}, [put('plant', 2.3, 0.0, 'S')], False),
    ({'kind': 'facing', 'item': 'sofa_2', 'target': 'tv_stand'}, [put('sofa_2', 1.0, 0.0, 'S'), put('tv_stand', 1.0, 2.6, 'N')], True),
    ({'kind': 'facing', 'item': 'sofa_2', 'target': 'tv_stand'}, [put('sofa_2', 1.0, 0.0, 'S'), put('tv_stand', 1.0, 2.6, 'S')], False),
    ({'kind': 'facing', 'item': 'sofa_2', 'target': 'tv_stand'}, [put('sofa_2', 1.0, 0.0, 'S'), put('tv_stand', 1.8, 2.6, 'N')], False),
    ({'kind': 'facing', 'item': 'desk', 'target': 'window'}, [put('desk', 2.0, 2.5, 'N')], True),
    ({'kind': 'facing', 'item': 'desk', 'target': 'window'}, [put('desk', 2.0, 0.0, 'S')], False),
    ({'kind': 'not_facing_door', 'item': 'bed_double'}, [put('bed_double', 0.9, 1.0, 'N')], True),
    ({'kind': 'not_facing_door', 'item': 'bed_double'}, [put('bed_double', 0.85, 1.0, 'N')], False),
    ({'kind': 'not_under_window', 'item': 'bed_double'}, [put('bed_double', 0.5, 1.0, 'N')], True),
    ({'kind': 'not_under_window', 'item': 'bed_double'}, [put('bed_double', 0.55, 1.0, 'N')], False),
    ({'kind': 'beside_head', 'item': 'nightstand', 'target': 'bed_double'}, [BED, put('nightstand', 2.85, 2.6, 'N')], True),
    ({'kind': 'beside_head', 'item': 'nightstand', 'target': 'bed_double'}, [BED, put('nightstand', 2.9, 2.6, 'N')], False),
    ({'kind': 'beside_head', 'item': 'nightstand', 'target': 'bed_double'}, [BED, put('nightstand', 2.75, 1.0, 'N')], False),
    ({'kind': 'sides_free', 'item': 'bed_double', 'n': 2}, [BED], True),
    ({'kind': 'sides_free', 'item': 'bed_double', 'n': 2}, [put('bed_double', 0.5, 1.0, 'N')], False),
    ({'kind': 'sides_free', 'item': 'bed_double', 'n': 1}, [put('bed_double', 0.5, 1.0, 'N')], True),
    ({'kind': 'sides_free', 'item': 'bed_double', 'n': 2}, [BED, put('nightstand', 2.75, 2.6, 'N')], True),
    ({'kind': 'sides_free', 'item': 'bed_double', 'n': 2}, [BED, put('nightstand', 2.75, 2.1, 'N')], False),
    ({'kind': 'centered', 'item': 'bed_double'}, [put('bed_double', 1.4, 1.0, 'N')], True),
    ({'kind': 'centered', 'item': 'bed_double'}, [put('bed_double', 1.45, 1.0, 'N')], False),
    ({'kind': 'open_area', 'w': 1.5, 'd': 3.0}, [BED], False),
    ({'kind': 'open_area', 'w': 1.25, 'd': 3.0}, [BED], True),
    ({'kind': 'open_area', 'w': 3.0, 'd': 1.25}, [BED], True),
    ({'kind': 'aisle', 'min': 0.9}, [put('desk', 2.0, 2.5, 'N')], True),
    ({'kind': 'near', 'item': 'piano', 'target': 'window'}, [BED], False),       # 清单里没有这件，算没做到
    ({'kind': 'against_wall', 'item': 'dining_table_4'}, [put('dining_table_4', 0.0, 1.5, 'N')], True),
    ({'kind': 'near', 'item': 'plant', 'target': 'window', 'which': 'any'}, [put('plant', 2, 2.6, 'N'), put('plant', 0, 1, 'W')], True),
    ({'kind': 'near', 'item': 'plant', 'target': 'window'}, [put('plant', 2, 2.6, 'N'), put('plant', 0, 1, 'W')], False),
]


@pytest.mark.parametrize('n', range(len(CASES)))
def test_wish(n):
    w, items, want = CASES[n]
    assert wish_ok(Room(ROOM), items, w) is want, w


def test_every_kind_is_covered():
    assert {c[0]['kind'] for c in CASES} == set(C.KINDS)


def test_furniture_list_is_compared_by_size():
    assert furniture_diff([{'type': 'bed_king'}], [put('bed_double', 0, 0, 'N', w=1.8)]) == ([], [])
    assert furniture_diff([{'type': 'bed_double'}], [put('bed_king', 0, 0, 'N')]) == (['双人床'], ['1.8米大床'])
    assert furniture_diff([{'type': 'plant', 'count': 2}], [put('plant', 0, 0, 'N')])[0] == ['绿植2']


def test_wall_words_follow_the_door():
    r = Room(ROOM)
    assert turn_walls(r, 'left_of_door') == ['W'] and turn_walls(r, 'opposite_door') == ['N']
    assert turn_walls(r, 'window_wall') == ['N'] and turn_walls(r, 'long_wall') == ['N', 'S']
    east = Room({**ROOM, 'doors': [{'wall': 'E', 'offset': 0.2, 'width': 0.8}]})
    assert turn_walls(east, 'left_of_door') == ['S']
