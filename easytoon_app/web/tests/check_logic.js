global.window = {};
require("../data.js");
const L = require("../js/logic.js");
const D = window.YI_DATA.filter(b => !b.extra), now = new Date("2026-12-19T12:00:00+09:00");
const assert = require("assert");
function groups(p) {
  const g = { 0: [], 1: [], 2: [], closed: [] };
  D.forEach(b => g[L.assess(b, p, now).group].push(b.id.slice(-4)));
  return g;
}
let g = groups({ sido: "서울특별시", sigungu: "관악구", age: 25, income: null });
assert.deepStrictEqual(g[0], ["5247"]);
assert.deepStrictEqual(g[1], ["4791", "5180", "5408"]);
assert.strictEqual(g[2].length, 14);
assert.deepStrictEqual(g.closed, ["2729"]);
const u = { sido: "충청북도", sigungu: "음성군", age: 25, income: null };
g = groups(u);
assert.deepStrictEqual(g[0], ["5063", "5219"]);
assert.deepStrictEqual(g[1], ["4791", "5180", "5221", "5408"]);
assert.strictEqual(g[2].length, 12);
assert.deepStrictEqual(groups({ ...u, income: 150 })[0], ["5063", "5219", "5221"]);
assert.strictEqual(groups({ ...u, income: 180 })[2].length, 13);
const s = q => L.search(D, q, "전체").map(b => b.id.slice(-4));
assert.deepStrictEqual(s("월세"), ["4004", "5221", "5414"]);
assert.deepStrictEqual(s("면접"), ["5219", "5616"]);
assert.strictEqual(L.search(D, "", "주거").length, 5);
assert.strictEqual(L.categories(D).length, 8);
console.log("로직 검증 통과");
