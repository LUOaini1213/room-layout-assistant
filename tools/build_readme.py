"""把 results/ 里的数写进 README.md。--check 只核对，不写。"""
import json
import os
import sys

from layout.exam import METHODS

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = ('direct', 'model_solver', 'words_rules')
PLAIN = {'direct': '大模型直接给坐标', 'model_solver': '大模型听，求解器摆', 'words_rules': '写死的规则',
         'words_solver': '关键词听，求解器摆', 'model_rules': '大模型听，写死的规则摆', 'model_search': '大模型听，反复试着摆（网页那套）',
         'once_solver': '大模型听（不核对漏项），求解器摆', 'direct_pushed': '大模型直接给坐标，出界的替它推回屋里', 'truth_solver': '标准答案直接给求解器'}


def read(name):
    p = os.path.join(HERE, 'results', name)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None


def table(s, keys):
    out = ['| 做法 | 整题通过 | 五条规矩全守住 | 要求做到 | 摆不下时说对 | 摆得下却说摆不下 |', '|---|---|---|---|---|---|']
    for k in keys:
        if k in s:
            r = s[k]
            out.append(f"| {PLAIN[k]} | {r['passed']} / {r['questions']} | {r['all_rules']} / {r['layouts']} | {r['wishes_met']} / {r['wishes']} | "
                       f"{r['said_impossible_rightly']} / {r['cannot_fit']} | {r['said_impossible_wrongly']} / {r['can_fit']} |")
    return '\n'.join(out)


def build():
    exam, dev, mut = read('exam/summary.json'), read('dev/summary.json'), read('mutation.json')
    d = dev['methods']
    x = exam['methods'] if exam else d
    a, b, c = (x[k] for k in MAIN)
    n = a['questions']
    if exam:
        head = (f"在 {n} 道由别人出、开发时没看过的题上，整题通过：大模型直接给坐标 {a['passed']} 道，大模型听、求解器摆 {b['passed']} 道，写死的规则 {c['passed']} 道。")
        body = f'{n} 道考题由另一个没看过程序的 AI 助手出，程序定稿之后只考一次：\n\n' + table(x, MAIN)
        eng = f"On {n} questions written by someone who had not seen the code, full passes were {a['passed']} (model gives coordinates), {b['passed']} (model listens, solver places) and {c['passed']} (fixed rules)."
    else:
        head = (f"正式考试还没考。在自己写的 {n} 句调试题上，大模型直接给坐标通过 {a['passed']} 句，大模型听、求解器摆通过 {b['passed']} 句；这些句子参与了调试，不能当成绩。")
        body = (f'正式考题由别人出，程序定稿之后才考，现在还没有成绩。下面是自己写的 {n} 句调试题，提示词、关键词表和规则都对着这些句子改过，'
                '所以分数偏高，**不能当成绩看**：\n\n' + table(x, MAIN))
        eng = f"The held-out exam has not been taken yet. On {n} self-written debugging sentences, full passes were {a['passed']}, {b['passed']} and {c['passed']} for model-gives-coordinates, model-plus-solver and fixed rules; these were used for tuning and are not a score."
    rest = [k for k in METHODS if k not in MAIN and k in x]
    body += '\n\n差距来自「听」还是来自「摆」，看这几个对照：\n\n' + table(x, rest)
    if 'model_search' in x and 'words_solver' in x:
        body += (f"\n\n同样让大模型听，求解器摆通过 {b['passed']} 道，反复试着摆 {x['model_search']['passed']} 道，写死的规则 {x['model_rules']['passed']} 道；"
                 f"同样让求解器摆，换成关键词听通过 {x['words_solver']['passed']} 道。")
    st = read('stress.json')
    body += (f"\n\n句子题里的房间都不太挤，看不出求解器和反复试的差别，所以另外随机造了 {st['cases']} 间房（合成的，固定随机种子，只比摆放）："
             f"两边都摆下的 {st['both_fit']} 间，其中求解器做到的要求更多的 {st['solver_more']} 间，反复试更多的 {st['search_more']} 间；"
             f"只有求解器摆下的 {st['only_solver_fits']} 间，只有反复试摆下的 {st['only_search_fits']} 间；两边都没摆下的 {st['neither']} 间，这些没能证明到底是真的摆不下还是没找到。"
             '差距不大，所以网页里用反复试是够用的。求解器多出来的好处是挤的房间多摆下几间，以及家具本身塞不进去时能给出证明。')
    body += (f"\n\n求解器摆一间房用时的中位数是 {b['place_seconds_median']:g} 秒，最长 {b['place_seconds_max']:g} 秒（4 核笔记本，2 个线程，每次求解限时 5 秒）。")
    m = f"改坏 {len(mut)} 处关键代码，测试抓住了 {sum(q['caught'] for q in mut)} 处（results/mutation.json）。" if mut else ''
    t = open(os.path.join(HERE, 'tools', 'README.tmpl.md'), encoding='utf-8').read()
    for k, v in (('HEADLINE', head), ('RESULT', body), ('MUTATION', m), ('ENGLISH', eng)):
        t = t.replace('{{' + k + '}}', v)
    assert '{{' not in t
    return t


if __name__ == '__main__':
    path, text = os.path.join(HERE, 'README.md'), build()
    if '--check' in sys.argv:
        ok = open(path, encoding='utf-8').read() == text
        print('README 里的数和 results/ 一致' if ok else 'README 和 results/ 对不上，请重跑 tools/build_readme.py')
        sys.exit(not ok)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('写好 README.md')
