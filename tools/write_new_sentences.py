"""请另一个本机模型（gemma3:4b）写一批新句子，专门看「没用上的原话」提醒得准不准。

它没看过程序、规则和考题，只知道是给家具店发一条消息。写出来的句子原样存，不挑不改。
用法：python tools/write_new_sentences.py（写 data/new.jsonl，一句一行；只写一次，写过就不再覆盖）
"""
import json
import os
import urllib.request

from layout.llm import URL
from layout.words import room_size

SCENES = ['卧室', '客厅', '书房', '儿童房', '餐厅', '老人房', '出租屋的单间', '客餐厅一体的房间']
ASK = """你在帮忙收集真实说法。想象 5 个不同的普通人，各自给家具店发一条微信，请店家帮忙安排「{scene}」里的家具怎么摆。
每条都要有：房间长宽几米；要放的 2 到 5 件家具；1 到 3 个摆放上的要求。其中一部分人会说清某件家具有多宽，一部分人会说件数。
口气要像随手打的字，长短不一，每个人的说法都不一样。不要解释，只输出 JSON：{{"messages": ["……", "……"]}}"""
SCHEMA = {'type': 'object', 'required': ['messages'], 'properties': {'messages': {'type': 'array', 'minItems': 5, 'maxItems': 5, 'items': {'type': 'string'}}}}


def write(scene, seed):
    body = {'model': 'gemma3:4b', 'stream': False, 'format': SCHEMA, 'keep_alive': '1m', 'messages': [{'role': 'user', 'content': ASK.format(scene=scene)}],
            'options': {'temperature': 0.9, 'seed': seed, 'num_predict': 900, 'num_ctx': 4096}}
    req = urllib.request.Request(URL + '/api/chat', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    return json.loads(json.load(urllib.request.urlopen(req, timeout=300))['message']['content'])['messages']


def main():
    path = 'data/new.jsonl'
    if os.path.exists(path):
        return print('写过了，不覆盖')
    texts = [t.strip().replace('\n', '，') for i, s in enumerate(SCENES) for t in write(s, 100 + i)]
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        for n, t in enumerate(dict.fromkeys(texts), 1):
            w, d = room_size(t) or (4.0, 3.5)
            if not (1.8 <= w <= 9 and 1.8 <= d <= 9):
                w, d = 4.0, 3.5
            room = {'w': w, 'd': d, 'doors': [{'wall': 'S', 'offset': 0.2, 'width': 0.9, 'swing': 'in'}],
                    'windows': [{'wall': 'N', 'offset': round(round((w - 1.2) / 2 / .05) * .05, 2), 'width': 1.2, 'sill': 0.9}]}
            f.write(json.dumps({'id': f'n{n:02d}', 'text': t, 'room': room}, ensure_ascii=False) + '\n')
            print(n, t)


if __name__ == '__main__':
    main()
