import frappe
from frappe.tests.utils import FrappeTestCase
from erpnext.garment.ledger import stock_draft, settlement_draft
from erpnext.stock.doctype.item.test_item import make_item
from erpnext.accounts.doctype.sales_invoice.test_sales_invoice import create_sales_invoice


class TestLedger(FrappeTestCase):
    def test_inventory(self):
        wh, dest = "_Test Warehouse - _TC", "_Test Warehouse 1 - _TC"
        code = make_item(properties={"is_stock_item": 1}).name
        def balance():
            return frappe.db.get_value("Bin", {"item_code": code, "warehouse": wh}, "actual_qty") or 0
        initial = balance()
        receipt = frappe.get_doc("Stock Entry", stock_draft("入库", code, wh, 8, rate=12))
        self.assertEqual(receipt.docstatus, 0)
        self.assertEqual(balance(), initial)
        self.assertEqual(receipt.items[0].basic_rate, 12)
        receipt.submit()
        self.assertEqual(balance(), initial + 8)
        self.assertRaises(frappe.ValidationError, stock_draft, "调拨", code, wh, 2, wh)
        self.assertRaises(frappe.ValidationError, stock_draft, "出库", code, wh, initial + 9)
        frappe.get_doc("Stock Entry", stock_draft("调拨", code, wh, 3, dest)).submit()
        frappe.get_doc("Stock Entry", stock_draft("出库", code, wh, 2)).submit()
        self.assertEqual(balance(), initial + 3)

    def test_receivable(self):
        inv = create_sales_invoice(qty=2, rate=40)
        account = frappe.get_cached_value("Company", inv.company, "default_cash_account")
        args = (inv.doctype, inv.name, account, "TEST-REF")
        name = settlement_draft(*args)
        draft = frappe.get_doc("Payment Entry", name)
        self.assertEqual(draft.docstatus, 0)
        self.assertEqual(draft.paid_to, account)
        self.assertEqual(draft.references[0].reference_name, inv.name)
        self.assertRaises(frappe.ValidationError, settlement_draft, *args)

    def test_payable(self):
        from erpnext.accounts.doctype.purchase_invoice.test_purchase_invoice import make_purchase_invoice

        inv = make_purchase_invoice(qty=2, rate=40)
        account = frappe.get_cached_value("Company", inv.company, "default_cash_account")
        name = settlement_draft(inv.doctype, inv.name, account, "PAY-TEST")
        draft = frappe.get_doc("Payment Entry", name)
        self.assertEqual(draft.docstatus, 0)
        self.assertEqual(draft.paid_from, account)
        self.assertEqual(draft.references[0].reference_name, inv.name)
