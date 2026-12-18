// 확인창·상태 확인 로직. 실행: node easytoon_app/web/tests/check_refresh_js.js
const assert = require("assert");
const R = require("../js/refresh.js");
(async () => {
  let posts = 0, busy = [];
  const deps = (ok) => ({ confirm: (t) => { assert(t.includes("최대 5건")); return ok; }, setBusy: (v) => busy.push(v),
    post: () => { posts++; return Promise.resolve({ ok: true }); }, done() {}, fail() {} });
  assert.strictEqual(await R.onClick(deps(false)), "cancel");
  assert.strictEqual(posts, 0); assert.deepStrictEqual(busy, []);
  assert.strictEqual(await R.onClick(deps(true)), "ok");
  assert.strictEqual(posts, 1); assert.deepStrictEqual(busy, [true, false]);
  let fetched = 0;
  const f = () => { fetched++; return Promise.resolve({ json: () => ({ enabled: false }) }); };
  assert.strictEqual(await R.status(f, "file:"), false); assert.strictEqual(fetched, 0);
  assert.strictEqual(await R.status(f, "http:"), false);
  assert.strictEqual(await R.status(() => Promise.reject(1), "http:"), false);
  let failMsg = "";
  assert.strictEqual(await R.onClick({ ...deps(true), post: () => Promise.reject(1), fail: (m) => failMsg = m }), "fail");
  assert(failMsg.includes("기존 데이터"));
  console.log("통과: refresh.js");
})();
