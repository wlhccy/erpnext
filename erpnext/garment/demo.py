"""Local demonstration records. Execute only on a dedicated test site."""
import frappe
from frappe.utils import nowdate, add_days

from erpnext.garment.workflow import import_sales_order, release_order


def seed(company="服装测试工厂"):
    frappe.set_user("Administrator")
    if not frappe.db.exists("Company", company):
        frappe.throw("请先完成本地测试公司初始化")
    existing = frappe.db.get_value("Sales Order", {"company":company, "po_no":"GARMENT-LOCAL-DEMO-001"}, "name")
    if existing:
        return {"sales_order":existing, "garment_order":frappe.db.get_value("Garment Order",{"sales_order":existing},"name")}
    customer_group = frappe.db.get_value("Customer Group", {"is_group":0}, "name")
    territory = frappe.db.get_value("Territory", {"is_group":0}, "name")
    customer = frappe.get_doc({"doctype":"Customer","customer_name":"演示客户","customer_type":"Company",
        "customer_group":customer_group,"territory":territory}).insert()
    item_group = frappe.db.get_value("Item Group", {"is_group":0}, "name")
    warehouse = frappe.db.get_value("Warehouse", {"company":company,"is_group":0}, "name")
    if not warehouse:
        frappe.throw("测试公司没有可用仓库")
    items = []
    for code, label, quantity, rate in [("DEMO-GARMENT-A","演示T恤",25,30),("DEMO-GARMENT-B","演示衬衫",8,50)]:
        if not frappe.db.exists("Item",code):
            frappe.get_doc({"doctype":"Item","item_code":code,"item_name":label,"item_group":item_group,
                            "stock_uom":"Nos","is_stock_item":1}).insert()
        items.append({"item_code":code,"qty":quantity,"rate":rate,"warehouse":warehouse})
    sales = frappe.get_doc({"doctype":"Sales Order","customer":customer.name,"company":company,
        "transaction_date":nowdate(),"delivery_date":add_days(nowdate(),7),"currency":"CNY",
        "po_no":"GARMENT-LOCAL-DEMO-001","items":items}).insert()
    sales.submit()
    template = frappe.get_doc({"doctype":"Garment Operation Template","template_name":"T恤常用工序",
        "operations":[{"operation_name":"锁边","piece_rate":0.30},{"operation_name":"折边","piece_rate":0.45}]}).insert()
    order = frappe.get_doc({"doctype":"Garment Order","order_title":"双款式演示订单",
        "sales_order":sales.name,"company":company}).insert()
    import_sales_order(order.name,template.name)
    style = frappe.get_doc("Garment Order Style",frappe.db.get_value("Garment Order Style",
        {"garment_order":order.name,"item_code":"DEMO-GARMENT-B"},"name"))
    style.entry_mode = "工票扫码"
    style.set("operations",[{"operation_name":"钉扣","piece_rate":1.20}])
    style.save()
    release_order(order.name)
    frappe.db.commit()
    return {"sales_order":sales.name,"garment_order":order.name}


def seed_supply_chain(company="服装测试工厂"):
    """Create separate style/BOM and purchasing demo without changing prior orders."""
    frappe.set_user("Administrator")
    if not frappe.db.exists("Company",company):
        frappe.throw("请先初始化本地演示公司")
    existing = frappe.db.get_value("Sales Order",{"company":company,"po_no":"GARMENT-SUPPLY-DEMO-001"},"name")
    if existing:
        return {"sales_order":existing,"garment_order":frappe.db.get_value("Garment Order",{"sales_order":existing},"name")}
    previous = frappe.db.get_value("Sales Order",{"company":company,"po_no":"GARMENT-LOCAL-DEMO-001"},"name")
    if not previous:
        seed(company)
        previous = frappe.db.get_value("Sales Order",{"company":company,"po_no":"GARMENT-LOCAL-DEMO-001"},"name")
    source = frappe.get_doc("Sales Order",previous)
    item_group = frappe.db.get_value("Item","DEMO-GARMENT-A","item_group")
    meter = "Meter" if frappe.db.exists("UOM","Meter") else "Nos"
    for code,label,uom,rate in [("DEMO-FABRIC","演示面料",meter,10),("DEMO-BUTTON","演示纽扣","Nos",0.2)]:
        if not frappe.db.exists("Item",code):
            frappe.get_doc({"doctype":"Item","item_code":code,"item_name":label,"item_group":item_group,
                "stock_uom":uom,"is_stock_item":1,"valuation_rate":rate}).insert()
    template = frappe.get_doc("Garment Operation Template","T恤常用工序")
    other_template = frappe.get_doc({"doctype":"Garment Operation Template","template_name":"衬衫常用工序",
        "operations":[{"operation_name":"折边","piece_rate":0.6},{"operation_name":"钉扣","piece_rate":1.2}]}).insert()
    descriptions = [
        ("DEMO-GARMENT-A","演示T恤",18,30,template,[("DEMO-FABRIC",1.5,10)]),
        ("DEMO-GARMENT-B","演示衬衫",12,50,other_template,[("DEMO-FABRIC",2,10),("DEMO-BUTTON",6,0.2)])
    ]
    lines = []
    for item,label,qty,rate,operations,materials in descriptions:
        if not frappe.db.exists("Garment Style Master",item):
            bom = frappe.get_doc({"doctype":"BOM","item":item,"company":company,"currency":"CNY","quantity":1,
                "is_active":1,"is_default":1,"rm_cost_as_per":"Valuation Rate","items":[
                    {"item_code":raw,"qty":amount,"rate":cost,"uom":frappe.db.get_value("Item",raw,"stock_uom")}
                    for raw,amount,cost in materials]}).insert()
            bom.submit()
            frappe.get_doc({"doctype":"Garment Style Master","item_code":item,"style_name":label,"company":company,
                "sample_status":"可生产","season":"春夏","colour":"白色","size_range":"S / M / L / XL",
                "bom_no":bom.name,"operation_template":operations.name}).insert()
        lines.append({"item_code":item,"qty":qty,"rate":rate,"warehouse":source.items[0].warehouse})
    sales=frappe.get_doc({"doctype":"Sales Order","customer":source.customer,"company":company,"transaction_date":nowdate(),
        "delivery_date":add_days(nowdate(),14),"currency":"CNY","po_no":"GARMENT-SUPPLY-DEMO-001","items":lines}).insert()
    sales.submit()
    order=frappe.get_doc({"doctype":"Garment Order","order_title":"样衣与面辅料采购演示订单",
        "sales_order":sales.name,"company":company}).insert()
    import_sales_order(order.name,template.name)
    frappe.db.commit()
    return {"sales_order":sales.name,"garment_order":order.name}
