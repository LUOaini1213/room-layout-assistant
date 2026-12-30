"""说人话的部分：理由要对得上事实。"""
from layout.explain import explain, wish_text
from layout.solve import arrange

ROOM = {'w': 3.8, 'd': 2.4, 'doors': [{'wall': 'W', 'offset': 0.1, 'width': 0.9}], 'windows': [{'wall': 'E', 'offset': 0.5, 'width': 1.2}]}


def say(room, furniture, wishes, **k):
    spec = {'furniture': furniture, 'wishes': wishes, 'unsupported': [], **k}
    return explain(room, spec, arrange(room, furniture, wishes))


def test_impossible_wish_is_admitted_with_the_reason():
    lines = say(ROOM, [{'type': 'bed_double'}, {'type': 'desk'}], [{'kind': 'against_wall', 'item': 'bed_double', 'wall': 'W'}])
    assert lines[0] == '都摆下了，你提的 1 条要求做到了 0 条。'
    assert any(x.startswith('没做到：双人床床头靠西墙') and '怎么摆都做不到' in x for x in lines)
    assert any('西墙那边放不下它' in x for x in lines)


def test_conflict_names_the_other_wish():
    a, b = {'kind': 'near', 'item': 'desk', 'target': 'window'}, {'kind': 'near', 'item': 'desk', 'target': 'door'}
    lines = say(ROOM, [{'type': 'desk'}], [a, b])
    lost = [x for x in lines if x.startswith('没做到')]
    assert len(lost) == 1 and (wish_text(a) in lost[0]) and (wish_text(b) in lost[0]) and '不能同时做到' in lost[0]


def test_wall_named_by_the_user_needs_no_other_reason():
    lines = say(ROOM, [{'type': 'desk'}], [{'kind': 'against_wall', 'item': 'desk', 'wall': ['N']}])
    assert lines[1] == '书桌背面靠北墙，是照你说的放的。'


def test_a_wall_that_works_too_is_not_called_impossible():
    """书桌离门远一点：靠东、南、北墙都做得到，不能说换过去就做不到。"""
    line = say(ROOM, [{'type': 'desk'}], [{'kind': 'far', 'item': 'desk', 'target': 'door'}])[1]
    assert '也行' in line
    for wall in ('东墙', '南墙', '北墙'):
        assert f'换到{wall}' not in line


def test_what_was_not_understood_is_said():
    lines = say(ROOM, [{'type': 'desk'}], [], unsupported=['温馨一点'], filled=['书桌'])
    assert any('温馨一点' in x for x in lines) and any('程序按原话补上' in x for x in lines)
