import frappe
from frappe.tests.utils import FrappeTestCase
from erpnext.garment.details import editable, update


class TestGarmentDetails(FrappeTestCase):
    def test_edit_prices_and_reject_stale_or_unlisted_fields(self):
        frappe.set_user("Administrator")
        doc = frappe.get_doc(dict(
            doctype="Garment Operation Template", template_name=frappe.generate_hash(length=12),
            operations=[dict(operation_name="折边", piece_rate=0.3)]
        )).insert()
        stamp = str(doc.modified)
        self.assertIn("operations", editable(doc.doctype, doc.name))
        self.assertRaises(frappe.PermissionError, update, doc.doctype, doc.name, stamp, {"owner": "Guest"})
        payload = {"operations": [dict(operation_name="锁边", piece_rate=0.85)]}
        update(doc.doctype, doc.name, stamp, payload)
        doc.reload()
        self.assertEqual(doc.operations[0].operation_name, "锁边")
        self.assertAlmostEqual(doc.operations[0].piece_rate, 0.85)
        self.assertRaises(frappe.ValidationError, update, doc.doctype, doc.name, stamp, payload)
        self.assertRaises(frappe.ValidationError, update, "Garment Piece Entry", "x", stamp, payload)
