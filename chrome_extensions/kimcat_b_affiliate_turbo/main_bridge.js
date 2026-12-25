// KimCat B-Shop Affiliate Turbo — MAIN World API Bridge
// Runs in TikTok Affiliate page's MAIN world so TikTok's own window.fetch interceptor
// automatically signs every /api/v1/oec/affiliate/* call with fresh X-Bogus / X-Gnarly / msToken.
// Strictly locked to B-shop (Kim Cát Tâm Điện: 7494953502464379278).

(function () {
  if (window.__KC_B_TURBO_MAIN_INSTALLED__) return;
  window.__KC_B_TURBO_MAIN_INSTALLED__ = true;

  const B_SHOP_ID = "7494953502464379278";
  const NS_REQ = "KC_B_TURBO_MAIN_REQ";
  const NS_RES = "KC_B_TURBO_MAIN_RES";

  function baseQuery() {
    return (
      "locale=zh-CN&language=zh-CN&oec_seller_id=" + B_SHOP_ID +
      "&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance"
    );
  }

  function hasDomCaptcha() {
    try {
      const txt = (document.body && document.body.innerText) || "";
      if (
        txt.includes("请完成下列验证后继续") ||
        txt.includes("按住左边按钮拖动") ||
        txt.includes("拖动滑块") ||
        txt.includes("Verify to continue")
      ) {
        return true;
      }
      const cap = document.querySelector(
        ".secsdk-captcha-drag-wrapper, #captcha_container, [id*='captcha-verify'], iframe[src*='captcha']"
      );
      if (cap) {
        const r = cap.getBoundingClientRect();
        if (r.width > 80 && r.height > 80) return true;
      }
    } catch (_e) {}
    return false;
  }

  async function apiCall(path, method, bodyObj) {
    if (hasDomCaptcha()) {
      return { ok: false, captcha: true, code: -999, message: "DOM检测到滑块验证弹窗，已立即熔断！" };
    }
    const sep = path.includes("?") ? "&" : "?";
    const url = path + sep + baseQuery();
    const opts = {
      method: method || "POST",
      credentials: "include",
      headers: { "content-type": "application/json" },
    };
    if (opts.method === "POST") {
      opts.body = JSON.stringify(bodyObj || {});
    }
    const resp = await window.fetch(url, opts);
    const text = await resp.text();
    let data = {};
    try {
      data = JSON.parse(text);
    } catch (_e) {
      return { ok: false, status: resp.status, code: -1, message: text.slice(0, 200) };
    }
    const code = Number(data && data.code !== undefined ? data.code : -1);
    const msg = String((data && (data.message || data.msg)) || "");
    const captchaHit =
      resp.status === 429 ||
      code === 10000 ||
      /captcha|verify|risk|频繁|验证/i.test(msg) ||
      hasDomCaptcha();
    return {
      ok: resp.ok && code === 0 && !captchaHit,
      status: resp.status,
      code,
      message: msg,
      captcha: captchaHit,
      data,
    };
  }

  async function handleAction(action, params) {
    if (action === "get_shop_and_quota") {
      const shop = await apiCall("/api/v1/oec/affiliate/seller/shop/info", "GET");
      const shopId = String((((shop.data || {}).shop_info) || {}).shop_id || "");
      const shopName = String((((shop.data || {}).shop_info) || {}).shop_name || "");
      if (shopId && shopId !== B_SHOP_ID) {
        return { ok: false, wrong_shop: true, shop_id: shopId, shop_name: shopName };
      }
      const [quota, rate] = await Promise.all([
        apiCall("/api/v1/oec/affiliate/seller/quota/info", "POST", {}),
        apiCall("/api/v1/oec/affiliate/seller/invitation_group/rate_limit_info", "POST", {}),
      ]);
      return {
        ok: true,
        shop_id: shopId || B_SHOP_ID,
        shop_name: shopName || "Kim Cát Tâm Điện",
        quota: (quota.data && quota.data.data) || {},
        rate_limit: (rate.data && rate.data.data) || {},
      };
    }

    if (action === "find_creators") {
      const p = params || {};
      const pagination = { size: Number(p.size || 20), page: Number(p.page || 0) };
      if (p.search_key) pagination.search_key = String(p.search_key);
      if (p.next_item_cursor !== undefined && p.next_item_cursor !== null && p.page > 0) {
        pagination.next_item_cursor = Number(p.next_item_cursor);
      }
      const filterParams = {};
      if (p.not_invited_90d !== false) filterParams.has_invited_before_90d = true;
      if (Array.isArray(p.creator_levels) && p.creator_levels.length > 0) {
        filterParams.creator_levels = p.creator_levels.map(Number);
      }
      if (Array.isArray(p.category_ids) && p.category_ids.length > 0) {
        filterParams.product_category_ids = p.category_ids.map(String);
      }
      const payload = {
        query: String(p.query || ""),
        pagination,
        filter_params: filterParams,
        algorithm: Number(p.algorithm || 1),
      };
      return await apiCall("/api/v1/oec/affiliate/creator/marketplace/find", "POST", payload);
    }

    if (action === "search_creator_handle") {
      const h = String((params && params.handle) || "").trim().replace(/^@/, "");
      return await apiCall("/api/v1/oec/affiliate/seller/invitation_group/search/creator", "POST", {
        query: h,
        size: 20,
        offset: 0,
        hasMore: true,
        need_live_permission: true,
      });
    }

    if (action === "conflict_check") {
      const p = params || {};
      const pid = String(p.product_id || "");
      const oecIds = (p.creator_oec_ids || []).map((id) => ({
        base_info: { creator_oec_id: String(id) },
        status: 1,
      }));
      return await apiCall("/api/v1/oec/affiliate/seller/invitation_group/conflict_check", "POST", {
        invitation: {
          product_list: [{ product_id: pid }],
          creator_id_list: oecIds,
          group_type: 1,
        },
      });
    }

    if (action === "create_invitation") {
      const p = params || {};
      // HARD L0 SAFETY CHECK: verify current page is still B-shop
      if (location.href.includes("7495154641057121753")) {
        return { ok: false, code: -403, message: "L0安全拦截：禁止在C店执行！" };
      }
      const endMs = String(Date.now() + Number(p.expiry_days || 14) * 86400 * 1000);
      const stdBps = Math.round(Number(p.std_comm || 15) * 100);
      const adsBps = Math.round(Number(p.ads_comm || 7) * 100);
      const prodObj = {
        product_id: String(p.product_id),
        target_commission: stdBps,
      };
      if (adsBps > 0) {
        prodObj.target_ads_commission = adsBps;
      }
      const creatorList = (p.creator_oec_ids || []).map((id) => ({
        base_info: {
          creator_id: "",
          nick_name: "",
          creator_oec_id: String(id),
        },
      }));
      const zaloDigits = String(p.zalo_phone || "789350721").replace(/\D/g, "").replace(/^0/, "");
      const body = {
        invitation_group: {
          name: String(p.plan_name || "KC_Turbo").slice(0, 30),
          message: String(p.message || "").slice(0, 500),
          contacts_info: zaloDigits
            ? [{ title: "", field: 42, value: zaloDigits, country_code: "VN#84" }]
            : [],
          group_type: 1,
          free_sample_rule: {
            has_free_sample: Boolean(p.free_sample === true),
            is_free_sample_auto_review: false,
          },
          end_time: endMs,
          product_list: [prodObj],
          creator_id_list: creatorList,
          delivery_requirements: { content_option: 1 },
        },
      };
      return await apiCall("/api/v1/oec/affiliate/seller/invitation_group/create", "POST", body);
    }

    return { ok: false, message: "Unknown MAIN action: " + action };
  }

  window.addEventListener("message", async (ev) => {
    if (ev.source !== window) return;
    const msg = ev.data;
    if (!msg || msg.ns !== NS_REQ || !msg.reqId) return;
    try {
      const res = await handleAction(msg.action, msg.params);
      window.postMessage({ ns: NS_RES, reqId: msg.reqId, result: res }, "*");
    } catch (err) {
      window.postMessage(
        { ns: NS_RES, reqId: msg.reqId, result: { ok: false, message: String(err) } },
        "*"
      );
    }
  });
})();
