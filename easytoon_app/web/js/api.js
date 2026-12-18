/* 화면은 데이터를 여기서만 얻는다. 모두 Promise<{data, meta}>. */
window.YIApi = (function () {
  var L = window.YILogic, S = window.YIStore;
  function all() { return window.YI_DATA || []; }
  function done(data, meta) { return Promise.resolve({ data: data, meta: meta || {} }); }
  function list(arr) { return done(arr, { total: arr.length }); }
  function byId(id) { return all().filter(function (b) { return b.id === id; })[0] || null; }

  /* 웹툰 있는 혜택을 앞으로(각 묶음 안의 순서 유지). 원본 배열은 바꾸지 않는다. */
  function webtoonFirst(arr) {
    var a = [], b = [];
    arr.forEach(function (x) { (x && x.webtoon ? a : b).push(x); });
    return a.concat(b);
  }

  return {
    webtoonFirst: webtoonFirst,
    getCategories: function () { return list(L.categories(all())); },
    getRegions: function () { return done(L.regions(all())); },
    listBenefits: function (opts) {
      opts = opts || {};
      return list(webtoonFirst(L.search(all(), opts.q || "", opts.category || "전체")));
    },
    getBenefit: function (id) { return done(byId(id)); },
    getMatches: function () {
      var st = S.get(), now = new Date();
      var out = { 0: [], 1: [], 2: [], closed: [] };
      L.rank(all(), st.profile || {}, now, st.entered).forEach(function (b) {
        var a = L.assess(b, st.profile || {}, now);
        out[a.group].push({ benefit: b, ok: a.ok, ask: a.ask, no: a.no });
      });
      [0, 1, 2].forEach(function (g) {
        var w = [], n = [];
        out[g].forEach(function (x) { (x.benefit.webtoon ? w : n).push(x); });
        out[g] = w.concat(n);
      });
      return done(out, { total: all().length });
    },
    getSaved: function () {
      var items = S.get().saved.map(function (s) {
        return { benefit: byId(s.id), stage: s.stage, checks: s.checks, savedAt: s.savedAt };
      }).filter(function (x) { return x.benefit; });
      return list(items);
    },
    getRecent: function () {
      return list(S.get().recent.map(byId).filter(Boolean));
    }
  };
})();
