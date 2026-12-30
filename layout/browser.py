"""借 node 跑网页里的那套程序（docs/engine.js）。用来给「反复试摆」打分，也用来核对两边的检查结果一样。"""
import json
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def available():
    return shutil.which('node') is not None


def run(jobs):
    r = subprocess.run(['node', os.path.join(HERE, 'tests', 'engine_cli.js')], input=json.dumps(jobs).encode(),
                       capture_output=True, check=True)
    return json.loads(r.stdout)


def arrange_search(spec, furniture, wishes):
    got = run([{'do': 'arrange', 'room': spec, 'furniture': furniture, 'wishes': wishes,
                'opt': {'ms': 4000, 'tries': 400}}])[0] if furniture else None
    if not got:
        return {'status': 'impossible', 'items': [], 'done': [], 'proof': 'search', 'drop': None, 'seconds': 0}
    return {'status': 'ok', 'items': got['items'], 'done': got['done'], 'proof': None, 'drop': None,
            'seconds': round(got['ms'] / 1000, 2)}
