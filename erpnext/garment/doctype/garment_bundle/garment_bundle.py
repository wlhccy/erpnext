import frappe
from frappe.model.document import Document

class GarmentBundle(Document):
    def validate(self):
        if self.quantity <= 0 or self.bundle_number <= 0:
            frappe.throw("扎号及数量必须为正整数")
        from erpnext.garment.workflow import lock_style
        order, style = lock_style(self.order_style)
        if order.status != "进行中" or style.entry_mode != "工票扫码":
            frappe.throw("仅进行中的工票扫码款式可打菲")
        other_quantity = frappe.db.sql("""select coalesce(sum(quantity),0) from `tabGarment Bundle`
             where order_style=%s and name!=%s""", (self.order_style, self.name))[0][0]
        if other_quantity + self.quantity > style.quantity:
            frappe.throw("打菲数量超过款式计划数量")
        if frappe.db.exists("Garment Bundle", {"order_style":self.order_style, "bundle_number":self.bundle_number, "name":["!=",self.name]}):
            frappe.throw("当前款式已存在该扎号")
        if not self.is_new() and frappe.db.exists("Garment Piece Entry", {"bundle":self.name}):
            frappe.throw("工票已经上数，不能修改")

    def on_trash(self):
        from erpnext.garment.workflow import lock_style
        order, _ = lock_style(self.order_style)
        if order.status != "进行中":
            frappe.throw("已完成的订单不能删除工票")
        if frappe.db.exists("Garment Piece Entry", {"bundle":self.name}):
            frappe.throw("工票已经上数，不能删除")
