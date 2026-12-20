import frappe
from frappe.model.document import Document
from erpnext.garment.api import validate_operations
from erpnext.garment.workflow import lock_order, verify_order_plan, styles_for

class GarmentOrderStyle(Document):
    def validate(self):
        parent = lock_order(self.garment_order)
        if parent.status != "待投产":
            frappe.throw("已投产订单不能修改款式或工序单价")
        if self.quantity <= 0:
            frappe.throw("款式数量必须大于零")
        if self.entry_mode not in ("订单扫码", "工票扫码"):
            frappe.throw("请选择上数方式")
        previous = self.get_doc_before_save()
        if previous and previous.garment_order != self.garment_order:
            frappe.throw("不可更改所属订单")
        validate_operations(self.operations)
        others = [style for style in styles_for(parent) if style.name != self.name]
        verify_order_plan(parent, others + [self])

    def on_trash(self):
        parent = lock_order(self.garment_order)
        if parent.status != "待投产":
            frappe.throw("已投产订单不能删除款式")
