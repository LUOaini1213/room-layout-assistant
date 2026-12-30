"""「没用上的原话」提醒得准不准。都是看过考题之后做的，不算成绩。写 results/after_exam/notice.json。

一、全听对的时候会不会乱提醒：拿标准答案当听到的内容，看还会不会冒出提醒。
二、听漏了提醒得出来吗：从标准答案里每次拿掉一样（一条要求、一个尺寸、一件的件数、一种家具），看有没有多出提醒。
三、正式考试里没过的那几道：拿当时听到的内容去对账，看提醒说中了几道。
四、另一个模型写的新句子：由 AI 助手逐句对照原话核对（data/new-notes.json），数提醒说中和说错的次数。
用法：python tools/notice_check.py
"""
import json
import os

from layout.exam import load
from layout.room import Room
from layout.unused import unused


def spec_of(must):
    return {'furniture': must['furniture'], 'wishes': must.get('wishes') or [], 'unsupported': must.get('unsupported') or []}


def drops(spec):
    """每次拿掉一样：(拿掉的是哪类, 剩下的)。"""
    fs, ws = spec['furniture'], spec['wishes']
    for i in range(len(ws)):
        yield 'wish', {**spec, 'wishes': ws[:i] + ws[i + 1:]}
    for i, f in enumerate(fs):
        rest = fs[:i] + fs[i + 1:]
        if f.get('w') or f.get('d'):
            yield 'size', {**spec, 'furniture': rest + [{k: v for k, v in f.items() if k not in ('w', 'd')}]}
        if (f.get('count') or 1) > 1:
            yield 'count', {**spec, 'furniture': rest + [{**f, 'count': 1}]}
        yield 'furniture', {**spec, 'furniture': rest, 'wishes': [w for w in ws if f['type'] not in (w.get('item'), w.get('target'))]}


def say(q, spec):
    return {x['text'] for x in unused(q['text'], Room(q['room']), spec)}


def main():
    qs = {f"{name}/{q['id']}": q for name in ('dev', 'exam') for q in load(f'data/{name}.jsonl')}
    false, caught, missed = [], {}, []
    for i, q in qs.items():
        spec = spec_of(q['must'])
        base = say(q, spec)
        if base:
            false.append({'id': i, 'said': sorted(base)})
        for kind, less in drops(spec):
            hit = bool(say(q, less) - base)
            n = caught.setdefault(kind, [0, 0])
            n[0] += hit
            n[1] += 1
            if not hit:
                missed.append({'id': i, 'dropped': kind, 'text': q['text'][:60]})
    rows = [r for r in load('results/exam/rows.jsonl') if r['method'] == 'model_solver' and not r['grade']['pass']]
    failed = {r['id']: sorted(say(qs['exam/' + r['id']], r['out']['spec'])) for r in rows}
    out = {'sentences': len(qs), 'false_alarm_sentences': len(false), 'false_alarms': false, 'dropped': caught, 'dropped_not_noticed': missed,
           'exam_failures_flagged': failed}
    if os.path.exists('data/new-notes.json'):
        with open('data/new-notes.json', encoding='utf-8') as f:
            notes = json.load(f)['sentences']
        out['new'] = {'sentences': len(notes), **{k: sum(len(v[k]) for v in notes.values()) for k in ('misheard_flagged', 'misheard_silent', 'false_alarm')},
                      'sentences_heard_right': sum(not v['misheard_flagged'] and not v['misheard_silent'] for v in notes.values()),
                      'sentences_with_false_alarm': sum(bool(v['false_alarm']) for v in notes.values())}
    os.makedirs('results/after_exam', exist_ok=True)
    with open('results/after_exam/notice.json', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != 'dropped_not_noticed'}, ensure_ascii=False, indent=1))
    for x in missed:
        print('没提醒', x)


if __name__ == '__main__':
    main()
