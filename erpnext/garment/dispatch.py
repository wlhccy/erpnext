"""Shop floor assignment and priority controls. Never change quantities or rates here."""
import frappe

from erpnext.garment.api import manager
from erpnext.garment.workflow import lock_order, lock_style


@frappe.whitelist(methods=["POST"])
def apply(targets, field, value):
    manager()
    if not isinstance(targets, list) or not 1 <= len(targets) <= 500:
        frappe.throw("请选择 1 至 500 条记录")
    if field not in ("sewing_group", "is_urgent", "order_tag", "notes"):
        frappe.throw("不支持的操作")
    if field == "is_urgent":
        if value not in (0, 1):
            frappe.throw("加急状态无效")
    elif not isinstance(value, str) or len(value) > (2000 if field == "notes" else 100):
        frappe.throw("请检查录入长度")
    for key in sorted(set(targets)):
        kind, _, name = key.partition(":")
        if field in ("order_tag", "notes"):
            if kind != "order":
                frappe.throw("仅支持生产单")
            order = doc = lock_order(name)
        elif kind == "style":
            order, doc = lock_style(name)
        elif kind == "bundle":
            style = frappe.db.get_value("Garment Bundle", name, "order_style")
            order, parent = lock_style(style)
            parent.check_permission("write")
            doc = frappe.get_doc("Garment Bundle", name, for_update=True)
            if doc.order_style != parent.name:
                frappe.throw("工票已变更，请刷新")
        else:
            frappe.throw("无效的分发对象")
        order.check_permission("write")
        doc.check_permission("write")
        if field in ("sewing_group", "is_urgent") and order.status != "进行中":
            frappe.throw("只可分发或加急进行中的生产单")
        doc.db_set(field, value)
    return len(set(targets))


@frappe.whitelist()
def steps():
    manager()
    result = {}
    names = frappe.get_list("Garment Order Style", pluck="name", limit_page_length=0)
    if names:
        for row in frappe.get_all("Garment Operation Rate", filters={
            "parenttype": "Garment Order Style", "parent": ["in", names]
        }, fields=["parent", "operation_name"], order_by="idx asc"):
            result.setdefault(row.parent, []).append(row.operation_name)
    return result
