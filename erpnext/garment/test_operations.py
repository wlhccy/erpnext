import frappe
from frappe.tests.utils import FrappeTestCase
from erpnext.garment.operations import check_amount, find_barcode, allocate
from erpnext.stock.doctype.item.test_item import make_item


class TestOperations(FrappeTestCase):
    def test_payments(self):
        p = frappe._dict(docstatus=1, party_type="Employee", party="E", payment_type="Pay", company="C",
                         paid_to_account_currency="CNY", paid_from_account_currency="CNY",
                         received_amount=70, paid_amount=70)
        args = ("E", "C", "CNY", 90)
        self.assertEqual(check_amount(p, *args), 70)
        for change in (dict(party="other"), dict(docstatus=2), dict(docstatus=0), dict(payment_type="Receive"),
                       dict(paid_amount=100, received_amount=100), dict(paid_to_account_currency="USD")):
            self.assertRaises(frappe.ValidationError, check_amount, frappe._dict({**p, **change}), *args)
        self.assertRaises(frappe.ValidationError, allocate, "E", "2026-13", "P")

    def test_barcode(self):
        item = make_item(properties={"is_stock_item": 1})
        barcode = frappe.generate_hash(length=12)
        item.append("barcodes", {"barcode": barcode})
        item.save()
        self.assertEqual(find_barcode(barcode), item.name)
        self.assertEqual(find_barcode(item.name), item.name)
        self.assertRaises(frappe.ValidationError, find_barcode, " ")
