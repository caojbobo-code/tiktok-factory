// Clash Verge Rev 全局扩展脚本（适用于任意单独订阅：小牛加速 / RESIP）
// 作用：强制国内大流量站点、游戏进程、Windows更新、FastMoss、Hubstudio 直连本地宽带（0 VPN费用）！
function main(config, profileName) {
  if (!config || !Array.isArray(config.rules)) return config;
  // 若已启用“智能三层省流配置”，直接保留其原生三层精细分流规则不重复注入
  if (Array.isArray(config["proxy-groups"]) && config["proxy-groups"].some(function (g) {
    return g && g.name === "🏠 RESIP住宅保号";
  })) {
    return config;
  }

  var directPrefix = [
    // 国内聊天/游戏/网盘/远控/办公进程强制走本地宽带
    "PROCESS-NAME,steam.exe,DIRECT",
    "PROCESS-NAME,steamwebhelper.exe,DIRECT",
    "PROCESS-NAME,EpicGamesLauncher.exe,DIRECT",
    "PROCESS-NAME,WeChat.exe,DIRECT",
    "PROCESS-NAME,Weixin.exe,DIRECT",
    "PROCESS-NAME,QQ.exe,DIRECT",
    "PROCESS-NAME,baidunetdisk.exe,DIRECT",
    "PROCESS-NAME,aDrive.exe,DIRECT",
    "PROCESS-NAME,Thunder.exe,DIRECT",
    "PROCESS-NAME,ToDesk.exe,DIRECT",
    "PROCESS-NAME,ToDesk_Service.exe,DIRECT",
    "PROCESS-NAME,WPS.exe,DIRECT",
    "PROCESS-NAME,wpsoffice.exe,DIRECT",
    "PROCESS-NAME,Douyin.exe,DIRECT",
    "PROCESS-NAME,JianyingPro.exe,DIRECT",
    // 国内大流量漏网域名强制直连
    "DOMAIN-SUFFIX,fastmoss.com,DIRECT",
    "DOMAIN-SUFFIX,hubstudio.vip,DIRECT",
    "DOMAIN-SUFFIX,hubstudio.com,DIRECT",
    "DOMAIN-SUFFIX,todesk.com,DIRECT",
    "DOMAIN-SUFFIX,steamcontent.com,DIRECT",
    "DOMAIN-SUFFIX,steamstatic.com,DIRECT",
    "DOMAIN-SUFFIX,steampowered.com,DIRECT",
    "DOMAIN-SUFFIX,epicgames.com,DIRECT",
    "DOMAIN-SUFFIX,bilibili.com,DIRECT",
    "DOMAIN-SUFFIX,bilivideo.com,DIRECT",
    "DOMAIN-SUFFIX,hdslb.com,DIRECT",
    "DOMAIN-SUFFIX,douyin.com,DIRECT",
    "DOMAIN-SUFFIX,douyinvod.com,DIRECT",
    "DOMAIN-SUFFIX,iesdouyin.com,DIRECT",
    "DOMAIN-SUFFIX,windowsupdate.com,DIRECT",
    "DOMAIN-SUFFIX,update.microsoft.com,DIRECT",
    "DOMAIN-SUFFIX,download.microsoft.com,DIRECT",
    "DOMAIN-SUFFIX,officecdn.microsoft.com,DIRECT",
    "DOMAIN-SUFFIX,msedge.net,DIRECT",
    "DOMAIN-SUFFIX,cn.bing.com,DIRECT",
    "DOMAIN-SUFFIX,bing.com,DIRECT",
    "DOMAIN-SUFFIX,nvidia.com,DIRECT",
    "GEOSITE,private,DIRECT",
    "GEOSITE,apple-cn,DIRECT",
    "GEOSITE,microsoft@cn,DIRECT",
    "GEOSITE,steam@cn,DIRECT",
    "GEOSITE,category-games@cn,DIRECT",
    "GEOSITE,cn,DIRECT"
  ];

  // 插到 MATCH / GEOIP,CN 之前，但保留原订阅最前面的 REJECT 广告拦截与内网规则
  var insertAt = config.rules.findIndex(function (r) {
    return /^(DOMAIN|GEOSITE,cn|GEOIP,CN|MATCH)/i.test(String(r));
  });
  if (insertAt < 0) insertAt = 0;

  var existing = {};
  config.rules.forEach(function (r) { existing[r] = true; });
  var add = directPrefix.filter(function (r) { return !existing[r]; });
  config.rules = config.rules.slice(0, insertAt).concat(add, config.rules.slice(insertAt));
  return config;
}
