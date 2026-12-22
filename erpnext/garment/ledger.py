import frappe
from frappe.utils import flt


@frappe.whitelist(methods=["POST"])
def stock_draft(action, item_code, warehouse, quantity, target=None, rate=None, note=None):
    kinds = {"入库": "Material Receipt", "出库": "Material Issue", "调拨": "Material Transfer"}
    qty = flt(quantity)
    if action not in kinds or qty <= 0:
        frappe.throw("请填写大于零的数量")
    item = frappe.get_doc("Item", item_code)
    item.check_permission("read")
    if item.disabled or not item.is_stock_item or item.has_variants:
        frappe.throw("请选择启用的具体库存商品")
    source = frappe.get_doc("Warehouse", warehouse)
    source.check_permission("read")
    if source.disabled or source.is_group:
        frappe.throw("请选择可用的明细仓库")
    line = dict(item_code=item.name, qty=qty, uom=item.stock_uom, conversion_factor=1)
    if action == "入库":
        if flt(rate) <= 0:
            frappe.throw("请填写入库单价")
        line.update(t_warehouse=warehouse, basic_rate=flt(rate), set_basic_rate_manually=1)
    else:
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
