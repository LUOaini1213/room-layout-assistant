"""网页里的程序和 Python 这边必须一个答案；导出的图要能被另一个库读回来。"""
import json
import os
import random
import re

import pytest

from layout import catalog as C
from layout import words
from layout.browser import available, run
from layout.check import RULES, hard, wish_ok
from layout.export import dxf, read_back
from layout.hear import settle
from layout.room import Room

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
node = pytest.mark.skipif(not available(), reason='没有 node')
KINDS = [{'kind': 'against_wall'}, {'kind': 'against_wall', 'wall': ['N']}, {'kind': 'not_against_wall', 'wall': 'S'}, {'kind': 'in_corner'},
         {'kind': 'near', 'target': 'window'}, {'kind': 'near', 'target': 'door'}, {'kind': 'far', 'target': 'door'}, {'kind': 'facing', 'target': 'window'},
         {'kind': 'not_facing_door'}, {'kind': 'not_under_window'}, {'kind': 'centered'}]


def scatter(rnd, room, kinds):
    items = []
    for it in C.expand([{'type': t} for t in kinds]):
        back = rnd.choice('NSEW')
        w, d = (it['w'], it['d']) if back in 'NS' else (it['d'], it['w'])
        x = rnd.choice([0, room['w'] - w, rnd.uniform(-0.1, room['w'] - w)])
        y = rnd.choice([0, room['d'] - d, rnd.uniform(-0.1, room['d'] - d)])
        items.append({**it, 'x': round(round(x / .05) * .05, 2), 'y': round(round(y / .05) * .05, 2), 'back': back})
    return items


@node
def test_same_verdicts_on_random_layouts(dev):
    rnd, jobs = random.Random(11), []
    for q in dev * 6:
        items = scatter(rnd, q['room'], rnd.sample([k for k in C.FURNITURE if k != 'other'], rnd.randint(1, 4)))
        wishes = [{**w, 'item': rnd.choice(items)['type']} for w in KINDS] + [{'kind': 'aisle', 'min': 0.6}, {'kind': 'open_area', 'w': 1.2, 'd': 1.8}]
        for k in ('near', 'far', 'facing', 'beside_head'):
            wishes.append({'kind': k, 'item': items[0]['type'], 'target': items[-1]['type']})
        wishes += [{'kind': 'sides_free', 'item': p['type'], 'n': 1} for p in items if p['type'] in C.BEDS]
        jobs.append({'do': 'check', 'room': q['room'], 'items': items, 'wishes': wishes})
    got = run(jobs)
    seen = set()
    for j, g in zip(jobs, got):
        room, bad = Room(j['room']), hard(j['room'], j['items'])
        assert g['rules'] == [not bad[k] for k in RULES], j
        assert g['wishes'] == [wish_ok(room, j['items'], w) for w in j['wishes']], j
        seen |= {(w['kind'], ok) for w, ok in zip(j['wishes'], g['wishes'])} | {(k, not bad[k]) for k in RULES}
    assert len(seen) >= 2 * (len(RULES) + 10)          # 对的错的都碰到过，不是全对着空气核


@node
def test_same_verdicts_on_hand_made_cases():
    from test_check import CASES, ROOM
    got = run([{'do': 'check', 'room': ROOM, 'items': items, 'wishes': [w]} for w, items, _ in CASES])
    for (w, items, want), g in zip(CASES, got):
        assert g['wishes'] == [want], w


@node
def test_same_ears(dev):
    from layout.exam import load
    texts = [q['text'] for q in dev + load(os.path.join(HERE, 'data', 'exam.jsonl'))] + ['一米八的床，床头别靠窗，两边都能下床，配一对床头柜放床两边', '360x300 的书房，电脑桌对着窗，书柜靠进门右手边的墙，别太素']
    room = dev[0]['room']
    got = run([{'do': 'listen', 'room': room, 'text': t} for t in texts])
    for t, g in zip(texts, got):
        assert g == json.loads(json.dumps(settle(Room(room), words.listen(t)))), t


@node
def test_browser_search_is_honest(dev):
    jobs = [{'do': 'arrange', 'room': q['room'], 'furniture': q['must']['furniture'], 'wishes': q['must']['wishes']} for q in dev]
    for q, g in zip(dev, run(jobs)):
        if not q['must']['fits']:
            assert g is None, q['id']
        elif g:
            assert not any(hard(q['room'], g['items'])[k] for k in RULES), q['id']
            assert g['done'] == [wish_ok(Room(q['room']), g['items'], w) for w in q['must']['wishes']]


def layouts():
    path = os.path.join(HERE, 'docs', 'examples.js')
    text = open(path, encoding='utf-8').read()
    return json.loads(text[text.index('['):text.rindex(']') + 1])


def test_dxf_sizes_read_back(tmp_path):
    n = 0
    for e in layouts():
        items = e['methods']['model_solver']['items']
        f = tmp_path / 'a.dxf'
        f.write_text(dxf(e['room'], items), encoding='ascii')
        w, d, sizes = read_back(str(f))
        assert (w, d) == (e['room']['w'], e['room']['d'])
        assert sizes == [(p['w'], p['d']) if p['back'] in 'NS' else (p['d'], p['w']) for p in items]
        n += len(items)
    assert n > 10


@node
def test_browser_writes_the_same_dxf():
    es = layouts()
    got = run([{'do': 'dxf', 'room': e['room'], 'items': e['methods']['model_solver']['items']} for e in es])
    for e, g in zip(es, got):
        assert g == dxf(e['room'], e['methods']['model_solver']['items'])


def test_page_works_offline_and_uses_the_current_catalogue():
    page = open(os.path.join(HERE, 'docs', 'index.html'), encoding='utf-8').read()
    for src in re.findall(r'(?:src|href)="([^"]+)"', page):
        assert '//' not in src and os.path.exists(os.path.join(HERE, 'docs', src)), src
    cat = open(os.path.join(HERE, 'docs', 'catalog.js'), encoding='utf-8').read()
    d = json.loads(cat[cat.index('{'):cat.index('};') + 1])
    assert d['furniture'] == json.loads(json.dumps(C.FURNITURE)) and d['words'] == json.loads(json.dumps(words.WORDS))


def test_exam_format_document_matches_the_program():
    text = open(os.path.join(HERE, 'docs', 'exam-format.md'), encoding='utf-8').read()
    for k, v in C.FURNITURE.items():
        if k != 'other':
            assert re.search(rf'\| `{k}` \| [^|]+ \| {v[1]:.2f} \| {v[2]:.2f} \| {v[3]:.2f} \|', text), k
    for k in C.KINDS:
        assert f'| `{k}` |' in text, k
