const {baseUrl} = require("./config");
App({
  session: "",
  csrfToken: "",
  request(method, data = {}, httpMethod = "GET") {
    return new Promise((resolve, reject) => {
      if (!baseUrl.startsWith("https://")) return reject(new Error("请先配置 ERPNext HTTPS 地址"));
      wx.request({
        url: baseUrl + "/api/method/" + method,
        method: httpMethod,
        data,
        header: {"content-type":"application/json", Cookie:this.session, "X-Frappe-CSRF-Token":this.csrfToken},
        success: res => {
          if (res.statusCode >= 400) return reject(new Error(res.data.message || "操作失败，请检查账号或订单状态"));
          if (method === "login") {
            const cookies = res.cookies || [];
            const sid = cookies.find(cookie => /^sid=/i.test(cookie)) || (res.header["Set-Cookie"] || res.header["set-cookie"] || "").match(/(?:^|,\s*)(sid=[^;]+)/)?.[1];
            if (!sid) return reject(new Error("登录成功但未获取会话，请检查服务器配置"));
            this.session = sid.split(";")[0];
          }
          resolve(res.data.message);
        },
        fail: () => reject(new Error("无法连接 ERPNext 服务器"))
      });
    });
  }
});
