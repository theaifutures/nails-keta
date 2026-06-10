# -*- coding: utf-8 -*-
"""SMTP notifications for Nails Keta — env-driven, failure never loses data.

Same pattern as the ai-futures backend: plain smtplib in a background task;
if SMTP is not configured we just log and skip.
"""
import logging
import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr

log = logging.getLogger("nails-keta")

SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_FROM_NAME = os.environ.get("SMTP_FROM_NAME", "Nails Keta")
NOTIFY_EMAILS = [e.strip() for e in os.environ.get("NOTIFY_EMAILS", "").split(",") if e.strip()]


def _send(to: list[str], subject: str, body: str, reply_to: str | None = None) -> None:
    if not (SMTP_HOST and SMTP_USER and SMTP_PASSWORD and to):
        log.warning("SMTP not configured — skipping notification (%s)", subject)
        return
    msg = EmailMessage()
    msg["From"] = formataddr((SMTP_FROM_NAME, SMTP_USER))
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(body)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as s:
            s.starttls()
            s.login(SMTP_USER, SMTP_PASSWORD)
            s.send_message(msg)
        log.info("notification sent: %s", subject)
    except Exception:  # noqa: BLE001 — notification failure must not lose the booking
        log.exception("notification FAILED: %s", subject)


def notify_owner_booking(b: dict, service_names: list[str]) -> None:
    body = (
        "Rezervim i ri në nailsketa — dashboard: /admin\n\n"
        f"Klientja:   {b['customer_name']}\n"
        f"Telefoni:   {b['phone']}\n"
        f"Email:      {b['email'] or '-'}\n"
        f"Data:       {b['date']}\n"
        f"Ora:        {b['start_hhmm']} - {b['end_hhmm']}\n"
        f"Shërbimet:  {', '.join(service_names)}\n"
        f"Çmimi:      {b['total_price']} L\n"
        f"Shënim:     {b['note'] or '-'}\n"
    )
    _send(NOTIFY_EMAILS, f"[Nails Keta] Rezervim i ri — {b['date']} {b['start_hhmm']}",
          body, reply_to=b["email"] or None)


def confirm_client_booking(b: dict, service_names: list[str]) -> None:
    if not b["email"]:
        return
    body = (
        f"Përshëndetje {b['customer_name']},\n\n"
        "Rezervimi juaj te Nails Keta u krye me sukses!\n\n"
        f"Data:      {b['date']}\n"
        f"Ora:       {b['start_hhmm']}\n"
        f"Shërbimet: {', '.join(service_names)}\n"
        f"Çmimi:     {b['total_price']} L\n\n"
        "Nëse dëshironi ta ndryshoni terminin, na shkruani në WhatsApp ose na telefononi.\n\n"
        "Ju presim!\nNails Keta — Rruga Myslym Shyri, Tiranë\n"
    )
    _send([b["email"]], "Rezervimi juaj te Nails Keta u konfirmua", body)


def notify_owner_message(name: str, email: str, message: str) -> None:
    body = (
        "Mesazh i ri nga formulari i kontaktit — dashboard: /admin\n\n"
        f"Emri:  {name}\n"
        f"Email: {email}\n\n"
        f"Mesazhi:\n{message}\n"
    )
    _send(NOTIFY_EMAILS, f"[Nails Keta] Mesazh i ri nga {name}", body, reply_to=email or None)
