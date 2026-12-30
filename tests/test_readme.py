"""说明里的数必须和 results/ 一致；结果文件自己也要对得上。"""
import json
import os
import subprocess
import sys

from layout.exam import load, summarise

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_readme_is_built_from_results():
    r = subprocess.run([sys.executable, 'tools/build_readme.py', '--check'], cwd=HERE, env={**os.environ, 'PYTHONPATH': HERE, 'PYTHONIOENCODING': 'utf-8'})
    assert r.returncode == 0


def test_summaries_match_their_rows():
    n = 0
    for d in ('dev', 'exam'):
        p = os.path.join(HERE, 'results', d)
        if os.path.exists(p + '/rows.jsonl'):
            with open(p + '/summary.json', encoding='utf-8') as f:
                assert json.load(f)['methods'] == summarise(load(p + '/rows.jsonl'))
            n += 1
    assert n
