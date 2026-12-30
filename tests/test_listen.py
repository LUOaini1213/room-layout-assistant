"""听话的部分：不碰大模型，只测关键词表和「核对模型回答」的程序。"""
import pytest

from layout import hear, words
from layout.exam import admits, grade
from layout.room import Room
from layout.unused import unused


@pytest.mark.parametrize('s,want', [('1米8', 1.8), ('一米八', 1.8), ('80公分', 0.8), ('1.4 米', 1.4), ('三米', 3.0),
                                    ('60 厘米', 0.6), ('1200mm', 1.2), ('两米半', 2.5), ('一点五米', 1.5)])
def test_lengths(s, want):
    assert words.metres(s) == pytest.approx(want)


def test_room_size():
    assert words.room_size('3.6 米乘 3 米的卧室') == (3.6, 3.0)
    assert words.room_size('360x300 的房间') == (3.6, 3.0)
    assert words.room_size('一间卧室') is None


def test_counts_and_sizes():
    got = words.listen('一米八的大床，配两个床头柜，1.4米宽的书桌')
    assert got['furniture'] == [{'type': 'bed_king', 'count': 1}, {'type': 'nightstand', 'count': 2}, {'type': 'desk', 'count': 1, 'w': 1.4}]


@pytest.mark.parametrize('text,kind,n', [
    ('主卧5米乘3米6，米八大床', 'bed_king', 1), ('长4.2宽3.1 一米五的床', 'bed_double', 1), ('3.3乘2.7 一米二宽的单人床', 'bed_single', 1),
    ('书桌一张，书架俩', 'bookshelf', 2), ('大床，床头柜两个', 'nightstand', 2), ('两张单人小床', 'bed_single', 2), ('3 把扶手椅', 'armchair', 3)])
def test_room_numbers_are_not_counts(text, kind, n):
    got = {f['type']: f['count'] for f in words.listen(text)['furniture']}
    assert got[kind] == n


@pytest.mark.parametrize('text,w', [
    ('衣柜要两米的，靠墙', 2.0), ('衣柜大概 120 宽吧', None), ('衣柜宽度至少160，靠墙', 1.6), ('衣柜 180cm 左右就行', 1.8),
    ('衣柜离门1米5', None), ('衣柜离床 60 公分', None), ('衣柜高两米', None), ('衣柜 32 寸', None), ('衣柜预算 300 以上', None)])
def test_width_said_after_the_item(text, w):
    """说在后面的宽度也要听到；离门多远、多高、多少钱都不是宽度。1.2 米就是标准宽度，不用另写。"""
    assert words.listen(text)['furniture'][0].get('w') == w


@pytest.mark.parametrize('text,want', [('至少120宽才行', [1.2]), ('要 80 宽', [.8]), ('32寸的电视', []), ('预算800以上', []), ('至少100块', []), ('至少1200', []), ('1.80宽', [])])
def test_width_without_a_unit(text, want):
    assert words.lengths(text) == want


def test_in_front_of_the_sofa_is_a_request():
    assert words.listen('三人沙发，茶几放沙发前面')['wishes'] == [{'kind': 'near', 'item': 'coffee_table', 'target': 'sofa_3'}]


def test_unknown_words_are_reported():
    assert words.listen('放一张书桌，气氛浪漫一点')['unsupported'] == ['气氛浪漫一点']


def test_model_numbers_must_be_in_the_sentence():
    raw = {'furniture': [{'type': 'desk', 'count': 1, 'w': 1.6}, {'type': 'bookshelf', 'count': 1, 'w': 80}],
           'wishes': [{'kind': 'aisle', 'value': 1.2}], 'unsupported': ['卧室 3 米', '温馨一点']}
    got = hear.tidy(raw, '书桌一张，书架 80 厘米宽，过道宽一点，温馨一点')
    assert got['furniture'] == [{'type': 'desk', 'count': 1}, {'type': 'bookshelf', 'count': 1, 'w': 0.8}]
    assert got['wishes'] == [] and got['unsupported'] == ['温馨一点']


def test_a_distance_is_not_a_width():
    raw = {'furniture': [{'type': 'coffee_table', 'count': 1, 'w': 0.4}, {'type': 'sofa_3', 'count': 1, 'w': 2}], 'wishes': [], 'unsupported': []}
    assert hear.tidy(raw, '茶几离沙发40公分左右，沙发两米')['furniture'] == [{'type': 'coffee_table', 'count': 1}, {'type': 'sofa_3', 'count': 1, 'w': 2.0}]
    assert all('w' not in f for f in words.listen('三人沙发，茶几离沙发40公分左右')['furniture'])


def test_gaps_point_out_what_the_model_missed():
    spec = {'furniture': [{'type': 'desk', 'count': 1}], 'wishes': []}
    notes = hear.gaps('书桌靠窗，再放个衣柜', spec)
    assert any('wardrobe' in n for n in notes) and any('near' in n for n in notes)
    full = {'furniture': [{'type': 'desk'}, {'type': 'wardrobe'}], 'wishes': [{'kind': 'near', 'item': 'desk', 'target': 'window'}]}
    assert hear.gaps('书桌靠窗，再放个衣柜', full) == []


def test_forgotten_furniture_is_filled_in(monkeypatch):
    answers = [{'furniture': [{'type': 'sofa_2', 'count': 1}], 'wishes': [], 'unsupported': ['客厅五米乘四米']}] * 2
    asked = []
    monkeypatch.setattr(hear, 'ask', lambda *a: (asked.append(a[1]), (answers[len(asked) - 1], 1.0, False))[1])
    got, sec, _ = hear.listen('客厅五米乘四米，双人沙发，再放个电视')
    assert len(asked) == 2 and '电视' in asked[1] and sec == 2.0          # 提醒了一次，只提醒一次
    assert {'type': 'tv_stand', 'count': 1} in got['furniture'] and got['filled'] == ['电视'] and got['unsupported'] == []
    asked.clear()
    assert hear.listen('双人沙发，不要电视')[0]['furniture'] == [{'type': 'sofa_2', 'count': 1}] and len(asked) == 1


def test_small_sofa_replaces_the_wrong_sofa(monkeypatch):
    """「小沙发」听成三人沙发：改成双人的，不是摆两张。话里真有两种沙发时才添。"""
    raw = {'furniture': [{'type': 'sofa_3', 'count': 1}], 'wishes': [], 'unsupported': []}
    monkeypatch.setattr(hear, 'ask', lambda *a: (raw, 1.0, False))
    assert [f['type'] for f in hear.listen('来个小沙发，沙发要舒服')[0]['furniture']] == ['sofa_2']
    assert [f['type'] for f in hear.listen('三人沙发一张，再来个小沙发')[0]['furniture']] == ['sofa_3', 'sofa_2']


def test_settle_turns_words_into_walls_and_drops_ghosts():
    room = Room({'w': 3, 'd': 3, 'doors': [{'wall': 'S', 'offset': 0, 'width': .9}], 'windows': []})
    spec = {'furniture': [{'type': 'desk', 'count': 1}], 'unsupported': [], 'wishes': [
        {'kind': 'against_wall', 'item': 'desk', 'wall': 'opposite_door'}, {'kind': 'near', 'item': 'piano', 'target': 'door'},
        {'kind': 'near', 'item': 'desk', 'target': 'window'}]}
    got = hear.settle(room, spec)
    assert got['wishes'] == [{'kind': 'against_wall', 'item': 'desk', 'wall': ['N']}] and got['lost'] == ['near', 'near']


ROOM = {'w': 3.6, 'd': 3.0, 'doors': [{'wall': 'S', 'offset': .2, 'width': .9}], 'windows': []}
DESK = {'type': 'desk', 'w': 1.05, 'd': .5, 'h': .75, 'x': 1.5, 'y': 2.5, 'back': 'N'}


def q(fits=True, wishes=()):
    return {'room': ROOM, 'must': {'fits': fits, 'furniture': [{'type': 'desk'}], 'wishes': list(wishes)}}


BIG = Room({'w': 4.0, 'd': 3.0, 'doors': [{'wall': 'S', 'offset': .2, 'width': .9}], 'windows': [{'wall': 'E', 'offset': .5, 'width': 1.5}]})


def left(text, furniture, wishes=(), room=BIG, **k):
    return [(x['text'], x['why']) for x in unused(text, room, {'furniture': furniture, 'wishes': list(wishes), **k})]


WARDROBE, BED, CRIB = {'type': 'wardrobe', 'count': 1}, {'type': 'bed_double', 'count': 1}, {'type': 'crib', 'count': 1}


@pytest.mark.parametrize('text,furniture,wishes,want', [
    ('4米乘3米，衣柜要两米的', [WARDROBE], [], [('衣柜要两米的', 'size')]),
    ('4米乘3米，衣柜要两米的', [{**WARDROBE, 'w': 2.0}], [], []),
    ('5米乘3米的房间，衣柜一个', [WARDROBE], [], [('5米乘3米的房间', 'size')]),                         # 房间按 4×3 摆的
    ('房间12平，衣柜一个', [WARDROBE], [], []), ('房间20平，衣柜一个', [WARDROBE], [], [('房间20平', 'size')]),
    ('双人床旁边放婴儿床', [BED, CRIB], [], [('双人床旁边放婴儿床', 'wish')]),
    ('双人床旁边放婴儿床', [BED, CRIB], [{'kind': 'near', 'item': 'crib', 'target': 'bed_double'}], []),
    ('床离门近一点', [BED], [{'kind': 'near', 'item': 'bed_double', 'target': 'window'}], [('床离门近一点', 'wish')]),      # 听成了离窗近
    ('床不要靠窗', [BED], [{'kind': 'near', 'item': 'bed_double', 'target': 'window'}], [('床不要靠窗', 'wish')]),          # 听反了
    ('床特别靠近窗', [BED], [{'kind': 'near', 'item': 'bed_double', 'target': 'window'}], []),                             # 「特别」不是「别」
    ('床靠北墙，衣柜也靠墙', [BED, WARDROBE], [{'kind': 'against_wall', 'item': 'bed_double', 'wall': 'N'}], [('衣柜也靠墙', 'wish')]),
    ('床靠北墙', [BED], [{'kind': 'against_wall', 'item': 'bed_double', 'wall': ['S']}], [('床靠北墙', 'wish')]),          # 听错了墙
    ('床和衣柜都靠墙', [BED, WARDROBE], [{'kind': 'against_wall', 'item': 'bed_double'}], [('床和衣柜都靠墙', 'wish')]),      # 只听到一件
    ('婴儿床挨着双人床，衣柜', [BED, CRIB, WARDROBE], [{'kind': 'near', 'item': 'crib', 'target': 'wardrobe'}], [('婴儿床挨着双人床', 'wish')]),
    ('床头柜放门口，窗宽1米5，双人床', [BED, {'type': 'nightstand', 'count': 1}], [{'kind': 'near', 'item': 'nightstand', 'target': 'door'}], []),
    ('书桌至少120宽，双人床', [{'type': 'desk', 'count': 1}, BED], [], [('书桌至少120宽', 'size')]),
    ('床不要靠门', [BED], [], [('床不要靠门', 'wish')]), ('床放在房间中间', [BED], [], [('床放在房间中间', 'wish')]),
    ('衣柜边放婴儿床', [WARDROBE, CRIB], [], [('衣柜边放婴儿床', 'wish')]),
    ('双人床，沙发能放下5个人', [BED, {'type': 'sofa_3', 'count': 1}], [], []), ('双人床，留出走路的地方', [BED], [], []),
    ('过道至少90公分，放张床', [BED], [{'kind': 'open_area', 'w': .9, 'd': 3}], [('过道至少90公分', 'wish')]),
    ('空出两米乘两米，放张床', [BED], [{'kind': 'open_area', 'w': 2.0, 'd': 1.5}], [('空出两米乘两米', 'size')]),
    ('床别放角落', [BED], [], [('床别放角落', 'wish')]),                                                                  # 没有这种要求可用，也要说
    ('床头柜两个，双人床', [{'type': 'nightstand', 'count': 1}, BED], [], [('床头柜两个', 'count')]),
    ('双人床，再加个鱼缸', [BED], [], [('再加个鱼缸', 'thing')]), ('双人床，衣柜', [BED], [], [('衣柜', 'thing')]),
    ('能不能放下双人床和衣柜，别的不要', [BED], [], [('能不能放下双人床和衣柜', 'thing')]),
    ('以前有个大衣柜，都卖掉了，双人床', [BED], [], []), ('双人床，门口别挡，别挡着窗户', [BED], [], [])])
def test_words_that_went_nowhere_are_pointed_out(text, furniture, wishes, want):
    assert left(text, furniture, wishes) == want


def test_already_declined_words_are_not_repeated_and_room_is_optional():
    assert left('双人床，放个鱼缸', [BED], unsupported=['放个 鱼缸']) == []
    assert left('5米乘3米的房间，衣柜要两米的', [WARDROBE], room=None) == [('衣柜要两米的', 'size')]


def test_model_is_asked_again_about_a_missed_size(monkeypatch):
    first = {'furniture': [{'type': 'wardrobe', 'count': 1}], 'wishes': [], 'unsupported': []}
    asked = []
    monkeypatch.setattr(hear, 'ask', lambda *a: (asked.append(a[1]), ([first, {**first, 'furniture': [{'type': 'wardrobe', 'count': 1, 'w': 2}]}][len(asked) - 1], 1.0, False))[1])
    assert hear.listen('衣柜要两米的')[0]['furniture'] == [{'type': 'wardrobe', 'count': 1, 'w': 2.0}]
    assert len(asked) == 2 and '「衣柜要两米的」' in asked[1]


def test_bed_width_beats_the_name_of_the_bed():
    raw = {'furniture': [{'type': 'bed_single', 'count': 1, 'w': 1.5}], 'wishes': [], 'unsupported': []}
    assert hear.tidy(raw, '一米五的床')['furniture'][0]['type'] == 'bed_double'
    raw['furniture'][0]['w'] = 1.2
    assert hear.tidy(raw, '一米二宽的单人床')['furniture'][0]['type'] == 'bed_single'


def test_grading():
    ok = {'status': 'ok', 'items': [DESK], 'done': [], 'spec': {'wishes': [], 'unsupported': []}}
    no = {'status': 'impossible', 'items': [], 'done': []}
    assert grade(q(), ok)['pass'] and not grade(q(), no)['pass'] and not grade(q(False), ok)['pass'] and grade(q(False), no)['pass']
    assert not grade(q(wishes=[{'kind': 'in_corner', 'item': 'desk'}]), ok)['pass']
    assert grade(q(wishes=[{'kind': 'in_corner', 'item': 'desk', 'possible': False}]), ok)['pass']
    assert not grade(q(), {**ok, 'items': [DESK, {**DESK, 'x': 2.5, 'y': 0.0, 'back': 'S'}]})['pass']      # 多摆一件
    assert not grade(q(), {**ok, 'items': [{**DESK, 'y': 2.6}]})['pass']                                  # 出了房间


def test_admitting():
    w = {'kind': 'in_corner', 'item': 'desk'}
    assert admits({'not_done': [{'item': 'desk', 'why': ''}]}, w) and not admits({'not_done': []}, w)
    hint = {'text': '书桌放角落', 'why': 'wish', 'kinds': ['in_corner'], 'items': ['desk']}
    assert admits({'spec': {'wishes': [], 'unused': [hint]}, 'done': []}, w)
    assert not admits({'spec': {'wishes': [], 'unused': [{**hint, 'items': ['piano']}]}, 'done': []}, w)
    assert not admits({'spec': {'wishes': [], 'unused': [{**hint, 'kinds': ['near']}]}, 'done': []}, w)
    assert admits({'spec': {'wishes': [w]}, 'done': [False]}, w) and not admits({'spec': {'wishes': []}, 'done': []}, w)


def test_exam_runs_end_to_end_without_a_model(tmp_path, dev):
    import json

    from layout.exam import load, main
    f = tmp_path / 'q.jsonl'
    f.write_text('\n'.join(json.dumps(x, ensure_ascii=False) for x in (dev[0], dev[6])), encoding='utf-8')
    args = [str(f), '--out', str(tmp_path / 'o'), '--methods', 'words_rules,truth_solver']
    assert main(args) == 0 and main(args) == 0                       # 第二次接着跑，不重复写
    rows = load(tmp_path / 'o' / 'rows.jsonl')
    assert len(rows) == 4 and (tmp_path / 'o' / 'summary.md').read_text(encoding='utf-8').count('|') > 20
    f.write_text(json.dumps(dev[1], ensure_ascii=False), encoding='utf-8')
    assert main(args) == 2                                            # 换了题就不许混进同一个结果


def test_direct_answers_are_read_as_given(monkeypatch):
    from layout import direct
    raw = {'fits': True, 'not_done': [], 'items': [{'type': 'desk', 'back': 'N', 'x': 1.0, 'y': 3.0, 'w': 9}]}
    monkeypatch.setattr(direct, 'ask', lambda *a: (raw, 1.0, False))
    out = direct.arrange_direct(ROOM, '一张书桌')
    assert (out['items'][0]['w'], out['items'][0]['y'], out['status']) == (1.05, 3.0, 'ok')
    assert direct.push_in(Room(ROOM), out)['items'][0]['y'] == 2.5
    said = direct.tell_room({**ROOM, 'windows': [{'wall': 'E', 'offset': 0.5, 'width': 1.2}]})
    assert '门在南墙，x 从 0.2 到 1.1，往屋里开' in said and '窗在东墙，y 从 0.5 到 1.7' in said
