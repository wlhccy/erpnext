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
        from erpnext.garment.supply_chain import validate_bom, active_material_request
        if active_material_request(parent):
            frappe.throw("已生成有效采购申请，不能修改款式计划")
        if self.style_master:
            profile = frappe.get_doc("Garment Style Master", self.style_master)
            if profile.item_code != self.item_code or profile.company != parent.company or profile.sample_status != "可生产":
                frappe.throw("请选择本公司已确认可生产的款式档案")
        if self.bom_no:
            validate_bom(self.bom_no, self.item_code, parent.company)
        validate_operations(self.operations)
        others = [style for style in styles_for(parent) if style.name != self.name]
        verify_order_plan(parent, others + [self])

    def on_trash(self):
        parent = lock_order(self.garment_order)
        from erpnext.garment.supply_chain import active_material_request
        if parent.status != "待投产" or active_material_request(parent):
            frappe.throw("已投产或已生成采购申请的订单不能删除款式")
