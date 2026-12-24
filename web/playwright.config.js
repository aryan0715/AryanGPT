import { defineConfig } from "@playwright/test";
export default defineConfig({
  workers: 1,
  timeout: 90000,
  use: { channel: "chrome", baseURL: "http://127.0.0.1:8766" },
  webServer: {
    command:
      "cd .. && ARYAN_DATA=.tools/browser-tests .venv/bin/python -m uvicorn backend.app:app --port 8766 --no-access-log",
    url: "http://127.0.0.1:8766/api/status",
    timeout: 20000,
  },
});
