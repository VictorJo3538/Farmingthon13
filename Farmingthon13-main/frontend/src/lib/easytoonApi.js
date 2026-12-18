// 청년이지툰 백엔드(backend/easytoon/) 호출 모음
import { getApiBaseUrl } from "./apiConfig";
import { supabase } from "./supabaseClient";

async function readResponse(response) {
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail || data?.message;
    throw new Error(
      typeof detail === "string" ? detail : `요청에 실패했습니다. (${response.status})`,
    );
  }
  return data;
}

function authHeader() {
  return { Authorization: `Bearer ${localStorage.getItem("access_token")}` };
}

/** 정책 한 건의 필요 서류 목록 (서류마다 동의 생략 / 모의 발급 / 업로드 방식 포함) */
export async function fetchDocumentChecklist(policyId) {
  const res = await fetch(`${getApiBaseUrl()}/documents/checklist/${policyId}`);
  return readResponse(res);
}

/** 서류 1건 처리. consent=true면 동의 처리, file이 있으면 업로드 */
export async function processDocument({ doc, consent = false, file = null }) {
  const { data } = await supabase.auth.getSession();
  const form = new FormData();
  form.append("user_id", data?.session?.user?.id || "anonymous");
  form.append("doc_key", doc.doc_key);
  form.append("doc_name", doc.name);
  form.append("method", doc.method);
  form.append("consent", consent ? "true" : "false");
  if (file) form.append("file", file);

  const res = await fetch(`${getApiBaseUrl()}/documents/process`, {
    method: "POST",
    body: form,
  });
  return readResponse(res);
}

/** DB 정책으로 웹툰 생성. 처음 만들면 수 분 걸리고, 같은 정책·톤은 저장본을 바로 돌려줌 */
export async function generatePolicyWebtoon(policyId, visualTone = "", force = false) {
  const res = await fetch(
    `${getApiBaseUrl()}/webtoon/generate/from-policy/${policyId}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeader() },
      body: JSON.stringify({ visual_tone: visualTone, force }),
    },
  );
  const data = await readResponse(res);
  return { ...data, png_full_url: `${getApiBaseUrl()}${data.png_url}` };
}
