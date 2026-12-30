"""先预热，再把一份题里要用大模型的部分跑完并存进缓存。用法：python tools/run_model.py 考题 分钟 [条数]"""
import subprocess
import sys

py = sys.executable
subprocess.call([py, 'tools/warm.py', '34'])
sys.exit(subprocess.call([py, '-m', 'layout.exam', sys.argv[1], '--out', 'tmp/none', '--only-model', '--minutes', sys.argv[2],
                          '--limit', sys.argv[3] if len(sys.argv) > 3 else '0']))
