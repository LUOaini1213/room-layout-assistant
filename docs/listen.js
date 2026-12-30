/* 网页里听一句话用的是关键词表，不是大模型。规则和 layout/words.py 一一对应，词表是同一份。 */
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make();
  else root.Listen = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const DIGIT = { 零: 0, 一: 1, 二: 2, 两: 2, 俩: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 半: 5 };
  const NUM = '(?:\\d+(?:\\.\\d+)?|[零一二两三四五六七八九十]+(?:点[零一二三四五六七八九]+)?)';
  const LEN = `(?:${NUM}\\s*米\\s*[\\d一二两三四五六七八九半]?(?![\\d一二三四五六七八九]*\\s*[乘xX×*])|${NUM}\\s*(?:厘米|公分|cm|CM|m|M|mm|毫米))`;
  /* 件数：前面不能紧挨着小数点、「米」「宽」「乘」这些字，免得把「宽 3.1」「米八」听成 3 件、8 件 */
  const MEASURE = '(?:个|张|把|台|组|套|盆|只|架|件|条)';
  const COUNT = '(?<![\\d.点米宽长深乘xX×*零一二两三四五六七八九十])(?:\\d{1,2}|[一二两三四五六七八九十]+)';
  const NEG = '(?:不要|别|不能|不想|不可以|勿|避免|不可|不许|不)';
  let C = null, E = null;
  const has = (p, s) => new RegExp(p).test(s);
  const isBed = t => C.beds.includes(t);

  function number(s) {
    s = s.trim();
    if (/^\d+(\.\d+)?$/.test(s)) return parseFloat(s);
    const [whole, frac] = s.split('点');
    let v = 0;
    if (whole.includes('十')) {
      const [a, b] = whole.split('十');
      v = (a ? (DIGIT[a] ?? 1) : 1) * 10 + (b ? (DIGIT[b] ?? 0) : 0);
    } else for (const ch of whole) v = v * 10 + (DIGIT[ch] ?? 0);
    return v + (frac ? parseFloat('0.' + [...frac].map(c => DIGIT[c] ?? 0).join('')) : 0);
  }
  const r3 = v => Math.round(v * 1000) / 1000;
  function metres(s) {
    let t = s.match(new RegExp(`^\\s*(${NUM})\\s*米\\s*([\\d一二两三四五六七八九半]?)\\s*$`));
    if (t) return r3(number(t[1]) + (t[2] ? (/\d/.test(t[2]) ? +t[2] : DIGIT[t[2]]) / 10 : 0));
    t = s.match(new RegExp(`^\\s*(${NUM})\\s*(厘米|公分|cm|CM|m|M|mm|毫米)\\s*$`));
    if (!t) return null;
    return r3(number(t[1]) * { 厘米: .01, 公分: .01, cm: .01, m: 1, mm: .001, 毫米: .001 }[t[2].toLowerCase()]);
  }
  function lengths(text) {
    const out = (text.match(new RegExp(LEN, 'g')) || []).map(metres);
    for (const t of text.matchAll(new RegExp(`(${NUM})\\s*(?:米)?\\s*(?:乘以?|[xX×*])\\s*(${NUM})`, 'g'))) {
      const a = number(t[1]), b = number(t[2]), k = Math.max(a, b) > 20 ? .01 : 1;
      out.push(r3(a * k), r3(b * k));
    }
    return out.filter(Boolean);
  }
  function roomSize(text) {
    const t = text.match(new RegExp(`(${NUM})\\s*(米?)\\s*(?:乘以?|[xX×*])\\s*(${NUM})\\s*(米|厘米|公分)?`)) ||
      text.match(new RegExp(`长\\s*(${NUM})\\s*(米?)[，,\\s]*宽\\s*(${NUM})\\s*(米)?`));
    if (!t) return null;
    const a = number(t[1]), b = number(t[3]), k = Math.max(a, b) > 20 ? .01 : 1;
    return [Math.round(a * k * 100) / 100, Math.round(b * k * 100) / 100];
  }
  function mentions(text) {
    const used = new Array(text.length).fill(false), out = [];
    for (const [kind, pat] of C.words) for (const t of text.matchAll(new RegExp(pat, 'g'))) {
      const a = t.index, b = a + t[0].length;
      if (b > a && !used.slice(a, b).some(Boolean)) { out.push([a, b, kind]); used.fill(true, a, b); }
    }
    for (const t of text.matchAll(/床(?![垫单边尾上])/g)) if (!used[t.index]) out.push([t.index, t.index + 1, 'bed']);
    return out.sort((p, q) => p[0] - q[0] || p[1] - q[1]);
  }

  function listen(text) {
    const found = mentions(text), furn = new Map();
    for (let [a, b, kind] of found) {
      const before = text.slice(Math.max(0, a - 14), a).split(/[，。；、,;！!]|和|跟|再/).pop();
      let size = null, t = before.match(new RegExp(`(${LEN})\\s*(?:宽|长)?\\s*(?:的|大)?\\s*(?:小|双人|单人)?$`));
      if (t) size = metres(t[1]);
      t = before.match(/(?<![\d零一二两三四五六七八九十])米([五八])\s*(?:宽)?\s*的?$/);
      if (t && !size) size = 1 + DIGIT[t[1]] / 10;          /* 「米八大床」就是一米八 */
      if (kind === 'bed') {
        if (size) kind = size >= 1.75 ? 'bed_king' : size >= 1.3 ? 'bed_double' : 'bed_single';
        else if ([...furn.keys()].some(isBed)) continue;
        else if (text.slice(a, a + 2) === '床头' || a === 0) { if (found.some(f => isBed(f[2]))) continue; kind = 'bed_double'; }
        else kind = 'bed_double';
      }
      const plain = before.replace(new RegExp(`${LEN}\\s*(?:宽|长)?\\s*的?`, 'g'), '');
      t = plain.match(new RegExp(`(${COUNT}|一对|几)\\s*${MEASURE}?\\s*(?:单人|双人|小|大)*$`)) ||
        text.slice(b, b + 6).match(new RegExp(`^\\s*(?:(${COUNT}|一对)\\s*${MEASURE}|(俩))`));          /* 「床头柜两个」「书架俩」 */
      const said = t && (t[1] || t[2]), n = !t ? 1 : said === '一对' || said === '俩' ? 2 : said === '几' ? 1 : Math.trunc(number(said)) || 1;
      if (['沙发', '餐桌', '饭桌', '大床', '小床', '电视'].includes(text.slice(a, b)) && [...furn.keys()].some(k => k !== kind && E.same(k, kind))) continue;
      if (!furn.has(kind)) furn.set(kind, { type: kind, count: 1 });
      const f = furn.get(kind);
      f.count = Math.max(f.count, Math.min(n, 6));
      if (size && Math.abs(size - C.furniture[kind][1]) > 0.01 && size >= 0.3 && size <= 4) f.w = size;
    }
    for (const t of text.matchAll(new RegExp(`([\\u4e00-\\u9fa5]{2,4}?)(?:是|大概|大约)?长\\s*(${LEN})[，,\\s]*宽\\s*(${LEN})`, 'g')))
      if (!/房|室|厅|间/.test(t[1]) && !mentions(t[1]).length) furn.set('other', { type: 'other', count: 1, name: t[1], w: metres(t[2]), d: metres(t[3]) });
    const wishes = [], unsupported = [];
    let subject = null;
    for (let c of text.split(/[，。；;,！!？?\n]|而且|并且|然后|另外|(?<=[^\d\s])\s+(?=[^\d\s])/)) {
      c = (c || '').trim();
      if (!c) continue;
      const [got, s] = clause(c, subject, furn);
      subject = s;
      if (got === null) unsupported.push(c); else wishes.push(...got);
    }
    return { furniture: [...furn.values()], wishes, unsupported };
  }

  function wallOf(c) {
    const t = c.match(/([东南西北])(?:边|侧|面|头)?(?:的|那面|那堵)?(?:墙|边|侧|面)/);
    if (t) return { 东: 'E', 南: 'S', 西: 'W', 北: 'N' }[t[1]];
    if (/门(?:口)?(?:的)?(?:正)?对面/.test(c)) return 'opposite_door';
    if (/窗(?:户|子)?(?:的)?(?:正)?对面/.test(c)) return 'opposite_window';
    if (/窗(?:户|子)?(?:那|这|所在)?(?:一)?(?:面|边|侧)?(?:的)?墙/.test(c)) return 'window_wall';
    if (/左(?:手)?(?:边|侧|面)?(?:的|那面)?(?:墙|边|手)/.test(c)) return 'left_of_door';
    if (/右(?:手)?(?:边|侧|面)?(?:的|那面)?(?:墙|边|手)/.test(c)) return 'right_of_door';
    if (/长(?:的|边)?(?:的|那面|那边)?(?:那面)?墙/.test(c)) return 'long_wall';
    if (/短(?:的|边)?(?:的|那面|那边)?(?:那面)?墙/.test(c)) return 'short_wall';
    return null;
  }

  function clause(c, subject, furn) {
    const keys = [...furn.keys()], bed = keys.find(isBed) || null;
    let ms = mentions(c).filter(x => x[2] !== 'bed' || bed).map(([a, b, k]) => [a, b, k === 'bed' ? bed : k]);
    ms = ms.map(([a, b, k]) => [a, b, keys.includes(k) ? k : keys.find(x => E.same(x, k)) || k]);
    if (!ms.length && /床(?:尾|边|头)/.test(c) && bed) ms = [[0, 0, bed]];
    if (furn.has('other') && c.includes(furn.get('other').name)) ms.unshift([0, 0, 'other']);
    const out = [];
    let item = ms.length ? ms[0][2] : subject;
    const other = (ms.slice(1).find(x => x[2] !== item) || [])[2] || null;
    const neg = has(NEG, c), wall = wallOf(c), ls = lengths(c);
    const add = (kind, more) => {
      if (kind === 'open_area' || kind === 'aisle') out.push(Object.assign({ kind }, more));
      else if (furn.has(item)) out.push(Object.assign({ kind, item }, more));
    };
    if (/空地|空出|留出?.{0,8}(?:空间|地方|区域|位置)|活动区|玩耍|瑜伽|垫子/.test(c) && ls.length) {
      add('open_area', { w: ls.length > 1 ? ls[ls.length - 2] : ls[0], d: ls[ls.length - 1] });
      return [out, item];
    }
    if (/过道|通道|走道|走路的地方/.test(c) && ls.length) { add('aisle', { min: ls[ls.length - 1] }); return [out, item]; }
    if (/两(?:边|侧|头)|左右/.test(c) && /下床|上下|过人|走人|留|空/.test(c) && (bed || item)) {
      item = bed || item;
      add('sides_free', Object.assign({ n: 2 }, ls.length ? { min: ls[ls.length - 1] } : {}));
      return [out, item];
    }
    if (has(`${NEG}.{0,6}(?:对|冲|朝|正对)(?:着|到)?.{0,3}门`, c)) {
      item = /床/.test(c) && bed ? bed : item;
      add('not_facing_door');
    } else if (neg && /窗/.test(c) && /床头|靠|贴|下|背/.test(c) && !/挡|遮/.test(c)) add('not_under_window');
    else if (neg && wall && /靠|贴|挨|放|摆/.test(c)) add('not_against_wall', { wall });
    else if (/挡|堵|走得开|走得过去|别碍|不碍/.test(c) && !/靠|旁|边放/.test(c)) return [out, item];
    else {
      if (item === 'nightstand' && /床(?:头)?(?:的)?(?:两|左|右|旁|边|侧)|两(?:边|侧)|一边一个|各(?:放)?一/.test(c) && bed) { add('beside_head', { target: bed }); return [out, item]; }
      if (/远离|离.{0,6}远/.test(c)) { add('far', { target: /窗/.test(c) ? 'window' : c.includes('门') ? 'door' : other || 'door' }); return [out, item]; }
      if (/墙角|角落|拐角/.test(c)) add('in_corner');
      if (/居中|正中/.test(c)) add('centered');
      if (/对着|正对|面对|朝着|朝向|面朝|冲着/.test(c)) {
        if (other) add('facing', { target: other });
        else if (/窗/.test(c) && !/窗(?:户)?对面/.test(c)) add('facing', { target: 'window' });
        else if (/电视/.test(c) && furn.has('tv_stand')) add('facing', { target: 'tv_stand' });
      } else if (wall && /靠|贴|挨|放|摆|在|顶|抵|挪/.test(c)) add('against_wall', { wall });
      else if (/(?:靠|贴|挨|顶|抵)(?:着|住|到)?墙/.test(c)) {
        const list = ms.map(x => x[2]).filter(k => furn.has(k));
        for (const k of new Set(list.length ? list : [item])) if (furn.has(k)) out.push({ kind: 'against_wall', item: k });
      } else if (/窗(?:户|子|台)?(?:的)?(?:旁|边|下|底|前|口|跟)|(?:靠|临|挨|近)(?:着|近)?窗/.test(c)) add('near', { target: 'window' });
      else if (/进门(?:处|口|的地方|就|放|位置)|门(?:口|边|旁)(?:边|旁)?(?:放|摆|的|有|附近)|(?:靠|挨|近)(?:着|近)?门/.test(c)) add('near', { target: 'door' });
      else if (other && /旁|边上|附近|挨|靠近|紧|边|前面|前头|跟前/.test(c)) add('near', { target: other });
    }
    if (out.length || ms.length || has(`房|室|厅|厨|书斋|客餐|${NUM}\\s*米|平方?|门|走`, c)) return [out, item];
    return [null, item];
  }

  /* 方位词换成东南西北；要求里点名的家具不在清单里就老实放弃 */
  function settle(room, spec) {
    const have = spec.furniture.map(f => f.type), lost = [], wishes = [], seen = new Set();
    const door = room.doors.length ? room.doors[0].wall : 'S', wins = [...new Set(room.windows.map(w => w.wall))].sort();
    const left = { S: 'W', N: 'E', W: 'N', E: 'S' }[door], O = E.OPP;
    const turn = r => ({ window_wall: wins, opposite_window: wins.map(w => O[w]).sort(), door_wall: [door], opposite_door: [O[door]],
      left_of_door: [left], right_of_door: [O[left]], long_wall: room.W >= room.D ? ['N', 'S'] : ['E', 'W'],
      short_wall: room.W >= room.D ? ['E', 'W'] : ['N', 'S'] })[r] || (E.WALLS.includes(r) ? [r] : []);
    const match = t => have.includes(t) || t === 'window' || t === 'door' ? t : have.find(x => E.same(x, t)) || null;
    for (let w of spec.wishes) {
      w = Object.assign({}, w);
      if (w.item && !(w.item = match(w.item))) { lost.push(w.kind); continue; }
      if (w.target && (!(w.target = match(w.target)) || (w.target === 'window' && !room.windows.length))) { lost.push(w.kind); continue; }
      if (w.wall) {
        const t = [].concat(w.wall).flatMap(turn);
        if (t.length) w.wall = t; else if (w.kind === 'not_against_wall') continue; else delete w.wall;
      }
      const key = JSON.stringify(Object.entries(w).sort());
      if (!seen.has(key)) { seen.add(key); wishes.push(w); }
    }
    return Object.assign({}, spec, { wishes, lost });
  }
  return { init(c, engine) { C = c; E = engine; }, listen, settle, roomSize, lengths, metres };
});
