"""随机造一批房间和要求，看求解器稳不稳，再和「反复试着摆」比谁做到的要求多。结果写 results/stress.json。

房间、家具、要求都是合成的，固定随机种子；这里不涉及听话，只比摆放。
"""
import json
import os
import random
import sys

from layout import catalog as C
from layout.browser import run
from layout.check import RULES, hard, wish_ok
from layout.room import Room
from layout.solve import arrange

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make(rnd):
    w, d = rnd.choice([2.6, 3.0, 3.4, 3.8, 4.4, 5.0]), rnd.choice([2.6, 3.0, 3.3, 3.6, 4.2])
    room = {'w': w, 'd': d, 'doors': [{'wall': rnd.choice('NSEW'), 'offset': rnd.choice([0.1, 0.4, 1.2]), 'width': 0.85, 'swing': rnd.choice(['in', 'in', 'out'])}],
            'windows': [{'wall': rnd.choice('NSEW'), 'offset': 0.6, 'width': rnd.choice([1.0, 1.5])}]}
    if room['windows'][0]['wall'] == room['doors'][0]['wall']:
        room['windows'] = []
    if rnd.random() < .25:
        room['notch'] = {'corner': rnd.choice(['NE', 'NW', 'SE', 'SW']), 'w': rnd.choice([0.4, 0.9]), 'd': rnd.choice([0.5, 0.8])}
        o = room['doors'][0]
        if o['wall'] in room['notch']['corner'] or any(x['wall'] in room['notch']['corner'] for x in room['windows']):
            room.pop('notch')
    share, target, furn = 0, rnd.uniform(.2, .55), []
    pool = [k for k in C.FURNITURE if k != 'other']
    while len(furn) < 7:
        k = rnd.choice(pool)
        a = C.FURNITURE[k][1] * C.FURNITURE[k][2] / (w * d)
        if share + a > target:
            break
        if k not in [f['type'] for f in furn] and not (k in C.BEDS and any(f['type'] in C.BEDS for f in furn)):
            furn.append({'type': k})
            share += a
    furn = furn or [{'type': 'desk'}]
    wishes = []
    for _ in range(rnd.randint(0, 4)):
        k = rnd.choice([x for x in C.KINDS if x not in ('beside_head',)])
        it = rnd.choice(furn)['type']
        w = {'kind': k, 'item': it}
        if k in ('near', 'far', 'facing'):
            w['target'] = rnd.choice(['door'] + (['window'] if room['windows'] else []) + [f['type'] for f in furn if f['type'] != it])
        if k in ('against_wall', 'not_against_wall'):
            w['wall'] = rnd.choice('NSEW')
        if k == 'sides_free':
            if it not in C.BEDS:
                continue
            w['n'] = rnd.choice([1, 2])
        if k == 'open_area':
            w = {'kind': k, 'w': 1.2, 'd': 1.5}
        if k == 'aisle':
            w = {'kind': k, 'min': 0.9}
        wishes.append(w)
    return room, furn, wishes, round(share, 2)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    rnd, rows = random.Random(20261230), []
    for i in range(n):
        room, furn, wishes, share = make(rnd)
        s = arrange(room, furn, wishes)
        t = run([{'do': 'arrange', 'room': room, 'furniture': furn, 'wishes': wishes, 'opt': {'ms': 4000, 'tries': 400}}])[0]
        if s['status'] == 'ok':
            bad = hard(room, s['items'])
            assert not any(bad[k] for k in RULES), (i, bad)
            assert s['done'] == [wish_ok(Room(room), s['items'], w) for w in wishes]
        rows.append({'share': share, 'wishes': len(wishes), 'solver': sum(s['done']) if s['status'] == 'ok' else None, 'proof': s['proof'],
                     'search': sum(t['done']) if t else None, 'seconds': s['seconds'], 'case': [room, furn, wishes]})
        r = rows[-1]
        if (r['solver'] is None) != (r['search'] is None) or r['solver'] != r['search'] or r['seconds'] > 12:
            print(i, share, '求解器', r['solver'], r['proof'], '反复试', r['search'], '/', len(wishes), r['seconds'], '秒', flush=True)
    both = [r for r in rows if r['solver'] is not None and r['search'] is not None]
    out = {'cases': n, 'both_fit': len(both), 'solver_more': sum(r['solver'] > r['search'] for r in both), 'search_more': sum(r['search'] > r['solver'] for r in both),
           'only_solver_fits': sum(r['solver'] is not None and r['search'] is None for r in rows),
           'only_search_fits': sum(r['solver'] is None and r['search'] is not None for r in rows),
           'neither': sum(r['solver'] is None and r['search'] is None for r in rows),
           'proved': sum(r['proof'] == 'proved' for r in rows), 'seconds_max': max(r['seconds'] for r in rows),
           'seconds_median': sorted(r['seconds'] for r in rows)[n // 2]}
    with open(os.path.join(HERE, 'results', 'stress.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({**out, 'rows': rows}, f, ensure_ascii=False)
    print(out)


if __name__ == '__main__':
    main()
