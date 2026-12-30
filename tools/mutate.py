"""故意改坏关键代码，看测试会不会变红。结果写 results/mutation.json。

在临时文件夹里改，不动仓里的文件。用法：python tools/mutate.py [从第几处开始 [到第几处之前]]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHANGES = [
    ('layout/room.py', 'return a[0] < b[2] and', 'return a[0] < b[2] - 1 and', '压 5 厘米不算重叠'),
    ('layout/check.py', "bad['window'].append", "[].append", '不再检查挡窗'),
    ('layout/check.py', "if hit(a, room.door_zone(o)):", "if hit(a, room.strip(o, 1)):", '门前只看 5 厘米'),
    ('layout/check.py', "elif not any(all(w.dist(z) is not None for z in o) for o in options):", "elif False:", '不再检查走不走得到'),
    ('layout/check.py', "for k, o in enumerate(room.doors[1:], 2):", "for k, o in enumerate(room.doors[2:], 2):", '不管第二扇门'),
    ('layout/check.py', "return q['type'] != 'tv_stand' or OPP[q['back']] == OPP[side]", "return True", '电视背对沙发也算对着'),
    ('layout/check.py', "return 0 <= side_gap <= close and", "return 0 <= side_gap <= 5 * close and", '床头柜隔半米也算贴着床'),
    ('layout/check.py', "return any(results) if w.get('which') == 'any' else all(results)", "return any(results)", '有一件做到就算全做到'),
    ('layout/room.py', "not (self.notch and hit(r, self.notch))", "True", '家具可以摆进凹角'),
    ('layout/room.py', "left = {'S': 'W', 'N': 'E', 'W': 'N', 'E': 'S'}[door]", "left = {'S': 'E', 'N': 'W', 'W': 'S', 'E': 'N'}[door]", '左右手弄反'),
    ('layout/catalog.py', "return int(math.ceil(metres / CELL - 1e-6))", "return int(math.floor(metres / CELL + 1e-6)) - 1", '家具算小 5 厘米'),
    ('layout/solve.py', "for z in self.zone[i]:", "for z in []:", '求解器不管使用空间'),
    ('layout/solve.py', "if got and not hard(room, [p.dict() for p in got], walk)['walk'] and (not start or met(got) >= start[0]):\n        return state, got", "if got:\n        return state, got", '求解器不管走路'),
    ('layout/solve.py', "self.obj.append(WISH * self._wish(n, w))", "self.obj.append(-WISH * self._wish(n, w))", '求解器躲着要求走'),
    ('layout/solve.py', "or (p.r == rect(keep[i]) and", "or (p.back in 'NSEW' and", '锁住的家具也会动'),
    ('layout/solve.py', "return s.Solve(m) == cp_model.INFEASIBLE", "return True", '一律说「证明摆不下」'),
    ('layout/hear.py', "        if any(abs(v * k - x) < 0.011 for k in (1, .01, .001)):", "        if True:", '模型编的尺寸照收'),
    ('layout/hear.py', "if kind != 'bed' and text[a:b] not in VAGUE and kind not in have", "if False", '不核对模型漏了家具'),
    ('layout/hear.py', "spec['furniture'].append({'type': kind, 'count': 1})", "pass", '模型一直漏的家具不补'),
    ('layout/words.py', "extra = 0 if not tail else", "extra = 0 if tail else", '1米8 听成 1 米'),
    ('layout/words.py', "COUNT = r'(?<![\\d.点米宽长深乘xX×*零一二两三四五六七八九十])", "COUNT = r'", '房间的尺寸听成家具件数'),
    ('layout/explain.py', "state, got = _try(room, items, kept, walk,", "state, got = _try(room, items, wishes, walk,", '理由怪到不相干的要求头上'),
    ('layout/exam.py', "missing, extra = furniture_diff(must['furniture'], items)", "missing, extra = [], []", '打分不看家具对不对'),
    ('layout/exam.py', "g['pass'] = out['status'] == 'impossible'", "g['pass'] = True", '摆不下的题一律给过'),
    ('layout/explain.py', "lost = [w for w in kept if not wish_ok(room, out, w)]", "lost = list(kept)", '理由不核对就说'),
    ('layout/export.py', "mm = C.CELL * 1000", "mm = C.CELL * 100", '图纸比例差十倍'),
    ('docs/engine.js', "hit(a, bodies[j])", "false", '网页不查重叠'),
    ('docs/engine.js', "if (back === 'N') s[3] -= cut;", "if (back === 'N') s[1] += cut;", '网页把床尾当床头'),
    ('docs/listen.js', "if (/墙角|角落|拐角/.test(c)) add('in_corner');", "", '网页听不懂墙角'),
    ('layout/unused.py', "neg = _has('neg', plain", "neg = False and _has('neg', plain", '「不要靠窗」当成「靠窗」去对账'),
    ('layout/unused.py', "side not in (w.get('wall') or '')", "False", '听错了哪面墙也不提醒'),
    ('layout/unused.py', "elif _size_left(", "elif False and _size_left(", '没用上的尺寸不提醒'),
    ('layout/hear.py', " + [f\"「{x['text']}」{HINT[x['why']]}\" for x in unused(text, None, spec)]", "", '没用上的尺寸不拿去再问模型'),
    ('layout/hear.py', "if t == 'bed_single' and g.get('w', 0) >= 1.3:", "if False:", '1.5 米宽的床照样叫单人床'),
    ('layout/explain.py', "lines.insert(1, unused_text(spec['unused']))", "pass", '没用上的原话不告诉用户'),
    ('layout/check.py', "if options and 0 < max(options)[0] < 0.5:", "if False:", '柜子前站不进人也不说'),
    ('layout/exam.py', "if w['kind'] in x['kinds'] and", "if", '随便一句提醒都算说出来了'),
    ('layout/words.py', "if t and not size:\n            size = size_of", "if False:\n            size = size_of", '说在家具后面的宽度听不到'),
    ('layout/hear.py', "            if twin: ", "            if False: ", '一张小沙发摆成两张'),
    ('docs/listen.js', "Math.abs(v - x) < 0.051", "Math.abs(v - x) < 0.51", '网页里差半米也算用上了'),
    ('docs/engine.js', "top[0] < 0.5) out.push", "top[0] < 0.3) out.push", '网页对站不进人的地方不敏感'),
]


def main():
    for name, old, _, _ in CHANGES:                    # 先确认每一处都还找得到
        assert old in open(os.path.join(HERE, name), encoding='utf-8').read(), (name, old)
    path = os.path.join(HERE, 'results', 'mutation.json')
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    out = json.load(open(path, encoding='utf-8')) if start and os.path.exists(path) else []
    stop = int(sys.argv[2]) if len(sys.argv) > 2 else len(CHANGES)
    rest, out = out[stop:], out[:start]                # 只补跑中间几处时，后面的结果留着
    for i, (name, old, new, note) in enumerate(CHANGES[start:stop], start):
        tmp = tempfile.mkdtemp(prefix='rla_mut_')
        try:
            work = os.path.join(tmp, 'r')
            shutil.copytree(HERE, work, ignore=shutil.ignore_patterns('.git', 'tmp', '__pycache__', '.pytest_cache', 'llm_cache', 'img'))
            file = os.path.join(work, name)
            text = open(file, encoding='utf-8').read()
            assert old in text, (name, old)
            with open(file, 'w', encoding='utf-8', newline='\n') as f:
                f.write(text.replace(old, new, 1))
            r = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-x', '-p', 'no:cacheprovider', '--deselect',
                                'tests/test_readme.py'], cwd=work, capture_output=True, text=True, encoding='utf-8', errors='replace')
            failed = [x for x in r.stdout.splitlines() if x.startswith(('FAILED', 'ERROR'))]
            out.append({'file': os.path.relpath(file, work).replace('\\', '/'), 'change': note, 'caught': r.returncode == 1 and bool(failed),
                        'by': failed[0].split(' - ')[0].split('::')[-1] if failed else None})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(out + rest, f, ensure_ascii=False, indent=1)
        print(i, out[-1]['change'], '被抓住' if out[-1]['caught'] else '漏了', out[-1]['by'], flush=True)
    print(sum(x['caught'] for x in out + rest), '/', len(CHANGES))


if __name__ == '__main__':
    main()
