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
  var TAB_OF = { home: "home", search: "search", match: "match", saved: "saved", prep: "saved", profile: "profile", road: "profile", schedule: "saved" };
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

  window.addEventListener("hashchange", render);
  render();
})();
