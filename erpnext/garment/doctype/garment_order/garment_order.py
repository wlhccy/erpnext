import frappe
from frappe.model.document import Document

class GarmentOrder(Document):
    def validate(self):
        order = frappe.get_doc("Sales Order", self.sales_order)
        if order.company != self.company:
            frappe.throw("订单所属公司与销售订单不一致")
