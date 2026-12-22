import frappe

from erpnext.garment import dispatch, workflow
from erpnext.garment.api import generate_bundles
from erpnext.garment.production_entry import create_plan
from frappe.tests.utils import FrappeTestCase
from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
from erpnext.stock.doctype.item.test_item import make_item


class TestDispatch(FrappeTestCase):
    def test_bundle_priority(self):
        frappe.set_user("Administrator")
        item = make_item(properties={"is_stock_item": 1})
        sales = make_sales_order(item_list=[
            dict(item_code=item.name, qty=5, rate=10, warehouse="_Test Warehouse - _TC")
        ])
        plan = create_plan(sales.name, "测试分发", [
            dict(item_code=item.name, colour="红", size="M", quantity=5,
                 entry_mode="工票扫码", operations=[dict(operation_name="折边", piece_rate=0.5)])
        ])
        workflow.release_order(plan)
        style = workflow.styles_for(frappe.get_doc("Garment Order", plan))[0]
        self.assertEqual(dispatch.steps()[style.name], ["折边"])
        tickets = generate_bundles(style.name, "A", "红", "M", 5, 3)
        key = "bundle:" + tickets[0]["name"]
        dispatch.apply([key], "sewing_group", "一组")
        dispatch.apply([key], "is_urgent", 1)
        self.assertRaises(frappe.ValidationError, dispatch.apply, [key], "quantity", 55)
        first, last = [frappe.get_doc("Garment Bundle", t["name"]) for t in tickets]
        self.assertEqual((first.quantity, first.is_urgent, first.sewing_group), (3, 1, "一组"))
        self.assertFalse(last.is_urgent)
        dispatch.apply([key], "is_urgent", 0)
        first.reload()
        self.assertFalse(first.is_urgent)
