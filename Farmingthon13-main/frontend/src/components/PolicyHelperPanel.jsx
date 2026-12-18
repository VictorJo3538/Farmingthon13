// 청년이지툰: 정책 상세 패널 안의 "필요 서류 준비" + "웹툰으로 보기"
import { useEffect, useState } from "react";
import { getEntry, isDocReady, useEasytoonStore } from "../store/easytoonStore";
import "./PolicyHelperPanel.css";

const TONES = [
  "자동",
  "따뜻한 일상",
  "청량한 낮",
  "차분한 도시",
  "자연광 리얼리즘",
  "저채도 드라마",
  "선명한 팝",
  "야간 네온",
];

const METHOD_LABEL = {
  EXEMPT_BY_CONSENT: "동의하면 제출 생략",
  MOCK_AUTO_ISSUE: "동의하면 자동 발급 (데모)",
  MANUAL_UPLOAD: "직접 발급 후 업로드",
};

const STATUS_LABEL = {
  EXEMPTED: "생략됨",
  ISSUED: "발급됨",
  UPLOADED: "업로드됨",
  NEED_CONSENT: "동의 필요",
  NEED_UPLOAD: "업로드 필요",
  ERROR: "실패",
};

function PolicyHelperPanel({ policy }) {
  const entry = useEasytoonStore((s) => getEntry(s, policy.id));
  const loadChecklist = useEasytoonStore((s) => s.loadChecklist);
  const handleDocument = useEasytoonStore((s) => s.handleDocument);
  const makeWebtoon = useEasytoonStore((s) => s.makeWebtoon);

  return (
    <div className="ezt-panel">
      <DocumentSection
        policy={policy}
        entry={entry}
        onLoad={() => loadChecklist(policy.id)}
        onHandle={(doc, opts) => handleDocument(policy.id, doc, opts)}
      />
      <WebtoonSection
        entry={entry}
        onMake={(tone, force) => makeWebtoon(policy.id, tone === "자동" ? "" : tone, force)}
      />
    </div>
  );
}

function DocumentSection({ policy, entry, onLoad, onHandle }) {
  const { checklist, docs } = entry;
  const list = checklist.data?.document_list || [];
  const actionable = list.filter((d) => d.doc_key !== "contact_required");
  const doneCount = actionable.filter((d) => isDocReady(docs[d.doc_key])).length;

  return (
    <section className="ezt-section">
      <div className="ezt-section-head">
        <span className="detail-label">신청 서류 준비</span>
        {checklist.status === "success" && actionable.length > 0 && (
          <span className={`ezt-progress${doneCount === actionable.length ? " done" : ""}`}>
            {doneCount === actionable.length ? "서류 준비 완료" : `${doneCount} / ${actionable.length} 준비`}
          </span>
        )}
      </div>

      {checklist.status === "idle" && (
        <button className="ezt-btn" onClick={onLoad}>필요 서류 확인하기</button>
      )}
      {checklist.status === "loading" && <p className="ezt-muted">서류 목록을 정리하고 있어요…</p>}
      {checklist.status === "error" && (
        <p className="ezt-error">
          {checklist.error} <button className="ezt-link-btn" onClick={onLoad}>다시 시도</button>
        </p>
      )}

      {checklist.status === "success" && (
        <>
          {!checklist.data.documents_found && (
            <p className="ezt-muted">
              입력 자료에 제출 서류가 적혀 있지 않아요. 공식 공고나 접수처에서 확인하세요.
            </p>
          )}
          <ul className="ezt-doc-list">
            {list.map((doc) => (
              <DocumentRow
                key={doc.doc_key + doc.name}
                doc={doc}
                state={docs[doc.doc_key]}
                sourceUrl={policy.source_url}
                onHandle={onHandle}
              />
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function DocumentRow({ doc, state, sourceUrl, onHandle }) {
  const ready = isDocReady(state);
  const loading = state?.loading;

  let action = null;
  if (doc.doc_key === "contact_required") {
    action = sourceUrl ? (
      <a className="detail-link" href={sourceUrl} target="_blank" rel="noopener noreferrer">
        공식 안내 보기 →
      </a>
    ) : null;
  } else if (!ready && doc.method === "MANUAL_UPLOAD") {
    action = (
      <label className={`ezt-btn ezt-btn-small${loading ? " disabled" : ""}`}>
        {loading ? "올리는 중…" : "파일 올리기"}
        <input
          type="file"
          hidden
          disabled={loading}
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) onHandle(doc, { file });
            e.target.value = "";
          }}
        />
      </label>
    );
  } else if (!ready) {
    action = (
      <button
        className="ezt-btn ezt-btn-small"
        disabled={loading}
        onClick={() => onHandle(doc, { consent: true })}
      >
        {loading ? "처리 중…" : doc.method === "MOCK_AUTO_ISSUE" ? "동의하고 발급" : "동의하고 생략"}
      </button>
    );
  }

  return (
    <li className={`ezt-doc${ready ? " ready" : ""}`}>
      <div className="ezt-doc-info">
        <span className="ezt-doc-name">{doc.name}</span>
        {doc.doc_key !== "contact_required" && (
          <span className="ezt-doc-method">{METHOD_LABEL[doc.method] || doc.method}</span>
        )}
        {state?.status === "ERROR" && <span className="ezt-error">{state.message}</span>}
      </div>
      <div className="ezt-doc-action">
        {state?.status && <span className={`ezt-chip ${ready ? "ok" : ""}`}>{STATUS_LABEL[state.status] || state.status}</span>}
        {action}
      </div>
    </li>
  );
}

function WebtoonSection({ entry, onMake }) {
  const { webtoon } = entry;
  const [tone, setTone] = useState("자동");
  const elapsed = useElapsed(webtoon.startedAt);
  const loading = webtoon.status === "loading";
  const data = webtoon.data;

  return (
    <section className="ezt-section">
      <div className="ezt-section-head">
        <span className="detail-label">웹툰으로 보기</span>
      </div>

      <div className="ezt-webtoon-controls">
        <select className="ezt-select" value={tone} onChange={(e) => setTone(e.target.value)} disabled={loading}>
          {TONES.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
        <button className="ezt-btn" disabled={loading} onClick={() => onMake(tone, false)}>
          {loading ? "그리는 중…" : data ? "이 톤으로 보기" : "웹툰 만들기"}
        </button>
        {data && !loading && (
          <button className="ezt-link-btn" onClick={() => onMake(tone, true)}>새로 그리기</button>
        )}
      </div>

      {loading && (
        <p className="ezt-muted" role="status">
          대본을 쓰고 컷을 그리는 중이에요. 처음 만들 때는 2~5분 걸려요. ({elapsed}초)
          <br />다른 정책을 봐도 계속 진행돼요.
        </p>
      )}
      {webtoon.status === "error" && <p className="ezt-error">{webtoon.error}</p>}

      {data && (
        <div className="ezt-webtoon-result">
          <p className="ezt-webtoon-title">{data.title}</p>
          <p className="ezt-muted">{data.one_liner}</p>
          <div className="ezt-webtoon-frame">
            <img src={data.png_full_url} alt={`${data.title} 웹툰`} />
          </div>
          <a className="detail-link" href={data.png_full_url} target="_blank" rel="noopener noreferrer">
            새 창에서 크게 보기 →
          </a>
        </div>
      )}
    </section>
  );
}

function useElapsed(startedAt) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (!startedAt) return undefined;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [startedAt]);
  return startedAt ? Math.max(0, Math.floor((now - startedAt) / 1000)) : 0;
}

export default PolicyHelperPanel;
