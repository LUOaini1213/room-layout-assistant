"""把模型预先放进显存，层数尽量多放。显存不够时 Ollama 会自己少放。"""
import json
import sys
import urllib.request

from layout.llm import MODEL, URL

layers = int(sys.argv[1]) if len(sys.argv) > 1 else 34
body = {'model': MODEL, 'prompt': '', 'keep_alive': '10m', 'options': {'num_gpu': layers, 'num_ctx': 4096}}
urllib.request.urlopen(urllib.request.Request(URL + '/api/generate', json.dumps(body).encode()), timeout=120).read()
ps = json.load(urllib.request.urlopen(URL + '/api/ps', timeout=10))
for m in ps['models']:
    print(m['name'], f"显存里 {m['size_vram'] / m['size']:.0%}")
