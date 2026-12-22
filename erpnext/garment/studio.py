"""Sample room stock, costing and operation library."""
from decimal import Decimal, InvalidOperation

import frappe
from frappe.utils import getdate, nowdate

from erpnext.garment.api import manager
from erpnext.garment.business import positive_quantity
from erpnext.garment.workflow import lock_style

STYLE = "Garment Style Master"
MOVE = "Garment Sample Movement"
TEMPLATE = "Garment Operation Template"


def read(dt, name, lock=False):
    doc = frappe.get_doc(dt, name, for_update=lock)
    doc.check_permission("read")
    return doc


def amount(value):
    try:
        number = Decimal(str(value or 0))
        if number.is_finite() and 0 <= number < 100000000:
            return number
    except InvalidOperation:
        pass
    frappe.throw("数量和金额必须为有效非负数")


def rates(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 200:
        frappe.throw("请填写 1 至 200 道工序")
    result = []
    for row in rows:
        if row.get("piece_rate") in (None, ""):
            frappe.throw("工序单价不可为空")
        result.append(dict(operation_name=(row.get("operation_name") or "").strip(),
                           piece_rate=float(amount(row.get("piece_rate")).quantize(Decimal("0.01"))),
                           stage=row.get("stage") or "车缝工序", owner_name=row.get("owner_name"),
                           op_note=row.get("op_note"), open_rate=int(bool(row.get("open_rate")))))
    return result


def check_stamp(doc, modified):
    if str(doc.modified) != modified:
        frappe.throw("资料已更新，请刷新后重试")


@frappe.whitelist(methods=["POST"])
def save_rates(title, rows, name=None, modified=None, style=None):
    manager()
    if style:
        order, doc = lock_style(style)
        order.check_permission("write")
        doc.check_permission("write")
        check_stamp(doc, modified)
    elif name:
        doc = read(TEMPLATE, name, True)
        check_stamp(doc, modified)
    else:
        doc = frappe.new_doc(TEMPLATE)
        doc.template_name = title.strip()
    doc.set("operations", rates(rows))
    doc.save()
    return doc.name


@frappe.whitelist(methods=["POST"])
def sync_rates(template, targets, modified):
    manager()
    source = read(TEMPLATE, template)
    check_stamp(source, modified)
    if not targets or len(targets) > 100:
        frappe.throw("请选取 1 至 100 个款式")
    for key in sorted(targets):
        order, doc = lock_style(key)
        order.check_permission("write")
        doc.check_permission("write")
        check_stamp(doc, targets[key])
        doc.operation_template = source.name
        doc.set("operations", rates(source.operations))
        doc.save()
    return len(targets)


@frappe.whitelist(methods=["POST"])
def save_sample(values, sheet, name=None, modified=None):
    manager()
    doc = read(STYLE, name, True) if name else frappe.new_doc(STYLE)
    if name:
        check_stamp(doc, modified)
        doc.check_permission("write")
    else:
        doc.item_code = values["item_code"]
        doc.company = values["company"]
        read("Company", doc.company)
        read("Item", doc.item_code)
    for key in ("style_name", "client", "client_style", "designer", "brand", "skc",
                "season", "category", "colour", "size_range", "sample_status", "fabric",
                "bom_no", "operation_template", "sample_notes", "tech_pack"):
        if key in values:
            doc.set(key, values[key])
    if not doc.colour or not doc.size_range:
        frappe.throw("请填写颜色和尺码")
    if doc.client:
        read("Customer", doc.client)
    if doc.operation_template:
        read(TEMPLATE, doc.operation_template)
    if sheet.get("operations"):
        sheet["operations"] = rates(sheet["operations"])
        if not doc.operation_template or sheet.pop("save_template", False):
            doc.operation_template = save_rates(
                doc.item_code + "-" + frappe.generate_hash(length=6), sheet["operations"]
            )
    else:
        sheet["operations"] = []
        doc.operation_template = None
    sheet.pop("save_template", None)
    if len(frappe.as_json(sheet)) > 300000:
        frappe.throw("资料过大，请将大型内容作为附件上传")
    material = sum(amount(row.get("usage")) * amount(row.get("price")) for row in sheet.get("materials", []))
    fixed = sum(amount(row.get("price")) for row in sheet.get("fixed", []))
    doc.sample_cost = float(round(material + fixed + amount(sheet.get("fee")), 2))
    doc.sample_sheet = frappe.as_json(sheet)
    doc.save()
    return doc.name


@frappe.whitelist(methods=["POST"])
def move(styles, warehouse, movement, qty, customer=None, due_date=None, ref_no=None,
         destination=None, note="", expected=None):
    manager()
    if movement not in ("入库", "出库", "盘点", "调拨", "借取", "归还", "丢样"):
        frappe.throw("无效类型")
    if not isinstance(styles, list) or not 1 <= len(styles) <= 100 or len(set(styles)) != len(styles):
        frappe.throw("请选择不同的样衣")
    if movement in ("归还", "丢样") and len(styles) != 1:
        frappe.throw("请逐笔核销借样记录")
    count = 0 if movement == "盘点" and str(qty) == "0" else positive_quantity(qty)
    wh = read("Warehouse", warehouse)
    if wh.disabled or wh.is_group:
        frappe.throw("请选择明细仓库")
    if movement == "调拨":
        dest = read("Warehouse", destination)
        if dest.name == warehouse or dest.company != wh.company or dest.disabled or dest.is_group:
            frappe.throw("请选择本公司其他可用仓库")
    if movement == "借取":
        read("Customer", customer)
        if not due_date or getdate(due_date) < getdate(nowdate()):
            frappe.throw("应还日期不可早于今天")
    created = []
    for style in sorted(styles):
        master = read(STYLE, style, True)
        master.check_permission("write")
        if master.company != wh.company:
            frappe.throw("样衣与仓库公司不一致")

        def stock(location):
            data = frappe.db.sql(
                "select balance from `tabGarment Sample Movement` where style=%s and warehouse=%s "
                "order by creation desc, name desc limit 1 for update", (style, location))
            return data[0][0] if data else 0

        def add(location, kind, balance, link=None):
            if balance < 0:
                frappe.throw("样衣可用库存不足")
            doc = frappe.get_doc(dict(doctype=MOVE, style=style, warehouse=location,
                movement=kind, qty=count, balance=balance, customer=customer or None,
                due_date=due_date or None, ref_no=link, note=note))
            doc.insert(ignore_permissions=True)
            created.append(doc.name)
            return doc.name

        balance = stock(warehouse)
        if movement in ("归还", "丢样"):
            loan = read(MOVE, ref_no, True)
            if loan.movement != "借取" or loan.style != style or loan.warehouse != warehouse:
                frappe.throw("借样记录不匹配")
            used = frappe.db.sql("select qty from `tabGarment Sample Movement` where ref_no=%s for update",
                                 ref_no)
            if sum(r[0] for r in used) + count > loan.qty:
                frappe.throw("超过未还数量")
            customer = loan.customer
            add(warehouse, movement, balance + (count if movement == "归还" else 0), ref_no)
        elif movement == "盘点":
            if str(balance) != str(expected):
                frappe.throw("结存已变动，请刷新再盘点")
            add(warehouse, movement, count)
        elif movement == "调拨":
            ref = add(warehouse, "调出", balance - count)
            add(destination, "调入", stock(destination) + count, ref)
        else:
            add(warehouse, movement, balance + (count if movement == "入库" else -count))
    return created


@frappe.whitelist()
def quotes():
    result = []
    for row in frappe.get_list("Quotation", filters={"docstatus": ["<", 2], "quotation_to": "Customer"},
                               fields=["name"], limit_page_length=0, order_by="creation desc"):
        doc = read("Quotation", row.name)
        doc.apply_fieldlevel_read_permissions()
        for line in doc.items:
            result.append(dict(name=doc.name, party_name=doc.party_name, owner=doc.owner,
                               transaction_date=doc.transaction_date, valid_till=doc.valid_till, docstatus=doc.docstatus, currency=doc.currency,
                               item_code=line.item_code, qty=line.qty, rate=line.rate,
                               amount=line.amount, tax=doc.total_taxes_and_charges,
                               grand_total=doc.grand_total, terms=frappe.utils.strip_html(doc.terms or "")))
    return result
