"""Sends a receipt through an email service.

The email cannot be part of our database transaction. If we crash after sending
it and before marking the event as done, the next worker sends it again. The
email service can only notice that if we tell it which event the email is for.
"""

import httpx

from receiver.work import Payment


async def send_receipt(client: httpx.AsyncClient, email_api: str, payment: Payment, with_key: bool) -> None:
    headers = {"idempotency-key": payment.event_id} if with_key else {}
    body = {"to": payment.customer, "text": f"Thank you for {payment.amount}", "payment": payment.event_id}
    response = await client.post(f"{email_api}/emails", json=body, headers=headers)
    response.raise_for_status()
