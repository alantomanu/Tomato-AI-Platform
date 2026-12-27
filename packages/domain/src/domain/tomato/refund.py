"""Refund eligibility rules for the mock orders catalogue."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MockOrder:
    order_id: str
    status: str
    amount_inr: str
    delivered: bool
    refunded: bool
    eligible: bool
    reason: str


def check_refund_eligibility(order: MockOrder | None) -> dict[str, str | bool]:
    """Return a deterministic eligibility result. Unknown orders are ineligible."""
    if order is None:
        return {
            "eligible": False,
            "reason": "Order was not found.",
        }
    if order.refunded:
        return {
            "eligible": False,
            "reason": "This order has already been refunded.",
        }
    if not order.eligible:
        return {
            "eligible": False,
            "reason": order.reason or "This order is not eligible for a refund.",
        }
    return {
        "eligible": True,
        "reason": order.reason or "Order meets the mock refund policy.",
    }
