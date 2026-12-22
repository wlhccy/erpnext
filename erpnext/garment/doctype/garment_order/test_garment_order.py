"""Run on a disposable ERPNext v15 site: bench --site test_site run-tests --doctype 'Garment Order'."""
from decimal import Decimal

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate

from erpnext.garment import api, workflow
from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
from erpnext.setup.doctype.employee.test_employee import make_employee
from erpnext.stock.doctype.item.test_item import make_item

test_dependencies = ["Sales Order", "Employee"]


class TestGarmentOrder(FrappeTestCase):
    def test_sales_to_piecework_to_delivery(self):
        frappe.set_user("Administrator")
        self.addCleanup(frappe.set_user, "Administrator")
        item_a = make_item(properties={"is_stock_item": 1})
        item_b = make_item(properties={"is_stock_item": 1})
        sales = make_sales_order(item_list=[
            {"item_code": item_a.name, "qty": 25, "rate": 20, "warehouse": "_Test Warehouse - _TC"},
            {"item_code": item_b.name, "qty": 8, "rate": 30, "warehouse": "_Test Warehouse - _TC"},
        ])
        order = frappe.get_doc({"doctype":"Garment Order","order_title":"双款式验收订单",
                                "sales_order":sales.name,"company":sales.company}).insert()
        self.assertEqual(order.status, "待投产")
        template = frappe.get_doc({"doctype":"Garment Operation Template",
            "template_name":frappe.generate_hash(length=12),
            "operations":[{"operation_name":"锁边","piece_rate":0.30},
                          {"operation_name":"折边","piece_rate":0.45}]}).insert()
        styles = workflow.import_sales_order(order.name, template.name)
        self.assertEqual(len(styles), 2)
        self.assertEqual(workflow.import_sales_order(order.name, template.name), [])
        by_item = {style.item_code:style for style in workflow.styles_for(order)}
        first = by_item[item_a.name]
        second = by_item[item_b.name]
        second.entry_mode = "工票扫码"
        second.set("operations", [{"operation_name":"钉扣","piece_rate":1.20}])
        second.save()
        workflow.release_order(order.name)
        self.assertEqual(frappe.db.get_value("Garment Order",order.name,"status"),"进行中")
        self.assertRaises(frappe.ValidationError, workflow.complete_order, order.name)
        bundles = api.generate_bundles(second.name,"B1","Black","M",8,5)
        self.assertEqual([bundle["quantity"] for bundle in bundles],[5,3])
        self.assertRaises(frappe.ValidationError, api.generate_bundles,second.name,"B1","Black","M",1,1)
        user = "garment-" + frappe.generate_hash(length=10) + "@example.com"
        employee = make_employee(user,company=sales.company,create_user_permission=0)
        frappe.set_user(user)
        try:
            # Direct order scanning, two independent operations, immutable idempotent request.
            code = "GARMENT:" + order.name
            for operation in first.operations:
                request = frappe.generate_hash(length=16)
                result = api.record_piece(code,first.name,operation.name,25,request)
                replay = api.record_piece(code,first.name,operation.name,25,request)
                self.assertEqual(result["entry"], replay["entry"])
                self.assertRaises(frappe.ValidationError, api.record_piece,code,first.name,operation.name,1,frappe.generate_hash(length=16))
            operation = second.operations[0]
            self.assertRaises(frappe.ValidationError, api.record_piece,code,second.name,operation.name,1,frappe.generate_hash(length=16))
            for bundle in bundles:
                api.record_piece(bundle["code"],second.name,operation.name,bundle["quantity"],frappe.generate_hash(length=16))
                self.assertRaises(frappe.ValidationError,api.record_piece,bundle["code"],second.name,operation.name,bundle["quantity"],frappe.generate_hash(length=16))
            wages = api.my_wages(nowdate()[:7])
            self.assertEqual(wages["employee"],employee)
            self.assertEqual(Decimal(str(wages["total"])),Decimal("28.35"))
        finally:
            frappe.set_user("Administrator")
        progress = workflow.order_progress(order.name)
        self.assertEqual(progress["percent"],100)
        self.assertEqual(Decimal(str(progress["earned"])),Decimal("28.35"))
        workflow.complete_order(order.name)
        self.assertEqual(frappe.db.get_value("Garment Order",order.name,"status"),"已完成")
        delivery = workflow.prepare_delivery(order.name)
        self.assertEqual(delivery["doctype"],"Delivery Note")
        self.assertEqual(sum(row["qty"] for row in delivery["items"]),33)
        self.assertEqual(delivery["docstatus"],0)
