App({
  globalData: {
    // 局域网测试默认连电脑 IP；挂公网 HTTPS 后改为你的域名即可发体验版/正式版
    apiBase: "http://192.168.10.167:8899",
    apiToken: ""
  },
  onLaunch() {
    const savedBase = wx.getStorageSync("lazy_ledger_api_base");
    const savedToken = wx.getStorageSync("lazy_ledger_api_token");
    if (savedBase) this.globalData.apiBase = savedBase;
    if (savedToken) this.globalData.apiToken = savedToken;
  }
});
