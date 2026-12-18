/* 순수 함수 모음: DOM·localStorage를 쓰지 않는다. */
var YILogic = (function () {
  function nospace(s) { return String(s == null ? "" : s).toLowerCase().replace(/\s+/g, ""); }
  function byIdAsc(a, b) { return a.id < b.id ? -1 : a.id > b.id ? 1 : 0; }

  function assess(b, profile, now) {
    var ok = [], ask = [], no = [];
    var p = profile || {};
    var place = b.sido + (b.sigungu ? " " + b.sigungu : "");

    // 1. 지역
    if (b.sido === "전국") {
      ok.push("전국 어디서나 신청할 수 있어요");
    } else if (p.sido == null) {
      ask.push("거주 지역을 입력하면 확인할 수 있어요");
    } else if (p.sido !== b.sido || (b.sigungu && p.sigungu != null && b.sigungu !== p.sigungu)) {
      if (b.residency === "flexible") ask.push("거주지가 달라도 가능한지 공고 확인 필요 (" + place + ")");
      else no.push("거주 지역이 달라요 (" + place + " 거주자 대상)");
    } else if (b.sigungu && p.sigungu == null) {
      ask.push("시·군·구를 입력하면 확인할 수 있어요 (" + place + ")");
    } else {
      ok.push("거주 지역이 맞아요 (" + place + ")");
    }

    // 2. 나이
    var hasMin = b.ageMin != null, hasMax = b.ageMax != null;
    if (!hasMin && !hasMax) {
      ask.push("나이 조건은 공고 확인 필요");
    } else if (p.age == null) {
      ask.push("나이를 입력하면 확인할 수 있어요");
    } else if ((hasMin && p.age < b.ageMin) || (hasMax && p.age > b.ageMax)) {
      no.push("나이 조건이 맞지 않아요 (" + (hasMin ? b.ageMin : "") + "~" + (hasMax ? b.ageMax : "") + "세)");
    } else {
      ok.push("나이 조건이 맞아요 (" + (hasMin ? b.ageMin : "") + "~" + (hasMax ? b.ageMax : "") + "세)");
    }

    // 3. 소득
    if (b.incomeMax != null) {
      if (p.income == null) ask.push("소득 구간을 입력하면 확인할 수 있어요");
      else if (p.income <= b.incomeMax) ok.push("소득 조건이 맞아요 (중위소득 " + b.incomeMax + "% 이하)");
      else no.push("소득 조건을 넘어요 (중위소득 " + b.incomeMax + "% 이하)");
    }

    // 4. 그룹
    var group;
    if (b.applyEnd && now > new Date(b.applyEnd)) group = "closed";
    else if (no.length) group = 2;
    else if (ask.length || !ok.length) group = 1;
    else group = 0;
    return { ok: ok, ask: ask, no: no, group: group };
  }

  function score(b, profile, now, entered) {
    var a = assess(b, profile, now);
    var closed = a.group === "closed";
    return a.ok.length - 8 * a.no.length - 20 * (closed ? 1 : 0) -
      12 * (entered && typeof a.group === "number" ? a.group : 0);
  }

  function rank(list, profile, now, entered) {
    return list.map(function (b) { return { b: b, s: score(b, profile, now, entered) }; })
      .sort(function (x, y) { return y.s - x.s || byIdAsc(x.b, y.b); })
      .map(function (x) { return x.b; });
  }

  function search(list, q, category) {
    var t = nospace(q);
    var pool = list.filter(function (b) { return !category || category === "전체" || b.category === category; });
    if (!t) return pool.slice().sort(byIdAsc);
    var scored = [];
    pool.forEach(function (b) {
      var s = 0;
      if (nospace(b.name).indexOf(t) >= 0) s += 15;
      (b.keywords || []).forEach(function (k) { if (t.indexOf(nospace(k)) >= 0) s += 2; });
      if (nospace(b.category + b.name).indexOf(t) >= 0) s += 2;
      if (s > 0) scored.push({ b: b, s: s });
    });
    scored.sort(function (x, y) { return y.s - x.s || byIdAsc(x.b, y.b); });
    return scored.map(function (x) { return x.b; });
  }

  function categories(list) {
    var m = {};
    list.forEach(function (b) { m[b.category] = (m[b.category] || 0) + 1; });
    var arr = Object.keys(m).map(function (k) { return { name: k, count: m[k] }; })
      .sort(function (x, y) { return y.count - x.count || (x.name < y.name ? -1 : x.name > y.name ? 1 : 0); });
    return [{ name: "전체", count: list.length }].concat(arr);
  }

  function regions(list) {
    var r = {};
    list.forEach(function (b) {
      if (!b.sido || b.sido === "전국") return;
      if (!r[b.sido]) r[b.sido] = [];
      if (b.sigungu && r[b.sido].indexOf(b.sigungu) < 0) r[b.sido].push(b.sigungu);
    });
    Object.keys(r).forEach(function (k) { r[k].sort(); });
    return r;
  }

  var KST = 9 * 3600 * 1000, DAY = 86400000;
  function kstDay(d) { return Math.floor((d.getTime() + KST) / DAY); }

  function dday(b, now) {
    if (!b.applyEnd) return null;
    var diff = kstDay(new Date(b.applyEnd)) - kstDay(now);
    if (diff < 0) return "마감";
    if (diff === 0) return "D-day";
    return "D-" + diff;
  }

  function daysLeft(b, now) {
    if (!b.applyEnd) return null;
    return kstDay(new Date(b.applyEnd)) - kstDay(now);
  }

  function prepItems(b) {
    var items = (b.attachments || []).map(function (a, i) { return { id: "att" + i, text: a.name + " 확인" }; });
    items.push({ id: "method", text: "신청 방법 확인" }, { id: "target", text: "지원 대상 확인" });
    return items;
  }

  function ko(a, b) { return a < b ? -1 : a > b ? 1 : 0; }

  function incomeOptions(list) {
    var vals = [];
    list.forEach(function (b) { if (b.incomeMax != null && vals.indexOf(b.incomeMax) < 0) vals.push(b.incomeMax); });
    if (!vals.length) return [];
    vals.sort(function (x, y) { return x - y; });
    var out = [{ value: "", label: "모름" }];
    vals.forEach(function (v) { out.push({ value: String(v), label: v + "% 이하" }); });
    out.push({ value: "999", label: vals[vals.length - 1] + "% 초과" });
    return out;
  }

  function conditionGroups(list) {
    var m = {};
    list.forEach(function (b) {
      (b.conditions || []).forEach(function (c) {
        if (!m[c.group]) m[c.group] = [];
        if (m[c.group].indexOf(c.option) < 0) m[c.group].push(c.option);
      });
    });
    return Object.keys(m).sort(ko).map(function (g) { return { group: g, options: m[g].sort(ko) }; });
  }

  function documentNames(list) {
    var out = [];
    list.forEach(function (b) {
      (b.documents || []).forEach(function (d) { if (out.indexOf(d.name) < 0) out.push(d.name); });
    });
    return out.sort(ko);
  }

  var YILogic = { incomeOptions: incomeOptions, conditionGroups: conditionGroups, documentNames: documentNames, daysLeft: daysLeft, prepItems: prepItems, assess: assess, score: score, rank: rank, search: search,
    categories: categories, regions: regions, dday: dday };
  return YILogic;
})();

if (typeof module !== "undefined") module.exports = YILogic; else window.YILogic = YILogic;
