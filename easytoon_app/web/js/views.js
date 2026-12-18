/* 화면 그리기. 데이터 문자열은 textContent로만 넣는다. */
window.YIViews = (function () {
  var A = window.YIApi, S = window.YIStore, L = window.YILogic;
  var view = document.getElementById("view");
  var STAGE_LABEL = { SAVED: "찜", PREPARING: "준비 중", APPLIED: "신청 완료", RECEIVING: "수혜 중" };
  var searchState = { q: "", category: "전체" };
  var posterMode = false;
  var savedTab = 0;

  function h(tag, cls, text, attrs) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    if (attrs) for (var k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }
  function add(parent) { for (var i = 1; i < arguments.length; i++) if (arguments[i]) parent.appendChild(arguments[i]); return parent; }
  function show() { view.replaceChildren.apply(view, arguments); }
  function go(hash) { location.hash = hash; }
  function btn(text, cls, fn) { var b = h("button", cls || "btn", text, { type: "button" }); if (fn) b.addEventListener("click", fn); return b; }
  function link(text, href, cls, external) {
    var a = h("a", cls, text, { href: href });
    if (external) { a.target = "_blank"; a.rel = "noopener"; }
    return a;
  }
  function isSaved(id) { return S.get().saved.some(function (s) { return s.id === id; }); }
  var exclusiveP = null;
  function exclusive() {
    if (!exclusiveP) {
      exclusiveP = location.protocol === "file:" ? Promise.resolve([]) :
        fetch("/api/exclusive").then(function (r) { return r.ok ? r.json() : []; })
          .then(function (a) { return Array.isArray(a) ? a : []; }).catch(function () { return []; });
    }
    return exclusiveP;
  }
  function savedEntry(id) { return S.get().saved.filter(function (s) { return s.id === id; })[0]; }
  function place(b) { return b.sido + (b.sigungu ? " " + b.sigungu : ""); }
  function empty(text) { return h("p", "empty", text); }

  function saveButton(b, cls) {
    var base = cls || "chip";
    var on = isSaved(b.id);
    var s = btn(on ? "저장됨" : "저장", base + (on ? " on" : ""));
    s.setAttribute("aria-pressed", String(on));
    s.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var was = savedEntry(b.id);
      if (was && (was.stage !== "SAVED" || was.checks.length) && !confirm("준비 기록이 있어요. 저장을 해제할까요?")) return;
      S.toggleSaved(b.id);
      var now = isSaved(b.id);
      s.textContent = now ? "저장됨" : "저장";
      s.className = base + (now ? " on" : "");
      s.setAttribute("aria-pressed", String(now));
    });
    return s;
  }

  function card(b) {
    var c = h("div", "card link");
    add(c, h("div", "meta", b.category + " · " + place(b)));
    add(c, link(b.name, "#benefit/" + b.id, "name"));
    add(c, h("div", "sum", b.summary));
    var row = h("div", "row");
    if (b.thumb) add(row, h("img", "thumb", null, { src: b.thumb, alt: "" }));
    if (b.webtoon) add(row, h("span", "badge", "웹툰"));
    var sp = h("span"); sp.style.flex = "1";
    add(row, sp, saveButton(b));
    add(c, row);
    c.addEventListener("click", function () { go("#benefit/" + b.id); });
    return c;
  }

  function grayOr(src, cls) { return src ? h("img", cls, null, { src: src, alt: "" }) : h("div", cls); }
  function listCard(b) {
    var c = h("div", "lcard"), body = h("div", "lbody");
    var dd = L.dday(b, new Date());
    add(body, h("div", "lmeta", b.category + " · " + (dd ? "마감 " + dd : "조건 확인")), h("div", "lname", b.name), h("div", "lsum", b.summary));
    add(c, grayOr(b.thumb, "lth"), body);
    c.addEventListener("click", function () { go("#benefit/" + b.id); });
    return c;
  }
  function isStory(b) { return !!(b.webtoon || b.promo); }
  function storyHash(b) { return (b.webtoon ? "#webtoon/" : "#benefit/") + b.id; }
  function storyTitle(b) { return (b.webtoon ? b.webtoonTitle : b.promoTitle) || b.name; }
  function poster(b, hash, story) {
    var c = h("div", "poster");
    add(c, grayOr(b.thumb, "pimg"), h("div", "pt", story ? storyTitle(b) : b.name), h("div", "pc", b.category + " 지원"));
    c.addEventListener("click", function () { go(hash); });
    return c;
  }
  function posterGrid(list, hashOf, story) {
    var g = h("div", "posters");
    list.forEach(function (b) { add(g, poster(b, hashOf(b), story)); });
    return g;
  }

  function title(text) { return h("h2", null, text); }
  function back() { return link("← 뒤로", "javascript:history.back()", "dim"); }

  /* ---------- 공통 조각 ---------- */
  function fold(label, cls) {
    var d = h("details", "fold" + (cls ? " " + cls : ""));
    add(d, h("summary", null, label));
    return d;
  }
  function endText(b) {
    if (!b.applyEnd) return "모집 기간은 공고에서 확인";
    var d = new Date(new Date(b.applyEnd).getTime() + 9 * 3600 * 1000).toISOString().slice(0, 10).replace(/-/g, ".");
    return "신청 마감 " + d;
  }
  function periodFold(list) {
    var f = fold("혜택별 신청·이용 기간");
    list.forEach(function (b) {
      add(f, h("p", "name2", b.name), h("p", "dim", endText(b) + (b.supportCycle ? " · 지원 " + b.supportCycle : "")));
    });
    return f;
  }
  function supportFold(b) {
    var f = fold("지원 내용과 조건 보기");
    if (b.target) add(f, h("h3", null, "지원 대상"), h("p", "pre", b.target));
    if (b.content) add(f, h("h3", null, "지원 내용"), h("p", "pre", b.content));
    var row = h("div", "row");
    add(row, link("지원 조건 확인", "#benefit/" + b.id, "btn sm"));
    if (b.officialUrl) add(row, link("공식 안내 ↗", b.officialUrl, "btn sm sub", true));
    add(f, row);
    return f;
  }
  function progress(b, entry) {
    var items = L.prepItems(b), checks = entry ? entry.checks : [];
    var done = items.filter(function (i) { return checks.indexOf(i.id) >= 0; }).length;
    return { done: done, total: items.length, pct: Math.round(done * 100 / items.length) };
  }
  function barOf(pct) {
    var bar = h("div", "bar"), fill = h("i"); fill.style.width = pct + "%"; add(bar, fill); return bar;
  }

  /* 맞춤 조건 입력 폼: match()와 home()이 함께 쓴다 */
  function conditionForm(regions, afterSubmit, all, onReset, simple) {
    var st = S.get(), p = st.profile || {};
    var form = h("form", simple ? "hform" : "card");
    var sido = h("select"), gu = h("select"), age = h("input", null, null, { type: "number", min: "0", max: "120", placeholder: "예: 25" });
    function opt(sel, v, t) { var o = h("option", null, t, { value: v }); sel.appendChild(o); return o; }
    opt(sido, "", simple ? "시·도" : "선택");
    Object.keys(regions).forEach(function (k) { opt(sido, k, k); });
    function fillGu() {
      gu.replaceChildren(); opt(gu, "", "선택 안 함");
      (regions[sido.value] || []).forEach(function (k) { opt(gu, k, k); });
    }
    sido.value = p.sido || ""; fillGu(); gu.value = p.sigungu || "";
    sido.addEventListener("change", fillGu);
    age.value = p.age != null ? p.age : "";
    var fields = [["시·도", sido], ["시·군·구", gu], ["만 나이", age]];
    var inc = null, incs = L.incomeOptions(all);
    if (simple) {
      age.placeholder = "만 나이";
      add(form, h("div", "lab", "맞춤 혜택"), h("div", "ttl", "지금 내 상황에 맞는 혜택은?"));
      var two = h("div", "two"); add(two, age, sido); form.appendChild(two);
      fields = [];
    } else if (incs.length) {
      inc = h("select");
      incs.forEach(function (o) { opt(inc, o.value, o.label); });
      inc.value = p.income != null ? String(p.income) : "";
      fields.push(["가구 소득(기준 중위소득)", inc]);
    }
    fields.forEach(function (f) {
      var l = h("label", null, f[0]); l.appendChild(f[1]); form.appendChild(l);
    });
    var groups = L.conditionGroups(all);
    if (groups.length) {
      var extra = st.extra || {};
      var fd = fold(simple ? "소득·재학·취업·주거 조건 추가 선택" : "추가 조건 (선택)");
      groups.forEach(function (g) {
        add(fd, h("h3", null, g.group));
        var chips = h("div", "chips wrap");
        g.options.forEach(function (o) {
          var c = h("button", "chip" + (extra[g.group] === o ? " on" : ""), o, { type: "button", "aria-pressed": String(extra[g.group] === o) });
          c.addEventListener("click", function () {
            if (extra[g.group] === o) delete extra[g.group]; else extra[g.group] = o;
            S.set({ extra: extra });
            Array.prototype.forEach.call(chips.children, function (x) {
              var on = extra[g.group] === x.textContent;
              x.className = "chip" + (on ? " on" : ""); x.setAttribute("aria-pressed", String(on));
            });
          });
          chips.appendChild(c);
        });
        add(fd, chips);
      });
      add(fd, h("p", "dim", "이 조건은 아직 결과에 반영하지 않아요. 공고에서 확인해 주세요."));
      form.appendChild(fd);
    }
    var submit = btn(simple ? "내게 맞는 혜택 보기 ›" : "맞는 혜택 보기", "btn");
    submit.type = "submit";
    add(form, submit);
    if (!simple) add(form, btn("초기화", "btn sub", function () {
      S.set({ profile: null, entered: false, extra: {} });
      onReset();
    }));
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      S.set({
        profile: {
          sido: sido.value || null,
          sigungu: simple ? ((sido.value && sido.value === p.sido) ? (p.sigungu || null) : null) : (gu.value || null),
          age: age.value === "" ? null : Number(age.value),
          income: simple ? (p.income != null ? p.income : null) : (!inc || inc.value === "" ? null : Number(inc.value))
        }, entered: true
      });
      afterSubmit();
    });
    return form;
  }

  /* 라이브 연동 테스트: 서버 메모리의 gov24 5건을 YI_DATA에 넣는다(live 항목을 먼저 빼서 중복 방지) */
  function applyLive(j) {
    var keep = (window.YI_DATA || []).filter(function (x) { return x.source !== "live"; });
    window.YI_DATA = keep.concat((j && j.items) || []);
    window.YI_LIVE = { count: ((j && j.items) || []).length, at: j && j.fetchedAt };
  }
  window.YILiveApply = applyLive;

  /* 홈 맨 아래: 방금 가져온 혜택 목록 + 새로고침 버튼 */
  function refreshBox() {
    var box = h("div"), msg = h("p", "dim"), live = (window.YI_DATA || []).filter(function (x) { return x.source === "live"; });
    box.style.marginTop = "16px";
    if (live.length) {
      add(box, title("방금 가져온 혜택"));
      live.forEach(function (b) { add(box, listCard(b)); });
      add(box, h("p", "dim", ((window.YI_LIVE && window.YI_LIVE.at) || "") + " 가져옴 · " + live.length + "/5건"));
    }
    var b = btn("새로고침", "btn sub");
    add(box, msg, b);
    b.addEventListener("click", function () {
      b.disabled = true; b.textContent = "새로 받는 중…"; msg.textContent = "";
      fetch("/api/live", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })
        .then(function (r) { return r.json(); })
        .then(function (j) {
          if (!j || !j.ok) throw new Error((j && j.error) || "실패");
          applyLive(j); home();
        })
        .catch(function (e) {
          b.disabled = false; b.textContent = "새로고침";
          msg.textContent = "새로 받지 못했어요. " + (e && e.message && e.message !== "Failed to fetch" ? e.message : "서버에 연결하지 못했어요.");
        });
    });
    return box;
  }

  /* 로고: 누르면 홈으로. 이미 홈이면 맨 위로 스크롤 */
  function logoLink() {
    var a = h("a", "logo", "청년이지툰", { href: "#home" });
    a.style.display = "block";
    a.style.textDecoration = "none";
    a.addEventListener("click", function (ev) {
      if (location.hash === "#home" || location.hash === "" || location.hash === "#") {
        ev.preventDefault();
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    });
    return a;
  }

  /* ---------- home ---------- */
  function home() {
    Promise.all([A.getMatches(), A.listBenefits({}), A.getRegions(), A.getSaved()]).then(function (r) {
      var m = r[0].data, st = S.get();
      var root = h("div");
      add(root, logoLink());
      var wt = r[1].data.filter(isStory);
      var ranked = m[0].concat(m[1], m[2]).map(function (x) { return x.benefit; });
      var top = ranked.filter(function (x) { return x.hero; })[0] || r[1].data.filter(function (x) { return x.hero; })[0] ||
        ranked.filter(function (x) { return x.webtoon; })[0] || r[1].data.filter(function (x) { return x.webtoon; })[0];
      add(root, h("div", "h-title", "오늘의 혜택"));
      if (top) {
        var hero = h("div", "card hero"), hb = h("div", "hbody"), hbt = h("div", "hbtns");
        var wbtn = top.webtoon ? btn("▷ 웹툰 보기", "hbtn w148", function () { go("#webtoon/" + top.id); }) : null;
        add(hbt, wbtn, btn("핵심 정보", "hbtn w94", function () { go("#benefit/" + top.id); }), saveButton(top, "hbtn w76"));
        add(hb, h("div", "hmeta", "오늘의 추천 · " + top.name), h("div", "htitle", top.heroTitle || (top.webtoon && top.webtoonTitle) || top.name), hbt);
        add(hero, grayOr(top.hero || (top.webtoon && top.webtoon.image) || top.thumb, "himg"), hb);
        add(root, hero);
      }
      if (!st.entered) {
        add(root, conditionForm(r[2].data, function () { go("#match"); }, r[1].data, home, true));
      } else {
        var box = h("div", "hform");
        add(box, h("div", "lab", "맞춤 혜택"), h("div", "ttl", "맞춤 혜택 " + (m[0].length + m[1].length) + "개"),
          h("p", null, "기본 조건 일치 " + m[0].length + "개 · 추가 확인 " + m[1].length + "개"),
          link("맞춤 혜택 보기 ›", "#match", "btn"));
        add(root, box);
      }
      var prepping = r[3].data.filter(function (x) { return x.stage === "PREPARING"; })[0];
      if (prepping) {
        var b0 = prepping.benefit, pg = progress(b0, prepping);
        add(root, title("이어서 준비하기"));
        var pc = h("div", "card link");
        add(pc, link(b0.name, "#prep/" + b0.id, "name"), barOf(pg.pct), h("p", "dim", pg.done + " / " + pg.total + " 준비 완료 · " + pg.pct + "%"));
        pc.addEventListener("click", function () { go("#prep/" + b0.id); });
        add(root, pc);
      }
      if (wt.length) {
        add(root, title("지금 읽어볼 이야기"));
        add(root, posterGrid(wt, storyHash, true));
      }
      add(root, title("한눈에 보는 혜택"));
      window.YIApi.webtoonFirst(ranked).slice(0, 3).forEach(function (b) { add(root, listCard(b)); });
      add(root, refreshBox());
      show(root);
    });
  }

  /* ---------- search ---------- */
  function search() {
    var root = h("div");
    var sbox = h("div", "sbox");
    var input = h("input", null, null, { type: "search", placeholder: "혜택 이름이나 키워드로 검색", value: searchState.q });
    add(sbox, h("img", null, null, { src: "icons/nav/search.svg", alt: "" }), input);
    var chips = h("div", "chips"), results = h("div");
    var crow = h("div", "crow"), cnt = h("span", "cnt"), tg = h("button", "tg", null, { type: "button" });
    add(crow, cnt, tg);
    add(root, logoLink(), h("div", "page-title", "어떤 도움이 필요하세요?"), sbox, chips, crow, results);
    tg.addEventListener("click", function () { posterMode = !posterMode; draw(); });
    function draw() {
      Promise.all([A.getCategories(), A.listBenefits(searchState)]).then(function (r) {
        chips.replaceChildren();
        r[0].data.forEach(function (c) {
          var ch = h("button", "chip" + (c.name === searchState.category ? " on" : ""), c.name + " " + c.count, { type: "button" });
          ch.addEventListener("click", function () { searchState.category = c.name; draw(); });
          chips.appendChild(ch);
        });
        cnt.textContent = "관련 혜택 " + r[1].meta.total + "개";
        tg.textContent = posterMode ? "정보형 보기" : "웹툰형 보기";
        results.replaceChildren();
        if (!r[1].data.length) { add(results, empty("검색 결과가 없어요. 다른 단어로 찾아보세요.")); return; }
        if (posterMode) {
          var wl = r[1].data.filter(isStory);
          if (!wl.length) add(results, empty("웹툰이 있는 혜택이 없어요."));
          else add(results, posterGrid(wl, storyHash, true));
        } else r[1].data.forEach(function (b) { add(results, listCard(b)); });
      });
    }
    input.addEventListener("input", function () { searchState.q = input.value; draw(); });
    show(root);
    draw();
  }

  /* ---------- benefit ---------- */
  function section(root, name, text) {
    if (!text) return;
    add(root, h("h3", null, name), h("p", "pre", text));
  }
  function ensurePrep(b) {
    if (!isSaved(b.id)) S.toggleSaved(b.id);
    if (savedEntry(b.id).stage === "SAVED") S.setStage(b.id, "PREPARING");
  }
  function benefit(id) {
    A.getBenefit(id).then(function (r) {
      var b = r.data;
      if (!b) { show(empty("혜택을 찾을 수 없어요."), link("홈으로", "#home", "btn sub")); return; }
      S.addRecent(b.id);
      var root = h("div");
      add(root, back(), h("div", "meta dim", b.category + " · " + place(b)), h("h2", null, b.name));
      if (b.cover) add(root, h("img", "cover-img", null, { src: b.cover, alt: "" }));
      var cyc = [b.supportCycle, b.supportType].filter(Boolean).join(" · ");
      if (cyc) add(root, h("p", "dim", "지원 " + cyc));
      var dd = L.dday(b, new Date());
      add(root, h("p", dd ? "badge" : "dim", dd ? "신청 마감 " + dd : "모집 기간은 공고에서 확인해 주세요"));
      add(root, h("p", "pre", b.summary));
      section(root, "지원 대상", b.target);
      section(root, "선정 기준", b.criteria);
      section(root, "지원 내용", b.content);
      section(root, "신청 방법", b.applyMethod);
      if (b.contacts.length) {
        add(root, h("h3", null, "문의처"));
        b.contacts.forEach(function (c) { add(root, h("p", null, c.name + (c.tel ? " " + c.tel : ""))); });
      }
      if (b.attachments.length) {
        add(root, h("h3", null, "첨부 파일"));
        b.attachments.forEach(function (a) { add(root, link(a.name, a.url, null, true), h("br")); });
      }
      if (b.officialUrl) add(root, h("p"), link("공식 페이지 열기", b.officialUrl, "btn sub", true));
      add(root, saveButton(b));
      add(root, btn("서류 준비 시작하기", "btn", function () { ensurePrep(b); go("#prep/" + b.id); }));
      if (b.webtoon) add(root, link("웹툰 보기", "#webtoon/" + b.id, "btn sub"));
      show(root);
      exclusive().then(function (ex) {
        ex.forEach(function (e) {
          var o = e.a === b.id ? e.b : e.b === b.id ? e.a : null;
          if (!o) return;
          A.getBenefit(o).then(function (pr) {
            if (!pr.data) return;
            var msg = isSaved(o) ? pr.data.name + "과(와) 함께 받을 수 없어요" : pr.data.name + "과(와) 중복해서 받을 수 없어요";
            root.insertBefore(h("div", "notice", msg), root.querySelector("h2").nextSibling);
          });
        });
      });
    });
  }

  /* ---------- webtoon ---------- */
  function webtoon(id) {
    A.getBenefit(id).then(function (r) {
      var b = r.data;
      if (!b || !b.webtoon) { show(empty("웹툰이 없어요."), link("홈으로", "#home", "btn sub")); return; }
      var root = h("div");
      var wtitle = b.webtoonTitle || b.name;
      add(root, back(), h("h2", null, wtitle), h("img", "webtoon-img", null, { src: b.webtoon.image, alt: wtitle + " 웹툰" }));
      section(root, "지원 내용", b.content);
      section(root, "지원 대상", b.target);
      add(root, link("핵심 정보", "#benefit/" + b.id, "btn"));
      show(root);
    });
  }

  /* ---------- 3칸 탭 ---------- */
  function tab3(cur) {
    var t = h("div", "tab3");
    [["맞춤 혜택", "#match"], ["수혜 로드맵", "#road"], ["추천 조합", "#combo"]].forEach(function (x) {
      add(t, link(x[0], x[1], x[1] === cur ? "on" : ""));
    });
    return t;
  }
  function man(n) { return Math.round(n / 10000).toLocaleString("ko-KR") + "만 원"; }

  /* ---------- combo ---------- */
  var comboIdx = 0;
  function combo() {
    var root = h("div");
    add(root, tab3("#combo"), title("추천 조합"));
    show(root);
    var p = S.get().profile;
    if (!p || p.age == null || p.age === "") {
      add(root, empty("나이를 입력하면 조합을 계산해 드려요."), link("조건 입력하기", "#match", "btn"));
      return;
    }
    if (location.protocol === "file:") { add(root, empty("서버로 실행해야 조합을 계산할 수 있어요")); return; }
    fetch("/api/combo", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ age: p.age, income: p.income, sido: p.sido, sigungu: p.sigungu }) })
      .then(function (r) { if (!r.ok) throw new Error("x"); return r.json(); })
      .then(function (res) {
        var gs = (res && res.groups) || [];
        if (!gs.length) { add(root, empty("조건에 맞는 조합이 없어요")); return; }
        if (comboIdx >= gs.length) comboIdx = 0;
        var body = h("div");
        function draw() {
          var g = gs[comboIdx];
          body.replaceChildren();
          if (!g.items.length) { add(body, empty("조건에 맞는 조합이 없어요")); return; }
          var tot = h("div", "ctotal"), demo = g.items.some(function (i) { return i.demo; });
          add(tot, h("div", "cl", g.label + " · 예상 총 지원금"), h("div", "cm", "최대 " + man(g.total)),
            h("div", "cs", "혜택 " + g.items.length + "개 · 12개월 안에 받는 금액"));
          var box = h("div", "ccard");
          add(box, tot);
          var names = {};
          g.items.forEach(function (i) {
            var b = null;
            A.getBenefit(i.id).then(function (r) { b = r.data; names[i.id] = b; });
          });
          var rows = h("div"); add(box, rows);
          var fill = Promise.all(g.items.map(function (i) { return A.getBenefit(i.id); })).then(function (rs) {
            g.items.forEach(function (i, k) {
              var b = rs[k].data; if (!b) return;
              var it = h("div", "citem");
              add(it, grayOr(b.thumb, "cth"));
              var tx = h("div", "ctx");
              add(tx, h("div", "cn", b.name), h("div", "cd", "월 " + man(i.monthly) + " × " + i.months + "개월"));
              if (i.ask) add(tx, h("div", "cd", "거주지 확인 필요"));
              add(it, tx, h("div", "cn", man(i.amount)));
              it.addEventListener("click", function () { go("#benefit/" + i.id); });
              add(rows, it);
            });
            var all = (g.swaps || []).concat(g.excluded || []);
            return Promise.all(all.map(function (x) { return A.getBenefit(x.from || x.id); }).concat(
              (g.swaps || []).map(function (x) { return A.getBenefit(x.to); })));
          }).then(function (bs) {
            var nm = function (id) { var b = byIdLocal(bs, id); return b ? b.name : id; };
            if (g.swaps && g.swaps.length) {
              var d = h("details", "cdet");
              add(d, h("summary", null, "교체 전후 비교하기"));
              g.swaps.forEach(function (x) {
                add(d, h("p", "dim", nm(x.from) + " → " + nm(x.to) + " 로 바꾸면 총 " + man(x.total) + " (" +
                  (x.diff < 0 ? man(-x.diff) + " 줄어요" : "차이 " + man(x.diff)) + ")"));
              });
              add(body, d);
            }
            if (g.excluded && g.excluded.length) {
              add(body, h("h3", null, "제외된 혜택"));
              g.excluded.forEach(function (x) { add(body, h("p", "dim", nm(x.id) + " · " + x.reason)); });
            }
          });
          add(body, box);
          return fill;
        }
        function byIdLocal(bs, id) { return bs.map(function (r) { return r.data; }).filter(function (b) { return b && b.id === id; })[0]; }
        var chips = h("div", "cchips");
        gs.forEach(function (g, i) {
          var c = btn(g.label, "cchip" + (i === comboIdx ? " on" : ""), function () {
            comboIdx = i;
            Array.prototype.forEach.call(chips.children, function (k, j) { k.className = "cchip" + (j === i ? " on" : ""); });
            draw();
          });
          add(chips, c);
        });
        add(root, chips, body);
        draw();
      })
      .catch(function () { add(root, empty("서버로 실행해야 조합을 계산할 수 있어요")); });
  }

  /* ---------- match ---------- */
  function match() {
    Promise.all([A.getRegions(), A.listBenefits({})]).then(function (rr) {
      var root = h("div");
      add(root, tab3("#match"), title("맞춤 혜택"));
      var out = h("div");
      function results() {
        A.getMatches().then(function (r) {
          var m = r.data;
          out.replaceChildren();
          add(out, h("h2", null, "기본 조건 일치 " + m[0].length + "건"));
          m[0].forEach(function (x) { add(out, matchCard(x)); });
          add(out, h("h2", null, "추가 확인 필요 " + m[1].length + "건"));
          m[1].forEach(function (x) { add(out, matchCard(x)); });
          add(out, h("p", "dim", "조건이 맞지 않는 혜택 " + m[2].length + "건 · 신청이 끝난 혜택 " + m.closed.length + "건은 숨겼어요."));
        });
      }
      function matchCard(x) {
        var c = card(x.benefit), ul = h("ul", "lines");
        x.ok.forEach(function (t) { add(ul, h("li", "ok", t)); });
        x.ask.forEach(function (t) { add(ul, h("li", "ask", t)); });
        c.appendChild(ul);
        return c;
      }
      add(root, conditionForm(rr[0].data, results, rr[1].data, match), out);
      show(root);
      if (S.get().entered) results();
    });
  }

  /* ---------- saved ---------- */
  var TABS = [["찜한 혜택", ["SAVED"]], ["준비 중·신청 완료", ["PREPARING", "APPLIED"]], ["수혜 중", ["RECEIVING"]]];
  function saved() {
    A.getSaved().then(function (r) {
      var root = h("div"), st = S.get(), now = new Date();
      add(root, title("보관함"), link("저장한 혜택 일정 ›", "#schedule", "btn sub"));
      var tabs = h("div", "chips tabs3");
      TABS.forEach(function (t, i) {
        var n = r.data.filter(function (x) { return t[1].indexOf(x.stage) >= 0; }).length;
        var c = h("button", "chip" + (i === savedTab ? " on" : ""), t[0] + " " + n, { type: "button" });
        c.addEventListener("click", function () { savedTab = i; saved(); });
        tabs.appendChild(c);
      });
      add(root, tabs);
      var exWarn = h("div");
      add(root, exWarn);
      exclusive().then(function (ex) {
        ex.forEach(function (e) {
          if (!isSaved(e.a) || !isSaved(e.b)) return;
          Promise.all([A.getBenefit(e.a), A.getBenefit(e.b)]).then(function (rs) {
            if (!rs[0].data || !rs[1].data) return;
            add(exWarn, h("div", "notice", rs[0].data.name + "과(와) " + rs[1].data.name + "은(는) 함께 받을 수 없어요"));
          });
        });
      });
      if (st.alertOn) {
        r.data.forEach(function (x) {
          if (x.stage !== "SAVED" && x.stage !== "PREPARING") return;
          var n = L.daysLeft(x.benefit, now);
          if (n == null || n < 0 || n > 7) return;
          add(root, h("div", "notice", x.benefit.name + (n === 0 ? " 신청이 오늘 마감돼요." :
            n === 1 ? " 신청 마감까지 하루 남았어요." : " 신청 마감까지 " + n + "일 남았어요.")));
        });
      }
      var items = r.data.filter(function (x) { return TABS[savedTab][1].indexOf(x.stage) >= 0; });
      if (!items.length) add(root, empty("아직 담은 혜택이 없어요."));
      items.forEach(function (x) {
        var b = x.benefit, c = h("div", "card");
        add(c, h("div", "sub14", STAGE_LABEL[x.stage] + " · " + place(b)), listCard(b));
        if (x.stage === "PREPARING") {
          var pg = progress(b, x);
          add(c, barOf(pg.pct), h("p", "dim", pg.done + " / " + pg.total + " 준비 완료"));
        }
        if (x.stage !== "RECEIVING") {
          var ap = h("label", "check"), cb = h("input", null, null, { type: "checkbox" });
          cb.checked = x.stage === "APPLIED";
          cb.addEventListener("change", function () { S.setStage(b.id, cb.checked ? "APPLIED" : "PREPARING"); saved(); });
          ap.style.color = "var(--text)"; ap.style.marginTop = "10px";
          add(ap, cb, h("span", null, "신청 완료"));
          add(c, ap);
        }
        var fd = fold("신청·수혜 상태 변경");
        add(fd, h("p", "dim", "실제 신청·선정 여부를 직접 기록해 주세요."));
        var ch = h("div", "chips wrap");
        Object.keys(STAGE_LABEL).forEach(function (s) {
          var k = h("button", "chip" + (s === x.stage ? " on" : ""), STAGE_LABEL[s], { type: "button", "aria-pressed": String(s === x.stage) });
          k.addEventListener("click", function () { S.setStage(b.id, s); saved(); });
          ch.appendChild(k);
        });
        add(fd, ch);
        add(c, fd);
        add(c, link(x.stage === "PREPARING" ? "이어서 준비하기" : "서류 준비", "#prep/" + b.id, "btn"),
          btn("저장 해제", "btn sub", function () {
            if ((x.stage !== "SAVED" || x.checks.length) && !confirm("준비 기록이 있어요. 저장을 해제할까요?")) return;
            S.toggleSaved(b.id); saved();
          }));
        add(root, c);
      });
      show(root);
    });
  }

  /* ---------- prep ---------- */
  function prep(id) {
    A.getBenefit(id).then(function (r) {
      var b = r.data;
      if (!b) { show(empty("혜택을 찾을 수 없어요."), link("홈으로", "#home", "btn sub")); return; }
      if (!isSaved(b.id)) ensurePrep(b);
      var e = savedEntry(b.id);
      var items = L.prepItems(b);
      var done = items.filter(function (i) { return e.checks.indexOf(i.id) >= 0; }).length;
      var pct = Math.round(done * 100 / items.length);
      var root = h("div");
      add(root, back(), h("h2", null, b.name + " 서류 준비"), h("p", null, "진행률 " + pct + "%"));
      var bar = h("div", "bar"), fill = h("i"); fill.style.width = pct + "%"; add(bar, fill); add(root, bar);
      items.forEach(function (i) {
        var l = h("label", "check"), cb = h("input", null, null, { type: "checkbox" });
        cb.checked = e.checks.indexOf(i.id) >= 0;
        cb.addEventListener("change", function () { S.toggleCheck(b.id, i.id); prep(id); });
        l.style.color = "var(--text)"; l.style.marginTop = "0";
        add(l, cb, h("span", null, i.text));
        add(root, l);
      });
      if (done === items.length) {
        if (b.officialUrl) add(root, link("공식 페이지에서 신청하기", b.officialUrl, "btn", true));
        if (e.stage !== "APPLIED" && e.stage !== "RECEIVING")
          add(root, btn("직접 신청을 마쳤어요", "btn sub", function () { S.setStage(b.id, "APPLIED"); go("#saved"); }));
      }
      show(root);
    });
  }

  /* ---------- road ---------- */
  function roadmapInto(box) {
    var p = S.get().profile;
    if (location.protocol === "file:" || !p || p.age == null || p.age === "") return;
    fetch("/api/roadmap", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ age: p.age, income: p.income, sido: p.sido, sigungu: p.sigungu }) })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || !d.ok || !d.roadmap.phases.length) return;
        d.roadmap.phases.forEach(function (ph) {
          add(box, h("h3", null, ph.label + " · " + man(ph.total)));
          ph.policies.forEach(function (x) {
            add(box, h("p", null, x.title + " · " + x.start.slice(0, 7) + "~" + x.end.slice(0, 7) + " · " + man(x.total)));
          });
        });
      }).catch(function () {});
  }
  function road() {
    A.getMatches().then(function (r) {
      var m = r.data, now = new Date();
      var groups = [["마감 전에 확인", []], ["준비 중", []], ["필요할 때 확인", []], ["신청한 혜택", []]];
      var all = m[0].concat(m[1]);
      all.forEach(function (x) {
        var e = savedEntry(x.benefit.id), st = e && e.stage;
        var i = (st === "APPLIED" || st === "RECEIVING") ? 3 : st === "PREPARING" ? 1 : L.dday(x.benefit, now) ? 0 : 2;
        groups[i][1].push(x.benefit);
      });
      var root = h("div");
      add(root, tab3("#road"), title("수혜 로드맵"));
      var rmBox = h("div");
      add(root, rmBox);
      roadmapInto(rmBox);
      add(root, periodFold(all.map(function (x) { return x.benefit; })));
      groups.forEach(function (g) {
        add(root, h("h3", null, g[0] + " " + g[1].length + "건"));
        if (!g[1].length) add(root, h("p", "dim", "해당하는 혜택이 없어요."));
        g[1].forEach(function (b) {
          var c = card(b), dd = L.dday(b, now);
          if (dd) c.insertBefore(h("span", "badge", dd), c.firstChild);
          add(root, c, supportFold(b));
        });
      });
      show(root);
    });
  }

  /* ---------- schedule ---------- */
  function schedule() {
    A.getSaved().then(function (r) {
      var list = r.data.map(function (x) { return x.benefit; });
      var root = h("div");
      add(root, back(), title("저장한 혜택 일정"), h("p", "dim", "보관함에 저장한 혜택과 준비 상황을 모았어요."));
      if (!list.length) { add(root, empty("아직 담은 혜택이 없어요.")); show(root); return; }
      add(root, periodFold(list));
      r.data.forEach(function (x) {
        var c = card(x.benefit);
        if (x.stage === "PREPARING") {
          var pg = progress(x.benefit, x);
          add(c, barOf(pg.pct), h("p", "dim", pg.done + " / " + pg.total + " 준비 완료"));
        }
        add(root, c, supportFold(x.benefit));
      });
      show(root);
    });
  }

  /* ---------- profile ---------- */
  function profile() {
    Promise.all([A.getRecent(), A.listBenefits({}), A.getCategories()]).then(function (r) {
      var st = S.get(), p = st.profile, all = r[1].data;
      var root = h("div");
      var ph = h("div", "phead"), pl = h("div");
      var sumTxt = "조건을 입력해 주세요";
      if (st.entered && p) {
        var parts = [];
        if (p.sido) parts.push(p.sido + (p.sigungu ? " " + p.sigungu : ""));
        if (p.age != null) parts.push("만 " + p.age + "세");
        if (parts.length) sumTxt = parts.join(" · ");
      }
      add(pl, h("div", "pn", "내 정보"), h("div", "ps", sumTxt));
      add(ph, pl, link("프로필 편집 ›", "#match"));
      add(root, ph, link("수혜 로드맵 보기", "#road", "btn sub"));
      var rh = h("div", "crow2"); rh.style.marginTop = "30px";
      add(rh, h("h2", null, "최근 본 혜택"), link("전체 보기 ›", "#search"));
      rh.firstChild.style.margin = "0 0 12px";
      add(root, rh);
      if (!r[0].data.length) add(root, empty("최근 본 혜택이 없어요."));
      else add(root, posterGrid(r[0].data, function (b) { return "#benefit/" + b.id; }));

      /* 나의 준비물 */
      var names = L.documentNames(all);
      if (names.length) {
        var have = (st.docs || []).filter(function (n) { return names.indexOf(n) >= 0; });
        add(root, title("나의 준비물"));
        var fd = fold("보유 서류 " + have.length + "개");
        var sum = fd.firstChild;
        add(fd, h("p", "dim", "파일을 올리지 않고 보유 여부만 기록해요."));
        names.forEach(function (n) {
          var l = h("label", "check"), cb = h("input", null, null, { type: "checkbox" });
          cb.checked = have.indexOf(n) >= 0;
          cb.addEventListener("change", function () {
            var cur = (S.get().docs || []).filter(function (x) { return x !== n; });
            if (cb.checked) cur.push(n);
            S.set({ docs: cur });
            sum.textContent = "보유 서류 " + cur.filter(function (x) { return names.indexOf(x) >= 0; }).length + "개";
          });
          l.style.color = "var(--text)"; l.style.marginTop = "0";
          add(l, cb, h("span", null, n));
          add(fd, l);
        });
        add(root, fd);
      }

      /* 내 설정 */
      add(root, title("내 설정"));
      var cats = r[2].data.filter(function (c) { return c.name !== "전체"; });
      var fi = fold("관심 분야");
      var shown = h("p", "dim");
      var picked = (st.interests || []).slice();
      function showPicked() { shown.textContent = picked.length ? "선택: " + picked.join(", ") : "선택한 분야가 없어요."; }
      showPicked();
      add(fi, shown);
      var cc = h("div", "chips wrap");
      cats.forEach(function (c) {
        var on = picked.indexOf(c.name) >= 0;
        var k = h("button", "chip" + (on ? " on" : ""), c.name, { type: "button", "aria-pressed": String(on) });
        k.addEventListener("click", function () {
          var i = picked.indexOf(c.name);
          if (i >= 0) picked.splice(i, 1); else picked.push(c.name);
          S.set({ interests: picked.slice() });
          var now = i < 0;
          k.className = "chip" + (now ? " on" : ""); k.setAttribute("aria-pressed", String(now));
          showPicked();
        });
        cc.appendChild(k);
      });
      add(fi, cc);
      add(root, fi);
      var sw = h("label", "switch"), tg = h("input", null, null, { type: "checkbox", role: "switch" });
      tg.checked = st.alertOn !== false;
      tg.addEventListener("change", function () { S.set({ alertOn: tg.checked }); });
      add(sw, h("span", null, "신청 마감 알림"), tg);
      add(root, sw, h("p", "dim", "신청 마감 7일 전과 하루 전에 보관함에서 알려드려요."));

      /* 기록 및 데이터 관리 */
      add(root, title("기록 및 데이터 관리"));
      add(root, btn("모든 정보 초기화", "btn sub", function () {
        if (confirm("저장한 조건과 보관함을 모두 지울까요?")) { S.reset(); profile(); }
      }), h("p", "dim", "변경 사항은 이 브라우저에 저장돼요."));
      show(root);
    });
  }

  return { home: home, search: search, benefit: benefit, webtoon: webtoon, match: match, saved: saved, prep: prep, road: road, combo: combo, schedule: schedule, profile: profile };
})();
