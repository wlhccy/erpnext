"""Link actual employee payments to piecework periods without changing accounting entries."""
import re
from decimal import Decimal

import frappe
from frappe.utils import getdate, get_last_day

ALLOCATION = "Garment Wage Allocation"


def value(number):
    return Decimal(str(number or 0))


def check_amount(payment, employee, company, currency, balance):
    if (payment.docstatus != 1 or payment.party_type != "Employee" or payment.payment_type != "Pay"
            or payment.party != employee or payment.company != company):
        frappe.throw("请使用本公司该员工已提交的付款单")
    if payment.paid_to_account_currency != currency or payment.paid_from_account_currency != currency:
        frappe.throw("仅支持公司本位币付款")
    amount = value(payment.received_amount)
    if amount <= 0 or amount > balance or amount != value(payment.paid_amount):
        frappe.throw("付款金额必须为正数，且不得超过本月未核销工资")
    return amount


@frappe.whitelist(methods=["POST"])
def allocate(employee, period, payment):
    if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", period or ""):
        frappe.throw("请选择计件月份")
    frappe.has_permission(ALLOCATION, "read", throw=True)
    frappe.has_permission("Garment Piece Entry", "read", throw=True)
    emp = frappe.get_doc("Employee", employee, for_update=True)
    emp.check_permission("read")
    doc = frappe.get_doc("Payment Entry", payment, for_update=True)
    doc.check_permission("read")
    if not frappe.has_permission("Payment Entry", "submit"):
        frappe.throw("需要付款单提交权限", frappe.PermissionError)
    company = emp.company
    currency = frappe.get_cached_value("Company", company, "default_currency")
    start = getdate(period + "-01")
    entries = frappe.get_list("Garment Piece Entry", filters={"employee": employee,
        "posting_date": ["between", [start, get_last_day(start)]]},
        fields=["amount", "garment_order"], limit_page_length=0)
    orders = {r.name for r in frappe.get_list("Garment Order", filters={"company": company},
                                             fields=["name"], limit_page_length=0)}
    earned = sum((value(r.amount) for r in entries if r.garment_order in orders), Decimal(0))
    if frappe.db.exists(ALLOCATION, {"payment": payment}):
        frappe.throw("付款单已核销，不能重复使用")
    paid = frappe.db.sql("""select sum(a.amount) from `tabGarment Wage Allocation` a
        join `tabPayment Entry` p on a.payment=p.name and p.docstatus=1
        where a.employee=%s and a.company=%s and a.period=%s""", (employee, company, period))[0][0]
    amount = check_amount(doc, employee, company, currency, earned - value(paid))
    return frappe.get_doc(dict(doctype=ALLOCATION, employee=employee, company=company, period=period,
                               payment=payment, amount=float(amount), currency=currency)).insert(ignore_permissions=True).name


@frappe.whitelist()
def find_barcode(code):
    code = (code or "").strip()
    if not code:
        frappe.throw("请扫描商品条码")
    item = frappe.db.get_value("Item Barcode", {"barcode": code, "parenttype": "Item"}, ["parent", "uom"], as_dict=True)
    name = item.parent if item else code
    if not frappe.db.exists("Item", name):
        frappe.throw("未找到商品，请先在物料档案维护条码")
    doc = frappe.get_doc("Item", name)
    doc.check_permission("read")
    if item and item.uom and item.uom != doc.stock_uom:
        frappe.throw("该条码单位与库存单位不同，请在原始单据中换算")
    return doc.name
