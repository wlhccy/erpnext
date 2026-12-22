import json

import frappe
from frappe.model.document import Document


class GarmentLocation(Document):
    def validate(self):
        frappe.get_doc("Warehouse", self.warehouse).check_permission("read")
        self.location_key = json.dumps(
            [self.warehouse, self.zone, self.shelf, self.tier, self.slot], ensure_ascii=False
        )
        if len(self.location_key) > 140:
            frappe.throw("请缩短库位编号")
