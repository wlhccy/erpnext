from decimal import Decimal
from types import SimpleNamespace
from unittest import TestCase

if __package__:
    from .business import positive_quantity, quantities_by_item, verify_plan, split_bundles, operation_progress
else:
    from business import positive_quantity, quantities_by_item, verify_plan, split_bundles, operation_progress


class TestGarmentBusiness(TestCase):
    def test_import_multiple_styles(self):
        sales = [SimpleNamespace(item_code="A", qty=20), SimpleNamespace(item_code="A", qty=5),
                 SimpleNamespace(item_code="B", qty=8)]
        styles = [SimpleNamespace(item_code="A", quantity=25), SimpleNamespace(item_code="B", quantity=8)]
        verify_plan(quantities_by_item(sales), quantities_by_item(styles), exact=True)
        with self.assertRaises(ValueError):
            verify_plan(quantities_by_item(sales), {"A":26})
        with self.assertRaises(ValueError):
            verify_plan(quantities_by_item(sales), {"A":25}, exact=True)

    def test_bundle_tail(self):
        self.assertEqual(split_bundles(25,10), [10,10,5])
        self.assertEqual(split_bundles(8,10), [8])
        for value in (0,-1,1.5,"invalid", "NaN"):
            with self.assertRaises(ValueError):
                positive_quantity(value)
        with self.assertRaises(ValueError):
            split_bundles(1001,1)

    def test_distinct_style_operations_and_cost(self):
        a = [SimpleNamespace(name="a1",operation_name="锁边",piece_rate="0.30"),
             SimpleNamespace(name="a2",operation_name="折边",piece_rate="0.45")]
        b = [SimpleNamespace(name="b1",operation_name="钉扣",piece_rate="1.20")]
        progress = operation_progress(25,a,{"a1":25.0,"a2":10.0})
        self.assertEqual(progress["percent"],70)
        self.assertFalse(progress["complete"])
        self.assertEqual(progress["earned"], Decimal("12.00"))
        self.assertEqual(progress["expected_cost"], Decimal("18.75"))
        other = operation_progress(8,b,{"b1":8})
        self.assertTrue(other["complete"])
        self.assertEqual(other["earned"],Decimal("9.60"))
        with self.assertRaises(ValueError):
            operation_progress(25,a,{"a1":26})
        self.assertTrue(operation_progress(25,a,{"a1":25,"a2":25})["complete"])
