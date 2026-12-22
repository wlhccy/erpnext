"""Permission-checked editing for the garment console's record panels."""
from decimal import Decimal

import frappe
from frappe.utils import cstr

EDITABLE = {
    "Garment Order": "order_title notes",
    "Garment Order Style": "colour size quantity entry_mode operation_template operations",
    "Garment Operation Template": "operations",
    "Garment Style Master": "style_name colour size_range season category sample_status fabric bom_no operation_template sample_notes",
    "Garment Sample Loan": "quantity due_date returned_on",
    "Garment Location": "zone shelf tier slot",
    "Supplier": "supplier_name supplier_group",
    "Customer": "customer_name customer_group territory",
    "Item": "item_name item_group description",
    "Employee": "department designation",
    "Quotation": "valid_till",
    "Quality Inspection": "remarks",
    "Warehouse": "warehouse_name",
}


def allowed(doc):
    if doc.docstatus != 0 or not doc.has_permission("write"):
        return []
    if doc.doctype == "Garment Order Style":
        from erpnext.garment.supply_chain import active_material_request
        order = frappe.get_doc("Garment Order", doc.garment_order)
        order.check_permission("read")
        if order.status != "待投产" or active_material_request(order):
            return []
    levels = doc.meta.get_permlevel_access(permission_type="write", user=frappe.session.user)
    return [key for key in EDITABLE.get(doc.doctype, "").split()
            if (field := doc.meta.get_field(key)) and field.permlevel in levels and not field.read_only]


@frappe.whitelist()
def editable(doctype, name):
    if doctype not in EDITABLE:
        return []
    doc = frappe.get_doc(doctype, name)
    doc.check_permission("read")
    return allowed(doc)


@frappe.whitelist(methods=["POST"])
def update(doctype, name, modified, changes):
    if doctype not in EDITABLE or not isinstance(changes, dict) or not changes:
        frappe.throw("无可保存的修改")
    doc = frappe.get_doc(doctype, name, for_update=True)
    doc.check_permission("write")
    doc.check_permission("read")
    if cstr(doc.modified) != modified:
        frappe.throw("单据已更新，请重新打开后再编辑")
    if not set(changes).issubset(allowed(doc)):
        frappe.throw("单据已锁定或无权修改这些字段", frappe.PermissionError)
    for key, value in changes.items():
        if key == "operations":
            if not isinstance(value, list) or not 1 <= len(value) <= 200:
                frappe.throw("请设置 1 至 200 道工序")
            rows = []
            for row in value:
                rate = Decimal(str(row["piece_rate"]))
                if not rate.is_finite() or rate < 0:
                    frappe.throw("请检查工序单价")
                rows.append(dict(operation_name=row["operation_name"], piece_rate=float(rate)))
            doc.set(key, rows)
        else:
            if not isinstance(value, (str, int, float)):
                frappe.throw("无效的字段值")
            if key == "quantity":
                from erpnext.garment.business import positive_quantity
                value = positive_quantity(value)
            doc.set(key, value)
    doc.save()
    return doc.name
