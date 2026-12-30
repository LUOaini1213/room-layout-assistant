"""说明里的数必须和 results/ 一致；结果文件自己也要对得上。"""
import hashlib
import json
import os
import subprocess
import sys

from layout.exam import load, summarise

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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
