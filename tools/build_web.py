"""把录好的结果做成网页例子，写 docs/examples.js：python tools/build_web.py（调试题 6 个，正式考题里没考好的 1 个，外加考试成绩）。"""
import json
from layout.check import RULE_CN, RULES
from layout.exam import load
from layout.explain import explain, wish_text
from layout.room import Room
from layout.unused import unused

PICK = [('d01', '小卧室'), ('d02', '主卧'), ('d05', '儿童房'), ('d10', '缺一个角'), ('d17', '客餐厅'), ('d08', '东西太多')]
FROM_EXAM = [('b45', '听漏了尺寸')]
THREE = ('direct', 'model_solver', 'words_rules')


def short(g):
    if g['pass']:
        return '说了摆不下，说对了' if not g['fits'] else '全部通过'
    if not g['fits']:
        return '没说摆不下，答错了'
    if g['said'] == 'impossible':
        return '误说摆不下'
    broken = [RULE_CN[k] for k in RULES if not g['rules'][k]]
    if broken:
        return '没守住：' + '、'.join(broken[:3])
    if g['missing'] == g['extra'] != []:
        return '家具尺寸不对'
    if g['missing'] or g['extra']:
        return '家具不对'
    return f"{sum(not w['ok'] for w in g['wishes'])} 条要求没做到"


def misheard(q, out):
    """对照标准答案：说了尺寸却没听到的家具。"""
    said = [f for f in q['must']['furniture'] if f.get('w')]
    return [f"对照原话：{p['name']}要 {f['w']:g} 米宽，没听到，按 {p['w']:g} 米摆的，所以这题没过。"
            for f in said for p in out['items'] if p['type'] == f['type'] and p['w'] != f['w']]


def left(q, r):
    """录好的摆法不动；「哪半句没用上」是考完之后加的，拿当时听到的东西现算。"""
    spec = r['out'].get('spec')
    return unused(q['text'], Room(q['room']), spec) if spec else []


def speech(q, r):
    g, out = r['grade'], r['out']
    if out.get('spec'):
        spec = {**out['spec'], 'unused': left(q, r)}
        heard = '；'.join(wish_text(w) for w in spec['wishes'])
        return [f"它听到的要求有 {len(spec['wishes'])} 条：{heard}。" if heard else '它没听到摆放要求。'] + \
            explain(Room(q['room']), spec, out, why=r['method'] == 'model_solver') + misheard(q, out)
    if out['status'] != 'ok':
        return ['模型说摆不下。']
    lines = ['模型自己说都摆好了。' if not out['not_done'] else
             '模型说有做不到的：' + '；'.join(x['why'].rstrip('。') for x in out['not_done'][:3]) + '。']
    if not g['fits']:
        return lines + ['其实这些家具放不下，它没有看出来。']
    if g['why']:
        lines.append('程序检查出来：' + '；'.join(dict.fromkeys(g['why'][:5])) + '。')
    less, more = [x for x in g['missing'] if x not in g['extra']], [x for x in g['extra'] if x not in g['missing']]
    if less or more:                              # 只是尺寸不对的，由下面的「对照原话」说
        lines.append('家具清单不对：' + '，'.join([f'少了{x}' for x in less] + [f'多了{x}' for x in more]) + '。')
    lost = [w for w, x in zip(q['must']['wishes'], g['wishes']) if not x['ok']]
    if lost:
        lines.append('没做到：' + '；'.join(wish_text(w) for w in lost) + '。')
    return lines + misheard(q, out)


def main():
    qs = {q['id']: q for f in ('dev', 'exam') for q in load(f'data/{f}.jsonl')}
    rows = {(r['id'], r['method']): r for f in ('dev', 'exam') for r in load(f'results/{f}/rows.jsonl')}
    with open('results/exam/summary.json', encoding='utf-8') as f:
        score = json.load(f)['methods']
    out = []
    for i, name in PICK + FROM_EXAM:
        q = qs[i]
        out.append({'id': i, 'name': name, 'text': q['text'], 'room': q['room'], 'furniture': q['must']['furniture'],
                    'wishes': [{k: v for k, v in w.items() if k != 'possible'} for w in q['must']['wishes']],
                    'methods': {m: {'items': rows[i, m]['out']['items'], 'pass': rows[i, m]['grade']['pass'],
                                    'short': short(rows[i, m]['grade']), 'unused': [{'text': x['text']} for x in left(q, rows[i, m])], 'say': speech(q, rows[i, m])} for m in THREE}})
    with open('docs/examples.js', 'w', encoding='utf-8', newline='\n') as f:
        f.write('var EXAMPLES = ' + json.dumps(out, ensure_ascii=False, indent=1) + ';\n')
        f.write('var SCORE = ' + json.dumps({'n': score['direct']['questions'], **{m: score[m]['passed'] for m in THREE}}) + ';\n')
    for e in out:
        print(e['name'], {m: v['short'] for m, v in e['methods'].items()})


if __name__ == '__main__':
    main()
