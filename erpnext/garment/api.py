import base64
import io
from decimal import Decimal
from datetime import timedelta

import frappe
from frappe.utils import nowdate, getdate, add_months
from erpnext.garment.business import positive_quantity, split_bundles


def validate_operations(operations):
    if not operations:
        frappe.throw("至少设置一道工序")
    names = set()
    for row in operations:
        name = (row.operation_name or "").strip()
        if not name or name in names or row.piece_rate is None or row.piece_rate < 0:
            frappe.throw("工序名称必须唯一，单价必须为非负数")
        row.operation_name = name
        names.add(name)


def employee_for_user():
    employee = frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"}, ["name", "company"], as_dict=True)
    if not employee:
        frappe.throw("当前账号未绑定在职员工", frappe.PermissionError)
    return employee


def manager():
    if "Manufacturing Manager" not in frappe.get_roles():
        frappe.throw("仅生产管理员可以执行此操作", frappe.PermissionError)


def check_company(order, employee):
    if order.company != employee.company:
        frappe.throw("该订单不属于员工所在公司", frappe.PermissionError)


@frappe.whitelist()
def employee_session():
    from frappe.sessions import get_csrf_token
    employee = employee_for_user()
    return {"employee": employee.name, "csrf_token": get_csrf_token()}


@frappe.whitelist()
def get_order(code):
    employee = employee_for_user()
    kind, sep, name = code.partition(":")
    if not sep or kind not in ("GARMENT", "BUNDLE"):
        frappe.throw("无效的服装订单二维码")
    bundle = frappe.get_doc("Garment Bundle", name) if kind == "BUNDLE" else None
    style_name = bundle.order_style if bundle else None
    order_name = frappe.db.get_value("Garment Order Style", style_name, "garment_order") if bundle else name
    order = frappe.get_doc("Garment Order", order_name)
    check_company(order, employee)
    filters = {"garment_order": order.name}
    if style_name:
        filters["name"] = style_name
    styles = []
    for row in frappe.get_all("Garment Order Style", filters=filters, fields=["name"]):
        style = frappe.get_doc("Garment Order Style", row.name)
        ops = []
        for op in style.operations:
            used = frappe.db.sql("""select coalesce(sum(quantity), 0) from `tabGarment Piece Entry`
                where order_style=%s and operation_row=%s""", (style.name, op.name))[0][0]
            ops.append({"id": op.name, "name": op.operation_name, "rate": op.piece_rate, "remaining": style.quantity - used})
        styles.append({"id": style.name, "item": style.item_code, "colour": style.colour, "size": style.size, "quantity": style.quantity, "mode": style.entry_mode or "订单扫码", "operations": ops})
    return {"order": order.name, "title": order.order_title, "status": order.status, "bundle": bundle.name if bundle else None, "bundle_quantity": bundle.quantity if bundle else None, "styles": styles}


@frappe.whitelist(methods=["POST"])
def record_piece(code, style_id, operation_id, quantity, request_id):
    employee = employee_for_user()
    if not isinstance(request_id, str) or not request_id or len(request_id) > 140:
        frappe.throw("缺少有效登记编号")
    from erpnext.garment.workflow import lock_style
    try:
        count = positive_quantity(quantity)
    except ValueError as exc:
        frappe.throw(str(exc))
    order, style = lock_style(style_id)
    context = get_order(code)
    selected = next((s for s in context["styles"] if s["id"] == style_id), None)
    if not selected:
        frappe.throw("款式不属于此订单或工票")
    existing = frappe.db.get_value("Garment Piece Entry", {"request_id": request_id}, ["name", "employee", "order_style", "operation_row", "quantity", "amount", "bundle"], as_dict=True)
    if existing:
        if existing.employee != employee.name or existing.order_style != style_id or existing.operation_row != operation_id or existing.quantity != count or (existing.bundle or "") != (context["bundle"] or ""):
            frappe.throw("登记编号已被其他操作使用")
        return {"entry": existing.name, "amount": existing.amount}
    if context["status"] != "进行中":
        frappe.throw("订单尚未投产或已完成")
    if (style.entry_mode == "工票扫码") != bool(context["bundle"]):
        frappe.throw("请按该款式设置的上数方式扫码，防止重复计件")
    operation = next((o for o in selected["operations"] if o["id"] == operation_id), None)
    if not operation or count > operation["remaining"]:
        frappe.throw("工序错误或上数超过剩余数量")
    bundle = context["bundle"]
    if bundle:
        if frappe.db.exists("Garment Piece Entry", {"bundle": bundle, "operation_row": operation_id}):
            frappe.throw("该工票工序已登记")
        if count != frappe.db.get_value("Garment Bundle", bundle, "quantity"):
            frappe.throw("工票上数必须等于该扎数量")
    entry = frappe.get_doc({
        "doctype": "Garment Piece Entry", "garment_order": context["order"], "order_style": style_id,
        "bundle": bundle, "employee": employee.name, "operation_row": operation_id,
        "operation_name": operation["name"], "quantity": count, "piece_rate": operation["rate"],
        "amount": Decimal(str(operation["rate"])) * count, "posting_date": nowdate(), "request_id": request_id,
    }).insert(ignore_permissions=True)
    return {"entry": entry.name, "amount": entry.amount}


@frappe.whitelist(methods=["POST"])
def generate_bundles(style_id, bed_number, colour, size, quantity, bundle_size):
    manager()
    from erpnext.garment.workflow import lock_style
    try:
        bundles = split_bundles(quantity, bundle_size)
    except ValueError as exc:
        frappe.throw(str(exc))
    if not bed_number:
        frappe.throw("请填写床号")
    order, style = lock_style(style_id)
    if order.status != "进行中" or style.entry_mode != "工票扫码":
        frappe.throw("仅进行中的工票扫码款式可打菲")
    quantity = sum(bundles)
    style.check_permission("write")
    allocated = frappe.db.sql("select coalesce(sum(quantity),0),coalesce(max(bundle_number),0) from `tabGarment Bundle` where order_style=%s", style_id)[0]
    if allocated[0] + quantity > style.quantity:
        frappe.throw("打菲数量超过款式计划数量")
    result = []
    number = allocated[1]
    for count in bundles:
        number += 1
        doc = frappe.get_doc({"doctype":"Garment Bundle","order_style":style_id,"bed_number":bed_number,
            "colour":colour,"size":size,"bundle_number":number,"quantity":count}).insert()
        result.append({"name":doc.name,"code":"BUNDLE:" + doc.name,"quantity":count})
    return result


@frappe.whitelist()
def qr_image(doctype, name):
    import pyqrcode
    if doctype not in ("Garment Order", "Garment Bundle"):
        frappe.throw("无效二维码类型")
    doc = frappe.get_doc(doctype, name)
    doc.check_permission("read")
    code = ("GARMENT:" if doctype == "Garment Order" else "BUNDLE:") + name
    output = io.BytesIO()
    pyqrcode.create(code, error="M").png(output, scale=6, quiet_zone=4)
    return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode()


@frappe.whitelist()
def my_wages(month):
    employee = employee_for_user()
    import re
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        frappe.throw("无效月份")
    rows = frappe.get_all("Garment Piece Entry", filters={"employee":employee.name,"posting_date":["between",[getdate(month+"-01"),add_months(getdate(month+"-01"),1)-timedelta(days=1)]]},
        fields=["posting_date","operation_name","quantity","piece_rate","amount","order_style"], order_by="posting_date desc")
    return {"employee":employee.name,"total":sum(Decimal(str(r.amount)) for r in rows),"entries":rows}

@frappe.whitelist()
def wage_summary(month, company):
    manager()
    import re
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        frappe.throw("无效月份")
    frappe.get_doc("Company", company).check_permission("read")
    start = getdate(month + "-01")
    end = add_months(start, 1)
    return frappe.db.sql("""select e.employee, emp.employee_name, sum(e.quantity) as quantity,
        sum(e.amount) as amount from `tabGarment Piece Entry` e
        join `tabGarment Order` o on e.garment_order=o.name
        join `tabEmployee` emp on e.employee=emp.name
        where o.company=%s and e.posting_date >= %s and e.posting_date < %s
        group by e.employee, emp.employee_name order by emp.employee_name""", (company,start,end), as_dict=True)
