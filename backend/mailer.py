"""
Tiny email helper used for password-reset links.

If SMTP_HOST is not set (local development) the email is printed to the
server console instead, so you can copy the reset link from the terminal.

Environment variables: SMTP_HOST, SMTP_PORT (587), SMTP_USER, SMTP_PASSWORD, MAIL_FROM
"""
import os
import smtplib
from email.message import EmailMessage
import argparse


def send_email(to: str, subject: str, body: str) -> None:
    host = os.environ.get("SMTP_HOST", "").strip()
    if not host:
        print(f"\n[DEV EMAIL - SMTP not configured]\nTo: {to}\nSubject: {subject}\n\n{body}\n", flush=True)
        return

    port = int(os.environ.get("SMTP_PORT", "587"))
    use_ssl = os.environ.get("SMTP_USE_SSL", "").strip().lower() in ("1", "true", "yes") or port == 465
    timeout = int(os.environ.get("SMTP_TIMEOUT", "15"))

    msg = EmailMessage()
    msg["From"] = os.environ.get("MAIL_FROM", os.environ.get("SMTP_USER", "no-reply@localhost")).strip()
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    smtp_class = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
    with smtp_class(host, port, timeout=timeout) as smtp:
        if not use_ssl:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
        smtp_user = os.environ.get("SMTP_USER", "").strip()
        if smtp_user:
            smtp.login(smtp_user, os.environ.get("SMTP_PASSWORD", ""))
        smtp.send_message(msg)

    print(f"[EMAIL SENT] To: {to} Subject: {subject}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Send a test email using the configured SMTP environment.")
    parser.add_argument("--to", required=True, help="recipient email address")
    args = parser.parse_args()
    send_email(
        args.to,
<<<<<<< HEAD
        "SMTP test from PREDIX-AI",
=======
        "SMTP test from Stock Sentiment SVM",
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
        "This is a test email. Your SMTP configuration is working.",
    )


if __name__ == "__main__":
    main()
