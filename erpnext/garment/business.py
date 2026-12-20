"""Pure garment business rules, shared by ERPNext controllers and tests."""
from collections import defaultdict
from decimal import Decimal, InvalidOperation


def positive_quantity(value):
    try:
        number = Decimal(str(value))
        if not number.is_finite() or number <= 0 or number != number.to_integral_value():
            raise ValueError
        return int(number)
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("数量必须为正整数") from None


def quantities_by_item(rows):
    totals = defaultdict(int)
    for row in rows:
        qty = getattr(row, "qty", None)
        totals[row.item_code] += positive_quantity(qty if qty is not None else row.quantity)
    return dict(totals)


def verify_plan(sales_quantities, planned_quantities, exact=False):
    for item, quantity in planned_quantities.items():
        if quantity > sales_quantities.get(item, 0):
            raise ValueError(f"款式 {item} 计划数量超过销售订单")
    if exact and planned_quantities != sales_quantities:
        raise ValueError("每个款式的计划数量必须与销售订单一致")


def split_bundles(quantity, bundle_size):
    quantity, bundle_size = positive_quantity(quantity), positive_quantity(bundle_size)
    full, tail = divmod(quantity, bundle_size)
    if full + bool(tail) > 1000:
        raise ValueError("一次最多生成1000张工票")
    return [bundle_size] * full + ([tail] if tail else [])


def operation_progress(quantity, operations, completed):
    quantity = positive_quantity(quantity)
    rows = []
    for operation in operations:
        raw_done = Decimal(str(completed.get(operation.name, 0)))
        if not raw_done.is_finite() or raw_done != raw_done.to_integral_value() or not 0 <= raw_done <= quantity:
            raise ValueError("工序数量异常")
        done = int(raw_done)
        rate = Decimal(str(operation.piece_rate))
        rows.append({"id": operation.name, "name": operation.operation_name,
                     "quantity": quantity, "done": done, "remaining": quantity-done,
                     "rate": rate, "expected_cost": rate*quantity, "earned": rate*done})
    total = quantity * len(rows)
    done = sum(row["done"] for row in rows)
    return {"operations": rows, "total": total, "done": done,
            "percent": round(done*100/total,2) if total else 0,
            "complete": bool(rows) and done == total,
            "expected_cost": sum(row["expected_cost"] for row in rows),
            "earned": sum(row["earned"] for row in rows)}
