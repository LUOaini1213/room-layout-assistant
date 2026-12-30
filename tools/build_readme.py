"""把 results/ 里的数写进 README.md。--check 只核对，不写。"""
import json
import os
import re
import sys
from collections import Counter

from layout.exam import METHODS, load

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


def pct(a, b):
    return f'{100 * a / b:.0f}%'


def exam_part(x):
    """考过之后的「结果」一节。每个数都从 results/exam/ 里来。"""
    a, b, c = (x[k] for k in MAIN)
    n = b['questions']
    check, miss, read_as = read('exam/recheck.json'), read('exam/misses.json')['misses'], read('exam/direct_readings.json')
    kinds = Counter(v['kind'] for v in miss.values())
    rows = load(os.path.join(HERE, 'results', 'exam', 'rows.jsonl'))
    ok = {m: {r['id'] for r in rows if r['method'] == m and r['grade']['pass']} for m in ('model_solver', 'words_solver')}
    more, less = len(ok['model_solver'] - ok['words_solver']), len(ok['words_solver'] - ok['model_solver'])
    k, w = x['truth_solver'], x['words_solver']
    out = [f'{n} 道考题由另一个没看过程序的 AI 助手出，程序定稿之后只考一次：\n\n' + table(x, MAIN),
           '**怎么看这张表：**',
           f"- 让这个小模型直接给坐标不行。{a['layouts']} 份布置里五条规矩全守住的只有 {a['all_rules']} 份，主要是叠在一起和出房间。"
           f"不是坐标写法的误会：把同一批坐标换 {len(read_as)} 种读法重新打分，最多也只过 {max(r['passed'] for r in read_as)} 道。",
           f"- 大模型听、求解器摆，没过的 {len(miss)} 道全是没听对（" + '、'.join(f'{q} {v} 道' for q, v in kinds.most_common()) +
           f"），摆放没有出错。把标准答案直接交给求解器，{k['questions']} 道过了 {k['passed']} 道。",
           '差距来自「听」还是来自「摆」，看这几个对照：\n\n' + table(x, [m for m in METHODS if m not in MAIN and m in x]),
           f"- 听：换成关键词表少过 {b['passed'] - w['passed']} 道，大模型有用。但两边各有对方做不到的（{more} 道对 {less} 道），题不多，这个差距不算稳。",
           f"- 摆：求解器 {b['passed']} 道，反复试着摆 {x['model_search']['passed']} 道，写死的规则 {x['model_rules']['passed']} 道，差得很少。"
           '真正少不了的是「位置由程序算、每条规矩由程序查」，用哪种办法摆是次要的。',
           '动手前定的线（写在 DESIGN.md），对照如下，②指大模型听、求解器摆：',
           '| 事先定的线 | 结果 | 达到没有 |\n|---|---|---|\n'
           f"| 求解器给出的布置，五条规矩一条不破 | {b['all_rules']} / {b['layouts']} | {yes(b['all_rules'] == b['layouts'])} |\n"
           f"| 大模型听、求解器摆，整题通过不低于 70% | {pct(b['passed'], n)} | {yes(b['passed'] >= .7 * n)} |\n"
           f"| 摆得下却说摆不下，不超过 10% | {b['said_impossible_wrongly']} / {b['can_fit']} | {yes(b['said_impossible_wrongly'] <= .1 * b['can_fit'])} |\n"
           f"| 摆不下的题说对，不低于 80% | {b['said_impossible_rightly']} / {b['cannot_fit']} | {yes(b['said_impossible_rightly'] >= .8 * b['cannot_fit'])} |\n"
           f"| 没做到的要求都要说出来 | {b['unmet']} 处没做到，说出来 {b['unmet_admitted']} 处 | {yes(b['unmet'] == b['unmet_admitted'])} |\n"
           f"| 直接给坐标要是不比②差，就不需要求解器 | {a['passed']} 道对 {b['passed']} 道 | {'需要由程序算位置' if a['passed'] < b['passed'] else '不需要'} |\n"
           f"| 关键词表要是差不到 10 个百分点，就不需要大模型 | 差 {100 * (b['passed'] - w['passed']) / n:.0f} 个百分点 | {'刚过线，需要' if b['passed'] - w['passed'] >= .1 * n else '不需要'} |",
           '没达到的那条，原因是同一个：没听到的要求，它自己也不知道没做到，还会说「全做到了」。',
           f"打分对不对也查过：考完后另写了一份检查程序（tools/recheck.py，按毫米算，不走小网格），和打分程序逐条比了 {check['judgements']} 个判断，"
           + ('没有一处不同。' if not check['differences'] else f"有 {len(check['differences'])} 份不同，见 results/exam/recheck.json。") +
           '标准答案由 AI 助手逐题看过，没有发现写错的；有争议的 1 条（b59 只说「过道比平常宽一些」，标准答案定成 0.80 米）去掉后重算，'
           + ('每种做法的成绩都不变。' if check['passed_without_disputed_answers'] == check['passed_by_recheck'] else '成绩见 results/exam/recheck.json。')]
    text = '\n\n'.join(out)
    return re.sub(r'(\n- [^\n]+)\n\n(?=- )', r'\1\n', text)


def after_part(old, new, notice):
    """考完之后改的东西。数从 results/after_exam/ 来，另列，不和成绩混在一起。"""
    a, b, c = (new[k] for k in MAIN)
    before, w, extra = old['model_solver'], new['words_solver'], notice['new']
    ok = {}
    for name in ('exam', 'after_exam'):
        ok[name] = {r['id'] for r in load(os.path.join(HERE, 'results', name, 'rows.jsonl')) if r['method'] == 'model_solver' and r['grade']['pass']}
    gained, lost = ok['after_exam'] - ok['exam'], ok['exam'] - ok['after_exam']
    misheard = extra['misheard_flagged'] + extra['misheard_silent']
    return '\n\n'.join([
        '## 考完之后改了什么（不是成绩）',
        '没达到的那条，毛病是听漏了自己不知道。所以加了一步对账：把原话里的每个长度、件数和摆放说法，拿去和听到的家具、要求比。对不上的半句先拿去再问模型一次，'
        '还对不上，就把原话列给用户看，例如「话里这几处没用上，请看一眼是不是听漏了：「床最好离门近一点」」。网页里也有。',
        f"看过题之后，边改边在同一套 {b['questions']} 道题上重跑，一共跑了三次。最后一次：大模型听、求解器摆过 {b['passed']} 道"
        f"（多过了 {len(gained)} 道，" + (f'也有 {len(lost)} 道原来过的没过）；' if lost else '没有哪道原来过、现在反而没过）；') +
        f"没做到的要求 {b['unmet']} 处，说出来 {b['unmet_admitted']} 处。这一次里，大模型直接给坐标 {a['passed']} 道，写死的规则 {c['passed']} 道，关键词听、求解器摆 {w['passed']} 道。"
        '**这些题已经看过，这几个数不能当成绩**，上面的表才是。',
        f"换成没见过的话，差得多。请另一个没看过程序的本机模型（gemma3:4b）写了 {extra['sentences']} 句，提醒的规则定下来之后才打开，由 AI 助手逐句核对：全听对的只有 {extra['sentences_heard_right']} 句；"
        f"听错或听漏的 {misheard} 处里，提醒了 {extra['misheard_flagged']} 处，另有 {extra['false_alarm']} 处乱提醒。**所以没有提醒，不等于全听对了**，摆完还是要对照自己的话看一眼「听到的要求」。"
        '看完这批句子又补了几处（没写单位的「至少 120 宽」、说在家具后面的尺寸等），补完没有再用新句子查过。'])


def yes(x):
    return '达到' if x else '**没达到**'


def build():
    exam, dev, mut = read('exam/summary.json'), read('dev/summary.json'), read('mutation.json')
    d = dev['methods']
    x = exam['methods'] if exam else d
    a, b, c = (x[k] for k in MAIN)
    n = a['questions']
    if exam:
        head = (f"在 {n} 道由另一个 AI 助手出、开发时没看过的题上，整题通过：大模型直接给坐标 {a['passed']} 道，大模型听、求解器摆 {b['passed']} 道，写死的规则 {c['passed']} 道。")
        body = exam_part(x)
        eng = (f"On {n} questions written by another AI assistant that had not seen the code, full passes were {a['passed']} (model gives coordinates), {b['passed']} (model listens, solver places) and {c['passed']} (fixed rules). "
               f"All {n - b['passed']} failures of the second approach were misheard sentences, not bad placements; a simple retry search placed almost as well as the solver ({x['model_search']['passed']}). "
               'In the exam it did not notice requirements it failed to hear; a reminder that lists unused parts of the sentence was added afterwards and has not been through a fresh exam.')
    else:
        head = (f"正式考试还没考。在自己写的 {n} 句调试题上，大模型直接给坐标通过 {a['passed']} 句，大模型听、求解器摆通过 {b['passed']} 句；这些句子参与了调试，不能当成绩。")
        body = (f'正式考题由别人出，程序定稿之后才考，现在还没有成绩。下面是自己写的 {n} 句调试题，提示词、关键词表和规则都对着这些句子改过，'
                '所以分数偏高，**不能当成绩看**：\n\n' + table(x, MAIN))
        eng = f"The held-out exam has not been taken yet. On {n} self-written debugging sentences, full passes were {a['passed']}, {b['passed']} and {c['passed']} for model-gives-coordinates, model-plus-solver and fixed rules; these were used for tuning and are not a score."
    st = read('stress.json')
    body += (f"\n\n句子题里的房间不太挤，所以另外随机造了 {st['cases']} 间房（合成的，固定随机种子），只比求解器和反复试："
             f"两边都摆下 {st['both_fit']} 间，其中求解器做到的要求更多的 {st['solver_more']} 间，反过来 {st['search_more']} 间；"
             f"只有求解器摆下的 {st['only_solver_fits']} 间，反过来 {st['only_search_fits']} 间；两边都没摆下的 {st['neither']} 间，没能证明是真的摆不下还是没找到。"
             '所以网页里用反复试够用；求解器多出来的好处是，家具本身塞不进去时能给出证明。')
    body += (f"\n\n求解器摆一间房用时的中位数是 {b['place_seconds_median']:g} 秒，最长 {b['place_seconds_max']:g} 秒；大模型听一句话的中位数是 {b['model_seconds_median']:g} 秒"
             '（4 核笔记本，求解 2 个线程、每次限时 5 秒，模型在 4 GB 显卡上，同时有别的程序在跑）。')
    after, notice = read('after_exam/summary.json'), read('after_exam/notice.json')
    ok = bool(exam and after and notice and 'new' in notice)
    extra = after_part(x, after['methods'], notice) if ok else ''
    todo = ('- 听话还是最弱的一环。考完之后补的那些，要请别人另出一批新题再考，才知道好了多少。\n' if ok else '')
    m = f"改坏 {len(mut)} 处关键代码，测试抓住了 {sum(q['caught'] for q in mut)} 处（results/mutation.json）。" if mut else ''
    t = open(os.path.join(HERE, 'tools', 'README.tmpl.md'), encoding='utf-8').read()
    for k, v in (('HEADLINE', head), ('RESULT', body), ('MUTATION', m), ('ENGLISH', eng), ('AFTER', extra), ('TODO', todo)):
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
