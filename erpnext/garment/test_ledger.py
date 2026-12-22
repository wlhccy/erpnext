import frappe
from frappe.tests.utils import FrappeTestCase
from erpnext.garment.ledger import stock_draft, settlement_draft, receipt_draft, receipt_attributes
from erpnext.stock.doctype.item.test_item import make_item
from erpnext.accounts.doctype.sales_invoice.test_sales_invoice import create_sales_invoice


class TestLedger(FrappeTestCase):
    def test_batch_receipt(self):
        wh, dest = "_Test Warehouse - _TC", "_Test Warehouse 1 - _TC"
        a, b = [make_item(properties={"is_stock_item": 1}).name for _ in range(2)]
        self.assertEqual(receipt_attributes([a, b]), {a: {}, b: {}})
        rows = [dict(item_code=a, quantity=3, rate=4), dict(item_code=b, quantity=5, rate=6, warehouse=dest)]
        stamp = frappe.utils.today() + "T08:15"
        doc = frappe.get_doc("Stock Entry", receipt_draft(wh, rows, "批量入库", stamp))
        self.assertEqual(doc.docstatus, 0)
        self.assertEqual(str(doc.posting_time).lstrip("0")[:4], "8:15")
        self.assertEqual([(x.item_code, x.qty, x.basic_rate, x.t_warehouse) for x in doc.items],
                         [(a, 3, 4, wh), (b, 5, 6, dest)])
        before = frappe.db.count("Stock Entry")
        for bad in [[], rows[:1] * 2, [rows[0], dict(rows[1], rate=0)], [dict(rows[0], quantity=-1)]]:
            self.assertRaises(frappe.ValidationError, receipt_draft, wh, bad)
        self.assertEqual(frappe.db.count("Stock Entry"), before)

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
