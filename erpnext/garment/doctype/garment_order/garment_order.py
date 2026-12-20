import frappe
from frappe.model.document import Document

class GarmentOrder(Document):
    def validate(self):
        from erpnext.garment.workflow import sales_order_for
        sales_order_for(self)
        if self.is_new():
            self.status = "待投产"
        else:
            previous = self.get_doc_before_save()
            if previous and (previous.sales_order != self.sales_order or previous.company != self.company or previous.status != self.status):
                frappe.throw("关联销售订单、公司及状态须通过业务流程操作")
    
    def on_trash(self):
        if self.status != "待投产" or frappe.db.exists("Garment Order Style", {"garment_order":self.name}):
            frappe.throw("请先清除待投产订单的款式，已投产订单不能删除")
