from decimal import Decimal
import frappe
from frappe.tests.utils import FrappeTestCase
from erpnext.garment import workflow, supply_chain
from erpnext.manufacturing.doctype.production_plan.test_production_plan import make_bom
from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
from erpnext.stock.doctype.item.test_item import make_item


class TestGarmentStyleMaster(FrappeTestCase):
    def test_style_bom_and_purchase_plan(self):
        frappe.set_user("Administrator")
        finished = make_item(properties={"is_stock_item":1})
        raw = make_item(properties={"is_stock_item":1,"valuation_rate":2})
        bom = make_bom(item=finished.name, raw_materials=[raw.name], rm_qty=2, currency="INR")
        sales = make_sales_order(item=finished.name,qty=10,rate=20)
        template = frappe.get_doc({"doctype":"Garment Operation Template","template_name":frappe.generate_hash(length=12),
            "operations":[{"operation_name":"锁边","piece_rate":0.5}]}).insert()
        master = frappe.get_doc({"doctype":"Garment Style Master","item_code":finished.name,"style_name":"验收款式",
            "company":sales.company,"sample_status":"可生产","bom_no":bom.name,"operation_template":template.name}).insert()
        garment = frappe.get_doc({"doctype":"Garment Order","order_title":"备料验收","company":sales.company,"sales_order":sales.name}).insert()
        names = workflow.import_sales_order(garment.name,template.name)
        style = frappe.get_doc("Garment Order Style",names[0])
        self.assertEqual(style.style_master,master.name)
        self.assertEqual(style.bom_no,bom.name)
        warehouse = sales.items[0].warehouse
        plan = supply_chain.material_plan(garment.name,warehouse)
        self.assertEqual(len(plan["rows"]),1)
        self.assertEqual(Decimal(str(plan["rows"][0]["required"])),Decimal(20))
        request_name = supply_chain.create_material_request(garment.name,warehouse)
        request = frappe.get_doc("Material Request",request_name)
        self.assertEqual(request.docstatus,0)
        self.assertEqual(request.items[0].qty,20)
        self.assertEqual(supply_chain.create_material_request(garment.name,warehouse),request_name)
        style.quantity = 9
        self.assertRaises(frappe.ValidationError,style.save)
        workflow.release_order(garment.name)
        self.assertEqual(frappe.db.get_value("Garment Order",garment.name,"status"),"进行中")
        work_name = supply_chain.create_work_order(style.name,"Stores - _TC","Work In Progress - _TC","Finished Goods - _TC")
        work = frappe.get_doc("Work Order",work_name)
        self.assertEqual(work.docstatus,0)
        self.assertEqual(work.qty,10)
        self.assertEqual(work.bom_no,bom.name)
        self.assertEqual(supply_chain.create_work_order(style.name,"Stores - _TC","Work In Progress - _TC","Finished Goods - _TC"),work_name)
