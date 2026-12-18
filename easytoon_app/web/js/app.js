/* 해시 라우터와 하단 탭 */
(function () {
  var V = window.YIViews;
  var TABS = [
    { name: "home", label: "홈", icon: "home", on: "1" },
    { name: "search", label: "탐색", icon: "search", on: "2" },
    { name: "match", label: "맞춤 혜택", icon: "match", on: "3" },
    { name: "saved", label: "보관함", icon: "saved", on: "4" },
    { name: "profile", label: "MY", icon: "profile", on: "profile" }
  ];
  var TAB_OF = { home: "home", search: "search", match: "match", combo: "match", saved: "saved", prep: "saved", profile: "profile", road: "profile", schedule: "saved" };
  var tabs = document.getElementById("tabs");

  function drawTabs(route) {
    var cur = TAB_OF[route];
    tabs.replaceChildren();
    TABS.forEach(function (t) {
      var a = document.createElement("a");
      a.href = "#" + t.name;
      if (t.name === cur) a.className = "on";
      var img = document.createElement("img");
      img.alt = "";
      img.src = "icons/nav/" + (t.name === cur ? t.on : t.icon) + ".svg";
      var s = document.createElement("span");
      s.textContent = t.label;
      a.appendChild(img); a.appendChild(s);
      tabs.appendChild(a);
    });
  }

  function render() {
    var parts = location.hash.replace(/^#/, "").split("/");
    var route = parts[0];
    if (!V[route]) { location.replace("#home"); return; }
    drawTabs(route);
    window.scrollTo(0, 0);
    try { V[route](parts.slice(1).join("/")); }
    catch (e) { console.error(e); }
  }

  /* 가로 스크롤 막대를 숨겼으니 마우스 휠로 가로 이동 (끝에 닿으면 페이지 세로 스크롤) */
  document.addEventListener("wheel", function (ev) {
    if (ev.ctrlKey || ev.shiftKey || !ev.target.closest) return;
    var el = ev.target.closest(".chips:not(.wrap), .hscroll");
    if (!el || el.scrollWidth <= el.clientWidth) return;
    var d = Math.abs(ev.deltaY) >= Math.abs(ev.deltaX) ? ev.deltaY : ev.deltaX;
    var atStart = el.scrollLeft <= 0, atEnd = el.scrollLeft + el.clientWidth >= el.scrollWidth - 1;
    if ((d < 0 && atStart) || (d > 0 && atEnd) || d === 0) return;
    ev.preventDefault();
    el.scrollLeft += d;
  }, { passive: false });

  window.addEventListener("hashchange", render);
  /* 서버 메모리의 라이브 항목을 읽은 뒤 첫 render. 실패해도(file:// 등) render는 반드시 한다 */
  var started = false;
  function start() { if (started) return; started = true; render(); }
  try {
    if (location.protocol === "http:" || location.protocol === "https:") {
      fetch("/api/live").then(function (r) { return r.json(); })
        .then(function (j) { if (j && j.items && j.items.length) window.YILiveApply(j); })
        .catch(function () {}).then(start);
    } else start();
  } catch (e) { start(); }
})();
