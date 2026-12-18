// 기존 ExclusionGraphPage를 그대로 띄우는 최소 실행 틀.
// 실제 앱(DashboardPage)이 하는 일 중 이 페이지에 필요한 두 가지만 대신한다:
//   1) 최적 조합 결과를 selectedSubsidies({정책id: true})로 넘기기
//   2) hasOptimized=true로 넘기기
// 정책 목록은 페이지가 직접 GET /policies/ 로 가져온다(목 백엔드가 응답).
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import ExclusionGraphPage from "./pages/ExclusionGraphPage";
import { getApiBaseUrl } from "./lib/apiConfig";

function App() {
  const [cases, setCases] = useState([]);
  const [active, setActive] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(`${getApiBaseUrl()}/mock/cases`)
      .then((r) => r.json())
      .then(setCases)
      .catch(() => setError("목 백엔드(127.0.0.1:8000)에 연결할 수 없습니다. python -m easytoon_app.mock_backend 를 먼저 실행하세요."));
  }, []);

  if (error) return <p style={{ padding: 24, color: "#c62828" }}>{error}</p>;
  if (cases.length === 0) return <p style={{ padding: 24 }}>불러오는 중…</p>;

  const c = cases[active];
  return (
    <div style={{ fontFamily: "'Malgun Gothic', sans-serif" }}>
      <div style={{ display: "flex", gap: 8, padding: "12px 16px", alignItems: "center", flexWrap: "wrap" }}>
        {cases.map((x, i) => (
          <button
            key={x.name}
            onClick={() => setActive(i)}
            style={{
              padding: "6px 14px", borderRadius: 8, cursor: "pointer", fontSize: 13,
              border: i === active ? "2px solid #2e7d32" : "1px solid #ccc",
              background: i === active ? "#e8f5e9" : "#fff", fontWeight: i === active ? 700 : 400,
            }}
          >
            {x.name} 거주
          </button>
        ))}
        <span style={{ fontSize: 12, color: "#666", marginLeft: 8 }}>
          {c.args.age}세 · 중위소득 {c.args.income}% · 총 수혜액 {c.total_benefit.toLocaleString()}원
          {" · "}기대값 {c.ok ? "일치 ✓" : "불일치 ✗"}
        </span>
      </div>
      <ExclusionGraphPage selectedSubsidies={c.selectedSubsidies} hasOptimized={true} />
    </div>
  );
}

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
