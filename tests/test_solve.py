"""求解器：和穷举核对，不许破坏硬规矩，摆不下要说摆不下。"""
import itertools
import random

import pytest

from layout import catalog as C
from layout.check import RULES, hard, wish_ok
from layout.places import places
from layout.room import Room
from layout.rules import arrange_greedy, clash
from layout.solve import Model, Tables, anywhere_infeasible, arrange


def brute(room, items, wishes):
    """两件家具全部候选位置两两试，返回最多能做到几条要求；放不下返回 None。"""
    a, b = (places(room, it) for it in items)
    best, top = None, len(wishes)
    pairs = [(p, q) for p, q in itertools.product(a, b) if not clash(p, q)]
    random.Random(3).shuffle(pairs)
    for p, q in pairs:
        out = [p.dict(), q.dict()]
        n = sum(wish_ok(room, out, w) for w in wishes)
        if (best is None or n > best) and not any(hard(room, out)[k] for k in RULES):
            best = n
            if best == top:
                break
    return best


SMALL = [
    ({'w': 2.4, 'd': 2.6, 'doors': [{'wall': 'S', 'offset': 0.1, 'width': 0.8}], 'windows': [{'wall': 'N', 'offset': 0.8, 'width': 1.2}]},
     ['bed_single', 'desk'], [{'kind': 'near', 'item': 'desk', 'target': 'window'}, {'kind': 'far', 'item': 'bed_single', 'target': 'door'}]),
    ({'w': 2.4, 'd': 2.2, 'doors': [{'wall': 'W', 'offset': 0.1, 'width': 0.8}], 'windows': [{'wall': 'E', 'offset': 0.5, 'width': 1.0}]},
     ['bed_single', 'wardrobe'], [{'kind': 'in_corner', 'item': 'wardrobe'}, {'kind': 'against_wall', 'item': 'bed_single', 'wall': ['W']}]),
    ({'w': 2.5, 'd': 2.4, 'doors': [{'wall': 'S', 'offset': 1.5, 'width': 0.9}], 'windows': []},
     ['bed_double', 'chest'], [{'kind': 'sides_free', 'item': 'bed_double', 'n': 2}, {'kind': 'near', 'item': 'chest', 'target': 'door'}]),
]


@pytest.mark.parametrize('room,types,wishes', SMALL)
def test_matches_brute_force(room, types, wishes):
    r = Room(room)
    want = brute(r, C.expand([{'type': t} for t in types]), wishes)
    got = arrange(r, [{'type': t} for t in types], wishes)
    assert (sum(got['done']) if got['status'] == 'ok' else None) == want


# 要求和「舒服」对着干：书桌平时喜欢靠窗、离门近，这里偏要它离窗远、离门远
AGAINST = ({'w': 3.0, 'd': 3.0, 'doors': [{'wall': 'S', 'offset': 0.1, 'width': 0.8}], 'windows': [{'wall': 'W', 'offset': 1.2, 'width': 1.2}]},
           ['desk', 'chest'], [{'kind': 'far', 'item': 'desk', 'target': 'window'}, {'kind': 'far', 'item': 'desk', 'target': 'door'},
                               {'kind': 'not_against_wall', 'item': 'chest', 'wall': 'S'}])


@pytest.mark.parametrize('room,types,wishes', SMALL + [AGAINST])
def test_solver_alone_reaches_the_best_count(room, types, wishes):
    """不给起点、不管走路，求解器自己也要做到穷举得出的最多条数。"""
    r = Room(room)
    items = C.expand([{'type': t} for t in types])
    cands = [places(r, it) for it in items]
    most = max(sum(wish_ok(r, [p.dict(), q.dict()], w) for w in wishes) for p in cands[0] for q in cands[1] if not clash(p, q))
    state, got, _ = Model(Tables(r, items, wishes, cands)).run(10)
    assert state == 'best' and sum(wish_ok(r, [p.dict() for p in got], w) for w in wishes) == most


def test_debug_questions_with_true_requirements(dev):
    for q in dev[:12]:
        m = q['must']
        got = arrange(q['room'], m['furniture'], m['wishes'])
        assert (got['status'] == 'ok') == m['fits'], q['id']
        if m['fits']:
            bad = hard(q['room'], got['items'])
            assert not any(bad[k] for k in RULES), (q['id'], bad)
            for w, ok in zip(m['wishes'], got['done']):
                assert ok == w.get('possible', True), (q['id'], w)


def test_impossible_is_proved_and_says_what_to_drop(dev):
    q = next(q for q in dev if q['id'] == 'd08')
    got = arrange(q['room'], q['must']['furniture'], [])
    assert got['status'] == 'impossible' and got['proof'] == 'proved'
    rest = [f for f in q['must']['furniture'] if C.FURNITURE[f['type']][0] != got['drop']]
    assert len(rest) == 3 and arrange(q['room'], rest, [])['status'] == 'ok'


def test_free_model_does_not_cry_wolf(dev):
    q = dev[0]
    assert not anywhere_infeasible(Room(q['room']), C.expand(q['must']['furniture']))


def test_walk_only_failure_is_not_called_proved():
    # 0.7 米宽的门能过人的宽度不够 0.75：家具放得进，人走不进去
    room = {'w': 2.0, 'd': 3.0, 'windows': [], 'doors': [{'wall': 'S', 'offset': 0.0, 'width': 0.9}]}
    got = arrange(room, [{'type': 'storage', 'w': 1.0}, {'type': 'storage', 'w': 1.05}, {'type': 'bed_single'}], [])
    assert got['status'] == 'impossible' or not any(hard(room, got['items'])[k] for k in RULES)


def test_kept_item_does_not_move(dev):
    """把书桌锁在离窗最远的角落：再怎么想靠窗也不许动它，床绕着它摆。"""
    q = dev[0]
    desk = {'type': 'desk', 'w': 1.05, 'd': 0.5, 'h': 0.75, 'x': 0.0, 'y': 1.95, 'back': 'W'}
    got = arrange(q['room'], q['must']['furniture'], q['must']['wishes'], keep={1: desk})
    now = got['items'][1]
    assert (now['x'], now['y'], now['back']) == (0.0, 1.95, 'W') and got['done'] == [True, False]


def test_fixed_rules_never_break_hard_rules(dev):
    for q in dev:
        got = arrange_greedy(q['room'], q['must']['furniture'], q['must']['wishes'])
        if got['status'] == 'ok':
            assert not any(hard(q['room'], got['items'])[k] for k in RULES), q['id']
