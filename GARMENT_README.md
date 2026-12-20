# 服装 ERP 二次开发

基于 ERPNext version-15 的 Garment 模块。此分支是第一阶段实现，需要在测试站点完成迁移、角色和端到端联调后才能投入生产。

## 安装与部署

需要同版本 Frappe v15、ERPNext v15 和 Frappe HRMS v15（Employee 员工档案）。使用已有测试 Bench，备份站点，再将 ERPNext 切换到本仓库的 `codex/garment-industry` 分支，执行 `bench setup requirements`、`bench --site <test-site> migrate`、`bench build --app erpnext`、重启 Bench。二维码生成依赖 Python qrcode 和 Pillow；如果环境缺少，安装到 Bench 虚拟环境。

## 工作流程

1. 在 ERPNext 建立公司、客户、Item 款式和 Sales Order。生产管理员建立 Garment Order，关联销售订单；拖入款式图片。
2. 为订单建立 Garment Order Style，分别设置款式、色码、数量、工序及计件单价。通过工序模板复用工序列表，也可以从当前工序保存模板。
3. 订单表单展示/打印订单二维码；款式表单可按床、颜色和尺码打菲，生成分扎工票。工票也可打印二维码。
4. HRMS Employee 绑定各自的 ERPNext 用户账号，员工在微信小程序中登录后扫码选款、选工序、登记实际数量。服务端依据当前登录身份验证员工、公司、款式、工序、数量以及重复提交。
5. 管理员从订单表单查看公司月度计件工资；员工端可查看自己的月工资明细。工资发放及 HRMS Payroll 的自动过账仍需联调。

## 小程序

导入 `garment_wechat` 到微信开发者工具，设置自己的小程序 AppID 和 `config.js` 中 HTTPS ERPNext 地址，并在小程序后台配置合法 request 域名。每位员工使用自己的 ERPNext 用户登录，代码不保存密码。生产部署还需验证真机网络、登录会话和扫码打印设备，并配置最小权限。仓库没有真实业务数据、服务器地址或凭据。

## 验收项
- 同订单两个款式不同工序及单价；模板导入后可独立调整。
- 每个工序累计不能超过计划数量，工票同工序不可重复登记；重复请求不会重复计薪。
- 按数量×工序单价汇总员工月工资；员工只能看到本人计件工资。
- 图片拖拽上传、二维码打印、打菲尾扎、微信真机和 ERPNext/HRMS 集成须在测试站点验证。

GPL-3.0，与 ERPNext 上游许可证保持一致。
