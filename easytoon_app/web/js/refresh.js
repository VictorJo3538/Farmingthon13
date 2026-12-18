/* 새로고침 버튼 로직. 외부 호출은 사용자가 확인창에서 승인한 뒤 post()를 부를 때만 일어난다. */
(function (root) {
  var MSG = "저장된 데이터 대신 공공 API에서 새로 받고 LLM을 최대 5건 호출합니다. 진행할까요?";

  function onClick(deps) {
    if (!deps.confirm(MSG)) return Promise.resolve("cancel");
    deps.setBusy(true);
    return deps.post().then(function (res) {
      deps.setBusy(false);
      if (res && res.ok) { deps.done(res); return "ok"; }
      deps.fail((res && res.error) || "새로고침에 실패했어요. 기존 데이터를 그대로 씁니다.");
      return "fail";
    }, function () {
      deps.setBusy(false);
      deps.fail("서버에 연결하지 못했어요. 기존 데이터를 그대로 씁니다.");
      return "fail";
    });
  }

  /* 서버 상태 확인(로컬 서버에만 묻는다). 파일로 열었거나 서버가 없으면 enabled=false. */
  function status(fetchFn, protocol) {
    if (protocol !== "http:" && protocol !== "https:") return Promise.resolve(false);
    return fetchFn("/api/status").then(function (r) { return r.json(); })
      .then(function (j) { return !!(j && j.enabled); }, function () { return false; });
  }

  root.YIRefresh = { MSG: MSG, onClick: onClick, status: status };
  if (typeof module !== "undefined") module.exports = root.YIRefresh;
})(typeof window !== "undefined" ? window : globalThis);
