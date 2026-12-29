// KimCat / GNCN Operations Suite Extension v2.0 — Floating Modular Software UI (Isolated World)
// First-Principles 4-Tab Operations Cockpit inside TikTok Seller & Affiliate Center:
//  - Tab 1 (⚡ 极速建联): Marketplace Sequential + 6-SKU Phase-1 Original-Shop Poaching + Auto Contact Harvester -> Zalo CRM
//  - Tab 2 (📦 商品促销): Native same-origin live stock/price/50% promo audit + 1-click sync to :8788
//  - Tab 3 (🎁 审样打分): Transparent 0-100 Green/Yellow/Red Sample Scorer (L0 STRICTLY MANUAL APPROVAL ONLY!)
//  - Tab 4 (🧭 6板块总控): Live :8788 6-Module Software Suite status (C-shop HARD-HIDES Ads!)
//
// L0 ABSOLUTE GUARDRAILS:
//  - NEVER mounts on Ads / GMV Max URLs (/ads-creation, ads.tiktok.com, /gmv-max).
//  - NEVER auto-approves free samples.
//  - Instant CAPTCHA circuit-breaker (0 bypass).

(function () {
  if (window.__KC_B_TURBO_UI_INIT__) return;
  if (/\/ads-creation|ads\.tiktok\.com|\/gmv-max|\/compass\/gmv/i.test(location.href)) return;
  window.__KC_B_TURBO_UI_INIT__ = true;

  const B_SHOP_ID = "7494953502464379278";
  const C_SHOP_ID = "7495154641057121753";
  const NS_REQ = "KC_B_TURBO_MAIN_REQ";
  const NS_RES = "KC_B_TURBO_MAIN_RES";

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
    return { ok: false, error: "extension_runtime_unavailable" };
  }

  function sleep(ms) { return new Promise((r) => setTimeout(r, ms)); }
  function randBetween(minMs, maxMs) { return Math.floor(minMs + Math.random() * Math.max(0, maxMs - minMs)); }
  function nowHms() {
    const d = new Date();
    return [d.getHours(), d.getMinutes(), d.getSeconds()].map((n) => String(n).padStart(2, "0")).join(":");
  }
  function planStamp() {
    const d = new Date();
    return [d.getMonth() + 1, d.getDate(), d.getHours(), d.getMinutes()].map((n) => String(n).padStart(2, "0")).join("");
  }
  function escHtml(s) {
    return String(s || "").replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }

  const STATE = {
    verifiedShopId: "",
    shopRole: "B",
    shopName: "Kim Cát Tâm Điện",
    adsAllowed: true,
    bootstrap: null,
    knownSetByPid: {},
    running: false,
    stopRequested: false,
    sessionSent: 0,
    sessionBatches: 0,
    harvestedContacts: 0,
    topModule: "aff",
    affSubTab: "market",
    lastCatalogProducts: [],
    lastCatalogPromos: {},
  };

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
    const visit = (item) => {
      if (!item) return;
      if (typeof item === "string") { bad.add(item); return; }
      if (typeof item !== "object") return;
      const id = item.creator_oec_id || (item.base_info && item.base_info.creator_oec_id) || item.creator_id || "";
      if (id) bad.add(String(id));
      for (const nk of ["creator_id_list", "creator_list", "creators", "conflict_creators", "conflict_creator_info_list"]) {
        if (Array.isArray(item[nk])) {
          for (const sub of item[nk]) visit(sub);
        }
      }
    };
    try {
      const d = (conflictResp && conflictResp.data) || conflictResp || {};
      const lists = [
        d.conflict_creator_id_list,
        d.conflict_creators,
        d.overlap_creator_list,
        d.conflict_list,
        d.data && d.data.conflict_creator_id_list,
        d.data && d.data.conflict_list,
        d.data && d.data.creator_conflict_list,
      ];
      for (const lst of lists) {
        if (!Array.isArray(lst)) continue;
        for (const item of lst) visit(item);
      }
    } catch (_e) {}
    return bad;
  }

  async function sendOneBatch(sku, batchCreators, batchIdx, opts) {
    const pid = sku.pid;
    let list = batchCreators.slice(0, 50);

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
        appendLog(`🛡️ 重叠保护剔除 ${overlapRemoved} 位旧计划达人（0 覆盖）`, "warn");
      }
    }
    if (list.length === 0) return { ok: false, skipped_all_overlap: true, overlapRemoved };

    const planName = `${(sku.plan_prefix || "KC_V2").slice(0, 17)}_T${planStamp().slice(2)}_${batchIdx}`.slice(0, 30);
    const res = await callMain("create_invitation", {
      product_id: pid,
      plan_name: planName,
      message: opts.msgVi,
      std_comm: opts.stdComm,
      ads_comm: opts.adsComm,
      free_sample: Boolean(opts.freeSample),
      allow_c_shop_v2: STATE.shopRole === "C",
      expiry_days: 14,
      zalo_phone: (STATE.bootstrap && STATE.bootstrap.zalo_phone) || "789350721",
      creator_oec_ids: list.map((c) => c.oec_id),
    });

    if (res.captcha) return { captcha: true, message: res.message || "触发滑块/限流" };

    const invId = String(
      (res.data && res.data.data && res.data.data.invitation && res.data.data.invitation.id) ||
        (res.data && res.data.data && res.data.data.invitation_group_id) ||
        (res.data && res.data.data && res.data.data.id) ||
        ""
    );

    if (!res.ok || !invId) {
      return { ok: false, code: res.code, message: res.message || JSON.stringify(res.data || {}).slice(0, 180) };
    }

    const known = getKnownSet(pid);
    for (const c of list) {
      if (c.handle) known.add(c.handle.toLowerCase());
    }
    STATE.sessionSent += list.length;
    STATE.sessionBatches += 1;
    updateStatCards();

    const syncResp = await callBg("log_batch", {
      payload: {
        shop_id: STATE.verifiedShopId || B_SHOP_ID,
        allow_c_shop: STATE.shopRole === "C",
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
        free_sample: Boolean(opts.freeSample),
        keyword: opts.keyword || "",
        source: STATE.shopRole === "C" ? "Ops_Suite_V2_C" : "KimCat_Ops_Suite_V2",
      },
    });

    appendLog(
      `✅ 批次#${batchIdx} 成功！人数=${list.length} | ID=${invId} | ${opts.stdComm}%+${opts.adsComm}% | 样品=${opts.freeSample ? "免样手审" : "0寄样"} | 回写=${syncResp.ok ? "OK" : syncResp.error}`,
      "ok"
    );
    return { ok: true, invitation_id: invId, sent_cnt: list.length };
  }

  async function handleCaptchaTrip(reason) {
    appendLog(`🚨 滑块/风控秒熔断：${reason} — 已立即停手保护账号！`, "err");
    await callBg("report_captcha", {
      payload: {
        shop_id: STATE.verifiedShopId || B_SHOP_ID,
        allow_c_shop: STATE.shopRole === "C",
        cooldown_hours: 3,
        reason,
      },
    });
  }

  async function runMarketplaceMode(sku, opts) {
    const targetTotal = Math.max(1, Math.min(1000, opts.targetCount));
    const batchSize = Math.max(10, Math.min(50, opts.batchSize));
    const known = getKnownSet(sku.pid);
    const seenOec = new Set();
    const collected = [];

    appendLog(
      `🚀 [${STATE.shopRole}店达人广场] ${sku.name_zh} | 目标=${targetTotal}人 | ${opts.stdComm}%+${opts.adsComm}% | ${opts.freeSample ? "免样手审" : "0寄样"}`,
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

      if (r.captcha) { await handleCaptchaTrip(r.message || "marketplace/find 触发验证"); return; }
      if (!r.ok) { appendLog(`⚠️ 第 ${page + 1} 页拉取异常 (code=${r.code}): ${r.message}`, "warn"); break; }

      // Auto-harvest creator bio VN phones directly into Zalo CRM!
      if (Array.isArray(r.harvested_contacts) && r.harvested_contacts.length > 0) {
        const cr = await callBg("save_contacts", {
          payload: { source: "extension_v2_marketplace_harvester", contacts: r.harvested_contacts },
        });
        if (cr && cr.ok && (cr.inserted || cr.updated)) {
          STATE.harvestedContacts += (cr.inserted || 0) + (cr.updated || 0);
          appendLog(`📱 自动提号入 Zalo CRM: +${cr.inserted} 新增 / ${cr.updated} 补全`, "ok");
        }
      }

      const rawList = (r.data && r.data.creator_profile_list) || [];
      const np = (r.data && r.data.next_pagination) || {};
      if (rawList.length === 0) break;

      let pageAdded = 0;
      for (const c of rawList) {
        const oecId = String((c.creator_oecuid && c.creator_oecuid.value) || "");
        const handle = String((c.handle && c.handle.value) || "").trim().toLowerCase();
        if (!oecId || seenOec.has(oecId)) continue;
        if (opts.useLocalDedup && handle && known.has(handle)) { skippedDup += 1; continue; }
        seenOec.add(oecId);
        collected.push({ oec_id: oecId, handle });
        pageAdded += 1;
        if (collected.length >= targetTotal) break;
      }

      appendLog(`📄 第 ${page + 1} 页扫描 ${rawList.length} → +${pageAdded}（累计 ${collected.length}/${targetTotal} · 去重 ${skippedDup}）`);
      if (!np.has_more) break;
      page = Number(np.next_page !== undefined ? np.next_page : page + 1);
      if (np.search_key) searchKey = np.search_key;
      nextCursor = np.next_item_cursor !== undefined ? np.next_item_cursor : null;
      await sleep(randBetween(1200, 2200));
    }

    if (STATE.stopRequested || collected.length === 0) {
      appendLog(STATE.stopRequested ? "⏹️ 已手动停止。" : "⚠️ 未筛到新达人，可清空关键词重试。", "warn");
      return;
    }

    const totalBatches = Math.ceil(collected.length / batchSize);
    for (let b = 0; b < totalBatches; b++) {
      if (STATE.stopRequested) break;
      const bRes = await sendOneBatch(sku, collected.slice(b * batchSize, (b + 1) * batchSize), b + 1, opts);
      if (bRes.captcha) { await handleCaptchaTrip(bRes.message); break; }
      if (!bRes.ok && !bRes.skipped_all_overlap) {
        appendLog(`❌ 批次#${b + 1} 失败 (code=${bRes.code}): ${bRes.message}`, "err");
        if (/limit|quota|上限|频繁|额度/i.test(String(bRes.message || ""))) break;
      }
      if (b + 1 < totalBatches && !STATE.stopRequested) {
        const jitterMs = randBetween(Math.max(8, opts.batchDelaySec) * 1000, (opts.batchDelaySec + 6) * 1000);
        appendLog(`⏳ 停顿 ${(jitterMs / 1000).toFixed(1)}s 发下一批...`);
        await sleep(jitterMs);
      }
    }
    appendLog(`🏁 本轮建联结束！会话累计发送 ${STATE.sessionSent} 人，自动提号 ${STATE.harvestedContacts} 个。`, "ok");
  }

  async function runPrecisionListMode(sku, opts) {
    const rawText = (document.getElementById("kc-precision-handles")?.value || "").trim();
    const rawHandles = Array.from(
      new Set(
        rawText.split(/[\s,，;；\n\r]+/).map((s) => s.trim().replace(/^@/, "").toLowerCase()).filter((s) => s.length >= 2)
      )
    );
    if (rawHandles.length === 0) {
      appendLog("⚠️ 请先选择「6品原店撬单预设」或粘贴 @handle 名单！", "warn");
      return;
    }

    const known = getKnownSet(sku.pid);
    const freshHandles = opts.useLocalDedup ? rawHandles.filter((h) => !known.has(h)) : rawHandles;
    appendLog(`🎯 [原店撬单/精准池] 总 ${rawHandles.length} → 去重后 ${freshHandles.length} 个`, "info");
    if (freshHandles.length === 0) { appendLog("ℹ️ 名单内达人均已建联过。", "warn"); return; }

    const resolved = [];
    const cap = Math.min(freshHandles.length, Math.max(1, Math.min(500, opts.targetCount)));
    for (let i = 0; i < cap; i++) {
      if (STATE.stopRequested) break;
      const h = freshHandles[i];
      const r = await callMain("search_creator_handle", { handle: h });
      if (r.captcha) { await handleCaptchaTrip(r.message || "search/creator 触发验证"); return; }
      const cs = (r.data && r.data.data && r.data.data.creators) || [];
      const exact = cs.find((c) => String(c.user_name || "").toLowerCase() === h) || cs[0];
      if (exact && exact.creator_oec_id && !exact.is_creator_blocked_by_shop && !exact.is_privacy_user) {
        const lv = Number(exact.creator_level !== undefined ? exact.creator_level : -1);
        if (!opts.precisionLv04Only || lv <= 4) {
          resolved.push({ oec_id: String(exact.creator_oec_id), handle: exact.user_name || h });
        }
      }
      if ((i + 1) % 10 === 0 || i + 1 === cap) {
        appendLog(`🔎 解析 ${i + 1}/${cap} → 可邀 ${resolved.length}`);
      }
      await sleep(randBetween(500, 1000));
    }
    if (resolved.length === 0 || STATE.stopRequested) { appendLog("⚠️ 未解析出可邀约达人或已中止。", "warn"); return; }

    const batchSize = Math.max(10, Math.min(50, opts.batchSize));
    const totalBatches = Math.ceil(resolved.length / batchSize);
    for (let b = 0; b < totalBatches; b++) {
      if (STATE.stopRequested) break;
      const bRes = await sendOneBatch(sku, resolved.slice(b * batchSize, (b + 1) * batchSize), b + 1, opts);
      if (bRes.captcha) { await handleCaptchaTrip(bRes.message); break; }
      if (b + 1 < totalBatches && !STATE.stopRequested) {
        await sleep(randBetween(Math.max(8, opts.batchDelaySec) * 1000, (opts.batchDelaySec + 6) * 1000));
      }
    }
    appendLog(`🏁 精准池批量建联完成！会话累计 ${STATE.sessionSent} 人。`, "ok");
  }

  // ==================== MODULE 3: LIVE CATALOG & 50% PROMO ====================
  async function runCatalogPull(autoSync = true) {
    const statusEl = document.getElementById("kc-cat-status");
    const listEl = document.getElementById("kc-cat-list");
    if (statusEl) statusEl.textContent = "⏳ 正在调用同源原生商品/促销 JSON API...";
    const [pRes, prRes] = await Promise.all([
      callMain("fetch_seller_products", {}),
      callMain("fetch_seller_promos", {}),
    ]);
    if (!pRes || !pRes.ok) {
      if (statusEl) statusEl.textContent = `⚠️ 拉取失败（请确保当前在 seller-vn.tiktok.com/product 或 /promotion 页）: ${(pRes && pRes.message) || ""}`;
      return;
    }
    const prods = pRes.products || [];
    STATE.lastCatalogProducts = prods;
    STATE.lastCatalogPromos = (prRes && prRes.summary) || {};
    const missing50 = prods.filter((p) => !p.has_50pct).length;
    const lowStk = prods.filter((p) => Number(p.stock || 0) < 100).length;

    if (listEl) {
      listEl.innerHTML = prods.length
        ? prods.slice(0, 30).map((p) => `
            <div class="kc-mini-card">
              <div class="kc-mini-top">
                <span class="kc-mini-name">${escHtml(p.name)}</span>
                <span class="kc-pill ${p.has_50pct ? "ok" : "bad"}">${p.has_50pct ? "50%折生效" : "⚠️缺促销"}</span>
              </div>
              <div class="kc-mini-sub">ID:${escHtml(p.pid.slice(-6))} · 库存 <b class="${p.stock < 100 ? "err" : "ok"}">${p.stock}</b> · 原价 ${escHtml(p.orig_price || "--")} · ${escHtml(p.status)}</div>
            </div>`).join("")
        : `<div class="kc-mini-sub">未返回在售商品（请切换到 商品管理 页后重试）</div>`;
    }
    if (statusEl) {
      statusEl.textContent = `✅ 实时拉取 ${prods.length} 款在售 | 缺促销 ${missing50} 款 | 低库存 ${lowStk} 款`;
    }
    if (autoSync && prods.length > 0) {
      const sy = await callBg("sync_catalog", {
        payload: {
          shop_id: STATE.verifiedShopId || pRes.shop_id,
          products: prods,
          promos_summary: STATE.lastCatalogPromos,
          action_note: "extension_v2_live_pull",
        },
      });
      if (sy && sy.ok && statusEl) {
        statusEl.textContent += ` · ☁️已同步至 8788 (${sy.saved_products}款)`;
      }
    }
  }

  // ==================== MODULE 4: SAMPLE SMART SCORER (MANUAL ONLY!) ====================
  async function runSampleScanAndScore(demoFallback = false) {
    const statusEl = document.getElementById("kc-smp-status");
    const listEl = document.getElementById("kc-smp-list");
    if (statusEl) statusEl.textContent = "⏳ 正在拉取待办/未读IM并执行 0-100 智能打分...";
    const res = await callMain("fetch_sample_todos_and_im", {});
    let applicants = (res && res.visible_applicants) || [];
    let isDemo = false;
    if (applicants.length === 0 && demoFallback) {
      isDemo = true;
      applicants = [
        { handle: "review_nhacua_pro", gmv_30d_vnd: 28000000, units_30d: 210, followers: 32000, avg_views: 5500, sample_post_rate_pct: 88, category_match: true },
        { handle: "me_bim_saigon", gmv_30d_vnd: 6500000, units_30d: 45, followers: 4800, avg_views: 1200, sample_post_rate_pct: 55, category_match: true },
        { handle: "freebie_hunter_01", gmv_30d_vnd: 0, units_30d: 0, followers: 350, avg_views: 90, sample_post_rate_pct: 10, category_match: false },
      ];
    }
    const sc = await callBg("score_samples", { payload: { applicants } });
    const scored = (sc && sc.applicants) || [];

    if (!isDemo && applicants.length > 0) {
      await callBg("sync_samples", {
        payload: {
          shop_id: STATE.verifiedShopId || B_SHOP_ID,
          applicants,
          unread_aff_im: (res && res.unread_aff_im) || 0,
          unread_buyer_im: (res && res.unread_buyer_im) || 0,
        },
      });
    }

    if (statusEl) {
      statusEl.textContent = `未读达人IM: ${(res && res.unread_aff_im) || 0} | 未读买家客服: ${(res && res.unread_buyer_im) || 0} | 打分 ${scored.length} 人${isDemo ? " (演示样例)" : ""}`;
    }
    if (listEl) {
      listEl.innerHTML = scored.length
        ? scored.map((a) => {
            const cls = a.tier === "GREEN_RECOMMEND" ? "ok" : a.tier === "YELLOW_REVIEW" ? "warn" : "bad";
            const icon = a.tier === "GREEN_RECOMMEND" ? "🟢" : a.tier === "YELLOW_REVIEW" ? "🟡" : "🔴";
            return `
              <div class="kc-mini-card">
                <div class="kc-mini-top">
                  <span class="kc-mini-name">@${escHtml(a.handle)}</span>
                  <span class="kc-pill ${cls}">${icon} ${a.score}分 · ${escHtml(a.action_hint)}</span>
                </div>
                <div class="kc-mini-sub">${escHtml((a.reasons || []).join(" · "))}</div>
              </div>`;
          }).join("")
        : `<div class="kc-mini-sub">当前页面未检测到待审样品行。请打开「样品申请」列表页，或点击上方「试跑打分演示」。</div>`;
    }
  }

  // ==================== MODULE 4 (TAB 4): LIVE 8788 6-MODULE SUITE OVERVIEW ====================
  async function loadSuiteOverview() {
    const box = document.getElementById("kc-suite-box");
    if (!box) return;
    box.innerHTML = `<div class="kc-mini-sub">⏳ 正在直连本地 :8788 6大业务板块...</div>`;
    const ov = await callBg("suite_overview", {});
    if (!ov || !ov.ok || !ov.modules) {
      box.innerHTML = `<div class="kc-mini-sub err">❌ 无法连接本地软件 http://127.0.0.1:8788 (${escHtml((ov && ov.error) || "")})</div>`;
      return;
    }
    const m = ov.modules;
    const isC = STATE.shopRole === "C";
    const m1Html = isC
      ? `<div class="kc-mini-card"><div class="kc-mini-top"><span class="kc-mini-name">① 投流控制中心</span><span class="kc-pill warn">🛡️ C店L0硬隔离</span></div><div class="kc-mini-sub">当前处于 C店 (Góc Nhà Của Nàng)，L0红线永久禁止展示与触碰广告户。</div></div>`
      : `<div class="kc-mini-card"><div class="kc-mini-top"><span class="kc-mini-name">① B店 P1官方API投流</span><span class="kc-pill ok">${m.m1_ads.active_count || 0} 在跑</span></div><div class="kc-mini-sub">今日ROI ${(Number((m.m1_ads.summary_today || {}).roi) || 0).toFixed(2)} | 7日ROI ${(Number((m.m1_ads.summary_7d || {}).roi) || 0).toFixed(2)} | 弱视频候选 ${(m.m1_ads.weak_videos && m.m1_ads.weak_videos.weak_count) || 0}</div></div>`;

    box.innerHTML =
      m1Html +
      `<div class="kc-mini-card"><div class="kc-mini-top"><span class="kc-mini-name">② 达人极速建联</span><span class="kc-pill ok">今日 ${m.m2_affiliate.b_shop.today_confirmed_sent}</span></div><div class="kc-mini-sub">B店去重池 ${m.m2_affiliate.b_shop.known_total_unique} 人 | 6品原店撬单池就绪</div></div>` +
      `<div class="kc-mini-card"><div class="kc-mini-top"><span class="kc-mini-name">③ 商品库存与50%促销</span><span class="kc-pill ${m.m3_catalog.b_shop.missing_50pct_count ? "warn" : "ok"}">缺折 ${m.m3_catalog.b_shop.missing_50pct_count}</span></div><div class="kc-mini-sub">B店同步: ${escHtml(m.m3_catalog.b_shop.synced_at_vn)} | C店 6/6 50%折生效</div></div>` +
      `<div class="kc-mini-card"><div class="kc-mini-top"><span class="kc-mini-name">④ 样品打分 & 客服</span><span class="kc-pill ok">仅人工批样</span></div><div class="kc-mini-sub">WF28 已护评 ${m.m4_samples.wf28_replied_reviews} 条 | C店待审 ${m.m4_samples.c_shop.pending_samples} 单</div></div>` +
      `<div class="kc-mini-card"><div class="kc-mini-top"><span class="kc-mini-name">⑤ Video Factory V2 产线</span><span class="kc-pill ok">在仓 ${m.m5_video_v2.in_stock_count}/${m.m5_video_v2.sku_count}</span></div><div class="kc-mini-sub">过审待传 ${m.m5_video_v2.approved_ready_total} 条 | 待审 ${m.m5_video_v2.pending_review_total} 条 | 商用BGM ${m.m5_video_v2.bgm_tracks_ready} 首</div></div>` +
      `<div class="kc-mini-card"><div class="kc-mini-top"><span class="kc-mini-name">⑥ D店测品 & Zalo CRM</span><span class="kc-pill ok">15s守护在线</span></div><div class="kc-mini-sub">Zalo入库 ${m.m6_dshop_zalo.zalo.crm.total_creators} 人 (有号 ${m.m6_dshop_zalo.zalo.crm.with_phone} / 今日加 ${m.m6_dshop_zalo.zalo.crm.added_today}) | D店已探 ${m.m6_dshop_zalo.d_shop.total_scouted} 品</div></div>`;
  }

  function switchTopModule(mod) {
    STATE.topModule = mod;
    const drawer = document.getElementById("kc-turbo-drawer");
    if (!drawer) return;
    drawer.querySelectorAll(".kc-mod-tab").forEach((x) => x.classList.toggle("kc-active", x.dataset.mod === mod));
    ["aff", "cat", "smp", "suite"].forEach((k) => {
      const el = document.getElementById("kc-mod-" + k);
      if (el) el.style.display = k === mod ? "" : "none";
    });
    const affAct = document.getElementById("kc-aff-actions");
    if (affAct) affAct.style.display = mod === "aff" ? "flex" : "none";
    if (mod === "suite") loadSuiteOverview();
  }

  function buildUI() {
    if (document.getElementById("kc-turbo-fab")) return;

    const fab = document.createElement("button");
    fab.id = "kc-turbo-fab";
    fab.innerHTML = `<span class="kc-dot"></span><span id="kc-fab-lbl">⚡ 全能运营助手 v2.0</span>`;
    document.body.appendChild(fab);

    const drawer = document.createElement("div");
    drawer.id = "kc-turbo-drawer";
    drawer.innerHTML = `
      <div class="kc-hdr">
        <div>
          <div class="kc-hdr-title" id="kc-hdr-title">⚡ 全能电商运营助手 v2.0</div>
          <div class="kc-hdr-sub" id="kc-hdr-sub">正在识别当前店铺...</div>
        </div>
        <button class="kc-close" id="kc-btn-close">收起 ✕</button>
      </div>

      <div class="kc-mod-tabs">
        <div class="kc-mod-tab kc-active" data-mod="aff">⚡ 极速建联</div>
        <div class="kc-mod-tab" data-mod="cat">📦 商品促销</div>
        <div class="kc-mod-tab" data-mod="smp">🎁 审样打分</div>
        <div class="kc-mod-tab" data-mod="suite">🧭 6板块总控</div>
      </div>

      <!-- ==================== MODULE 2: AFFILIATE OUTREACH ==================== -->
      <div class="kc-body" id="kc-mod-aff">
        <div class="kc-stats">
          <div class="kc-stat"><div class="kc-stat-val" id="kc-st-today">--</div><div class="kc-stat-lbl">今日确认发</div></div>
          <div class="kc-stat"><div class="kc-stat-val" id="kc-st-dedup">--</div><div class="kc-stat-lbl">去重池(人)</div></div>
          <div class="kc-stat"><div class="kc-stat-val" id="kc-st-session">0 (0批)</div><div class="kc-stat-lbl">本次实发</div></div>
        </div>

        <div class="kc-tabs">
          <div class="kc-tab kc-active" data-tab="market">⚡ 达人广场顺延</div>
          <div class="kc-tab" data-tab="precision">🎯 6品原店撬单/名单</div>
          <div class="kc-tab" data-tab="quota">📊 实时额度</div>
        </div>

        <div class="kc-field">
          <label>推广单品（自动载入专属越南语话术 + 佣金）</label>
          <select id="kc-sku-select"></select>
        </div>

        <div class="kc-row3">
          <div class="kc-field"><label>标佣 (%)</label><input type="number" id="kc-std-comm" value="15" min="1" max="80" /></div>
          <div class="kc-field"><label>广告佣 (%)</label><input type="number" id="kc-ads-comm" value="7" min="0" max="50" /></div>
          <div class="kc-field"><label>批次间隔(s)</label><input type="number" id="kc-batch-delay" value="15" min="8" max="60" /></div>
        </div>

        <div class="kc-row2">
          <div class="kc-field"><label>本轮目标人数</label><input type="number" id="kc-target-cnt" value="150" min="10" max="1000" step="50" /></div>
          <div class="kc-field"><label>每批上限 (≤50)</label><input type="number" id="kc-batch-size" value="50" min="10" max="50" /></div>
        </div>

        <div id="kc-pane-market">
          <div class="kc-row2">
            <div class="kc-field"><label>垂直关键词（可选）</label><input type="text" id="kc-keyword" placeholder="留空=全站大池..." /></div>
            <div class="kc-field"><label>商品类目筛选</label><select id="kc-cat-select"><option value="">全部相关类目</option></select></div>
          </div>
          <div class="kc-field" style="margin-top:6px;">
            <label>达人等级锁定（默认 0–4 级无限额 · 同步自动提取主页手机号进 Zalo CRM）</label>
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

        <div id="kc-pane-precision" style="display:none;">
          <div class="kc-field">
            <label>🔥 Phase 1 一键载入「6品原店撬单预设」（自动比原店高 2–5% + 5% Ads + 0寄样 + 5,000㎡大团队话术）</label>
            <select id="kc-poach6-select"><option value="">-- 选择到仓6品原店撬单包 --</option></select>
          </div>
          <div class="kc-field" style="margin-top:6px;">
            <label>或载入其他本地精准池</label>
            <select id="kc-pool-select"><option value="">-- 选择本地精准池 --</option></select>
          </div>
          <div class="kc-field" style="margin-top:6px;">
            <label>精确 @handle 列表</label>
            <textarea id="kc-precision-handles" rows="3" placeholder="每行一个 @handle..."></textarea>
          </div>
          <label class="kc-chip" style="margin-top:4px;"><input type="checkbox" id="kc-prec-lv04" checked /> 仅发送 0–4 级</label>
        </div>

        <div id="kc-pane-quota" style="display:none;">
          <div class="kc-log" id="kc-quota-box" style="min-height:90px;">点击“刷新”获取当前店铺实时额度...</div>
        </div>

        <div class="kc-badge-row">
          <label class="kc-chip"><input type="checkbox" id="kc-opt-90d" checked /> 过滤90天已邀</label>
          <label class="kc-chip"><input type="checkbox" id="kc-opt-local-dedup" checked /> 联动本地去重</label>
          <label class="kc-chip kc-warn"><input type="checkbox" id="kc-opt-free-sample" /> 🎁开启免费样(仅老板手审)</label>
        </div>

        <div class="kc-field">
          <label>越南语邀约话术（{{user_name}} + Zalo 0789.350.721）</label>
          <textarea id="kc-msg-vi" rows="3"></textarea>
        </div>

        <div class="kc-log" id="kc-log-box"></div>
      </div>

      <!-- ==================== MODULE 3: CATALOG & 50% PROMO ==================== -->
      <div class="kc-body" id="kc-mod-cat" style="display:none;">
        <div class="kc-row2">
          <button class="kc-btn kc-btn-primary" id="kc-btn-pull-cat">🔄 秒拉实时商品/库存/促销</button>
          <a class="kc-btn kc-btn-sec" style="text-align:center;text-decoration:none" href="https://seller-vn.tiktok.com/promotion/marketing-tools/management" target="_blank">🏷️ 打开50%折扣页</a>
        </div>
        <div class="kc-mini-sub" id="kc-cat-status">点击上方按钮，通过同源原生 JSON API 秒级扫描全店在售商品、库存与 50% 折扣状态，并自动同步至 8788 中控台。</div>
        <div id="kc-cat-list" class="kc-card-list"></div>
      </div>

      <!-- ==================== MODULE 4: SAMPLES SMART SCORER ==================== -->
      <div class="kc-body" id="kc-mod-smp" style="display:none;">
        <div class="kc-banner-warn">🔒 L0 硬规：本板块仅做 0–100 智能打分与红黄绿排序，绝不自动批样！</div>
        <div class="kc-row2" style="margin-bottom:6px;">
          <button class="kc-btn kc-btn-primary" id="kc-btn-sync-v4-smp">🔄 同步待审+拉视频</button>
          <a class="kc-btn kc-btn-sec" style="text-align:center;text-decoration:none" href="http://127.0.0.1:8788/sample-audit" target="_blank">🎁 打开独立审核台</a>
        </div>
        <div class="kc-row2">
          <button class="kc-btn kc-btn-sec" id="kc-btn-scan-smp">🔍 抓取当前页并打分</button>
          <button class="kc-btn kc-btn-sec" id="kc-btn-demo-smp">🧪 试跑打分演示</button>
        </div>
        <div class="kc-mini-sub" id="kc-smp-status">过完滑块点上方「🔄 同步待审+拉视频」即可原地触发 :8788 样品审核台 V4 拉片打分！</div>
        <div id="kc-smp-list" class="kc-card-list"></div>
      </div>

      <!-- ==================== TAB 4: 6-MODULE SUITE OVERVIEW ==================== -->
      <div class="kc-body" id="kc-mod-suite" style="display:none;">
        <div class="kc-row2">
          <button class="kc-btn kc-btn-primary" id="kc-btn-refresh-suite">🔄 刷新6板块实时态</button>
          <a class="kc-btn kc-btn-sec" style="text-align:center;text-decoration:none" href="http://127.0.0.1:8788/" target="_blank">🖥️ 打开 8788 软件台</a>
        </div>
        <div id="kc-suite-box" class="kc-card-list"></div>
      </div>

      <div class="kc-actions" id="kc-aff-actions">
        <button class="kc-btn kc-btn-primary" id="kc-btn-start">🚀 一键极速建联</button>
        <button class="kc-btn kc-btn-stop" id="kc-btn-stop" disabled>⏹ 停止</button>
        <button class="kc-btn kc-btn-sec" id="kc-btn-refresh">🔄 刷新</button>
      </div>
    `;
    document.body.appendChild(drawer);

    fab.addEventListener("click", () => drawer.classList.toggle("kc-open"));
    document.getElementById("kc-btn-close").addEventListener("click", () => drawer.classList.remove("kc-open"));

    drawer.querySelectorAll(".kc-mod-tab").forEach((t) => {
      t.addEventListener("click", () => switchTopModule(t.dataset.mod));
    });

    drawer.querySelectorAll(".kc-tab").forEach((t) => {
      t.addEventListener("click", () => {
        const name = t.dataset.tab;
        STATE.affSubTab = name;
        drawer.querySelectorAll(".kc-tab").forEach((x) => x.classList.toggle("kc-active", x === t));
        document.getElementById("kc-pane-market").style.display = name === "market" ? "" : "none";
        document.getElementById("kc-pane-precision").style.display = name === "precision" ? "" : "none";
        document.getElementById("kc-pane-quota").style.display = name === "quota" ? "" : "none";
      });
    });

    document.getElementById("kc-sku-select").addEventListener("change", fillSkuDefaults);
    document.getElementById("kc-keyword").addEventListener("input", (e) => { e.target.dataset.auto = "0"; });

    document.getElementById("kc-poach6-select").addEventListener("change", (e) => {
      const code = e.target.value;
      const presets = (STATE.bootstrap && STATE.bootstrap.poach_6sku_presets) || [];
      const p = presets.find((x) => x.code === code);
      if (!p) return;
      const skuSel = document.getElementById("kc-sku-select");
      if (skuSel && p.pid) skuSel.value = p.pid;
      document.getElementById("kc-std-comm").value = String(p.std_comm);
      document.getElementById("kc-ads-comm").value = String(p.ads_comm);
      document.getElementById("kc-opt-free-sample").checked = false; // Phase 1 strictly zero-sample!
      document.getElementById("kc-msg-vi").value = p.msg_vi || "";
      document.getElementById("kc-precision-handles").value = (p.handles || []).join("\n");
      appendLog(`🔥 已载入 Phase 1 原店撬单预设 [${p.code} ${p.name_zh}]：${p.std_comm}%+${p.ads_comm}% 0寄样 · ${(p.handles || []).length} 人池`, "ok");
    });

    document.getElementById("kc-pool-select").addEventListener("change", (e) => {
      const k = e.target.value;
      if (!k || !STATE.bootstrap || !STATE.bootstrap.precision_pools) return;
      const arr = STATE.bootstrap.precision_pools[k] || [];
      document.getElementById("kc-precision-handles").value = arr.join("\n");
      appendLog(`📋 已载入精准池 [${k}]：${arr.length} 个 @handle`, "ok");
    });

    document.getElementById("kc-btn-pull-cat").addEventListener("click", () => runCatalogPull(true));
    document.getElementById("kc-btn-sync-v4-smp").addEventListener("click", async () => {
      const stEl = document.getElementById("kc-smp-status");
      const shopKey = STATE.shopRole === "C" ? "c_shop" : "b_shop";
      if (stEl) stEl.textContent = `⏳ 正在触发 ${STATE.shopRole}店 独立样品审核台 V4 同步与拉视频...`;
      const r = await callBg("trigger_sample_v4_sync", {
        payload: { shop: shopKey, max_creators: 150, max_videos: 2 },
      });
      if (stEl) {
        stEl.textContent = r && r.ok
          ? `✅ 已启动 ${STATE.shopRole}店 待审同步与带黄车视频深挖！点击「🎁 打开独立审核台」实时查看红黄绿卡。`
          : `⚠️ 提示：${(r && r.error) || "本地 :8788 未响应"}`;
      }
    });
    document.getElementById("kc-btn-scan-smp").addEventListener("click", () => runSampleScanAndScore(false));
    document.getElementById("kc-btn-demo-smp").addEventListener("click", () => runSampleScanAndScore(true));
    document.getElementById("kc-btn-refresh-suite").addEventListener("click", () => loadSuiteOverview());

    document.getElementById("kc-btn-stop").addEventListener("click", () => {
      STATE.stopRequested = true;
      appendLog("⏹️ 收到停止指令，正在安全收尾...", "warn");
    });
    document.getElementById("kc-btn-refresh").addEventListener("click", () => refreshBootstrap());

    document.getElementById("kc-btn-start").addEventListener("click", async () => {
      if (STATE.running) return;
      const sku = getSelectedSku();
      if (!sku) { appendLog("❌ 未加载商品列表，请先点刷新！", "err"); return; }
      const levels = Array.from(document.querySelectorAll("#kc-level-chips input:checked")).map((i) => Number(i.value));
      if (STATE.affSubTab === "market" && levels.length === 0) { appendLog("⚠️ 请至少勾选一个达人等级！", "warn"); return; }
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
        freeSample: document.getElementById("kc-opt-free-sample").checked,
        msgVi: (document.getElementById("kc-msg-vi").value || "").trim(),
      };
      STATE.stopRequested = false;
      setRunningUI(true);
      try {
        if (STATE.affSubTab === "precision") await runPrecisionListMode(sku, opts);
        else await runMarketplaceMode(sku, opts);
      } catch (err) {
        appendLog(`❌ 运行异常: ${String(err)}`, "err");
      } finally {
        setRunningUI(false);
      }
    });
  }

  async function refreshBootstrap() {
    const info = await callMain("get_shop_and_quota", {});
    if (!info || info.wrong_shop) return false;

    STATE.verifiedShopId = info.shop_id;
    STATE.shopRole = info.shop_role || (info.shop_id === C_SHOP_ID ? "C" : "B");
    STATE.shopName = info.shop_name || (STATE.shopRole === "C" ? "Góc Nhà Của Nàng" : "Kim Cát Tâm Điện");
    STATE.adsAllowed = STATE.shopRole === "B";

    const hdrTitle = document.getElementById("kc-hdr-title");
    const hdrSub = document.getElementById("kc-hdr-sub");
    const fabLbl = document.getElementById("kc-fab-lbl");
    if (hdrTitle) hdrTitle.textContent = `⚡ ${STATE.shopRole}店全能运营助手 v2.0`;
    if (hdrSub) {
      hdrSub.textContent =
        STATE.shopRole === "C"
          ? `${STATE.shopName} (${STATE.verifiedShopId}) · 🛡️ L0广告硬隔离 · 0触碰广告户`
          : `${STATE.shopName} (${STATE.verifiedShopId}) · 原生同源API + P1官方API联动`;
    }
    if (fabLbl) fabLbl.textContent = `⚡ ${STATE.shopRole}店运营助手 v2`;

    const boot = await callBg("bootstrap_v2", { shop_id: STATE.verifiedShopId });
    if (boot && boot.ok) {
      STATE.bootstrap = boot;
    } else {
      appendLog(`⚠️ 连接本地 :8788 异常: ${(boot && boot.error) || "未响应"}`, "warn");
      return true;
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

    const poachSel = document.getElementById("kc-poach6-select");
    if (poachSel) {
      poachSel.innerHTML = `<option value="">-- 选择到仓6品原店撬单包 --</option>`;
      for (const p of STATE.bootstrap.poach_6sku_presets || []) {
        const op = document.createElement("option");
        op.value = p.code;
        op.textContent = `${p.code} ${p.name_zh} (原${p.orig_comm}%→${p.std_comm}%+${p.ads_comm}% · ${(p.handles || []).length}人)`;
        poachSel.appendChild(op);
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
        `店铺：${STATE.shopName} (${STATE.verifiedShopId}) [${STATE.shopRole}店]\n` +
        `广告权限：${STATE.adsAllowed ? "B店 P1 官方 API 受控可用" : "🛡️ C店 L0 永久禁止触碰广告户"}\n` +
        `24h 计划上限：${rl.group_cnt_limit_for24 || 200} 批 | 周已用额度：${q.used_num || "--"}\n` +
        `本地去重池：${STATE.bootstrap.known_total_unique || 0} 人 | 6品撬单包：${(STATE.bootstrap.poach_6sku_presets || []).length} 款`;
    }

    updateStatCards();
    appendLog(`✅ ${STATE.shopRole}店 v2.0 认证就绪 | SKU=${(STATE.bootstrap.skus || []).length} | 去重池=${STATE.bootstrap.known_total_unique}`, "ok");
    return true;
  }

  async function init() {
    await sleep(600);
    if (/\/ads-creation|ads\.tiktok\.com|\/gmv-max|\/compass\/gmv/i.test(location.href)) return;
    buildUI();
    // Auto-select smart initial tab based on current TikTok page
    if (location.pathname.startsWith("/product") || location.pathname.startsWith("/promotion")) {
      switchTopModule("cat");
    } else if (location.pathname.includes("sample")) {
      switchTopModule("smp");
    }
    const ok = await refreshBootstrap();
    if (ok === false) {
      document.getElementById("kc-turbo-fab")?.remove();
      document.getElementById("kc-turbo-drawer")?.remove();
    }
  }

  init();
})();
