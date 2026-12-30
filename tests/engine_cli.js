/* 给 Python 测试调用：从标准输入读一批活，用网页里的程序算，把结果写到标准输出。 */
const E = require('../docs/engine.js'), L = require('../docs/listen.js'), C = require('../docs/catalog.js');
E.init(C); L.init(C, E);
const jobs = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(jobs.map(j => {
  const room = j.room && new E.Room(j.room);
  if (j.do === 'check') { const b = E.hard(room, j.items); return { rules: E.RULES.map(k => !b[k].length), wishes: j.wishes.map(w => E.wishOk(room, j.items, w)), shallow: E.shallow(room, j.items) }; }
  if (j.do === 'listen') return L.settle(room, L.listen(j.text));
  if (j.do === 'unused') return L.unused(j.text, room, j.spec);
  if (j.do === 'dxf') return E.dxf(j.room, j.items);
  if (j.do === 'arrange') { const t = Date.now(), r = E.arrange(room, E.expand(j.furniture), j.wishes, j.opt); return r && { items: r.items, done: r.done, tried: r.tried, ms: Date.now() - t }; }
})));
