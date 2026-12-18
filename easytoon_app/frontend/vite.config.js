import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// 기존 프론트(CRA)의 apiConfig.js는 process.env.REACT_APP_API_URL을 읽는다.
// Vite에는 process가 없으므로 값만 치환해 복사한 원본 파일을 수정하지 않고 쓴다.
const API_URL = process.env.MOCK_API_URL || "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  define: { "process.env.REACT_APP_API_URL": JSON.stringify(API_URL) },
  server: { host: "127.0.0.1", port: 5173 },
});
