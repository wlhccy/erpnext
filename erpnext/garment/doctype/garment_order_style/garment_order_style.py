import frappe
from frappe.model.document import Document
from erpnext.garment.api import validate_operations

class GarmentOrderStyle(Document):
    def validate(self):
        if self.quantity <= 0:
            frappe.throw("款式数量必须大于零")
        validate_operations(self.operations)
        if not self.is_new() and frappe.db.exists("Garment Piece Entry", {"order_style": self.name}):
            previous = self.get_doc_before_save()
            if previous and (self.quantity != previous.quantity or self.get("item_code") != previous.item_code or self.garment_order != previous.garment_order or [(r.name, r.operation_name, r.piece_rate) for r in self.operations] != [(r.name, r.operation_name, r.piece_rate) for r in previous.operations]):
                frappe.throw("已有计件记录，不能修改款式数量或工序单价")
        allocated = frappe.db.sql("select coalesce(sum(quantity),0) from `tabGarment Bundle` where order_style=%s", self.name)[0][0]
        if allocated > self.quantity:
            frappe.throw("款式数量不得小于已打菲数量")
        parent = frappe.get_doc("Garment Order", self.garment_order)
        order = frappe.get_doc("Sales Order", parent.sales_order)
        if self.item_code not in [row.item_code for row in order.items]:
            frappe.throw("款式物料必须存在于关联销售订单")
