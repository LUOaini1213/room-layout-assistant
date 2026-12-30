"""导出 DXF 平面图：房间、门窗、家具各一层，单位毫米。自己写文件，用 ezdxf 读回来核对。"""
from . import catalog as C
from .check import rect
from .room import Room


def _outline(room):
    n = room.notch
    W, D = room.W, room.D
    if not n:
        return [(0, 0), (W, 0), (W, D), (0, D)]
    x0, y0, x1, y1 = n
    if x1 == W and y1 == D:
        return [(0, 0), (W, 0), (W, y0), (x0, y0), (x0, D), (0, D)]
    if x0 == 0 and y1 == D:
        return [(0, 0), (W, 0), (W, D), (x1, D), (x1, y0), (0, y0)]
    if x1 == W and y0 == 0:
        return [(0, 0), (x0, 0), (x0, y1), (W, y1), (W, D), (0, D)]
    return [(x1, 0), (W, 0), (W, D), (0, D), (0, y1), (x1, y1)]


def dxf(spec, items):
    """返回 DXF 文本（R12，几乎所有制图软件都能开）。"""
    room = Room(spec)
    mm = C.CELL * 1000
    out = ['0', 'SECTION', '2', 'HEADER', '9', '$ACADVER', '1', 'AC1009', '9', '$INSUNITS', '70', '4', '0', 'ENDSEC',
           '0', 'SECTION', '2', 'TABLES', '0', 'TABLE', '2', 'LAYER', '70', '4']
    for name, colour in (('ROOM', 7), ('DOOR', 3), ('WINDOW', 5), ('FURNITURE', 1)):
        out += ['0', 'LAYER', '2', name, '70', '0', '62', str(colour), '6', 'CONTINUOUS']
    out += ['0', 'ENDTAB', '0', 'ENDSEC', '0', 'SECTION', '2', 'ENTITIES']

    def poly(layer, pts):
        out.extend(['0', 'POLYLINE', '8', layer, '66', '1', '70', '1', '10', '0', '20', '0', '30', '0'])
        for x, y in pts:
            out.extend(['0', 'VERTEX', '8', layer, '10', f'{x * mm:g}', '20', f'{y * mm:g}', '30', '0'])
        out.extend(['0', 'SEQEND', '8', layer])

    def box(layer, r):
        poly(layer, [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])])
    poly('ROOM', _outline(room))
    for layer, holes in (('DOOR', room.doors), ('WINDOW', room.windows)):
        for o in holes:
            r = room.strip(o, 0)
            out.extend(['0', 'LINE', '8', layer, '10', f'{r[0] * mm:g}', '20', f'{r[1] * mm:g}', '30', '0',
                        '11', f'{r[2] * mm:g}', '21', f'{r[3] * mm:g}', '31', '0'])
    for p in items:
        r = rect(p)
        box('FURNITURE', r)
        label = p['type'].upper() + (str(p.get('n')) if p.get('n', 1) > 1 else '')
        out.extend(['0', 'TEXT', '8', 'FURNITURE', '10', f'{(r[0] + 1) * mm:g}', '20', f'{(r[1] + 1) * mm:g}', '30', '0',
                    '40', '80', '1', label])
    return '\n'.join(out + ['0', 'ENDSEC', '0', 'EOF']) + '\n'


def read_back(path):
    """用 ezdxf 读回来，返回 (房间宽, 房间深, [每件家具的宽和深])，单位米。"""
    import ezdxf
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()

    def size(e):
        pts = [v.dxf.location for v in e.vertices]
        xs, ys = [p.x for p in pts], [p.y for p in pts]
        return round((max(xs) - min(xs)) / 1000, 3), round((max(ys) - min(ys)) / 1000, 3)
    room = [size(e) for e in msp.query('POLYLINE[layer=="ROOM"]')][0]
    return room[0], room[1], [size(e) for e in msp.query('POLYLINE[layer=="FURNITURE"]')]
