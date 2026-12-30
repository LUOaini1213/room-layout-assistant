"""在命令行里摆一间房：python -m layout.plan "一句话" [--room 房间.json] [--listen words|model] [--dxf 文件]

没给房间文件时，从话里找长宽；门默认开在南墙西头，窗默认在东墙正中，会在回答里说明这是假设。
"""
import argparse
import json

from . import catalog as C
from . import hear, words
from .explain import explain, wish_text
from .room import Room
from .solve import arrange
from .unused import unused


def guess_room(text):
    s = words.room_size(text)
    if not s:
        return None
    w, d = s
    win = min(1.5, round(d * 0.5 / 0.05) * 0.05)
    return {'w': w, 'd': d, 'doors': [{'wall': 'S', 'offset': 0.2, 'width': 0.9, 'swing': 'in'}],
            'windows': [{'wall': 'E', 'offset': round((d - win) / 2, 2), 'width': round(win, 2), 'sill': C.SILL}]}


def plan(text, room=None, listener='words'):
    room = room or guess_room(text)
    if not room:
        return None
    spec = hear.listen(text)[0] if listener == 'model' else words.listen(text)
    r = Room(room)
    spec = hear.settle(r, spec)
    spec['unused'] = unused(text, r, spec)
    out = arrange(r, spec['furniture'], spec['wishes'])
    return {'text': text, 'room': room, 'spec': spec, 'out': out, 'say': explain(r, spec, out)}


def main():
    a = argparse.ArgumentParser()
    a.add_argument('text')
    a.add_argument('--room')
    a.add_argument('--listen', choices=['words', 'model'], default='words')
    a.add_argument('--dxf')
    x = a.parse_args()
    room = json.load(open(x.room, encoding='utf-8')) if x.room else None
    p = plan(x.text, room, x.listen)
    if not p:
        print('没听出房间多大。请在话里说「几米乘几米」，或者用 --room 给一个房间文件。')
        return 2
    if not x.room:
        print('没有给门窗位置，先假设：门在南墙西头，窗在东墙正中。')
    print('听到的家具：' + '、'.join(i['label'] for i in C.expand(p['spec']['furniture'])))
    print('听到的要求：' + ('；'.join(wish_text(w) for w in p['spec']['wishes']) or '没有'))
    for i in p['out']['items']:
        print(f"  {i['label']}：西南角 ({i['x']:g}, {i['y']:g})，背面朝{C.DIR_CN[i['back']]}")
    print('\n'.join(p['say']))
    if x.dxf and p['out']['items']:
        from .export import dxf
        with open(x.dxf, 'w', encoding='ascii', newline='\r\n') as f:
            f.write(dxf(p['room'], p['out']['items']))
        print('平面图存到', x.dxf)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
