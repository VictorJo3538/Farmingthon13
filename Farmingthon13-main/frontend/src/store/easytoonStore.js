// 정책별 서류 준비·웹툰 상태 저장소.
// SubsidyList 안의 상세 패널은 부모가 다시 그려질 때마다 새로 마운트되므로,
// 몇 분 걸리는 웹툰 생성 결과가 사라지지 않게 상태를 컴포넌트 밖(zustand)에 둔다.
import { create } from "zustand";
import {
  fetchDocumentChecklist,
  generatePolicyWebtoon,
  processDocument,
} from "../lib/easytoonApi";

const READY_STATUSES = new Set(["EXEMPTED", "ISSUED", "UPLOADED"]);

// 셀렉터가 매번 새 객체를 돌려주면 zustand v5에서 무한 렌더가 나므로 빈 값은 상수 하나를 공유한다.
// (갱신할 때는 항상 새 객체를 만들어 넣으므로 이 상수가 바뀌지 않는다.)
const EMPTY_ENTRY = Object.freeze({
  checklist: { status: "idle", data: null, error: "" },
  docs: {}, // doc_key -> { loading, status, message }
  webtoon: { status: "idle", data: null, error: "", startedAt: null },
});

export const useEasytoonStore = create((set, get) => {
  const patch = (policyId, updater) =>
    set((state) => {
      const prev = state.byPolicy[policyId] || EMPTY_ENTRY;
      return { byPolicy: { ...state.byPolicy, [policyId]: updater(prev) } };
    });

  return {
    byPolicy: {},

    loadChecklist: async (policyId) => {
      const cur = get().byPolicy[policyId]?.checklist;
      if (cur?.status === "loading" || cur?.status === "success") return;
      patch(policyId, (e) => ({ ...e, checklist: { status: "loading", data: null, error: "" } }));
      try {
        const data = await fetchDocumentChecklist(policyId);
        patch(policyId, (e) => ({ ...e, checklist: { status: "success", data, error: "" } }));
      } catch (err) {
        patch(policyId, (e) => ({
          ...e,
          checklist: { status: "error", data: null, error: err.message },
        }));
      }
    },

    handleDocument: async (policyId, doc, { consent = false, file = null } = {}) => {
      const setDoc = (value) =>
        patch(policyId, (e) => ({ ...e, docs: { ...e.docs, [doc.doc_key]: value } }));
      const prev = get().byPolicy[policyId]?.docs?.[doc.doc_key] || {};
      setDoc({ ...prev, loading: true });
      try {
        const result = await processDocument({ doc, consent, file });
        setDoc({ loading: false, status: result.status, message: result.message });
      } catch (err) {
        setDoc({ loading: false, status: "ERROR", message: err.message });
      }
    },

    makeWebtoon: async (policyId, visualTone, force = false) => {
      if (get().byPolicy[policyId]?.webtoon?.status === "loading") return;
      patch(policyId, (e) => ({
        ...e,
        webtoon: { status: "loading", data: e.webtoon.data, error: "", startedAt: Date.now() },
      }));
      try {
        const data = await generatePolicyWebtoon(policyId, visualTone, force);
        patch(policyId, (e) => ({
          ...e,
          webtoon: { status: "success", data, error: "", startedAt: null },
        }));
      } catch (err) {
        patch(policyId, (e) => ({
          ...e,
          webtoon: { status: "error", data: e.webtoon.data, error: err.message, startedAt: null },
        }));
      }
    },
  };
});

export function getEntry(state, policyId) {
  return state.byPolicy[policyId] || EMPTY_ENTRY;
}

export function isDocReady(docState) {
  return READY_STATUSES.has(docState?.status);
}
