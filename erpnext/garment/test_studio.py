import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate
from erpnext.stock.doctype.item.test_item import make_item
from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
from erpnext.garment import studio, workflow


class TestStudio(FrappeTestCase):
    def test_sample_stock_and_sync(self):
        frappe.set_user("Administrator")
        item = make_item(properties={"is_stock_item": 1})
        wh = "_Test Warehouse - _TC"
        sales = make_sales_order(item_list=[dict(item_code=item.name, qty=5, rate=10, warehouse=wh)])
        ops = [dict(operation_name="缝边", piece_rate=0.8)]
        style = studio.save_sample(dict(item_code=item.name, company=sales.company,
            style_name="样衣", colour="白", size_range="M", sample_status="设计中"),
            dict(materials=[dict(usage="1.2", price="10")], fixed=[dict(price="2")], fee="0.8", operations=ops))
        master = frappe.get_doc(studio.STYLE, style)
        self.assertAlmostEqual(master.sample_cost, 14.8)
        studio.move([style], wh, "入库", 4)
        ref = studio.move([style], wh, "借取", 3, sales.customer, nowdate())[0]
        self.assertRaises(frappe.ValidationError, studio.move, [style], wh, "出库", 2)
        studio.move([style], wh, "归还", 2, ref_no=ref)
        last = studio.move([style], wh, "丢样", 1, ref_no=ref)[0]
        self.assertEqual(frappe.db.get_value(studio.MOVE, last, "balance"), 3)
        self.assertRaises(frappe.ValidationError, studio.move, [style], wh, "归还", 1, ref_no=ref)
        order = frappe.get_doc(dict(doctype="Garment Order", order_title="同步",
                                    sales_order=sales.name, company=sales.company)).insert()
        line = frappe.get_doc(dict(doctype="Garment Order Style", garment_order=order.name,
            item_code=item.name, quantity=5, entry_mode="订单扫码",
            operations=[dict(operation_name="旧工序", piece_rate=1)])).insert()
        template = frappe.get_doc(studio.TEMPLATE, master.operation_template)
        studio.sync_rates(template.name, {line.name: str(line.modified)}, str(template.modified))
        line.reload()
        self.assertEqual(line.operations[0].operation_name, "缝边")
        workflow.release_order(order.name)
        self.assertRaises(frappe.ValidationError, studio.sync_rates, template.name,
                          {line.name: str(line.modified)}, str(template.modified))
