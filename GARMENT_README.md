# 服装 ERP 二次开发

基于 ERPNext version-15 的 Garment 模块。此分支已建立订单投产、完工和发货业务闭环，需要在测试站点完成迁移、角色和端到端联调后才能投入生产。

## 安装与部署

需要同版本 Frappe v15、ERPNext v15（Employee 员工档案）；如需正式工资单及工资过账，另部署 Frappe HRMS v15。使用已有测试 Bench，备份站点，再将 ERPNext 切换到本仓库的 `codex/garment-industry` 分支，执行 `bench setup requirements`、`bench --site <test-site> migrate`、`bench build --app erpnext`、重启 Bench。二维码生成依赖 Python qrcode 和 Pillow；如果环境缺少，安装到 Bench 虚拟环境。

## 工作流程

在 ERPNext Desk 左侧进入 Garment 工作区。

1. 在 ERPNext 建立公司、客户、Item 款式和 Sales Order。生产管理员建立 Garment Order，关联销售订单；拖入款式图片。
2. 在服装订单中点击导入销售订单款式并选择默认工序模板、上数方式；也可拆分色码、调整各款式独立工序单价。各款式数量合计必须与关联销售订单一致，确认投产后锁定报价和数量。
3. 订单表单展示/打印订单二维码；工票扫码款式可按床、颜色和尺码打菲，生成分扎工票，尾扎自动计算。每款可选择订单扫码或工票扫码，防止两种方式混合重复计件。
4. HRMS Employee 绑定各自的 ERPNext 用户账号，员工在微信小程序中登录后扫码选款、选工序、登记实际数量。服务端依据当前登录身份验证员工、公司、款式、工序、数量以及重复提交。
5. 管理员实时查询款式工序完成数量、剩余数量、计划成本和已登记工资，全部工序完成后结单，并通过 ERPNext 标准映射创建待审核发货单。
6. 管理员从订单表单查看公司月度计件工资；员工端可查看自己的月工资明细。工资发放及 HRMS Payroll 的自动过账仍需联调。

## 小程序

导入 `garment_wechat` 到微信开发者工具，设置自己的小程序 AppID 和 `config.js` 中 HTTPS ERPNext 地址，并在小程序后台配置合法 request 域名。每位员工使用自己的 ERPNext 用户登录，代码不保存密码。生产部署还需验证真机网络、登录会话和扫码打印设备，并配置最小权限。仓库没有真实业务数据、服务器地址或凭据。

## 验收项
- 同订单两个款式不同工序及单价；模板导入后可独立调整。
- 每个工序累计不能超过计划数量，工票同工序不可重复登记；重复请求不会重复计薪。
- 按数量×工序单价汇总员工月工资；员工只能看到本人计件工资。
- 图片拖拽上传、二维码打印、打菲尾扎、微信真机和 ERPNext/HRMS 集成须在测试站点验证。

GPL-3.0，与 ERPNext 上游许可证保持一致。

## 数据库级业务验收

在 ERPNext 测试站点执行 `bench --site <test-site> run-tests --doctype 'Garment Order'`。该用例创建真实销售订单、模板与款式，执行投产、两种扫码、分扎、重复/超数校验、工资汇总、结单和发货单映射。请使用测试数据库，勿在生产站运行测试。

## 服装供应链工作区

Garment 工作区按商品与样衣、销售与生产、采购与外发、成品库存与结算分组。款式档案管理打样、样衣确认、图片、工艺、BOM 和工序模板；确认可生产后销售订单导入自动继承对应模板/BOM。物料需求按实际仓库库存计算采购缺口并生成待审核 Material Request。已投产款式可选择创建标准 ERPNext Work Order，提交工单、领料、制造入库按 ERPNext 原生流程操作；关联的工单必须完成成品入库后才能结单。仓库、委外、采购收货和财务提供标准 ERPNext 单据入口，供应商小程序协同尚待开发。

数据库级物料计划验收：`bench --site <test-site> run-tests --app erpnext --module erpnext.garment.doctype.garment_style_master.test_garment_style_master --skip-test-records --skip-before-tests`（须先初始化 ERPNext 测试记录）。
