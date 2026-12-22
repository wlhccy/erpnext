import frappe
from frappe.model.document import Document
from frappe.utils import getdate


class GarmentSampleLoan(Document):
    def validate(self):
        for dt, name in (("Customer", self.customer), ("Garment Style Master", self.style)):
            frappe.get_doc(dt, name).check_permission("read")
        if self.quantity < 1:
            frappe.throw("借样数量必须大于零")
        for date in (self.due_date, self.returned_on):
            if date and getdate(date) < getdate(self.loan_date):
                frappe.throw("归还日期不可早于借出日期")
