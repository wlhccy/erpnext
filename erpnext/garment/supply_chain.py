"""Garment-specific material planning connected to native ERPNext purchasing."""
from collections import defaultdict
from decimal import Decimal

import frappe
from frappe.utils import nowdate
from erpnext.garment.api import manager
from erpnext.garment.workflow import lock_order, styles_for, verify_order_plan
from erpnext.manufacturing.doctype.bom.bom import get_bom_items_as_dict


def validate_bom(name, item, company):
    bom = frappe.get_doc("BOM", name)
    bom.check_permission("read")
    if bom.docstatus != 1 or not bom.is_active or bom.item != item or bom.company != company:
        frappe.throw("BOM 必须已提交、有效并与款式及公司一致")
    return bom


def active_material_request(order):
    return bool(order.material_request and frappe.db.get_value("Material Request", order.material_request, "docstatus") in (0, 1))


def validate_warehouse(warehouse, company):
    doc = frappe.get_doc("Warehouse", warehouse)
    doc.check_permission("read")
    if doc.company != company or doc.is_group or doc.disabled:
        frappe.throw("请选择本公司启用的明细仓库")


def material_rows(styles, company, warehouse):
    totals = defaultdict(lambda: Decimal("0"))
    names = {}
    for style in styles:
        if not style.bom_no:
            frappe.throw(f"款式 {style.item_code} 尚未维护 BOM")
        validate_bom(style.bom_no, style.item_code, company)
        for item, row in get_bom_items_as_dict(style.bom_no, company, qty=style.quantity, ignore_permissions=False).items():
            totals[item] += Decimal(str(row.qty))
            names[item] = {"item_name":row.item_name,"uom":row.stock_uom}
    rows = []
    for item, required in sorted(totals.items()):
        actual, projected = frappe.db.get_value("Bin",{"item_code":item,"warehouse":warehouse},["actual_qty","projected_qty"]) or (0,0)
        actual, projected = Decimal(str(actual or 0)), Decimal(str(projected or 0))
        shortage = max(Decimal("0"),required-max(Decimal("0"),actual))
        rows.append({"item_code":item,**names[item],"required":required,"actual":actual,"projected":projected,"shortage":shortage})
    return rows


@frappe.whitelist()
def material_plan(order_name, warehouse):
    manager()
    order = frappe.get_doc("Garment Order", order_name)
    order.check_permission("read")
    validate_warehouse(warehouse, order.company)
    styles = styles_for(order)
    if not styles:
        frappe.throw("请先建立订单款式")
    verify_order_plan(order, styles, exact=True)
    return {"rows":material_rows(styles,order.company,warehouse),"material_request":order.material_request}


@frappe.whitelist(methods=["POST"])
def create_material_request(order_name, warehouse):
    manager()
    order = lock_order(order_name)
    order.check_permission("write")
    if order.status == "已完成":
        frappe.throw("已完成订单不能重新备料")
    if active_material_request(order):
        request = frappe.get_doc("Material Request",order.material_request)
        request.check_permission("read")
        if warehouse != order.material_warehouse:
            frappe.throw("该订单已存在其他仓库的采购申请")
        return request.name
    rows = material_plan(order_name,warehouse)["rows"]
    needed = [row for row in rows if row["shortage"] > 0]
    if not needed:
        frappe.throw("当前仓库现有库存足够，无需采购")
    doc = frappe.get_doc({"doctype":"Material Request","company":order.company,
        "material_request_type":"Purchase","transaction_date":nowdate(),"schedule_date":nowdate(),
        "items":[{"item_code":row["item_code"],"qty":row["shortage"],"uom":row["uom"],
                  "warehouse":warehouse,"schedule_date":nowdate(),"sales_order":order.sales_order} for row in needed]})
    doc.insert()
    order.db_set({"material_request":doc.name,"material_warehouse":warehouse})
    return doc.name

@frappe.whitelist(methods=["POST"])
def create_work_order(style_name, source_warehouse, wip_warehouse, fg_warehouse):
    from erpnext.garment.workflow import lock_style, sales_order_for
    manager()
    order, style = lock_style(style_name)
    style.check_permission("write")
    if order.status != "进行中":
        frappe.throw("仅已投产款式可以生成生产工单")
    if style.work_order and frappe.db.get_value("Work Order",style.work_order,"docstatus") in (0,1):
        existing = frappe.get_doc("Work Order",style.work_order)
        existing.check_permission("read")
        return existing.name
    if not style.bom_no:
        frappe.throw("请先维护该款式的 BOM")
    validate_bom(style.bom_no,style.item_code,order.company)
    for warehouse in (source_warehouse,wip_warehouse,fg_warehouse):
        validate_warehouse(warehouse,order.company)
    sales = sales_order_for(order)
    sales.check_permission("read")
    matching = [row for row in sales.items if row.item_code == style.item_code]
    if len(matching) != 1:
        frappe.throw("销售订单同款有多行时，请先在 ERPNext 分别安排生产工单")
    work = frappe.get_doc({"doctype":"Work Order","production_item":style.item_code,
        "bom_no":style.bom_no,"qty":style.quantity,"company":order.company,
        "sales_order":sales.name,"sales_order_item":matching[0].name,
        "source_warehouse":source_warehouse,"wip_warehouse":wip_warehouse,
        "fg_warehouse":fg_warehouse})
    work.insert()
    style.db_set("work_order",work.name)
    return work.name
