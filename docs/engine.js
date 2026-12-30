/* 网页里用的摆放程序。检查规则和 layout/check.py 逐条对应（tests/ 里两边互相核对）；
   摆放不是求解器，是「随机换顺序、一件件放、放很多遍取最好」的简单搜索，不能证明摆不下。 */
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make();
  else root.Engine = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const CELL = 0.05, WALLS = ['N', 'S', 'E', 'W'], OPP = { N: 'S', S: 'N', E: 'W', W: 'E' };
  const RULES = ['overlap', 'inside', 'door', 'window', 'walk'];
  let C = null;                                  // 家具表和常数，由 Python 导出，两边用同一份
  const u = m => Math.ceil(m / CELL - 1e-6), uf = m => Math.floor(m / CELL + 1e-6);
  const m = c => Math.round(c * 5) / 100;
  const hit = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
  const gap = (a, b) => Math.hypot(Math.max(a[0] - b[2], b[0] - a[2], 0), Math.max(a[1] - b[3], b[1] - a[3], 0));
  const isBed = t => C.beds.includes(t), isTable = t => C.tables.includes(t);
  const noBack = t => C.no_back.includes(t), seated = t => C.seated.includes(t);
  const family = t => { for (const f of C.families) if (f.includes(t)) return f[0]; return t; };
  const same = (a, b) => family(a) === family(b);

  function init(catalog) { C = catalog; }

  function nameOf(p) {
    if (p.type === 'other') return p.name || '其他';
    if (p.type === 'bed_double' && Math.abs(p.w - 1.5) > 0.01) return p.w + '米床';
    return C.furniture[p.type][0];
  }

  function expand(list) {
    const out = [], seen = {};
    for (const f of list) {
      const b = C.furniture[f.type];
      for (let i = 0; i < Math.max(1, f.count || 1); i++) {
        const it = { type: f.type, w: m(u(f.w || b[1])), d: m(u(f.d || b[2])), h: f.h || b[3] };
        if (f.type === 'other') it.name = f.name || '其他';
        seen[f.type] = (seen[f.type] || 0) + 1;
        it.n = seen[f.type];
        it.name = nameOf(it);
        out.push(it);
      }
    }
    for (const it of out) it.label = seen[it.type] > 1 ? it.name + it.n : it.name;
    return out;
  }

  class Room {
    constructor(s) {
      this.spec = s;
      this.W = uf(s.w); this.D = uf(s.d);
      this.notch = null;
      if (s.notch) {
        const nw = u(s.notch.w), nd = u(s.notch.d), c = s.notch.corner.toUpperCase();
        const x0 = c.includes('E') ? this.W - nw : 0, y0 = c.includes('N') ? this.D - nd : 0;
        this.notch = [x0, y0, x0 + nw, y0 + nd];
      }
      this.doors = (s.doors || []).map(o => this.opening(o));
      this.windows = (s.windows || []).map(o => this.opening(o));
      this.segments = this.walls();
    }
    touches(side) {
      const n = this.notch;
      return n && { S: n[1] === 0, N: n[3] === this.D, W: n[0] === 0, E: n[2] === this.W }[side];
    }
    opening(o) {
      const side = o.wall.toUpperCase(), ns = 'NS'.includes(side), len = ns ? this.W : this.D, w = u(o.width);
      const a = Math.max(0, Math.min(uf(o.offset), len - w));
      let line = { S: 0, W: 0, N: this.D, E: this.W }[side];
      if (this.touches(side)) {
        const n = this.notch, lo = ns ? n[0] : n[1], hi = ns ? n[2] : n[3];
        if (a >= lo && a + w <= hi) line = { S: n[3], N: n[1], W: n[2], E: n[0] }[side];
      }
      return { wall: side, a, b: a + w, line, swing: o.swing || 'in', sill: o.sill == null ? C.sill : o.sill };
    }
    walls() {
      const segs = [];
      for (const side of WALLS) {
        const ns = 'NS'.includes(side), len = ns ? this.W : this.D, line = { S: 0, W: 0, N: this.D, E: this.W }[side];
        if (!this.touches(side)) { segs.push([side, line, 0, len]); continue; }
        const n = this.notch, lo = ns ? n[0] : n[1], hi = ns ? n[2] : n[3];
        if (lo > 0) segs.push([side, line, 0, lo]);
        if (hi < len) segs.push([side, line, hi, len]);
        segs.push([side, { S: n[3], N: n[1], W: n[2], E: n[0] }[side], lo, hi]);
      }
      return segs;
    }
    inside(r) { return r[0] >= 0 && r[1] >= 0 && r[2] <= this.W && r[3] <= this.D && !(this.notch && hit(r, this.notch)); }
    strip(o, d) {
      return { S: [o.a, o.line, o.b, o.line + d], N: [o.a, o.line - d, o.b, o.line],
        W: [o.line, o.a, o.line + d, o.b], E: [o.line - d, o.a, o.line, o.b] }[o.wall];
    }
    doorZone(o) { return this.strip(o, o.swing === 'in' ? o.b - o.a : u(C.door_front)); }
    wallGap(r, side) {
      const ns = 'NS'.includes(side), lo = ns ? r[0] : r[1], hi = ns ? r[2] : r[3];
      const edge = { S: r[1], N: r[3], W: r[0], E: r[2] }[side];
      let best = [1e6, null];
      for (const g of this.segments) {
        if (g[0] !== side || 2 * (Math.min(hi, g[3]) - Math.max(lo, g[2])) < hi - lo) continue;
        const d = 'SW'.includes(side) ? edge - g[1] : g[1] - edge;
        if (d >= 0 && d < best[0]) best = [d, g];
      }
      return best;
    }
  }

  function rect(p) {
    let w = u(p.w), d = u(p.d);
    if ('EW'.includes(p.back)) [w, d] = [d, w];
    const x = Math.round(p.x / CELL), y = Math.round(p.y / CELL);
    return [x, y, x + w, y + d];
  }
  const grow = (r, s, d) => ({ N: [r[0], r[3], r[2], r[3] + d], S: [r[0], r[1] - d, r[2], r[1]],
    E: [r[2], r[1], r[2] + d, r[3]], W: [r[0] - d, r[1], r[0], r[3]] })[s];
  const flanks = b => 'NS'.includes(b) ? ['W', 'E'] : ['S', 'N'];
  function bedStrip(r, back, side, d) {
    const s = grow(r, side, d), cut = u(C.bed_head);
    if (back === 'N') s[3] -= cut; else if (back === 'S') s[1] += cut; else if (back === 'E') s[2] -= cut; else s[0] += cut;
    return s;
  }
  function zones(t, r, back) {
    const style = C.furniture[t][4], d = u(C.furniture[t][5]);
    if (style === 'front') return [[grow(r, OPP[back], d)]];
    if (style === 'side') return flanks(back).map(s => [bedStrip(r, back, s, d)]);
    if (style === 'both') return [[grow(r, back, d), grow(r, OPP[back], d)]];
    return [];
  }

  class Walk {
    constructor(room, bodies, p) {
      this.p = p; this.nx = room.W - p + 1; this.ny = room.D - p + 1;
      const nx = Math.max(0, this.nx), ny = Math.max(0, this.ny);
      const ok = this.ok = new Uint8Array(nx * ny).fill(1);
      for (const b of room.notch ? bodies.concat([room.notch]) : bodies)
        for (let y = Math.max(0, b[1] - p + 1); y < Math.min(ny, b[3]); y++)
          for (let x = Math.max(0, b[0] - p + 1); x < Math.min(nx, b[2]); x++) ok[y * nx + x] = 0;
      const seen = this.seen = new Int32Array(nx * ny).fill(-1);
      if (!room.doors.length || !nx || !ny) return;
      const todo = this.starts(room.doors[0]);
      for (const i of todo) seen[i] = 0;
      for (let q = 0; q < todo.length; q++) {
        const i = todo[q], x = i % nx, y = (i - x) / nx;
        for (const j of [x + 1 < nx ? i + 1 : -1, x ? i - 1 : -1, y + 1 < ny ? i + nx : -1, y ? i - nx : -1])
          if (j >= 0 && ok[j] && seen[j] < 0) { seen[j] = seen[i] + 1; todo.push(j); }
      }
    }
    starts(o) {
      const p = this.p, need = Math.min(p, o.b - o.a), out = [];
      for (let s = Math.max(0, o.a - p); s <= o.b; s++) {
        if (Math.min(o.b, s + p) - Math.max(o.a, s) < need) continue;
        const [x, y] = { S: [s, o.line], N: [s, o.line - p], W: [o.line, s], E: [o.line - p, s] }[o.wall];
        if (x >= 0 && y >= 0 && x < this.nx && y < this.ny && this.ok[y * this.nx + x]) out.push(y * this.nx + x);
      }
      return out;
    }
    reach(z) {
      for (let y = Math.max(0, z[1] - this.p + 1); y < Math.min(this.ny, z[3]); y++)
        for (let x = Math.max(0, z[0] - this.p + 1); x < Math.min(this.nx, z[2]); x++)
          if (this.seen[y * this.nx + x] >= 0) return true;
      return false;
    }
    deep(z) {
      let best = [0, 0];
      const p = this.p;
      this.seen.forEach((s, k) => {
        if (s < 0) return;
        const x = k % this.nx, y = (k - x) / this.nx, a = Math.min(x + p, z[2]) - Math.max(x, z[0]), b = Math.min(y + p, z[3]) - Math.max(y, z[1]);
        if (a <= 0 || b <= 0) return;
        const fa = [a / Math.min(p, z[2] - z[0]), a], fb = [b / Math.min(p, z[3] - z[1]), b], f = fa[0] < fb[0] || (fa[0] === fb[0] && a < b) ? fa : fb;
        if (f[0] > best[0] || (f[0] === best[0] && f[1] > best[1])) best = f;
      });
      return best;
    }
  }

  /* 空着、也走得到，但人连一半都站不进去的：[[编号, 能踏进去几米]]。只用来提醒，不算没过 */
  function shallow(room, items) {
    const bodies = items.map(rect), w = new Walk(room, bodies, u(C.walk)), out = [];
    items.forEach((p, i) => {
      let top = null;
      for (const o of freeZones(room, bodies, i, p)) {
        const d = o.map(z => w.deep(z)).sort((a, b) => a[0] - b[0] || a[1] - b[1])[0];
        if (!top || d[0] > top[0] || (d[0] === top[0] && d[1] > top[1])) top = d;
      }
      if (top && top[0] > 0 && top[0] < 0.5) out.push([i, m(top[1])]);
    });
    return out;
  }

  function freeZones(room, bodies, i, p) {
    return zones(p.type, bodies[i], p.back).filter(o => o.every(z => room.inside(z) && !bodies.some((b, j) => j !== i && hit(z, b))));
  }

  /* 五条硬规矩；返回每条的问题和有问题的家具编号 */
  function hard(room, items, walk) {
    const bodies = items.map(rect), bad = {}, who = new Set();
    for (const k of RULES) bad[k] = [];
    const say = (k, i, s) => { bad[k].push(s); who.add(i); };
    const L = items.map(p => p.label || nameOf(p));
    bodies.forEach((a, i) => {
      if (!room.inside(a)) say('inside', i, L[i] + '超出了房间');
      for (let j = 0; j < i; j++) if (hit(a, bodies[j])) { say('overlap', i, `${L[j]}和${L[i]}叠在一起`); who.add(j); }
      for (const o of room.doors) if (hit(a, room.doorZone(o))) say('door', i, L[i] + '挡住了门');
      for (const o of room.windows) if (items[i].h > o.sill + 1e-9 && hit(a, room.strip(o, u(C.window_front)))) say('window', i, L[i] + '挡住了窗');
    });
    const w = new Walk(room, bodies, u(walk || C.walk));
    items.forEach((p, i) => {
      if (C.furniture[p.type][4] === 'none') return;
      const free = freeZones(room, bodies, i, p);
      if (!free.length) say('overlap', i, L[i] + '面前要用的空地被占了');
      else if (!free.some(o => o.every(z => w.reach(z)))) say('walk', i, `走不到${L[i]}跟前`);
    });
    room.doors.slice(1).forEach((o, k) => { if (!w.starts(o).some(i => w.seen[i] >= 0)) bad.walk.push(`走不到第 ${k + 2} 扇门`); });
    bad.who = [...who];
    return bad;
  }
  const clean = bad => RULES.every(k => !bad[k].length);

  const look = p => seated(p.type) ? p.back : OPP[p.back];
  function ahead(r, s, t) {
    if ('NS'.includes(s)) return (s === 'N' ? t[1] >= r[3] : t[3] <= r[1]) &&
      2 * (Math.min(r[2], t[2]) - Math.max(r[0], t[0])) >= Math.min(r[2] - r[0], t[2] - t[0]);
    return (s === 'E' ? t[0] >= r[2] : t[2] <= r[0]) &&
      2 * (Math.min(r[3], t[3]) - Math.max(r[1], t[1])) >= Math.min(r[3] - r[1], t[3] - t[1]);
  }
  function facing(p, r, q, t) {
    const s = look(p);
    return ahead(r, s, t) && (q.type !== 'tv_stand' || OPP[q.back] === OPP[s]);
  }
  function besideHead(r, b, back) {
    let side, along, over;
    if ('NS'.includes(back)) {
      side = Math.max(b[0] - r[2], r[0] - b[2]); along = back === 'N' ? b[3] - r[1] : r[3] - b[1];
      over = Math.min(r[3], b[3]) - Math.max(r[1], b[1]);
    } else {
      side = Math.max(b[1] - r[3], r[1] - b[3]); along = back === 'E' ? b[2] - r[0] : r[2] - b[0];
      over = Math.min(r[2], b[2]) - Math.max(r[0], b[0]);
    }
    return side >= 0 && side <= u(C.beside_gap) && along > 0 && along <= u(C.head_zone) && over > 0;
  }

  function singleOk(room, w, p, r) {
    const k = w.kind, t = w.target, touch = u(C.touch), backs = noBack(p.type) ? WALLS : [p.back];
    if (k === 'against_wall' || k === 'not_against_wall') {
      const walls = !w.wall || w.wall === 'any' ? WALLS : [].concat(w.wall);
      const on = backs.some(s => walls.includes(s) && room.wallGap(r, s)[0] <= touch);
      return k === 'against_wall' ? on : !on;
    }
    if (k === 'in_corner') {
      const on = WALLS.filter(s => room.wallGap(r, s)[0] <= touch);
      return on.some(s => 'NS'.includes(s)) && on.some(s => 'EW'.includes(s));
    }
    if (k === 'centered') return backs.some(s => {
      const [g, seg] = room.wallGap(r, s), mid = 'NS'.includes(s) ? (r[0] + r[2]) / 2 : (r[1] + r[3]) / 2;
      return g <= touch && Math.abs(mid - (seg[2] + seg[3]) / 2) <= u(C.centre);
    });
    if (k === 'not_facing_door') return !room.doors.some(o => hit(r, room.strip(o, Math.max(room.W, room.D))));
    if (k === 'not_under_window') return !backs.some(s => {
      const [g, seg] = room.wallGap(r, s), lo = 'NS'.includes(s) ? r[0] : r[1], hi = 'NS'.includes(s) ? r[2] : r[3];
      return g <= touch && room.windows.some(o => o.wall === s && o.line === seg[1] && Math.min(hi, o.b) > Math.max(lo, o.a));
    });
    if ((t === 'window' || t === 'door') && ['near', 'far', 'facing'].includes(k)) {
      const holes = (t === 'window' ? room.windows : room.doors).map(o => room.strip(o, 0));
      if (k === 'near') return holes.some(h => gap(r, h) <= u(t === 'window' ? C.near : C.near_door));
      if (k === 'far') return holes.every(h => gap(r, h) >= u(C.far));
      return holes.some(h => ahead(r, look(p), h));
    }
    return null;
  }
  function pairOk(w, p, r, q, t) {
    if (w.kind === 'near') return gap(r, t) <= u(C.near);
    if (w.kind === 'far') return gap(r, t) >= u(C.far);
    if (w.kind === 'facing') return facing(p, r, q, t);
    if (w.kind === 'beside_head') return besideHead(r, t, q.back);
    return false;
  }
  function openArea(room, bodies, w, d) {
    const blocks = bodies.concat(room.doors.filter(o => o.swing === 'in').map(o => room.doorZone(o)), room.notch ? [room.notch] : []);
    const W = room.W + 1, g = new Int32Array(W * (room.D + 1));
    for (const b of blocks) for (let y = Math.max(0, b[1]); y < Math.min(room.D, b[3]); y++)
      for (let x = Math.max(0, b[0]); x < Math.min(room.W, b[2]); x++) g[(y + 1) * W + x + 1] = 1;
    for (let y = 1; y <= room.D; y++) for (let x = 1; x <= room.W; x++) g[y * W + x] += g[(y - 1) * W + x] + g[y * W + x - 1] - g[(y - 1) * W + x - 1];
    for (const [a, b] of [[w, d], [d, w]]) for (let y = 0; y + b <= room.D; y++) for (let x = 0; x + a <= room.W; x++)
      if (g[(y + b) * W + x + a] - g[y * W + x + a] - g[(y + b) * W + x] + g[y * W + x] === 0) return [x, y, x + a, y + b];
    return null;
  }
  function pick(items, kind) {
    const e = items.map((p, i) => i).filter(i => items[i].type === kind);
    if (e.length || !C.furniture[kind]) return e;
    return items.map((p, i) => i).filter(i => same(kind, items[i].type));
  }
  function wishOk(room, items, w) {
    const bodies = items.map(rect);
    if (w.kind === 'open_area') return !!openArea(room, bodies, u(w.w), u(w.d));
    if (w.kind === 'aisle') return !hard(room, items, w.min).walk.length;
    const mine = pick(items, w.item);
    if (!mine.length) return false;
    const rs = mine.map(i => {
      const p = items[i], r = bodies[i];
      if (w.kind === 'sides_free') {
        const need = u(w.min || C.sides_free);
        const free = flanks(p.back).filter(s => { const z = bedStrip(r, p.back, s, need); return room.inside(z) && !bodies.some((b, j) => j !== i && hit(z, b)); });
        return free.length >= (w.n || 2);
      }
      const one = singleOk(room, w, p, r);
      if (one !== null) return one;
      const o = pick(items, w.target).filter(j => j !== i).map(j => pairOk(w, p, r, items[j], bodies[j]));
      return o.length > 0 && (w.kind === 'far' ? o.every(Boolean) : o.some(Boolean));
    });
    return w.which === 'any' ? rs.some(Boolean) : rs.every(Boolean);
  }

  /* ---- 简单搜索 ---- */
  function places(room, it) {
    const w = u(it.w), d = u(it.d), out = [], free = C.free.includes(it.type);
    const add = (r, back) => {
      if (!room.inside(r) || room.doors.some(o => hit(r, room.doorZone(o)))) return;
      if (room.windows.some(o => it.h > o.sill + 1e-9 && hit(r, room.strip(o, u(C.window_front))))) return;
      const zs = zones(it.type, r, back);
      if (!zs.length) out.push({ r, back, zones: [], free });
      for (const z of zs) if (z.every(q => room.inside(q))) out.push({ r, back, zones: z, free });
    };
    const backs = isTable(it.type) || it.type === 'coffee_table' || it.type === 'side_table' ? ['N', 'E'] : WALLS;
    for (const back of backs) {
      const ns = 'NS'.includes(back), bw = ns ? w : d, bd = ns ? d : w;
      if (!free) {
        for (const [side, line, lo, hi] of room.segments) if (side === back)
          for (let a = lo; a <= hi - (ns ? bw : bd); a++) {
            const [x, y] = { S: [a, line], N: [a, line - bd], W: [line, a], E: [line - bw, a] }[side];
            add([x, y, x + bw, y + bd], back);
          }
        continue;
      }
      for (let x = 0; x <= room.W - bw; x += 2) for (let y = 0; y <= room.D - bd; y += 2) add([x, y, x + bw, y + bd], back);
      for (let x = 0; x <= room.W - bw; x += 2) add([x, room.D - bd, x + bw, room.D], back);
      for (let y = 0; y <= room.D - bd; y += 2) add([room.W - bw, y, room.W, y + bd], back);
    }
    for (const p of out) p.d = Object.assign({}, it, { x: m(p.r[0]), y: m(p.r[1]), back: p.back });
    return out;
  }
  function comfort(room, p, types) {
    const t = p.d.type, ok = (kind, target) => singleOk(room, { kind, target }, p.d, p.r) ? 1 : 0;
    let s = 0;
    if (isBed(t)) s += 4 * ok('not_facing_door') + 2 * ok('not_under_window') + ok('centered') + (room.doors[0] && room.doors[0].wall !== p.back ? 2 : 0);
    else if (['desk', 'dresser', 'plant', 'piano'].includes(t)) s += 3 * (room.windows.length ? ok('near', 'window') : 0) + ok('in_corner');
    else if (['wardrobe', 'bookshelf', 'storage', 'chest', 'fridge', 'other'].includes(t)) s += 3 * ok('in_corner');
    else if (t === 'shoe_cabinet') s += 5 * ok('near', 'door');
    else if (C.sofas.includes(t) || t === 'tv_stand') s += 3 * ok('against_wall') + 2 * ok('centered') + ok('not_facing_door') + (t === 'tv_stand' ? 2 * ok('not_under_window') : 0);
    if (p.zones.length && room.doors.length) {
      const a = room.strip(room.doors[0], 1), z = p.zones[0];
      s -= 0.6 * CELL * (Math.abs(z[0] + z[2] - a[0] - a[2]) + Math.abs(z[1] + z[3] - a[1] - a[3])) / 2;
    }
    return s;
  }
  function pairs(items) {
    const at = f => items.map((_, i) => i).filter(i => f(items[i].type)), beds = at(isBed), tv = at(t => t === 'tv_stand');
    let sofas = at(t => t === 'sofa_2' || t === 'sofa_3');
    if (!sofas.length) sofas = at(t => t === 'armchair');
    const mid = (p, q, a) => Math.abs(p.r[a] + p.r[a + 2] - q.r[a] - q.r[a + 2]) <= 6, out = [];
    items.forEach((it, i) => {
      if (it.type === 'nightstand' && beds.length) out.push([i, beds, 14, (p, q) => besideHead(p.r, q.r, q.back)]);
      if (it.type === 'coffee_table' && sofas.length) out.push([i, sofas.slice(0, 1), 12, (p, q) => {
        const a = 'NS'.includes(q.back) ? 0 : 1, g = gap(p.r, q.r);
        return ahead(q.r, OPP[q.back], p.r) && g >= 6 && g <= 10 && p.r[a + 2] - p.r[a] >= p.r[3 - a] - p.r[1 - a] && mid(p, q, a);
      }]);
      if (sofas.includes(i) && tv.length) {
        out.push([i, tv, 12, (p, q) => facing(p.d, p.r, q.d, q.r)]);
        out.push([i, tv, 6, (p, q) => facing(p.d, p.r, q.d, q.r) && mid(p, q, 'NS'.includes(q.back) ? 0 : 1)]);
      }
    });
    return out;
  }
  const clash = (p, q) => hit(p.r, q.r) || p.zones.some(z => hit(z, q.r)) || q.zones.some(z => hit(z, p.r));

  function randomer(seed) { return () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }; }

  /* items 是展开后的清单；keep[i] 是锁住的那件现在的样子。返回 {items, done, tries} 或 null */
  function arrange(room, items, wishes, opt) {
    opt = Object.assign({ ms: 700, tries: 400, seed: 7, keep: {} }, opt);
    const rnd = randomer(opt.seed), t0 = Date.now(), ps = pairs(items), types = items.map(i => i.type);
    const cand = items.map((it, i) => {
      if (opt.keep[i]) {
        const d = Object.assign({}, it, { x: opt.keep[i].x, y: opt.keep[i].y, back: opt.keep[i].back }), r = rect(d);
        const zs = zones(it.type, r, d.back);
        return (zs.length ? zs : [[]]).map(z => ({ r, back: d.back, zones: z, d, base: 0, one: [] }));
      }
      let c = places(room, it);
      if (opt.only && opt.only.i === i) c = c.filter(p => p.back === opt.only.back && room.wallGap(p.r, p.back)[0] <= 1);
      for (const p of c) { p.base = comfort(room, p, types); }
      return c;
    });
    if (cand.some(c => !c.length)) return null;
    const area = items.map(i => i.w * i.d), aboutOne = wishes.filter(w => w.item), rest = wishes.filter(w => !w.item);
    const names = w => i => items[i].type === w.item || (!types.includes(w.item) && same(w.item, items[i].type));
    cand.forEach((c, i) => {
      const mine = aboutOne.filter(w => names(w)(i));
      for (const p of c) for (const w of mine) {
        if (w.kind === 'sides_free') {               // 床边要留空的条，别的家具压上来就扣分
          p.soft = flanks(p.back).map(s => bedStrip(p.r, p.back, s, u(w.min || C.sides_free))).filter(z => room.inside(z));
          if (p.soft.length >= (w.n || 2)) p.base += 100;
          continue;
        }
        if (singleOk(room, w, p.d, p.r)) p.base += 100;
      }
    });
    let best = null, tries = 0;
    while (tries < opt.tries && Date.now() - t0 < opt.ms) {
      const heat = tries ? 0.3 + 0.7 * rnd() : 0;
      const order = items.map((_, i) => i).sort((a, b) => a - b).map(i => [opt.keep[i] ? -1e9 : -area[i] * (1 + heat * (rnd() - 0.5) * 3), i]).sort((a, b) => a[0] - b[0]).map(x => x[1]);
      tries++;
      const put = {};
      let good = true;
      for (const i of order) {
        let top = null, score = -1e9;
        for (const p of cand[i]) {
          let s = p.base + heat * 14 * rnd();
          if (s + 160 < score) continue;
          let bad = false;
          for (const j in put) if (clash(p, put[j])) { bad = true; break; }
          if (bad) continue;
          for (const [a, os, v, f] of ps) {
            if (a === i) { if (os.some(j => put[j] && f(p, put[j]))) s += v; }
            else if (put[a] && os.includes(i) && f(put[a], p)) s += v;
          }
          for (const j in put) {
            const q = put[j];
            if ((p.soft && p.soft.some(z => hit(z, q.r))) || (q.soft && q.soft.some(z => hit(z, p.r)))) s -= 100;
          }
          for (const w of aboutOne) {
            if (!w.target || w.target === 'window' || w.target === 'door') continue;
            const isItem = names(w)(i), isTarget = types[i] === w.target || (!types.includes(w.target) && same(w.target, types[i]));
            for (const j in put) {
              const q = put[j], jj = +j;
              if (isItem && (types[jj] === w.target || (!types.includes(w.target) && same(w.target, types[jj]))) && pairOk(w, p.d, p.r, q.d, q.r)) s += 100;
              else if (isTarget && names(w)(jj) && pairOk(w, q.d, q.r, p.d, p.r)) s += 100;
            }
          }
          if (s > score) { score = s; top = p; }
        }
        if (!top) { good = false; break; }
        put[i] = top;
      }
      if (!good) continue;
      const out = items.map((_, i) => put[i].d);
      if (!clean(hard(room, out))) continue;
      const done = wishes.map(w => wishOk(room, out, w));
      let v = 1000 * done.filter(Boolean).length;
      items.forEach((_, i) => { v += put[i].base % 100; });
      for (const [a, os, x, f] of ps) if (os.some(j => f(put[a], put[j]))) v += x;
      if (!best || v > best.v) best = { v, items: out.map(p => Object.assign({}, p)), done, tries };
      if (done.every(Boolean) && tries > 60 && Date.now() - t0 > opt.ms / 2) break;
    }
    if (best) best.tried = tries;
    return best;
  }

  /* ---- 说人话 ---- */
  const CN = { N: '北墙', S: '南墙', E: '东墙', W: '西墙' }, DIR = { N: '北', S: '南', E: '东', W: '西' };
  const cn = t => t === 'window' ? '窗' : t === 'door' ? '门' : C.furniture[t] ? C.furniture[t][0] : '房间';
  const wallText = w => !w || w === 'any' ? '墙' : [].concat(w).map(x => CN[x]).join('或');
  function wishText(w, name) {
    const a = name || cn(w.item), b = cn(w.target), h = isBed(w.item) ? '床头' : '';
    switch (w.kind) {
      case 'against_wall': return `${a}${h}靠${wallText(w.wall)}`;
      case 'not_against_wall': return `${a}${h}不靠${wallText(w.wall)}`;
      case 'in_corner': return `${a}放墙角`;
      case 'near': return `${a}靠近${b}`;
      case 'far': return `${a}离${b}远一点（至少 1.5 米）`;
      case 'facing': return `${a}对着${b}`;
      case 'not_facing_door': return `${a}不正对着门`;
      case 'not_under_window': return `${a}${h}不在窗下`;
      case 'beside_head': return `${a}放床头旁边`;
      case 'sides_free': return `${a}${(w.n || 2) === 2 ? '两边' : '一边'}留 ${w.min || C.sides_free} 米能下床`;
      case 'centered': return `${a}靠墙居中`;
      case 'open_area': return `留一块 ${w.w} × ${w.d} 米的空地`;
      case 'aisle': return `过道至少 ${w.min} 米`;
    }
    return w.kind;
  }

  /* ---- DXF：和 layout/export.py 写出来的一样 ---- */
  function dxf(spec, items) {
    const room = new Room(spec), mm = 50, W = room.W, D = room.D, n = room.notch;
    const g = v => String(+v.toFixed(3));
    let pts = [[0, 0], [W, 0], [W, D], [0, D]];
    if (n) {
      const [x0, y0, x1, y1] = n;
      if (x1 === W && y1 === D) pts = [[0, 0], [W, 0], [W, y0], [x0, y0], [x0, D], [0, D]];
      else if (x0 === 0 && y1 === D) pts = [[0, 0], [W, 0], [W, D], [x1, D], [x1, y0], [0, y0]];
      else if (x1 === W && y0 === 0) pts = [[0, 0], [x0, 0], [x0, y1], [W, y1], [W, D], [0, D]];
      else pts = [[x1, 0], [W, 0], [W, D], [0, D], [0, y1], [x1, y1]];
    }
    const out = ['0', 'SECTION', '2', 'HEADER', '9', '$ACADVER', '1', 'AC1009', '9', '$INSUNITS', '70', '4', '0', 'ENDSEC',
      '0', 'SECTION', '2', 'TABLES', '0', 'TABLE', '2', 'LAYER', '70', '4'];
    for (const [a, b] of [['ROOM', 7], ['DOOR', 3], ['WINDOW', 5], ['FURNITURE', 1]]) out.push('0', 'LAYER', '2', a, '70', '0', '62', String(b), '6', 'CONTINUOUS');
    out.push('0', 'ENDTAB', '0', 'ENDSEC', '0', 'SECTION', '2', 'ENTITIES');
    const poly = (layer, ps) => {
      out.push('0', 'POLYLINE', '8', layer, '66', '1', '70', '1', '10', '0', '20', '0', '30', '0');
      for (const [x, y] of ps) out.push('0', 'VERTEX', '8', layer, '10', g(x * mm), '20', g(y * mm), '30', '0');
      out.push('0', 'SEQEND', '8', layer);
    };
    poly('ROOM', pts);
    for (const [layer, hs] of [['DOOR', room.doors], ['WINDOW', room.windows]]) for (const o of hs) {
      const r = room.strip(o, 0);
      out.push('0', 'LINE', '8', layer, '10', g(r[0] * mm), '20', g(r[1] * mm), '30', '0', '11', g(r[2] * mm), '21', g(r[3] * mm), '31', '0');
    }
    for (const p of items) {
      const r = rect(p);
      poly('FURNITURE', [[r[0], r[1]], [r[2], r[1]], [r[2], r[3]], [r[0], r[3]]]);
      out.push('0', 'TEXT', '8', 'FURNITURE', '10', g((r[0] + 1) * mm), '20', g((r[1] + 1) * mm), '30', '0', '40', '80', '1', p.type.toUpperCase() + ((p.n || 1) > 1 ? p.n : ''));
    }
    return out.concat(['0', 'ENDSEC', '0', 'EOF']).join('\n') + '\n';
  }

  return { init, Room, rect, zones, freeZones, hard, shallow, clean, wishOk, wishText, expand, places, arrange, openArea, dxf, nameOf, pick,
    u, m, hit, gap, grow, OPP, RULES, DIR, WALLS, isBed, same, family, get C() { return C; } };
});
