// KimCat / GNCN Operations Suite Extension v2.0 — MV3 Background Service Worker
// Safely proxies localhost:8788 calls (avoids HTTPS->HTTP mixed-content block on seller-vn.tiktok.com).
// Strictly supports ONLY B-shop (7494953502464379278) & C-shop (7495154641057121753, ZERO Ads!).

const LOCAL_BASE = "http://127.0.0.1:8788";
const B_SHOP_ID = "7494953502464379278";
const C_SHOP_ID = "7495154641057121753";

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || msg.ns !== "KC_B_TURBO_BG") return false;

  (async () => {
    try {
      if (msg.action === "bootstrap") {
        const sid = String(msg.shop_id || "");
        if (sid !== B_SHOP_ID) {
          sendResponse({ ok: false, error: `L0拦截：旧版bootstrap仅支持B店(${B_SHOP_ID})，当前=${sid}` });
          return;
        }
        const r = await fetch(`${LOCAL_BASE}/api/b_affiliate_turbo/bootstrap?shop_id=${encodeURIComponent(sid)}`, {
          method: "GET",
          cache: "no-store",
        });
        sendResponse(await r.json());
        return;
      }

      if (msg.action === "bootstrap_v2") {
        const sid = String(msg.shop_id || "");
        if (sid !== B_SHOP_ID && sid !== C_SHOP_ID) {
          sendResponse({ ok: false, error: `L0拦截：仅支持B店(${B_SHOP_ID})或C店(${C_SHOP_ID})，当前=${sid}` });
          return;
        }
        const r = await fetch(
          `${LOCAL_BASE}/api/b_affiliate_turbo/bootstrap?shop_id=${encodeURIComponent(sid)}&allow_c_shop=1`,
          { method: "GET", cache: "no-store" }
        );
        sendResponse(await r.json());
        return;
      }

      if (msg.action === "suite_overview") {
        const q = msg.refresh ? "?refresh=1" : "";
        const r = await fetch(`${LOCAL_BASE}/api/ops_suite/overview${q}`, {
          method: "GET",
          cache: "no-store",
        });
        sendResponse(await r.json());
        return;
      }

      const postRoutes = {
        log_batch: "/api/b_affiliate_turbo/log_batch",
        report_captcha: "/api/b_affiliate_turbo/report_captcha",
        save_contacts: "/api/ops_suite/m2_affiliate/save_contacts",
        sync_catalog: "/api/ops_suite/m3_catalog/sync",
        score_samples: "/api/ops_suite/m4_samples/score",
        sync_samples: "/api/ops_suite/m4_samples/sync",
        trigger_sample_v4_sync: "/api/sample_audit/sync",
      };

      if (postRoutes[msg.action]) {
        const r = await fetch(`${LOCAL_BASE}${postRoutes[msg.action]}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(msg.payload || {}),
        });
        sendResponse(await r.json());
        return;
      }

      sendResponse({ ok: false, error: "Unknown action: " + msg.action });
    } catch (err) {
      sendResponse({ ok: false, error: `本地服务 :8788 不可达: ${String(err)}` });
    }
  })();

  return true;
});
