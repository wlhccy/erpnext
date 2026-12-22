import frappe
from frappe.utils import cint


@frappe.whitelist(methods=["POST"])
def generate(warehouse, zone, shelf, tiers, slots):
    tiers, slots = cint(tiers), cint(slots)
    if min(tiers, slots) < 1 or tiers * slots > 200 or not zone.strip() or not shelf.strip():
        frappe.throw("请填写区域和库位号，每次生成 1 至 200 个库位")
    frappe.get_doc("Warehouse", warehouse).check_permission("read")
    for tier in range(1, tiers + 1):
        for slot in range(1, slots + 1):
            frappe.get_doc(dict(
                doctype="Garment Location", warehouse=warehouse, zone=zone.strip(),
                shelf=shelf.strip(), tier=str(tier), slot=str(slot)
            )).insert()
    return tiers * slots


@frappe.whitelist()
def style_metrics(include_progress=0):
    from collections import defaultdict

    styles = frappe.get_list("Garment Order Style", fields=["name", "quantity"], limit_page_length=0)
    result = {row.name: dict(rate=0, done=0, cut=0, cost=0, progress=0) for row in styles}
    if not result:
        return result
    counts = defaultdict(int)
    for op in frappe.get_all("Garment Operation Rate", filters={
        "parenttype": "Garment Order Style", "parent": ["in", list(result)]
    }, fields=["parent", "piece_rate"]):
        result[op.parent]["rate"] += op.piece_rate or 0
        counts[op.parent] += 1
    if cint(include_progress):
        for dt in ("Garment Bundle", "Garment Piece Entry"):
            is_cut = dt == "Garment Bundle"
            fields = ["order_style", "quantity"] + ([] if is_cut else ["amount"])
            for row in frappe.get_list(dt, fields=fields, limit_page_length=0):
                if row.order_style in result:
                    metrics = result[row.order_style]
                    metrics["cut" if is_cut else "done"] += row.quantity
                    if not is_cut:
                        metrics["cost"] += row.amount
    for row in styles:
        metrics = result[row.name]
        target = counts[row.name] * row.quantity
        metrics["progress"] = round(100 * metrics["done"] / target, 1) if target else 0
        for key in ("rate", "cost"):
            metrics[key] = round(metrics[key], 4)
    return result
