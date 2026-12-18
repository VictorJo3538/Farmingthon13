/* 사용자 상태 저장소. localStorage 오류 시 메모리 값으로 동작한다. */
window.YIStore = (function () {
  var KEY = "yi_app_v2";
  var STAGES = { SAVED: "SAVED", PREPARING: "PREPARING", APPLIED: "APPLIED", RECEIVING: "RECEIVING" };
  function blank() { return { profile: null, entered: false, saved: [], recent: [],
    extra: {}, docs: [], interests: [], alertOn: true }; }
  var mem = null;

  function load() {
    try {
      var raw = window.localStorage.getItem(KEY);
      if (raw) { var v = JSON.parse(raw); var d = blank(); for (var k in d) if (v[k] !== undefined) d[k] = v[k]; return d; }
    } catch (e) { /* 메모리로 동작 */ }
    return blank();
  }
  function persist() {
    try { window.localStorage.setItem(KEY, JSON.stringify(mem)); } catch (e) { /* 무시 */ }
  }
  function state() { if (!mem) mem = load(); return mem; }
  function find(id) { return state().saved.filter(function (s) { return s.id === id; })[0]; }

  return {
    STAGES: STAGES,
    get: function () { return JSON.parse(JSON.stringify(state())); },
    set: function (patch) { var s = state(); for (var k in patch) s[k] = patch[k]; persist(); return this.get(); },
    toggleSaved: function (id) {
      var s = state();
      if (find(id)) s.saved = s.saved.filter(function (x) { return x.id !== id; });
      else s.saved.push({ id: id, stage: STAGES.SAVED, checks: [], savedAt: new Date().toISOString() });
      persist(); return this.get();
    },
    setStage: function (id, stage) { var f = find(id); if (f) { f.stage = stage; persist(); } return this.get(); },
    toggleCheck: function (id, itemId) {
      var f = find(id);
      if (f) {
        var i = f.checks.indexOf(itemId);
        if (i >= 0) f.checks.splice(i, 1); else f.checks.push(itemId);
        persist();
      }
      return this.get();
    },
    addRecent: function (id) {
      var s = state();
      s.recent = [id].concat(s.recent.filter(function (x) { return x !== id; })).slice(0, 20);
      persist(); return this.get();
    },
    reset: function () { mem = blank(); persist(); return this.get(); }
  };
})();
