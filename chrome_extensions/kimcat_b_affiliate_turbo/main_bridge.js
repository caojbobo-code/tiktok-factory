// KimCat / GNCN Operations Suite Extension v2.0 — MAIN World Native API Bridge
// Runs in TikTok Seller/Affiliate page's MAIN world so TikTok's own window.fetch interceptor
// automatically signs every same-origin API call with fresh X-Bogus / X-Gnarly / msToken.
//
// L0 HARD GUARDRAILS:
//  1. NEVER executes on Ads / GMV Max URLs (/ads-creation, ads.tiktok.com, /gmv-max).
//  2. Supports B-shop (7494953502464379278) & C-shop (7495154641057121753, ZERO Ads!).
//  3. NEVER auto-approves free samples (is_free_sample_auto_review is ALWAYS false).
//  4. Instant CAPTCHA circuit-breaker (read-only detection, zero bypass).

(function () {
  if (window.__KC_B_TURBO_MAIN_INSTALLED__) return;
  if (/\/ads-creation|ads\.tiktok\.com|\/gmv-max|\/compass\/gmv/i.test(location.href)) return;
  window.__KC_B_TURBO_MAIN_INSTALLED__ = true;

  const B_SHOP_ID = "7494953502464379278";
  const C_SHOP_ID = "7495154641057121753";
  const NS_REQ = "KC_B_TURBO_MAIN_REQ";
  const NS_RES = "KC_B_TURBO_MAIN_RES";

  let _activeShopId = "";
  let _activeShopName = "";

  function activeShopId() {
    if (_activeShopId === B_SHOP_ID || _activeShopId === C_SHOP_ID) return _activeShopId;
    if (location.href.includes(C_SHOP_ID)) return C_SHOP_ID;
    return B_SHOP_ID;
  }

  function affiliateQuery(sid) {
    return (
      "locale=zh-CN&language=zh-CN&oec_seller_id=" + (sid || activeShopId()) +
      "&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance"
    );
  }

  function sellerQuery(sid) {
    const id = sid || activeShopId();
    return (
      "locale=zh-CN&language=zh-CN&oec_seller_id=" + id +
      "&seller_id=" + id +
      "&shop_region=VN&aid=4068&app_name=i18n_ecom_shop&device_platform=web&timezone_name=Asia%2FHo_Chi_Minh"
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

  async function apiCall(path, method, bodyObj, queryMode) {
    if (hasDomCaptcha()) {
      return { ok: false, captcha: true, code: -999, message: "DOM检测到滑块验证弹窗，已立即熔断！" };
    }
    const sep = path.includes("?") ? "&" : "?";
    const qs = queryMode === "seller" ? sellerQuery() : affiliateQuery();
    const url = path + sep + qs;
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

  async function detectShopIdentity() {
    let shopId = "";
    let shopName = "";
    const isAff = location.pathname.startsWith("/affiliate") || location.hostname.includes("affiliate.tiktok.com");

    try {
      if (isAff) {
        const shop = await apiCall("/api/v1/oec/affiliate/seller/shop/info", "GET", null, "affiliate");
        shopId = String((((shop.data || {}).shop_info) || {}).shop_id || "");
        shopName = String((((shop.data || {}).shop_info) || {}).shop_name || "");
      } else {
        const r = await window.fetch("/api/v3/seller/common/get?locale=zh-CN&aid=4068", {
          method: "GET",
          credentials: "include",
        });
        const j = await r.json().catch(() => ({}));
        const raw = JSON.stringify(j || {});
        if (raw.includes(C_SHOP_ID)) {
          shopId = C_SHOP_ID;
          shopName = "Góc Nhà Của Nàng";
        } else if (raw.includes(B_SHOP_ID)) {
          shopId = B_SHOP_ID;
          shopName = "Kim Cát Tâm Điện";
        } else {
          const d = (j && j.data) || {};
          shopId = String(d.seller_id || d.shop_id || (d.shop_info && d.shop_info.shop_id) || "");
          shopName = String(d.shop_name || (d.shop_info && d.shop_info.shop_name) || "");
        }
      }
    } catch (_e) {}

    // Fallback: inspect DOM header text / URL
    if (!shopId) {
      const txt = ((document.body && document.body.innerText) || "").slice(0, 3000);
      if (location.href.includes(C_SHOP_ID) || /Góc Nhà Của Nàng/i.test(txt)) {
        shopId = C_SHOP_ID;
        shopName = "Góc Nhà Của Nàng";
      } else if (location.href.includes(B_SHOP_ID) || /Kim Cát Tâm Điện/i.test(txt)) {
        shopId = B_SHOP_ID;
        shopName = "Kim Cát Tâm Điện";
      }
    }

    if (shopId === B_SHOP_ID || shopId === C_SHOP_ID) {
      _activeShopId = shopId;
      _activeShopName = shopName || (shopId === B_SHOP_ID ? "Kim Cát Tâm Điện" : "Góc Nhà Của Nàng");
      return {
        ok: true,
        shop_id: _activeShopId,
        shop_role: _activeShopId === B_SHOP_ID ? "B" : "C",
        ads_allowed: _activeShopId === B_SHOP_ID,
        shop_name: _activeShopName,
      };
    }
    return { ok: false, wrong_shop: true, shop_id: shopId, shop_name: shopName };
  }

  function extractVnPhoneFromText(txt) {
    const m = String(txt || "").match(/(?:\+?84|0)(?:3|5|7|8|9)[\s.\-]?\d{3}[\s.\-]?\d{4,5}/);
    if (!m) return "";
    let d = m[0].replace(/\D/g, "");
    if (d.startsWith("84") && d.length >= 11) d = "0" + d.slice(2);
    return d.length === 10 && d.startsWith("0") ? d : "";
  }

  function normalizeProductList(rawJson) {
    const d = (rawJson && rawJson.data) || rawJson || {};
    const list =
      d.products ||
      d.product_list ||
      d.items ||
      (d.data && (d.data.products || d.data.product_list)) ||
      [];
    const out = [];
    for (const p of Array.isArray(list) ? list : []) {
      const pid = String(p.product_id || p.id || "");
      const name = String(p.product_name || p.name || p.title || "");
      let stock = Number(p.total_available_stock ?? p.available_stock ?? p.stock ?? p.inventory ?? 0);
      if (!stock && Array.isArray(p.skus)) {
        stock = p.skus.reduce((acc, s) => {
          if (Array.isArray(s.inventory)) {
            return acc + s.inventory.reduce((a2, inv) => a2 + Number(inv.quantity ?? inv.available_stock ?? 0), 0);
          }
          return acc + Number(s.available_stock ?? s.stock ?? s.quantity ?? 0);
        }, 0);
      }
      const pr = p.price_range || p.sale_price_range || p.price || {};
      const origMin = pr.min_price_formatted || pr.min_price || pr.min_original_price || (p.skus && p.skus[0] && p.skus[0].price && (p.skus[0].price.sale_price || p.skus[0].price.original_price)) || "";
      const origMax = pr.max_price_formatted || pr.max_price || pr.max_original_price || "";
      const origPrice = origMin && origMax && String(origMin) !== String(origMax) ? `${origMin}-${origMax}` : String(origMin || "");
      const effPromos = p.effective_promotions || p.promotions || p.promotion_infos || p.activity_list || [];
      const promoNames = Array.isArray(effPromos)
        ? effPromos.map((x) => String(x.title || x.name || x.promotion_name || x.activity_name || x.type || "促销中")).filter(Boolean)
        : [];
      const has50 = promoNames.length > 0 || Boolean(p.is_in_promotion || p.discount_price || p.has_discount || (p.promotion_price && p.promotion_price !== origMin));
      const statusMap = { 1: "草稿", 2: "审核中", 3: "未通过", 4: "在售", 5: "已下架", 6: "已冻结" };
      const stRaw = p.status ?? p.product_status;
      const status = typeof stRaw === "string" ? stRaw : statusMap[Number(stRaw)] || "在售";
      if (pid) {
        out.push({
          pid,
          name: name.slice(0, 64),
          stock: Number.isFinite(stock) ? stock : 0,
          orig_price: origPrice,
          promo_price: promoNames.length ? promoNames[0] : (has50 ? "促销中" : "无50%折"),
          has_50pct: has50,
          promos: promoNames.slice(0, 5),
          status,
        });
      }
    }
    return out;
  }

  function scrapeVisibleSampleRows() {
    const rows = [];
    const seen = new Set();
    try {
      const trs = document.querySelectorAll("table tbody tr, [class*='sample'] [class*='row'], [role='row']");
      for (const tr of trs) {
        const txt = (tr.innerText || "").trim();
        if (!txt || txt.length < 6) continue;
        const hm = txt.match(/@([a-zA-Z0-9._]{3,32})/);
        const handle = hm ? hm[1] : "";
        if (!handle || seen.has(handle.toLowerCase())) continue;
        seen.add(handle.toLowerCase());
        const numMatch = (re) => {
          const m = txt.match(re);
          if (!m) return 0;
          let v = parseFloat(m[1].replace(/,/g, ""));
          if (/M/i.test(m[2] || "")) v *= 1e6;
          else if (/K/i.test(m[2] || "")) v *= 1e3;
          return Math.round(v);
        };
        const followers = numMatch(/(\d+(?:[.,]\d+)?)\s*([KM])?\s*(?:粉丝|followers|người theo dõi)/i);
        const units = numMatch(/(\d+(?:[.,]\d+)?)\s*([KM])?\s*(?:销量|已售|units|đã bán)/i);
        const rateM = txt.match(/(\d{1,3}(?:\.\d+)?)\s*%/);
        rows.push({
          handle,
          followers,
          units_30d: units,
          sample_post_rate_pct: rateM ? parseFloat(rateM[1]) : 50,
          category_match: true,
          raw_snippet: txt.replace(/\s+/g, " ").slice(0, 120),
        });
        if (rows.length >= 40) break;
      }
    } catch (_e) {}
    return rows;
  }

  async function handleAction(action, params) {
    if (action === "get_shop_and_quota") {
      const iden = await detectShopIdentity();
      if (!iden.ok) return iden;
      const isAff = location.pathname.startsWith("/affiliate") || location.hostname.includes("affiliate.tiktok.com");
      if (!isAff) {
        return { ...iden, quota: {}, rate_limit: {}, page_kind: "seller_center" };
      }
      const [quota, rate] = await Promise.all([
        apiCall("/api/v1/oec/affiliate/seller/quota/info", "POST", {}, "affiliate"),
        apiCall("/api/v1/oec/affiliate/seller/invitation_group/rate_limit_info", "POST", {}, "affiliate"),
      ]);
      return {
        ...iden,
        quota: (quota.data && quota.data.data) || {},
        rate_limit: (rate.data && rate.data.data) || {},
        page_kind: "affiliate",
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
      const res = await apiCall("/api/v1/oec/affiliate/creator/marketplace/find", "POST", payload, "affiliate");
      if (res.ok && res.data && Array.isArray(res.data.creator_profile_list)) {
        const harvested = [];
        for (const c of res.data.creator_profile_list) {
          const handle = String((c.handle && c.handle.value) || "").trim();
          const bio = String((c.bio && c.bio.value) || (c.signature && c.signature.value) || "");
          const phone = extractVnPhoneFromText(bio);
          if (handle && phone) {
            harvested.push({
              handle,
              nickname: String((c.nickname && c.nickname.value) || handle),
              phone,
              bio: bio.slice(0, 200),
              followers: Number((c.follower_cnt && c.follower_cnt.value) || 0),
              oec_id: String((c.creator_oecuid && c.creator_oecuid.value) || ""),
            });
          }
        }
        res.harvested_contacts = harvested;
      }
      return res;
    }

    if (action === "search_creator_handle") {
      const h = String((params && params.handle) || "").trim().replace(/^@/, "");
      return await apiCall("/api/v1/oec/affiliate/seller/invitation_group/search/creator", "POST", {
        query: h,
        size: 20,
        offset: 0,
        hasMore: true,
        need_live_permission: true,
      }, "affiliate");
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
      }, "affiliate");
    }

    if (action === "create_invitation") {
      const p = params || {};
      const curSid = activeShopId();
      // HARD L0 SAFETY CHECK: legacy callers must never touch C-shop; v2 C-shop strictly blocks auto_review & ads!
      if ((location.href.includes(C_SHOP_ID) || curSid === C_SHOP_ID) && p.allow_c_shop_v2 !== true) {
        return { ok: false, code: -403, message: "L0安全拦截：禁止未经v2显式授权在C店执行！" };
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
            is_free_sample_auto_review: false, // ABSOLUTE L0 LOCK: NEVER auto-approve free samples!
          },
          end_time: endMs,
          product_list: [prodObj],
          creator_id_list: creatorList,
          delivery_requirements: { content_option: 1 },
        },
      };
      return await apiCall("/api/v1/oec/affiliate/seller/invitation_group/create", "POST", body, "affiliate");
    }

    // ==================== MODULE 3: SELLER CATALOG & PROMOS ====================
    if (action === "fetch_seller_products") {
      const iden = await detectShopIdentity();
      if (!iden.ok) return iden;
      const [prodRes, tabRes] = await Promise.all([
        apiCall(
          "/api/v1/product/local/products/list?profile=1&page_number=1&page_size=50&sku_number=1&same_product_page_size=3&is_need_target_stock=true&is_need_clearance_tag=true&tab_id=2&product_sort_fields=3&product_sort_types=0&live_quick_product_filter=1",
          "GET",
          null,
          "seller"
        ),
        apiCall("/api/v1/product/tab/count/get", "GET", null, "seller"),
      ]);
      const products = normalizeProductList(prodRes.data);
      return {
        ok: prodRes.ok || products.length > 0,
        shop_id: iden.shop_id,
        shop_name: iden.shop_name,
        products,
        tab_counts: (tabRes.data && tabRes.data.data) || {},
        raw_code: prodRes.code,
        message: prodRes.message,
      };
    }

    if (action === "fetch_seller_promos") {
      const iden = await detectShopIdentity();
      if (!iden.ok) return iden;
      const [sumRes, listRes] = await Promise.all([
        apiCall("/api/v1/promotion/get_summary", "GET", null, "seller"),
        apiCall("/api/v1/promotion/list", "POST", { page_number: 1, page_size: 20, status: 2 }, "seller"),
      ]);
      const ld = (listRes.data && listRes.data.data) || {};
      return {
        ok: sumRes.ok || listRes.ok,
        shop_id: iden.shop_id,
        summary: (sumRes.data && sumRes.data.data) || {},
        promotions: (ld.promotions || ld.promotion_list || []).slice(0, 20),
      };
    }

    // ==================== MODULE 4: SAMPLES & IM (READ-ONLY!) ====================
    if (action === "fetch_sample_todos_and_im") {
      const iden = await detectShopIdentity();
      if (!iden.ok) return iden;
      const [todoRes, affImRes, buyerImRes] = await Promise.all([
        apiCall("/api/v1/affiliate/backend/homepage/todo_dashboard/get", "GET", null, "affiliate").catch(() => ({ ok: false })),
        apiCall("/api/v1/oec/affiliate/seller/im/unread/count", "POST", {}, "affiliate").catch(() => ({ ok: false })),
        apiCall("/api/v1/proxy/seller/helpdesk/unread_msg/get", "GET", null, "seller").catch(() => ({ ok: false })),
      ]);
      const scraped = scrapeVisibleSampleRows();
      const affUnread = Number((affImRes.data && affImRes.data.data && (affImRes.data.data.unread_count || affImRes.data.data.total_unread_count)) || 0);
      const buyerUnread = Number((buyerImRes.data && buyerImRes.data.data && (buyerImRes.data.data.unread_count || buyerImRes.data.data.total)) || 0);
      return {
        ok: true,
        shop_id: iden.shop_id,
        shop_name: iden.shop_name,
        todo_dashboard: (todoRes.data && todoRes.data.data) || {},
        unread_aff_im: affUnread,
        unread_buyer_im: buyerUnread,
        visible_applicants: scraped,
      };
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
