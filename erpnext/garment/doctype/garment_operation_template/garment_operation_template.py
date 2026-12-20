from frappe.model.document import Document
from erpnext.garment.api import validate_operations

class GarmentOperationTemplate(Document):
    def validate(self):
        validate_operations(self.operations)
