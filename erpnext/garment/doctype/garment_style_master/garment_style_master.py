import frappe
from frappe.model.document import Document
from erpnext.garment.supply_chain import validate_bom

class GarmentStyleMaster(Document):
    def validate(self):
        if self.bom_no:
            validate_bom(self.bom_no, self.item_code, self.company)
        if self.sample_status == "可生产" and (not self.bom_no or not self.operation_template):
            frappe.throw("样衣确认投产前须维护已提交 BOM 和工序模板")
