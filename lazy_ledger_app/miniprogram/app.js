App({
  globalData: {
    // 默认指向你的新加坡 24 小时 HTTPS 二级域名（不干扰主站 ERP）
    apiBase: "https://jz.vnoms88.cfd",
    apiToken: ""
  },
  onLaunch() {
    const savedBase = wx.getStorageSync("lazy_ledger_api_base");
    const savedToken = wx.getStorageSync("lazy_ledger_api_token");
    if (savedBase) this.globalData.apiBase = savedBase;
    if (savedToken) this.globalData.apiToken = savedToken;
  }
});
