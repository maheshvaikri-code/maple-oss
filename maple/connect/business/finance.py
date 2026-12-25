# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Fixed finance GET contracts. Project one scalar per verified resource.

First-party references (Bearer unless indicated):
Adyen (X-API-Key): https://docs.adyen.com/api-explorer/Management/3/overview
https://docs.adyen.com/api-explorer/Management/latest/get/merchants/%28merchantId%29
Dodo Payments: https://docs.dodopayments.com/api-reference/products/get-products-1
Flutterwave: https://developer.flutterwave.com/api/payment-plans/get-a-payment-plan
https://developer.flutterwave.com/docs/recurring-payments/payment-plans
FreshBooks: https://www.freshbooks.com/api/invoices
GoCardless: https://docs.gocardless.com/docs/api-reference/payment
Lago: https://getlago.com/docs/api-reference/plans/get-specific
Lemon Squeezy: https://docs.lemonsqueezy.com/api/products/retrieve-product
Mollie: https://docs.mollie.com/reference/get-payment
https://docs.mollie.com/docs/handling-payment-status
Orb: https://docs.withorb.com/api-reference/plan/fetch-plan
Paddle: https://developer.paddle.com/api-reference/products/get-product/
PayPal: https://developer.paypal.com/api/subscriptions/v1/plans-get
Paystack: https://paystack.com/docs/api/plan/
Polar: https://polar.sh/docs/api-reference/2026-10/products/get-product
Razorpay (Basic key_id:key_secret): https://razorpay.com/docs/api/payments/fetch-with-id/
Square: https://developer.squareup.com/reference/square/locations-api/retrieve-location
Stripe: https://docs.stripe.com/api/products/retrieve
https://docs.stripe.com/api/authentication
Wise: https://docs.wise.com/api-reference/transfer/transferget
https://docs.wise.com/guides/product/send-money/tracking/transfer-statuses
"""

from typing import Dict

from ..devops.profile import Data, Parts, Profile, field, require


def _match(data: Data, key: str, expected: str) -> None:
    require(data.get("error") in (None, "") and not data.get("errors"))
    require(field(data, key, str) == expected)


def _number(data: Data, key: str, expected: str) -> None:
    require(data.get("error") in (None, "") and not data.get("errors"))
    number = field(data, key, int)
    require(number > 0 and str(number) == expected)


def _status(data: Data, allowed: str, key: str = "status") -> Data:
    value = field(data, key, str)
    require(value in allowed.split())
    return {"status": value}


def _adyen(data: Data, parts: Parts) -> Data:
    _match(data, "id", parts[0])
    return _status(data, "PreActive Active InactiveWithModifications Inactive Closed")


def _dodopayments(data: Data, parts: Parts) -> Data:
    _match(data, "product_id", parts[0])
    return {"is_recurring": field(data, "is_recurring", bool)}


def _flutterwave(data: Data, parts: Parts) -> Data:
    require(field(data, "status", str) == "success")
    _number(data, "data.id", parts[0])
    interval = field(data, "data.interval", str)
    # Custom interval descriptions can contain arbitrary text.
    require(
        interval
        in (
            "hourly",
            "daily",
            "weekly",
            "monthly",
            "quarterly",
            "bi-annually",
            "yearly",
        )
    )
    return {"interval": interval}


def _freshbooks(data: Data, parts: Parts) -> Data:
    _match(data, "response.result.invoice.accountid", parts[0])
    _number(data, "response.result.invoice.id", parts[1])
    return _status(
        data,
        "created draft sent viewed failed retry success autopaid paid partial disputed "
        "resolved overdue deposit-partial deposit-paid declined pending",
        "response.result.invoice.v3_status",
    )


def _gocardless(data: Data, parts: Parts) -> Data:
    _match(data, "payments.id", parts[0])
    return _status(
        data,
        "pending_customer_approval pending_submission submitted confirmed paid_out "
        "cancelled customer_approval_denied failed charged_back",
        "payments.status",
    )


def _lago(data: Data, parts: Parts) -> Data:
    _match(data, "plan.code", parts[0])
    return {"pay_in_advance": field(data, "plan.pay_in_advance", bool)}


def _lemonsqueezy(data: Data, parts: Parts) -> Data:
    _match(data, "data.id", parts[0])
    require(field(data, "data.type", str) == "products")
    return _status(data, "draft published", "data.attributes.status")


def _mollie(data: Data, parts: Parts) -> Data:
    _match(data, "id", parts[0])
    require(field(data, "resource", str) == "payment")
    return _status(data, "open pending authorized paid canceled expired failed")


def _orb(data: Data, parts: Parts) -> Data:
    _match(data, "id", parts[0])
    return _status(data, "active archived draft")


def _paddle(data: Data, parts: Parts) -> Data:
    _match(data, "data.id", parts[0])
    return _status(data, "active archived", "data.status")


def _paypal(data: Data, parts: Parts) -> Data:
    _match(data, "id", parts[0])
    return _status(data, "CREATED INACTIVE ACTIVE")


def _paystack(data: Data, parts: Parts) -> Data:
    require(field(data, "status", bool))
    _match(data, "data.plan_code", parts[0])
    return {"send_invoices": field(data, "data.send_invoices", bool)}


def _polar(data: Data, parts: Parts) -> Data:
    _match(data, "id", parts[0])
    return {"is_archived": field(data, "is_archived", bool)}


def _razorpay(data: Data, parts: Parts) -> Data:
    _match(data, "id", parts[0])
    require(field(data, "entity", str) == "payment")
    return {"captured": field(data, "captured", bool)}


def _square(data: Data, parts: Parts) -> Data:
    _match(data, "location.id", parts[0])
    return _status(data, "ACTIVE INACTIVE", "location.status")


def _stripe(data: Data, parts: Parts) -> Data:
    _match(data, "id", parts[0])
    require(field(data, "object", str) == "product")
    return {"active": field(data, "active", bool)}


def _wise(data: Data, parts: Parts) -> Data:
    _number(data, "id", parts[0])
    return _status(
        data,
        "incoming_payment_waiting processing funds_converted outgoing_payment_sent "
        "bounced_back cancelled funds_refunded",
    )


PROFILES: Dict[str, Profile] = {
    "adyen": Profile(
        "Adyen merchant",
        "management-live.adyen.com",
        ("merchant_id",),
        "/v3/merchants/{}",
        "header:X-API-Key",
        _adyen,
    ),
    "dodopayments": Profile(
        "Dodo Payments product",
        "live.dodopayments.com",
        ("product_id",),
        "/products/{}",
        "bearer",
        _dodopayments,
    ),
    "flutterwave": Profile(
        "Flutterwave payment plan",
        "api.flutterwave.com",
        ("plan_id",),
        "/v3/payment-plans/{}",
        "bearer",
        _flutterwave,
    ),
    "freshbooks": Profile(
        "FreshBooks invoice",
        "api.freshbooks.com",
        ("account_id", "invoice_id"),
        "/accounting/account/{}/invoices/invoices/{}",
        "bearer",
        _freshbooks,
    ),
    "gocardless": Profile(
        "GoCardless payment",
        "api.gocardless.com",
        ("payment_id",),
        "/payments/{}",
        "bearer",
        _gocardless,
        (("GoCardless-Version", "2015-07-06"),),
    ),
    "lago": Profile(
        "Lago plan",
        "api.getlago.com",
        ("plan_code",),
        "/api/v1/plans/{}",
        "bearer",
        _lago,
    ),
    "lemonsqueezy": Profile(
        "Lemon Squeezy product",
        "api.lemonsqueezy.com",
        ("product_id",),
        "/v1/products/{}",
        "bearer",
        _lemonsqueezy,
        (
            ("Accept", "application/vnd.api+json"),
            ("Content-Type", "application/vnd.api+json"),
        ),
    ),
    "mollie": Profile(
        "Mollie payment",
        "api.mollie.com",
        ("payment_id",),
        "/v2/payments/{}",
        "bearer",
        _mollie,
    ),
    "orb": Profile(
        "Orb plan", "api.withorb.com", ("plan_id",), "/v1/plans/{}", "bearer", _orb
    ),
    "paddle": Profile(
        "Paddle product",
        "api.paddle.com",
        ("product_id",),
        "/products/{}",
        "bearer",
        _paddle,
    ),
    "paypal": Profile(
        "PayPal billing plan",
        "api-m.paypal.com",
        ("plan_id",),
        "/v1/billing/plans/{}",
        "bearer",
        _paypal,
    ),
    "paystack": Profile(
        "Paystack plan",
        "api.paystack.co",
        ("plan_code",),
        "/plan/{}",
        "bearer",
        _paystack,
    ),
    "polar": Profile(
        "Polar product",
        "api.polar.sh",
        ("product_id",),
        "/v1/products/{}",
        "bearer",
        _polar,
        (("Polar-Version", "2026-10"),),
    ),
    "razorpay": Profile(
        "Razorpay payment",
        "api.razorpay.com",
        ("payment_id",),
        "/v1/payments/{}",
        "basic",
        _razorpay,
    ),
    "square": Profile(
        "Square location",
        "connect.squareup.com",
        ("location_id",),
        "/v2/locations/{}",
        "bearer",
        _square,
        (("Square-Version", "2026-11-18"),),
    ),
    "stripe": Profile(
        "Stripe product",
        "api.stripe.com",
        ("product_id",),
        "/v1/products/{}",
        "bearer",
        _stripe,
    ),
    "wise": Profile(
        "Wise transfer",
        "api.wise.com",
        ("transfer_id",),
        "/2026Q4/transfers/{}",
        "bearer",
        _wise,
    ),
}
