import frappe
from frappe.utils import nowdate

from erpnext.garment.api import manager, validate_operations
from erpnext.garment.business import quantities_by_item, verify_plan, operation_progress


def lock_order(name):
    frappe.db.sql("select name from `tabGarment Order` where name=%s for update", name)
    return frappe.get_doc("Garment Order", name)


def lock_style(name):
    order_name = frappe.db.get_value("Garment Order Style", name, "garment_order")
    if not order_name:
        frappe.throw("款式不存在")
    order = lock_order(order_name)
    frappe.db.sql("select name from `tabGarment Order Style` where name=%s for update", name)
    return order, frappe.get_doc("Garment Order Style", name)


def sales_order_for(order):
    sales = frappe.get_doc("Sales Order", order.sales_order)
    if sales.company != order.company or sales.docstatus != 1 or sales.status in ("Closed", "Cancelled"):
        frappe.throw("请选择本公司有效、已提交的销售订单")
    return sales


def styles_for(order):
    return [frappe.get_doc("Garment Order Style", name) for name in frappe.get_all(
        "Garment Order Style", filters={"garment_order": order.name}, pluck="name")]


def verify_order_plan(order, styles, exact=False):
    try:
        verify_plan(quantities_by_item(sales_order_for(order).items), quantities_by_item(styles), exact)
    except ValueError as exc:
        frappe.throw(str(exc))


@frappe.whitelist(methods=["POST"])
def import_sales_order(order_name, template_name, entry_mode="订单扫码"):
    manager()
    order = lock_order(order_name)
    order.check_permission("write")
    if order.status != "待投产":
        frappe.throw("仅待投产订单可导入款式")
    sales = sales_order_for(order)
    sales.check_permission("read")
    if entry_mode not in ("订单扫码", "工票扫码"):
        frappe.throw("无效上数方式")
    template = frappe.get_doc("Garment Operation Template", template_name)
    template.check_permission("read")
    validate_operations(template.operations)
    styles = styles_for(order)
    try:
        remaining = quantities_by_item(sales.items)
        for item, qty in quantities_by_item(styles).items():
            remaining[item] -= qty
    except (ValueError, KeyError) as exc:
        frappe.throw(str(exc))
    created = []
    for item, qty in remaining.items():
        if qty <= 0:
            continue
        profile_name = frappe.db.get_value("Garment Style Master", {"item_code":item,"company":order.company}, "name")
        profile = frappe.get_doc("Garment Style Master", profile_name) if profile_name else None
        if profile and profile.sample_status != "可生产":
            frappe.throw(f"款式 {item} 尚未确认可生产")
        selected_template = frappe.get_doc("Garment Operation Template", profile.operation_template) if profile and profile.operation_template else template
        validate_operations(selected_template.operations)
        record = frappe.get_doc({"doctype": "Garment Order Style", "garment_order": order.name,
            "item_code": item, "quantity": qty, "entry_mode": entry_mode,
            "style_master": profile_name, "bom_no": profile.bom_no if profile else None,
            "colour": profile.colour if profile else None,
            "operation_template": selected_template.name, "operations": [
                {"operation_name": row.operation_name, "piece_rate": row.piece_rate} for row in selected_template.operations
            ]}).insert()
        created.append(record.name)
    return created


def style_progress(style):
    completed = dict(frappe.db.sql("""select operation_row, sum(quantity)
        from `tabGarment Piece Entry` where order_style=%s group by operation_row""", style.name))
    result = operation_progress(style.quantity, style.operations, completed)
    result.update({"name": style.name, "item": style.item_code, "mode": style.entry_mode or "订单扫码",
                   "quantity": style.quantity, "colour": style.colour, "size": style.size})
    return result


@frappe.whitelist()
def order_progress(order_name):
    manager()
    order = frappe.get_doc("Garment Order", order_name)
    order.check_permission("read")
    rows = [style_progress(style) for style in styles_for(order)]
    total = sum(row["total"] for row in rows)
    done = sum(row["done"] for row in rows)
    return {"status": order.status, "styles": rows, "percent": round(done*100/total,2) if total else 0,
            "complete": bool(rows) and all(row["complete"] for row in rows),
            "expected_cost": sum(row["expected_cost"] for row in rows),
            "earned": sum(row["earned"] for row in rows)}


@frappe.whitelist(methods=["POST"])
def release_order(order_name):
    manager()
    order = lock_order(order_name)
    order.check_permission("write")
    if order.status != "待投产":
        frappe.throw("订单状态不允许投产")
    styles = styles_for(order)
    if not styles:
        frappe.throw("请先建立订单款式")
    verify_order_plan(order, styles, exact=True)
    for style in styles:
        from erpnext.garment.supply_chain import validate_bom
        validate_operations(style.operations)
        if style.bom_no:
            validate_bom(style.bom_no, style.item_code, order.company)
    order.db_set("status", "进行中")
    return order_progress(order_name)


@frappe.whitelist(methods=["POST"])
def complete_order(order_name):
    manager()
    order = lock_order(order_name)
    order.check_permission("write")
    if order.status != "进行中":
        frappe.throw("订单状态不允许结单")
    verify_order_plan(order, styles_for(order), exact=True)
    for style in styles_for(order):
        if style.work_order:
            work = frappe.get_doc("Work Order",style.work_order)
            if work.docstatus != 1 or work.produced_qty < style.quantity:
                frappe.throw(f"款式 {style.item_code} 的 ERPNext 生产工单尚未完成成品入库")
    if not order_progress(order_name)["complete"]:
        frappe.throw("全部款式所有工序完成后才能结单")
    order.db_set({"status": "已完成", "completed_on": frappe.utils.now_datetime()})
    return order_progress(order_name)


@frappe.whitelist(methods=["POST"])
def prepare_delivery(order_name):
    from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note
    manager()
    order = lock_order(order_name)
    order.check_permission("write")
    if order.status != "已完成":
        frappe.throw("请先完成订单生产")
    sales = sales_order_for(order)
    sales.check_permission("read")
    if not frappe.has_permission("Delivery Note", "create"):
        frappe.throw("无出库单创建权限", frappe.PermissionError)
    # Standard ERPNext mapping prepares the outstanding order quantities.
    return make_delivery_note(sales.name).as_dict()
