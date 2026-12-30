"""考完之后做的检查：「大模型直接给坐标」是不是只输在坐标的写法上？

不再问模型，把它给的同一批坐标换几种读法重新打分：当成家具中心、当成贴墙那条边、背面直接贴到它说的那面墙、
推回屋里……用法：python tools/direct_readings.py，结果写 results/exam/direct_readings.json。
"""
import copy
import json

from layout.exam import grade, load
from layout.room import OPP


def turned(p):
    return (p['w'], p['d']) if p['back'] in 'NS' else (p['d'], p['w'])


def inside(p, w, d, W, D):
    return min(max(p['x'], 0), max(0, W - w)), min(max(p['y'], 0), max(0, D - d))


def snapped(p, w, d, W, D):
    x, y = inside(p, w, d, W, D)
    return {'N': (x, D - d), 'S': (x, 0), 'E': (W - w, y), 'W': (0, y)}[p['back']]


READ = {
    '照提示里说的读（西南角）': lambda p, w, d, W, D: (p['x'], p['y']),
    '当成家具的中心': lambda p, w, d, W, D: (p['x'] - w / 2, p['y'] - d / 2),
    '当成西北角': lambda p, w, d, W, D: (p['x'], p['y'] - d),
    '当成背面那条边的一端': lambda p, w, d, W, D: (p['x'] - w * (p['back'] == 'E'), p['y'] - d * (p['back'] == 'N')),
    '当成背面那条边的中点': lambda p, w, d, W, D: {'N': (p['x'] - w / 2, p['y'] - d), 'S': (p['x'] - w / 2, p['y']),
                                       'E': (p['x'] - w, p['y'] - d / 2), 'W': (p['x'], p['y'] - d / 2)}[p['back']],
    '出界的推回屋里': inside,
    '背面贴到它说的那面墙，再推回屋里': snapped,
}


def main():
    qs = {q['id']: q for q in load('data/exam.jsonl')}
    rows = [r for r in load('results/exam/rows.jsonl') if r['method'] == 'direct']
    res = []
    for name, read in READ.items():
        for flip in (False, True):
            ok = []
            for r in rows:
                q, out = qs[r['id']], copy.deepcopy(r['out'])
                for p in out['items']:
                    if flip:
                        p['back'] = OPP[p['back']]
                    p['x'], p['y'] = (round(v, 3) for v in read(p, *turned(p), q['room']['w'], q['room']['d']))
                if grade(q, out)['pass']:
                    ok.append(r['id'])
            res.append({'reading': name + ('，朝向也反过来' if flip else ''), 'passed': len(ok), 'ids': ok})
    with open('results/exam/direct_readings.json', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    for x in res:
        print(x['passed'], x['reading'])


if __name__ == '__main__':
    main()
