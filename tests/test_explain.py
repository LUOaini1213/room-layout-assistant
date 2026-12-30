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


def test_reasons_do_not_blame_a_wish_that_could_still_be_kept():
    """书桌既要靠北墙又不许靠北墙，床不靠北墙。床换到北墙丢的是「床不靠北墙」，和书桌那两条无关。"""
    room = {'w': 3.6, 'd': 3.0, 'doors': [{'wall': 'S', 'offset': 0.2, 'width': 0.8}], 'windows': [{'wall': 'N', 'offset': 1.0, 'width': 1.5}]}
    wishes = [{'kind': 'against_wall', 'item': 'desk', 'wall': 'N'}, {'kind': 'not_against_wall', 'item': 'desk', 'wall': 'N'},
              {'kind': 'not_against_wall', 'item': 'bed_single', 'wall': 'N'}]
    line = next(x for x in say(room, [{'type': 'desk'}, {'type': 'bed_single'}], wishes) if '换到北墙' in x)
    assert '「单人床床头不靠北墙」就做不到' in line and '书桌' not in line


def test_when_either_wish_could_go_it_says_one_fewer():
    """沙发和电视柜都要靠北墙，又要面对面：沙发换到北墙，后两条只能留一条，不能说哪一条做不到。"""
    from layout.explain import why_here
    from layout.room import Room
    room = Room({'w': 4.4, 'd': 3.6, 'doors': [{'wall': 'W', 'offset': 0.2, 'width': 0.9}], 'windows': []})
    wishes = [{'kind': 'facing', 'item': 'sofa_2', 'target': 'tv_stand'}, {'kind': 'against_wall', 'item': 'tv_stand', 'wall': 'N'}]
    out = arrange(room, [{'type': 'sofa_2'}, {'type': 'tv_stand'}], wishes)
    assert all(out['done'])
    how, lost = why_here(room, out['items'], wishes)[1]['N']
    assert how == 'fewer' and len(lost) == 1


def test_what_was_not_understood_is_said():
    lines = say(ROOM, [{'type': 'desk'}], [], unsupported=['温馨一点'], filled=['书桌'])
    assert any('温馨一点' in x for x in lines) and any('程序按原话补上' in x for x in lines)
