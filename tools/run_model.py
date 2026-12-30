"""先预热，再把一份题里要用大模型的部分跑完并存进缓存。用法：python tools/run_model.py 考题 分钟 [条数]

返回 75 表示时间到了还没跑完，再跑一次同样的命令就接着来。
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
env = {**os.environ, 'PYTHONPATH': HERE, 'PYTHONIOENCODING': 'utf-8'}
subprocess.call([sys.executable, os.path.join(HERE, 'tools', 'warm.py'), '34'], env=env)
sys.exit(subprocess.call([sys.executable, '-m', 'layout.exam', os.path.abspath(sys.argv[1]), '--out', 'none', '--only-model',
                          '--minutes', sys.argv[2], '--limit', sys.argv[3] if len(sys.argv) > 3 else '0'], cwd=HERE, env=env))
