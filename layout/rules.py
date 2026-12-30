"""写死的规则摆放：从大到小一件一件放，每次挑当下最好的位置，放下就不再动。"""
import time

from . import catalog as C
from .check import RULES, hard, hit, steps, wish_ok
from .places import comfort, pair_comfort, places
from .room import Room

ORDER = C.BEDS + ('sofa_3', 'sofa_2') + C.TABLES + ('wardrobe', 'piano', 'tv_stand', 'storage', 'desk', 'fridge',
                                                   'armchair', 'dresser', 'chest', 'bookshelf', 'other',
                                                   'shoe_cabinet', 'coffee_table', 'side_table', 'nightstand', 'plant')


def clash(p, q):
    return hit(p.r, q.r) or any(hit(z, q.r) for z in p.zones) or any(hit(z, p.r) for z in q.zones)


def one_pass(room, items, wishes, cands):
    """按顺序放一遍。返回 (放好的位置, None)；放不下返回 (None, 卡在第几件)。"""
    order = sorted(range(len(items)), key=lambda i: (ORDER.index(items[i]['type']), i))
    placed = {}
    pairs = pair_comfort(items)

    def score(i, p):
        now = [placed[j].dict() for j in placed] + [p.dict()]
        types = {q['type'] for q in now}
        s = comfort(room, p, items)
        for w in wishes:
            t = w.get('target')
            if w['kind'] in ('aisle', 'open_area') or not any(C.same_kind(w.get('item'), x) for x in types):
                continue
            if t in C.FURNITURE and not any(C.same_kind(t, x) for x in types):
                continue
            s += 1000 * wish_ok(room, now, w)
        for a, others, v, test in pairs:
            if a == i:
                s += v * any(j in placed and test(p, placed[j]) for j in others)
            elif i in others and a in placed:
                s += v * test(placed[a], p)
        return s

    for i in order:
        free = [p for p in cands[i] if not any(clash(p, q) for q in placed.values())]
        ranked = sorted(free, key=lambda p: -score(i, p))
        for p in ranked[:60]:
            trial = [placed[j].dict() for j in placed] + [p.dict()]
            if not any(hard(room, trial)[k] for k in RULES):
                placed[i] = p
                break
        else:
            return None, i
    return [placed[i] for i in range(len(items))], None


def arrange_greedy(spec, furniture, wishes):
    t0 = time.time()
    room = spec if isinstance(spec, Room) else Room(spec)
    items = C.expand(furniture)
    got, stuck = one_pass(room, items, wishes, [places(room, it) for it in items])
    if not got:
        return {'status': 'impossible', 'items': [], 'done': [], 'proof': 'greedy', 'drop': items[stuck]['label'],
                'seconds': round(time.time() - t0, 2)}
    out = [p.dict() for p in got]
    return {'status': 'ok', 'items': out, 'done': [wish_ok(room, out, w) for w in wishes], 'proof': None,
            'drop': None, 'steps': steps(room, out), 'seconds': round(time.time() - t0, 2)}
