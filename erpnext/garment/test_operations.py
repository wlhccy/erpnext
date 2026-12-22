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

    def test_monthly_match(self):
        self.addCleanup(frappe.set_user, "Administrator")
        from erpnext.garment import operations, workflow, api
        from erpnext.garment.production_entry import create_plan
        from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
        from erpnext.setup.doctype.employee.test_employee import make_employee
        from erpnext.stock.doctype.item.test_item import make_item
        from frappe.utils import nowdate
        item=make_item(properties={"is_stock_item":1})
        sales=make_sales_order(item_list=[dict(item_code=item.name,qty=5,rate=10,warehouse="_Test Warehouse - _TC")])
        plan=create_plan(sales.name,"工资测试",[dict(item_code=item.name,colour="红",size="M",quantity=5,entry_mode="订单扫码",operations=[dict(operation_name="折边",piece_rate=2)])])
        workflow.release_order(plan)
        style=workflow.styles_for(frappe.get_doc("Garment Order",plan))[0]
        user="garment-"+frappe.generate_hash(length=10)+"@example.com"
        emp=make_employee(user,company=sales.company,create_user_permission=0)
        frappe.set_user(user)
        api.record_piece("GARMENT:"+plan,style.name,style.operations[0].name,5,frappe.generate_hash(length=16))
        frappe.set_user("Administrator")
        co=frappe.get_doc("Company",sales.company)
        payment=frappe.get_doc(dict(doctype="Payment Entry",company=co.name,payment_type="Pay",party_type="Employee",party=emp,posting_date=nowdate(),paid_from=co.default_cash_account,paid_to=co.default_payable_account,paid_amount=10,received_amount=10,reference_no="QA-WAGE",reference_date=nowdate(),source_exchange_rate=1,target_exchange_rate=1)).insert()
        payment.submit()
        link=operations.allocate(emp,nowdate()[:7],payment.name)
        self.assertEqual(frappe.db.get_value('Garment Wage Allocation',link,'amount'),10)
        self.assertRaises(frappe.ValidationError,operations.allocate,emp,nowdate()[:7],payment.name)
