// KimCat B-Shop Affiliate Turbo — MV3 Background Service Worker
// Safely proxies localhost:8788 calls (avoids HTTPS->HTTP mixed-content block on seller-vn.tiktok.com).

const LOCAL_BASE = "http://127.0.0.1:8788";
const B_SHOP_ID = "7494953502464379278";

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || msg.ns !== "KC_B_TURBO_BG") return false;

  (async () => {
    try {
      if (msg.action === "bootstrap") {
        const sid = String(msg.shop_id || "");
        if (sid !== B_SHOP_ID) {
          sendResponse({ ok: false, error: `L0拦截：仅支持B店(${B_SHOP_ID})，当前=${sid}` });
          return;
        }
        const r = await fetch(`${LOCAL_BASE}/api/b_affiliate_turbo/bootstrap?shop_id=${encodeURIComponent(sid)}`, {
          method: "GET",
          cache: "no-store",
        });
        const j = await r.json();
        sendResponse(j);
        return;
      }

      if (msg.action === "log_batch") {
        const r = await fetch(`${LOCAL_BASE}/api/b_affiliate_turbo/log_batch`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(msg.payload || {}),
        });
        const j = await r.json();
        sendResponse(j);
        return;
      }

      if (msg.action === "report_captcha") {
        const r = await fetch(`${LOCAL_BASE}/api/b_affiliate_turbo/report_captcha`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(msg.payload || {}),
        });
        const j = await r.json();
        sendResponse(j);
        return;
      }

      sendResponse({ ok: false, error: "Unknown action" });
    } catch (err) {
      sendResponse({ ok: false, error: `本地服务 :8788 不可达: ${String(err)}` });
    }
  })();

  return true; // keep channel open for async response
});
