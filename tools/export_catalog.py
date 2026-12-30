"""把家具表、净宽和词表导出给网页用，两边同一份。写到 docs/catalog.js。"""
import json

from layout import catalog as C
from layout.places import FREE
from layout.unused import CUES, PATTERNS
from layout.words import WORDS

d = {'furniture': C.FURNITURE, 'beds': C.BEDS, 'sofas': C.SOFAS, 'tables': C.TABLES, 'no_back': C.NO_BACK, 'seated': C.SEATED,
     'families': C.FAMILIES, 'free': FREE, 'words': WORDS, 'walk': C.WALK, 'bed_head': C.BED_HEAD, 'door_front': C.DOOR_FRONT,
     'window_front': C.WINDOW_FRONT, 'sill': C.SILL, 'sides_free': C.SIDES_FREE, 'touch': C.TOUCH, 'near': C.NEAR,
     'near_door': C.NEAR_DOOR, 'far': C.FAR, 'beside_gap': C.BESIDE_GAP, 'head_zone': C.HEAD_ZONE, 'centre': C.CENTRE,
     'cues': CUES, 'notice': PATTERNS}
text = 'var CATALOG = ' + json.dumps(d, ensure_ascii=False) + ';\nif (typeof module === "object") module.exports = CATALOG;\n'
with open('docs/catalog.js', 'w', encoding='utf-8', newline='\n') as f:
    f.write(text)
print(len(text))
