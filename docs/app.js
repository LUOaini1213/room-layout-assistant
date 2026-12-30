(function () {
  'use strict';
  const E = Engine, T = window.THREE, $ = id => document.getElementById(id);
  E.init(CATALOG); Listen.init(CATALOG, E);
  const RULE_CN = { overlap: '不重叠', inside: '不出房间', door: '不挡门', window: '不挡窗', walk: '走得开' };
  const WALL_CN = { N: '北墙', S: '南墙', E: '东墙', W: '西墙' };
  const METHOD = { direct: '大模型直接摆', model_solver: '大模型听，求解器摆', words_rules: '写死的规则' };
  const S = { room: null, spec: null, items: [], wishes: [], locks: new Set(), sel: -1, example: null, method: null, note: null, seed: 1 };
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  /* ---------- 立体画面 ---------- */
  const view = $('view'), labels = $('labels');
  let sun, gl, scene, cam3, cam2, world, flat = false, groups = [], orbit = { a: 0.65, b: 0.85, r: 7, x: 0, z: 0 }, dirty = false;
  try {
    gl = new T.WebGLRenderer({ antialias: true });
    gl.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
    gl.shadowMap.enabled = true; gl.shadowMap.type = T.PCFSoftShadowMap;
    view.prepend(gl.domElement);
  } catch (e) { $('banner').hidden = false; $('banner').textContent = '这个浏览器打不开立体画面，左边的检查和说明仍然可用。'; }
  if (gl) {
    scene = new T.Scene(); scene.background = new T.Color(0xdfe7ea);
    cam3 = new T.PerspectiveCamera(38, 1, 0.1, 60); cam2 = new T.OrthographicCamera(-1, 1, 1, -1, 0.1, 60);
    scene.add(new T.HemisphereLight(0xffffff, 0xb9c2c4, 2.2));
    sun = new T.DirectionalLight(0xffffff, 1.7);
    sun.position.set(4, 9, 5); sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024); sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.02;
    Object.assign(sun.shadow.camera, { left: -7, right: 7, top: 7, bottom: -7, near: 1, far: 22 });
    scene.add(sun);
    world = new T.Group(); scene.add(world);
    new ResizeObserver(() => { fit(); draw(); }).observe(view);
  }
  const mats = {};
  const mat = (c, o) => mats[c + (o || '')] || (mats[c + (o || '')] = new T.MeshLambertMaterial({ color: c, transparent: !!o, opacity: o || 1, depthWrite: !o }));
  function box(g, w, h, d, x, y, z, c, o) {
    const b = new T.Mesh(new T.BoxGeometry(w, h, d), mat(c, o));
    b.position.set(x, y + h / 2, z); b.castShadow = !o; b.receiveShadow = !o; g.add(b); return b;
  }
  const COL = { wood: 0xb98a5a, dark: 0x8a6240, pale: 0xd9c4a0, cloth: 0x7e9cb5, sheet: 0xf3f5f6, sofa: 0x5f8f86, sofa2: 0x74a49b, metal: 0x4b565c, white: 0xe9edee, green: 0x4f8a4b, pot: 0xa9674a };

  /* 一件家具：局部坐标里背面朝 -z，宽沿 x */
  function model(p) {
    const g = new T.Group(), w = p.w, d = p.d, h = p.h, t = p.type, back = -d / 2;
    const leg = (x, z, hh, c) => box(g, .05, hh, .05, x, 0, z, c || COL.dark);
    const legs = (hh, c) => { for (const sx of [-1, 1]) for (const sz of [-1, 1]) leg(sx * (w / 2 - .06), sz * (d / 2 - .06), hh, c); };
    const chair = (z, turn, x) => { const c = new T.Group(); box(c, .42, .05, .42, 0, .43, 0, COL.pale); box(c, .42, .42, .05, 0, .45, .2, COL.pale); for (const sx of [-1, 1]) for (const sz of [-1, 1]) box(c, .04, .43, .04, sx * .17, 0, sz * .17, COL.metal); c.position.set(x || 0, 0, z); c.rotation.y = turn; g.add(c); };
    const doors = n => { for (let i = 1; i < n; i++) box(g, .012, h - .1, .012, -w / 2 + w * i / n, .05, d / 2, COL.dark); for (let i = 0; i < n; i++) box(g, .02, .16, .03, -w / 2 + w * (i + .5) / n + (i % 2 ? -1 : 1) * w / n * .38, h * .45, d / 2 + .01, COL.metal); };
    if (['bed_single', 'bed_double', 'bed_king', 'crib'].includes(t)) {
      box(g, w, .22, d, 0, .06, 0, COL.wood); box(g, w - .06, .2, d - .08, 0, .26, .02, COL.sheet);
      box(g, w - .02, .08, d * .62, 0, .42, d * .17, t === 'crib' ? 0xe5b98f : COL.cloth);
      box(g, w, t === 'crib' ? .9 : .95, .06, 0, 0, back + .03, COL.wood);
      const n = w > 1.2 ? 2 : 1; for (let i = 0; i < n; i++) box(g, Math.min(.6, w / n - .16), .1, .34, (i - (n - 1) / 2) * w / 2, .45, back + .28, 0xffffff);
      if (t === 'crib') for (const s of [-1, 1]) for (let i = 0; i <= 8; i++) box(g, .025, .8, .025, s * (w / 2 - .02), .1, back + .05 + i * (d - .1) / 8, COL.pale);
    } else if (t === 'bunk_bed') {
      for (const y of [.3, 1.25]) { box(g, w, .1, d, 0, y, 0, COL.wood); box(g, w - .08, .14, d - .1, 0, y + .1, 0, COL.sheet); box(g, w - .06, .05, d * .6, 0, y + .22, d * .15, COL.cloth); }
      legs(h, COL.wood);
      for (let i = 0; i < 5; i++) box(g, .02, .04, .35, w / 2 + .01, .3 + i * .28, d * .3, COL.dark);
    } else if (['wardrobe', 'storage', 'shoe_cabinet', 'fridge'].includes(t)) {
      box(g, w, h, d, 0, 0, 0, t === 'fridge' ? COL.white : t === 'wardrobe' ? COL.pale : COL.wood);
      if (t === 'fridge') { box(g, w, .015, .012, 0, h * .38, d / 2, COL.metal); box(g, .03, .5, .03, -w * .38, h * .5, d / 2 + .01, COL.metal); } else doors(Math.max(2, Math.round(w / .5)));
    } else if (t === 'chest' || t === 'nightstand' || t === 'tv_stand') {
      box(g, w, h, d, 0, 0, 0, COL.wood);
      const n = t === 'chest' ? 4 : t === 'nightstand' ? 2 : 1;
      for (let i = 1; i < n; i++) box(g, w - .04, .012, .012, 0, h * i / n, d / 2, COL.dark);
      if (t === 'tv_stand') { box(g, Math.min(1.1, w * .9), .64, .05, 0, h + .06, -.05, 0x20282c); box(g, .3, .06, .2, 0, h, -.05, COL.metal); for (const s of [-1, 1]) box(g, .012, h - .06, .012, s * w / 6, .03, d / 2, COL.dark); }
      if (t === 'nightstand') { box(g, .12, .02, .12, 0, h, 0, COL.metal); box(g, .03, .2, .03, 0, h, 0, COL.metal); box(g, .2, .16, .2, 0, h + .18, 0, 0xf4e3b5); }
    } else if (t === 'desk' || t === 'dresser') {
      box(g, w, .04, d, 0, h - .04, 0, COL.wood); legs(h - .04, COL.metal);
      if (t === 'desk') { box(g, .5, .3, .03, 0, h + .08, back + .12, 0x20282c); box(g, .16, .08, .1, 0, h, back + .12, COL.metal); chair(d / 2 + .16, 0); }
      else { box(g, .5, .62, .03, 0, h + .05, back + .04, 0xbfd3dc); box(g, .38, .42, .34, 0, 0, d / 2 + .1, COL.cloth); }
    } else if (t === 'bookshelf') {
      box(g, w, h, .02, 0, 0, back + .01, COL.dark); for (const s of [-1, 1]) box(g, .03, h, d, s * (w / 2 - .015), 0, 0, COL.wood);
      const cs = [0xb0553f, 0x3f6d8f, 0xd0a13f, 0x5f8f86, 0x6e6a86];
      for (let i = 0; i <= 5; i++) { const y = Math.min(h - .03, i * h / 5); box(g, w, .03, d, 0, y, 0, COL.wood); if (i < 5) for (let k = 0; k * .06 < w * .8; k++) if ((k + i) % 7 !== 6) box(g, .045, .2 + ((k * 7 + i * 3) % 5) * .018, d * .7, -w / 2 + .07 + k * .06, y + .03, 0, cs[(k * 3 + i) % 5]); }
    } else if (['sofa_2', 'sofa_3', 'armchair'].includes(t)) {
      box(g, w, .3, d, 0, .08, 0, COL.sofa); box(g, w, .5, .2, 0, .3, back + .1, COL.sofa);
      for (const s of [-1, 1]) box(g, .16, .52, d, s * (w / 2 - .08), .08, 0, COL.sofa);
      const n = t === 'armchair' ? 1 : t === 'sofa_2' ? 2 : 3, cw = (w - .34) / n;
      for (let i = 0; i < n; i++) { box(g, cw - .02, .12, d - .26, -w / 2 + .17 + cw * (i + .5), .38, .1, COL.sofa2); box(g, cw - .04, .34, .12, -w / 2 + .17 + cw * (i + .5), .46, back + .25, COL.sofa2); }
    } else if (t === 'coffee_table' || t === 'side_table') { box(g, w, .04, d, 0, h - .04, 0, COL.wood); box(g, w * .86, .02, d * .8, 0, h * .35, 0, COL.pale); legs(h - .04); }
    else if (t.startsWith('dining')) {
      box(g, w, .04, d, 0, h - .04, 0, COL.wood); legs(h - .04);
      const n = t === 'dining_table_6' ? 3 : t === 'dining_table_4' ? 2 : 1;
      for (let i = 0; i < n; i++) { const x = -w / 2 + w * (i + .5) / n; chair(d / 2 + .1, 0, x); chair(-d / 2 - .1, Math.PI, x); }
    } else if (t === 'piano') { box(g, w, h, d * .5, 0, 0, back + d * .25, 0x2b2422); box(g, w, .12, d * .5, 0, .62, d * .22, 0x2b2422); box(g, w - .12, .02, .14, 0, .74, d * .36, 0xffffff); box(g, .8, .45, .32, 0, 0, d / 2 + .28, 0x2b2422); }
    else if (t === 'plant') { box(g, .26, .3, .26, 0, 0, 0, COL.pot); for (let i = 0; i < 9; i++) { const l = new T.Mesh(new T.IcosahedronGeometry(.13 + (i % 3) * .02, 0), mat(i % 2 ? COL.green : 0x67a05e)); l.position.set(Math.cos(i * 2.4) * .11, .48 + i * .07, Math.sin(i * 2.4) * .11); l.castShadow = true; g.add(l); } }
    else { box(g, w, h, d, 0, 0, 0, 0xa7a39b); }
    return g;
  }
  const TURN = { N: 0, W: Math.PI / 2, S: Math.PI, E: -Math.PI / 2 };
  const px = c => c * .05 - S.room.W * .025, pz = c => S.room.D * .025 - c * .05;   /* 格子换成画面坐标，房间中心在原点，北在 -z */
  function patch(r, colour, op, y) {
    const b = new T.Mesh(new T.PlaneGeometry((r[2] - r[0]) * .05, (r[3] - r[1]) * .05), new T.MeshBasicMaterial({ color: colour, transparent: true, opacity: op, depthWrite: false }));
    b.rotation.x = -Math.PI / 2; b.position.set(px((r[0] + r[2]) / 2), y || .012, pz((r[1] + r[3]) / 2)); return b;
  }
  const grow = (s, side) => ({ N: [s[0], s[1], s[2], s[3] + 1.6], S: [s[0], s[1] - 1.6, s[2], s[3]], E: [s[0], s[1], s[2] + 1.6, s[3]], W: [s[0] - 1.6, s[1], s[2], s[3]] })[side];
  let walls = [], plan = null;
  function buildRoom() {
    if (!gl) return;
    for (const o of [...world.children]) { world.remove(o); o.traverse(x => x.geometry && x.geometry.dispose()); }
    walls = []; groups = []; plan = new T.Group(); world.add(plan);
    const R = S.room, H = 2.4;
    /* 站在看得见窗和门的那一侧 */
    orbit.b = .82;
    orbit.a = [.65, .65 + Math.PI / 2, .65 + Math.PI, .65 - Math.PI / 2].map(a => {
      const face = { N: Math.cos(a), S: -Math.cos(a), W: Math.sin(a), E: -Math.sin(a) };
      return [a, R.windows.reduce((s, o) => s + 2 * (face[o.wall] > 0), 0) + R.doors.reduce((s, o) => s + (face[o.wall] > 0), 0) + (a === .65 ? .5 : 0)];
    }).sort((x, y) => y[1] - x[1])[0][0];
    const floor = new T.Mesh(new T.BoxGeometry(R.W * .05, .06, R.D * .05), mat(0xd3cabb)); floor.position.y = -.03; floor.receiveShadow = true; world.add(floor);
    const pts = [];
    for (let x = 10; x < R.W; x += 10) pts.push(px(x), .004, pz(0), px(x), .004, pz(R.D));
    for (let y = 10; y < R.D; y += 10) pts.push(px(0), .004, pz(y), px(R.W), .004, pz(y));
    const lg = new T.BufferGeometry(); lg.setAttribute('position', new T.Float32BufferAttribute(pts, 3));
    world.add(new T.LineSegments(lg, new T.LineBasicMaterial({ color: 0x8b8474, transparent: true, opacity: .28 })));
    if (R.notch) { const n = R.notch, g = new T.Group(); box(g, (n[2] - n[0]) * .05, H, (n[3] - n[1]) * .05, px((n[0] + n[2]) / 2), 0, pz((n[1] + n[3]) / 2), 0xc6ced1, .55); world.add(g); }
    for (const seg of R.segments) {
      const [side, line, lo, hi] = seg, ns = 'NS'.includes(side), g = new T.Group();
      const holes = R.windows.map(o => [o, 'w']).concat(R.doors.map(o => [o, 'd'])).filter(([o]) => o.wall === side && o.line === line && o.a >= lo && o.b <= hi).sort((p, q) => p[0].a - q[0].a);
      const piece = (a, b, y0, y1, c, op) => { if (b - a < .01 || y1 - y0 < .01) return; const L = (b - a) * .05, mid = (a + b) / 2, off = { N: -.04, S: .04, W: -.04, E: .04 }[side];
        if (ns) box(g, L, y1 - y0, .08, px(mid), y0, pz(line) + off, c, op); else box(g, .08, y1 - y0, L, px(line) + off, y0, pz(mid), c, op); };
      let at = lo;
      for (const [o, k] of holes) {
        piece(at, o.a, 0, H, 0xf2f4f3);
        const top = k === 'd' ? 2.05 : Math.max(2.1, o.sill + .6);
        if (k === 'w') { piece(o.a, o.b, 0, o.sill, 0xf2f4f3); piece(o.a, o.b, o.sill, top, 0x9cc6da, .4); }
        else if (o.swing === 'slide') piece(o.a, o.b, 0, top, 0x9cc6da, .35);
        piece(o.a, o.b, top, H, 0xf2f4f3); at = o.b;
      }
      piece(at, hi, 0, H, 0xf2f4f3);
      g.traverse(x => { x.castShadow = false; });
      for (const [o, k] of holes) {              /* 平面图里窗画蓝线、门画缺口；立体画面里墙被藏起来时也看得到窗在哪 */
        const s = R.strip(o, 0), b = k === 'w' ? patch(grow(s, side), 0x2f86b8, 1, 3) : patch(grow(s, side), 0xdfe7ea, 1, 3), c = k === 'w' && patch(grow(s, side), 0x2f86b8, .9, .014);
        plan.add(b); if (c) world.add(c);
      }
      g.userData = { out: { N: [0, -1], S: [0, 1], W: [-1, 0], E: [1, 0] }[side], x: ns ? 0 : px(line), z: ns ? pz(line) : 0 };
      walls.push(g); world.add(g);
    }
    for (const o of R.doors) {
      const z = patch(R.doorZone(o), 0x1c5d99, .13, .008); world.add(z);
      if (o.swing === 'slide') continue;
      const w = (o.b - o.a) * .05, leaf = new T.Group(), inw = o.swing === 'in' ? 1 : -1;
      box(leaf, .04, 2.02, w, 0, 0, -w / 2 * 1, 0x9c7650);
      const p = R.strip(o, 0);
      leaf.position.set(px(p[0]), 0, pz(p[1]));
      leaf.rotation.y = { S: 0, N: Math.PI, W: -Math.PI / 2, E: Math.PI / 2 }[o.wall] + (inw < 0 ? Math.PI : 0);
      world.add(leaf);
      const arc = new T.EllipseCurve(0, 0, w, w, 0, Math.PI / 2).getPoints(20).map(q => new T.Vector3(q.x, .02, -q.y));
      const ln = new T.Line(new T.BufferGeometry().setFromPoints(arc), new T.LineBasicMaterial({ color: 0x1c5d99 }));
      ln.position.copy(leaf.position); ln.rotation.y = leaf.rotation.y;
      if (o.wall === 'N' || o.wall === 'W') ln.scale.x = -1;
      if (inw > 0) world.add(ln);
    }
    sun.position.set(6 * Math.sin(orbit.a - .5), 9, 6 * Math.cos(orbit.a - .5));
    fit();
  }
  let extras = null;
  function buildItems(bad) {
    if (!gl) return;
    for (const g of groups) { world.remove(g); g.traverse(x => x.geometry && x.geometry.dispose()); }
    groups = S.items.map((p, i) => { const g = model(p); g.userData.i = i; world.add(g); return g; });
    placeItems(bad);
  }
  function placeItems(bad) {
    if (!gl) return;
    if (extras) world.remove(extras);
    extras = new T.Group(); world.add(extras);
    S.items.forEach((p, i) => {
      const r = E.rect(p), g = groups[i];
      g.position.set(px((r[0] + r[2]) / 2), 0, pz((r[1] + r[3]) / 2)); g.rotation.y = TURN[p.back];
      if (bad && bad.who.includes(i)) extras.add(patch([r[0] - 1, r[1] - 1, r[2] + 1, r[3] + 1], 0xd0452f, .55, .016));
      if (i === S.sel) {
        extras.add(patch([r[0] - 1, r[1] - 1, r[2] + 1, r[3] + 1], 0x1c5d99, .45, .018));
        for (const o of E.zones(p.type, r, p.back)) for (const z of o) extras.add(patch(z, 0x1c5d99, .16, .02));
      }
    });
    draw();
  }
  function fit() {
    if (!gl || !S.room) return;
    const w = view.clientWidth, h = view.clientHeight, W = S.room.W * .05, D = S.room.D * .05;
    if (!w || !h) return;
    gl.setSize(w, h, false); cam3.aspect = w / h; cam3.updateProjectionMatrix();
    const s = Math.max((W + 1) / w, (D + 1) / h) / 2;
    Object.assign(cam2, { left: -w * s, right: w * s, top: h * s, bottom: -h * s }); cam2.position.set(0, 20, 0); cam2.up.set(0, 0, -1); cam2.lookAt(0, 0, 0); cam2.updateProjectionMatrix();
    const v = 38 * Math.PI / 360, hv = Math.atan(Math.tan(v) * w / h);
    orbit.r = Math.hypot(W, D) / 2 * (w < h ? 1.12 : 1.08) / Math.tan(Math.min(v, hv)) + .9;
  }
  function draw() { if (gl && !dirty) { dirty = true; requestAnimationFrame(paint); } }
  function paint() {
    dirty = false;
    const c = orbit, cam = flat ? cam2 : cam3;
    if (!flat) { cam3.position.set(c.r * Math.sin(c.b) * Math.sin(c.a), c.r * Math.cos(c.b), c.r * Math.sin(c.b) * Math.cos(c.a)); cam3.lookAt(0, .45, 0); }
    for (const g of walls) { const u = g.userData; g.visible = flat || (cam3.position.x - u.x) * u.out[0] + (cam3.position.z - u.z) * u.out[1] < .2; }
    plan.visible = flat; sun.castShadow = !flat;
    gl.render(scene, cam);
    labels.textContent = '';
    const put = (x, y, z, text, cls) => { const v = new T.Vector3(x, y, z).project(cam), s = el('span', cls, text); s.style.left = (v.x + 1) * 50 + '%'; s.style.top = (1 - v.y) * 50 + '%'; labels.append(s); };
    S.items.forEach((p, i) => { const g = groups[i]; if (g) put(g.position.x, flat ? p.h : p.h + .22, g.position.z, (S.locks.has(i) ? '已锁 ' : '') + p.label, i === S.sel ? 'sel' : S.bad && S.bad.who.includes(i) ? 'bad' : ''); });
    const W = S.room.W, D = S.room.D;
    const near = !flat && cam3.position.z < 0, side = !flat && cam3.position.x < 0;
    put(0, 0, (near ? pz(D) - .3 : pz(0) + .3), E.m(W) + ' 米', 'size'); put(side ? px(0) - .35 : px(W) + .35, 0, 0, E.m(D) + ' 米', 'size'); if (flat) put(px(W) + .3, 0, pz(D) - .2, '北 ↑', 'size');
  }

  /* ---------- 拖动和转视角 ---------- */
  const fingers = new Map(); let drag = null, pinch = 0;
  const ray = gl && new T.Raycaster();
  function floorAt(e) {
    const b = view.getBoundingClientRect(), v = new T.Vector2((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2);
    ray.setFromCamera(v, flat ? cam2 : cam3);
    const t = -ray.ray.origin.y / ray.ray.direction.y;
    return { x: (ray.ray.origin.x + ray.ray.direction.x * t) / .05 + S.room.W / 2, y: S.room.D / 2 - (ray.ray.origin.z + ray.ray.direction.z * t) / .05 };
  }
  if (gl) {
    const cv = gl.domElement;
    cv.addEventListener('pointerdown', e => {
      cv.setPointerCapture(e.pointerId); fingers.set(e.pointerId, e);
      if (fingers.size === 2) { drag = null; const [a, b] = [...fingers.values()]; pinch = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY); return; }
      const f = floorAt(e), h = ray.intersectObjects(groups, true)[0];
      let g = h && h.object; while (g && g.userData.i == null) g = g.parent;
      if (g) { const i = g.userData.i, r = E.rect(S.items[i]); drag = { i, dx: f.x - r[0], dy: f.y - r[1], moved: false }; select(i); }
      else { drag = { orbit: true, x: e.clientX, y: e.clientY }; select(-1); }
    });
    cv.addEventListener('pointermove', e => {
      if (!fingers.has(e.pointerId)) return;
      fingers.set(e.pointerId, e);
      if (fingers.size === 2) { const [a, b] = [...fingers.values()], d = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY); orbit.r = clamp(orbit.r * pinch / d, 3, 20); pinch = d; draw(); return; }
      if (!drag) return;
      if (drag.orbit) { if (flat) return; orbit.a -= (e.clientX - drag.x) * .008; orbit.b = clamp(orbit.b - (e.clientY - drag.y) * .006, .12, 1.4); drag.x = e.clientX; drag.y = e.clientY; draw(); return; }
      const f = floorAt(e), p = S.items[drag.i], r = E.rect(p), w = r[2] - r[0], d = r[3] - r[1];
      let x = clamp(Math.round(f.x - drag.dx), 0, S.room.W - w), y = clamp(Math.round(f.y - drag.dy), 0, S.room.D - d);
      if (x < 3) x = 0; if (S.room.W - w - x < 3) x = S.room.W - w; if (y < 3) y = 0; if (S.room.D - d - y < 3) y = S.room.D - d;
      if (x === r[0] && y === r[1]) return;
      p.x = E.m(x); p.y = E.m(y);
      if (!drag.moved) { drag.moved = true; S.locks.add(drag.i); mine(); }
      check(); placeItems(S.bad);
    });
    const up = e => { fingers.delete(e.pointerId); if (drag && drag.moved) { S.note = null; panel(); } drag = null; };
    cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
    cv.addEventListener('wheel', e => { e.preventDefault(); if (flat) return; orbit.r = clamp(orbit.r * (e.deltaY > 0 ? 1.08 : .93), 3, 20); draw(); }, { passive: false });
  }
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  /* ---------- 左边 ---------- */
  function check() {
    S.bad = E.hard(S.room, S.items);
    S.done = S.wishes.map(w => S.items.length > 0 && E.wishOk(S.room, S.items, w));
    ticks();
  }
  const itemName = w => { const i = w.item ? E.pick(S.items, w.item) : []; return i.length ? S.items[i[0]].name : (w.item === 'other' && (S.spec.furniture.find(f => f.type === 'other') || {}).name) || undefined; };
  function ticks() {
    const a = $('wishes'), b = $('rules'), none = !S.items.length;
    a.textContent = ''; b.textContent = '';
    const m = S.example && S.method && S.example.methods[S.method], left = m ? m.unused : S.spec.unused || [];
    $('wishTitle').textContent = S.example ? '你的要求（照标准答案列）' : '听到的要求';
    if (!S.wishes.length) a.append(el('li', 'none', S.example ? '没有额外要求' : '没听到额外要求'));
    S.wishes.forEach((w, i) => a.append(el('li', none ? 'none' : S.done[i] ? 'yes' : 'no', E.wishText(w, itemName(w)))));
    for (const x of left) a.append(el('li', 'ask', `没用上：「${x.text}」`));
    for (const k of E.RULES) { const li = el('li', none ? 'none' : S.bad[k].length ? 'no' : 'yes', RULE_CN[k]); b.append(li); }
  }
  function panel() {
    ticks();
    const ul = $('items'); ul.textContent = '';
    S.items.forEach((p, i) => {
      const li = el('li', i === S.sel ? 'on' : ''), n = el('button', 'n', p.label), L = el('button', 'b', S.locks.has(i) ? '已锁' : '锁住'), x = el('button', 'b', '拿走');
      n.type = L.type = x.type = 'button'; n.append(el('small', '', `${p.w} × ${p.d} 米`)); L.setAttribute('aria-pressed', S.locks.has(i)); L.setAttribute('aria-label', (S.locks.has(i) ? '放开' : '锁住') + p.label); x.setAttribute('aria-label', '拿走' + p.label);
      n.onclick = () => select(i); L.onclick = () => lock(i); x.onclick = () => drop(i);
      li.append(n, L, x); ul.append(li);
    });
    const on = S.sel >= 0; $('turn').disabled = $('lock').disabled = !on; $('lock').textContent = on && S.locks.has(S.sel) ? '放开' : '锁住';
    const m = S.example && S.method && S.example.methods[S.method], box = $('say'); box.textContent = '';
    $('sayTitle').textContent = !S.items.length ? '说明' : S.method === 'direct' ? '程序检查的结果' : '为什么这样摆';
    for (const s of S.note || (m && m.say) || live()) box.append(el('p', '', s));
    const bn = $('banner'); if (gl) { bn.hidden = !!S.items.length; bn.textContent = m && !S.items.length ? '这种做法的回答是：摆不下。' : S.items.length ? '' : '还没有家具。'; }
    document.querySelectorAll('#tabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.m === S.method));
  }
  function live() {
    const out = [], n = S.done.filter(Boolean).length, bad = E.RULES.flatMap(k => S.bad[k]);
    if (!S.items.length) return out;
    if (bad.length) out.push('这样摆有问题：' + [...new Set(bad)].slice(0, 4).join('；') + '。');
    if (!S.example && (S.spec.unused || []).length) out.push(leftText());
    out.push(!S.wishes.length ? '没听到额外要求。' : `${S.example ? '左边' : '听到的'} ${S.wishes.length} 条要求做到了 ${n} 条。`);
    S.wishes.forEach((w, i) => { if (!S.done[i]) out.push('没做到：' + E.wishText(w, itemName(w)) + '。'); });
    if (!bad.length) for (const [i, got] of E.shallow(S.room, S.items)) out.push(`${S.items[i].label}跟前要空出的地方，人只能踏进去 ${got} 米，用起来会挤。`);
    return out;
  }
  const leftText = () => '话里这几处没用上，请看一眼是不是听漏了：' + S.spec.unused.map(x => `「${x.text}」`).join('；') + '。换个说法再试一次，比如把「衣柜跟床隔开」说成「衣柜离床远一点」。';
  function select(i) { S.sel = i; panel(); placeItems(S.bad); }
  function lock(i) { S.locks.has(i) ? S.locks.delete(i) : S.locks.add(i); panel(); draw(); }
  function mine() { S.method = null; S.note = null; }
  function reindex(gone) { S.locks = new Set([...S.locks].filter(i => i !== gone).map(i => i > gone ? i - 1 : i)); S.sel = -1; }
  function relabel() {
    const n = {}, k = {}; S.items.forEach(p => { n[p.type] = (n[p.type] || 0) + 1; });
    S.items.forEach(p => { k[p.type] = (k[p.type] || 0) + 1; p.n = k[p.type]; p.name = E.nameOf(p); p.label = n[p.type] > 1 ? p.name + p.n : p.name; });
  }
  function drop(i) { S.items.splice(i, 1); reindex(i); relabel(); mine(); check(); buildItems(S.bad); panel(); }

  /* 主要那件为什么放这边：换到别的墙再试，看会丢掉哪条 */
  function why() {
    const items = S.items, order = [t => CATALOG.beds.includes(t), t => t.startsWith('sofa'), () => true];
    let i = -1; for (const f of order) if (i < 0) i = items.findIndex(p => f(p.type) && !CATALOG.no_back.includes(p.type));
    if (i < 0) return [];
    const me = items[i], r = E.rect(me), part = CATALOG.beds.includes(me.type) ? '床头' : '背面', bits = [], same = [];
    const asked = S.wishes.find((w, k) => S.done[k] && w.kind === 'against_wall' && w.wall && w.wall !== 'any' && E.pick(items, w.item).includes(i) && [].concat(w.wall).length === 1);
    if (asked) return [`${me.label}${part}靠${WALL_CN[me.back]}，是照你说的放的。`];
    const bare = items.map(({ x, y, back, ...o }) => o), kept = S.wishes.filter((w, k) => S.done[k]);
    for (const b of E.WALLS) if (b !== me.back) {
      const got = E.arrange(S.room, bare, kept, { ms: 160, only: { i, back: b }, keep: keep(i) });      /* 只比现在做到的那几条 */
      if (!got) { bits.push(`换到${WALL_CN[b]}没试出摆法`); continue; }
      const lost = kept.find((w, k) => !got.done[k]);
      if (lost) bits.push(`换到${WALL_CN[b]}，没试出能保住「${E.wishText(lost, itemName(lost))}」的摆法`); else same.push(WALL_CN[b]);
    }
    const at = S.room.wallGap(r, me.back)[0] <= 1 ? `靠${WALL_CN[me.back]}` : `朝${E.DIR[E.OPP[me.back]]}`;
    return [`${me.label}${part}${at}` + (bits.length ? '，因为' + bits.join('；') : '') + (same.length ? (bits.length ? '；' : '。') + `靠${same.join('、')}也行，这里选了更顺手的一种` : '') + '。'];
  }
  const keep = skip => Object.fromEntries([...S.locks].filter(i => i !== skip).map(i => [i, S.items[i]]));

  function search(list, first) {
    const got = E.arrange(S.room, list, S.wishes, { seed: S.seed++, keep: first ? {} : keep(-1) });
    if (!got) return null;
    S.items = got.items; check(); return got;
  }
  $('again').onclick = () => {
    if (!S.items.length) return;
    const got = search(S.items.map(({ x, y, back, ...o }) => o), false);
    mine();
    if (!got) { S.note = [S.locks.size ? '锁住的家具不动的话，没试出能摆下的办法。放开一件再试试。' : '试了几百次都没摆下，多半是东西太多。网页里的搜索不能证明真的摆不下。']; panel(); return; }
    S.note = live().concat(S.locks.size === S.items.length ? [] : why()); buildItems(S.bad); panel();
  };
  $('turn').onclick = () => { const p = S.items[S.sel]; p.back = { N: 'E', E: 'S', S: 'W', W: 'N' }[p.back]; const r = E.rect(p); p.x = E.m(clamp(r[0], 0, S.room.W - (r[2] - r[0]))); p.y = E.m(clamp(r[1], 0, S.room.D - (r[3] - r[1]))); S.locks.add(S.sel); mine(); check(); placeItems(S.bad); panel(); };
  $('lock').onclick = () => lock(S.sel);
  $('mode').onclick = () => { flat = !flat; $('mode').textContent = flat ? '看立体画面' : '看平面图'; draw(); };
  $('save').onclick = () => { if (!S.items.length) return; const a = el('a'); a.href = URL.createObjectURL(new Blob([E.dxf(S.room.spec, S.items).replace(/\n/g, '\r\n')], { type: 'application/dxf' })); a.download = '房间平面图.dxf'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); };
  for (const [k, v] of Object.entries(CATALOG.furniture)) if (k !== 'other') { const o = el('option', '', `${v[0]}（${v[1]} × ${v[2]} 米）`); o.value = k; $('addType').append(o); }
  $('addBtn').onclick = () => {
    const extra = E.expand([{ type: $('addType').value }])[0], old = S.items.slice(), locks = new Set(S.locks);
    S.items.push(extra); relabel();
    for (const all of [true, false]) {           /* 先试着别动现有的，不行再一起重排 */
      const k = {}; old.forEach((p, i) => { if (all || locks.has(i)) k[i] = p; });
      const got = E.arrange(S.room, S.items.map(({ x, y, back, ...o }) => o), S.wishes, { seed: S.seed++, keep: k, ms: 500 });
      if (got) { S.items = got.items; mine(); check(); buildItems(S.bad); S.note = [`加了${extra.name}${all ? '，别的没动' : '，其他家具跟着挪了位置'}。`].concat(live()); panel(); return; }
    }
    S.items = old; relabel(); S.note = [`加不下${extra.name}了，没试出能放的位置。`]; panel();
  };

  /* ---------- 房间和例子 ---------- */
  function setRoom(spec) {
    S.room = new E.Room(spec); const d = spec.doors[0], w = (spec.windows || [])[0];
    $('rw').value = spec.w; $('rd').value = spec.d; $('doorWall').value = d.wall; $('doorAt').value = d.offset; $('winWall').value = w ? w.wall : ''; $('winW').value = w ? w.width : 1.5;
    $('roomSay').textContent = `${spec.w} × ${spec.d} 米，门在${spec.doors.map(x => WALL_CN[x.wall]).join('和')}，${w ? '窗在' + WALL_CN[w.wall] : '没有窗'}${spec.notch ? '，缺一个角' : ''}`;
  }
  function readRoom(text) {
    const said = Listen.roomSize(text), old = S.room.spec;
    if (said) { $('rw').value = said[0]; $('rd').value = said[1]; }
    const w = clamp(+$('rw').value || 3.6, 1.5, 9), d = clamp(+$('rd').value || 3, 1.5, 9), dw = $('doorWall').value, ww = $('winWall').value;
    const len = x => 'NS'.includes(x) ? w : d, at = clamp(+$('doorAt').value || 0, 0, len(dw) - .9), r2 = v => Math.round(v * 20) / 20;
    if (old.w === w && old.d === d && old.doors[0].wall === dw && old.doors[0].offset === at && ((old.windows || [])[0] || { wall: '' }).wall === ww && (!ww || old.windows[0].width === +$('winW').value)) return old;
    const spec = { w, d, doors: [{ wall: dw, offset: r2(at), width: .9, swing: 'in' }], windows: [] };
    if (ww) {
      const width = clamp(+$('winW').value || 1.5, .4, len(ww) - .3); let off = (len(ww) - width) / 2;
      if (ww === dw) off = at > len(ww) / 2 ? .1 : len(ww) - width - .1;
      spec.windows.push({ wall: ww, offset: r2(Math.max(0, off)), width: r2(width), sill: .9 });
    }
    return spec;
  }
  $('ask').onsubmit = e => {
    e.preventDefault();
    const text = $('text').value.trim(), spec = readRoom(text);
    setRoom(spec); S.example = null; document.querySelectorAll('#examples button').forEach(b => b.setAttribute('aria-pressed', false)); S.locks.clear(); S.sel = -1; mine(); tabs();
    S.spec = Listen.settle(S.room, Listen.listen(text)); S.spec.unused = Listen.unused(text, S.room, S.spec); S.wishes = S.spec.wishes; S.items = []; buildRoom();
    const list = E.expand(S.spec.furniture);
    if (!list.length) { check(); buildItems(S.bad); S.note = ['没听出要放什么家具。换个说法，比如「3.6 米乘 3 米的卧室，双人床，床头靠墙，窗边放书桌」。']; panel(); return; }
    const got = search(list, true), more = S.spec.unsupported.map(x => `这句没听懂，没有处理：「${x}」。`);
    if (!got) { check(); buildItems(S.bad); S.note = [`想放的是：${list.map(p => p.label).join('、')}。`, '试了几百次都没摆下，多半是东西太多或者太大。网页里的搜索不能证明真的摆不下。'].concat(S.spec.unused.length ? [leftText()] : [], more); panel(); return; }
    buildItems(S.bad); S.note = live().concat(why(), more); panel();
  };
  function tabs() {
    const t = $('tabs'); t.textContent = ''; if (!S.example) return;
    for (const m of Object.keys(METHOD)) { const x = S.example.methods[m], b = el('button'); b.type = 'button'; b.dataset.m = m; b.setAttribute('role', 'tab'); b.append(el('b', '', METHOD[m]), el('span', x.pass ? '' : 'no', x.short)); b.onclick = () => show(m); t.append(b); }
  }
  function show(m) {
    S.method = m; S.note = null; S.locks.clear(); S.sel = -1; S.items = S.example.methods[m].items.map(p => Object.assign({}, p)); check(); buildItems(S.bad); panel();
  }
  function open(ex) {
    S.example = ex; S.spec = { furniture: ex.furniture, unsupported: [], unused: [] }; S.wishes = ex.wishes; $('text').value = ex.text; setRoom(ex.room); buildRoom(); tabs(); show('model_solver');
    document.querySelectorAll('#examples button').forEach(b => b.setAttribute('aria-pressed', b.textContent === ex.name));
  }
  for (const ex of EXAMPLES) { const b = el('button', '', ex.name); b.type = 'button'; b.onclick = () => open(ex); $('examples').append(b); }
  $('score').textContent = `另有 ${SCORE.n} 道别人出的考题（出题和标准答案都由 AI 助手写），整题通过：` + Object.keys(METHOD).map(m => `${METHOD[m]} ${SCORE[m]} 道`).join('；') + '。「听漏了尺寸」是其中没过的一道，另外 6 个例子来自调试题。例子里的摆法是当时录好的，「没用上」的提醒是考完之后加的。';
  open(EXAMPLES[0]);
  window.__app = { S, orbit, draw };
})();
