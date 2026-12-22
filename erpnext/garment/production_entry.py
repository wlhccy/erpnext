"""Create a production plan in a single request, leaving release to a manager."""
from decimal import Decimal

import frappe

from erpnext.garment.api import manager
from erpnext.garment.business import positive_quantity
from erpnext.garment.workflow import verify_order_plan


@frappe.whitelist(methods=["POST"])
def create_plan(sales_order, title, lines, notes=""):
    manager()
    sales = frappe.get_doc("Sales Order", sales_order, for_update=True)
    sales.check_permission("read")
    if not title.strip() or not lines or len(lines) > 200:
        frappe.throw("请填写标题和 1 至 200 个颜色尺码组合")
    if frappe.db.exists("Garment Order", {"sales_order": sales_order}):
        frappe.throw("销售订单已关联生产单")
    order = frappe.get_doc(dict(
        doctype="Garment Order", sales_order=sales.name, company=sales.company,
        order_title=title.strip(), notes=notes
    )).insert()
    seen, styles = set(), []
    for line in lines:
        key = (line["item_code"], line["colour"].strip(), line["size"].strip())
        if key in seen or not all(key):
            frappe.throw("请检查重复或缺失的款号、颜色和尺码")
        seen.add(key)
        template = line.get("template")
        if template:
            frappe.get_doc("Garment Operation Template", template).check_permission("read")
        profile = frappe.db.get_value("Garment Style Master", {
            "company": sales.company, "item_code": key[0]
        }, "name")
        bom = None
        if profile:
            master = frappe.get_doc("Garment Style Master", profile)
            master.check_permission("read")
            bom = master.bom_no
        operations = []
        for op in line["operations"]:
            rate = Decimal(str(op["piece_rate"]))
            if not rate.is_finite() or rate < 0:
                frappe.throw("工价必须是非负数")
            operations.append(dict(operation_name=op["operation_name"], piece_rate=float(rate)))
        styles.append(frappe.get_doc(dict(
            doctype="Garment Order Style", garment_order=order.name, item_code=key[0],
            colour=key[1], size=key[2], quantity=positive_quantity(line["quantity"]),
            entry_mode=line["entry_mode"], style_master=profile, bom_no=bom,
            operation_template=template or None, operations=operations
        )).insert())
    verify_order_plan(order, styles, exact=True)
    return order.name
