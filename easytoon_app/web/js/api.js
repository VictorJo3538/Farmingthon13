/* 화면은 데이터를 여기서만 얻는다. 모두 Promise<{data, meta}>. */
window.YIApi = (function () {
  var L = window.YILogic, S = window.YIStore;
  function all() { return window.YI_DATA || []; }
  function done(data, meta) { return Promise.resolve({ data: data, meta: meta || {} }); }
  function list(arr) { return done(arr, { total: arr.length }); }
  function byId(id) { return all().filter(function (b) { return b.id === id; })[0] || null; }

  return {
    getCategories: function () { return list(L.categories(all())); },
    getRegions: function () { return done(L.regions(all())); },
    listBenefits: function (opts) {
      opts = opts || {};
      return list(L.search(all(), opts.q || "", opts.category || "전체"));
    },
    getBenefit: function (id) { return done(byId(id)); },
    getMatches: function () {
      var st = S.get(), now = new Date();
      var out = { 0: [], 1: [], 2: [], closed: [] };
      L.rank(all(), st.profile || {}, now, st.entered).forEach(function (b) {
        var a = L.assess(b, st.profile || {}, now);
        out[a.group].push({ benefit: b, ok: a.ok, ask: a.ask, no: a.no });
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
