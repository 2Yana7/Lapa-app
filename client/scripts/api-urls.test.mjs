import assert from "node:assert/strict";
import test from "node:test";
import { resolveApiUrls, PRODUCTION_API_URL, PRODUCTION_API_FALLBACK_URL } from "../lib/api-urls.ts";

test("production PWA always uses its own origin, even with a development .env", () => {
  assert.deepEqual(resolveApiUrls("web", false, "http://127.0.0.1:8000", "https://other.example"), [""]);
});
test("Android release rejects the local address that broke 0.3.0", () => {
  assert.deepEqual(resolveApiUrls("android", false, "http://127.0.0.1:8000"), [PRODUCTION_API_URL, PRODUCTION_API_FALLBACK_URL]);
});
test("release rejects HTTPS localhost and emulator/LAN addresses too", () => {
  for (const host of ["localhost", "127.0.0.1", "10.0.2.2", "192.168.1.12", "172.16.0.1", "[::1]"]) {
    assert.deepEqual(resolveApiUrls("android", false, `https://${host}:8000`), [PRODUCTION_API_URL, PRODUCTION_API_FALLBACK_URL]);
  }
});
test("native release has two working defaults without any environment", () => {
  assert.deepEqual(resolveApiUrls("android", false), [PRODUCTION_API_URL, PRODUCTION_API_FALLBACK_URL]);
});
test("development keeps a configured local backend", () => {
  assert.deepEqual(resolveApiUrls("web", true, "http://127.0.0.1:8000"), ["http://127.0.0.1:8000"]);
  assert.deepEqual(resolveApiUrls("android", true, "http://192.168.1.12:8000"), ["http://192.168.1.12:8000"]);
});
test("configured public HTTPS endpoints are normalized and deduplicated", () => {
  assert.deepEqual(resolveApiUrls("android", false, "https://pets.fufiq.com/", "https://pets.fufiq.com"), [PRODUCTION_API_URL]);
});
