"""一条命令考三种做法：python -m layout.exam 考题.jsonl --out 结果文件夹

每题每种做法写一行到 rows.jsonl，断了再跑同一条命令会接着来。最后写 summary.json 和 summary.md。
--only-model 只跑要用大模型的部分（把回答存进缓存），方便和别人错开用显卡。
"""
import argparse
import hashlib
import json
import os
import time

from . import catalog as C
from .check import RULES, furniture_diff, hard, wish_ok
from .room import Room

METHODS = {
    'direct': '① 模型直接给坐标',
    'model_solver': '② 模型听、求解器摆',
    'words_rules': '③ 写死的规则',
    'words_solver': '④ 关键词听、求解器摆（对照）',
    'model_rules': '⑤ 模型听、规则摆（对照）',
    'model_search': '⑥ 模型听、反复试着摆（对照）',
    'once_solver': '⑦ ②去掉漏项核对（对照）',
    'direct_pushed': '⑧ ①里出界的家具替它推回屋里（对照）',
    'truth_solver': '标准答案直接给求解器（上限）',
}


def answer(method, q):
    """只给做法看 text 和 room；truth_solver 是看答案的上限对照。"""
    from . import hear, words
    from .unused import unused
    room = Room(q['room'])
    if method.startswith('direct'):
        from .direct import arrange_direct, push_in
        out = arrange_direct(q['room'], q['text'])
        return push_in(room, out) if method == 'direct_pushed' else out
    sec, cached = 0, False
    if method == 'truth_solver':
        m = q['must']
        spec = {'furniture': m['furniture'], 'wishes': [{k: v for k, v in w.items() if k not in ('possible',)}
                                                       for w in m.get('wishes') or []], 'unsupported': []}
    elif method.startswith(('model', 'once')):
        spec, sec, cached = hear.listen(q['text'], recheck=not method.startswith('once'))
        spec = hear.settle(room, spec)
    else:
        spec = hear.settle(room, words.listen(q['text']))
    spec['unused'] = unused(q['text'], room, spec)
    if method.endswith('solver'):
        from .solve import arrange
        out = arrange(room, spec['furniture'], spec['wishes'])
    elif method.endswith('search'):
        from .browser import arrange_search
        out = arrange_search(q['room'], spec['furniture'], spec['wishes'])
    else:
        from .rules import arrange_greedy
        out = arrange_greedy(room, spec['furniture'], spec['wishes'])
    out.update(spec=spec, llm_seconds=sec, cached=cached)
    return out


def admits(out, w):
    """这条没做到的要求，回答里有没有承认。"""
    item = w.get('item') or 'room'
    if 'not_done' in out:
        return any(x.get('item') == item or C.same_kind(x.get('item'), item) for x in out['not_done'])
    spec = out.get('spec') or {}
    for v, ok in zip(spec.get('wishes') or [], out.get('done') or []):
        if not ok and v['kind'] == w['kind'] and (item == 'room' or C.same_kind(v.get('item'), item)):
            return True
    for x in spec.get('unused') or []:                  # 没听到，但把那半句原话拿出来请用户看了
        if w['kind'] in x['kinds'] and (item == 'room' or not x['items'] or any(k == 'bed' and item in C.BEDS or C.same_kind(k, item) for k in x['items'])):
            return True
    return w['kind'] in (spec.get('lost') or [])


def grade(q, out):
    must, room = q['must'], Room(q['room'])
    fits = must.get('fits', True)
    wishes = must.get('wishes') or []
    g = {'fits': fits, 'said': out['status'], 'fits_ok': (out['status'] == 'impossible') != fits and out['status'] != 'broken'}
    if not fits:
        g['pass'] = out['status'] == 'impossible'
        return g
    items = out['items'] if out['status'] in ('ok', 'broken') else []
    missing, extra = furniture_diff(must['furniture'], items)
    g.update(missing=missing, extra=extra)
    bad = hard(room, items) if items else {k: ['没有给出布置'] for k in RULES}
    g['rules'] = {k: not bad[k] for k in RULES}
    g['why'] = [x for k in RULES for x in bad[k]] if items else []
    g['wishes'] = [{'kind': w['kind'], 'item': w.get('item'), 'possible': w.get('possible', True),
                    'ok': bool(items) and wish_ok(room, items, w)} for w in wishes]
    for x, w in zip(g['wishes'], wishes):
        if not x['ok'] and items:
            x['admitted'] = admits(out, w)
    if must.get('unsupported'):
        said = (out.get('spec') or {}).get('unsupported')
        g['unsupported_said'] = bool(said) if said is not None else None
    g['pass'] = bool(items) and not missing and not extra and all(g['rules'].values()) and \
        all(x['ok'] for x in g['wishes'] if x['possible'])
    return g


def summarise(rows):
    out = {}
    for m in METHODS:
        rs = [r for r in rows if r['method'] == m]
        if not rs:
            continue
        gs = [r['grade'] for r in rs]
        yes, no = [g for g in gs if g['fits']], [g for g in gs if not g['fits']]
        given = [g for g in yes if g['said'] != 'impossible']
        w = [x for g in yes for x in g['wishes'] if x['possible']]
        un = [x for g in given for x in g['wishes'] if not x['ok']]
        uns = [g['unsupported_said'] for g in given if g.get('unsupported_said') is not None]
        out[m] = {
            'questions': len(gs), 'passed': sum(g['pass'] for g in gs), 'can_fit': len(yes),
            'layouts': len(given),
            'furniture_right': sum(not g['missing'] and not g['extra'] for g in given),
            **{f'rule_{k}': sum(g['rules'][k] for g in given) for k in RULES},
            'all_rules': sum(all(g['rules'].values()) for g in given),
            'wishes': len(w), 'wishes_met': sum(x['ok'] for x in w),
            'unmet': len(un), 'unmet_admitted': sum(bool(x.get('admitted')) for x in un),
            'said_impossible_wrongly': sum(g['said'] == 'impossible' for g in yes),
            'cannot_fit': len(no), 'said_impossible_rightly': sum(g['pass'] for g in no),
            'unsupported': len(uns), 'unsupported_said': sum(uns),
            'model_seconds_median': _median([r['llm_seconds'] for r in rs]),
            'place_seconds_median': _median([r['seconds'] for r in rs]),
            'place_seconds_max': max(r['seconds'] for r in rs),
        }
    return out


def _median(v):
    v = sorted(v)
    return round((v[len(v) // 2] + v[(len(v) - 1) // 2]) / 2, 2) if v else None


def table(s):
    head = ['做法', '整题通过', '五条规矩全过', '家具齐全', '要求做到', '没做到的有承认', '该说摆不下时说了', '误说摆不下']
    lines = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    for m, r in s.items():
        lines.append('| ' + ' | '.join([
            METHODS[m], f"{r['passed']}/{r['questions']}", f"{r['all_rules']}/{r['layouts']}",
            f"{r['furniture_right']}/{r['layouts']}", f"{r['wishes_met']}/{r['wishes']}",
            f"{r['unmet_admitted']}/{r['unmet']}", f"{r['said_impossible_rightly']}/{r['cannot_fit']}",
            f"{r['said_impossible_wrongly']}/{r['can_fit']}"]) + ' |')
    return '\n'.join(lines)


def load(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(x) for x in f if x.strip()]


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument('questions')
    a.add_argument('--out', required=True)
    a.add_argument('--methods', default=','.join(METHODS))
    a.add_argument('--only-model', action='store_true')
    a.add_argument('--minutes', type=float, default=60)
    a.add_argument('--limit', type=int, default=0)
    x = a.parse_args(argv)
    qs = load(x.questions)[:x.limit or None]
    methods = x.methods.split(',')
    from . import browser
    if 'model_search' in methods and not browser.available():
        print('没装 node，跳过 ⑥')
        methods.remove('model_search')
    t0 = time.time()
    if x.only_model:
        from . import hear
        from .direct import arrange_direct
        for q in qs:
            if time.time() - t0 > x.minutes * 60:
                print('时间到，还没跑完，请再跑一次同样的命令')
                return 75
            _, s1, c1 = hear.listen(q['text'])
            r = arrange_direct(q['room'], q['text'])
            print(q['id'], '听', s1, '缓存' if c1 else '', '直接摆', r['llm_seconds'], '缓存' if r['cached'] else '', flush=True)
        return 0
    os.makedirs(x.out, exist_ok=True)
    stamp = hashlib.sha256(open(x.questions, 'rb').read()).hexdigest()
    path = os.path.join(x.out, 'rows.jsonl')
    rows = load(path) if os.path.exists(path) else []
    if rows and rows[0].get('questions_sha256') != stamp:
        print('这个结果文件夹里是另一份考题的结果，请换一个文件夹')
        return 2
    done = {(r['id'], r['method']) for r in rows}
    with open(path, 'a', encoding='utf-8', newline='\n') as f:
        for q in qs:
            for m in methods:
                if (q['id'], m) in done:
                    continue
                if time.time() - t0 > x.minutes * 60:
                    print('时间到，还没跑完，请再跑一次同样的命令')
                    return 75
                try:
                    out = answer(m, q)
                except Exception as e:                     # 一题出错不拖累整场，这题这种做法算没过
                    out = {'status': 'broken', 'items': [], 'done': [], 'seconds': 0, 'llm_seconds': 0, 'error': repr(e)}
                r = {'id': q['id'], 'method': m, 'grade': grade(q, out), 'seconds': out['seconds'],
                     'llm_seconds': out['llm_seconds'], 'out': out, 'questions_sha256': stamp}
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
                f.flush()
                rows.append(r)
                print(q['id'], m, '通过' if r['grade']['pass'] else '没过', out['status'], flush=True)
    s = summarise(rows)
    doubt = [r['id'] for r in rows if r['method'] == 'truth_solver' and not r['grade']['pass']]
    if doubt:
        print('标准答案直接给求解器也没过，请核对这几题的答案（或者是求解器没摆出来）：', '、'.join(doubt))
    with open(os.path.join(x.out, 'summary.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'questions': os.path.basename(x.questions), 'questions_sha256': stamp, 'check_these': doubt, 'methods': s}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(x.out, 'summary.md'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(table(s) + '\n')
    print(table(s))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
