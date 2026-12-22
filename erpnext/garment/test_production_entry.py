import frappe
from frappe.tests.utils import FrappeTestCase

from erpnext.garment.production_entry import create_plan
from erpnext.garment.workflow import styles_for
from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
from erpnext.stock.doctype.item.test_item import make_item


class TestProductionEntry(FrappeTestCase):
    def test_matrix(self):
        frappe.set_user("Administrator")
        item = make_item(properties={"is_stock_item": 1})
        sales = make_sales_order(item_list=[
            dict(item_code=item.name, qty=5, rate=10, warehouse="_Test Warehouse - _TC")
        ])
        lines = [dict(item_code=item.name, colour="红", size=size, quantity=qty,
                      entry_mode="订单扫码", operations=[dict(operation_name="缝边", piece_rate=0.5)])
                 for size, qty in [("S", 2), ("M", 3)]]
        name = create_plan(sales.name, "矩阵建单", lines)
        order = frappe.get_doc("Garment Order", name)
        self.assertEqual(order.status, "待投产")
        self.assertEqual({s.size: s.quantity for s in styles_for(order)}, {"S": 2, "M": 3})
        self.assertRaises(frappe.ValidationError, create_plan, sales.name, "重复", lines)
