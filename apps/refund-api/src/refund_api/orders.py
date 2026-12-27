"""In-memory mock orders database for the refund agent."""

from __future__ import annotations

from domain.tomato.refund import MockOrder, check_refund_eligibility

_ORDERS: dict[str, MockOrder] = {
    "ord_1001": MockOrder(
        order_id="ord_1001",
        status="delivered",
        amount_inr="1299.00",
        delivered=True,
        refunded=False,
        eligible=True,
        reason="Delivered within the refund window.",
    ),
    "ord_1002": MockOrder(
        order_id="ord_1002",
        status="delivered",
        amount_inr="499.00",
        delivered=True,
        refunded=True,
        eligible=False,
        reason="This order has already been refunded.",
    ),
    "ord_1003": MockOrder(
        order_id="ord_1003",
        status="shipped",
        amount_inr="899.00",
        delivered=False,
        refunded=False,
        eligible=False,
        reason="Refunds start after delivery.",
    ),
}


def get_order_details(order_id: str) -> dict[str, str | bool]:
    order = _ORDERS.get(order_id)
    if order is None:
        return {"found": False, "order_id": order_id}
    return {
        "found": True,
        "order_id": order.order_id,
        "status": order.status,
        "amount_inr": order.amount_inr,
        "delivered": order.delivered,
        "refunded": order.refunded,
    }


def check_eligibility(order_id: str) -> dict[str, str | bool]:
    result = check_refund_eligibility(_ORDERS.get(order_id))
    return {"order_id": order_id, **result}


def initiate_refund(order_id: str) -> dict[str, str | bool]:
    order = _ORDERS.get(order_id)
    eligibility = check_refund_eligibility(order)
    if not eligibility["eligible"] or order is None:
        return {
            "initiated": False,
            "order_id": order_id,
            "reason": str(eligibility["reason"]),
        }
    updated = MockOrder(
        order_id=order.order_id,
        status=order.status,
        amount_inr=order.amount_inr,
        delivered=order.delivered,
        refunded=True,
        eligible=False,
        reason="Refund already initiated.",
    )
    _ORDERS[order_id] = updated
    return {
        "initiated": True,
        "order_id": order_id,
        "amount_inr": order.amount_inr,
        "reason": "Mock refund recorded.",
    }


def reset_orders() -> None:
    """Restore the mock catalogue. Used by tests."""
    _ORDERS["ord_1001"] = MockOrder(
        order_id="ord_1001",
        status="delivered",
        amount_inr="1299.00",
        delivered=True,
        refunded=False,
        eligible=True,
        reason="Delivered within the refund window.",
    )
    _ORDERS["ord_1002"] = MockOrder(
        order_id="ord_1002",
        status="delivered",
        amount_inr="499.00",
        delivered=True,
        refunded=True,
        eligible=False,
        reason="This order has already been refunded.",
    )
