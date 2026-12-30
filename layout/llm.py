"""本机大模型（Ollama）。只连本机，不联网。回答按提示内容缓存在 results/llm_cache/，断了能接着跑。"""
import hashlib
import json
import os
import time
import urllib.request

URL = os.environ.get('OLLAMA_URL', 'http://127.0.0.1:11434')
MODEL = os.environ.get('LAYOUT_MODEL', 'qwen3.5:4b')
CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'results', 'llm_cache')


def ask(system, user, schema, limit):
    """返回 (解析好的 JSON 或 None, 用时秒, 是不是缓存)。"""
    body = {'model': MODEL, 'stream': False, 'think': False, 'format': schema, 'keep_alive': '10m',
            'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}],
            'options': {'temperature': 0, 'seed': 7, 'num_predict': limit, 'num_ctx': 4096}}
    key = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]
    path = os.path.join(CACHE, key + '.json')
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return _load(d['text']), d['seconds'], True
    t = time.time()
    req = urllib.request.Request(URL + '/api/chat', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.load(r)
    out = {'text': d['message']['content'], 'seconds': round(time.time() - t, 2), 'model': MODEL,
           'prompt_tokens': d.get('prompt_eval_count'), 'output_tokens': d.get('eval_count'), 'user': user}
    os.makedirs(CACHE, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    return _load(out['text']), out['seconds'], False


def _load(text):
    try:
        return json.loads(text)
    except ValueError:
        return None
