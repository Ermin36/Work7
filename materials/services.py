import requests

from config import settings

STRIPE_API_URL = "https://api.stripe.com/v1"


class StripeAPIError(Exception):
    """Ошибка при обращении к Stripe API: статус и сообщение от сервера."""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(f"Stripe error {status_code}: {message}")


def _stripe_request(method: str, endpoint: str, data: dict) -> dict:
    response = requests.request(
        method,
        f"{STRIPE_API_URL}{endpoint}",
        auth=(settings.STRIPE_API_KEY, ""),
        data=data,
        timeout=10,
    )
    try:
        body = response.json()
    except ValueError:
        raise StripeAPIError(
            response.status_code,
            f"Некорректный ответ от Stripe (HTTP {response.status_code})",
        )

    if response.status_code >= 400:
        error = body.get("error", {})
        message = error.get("message", "Неизвестная ошибка Stripe API")
        raise StripeAPIError(response.status_code, message)

    return body


def create_stripe_product(course) -> str:
    """POST /v1/products — создаём продукт по названию курса."""
    data = _stripe_request(
        "post",
        "/products",
        {"name": course.title},
    )
    return data["id"]


def create_stripe_price(course, product_id: str) -> str:
    """POST /v1/prices — создаём цену, привязанную к конкретному продукту.

    unit_amount передаётся в центах: Stripe хранит суммы целыми числами
    в минимальных единицах валюты.
    """
    data = _stripe_request(
        "post",
        "/prices",
        {
            "product": product_id,          # привязка к продукту — обязательна
            "unit_amount": int(course.price * 100),
            "currency": "usd",
        },
    )
    return data["id"]


def create_checkout_session(price_id: str) -> tuple[str, str]:
    """POST /v1/checkout/sessions — сессия оплаты, возвращает ссылку.

    В line_items передаём именно id цены, созданной для этого продукта:
    Stripe связывает сессию с продуктом через цену.
    """
    data = _stripe_request(
        "post",
        "/checkout/sessions",
        {
            "line_items[0][price]": price_id,
            "line_items[0][quantity]": 1,
            "mode": "payment",
            "success_url": settings.SITE_URL + "/payments/success/",
            "cancel_url": settings.SITE_URL + "/payments/cancel/",
        },
    )
    return data["url"], data["id"]


