const app = getApp();

function fmtNum(v) {
  const n = Number(v || 0);
  return n.toLocaleString ? n.toLocaleString("zh-CN", { maximumFractionDigits: 2 }) : String(n);
}

Page({
  data: {
    apiBase: "",
    apiToken: "",
    showSettings: false,
    uploading: false,
    lastReport: "",
    customers: [{ name: "邦哥" }, { name: "q" }],
    uploadCustomer: "邦哥",
    activeFilter: "全部",
    items: [],
    summary: { item_count: 0, grand_total_fmt: "0" },
    settings: {}
  },

  onLoad() {
    this.setData({
      apiBase: app.globalData.apiBase,
      apiToken: app.globalData.apiToken
    });
    this.fetchLedger();
  },

  onPullDownRefresh() {
    this.fetchLedger().finally(() => wx.stopPullDownRefresh());
  },

  toggleSettings() {
    this.setData({ showSettings: !this.data.showSettings });
  },

  onBaseInput(e) {
    this.setData({ apiBase: e.detail.value.trim() });
  },

  onTokenInput(e) {
    this.setData({ apiToken: e.detail.value.trim() });
  },

  pickUploadCustomer(e) {
    this.setData({ uploadCustomer: e.currentTarget.dataset.name });
  },

  switchFilter(e) {
    this.setData({ activeFilter: e.currentTarget.dataset.name }, () => this.fetchLedger());
  },

  saveApiConfig() {
    const base = this.data.apiBase.replace(/\/+$/, "");
    app.globalData.apiBase = base;
    app.globalData.apiToken = this.data.apiToken;
    wx.setStorageSync("lazy_ledger_api_base", base);
    wx.setStorageSync("lazy_ledger_api_token", this.data.apiToken);
    this.setData({ apiBase: base, showSettings: false });
    wx.showToast({ title: "已保存配置", icon: "success" });
    this.fetchLedger();
  },

  fetchLedger() {
    const { apiBase, apiToken, activeFilter } = this.data;
    const q = activeFilter && activeFilter !== "全部" ? `?customer=${encodeURIComponent(activeFilter)}` : "";
    return new Promise((resolve) => {
      wx.request({
        url: `${apiBase}/api/ledger${q}`,
        method: "GET",
        header: apiToken ? { "X-API-Token": apiToken } : {},
        success: (res) => {
          if (res.data && res.data.ok) {
            const items = (res.data.items || []).map((x) => ({
              ...x,
              line_total_fmt: fmtNum(x.line_total)
            }));
            const summary = {
              ...(res.data.summary || {}),
              grand_total_fmt: fmtNum((res.data.summary || {}).grand_total)
            };
            const latestBatch = (res.data.batches || [])[0];
            this.setData({
              customers: res.data.customers && res.data.customers.length ? res.data.customers : this.data.customers,
              items,
              summary,
              settings: res.data.settings || {},
              lastReport: this.data.lastReport || (latestBatch ? latestBatch.report_text : "")
            });
          } else {
            wx.showToast({ title: (res.data && res.data.error) || "获取失败，请检查口令", icon: "none" });
          }
          resolve();
        },
        fail: () => {
          wx.showToast({ title: "无法连接服务器，请检查地址", icon: "none" });
          resolve();
        }
      });
    });
  },

  chooseAndUpload() {
    wx.chooseMedia({
      count: 6,
      mediaType: ["image"],
      sourceType: ["album", "camera"],
      success: (res) => {
        const files = (res.tempFiles || []).map((f) => f.tempFilePath);
        if (files.length) this.uploadBatch(files);
      }
    });
  },

  async uploadBatch(filePaths) {
    const { apiBase, apiToken, uploadCustomer } = this.data;
    const headers = apiToken ? { "X-API-Token": apiToken } : {};
    const batchKey = "mp_" + Date.now() + "_" + Math.floor(Math.random() * 10000);
    this.setData({ uploading: true });
    wx.showLoading({ title: `识图记入【${uploadCustomer}】...`, mask: true });

    try {
      for (let i = 0; i < filePaths.length; i++) {
        await new Promise((resolve, reject) => {
          wx.uploadFile({
            url: `${apiBase}/api/stage/upload`,
            filePath: filePaths[i],
            name: "file",
            formData: { batch_key: batchKey },
            header: headers,
            success: (r) => {
              const d = JSON.parse(r.data || "{}");
              if (d.ok) resolve(d);
              else reject(new Error(d.error || "上传图片失败"));
            },
            fail: reject
          });
        });
      }

      const result = await new Promise((resolve, reject) => {
        wx.request({
          url: `${apiBase}/api/stage/commit`,
          method: "POST",
          header: { "Content-Type": "application/json", ...headers },
          data: { batch_key: batchKey, source: "miniprogram", customer: uploadCustomer },
          success: (r) => {
            if (r.data && r.data.ok) resolve(r.data);
            else reject(new Error((r.data && r.data.error) || "AI识别失败"));
          },
          fail: reject
        });
      });

      this.setData({ lastReport: result.report_text || "" });
      await this.fetchLedger();
      wx.showToast({ title: `已记入${uploadCustomer}！`, icon: "success" });
    } catch (err) {
      wx.showModal({
        title: "记账失败",
        content: String(err.message || err.errMsg || err),
        showCancel: false
      });
    } finally {
      wx.hideLoading();
      this.setData({ uploading: false });
    }
  },

  copyReport() {
    wx.setClipboardData({
      data: this.data.lastReport,
      success: () => wx.showToast({ title: "已复制汇报", icon: "success" })
    });
  }
});
