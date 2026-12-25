// KimCat B-Shop Affiliate Turbo — Floating UI & Automation Engine (Isolated World)
// Strictly bound to B-shop Kim Cát Tâm Điện (7494953502464379278).
// Features:
//  - Mode 1: Marketplace Fast Sequential Outreach (0-4级锁定 + 90天过滤 + 本地2.9万+跨渠道去重 + 50人/批原生API直发)
//  - Mode 2: Precision Handle List / A-Shop Pool Import (粘贴@handle或一键加载本地高产池 -> 解析oec_id -> 50人/批直发)
//  - Built-in conflict_check (0 overwrite old plans) + instant CAPTCHA circuit-breaker + auto-sync to :8788 & BCD Daily Briefing!

(function () {
  if (window.__KC_B_TURBO_UI_INIT__) return;
  window.__KC_B_TURBO_UI_INIT__ = true;

  const B_SHOP_ID = "7494953502464379278";
  const C_SHOP_ID = "7495154641057121753";
  const NS_REQ = "KC_B_TURBO_MAIN_REQ";
  const NS_RES = "KC_B_TURBO_MAIN_RES";

  // Immediate URL guard: NEVER mount on C-shop or Ads pages!
  if (location.href.includes(C_SHOP_ID) || location.href.includes("/ads-creation")) return;

  let _reqSeq = 1;
  const _pending = new Map();
  window.addEventListener("message", (ev) => {
    if (ev.source !== window) return;
    const msg = ev.data;
    if (!msg || msg.ns !== NS_RES || !msg.reqId) return;
    const resolver = _pending.get(msg.reqId);
    if (resolver) {
      _pending.delete(msg.reqId);
      resolver(msg.result);
    }
  });

  function callMain(action, params, timeoutMs = 25000) {
    return new Promise((resolve) => {
      const reqId = "kc_" + (_reqSeq++) + "_" + Date.now();
      const timer = setTimeout(() => {
        _pending.delete(reqId);
        resolve({ ok: false, message: "MAIN bridge timeout (" + action + ")" });
      }, timeoutMs);
      _pending.set(reqId, (res) => {
        clearTimeout(timer);
        resolve(res);
      });
      window.postMessage({ ns: NS_REQ, reqId, action, params: params || {} }, "*");
    });
  }

  async function callBg(action, payload) {
    if (typeof chrome !== "undefined" && chrome.runtime && chrome.runtime.sendMessage) {
      return new Promise((resolve) => {
        try {
          chrome.runtime.sendMessage({ ns: "KC_B_TURBO_BG", action, ...(payload || {}) }, (resp) => {
            if (chrome.runtime.lastError) {
              resolve({ ok: false, error: chrome.runtime.lastError.message });
            } else {
              resolve(resp || { ok: false, error: "empty_bg_resp" });
            }
          });
        } catch (e) {
          resolve({ ok: false, error: String(e) });
        }
      });
    }
    // Loopback secure-context fallback (127.0.0.1:8788 via raw XHR so TikTok's window.fetch wrapper never interferes)
    const xhrJson = (method, url, bodyObj) =>
      new Promise((resolve) => {
        try {
          const x = new XMLHttpRequest();
          x.open(method, url, true);
          if (method === "POST") x.setRequestHeader("Content-Type", "application/json");
          x.onload = () => {
            try {
              resolve(JSON.parse(x.responseText || "{}"));
            } catch (_e) {
              resolve({ ok: false, error: "bad_json_" + x.status });
            }
          };
          x.onerror = () => resolve({ ok: false, error: "xhr_network_err" });
          x.ontimeout = () => resolve({ ok: false, error: "xhr_timeout" });
          x.timeout = 8000;
          x.send(method === "POST" ? JSON.stringify(bodyObj || {}) : null);
        } catch (e) {
          resolve({ ok: false, error: String(e) });
        }
      });

    const base = "http://127.0.0.1:8788";
    if (action === "bootstrap") {
      const sid = encodeURIComponent(String((payload && payload.shop_id) || B_SHOP_ID));
      return await xhrJson("GET", `${base}/api/b_affiliate_turbo/bootstrap?shop_id=${sid}`);
    }
    if (action === "log_batch" || action === "report_captcha") {
      return await xhrJson("POST", `${base}/api/b_affiliate_turbo/${action}`, (payload && payload.payload) || {});
    }
    return { ok: false, error: "Unknown action" };
  }

  function sleep(ms) {
    return new Promise((r) => setTimeout(r, ms));
  }
  function randBetween(minMs, maxMs) {
    return Math.floor(minMs + Math.random() * Math.max(0, maxMs - minMs));
  }
  function nowHms() {
    const d = new Date();
    return [d.getHours(), d.getMinutes(), d.getSeconds()].map((n) => String(n).padStart(2, "0")).join(":");
  }
  function planStamp() {
    const d = new Date();
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const dd = String(d.getDate()).padStart(2, "0");
    const hh = String(d.getHours()).padStart(2, "0");
    const mi = String(d.getMinutes()).padStart(2, "0");
    return `${mm}${dd}${hh}${mi}`;
  }

  const STATE = {
    verifiedShopId: "",
    bootstrap: null,
    knownSetByPid: {},
    running: false,
    stopRequested: false,
    sessionSent: 0,
    sessionBatches: 0,
    activeTab: "market",
  };

  // Built-in fallback for all 7 B-shop hero SKUs (used immediately & if :8788 is restarting; overridden live by :8788 bootstrap)
  const FALLBACK_B_SKUS = [
    { pid: "1739046218178463118", sku: "bathroom_magic_eraser_vn", name_zh: "#01B 浴室玻璃水垢魔力擦 (15%+7%零寄样)", plan_prefix: "B_NoSamp15_7_Canxi", std_comm: 15, ads_comm: 7, keywords: ["tẩy cặn canxi", "vệ sinh nhà tắm"], msg_vi: "Chào {{user_name}}! Shop Kim Cát (kho Bình Dương) mời gắn link Mút Chà Cặn Canxi 2 Mặt (bạn có sẵn mẫu/clip đăng liền không cần chờ mẫu):\n• Hoa hồng 22% (15% chuẩn + 7% Ads GMV Max) + giá sale 50% (17.9K-49K) + Freeship.\n• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & hỗ trợ ngân sách Ads đẩy clip ngay nha ❤️" },
    { pid: "1738703397814371726", sku: "eyebrow_razor_fulltest", name_zh: "淡紫色双头修眉刀 (15%+7%零寄样)", plan_prefix: "B_NoSamp15_7_DaoMay", std_comm: 15, ads_comm: 7, keywords: ["dao tỉa lông mày", "cạo lông mặt"], msg_vi: "Chào {{user_name}}! Bạn đã có sẵn dao tỉa mày/clip cũ chỉ cần gắn link Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá dễ chốt 17K-32K + Freeship.\n• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & hỗ trợ quỹ GMV Max đẩy view ngay nha ❤️" },
    { pid: "1738679748299097486", sku: "dishcloth_zero_vn", name_zh: "银丝洗碗布 (15%+7%零寄样)", plan_prefix: "B_NoSamp15_7_KhanBac", std_comm: 15, ads_comm: 7, keywords: ["khăn lưới rửa bát", "đồ dùng nhà bếp"], msg_vi: "Chào {{user_name}}! Bạn đã có sẵn khăn lưới rửa chén/clip cũ chỉ cần gắn link Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá dễ chốt 19K/10 miếng, 34K/20 miếng + Freeship.\n• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & bơm ngân sách GMV Max đẩy đơn ngay nha ❤️" },
    { pid: "1739227277968115086", sku: "nano_hair_remover_vn", name_zh: "#N8 纳米玻璃脱毛器 (15%+7%零寄样·2x急补)", plan_prefix: "B_NoSamp15_7_Nano", std_comm: 15, ads_comm: 7, keywords: ["đá tẩy lông", "tẩy lông nano", "triệt lông", "body care"], msg_vi: "Chào {{user_name}}! Bạn có sẵn Đá Tẩy Lông Nano/tư liệu quay sẵn mời gắn ngay link Shop Kim Cát (kho Bình Dương):\n• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá sale 50% + Freeship siêu dễ chốt.\n• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & hỗ trợ quỹ Ads đẩy clip ngay nhé ❤️" },
    { pid: "1739046694427854222", sku: "volume_magic_comb_vn", name_zh: "#06 透灰双层高颅顶魔力梳 (15%+7%零寄样·2x急补)", plan_prefix: "B_NoSamp15_7_Luoc", std_comm: 15, ads_comm: 7, keywords: ["lược gỡ rối", "lược tạo phồng", "tóc bết", "chăm sóc tóc"], msg_vi: "Chào {{user_name}}! Bạn có sẵn lược/tư liệu tóc mời gắn ngay link Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá sale 50% chỉ 44K/cây, 70K/2 cây + Freeship.\n• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & bơm ngân sách Ads đẩy clip ngay nhé ❤️" },
    { pid: "1739046736000812430", sku: "pu_lotion_applicator_vn", name_zh: "#04 超大号PU身体乳涂抹扑 (15%+7%零寄样·2x急补)", plan_prefix: "B_NoSamp15_7_MutPU", std_comm: 15, ads_comm: 7, keywords: ["mút thoa kem body", "kem dưỡng thể", "body care"], msg_vi: "Chào {{user_name}}! Shop Kim Cát (kho Bình Dương) mời gắn link Mút PU Cỡ Đại Thoa Kem Body (không hút kem, không dính tay):\n• Hoa hồng 22% (15% chuẩn + 7% Ads GMV Max) + giá sale 50% + Freeship siêu dễ chốt.\n• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & hỗ trợ quỹ Ads đẩy clip ngay nha ❤️" },
    { pid: "1738967422904927630", sku: "oval_face_sponge_vn", name_zh: "椭圆带手带洗脸扑 (15%+7%零寄样)", plan_prefix: "B_NoSamp15_7_MutMat", std_comm: 15, ads_comm: 7, keywords: ["bọt biển rửa mặt", "skincare"], msg_vi: "Chào {{user_name}}! Bạn đã có sẵn mút rửa mặt/clip skincare chỉ cần gắn link Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá dễ chốt 17K-39K + Freeship.\n• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & hỗ trợ ngân sách GMV Max đẩy view ngay nha ❤️" },
    { pid: "1738967337902704014", sku: "laptop_stand_mini_vn", name_zh: "7mm迷你折叠笔记本支架 (15%+7%零寄样)", plan_prefix: "B_NoSamp15_7_Laptop", std_comm: 15, ads_comm: 7, keywords: ["giá đỡ laptop", "góc làm việc"], msg_vi: "Chào {{user_name}}! Mời bạn gắn ngay link Giá Đỡ Laptop Mini 7mm Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá 37K-59K dễ ra đơn + Freeship.\n• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & bơm ngân sách Ads đẩy clip ngay nhé ❤️" },
  ];

  function getKnownSet(pid) {
    if (!STATE.knownSetByPid[pid]) {
      const arr = ((STATE.bootstrap && STATE.bootstrap.known_by_pid) || {})[pid] || [];
      STATE.knownSetByPid[pid] = new Set(arr.map((s) => String(s).toLowerCase()));
    }
    return STATE.knownSetByPid[pid];
  }

  function appendLog(text, level = "info") {
    const box = document.getElementById("kc-log-box");
    if (!box) return;
    const div = document.createElement("div");
    div.className = level === "ok" ? "ok" : level === "warn" ? "warn" : level === "err" ? "err" : "";
    div.textContent = `[${nowHms()}] ${text}`;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }

  function updateStatCards() {
    const elToday = document.getElementById("kc-st-today");
    const elDedup = document.getElementById("kc-st-dedup");
    const elSession = document.getElementById("kc-st-session");
    if (elToday && STATE.bootstrap) {
      elToday.textContent = String((STATE.bootstrap.today_confirmed_sent || 0) + STATE.sessionSent);
    }
    if (elDedup && STATE.bootstrap) {
      elDedup.textContent = String(STATE.bootstrap.known_total_unique || 0);
    }
    if (elSession) {
      elSession.textContent = `${STATE.sessionSent} (${STATE.sessionBatches}批)`;
    }
  }

  function setRunningUI(isRun) {
    STATE.running = isRun;
    const fab = document.getElementById("kc-turbo-fab");
    const btnStart = document.getElementById("kc-btn-start");
    const btnStop = document.getElementById("kc-btn-stop");
    if (fab) fab.classList.toggle("kc-running", isRun);
    if (btnStart) btnStart.disabled = isRun;
    if (btnStop) btnStop.disabled = !isRun;
  }

  function getSelectedSku() {
    const sel = document.getElementById("kc-sku-select");
    const pid = sel ? sel.value : "";
    const skus = (STATE.bootstrap && STATE.bootstrap.skus) || [];
    return skus.find((s) => s.pid === pid) || skus[0] || null;
  }

  function fillSkuDefaults() {
    const sku = getSelectedSku();
    if (!sku) return;
    const elStd = document.getElementById("kc-std-comm");
    const elAds = document.getElementById("kc-ads-comm");
    const elMsg = document.getElementById("kc-msg-vi");
    const elKw = document.getElementById("kc-keyword");
    if (elStd) elStd.value = String(sku.std_comm || 15);
    if (elAds) elAds.value = String(sku.ads_comm || 7);
    if (elMsg) elMsg.value = sku.msg_vi || "";
    if (elKw && (!elKw.value || elKw.dataset.auto === "1")) {
      elKw.value = "";
      elKw.placeholder = "留空=全站大池，或填如: " + (sku.keywords || []).slice(0, 2).join(" / ");
      elKw.dataset.auto = "1";
    }
  }

  function extractConflictOecIds(conflictResp) {
    const bad = new Set();
    try {
      const s = JSON.stringify(conflictResp || {});
      // Extract any creator_oec_id inside conflict/overlap arrays
      const d = (conflictResp && conflictResp.data) || {};
      const lists = [
        d.conflict_creator_id_list,
        d.conflict_creators,
        d.overlap_creator_list,
        (d.data && d.data.conflict_creator_id_list),
        (d.data && d.data.conflict_list),
        (d.data && d.data.creator_conflict_list),
      ];
      for (const lst of lists) {
        if (!Array.isArray(lst)) continue;
        for (const item of lst) {
          if (typeof item === "string") bad.add(item);
          else if (item && typeof item === "object") {
            const id =
              item.creator_oec_id ||
              (item.base_info && item.base_info.creator_oec_id) ||
              item.creator_id ||
              "";
            if (id) bad.add(String(id));
          }
        }
      }
      if (bad.size === 0 && /conflict|overlap/i.test(s)) {
        const m = s.match(/"creator_oec_id"\s*:\s*"(\d{15,22})"/g) || [];
        // Only treat as conflict if there's an explicit conflict_type / conflict_info nearby
        if (/conflict_info|conflict_reason|already_invited/i.test(s)) {
          for (const hit of m) {
            const idm = hit.match(/(\d{15,22})/);
            if (idm) bad.add(idm[1]);
          }
        }
      }
    } catch (_e) {}
    return bad;
  }

  async function sendOneBatch(sku, batchCreators, batchIdx, opts) {
    const pid = sku.pid;
    let list = batchCreators.slice(0, 50);

    // Pre-flight conflict check (Option B programmatic: 0 overwrite old plans!)
    const chk = await callMain("conflict_check", {
      product_id: pid,
      creator_oec_ids: list.map((c) => c.oec_id),
    });
    if (chk.captcha) return { captcha: true, message: chk.message };

    let overlapRemoved = 0;
    const conflictIds = extractConflictOecIds(chk.data);
    if (conflictIds.size > 0) {
      const before = list.length;
      list = list.filter((c) => !conflictIds.has(c.oec_id));
      overlapRemoved = before - list.length;
      if (overlapRemoved > 0) {
        appendLog(`🛡️ 重叠保护自动剔除 ${overlapRemoved} 位旧计划达人（0 覆盖旧计划）`, "warn");
      }
    }
    if (list.length === 0) {
      return { ok: false, skipped_all_overlap: true, overlapRemoved };
    }

    const planName = `${sku.plan_prefix.slice(0, 17)}_T${planStamp().slice(2)}_${batchIdx}`.slice(0, 30);
    const res = await callMain("create_invitation", {
      product_id: pid,
      plan_name: planName,
      message: opts.msgVi,
      std_comm: opts.stdComm,
      ads_comm: opts.adsComm,
      free_sample: false, // STRICT ZERO FREE SAMPLE for B-shop Turbo!
      expiry_days: 14, // 14-day auto-expiry keeps active plans safely below TikTok's 1,000 ceiling!
      zalo_phone: (STATE.bootstrap && STATE.bootstrap.zalo_phone) || "789350721",
      creator_oec_ids: list.map((c) => c.oec_id),
    });

    if (res.captcha) {
      return { captcha: true, message: res.message || "触发滑块/限流" };
    }

    const invId = String(
      (res.data && res.data.data && res.data.data.invitation && res.data.data.invitation.id) ||
        (res.data && res.data.data && res.data.data.invitation_group_id) ||
        (res.data && res.data.data && res.data.data.id) ||
        ""
    );

    if (!res.ok || !invId) {
      return {
        ok: false,
        code: res.code,
        message: res.message || JSON.stringify(res.data || {}).slice(0, 180),
      };
    }

    // Update local in-memory dedup set immediately
    const known = getKnownSet(pid);
    for (const c of list) {
      if (c.handle) known.add(c.handle.toLowerCase());
    }
    STATE.sessionSent += list.length;
    STATE.sessionBatches += 1;
    updateStatCards();

    // Sync batch back to localhost:8788 -> outreach_ledger.json + wf3h_b_nosample_state.json + ops_change_log!
    const syncResp = await callBg("log_batch", {
      payload: {
        shop_id: B_SHOP_ID,
        product_id: pid,
        sku: sku.sku,
        product_name: sku.name_zh,
        plan_name: planName,
        invitation_id: invId,
        handles: list.map((c) => c.handle).filter(Boolean),
        sent_cnt: list.length,
        overlap_removed: overlapRemoved,
        std_comm: opts.stdComm,
        ads_comm: opts.adsComm,
        free_sample: false,
        keyword: opts.keyword || "",
        source: "KimCat_B_Turbo_Extension",
      },
    });

    appendLog(
      `✅ 批次#${batchIdx} 发送成功！人数=${list.length} | ID=${invId} | 计划=${planName} | 日报回写=${syncResp.ok ? "OK" : syncResp.error}`,
      "ok"
    );
    return { ok: true, invitation_id: invId, sent_cnt: list.length };
  }

  async function handleCaptchaTrip(reason) {
    appendLog(`🚨 滑块/风控秒熔断：${reason} — 已立即停手保护 B 店账号！`, "err");
    await callBg("report_captcha", {
      payload: { shop_id: B_SHOP_ID, cooldown_hours: 3, reason },
    });
  }

  async function runMarketplaceMode(sku, opts) {
    const targetTotal = Math.max(1, Math.min(1000, opts.targetCount));
    const batchSize = Math.max(10, Math.min(50, opts.batchSize));
    const known = getKnownSet(sku.pid);
    const seenOec = new Set();
    const collected = [];

    appendLog(
      `🚀 启动[达人广场极速顺延] | ${sku.name_zh} | 目标=${targetTotal}人 (${batchSize}/批) | 等级=${opts.levels.join(",")} | 关键词="${opts.keyword || "全池"}" | 历史去重=${known.size}人`,
      "info"
    );

    let page = 0;
    let searchKey = "";
    let nextCursor = null;
    let skippedDup = 0;
    const maxPages = Math.min(80, Math.ceil(targetTotal / 8) + 12);

    while (collected.length < targetTotal && page < maxPages && !STATE.stopRequested) {
      const r = await callMain("find_creators", {
        query: opts.keyword,
        page,
        size: 20,
        search_key: searchKey,
        next_item_cursor: nextCursor,
        not_invited_90d: opts.notInvited90d,
        creator_levels: opts.levels,
        category_ids: opts.categoryId ? [opts.categoryId] : [],
      });

      if (r.captcha) {
        await handleCaptchaTrip(r.message || "marketplace/find 触发验证");
        return;
      }
      if (!r.ok) {
        appendLog(`⚠️ 第 ${page + 1} 页拉取异常 (code=${r.code}): ${r.message}`, "warn");
        break;
      }

      const rawList = (r.data && r.data.creator_profile_list) || [];
      const np = (r.data && r.data.next_pagination) || {};
      if (rawList.length === 0) {
        appendLog(`ℹ️ 第 ${page + 1} 页无更多匹配达人，停止翻页。`, "warn");
        break;
      }

      let pageAdded = 0;
      for (const c of rawList) {
        const oecId = String((c.creator_oecuid && c.creator_oecuid.value) || "");
        const handle = String((c.handle && c.handle.value) || "").trim().toLowerCase();
        if (!oecId || seenOec.has(oecId)) continue;
        if (opts.useLocalDedup && handle && known.has(handle)) {
          skippedDup += 1;
          continue;
        }
        seenOec.add(oecId);
        collected.push({ oec_id: oecId, handle });
        pageAdded += 1;
        if (collected.length >= targetTotal) break;
      }

      appendLog(
        `📄 第 ${page + 1} 页扫描 ${rawList.length} 人 → 新入池 +${pageAdded}（累计 ${collected.length}/${targetTotal} · 已过滤历史重复 ${skippedDup}）`
      );

      if (!np.has_more) break;
      page = Number(np.next_page !== undefined ? np.next_page : page + 1);
      if (np.search_key) searchKey = np.search_key;
      nextCursor = np.next_item_cursor !== undefined ? np.next_item_cursor : null;

      await sleep(randBetween(1200, 2200));
    }

    if (STATE.stopRequested) {
      appendLog("⏹️ 已手动停止扫描。", "warn");
      return;
    }
    if (collected.length === 0) {
      appendLog("⚠️ 未筛到全新达人（可能全已建联或关键词过窄），建议清空关键词或换类目重试。", "warn");
      return;
    }

    // Chunk into <=50 batches & dispatch cleanly with safe human cooldown!
    const totalBatches = Math.ceil(collected.length / batchSize);
    appendLog(`📦 扫描完成共 ${collected.length} 位全新达人，分 ${totalBatches} 批打包直发（0寄样 · ${opts.stdComm}%+${opts.adsComm}%）...`, "ok");

    for (let b = 0; b < totalBatches; b++) {
      if (STATE.stopRequested) {
        appendLog("⏹️ 已手动停止后续批次。", "warn");
        break;
      }
      const chunk = collected.slice(b * batchSize, (b + 1) * batchSize);
      const bRes = await sendOneBatch(sku, chunk, b + 1, opts);
      if (bRes.captcha) {
        await handleCaptchaTrip(bRes.message);
        break;
      }
      if (!bRes.ok && !bRes.skipped_all_overlap) {
        appendLog(`❌ 批次#${b + 1} 失败 (code=${bRes.code}): ${bRes.message}`, "err");
        // Stop on rate-limit / quota exhaustion errors so we don't spam
        if (/limit|quota|上限|频繁|额度/i.test(String(bRes.message || ""))) break;
      }
      if (b + 1 < totalBatches && !STATE.stopRequested) {
        const waitSec = Math.max(8, opts.batchDelaySec);
        const jitterMs = randBetween(waitSec * 1000, (waitSec + 6) * 1000);
        appendLog(`⏳ 真人防风控停顿 ${(jitterMs / 1000).toFixed(1)}s 后发送下一批...`);
        await sleep(jitterMs);
      }
    }
    appendLog(`🏁 本轮建联结束！本会话累计确认发送 ${STATE.sessionSent} 人（${STATE.sessionBatches} 批）。`, "ok");
  }

  async function runPrecisionListMode(sku, opts) {
    const rawText = (document.getElementById("kc-precision-handles")?.value || "").trim();
    const rawHandles = Array.from(
      new Set(
        rawText
          .split(/[\s,，;；\n\r]+/)
          .map((s) => s.trim().replace(/^@/, "").toLowerCase())
          .filter((s) => s.length >= 2)
      )
    );
    if (rawHandles.length === 0) {
      appendLog("⚠️ 请先粘贴 @handle 名单或从下拉选择本地精准池！", "warn");
      return;
    }

    const known = getKnownSet(sku.pid);
    const freshHandles = opts.useLocalDedup ? rawHandles.filter((h) => !known.has(h)) : rawHandles;
    appendLog(
      `🎯 启动[精准名单导入] | 总输入 ${rawHandles.length} 个 → 过滤历史已邀后剩 ${freshHandles.length} 个 | 仅限0-4级=${opts.precisionLv04Only}`,
      "info"
    );
    if (freshHandles.length === 0) {
      appendLog("ℹ️ 名单内达人已全部建联过，无需重复发送。", "warn");
      return;
    }

    const resolved = [];
    const skippedLv = [];
    const cap = Math.min(freshHandles.length, Math.max(1, Math.min(500, opts.targetCount)));

    for (let i = 0; i < cap; i++) {
      if (STATE.stopRequested) break;
      const h = freshHandles[i];
      const r = await callMain("search_creator_handle", { handle: h });
      if (r.captcha) {
        await handleCaptchaTrip(r.message || "search/creator 触发验证");
        return;
      }
      const cs = (r.data && r.data.data && r.data.data.creators) || [];
      const exact = cs.find((c) => String(c.user_name || "").toLowerCase() === h) || cs[0];
      if (exact && exact.creator_oec_id && !exact.is_creator_blocked_by_shop && !exact.is_privacy_user) {
        const lv = Number(exact.creator_level !== undefined ? exact.creator_level : -1);
        if (opts.precisionLv04Only && lv > 4) {
          skippedLv.push(`@${h}(Lv.${lv})`);
        } else {
          resolved.push({ oec_id: String(exact.creator_oec_id), handle: exact.user_name || h });
        }
      }
      if ((i + 1) % 10 === 0 || i + 1 === cap) {
        appendLog(`🔎 解析进度 ${i + 1}/${cap} → 可邀=${resolved.length} | 跳过高等级=${skippedLv.length}`);
      }
      await sleep(randBetween(450, 900));
    }

    if (resolved.length === 0 || STATE.stopRequested) {
      appendLog("⚠️ 未解析出可邀约达人或已中止。", "warn");
      return;
    }

    const batchSize = Math.max(10, Math.min(50, opts.batchSize));
    const totalBatches = Math.ceil(resolved.length / batchSize);
    for (let b = 0; b < totalBatches; b++) {
      if (STATE.stopRequested) break;
      const chunk = resolved.slice(b * batchSize, (b + 1) * batchSize);
      const bRes = await sendOneBatch(sku, chunk, b + 1, opts);
      if (bRes.captcha) {
        await handleCaptchaTrip(bRes.message);
        break;
      }
      if (b + 1 < totalBatches && !STATE.stopRequested) {
        const waitMs = randBetween(Math.max(8, opts.batchDelaySec) * 1000, (opts.batchDelaySec + 6) * 1000);
        appendLog(`⏳ 停顿 ${(waitMs / 1000).toFixed(1)}s 后发下一批...`);
        await sleep(waitMs);
      }
    }
    appendLog(`🏁 精准名单批量建联完成！本会话累计发送 ${STATE.sessionSent} 人。`, "ok");
  }

  function buildUI() {
    if (document.getElementById("kc-turbo-fab")) return;

    const fab = document.createElement("button");
    fab.id = "kc-turbo-fab";
    fab.innerHTML = `<span class="kc-dot"></span><span>⚡ KimCat B店极速建联</span>`;
    document.body.appendChild(fab);

    const drawer = document.createElement("div");
    drawer.id = "kc-turbo-drawer";
    drawer.innerHTML = `
      <div class="kc-hdr">
        <div>
          <div class="kc-hdr-title">⚡ KimCat B店达人极速建联助手 v1.0</div>
          <div class="kc-hdr-sub">Kim Cát Tâm Điện (7494953502464379278) · 0元原生接口 · 零寄样15%+7%</div>
        </div>
        <button class="kc-close" id="kc-btn-close">收起 ✕</button>
      </div>

      <div class="kc-stats">
        <div class="kc-stat"><div class="kc-stat-val" id="kc-st-today">--</div><div class="kc-stat-lbl">B店今日确认发</div></div>
        <div class="kc-stat"><div class="kc-stat-val" id="kc-st-dedup">--</div><div class="kc-stat-lbl">本地去重池(人)</div></div>
        <div class="kc-stat"><div class="kc-stat-val" id="kc-st-session">0 (0批)</div><div class="kc-stat-lbl">本次插件实发</div></div>
      </div>

      <div class="kc-tabs">
        <div class="kc-tab kc-active" data-tab="market">⚡ 达人广场顺延</div>
        <div class="kc-tab" data-tab="precision">🎯 精准名单/A店池</div>
        <div class="kc-tab" data-tab="quota">📊 实时额度与说明</div>
      </div>

      <div class="kc-body">
        <div class="kc-field">
          <label>推广单品（单品独立建计划 · 自动带专属高转化越南语话术）</label>
          <select id="kc-sku-select"></select>
        </div>

        <div class="kc-row3">
          <div class="kc-field">
            <label>标准佣金 (%)</label>
            <input type="number" id="kc-std-comm" value="15" min="1" max="80" />
          </div>
          <div class="kc-field">
            <label>广告佣金 (%)</label>
            <input type="number" id="kc-ads-comm" value="7" min="0" max="50" />
          </div>
          <div class="kc-field">
            <label>批次间隔 (秒)</label>
            <input type="number" id="kc-batch-delay" value="15" min="8" max="60" />
          </div>
        </div>

        <div class="kc-row2">
          <div class="kc-field">
            <label>本轮目标人数（推荐 100–300）</label>
            <input type="number" id="kc-target-cnt" value="150" min="10" max="1000" step="50" />
          </div>
          <div class="kc-field">
            <label>每批打包上限（官方最高 50）</label>
            <input type="number" id="kc-batch-size" value="50" min="10" max="50" />
          </div>
        </div>

        <!-- TAB 1: MARKETPLACE -->
        <div id="kc-pane-market">
          <div class="kc-row2">
            <div class="kc-field">
              <label>垂直关键词（可选，留空扫大池）</label>
              <input type="text" id="kc-keyword" placeholder="留空或填越语词..." />
            </div>
            <div class="kc-field">
              <label>商品类目筛选（可选）</label>
              <select id="kc-cat-select"><option value="">全部相关类目</option></select>
            </div>
          </div>

          <div class="kc-field" style="margin-top:8px;">
            <label>达人等级锁定（默认 0–4 级无限额；5–8 级消耗周额度）</label>
            <div class="kc-badge-row" id="kc-level-chips">
              <label class="kc-chip"><input type="checkbox" value="0" checked /> 0级</label>
              <label class="kc-chip"><input type="checkbox" value="1" checked /> 1级</label>
              <label class="kc-chip"><input type="checkbox" value="2" checked /> 2级</label>
              <label class="kc-chip"><input type="checkbox" value="3" checked /> 3级</label>
              <label class="kc-chip"><input type="checkbox" value="4" checked /> 4级</label>
              <label class="kc-chip kc-warn"><input type="checkbox" value="5" /> 5级</label>
              <label class="kc-chip kc-warn"><input type="checkbox" value="6" /> 6级</label>
            </div>
          </div>
        </div>

        <!-- TAB 2: PRECISION LIST -->
        <div id="kc-pane-precision" style="display:none;">
          <div class="kc-field">
            <label>一键加载本地精准池（A店/竞品高产达人）</label>
            <select id="kc-pool-select"><option value="">-- 手动粘贴或选择本地精准池 --</option></select>
          </div>
          <div class="kc-field" style="margin-top:6px;">
            <label>精确 @handle 列表（每行一个或逗号分隔）</label>
            <textarea id="kc-precision-handles" rows="4" placeholder="例如：&#10;taphoanhachip89&#10;reviewgiadung01"></textarea>
          </div>
          <label class="kc-chip" style="margin-top:4px;"><input type="checkbox" id="kc-prec-lv04" checked /> 仅发送 0–4 级（保护 5–8 级周额度）</label>
        </div>

        <!-- TAB 3: QUOTA INFO -->
        <div id="kc-pane-quota" style="display:none;">
          <div class="kc-log" id="kc-quota-box" style="min-height:90px;">点击“刷新状态”获取 B 店实时等级额度与 24h 计划配额...</div>
        </div>

        <div class="kc-badge-row">
          <label class="kc-chip"><input type="checkbox" id="kc-opt-90d" checked /> 过滤90天已邀</label>
          <label class="kc-chip"><input type="checkbox" id="kc-opt-local-dedup" checked /> 联动本地2.9万+去重</label>
          <span class="kc-chip kc-warn">🔒 严格0寄样 (OFF)</span>
        </div>

        <div class="kc-field">
          <label>越南语邀约话术（支持 {{user_name}} 自动插昵称 · 自动附 Zalo 0789.350.721）</label>
          <textarea id="kc-msg-vi" rows="4"></textarea>
        </div>

        <div class="kc-log" id="kc-log-box"></div>
      </div>

      <div class="kc-actions">
        <button class="kc-btn kc-btn-primary" id="kc-btn-start">🚀 一键极速建联</button>
        <button class="kc-btn kc-btn-stop" id="kc-btn-stop" disabled>⏹ 停止</button>
        <button class="kc-btn kc-btn-sec" id="kc-btn-refresh">🔄 刷新</button>
      </div>
    `;
    document.body.appendChild(drawer);

    fab.addEventListener("click", () => drawer.classList.toggle("kc-open"));
    document.getElementById("kc-btn-close").addEventListener("click", () => drawer.classList.remove("kc-open"));

    // Tabs
    drawer.querySelectorAll(".kc-tab").forEach((t) => {
      t.addEventListener("click", () => {
        const name = t.dataset.tab;
        STATE.activeTab = name;
        drawer.querySelectorAll(".kc-tab").forEach((x) => x.classList.toggle("kc-active", x === t));
        document.getElementById("kc-pane-market").style.display = name === "market" ? "" : "none";
        document.getElementById("kc-pane-precision").style.display = name === "precision" ? "" : "none";
        document.getElementById("kc-pane-quota").style.display = name === "quota" ? "" : "none";
      });
    });

    document.getElementById("kc-sku-select").addEventListener("change", fillSkuDefaults);
    document.getElementById("kc-keyword").addEventListener("input", (e) => {
      e.target.dataset.auto = "0";
    });
    document.getElementById("kc-pool-select").addEventListener("change", (e) => {
      const k = e.target.value;
      if (!k || !STATE.bootstrap || !STATE.bootstrap.precision_pools) return;
      const arr = STATE.bootstrap.precision_pools[k] || [];
      document.getElementById("kc-precision-handles").value = arr.join("\n");
      appendLog(`📋 已载入本地精准池 [${k}]：共 ${arr.length} 个 @handle`, "ok");
    });

    document.getElementById("kc-btn-stop").addEventListener("click", () => {
      STATE.stopRequested = true;
      appendLog("⏹️ 收到停止指令，正在优雅收尾当前请求...", "warn");
    });

    document.getElementById("kc-btn-refresh").addEventListener("click", () => refreshBootstrap());

    document.getElementById("kc-btn-start").addEventListener("click", async () => {
      if (STATE.running) return;
      const sku = getSelectedSku();
      if (!sku) {
        appendLog("❌ 未加载 B 店商品列表，请先点击刷新！", "err");
        return;
      }
      const levels = Array.from(document.querySelectorAll("#kc-level-chips input:checked")).map((i) => Number(i.value));
      if (STATE.activeTab === "market" && levels.length === 0) {
        appendLog("⚠️ 请至少勾选一个达人等级（推荐 0–4 级）！", "warn");
        return;
      }
      const opts = {
        stdComm: Number(document.getElementById("kc-std-comm").value || 15),
        adsComm: Number(document.getElementById("kc-ads-comm").value || 7),
        batchDelaySec: Number(document.getElementById("kc-batch-delay").value || 15),
        targetCount: Number(document.getElementById("kc-target-cnt").value || 150),
        batchSize: Number(document.getElementById("kc-batch-size").value || 50),
        keyword: (document.getElementById("kc-keyword").value || "").trim(),
        categoryId: document.getElementById("kc-cat-select").value || "",
        levels,
        notInvited90d: document.getElementById("kc-opt-90d").checked,
        useLocalDedup: document.getElementById("kc-opt-local-dedup").checked,
        precisionLv04Only: document.getElementById("kc-prec-lv04").checked,
        msgVi: (document.getElementById("kc-msg-vi").value || "").trim(),
      };

      STATE.stopRequested = false;
      setRunningUI(true);
      try {
        if (STATE.activeTab === "precision") {
          await runPrecisionListMode(sku, opts);
        } else {
          await runMarketplaceMode(sku, opts);
        }
      } catch (err) {
        appendLog(`❌ 运行异常: ${String(err)}`, "err");
      } finally {
        setRunningUI(false);
      }
    });
  }

  async function refreshBootstrap() {
    const info = await callMain("get_shop_and_quota", {});
    if (info.wrong_shop) {
      return false; // Silently refuse non-B shops!
    }
    STATE.verifiedShopId = info.shop_id || B_SHOP_ID;

    const boot = await callBg("bootstrap", { shop_id: B_SHOP_ID });
    if (!boot || !boot.ok) {
      STATE.bootstrap = {
        ok: true,
        skus: FALLBACK_B_SKUS,
        known_by_pid: {},
        known_total_unique: 0,
        today_confirmed_sent: 0,
        zalo_phone: "789350721",
        categories_vn: [
          { id: "600001", name: "家居用品 (Home Supplies)" },
          { id: "601450", name: "美妆个护 (Beauty & Personal Care)" },
          { id: "600024", name: "厨具 (Kitchenware)" },
          { id: "605248", name: "电脑和办公设备 (Computers & Office)" },
        ],
      };
      appendLog(`⚠️ 未通过扩展后台连接 :8788（请在 chrome://extensions 加载本插件以开启 2.9 万+ 去重与自动日报同步）；当前已载入内置 7 品极速模式`, "warn");
    } else {
      STATE.bootstrap = boot;
    }
    STATE.knownSetByPid = {};

    const sel = document.getElementById("kc-sku-select");
    if (sel) {
      const prev = sel.value;
      sel.innerHTML = "";
      for (const s of STATE.bootstrap.skus || []) {
        const op = document.createElement("option");
        op.value = s.pid;
        op.textContent = `${s.name_zh} (${s.pid.slice(-6)})`;
        sel.appendChild(op);
      }
      if (prev) sel.value = prev;
      fillSkuDefaults();
    }

    const catSel = document.getElementById("kc-cat-select");
    if (catSel && catSel.options.length <= 1) {
      for (const c of STATE.bootstrap.categories_vn || []) {
        const op = document.createElement("option");
        op.value = c.id;
        op.textContent = c.name;
        catSel.appendChild(op);
      }
    }

    const poolSel = document.getElementById("kc-pool-select");
    if (poolSel && poolSel.options.length <= 1 && STATE.bootstrap.precision_pools) {
      for (const [k, arr] of Object.entries(STATE.bootstrap.precision_pools)) {
        const op = document.createElement("option");
        op.value = k;
        op.textContent = `${k} (${arr.length}人)`;
        poolSel.appendChild(op);
      }
    }

    const qBox = document.getElementById("kc-quota-box");
    if (qBox) {
      const rl = (info.rate_limit && info.rate_limit.rule) || {};
      const q = (info.quota && info.quota.quota) || {};
      qBox.textContent =
        `店铺：${info.shop_name} (${info.shop_id})\n` +
        `24小时新建计划上限：${rl.group_cnt_limit_for24 || 200} 批（每批50人 = 最高 10,000 人/天）\n` +
        `生效中计划上限：${rl.effective_group_cnt_limit || 1000} 个\n` +
        `当前周已用额度：${q.used_num || "--"}（0–4 级无限额）\n` +
        `本地去重池：${STATE.bootstrap.known_total_unique || 0} 位不重复历史达人\n` +
        `滑块冷静状态：${(STATE.bootstrap.captcha_cooldown_min || 0) > 0 ? "冷却剩 " + STATE.bootstrap.captcha_cooldown_min + " 分钟" : "正常就绪 ✅"}`;
    }

    updateStatCards();
    if (boot && boot.ok) {
      appendLog(
        `✅ B店认证通过 | 本地去重库=${boot.known_total_unique}人 | 今日已确认发=${boot.today_confirmed_sent}人 | 可一键直发！`,
        "ok"
      );
    }
    return true;
  }

  async function init() {
    // Fast mount (<600ms): verify B-shop URL first, build UI immediately, then refresh live shop/quota & :8788 dedup!
    await sleep(600);
    if (location.href.includes(C_SHOP_ID)) return;
    buildUI();
    const ok = await refreshBootstrap();
    if (ok === false) {
      document.getElementById("kc-turbo-fab")?.remove();
      document.getElementById("kc-turbo-drawer")?.remove();
    }
  }

  init();
})();
