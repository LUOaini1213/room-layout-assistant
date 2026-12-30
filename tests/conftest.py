import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)


@pytest.fixture(scope='session')
def dev():
    with open(os.path.join(HERE, 'data', 'dev.jsonl'), encoding='utf-8') as f:
        return [json.loads(x) for x in f]
