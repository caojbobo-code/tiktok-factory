App({
  globalData: {
    // 默认指向你的腾讯云上海 24 小时独立 HTTPS 服务（国内毫秒直连，与 ERP 物理隔离）
    apiBase: "https://124.223.179.99:8443",
    apiToken: "886688"
  },
  onLaunch() {
    const savedBase = wx.getStorageSync("lazy_ledger_api_base");
    const savedToken = wx.getStorageSync("lazy_ledger_api_token");
    if (savedBase) this.globalData.apiBase = savedBase;
    if (savedToken) this.globalData.apiToken = savedToken;
  }
});
