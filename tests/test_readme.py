"""说明里的数必须和 results/ 一致；结果文件自己也要对得上。"""
import hashlib
import json
import os
import subprocess
import sys

from layout.exam import load, summarise

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAM_ROWS = '942bdfd2109a2101b62c9d49249e64db73b4c6f653aea9a134a19732ff8a9d82'      # 正式考试的原始结果，考完就不许再动


def test_readme_is_built_from_results():
    r = subprocess.run([sys.executable, 'tools/build_readme.py', '--check'], cwd=HERE, env={**os.environ, 'PYTHONPATH': HERE, 'PYTHONIOENCODING': 'utf-8'})
    assert r.returncode == 0


def read(name):
    with open(os.path.join(HERE, name), encoding='utf-8') as f:
        return json.load(f)


def test_exam_rows_belong_to_the_exam_in_the_repo():
    rows, s = load(os.path.join(HERE, 'results/exam/rows.jsonl')), read('results/exam/summary.json')
    with open(os.path.join(HERE, 'data/exam.jsonl'), 'rb') as f:
        stamp = hashlib.sha256(f.read()).hexdigest()
    assert {r['questions_sha256'] for r in rows} == {stamp} == {s['questions_sha256']}
    assert len({(r['id'], r['method']) for r in rows}) == len(rows) == 60 * len(s['methods'])


def test_failure_notes_cover_exactly_the_failed_questions():
    failed = {r['id'] for r in load(os.path.join(HERE, 'results/exam/rows.jsonl')) if r['method'] == 'model_solver' and not r['grade']['pass']}
    assert set(read('results/exam/misses.json')['misses']) == failed


def test_page_shows_the_exam_score():
    with open(os.path.join(HERE, 'docs/examples.js'), encoding='utf-8') as f:
        shown = json.loads(f.read().split('var SCORE = ')[1].strip().rstrip(';'))
    m = read('results/exam/summary.json')['methods']
    assert shown == {'n': m['direct']['questions'], **{k: m[k]['passed'] for k in ('direct', 'model_solver', 'words_rules')}}


def test_second_checker_agrees_with_the_judge_and_still_can_disagree():
    sys.path.insert(0, os.path.join(HERE, 'tools'))
    import recheck
    qs = {q['id']: q for q in load(os.path.join(HERE, 'data/exam.jsonl'))}
    rows = [r for r in load(os.path.join(HERE, 'results/exam/rows.jsonl')) if r['out']['items'] and r['grade']['fits']]
    moved = 0
    for r in rows:
        mine = recheck.judge(qs[r['id']], r['out'])
        assert (mine['pass'], mine['rules']) == (r['grade']['pass'], r['grade']['rules']), (r['id'], r['method'])
        if r['grade']['pass'] and len(r['out']['items']) > 1:      # 把两件叠在一起，它必须看得出来
            a, b = r['out']['items'][:2]
            bad = {**r['out'], 'items': [a, {**b, 'x': a['x'], 'y': a['y']}] + r['out']['items'][2:]}
            assert not recheck.judge(qs[r['id']], bad)['rules']['overlap']
            moved += 1
    assert moved > 100
    assert read('results/exam/recheck.json')['differences'] == []


def test_summaries_match_their_rows():
    n = 0
    for d in ('dev', 'exam'):
        p = os.path.join(HERE, 'results', d)
        if os.path.exists(p + '/rows.jsonl'):
            with open(p + '/summary.json', encoding='utf-8') as f:
                assert json.load(f)['methods'] == summarise(load(p + '/rows.jsonl'))
            n += 1
    assert n


def test_the_later_rerun_is_kept_apart_from_the_score():
    """看过题之后再跑的结果另放一处：题是同一套，成绩那份一个字没动，说明里写明不能当成绩。"""
    rows, s = load(os.path.join(HERE, 'results/after_exam/rows.jsonl')), read('results/after_exam/summary.json')
    assert s['questions_sha256'] == read('results/exam/summary.json')['questions_sha256'] and s['methods'] == summarise(rows)
    with open(os.path.join(HERE, 'results/exam/rows.jsonl'), 'rb') as f:
        assert hashlib.sha256(f.read()).hexdigest() == EXAM_ROWS
    with open(os.path.join(HERE, 'README.md'), encoding='utf-8') as f:
        text = f.read()
    first, later = text.split('## 考完之后改了什么（不是成绩）')
    assert f"又跑了一次：大模型听、求解器摆过 {s['methods']['model_solver']['passed']} 道" in later and '不能当成绩' in later and '又跑了一次' not in first


def test_new_sentence_notes_cover_every_sentence():
    notes, n = read('data/new-notes.json')['sentences'], read('results/after_exam/notice.json')['new']
    look = {x['id']: x['reminders'] for x in read('results/after_exam/new_first_look.json')['sentences']}
    assert set(notes) == set(look) == {q['id'] for q in load(os.path.join(HERE, 'data/new.jsonl'))} and n['sentences'] == len(notes)
    for k in ('misheard_flagged', 'misheard_silent', 'false_alarm'):
        assert n[k] == sum(len(v[k]) for v in notes.values())
    for i, v in notes.items():                          # 说「提醒了」「乱提醒」的，当时真的得有那句提醒；没记的不许漏
        assert bool(look[i]) == bool(v['misheard_flagged'] or v['false_alarm']) and len(look[i]) == len(v['misheard_flagged'] + v['false_alarm']) + ('note' in v), i
