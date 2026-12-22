from math import isfinite

import frappe
from frappe.utils import flt


@frappe.whitelist(methods=["POST"])
def receipt_attributes(codes):
    if not isinstance(codes, list) or not 1 <= len(codes) <= 200 or not all(isinstance(c, str) for c in codes):
        frappe.throw("每次请选择 1 至 200 个商品")
    allowed = frappe.get_list("Item", filters={"name": ["in", codes], "disabled": 0,
                                               "is_stock_item": 1, "has_variants": 0},
                              pluck="name", limit_page_length=200)
    if set(allowed) != set(codes):
        frappe.throw("商品不可用或无权查看，请刷新后重试")
    values = {code: {} for code in allowed}
    for row in frappe.get_all("Item Variant Attribute",
                              filters={"parenttype": "Item", "parentfield": "attributes",
                                       "parent": ["in", allowed]},
                              fields=["parent", "attribute", "attribute_value"]):
        key = (row.attribute or "").strip().lower()
        if key in ("color", "colour", "颜色", "色号", "花色"):
            values[row.parent]["colour"] = row.attribute_value
        elif key in ("size", "尺码", "尺寸", "码数"):
            values[row.parent]["size"] = row.attribute_value
    return values


def _warehouse(name):
    if not isinstance(name, str) or not name:
        frappe.throw("请选择仓库")
    store = frappe.get_doc("Warehouse", name)
    store.check_permission("read")
    if store.disabled or store.is_group:
        frappe.throw("请选择可用的明细仓库")
    return store


def _stock_item(code):
    if not isinstance(code, str) or not code:
        frappe.throw("请选择商品")
    item = frappe.get_doc("Item", code)
    item.check_permission("read")
    if item.disabled or not item.is_stock_item or item.has_variants:
        frappe.throw("请选择启用的具体库存商品")
    return item


@frappe.whitelist(methods=["POST"])
def receipt_draft(warehouse, lines, note=None, posting=None):
    if not isinstance(lines, list) or not 1 <= len(lines) <= 200:
        frappe.throw("请填写 1 至 200 行入库明细")
    source = _warehouse(warehouse)
    stores = {warehouse: source}
    items, seen = [], set()
    for index, row in enumerate(lines, 1):
        if not isinstance(row, dict):
            frappe.throw("请核对入库明细")
        code, dest = row.get("item_code"), row.get("warehouse") or warehouse
        if not isinstance(dest, str):
            frappe.throw("请核对库位")
        if dest not in stores:
            stores[dest] = _warehouse(dest)
        if stores[dest].company != source.company:
            frappe.throw("库位必须是同一公司的明细仓库")
        item = _stock_item(code)
        if (code, dest) in seen:
            frappe.throw(f"第 {index} 行商品和库位重复")
        seen.add((code, dest))
        qty, rate = flt(row.get("quantity")), flt(row.get("rate"))
        if not all(isfinite(v) and v > 0 for v in (qty, rate)):
            frappe.throw(f"第 {index} 行数量和入库单价必须大于零")
        items.append(dict(item_code=code, qty=qty, uom=item.stock_uom, conversion_factor=1,
                          t_warehouse=dest, basic_rate=rate, set_basic_rate_manually=1))
    doc = frappe.get_doc(dict(doctype="Stock Entry", company=source.company, items=items,
                              stock_entry_type="Material Receipt", purpose="Material Receipt", remarks=note))
    if posting:
        from datetime import datetime
        try:
            stamp = datetime.strptime(posting, "%Y-%m-%dT%H:%M")
        except (ValueError, TypeError):
            frappe.throw("请核对入库时间")
        doc.update(dict(set_posting_time=1, posting_date=stamp.date(), posting_time=stamp.time()))
    doc.insert()
    return doc.name


@frappe.whitelist(methods=["POST"])
def stock_draft(action, item_code, warehouse, quantity, target=None, rate=None, note=None):
    if action == "入库":
        return receipt_draft(warehouse, [dict(item_code=item_code, quantity=quantity, rate=rate)], note)
    kinds = {"出库": "Material Issue", "调拨": "Material Transfer"}
    qty = flt(quantity)
    if action not in kinds or qty <= 0:
        frappe.throw("请填写大于零的数量")
    item = _stock_item(item_code)
    source = _warehouse(warehouse)
    line = dict(item_code=item.name, qty=qty, uom=item.stock_uom, conversion_factor=1)
    available = frappe.db.get_value("Bin", {"item_code": item.name, "warehouse": warehouse}, "actual_qty")
    if qty > flt(available):
        frappe.throw("当前仓库库存不足，请核对数量")
    line.update(s_warehouse=warehouse)
    if action == "调拨":
        dest = frappe.get_doc("Warehouse", target)
        dest.check_permission("read")
        if dest.disabled or dest.is_group or dest.company != source.company or dest.name == warehouse:
            frappe.throw("请选择同公司下不同的明细仓库")
        line.update(t_warehouse=dest.name)
    doc = frappe.get_doc(dict(doctype="Stock Entry", company=source.company, items=[line],
                              stock_entry_type=kinds[action], purpose=kinds[action], remarks=note))
    doc.insert()
    return doc.name


@frappe.whitelist(methods=["POST"])
def settlement_draft(doctype, name, account, reference):
    from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

    if doctype not in ("Sales Invoice", "Purchase Invoice"):
        frappe.throw("请选择应收或应付账单")
    invoice = frappe.get_doc(doctype, name, for_update=True)
    invoice.check_permission("read")
    if invoice.docstatus != 1 or invoice.outstanding_amount <= 0 or invoice.is_return:
        frappe.throw("仅支持已提交、未结清的正数账单")
    bank = frappe.get_doc("Account", account)
    bank.check_permission("read")
    if bank.company != invoice.company or bank.account_type not in ("Cash", "Bank") or bank.is_group or bank.disabled:
        frappe.throw("请选择同公司的现金或银行账户")
    if invoice.currency != frappe.get_cached_value("Company", bank.company, "default_currency") or bank.account_currency != invoice.currency:
        frappe.throw("跨币种收付款请使用原始单据")
    if not (reference or "").strip():
        frappe.throw("请填写流水号")
    if frappe.db.exists("Payment Entry Reference", dict(reference_doctype=doctype, reference_name=name,
                                                         parenttype="Payment Entry", docstatus=0)):
        frappe.throw("此账单已有收付款草稿，请在收支管理中核对")
    draft = get_payment_entry(doctype, name, bank_account=account)
    draft.reference_no = reference.strip()
    draft.reference_date = frappe.utils.nowdate()
    draft.insert()
    return draft.name
