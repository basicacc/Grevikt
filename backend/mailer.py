"""
System mailer — transactional emails for password reset, email verification,
and announcement broadcasts using server SMTP config.
"""
import asyncio
import logging
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

log = logging.getLogger("grevikt.mailer")

_STYLE = """
body{font-family:sans-serif;background:#0d1117;color:#e6edf3;margin:0;padding:0}
.wrap{max-width:560px;margin:40px auto;background:#161b22;border:1px solid rgba(255,255,255,0.1);border-radius:8px;overflow:hidden}
.hdr{background:#1f2937;padding:18px 28px;font-family:monospace;font-size:13px;letter-spacing:.08em;color:#60a5fa}
.body{padding:24px 28px;font-size:14px;line-height:1.6;color:#d1d5db}
.btn{display:inline-block;margin:18px 0;padding:11px 24px;background:#2563eb;color:#fff!important;border-radius:5px;text-decoration:none;font-weight:600;font-size:13px}
.foot{padding:12px 28px;font-size:11px;color:#6b7280;border-top:1px solid rgba(255,255,255,0.06)}
"""


def _wrap(title: str, inner: str) -> str:
    return (
        f'<!DOCTYPE html><html><head><style>{_STYLE}</style></head><body>'
        f'<div class="wrap"><div class="hdr">GREVIKT</div>'
        f'<div class="body"><p><strong>{title}</strong></p>{inner}</div>'
        f'<div class="foot">Automated message — do not reply.</div></div></body></html>'
    )


async def send_email(to: str, subject: str, body_html: str) -> None:
    from .server_config import get_config
    cfg = await get_config()
    if not cfg.get("smtp_enabled"):
        raise RuntimeError("SMTP is disabled in server config")
    host = cfg.get("smtp_host", "")
    if not host:
        raise RuntimeError("SMTP host not configured")
    from_addr = cfg.get("smtp_from", "")
    if not from_addr:
        raise RuntimeError("SMTP from address not configured")

    port = int(cfg.get("smtp_port", 587))
    user = cfg.get("smtp_user", "")
    passwd = cfg.get("smtp_pass", "")
    use_ssl = bool(cfg.get("smtp_use_ssl", False))

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to
    msg.attach(MIMEText(body_html, "html", "utf-8"))
    raw = msg.as_string()

    def _send():
        if use_ssl:
            ctx = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, timeout=20, context=ctx) as smtp:
                if user and passwd:
                    smtp.login(user, passwd)
                smtp.sendmail(from_addr, to, raw)
        else:
            with smtplib.SMTP(host, port, timeout=20) as smtp:
                smtp.ehlo()
                try:
                    smtp.starttls()
                    smtp.ehlo()
                except Exception:
                    pass
                if user and passwd:
                    smtp.login(user, passwd)
                smtp.sendmail(from_addr, to, raw)

    await asyncio.to_thread(_send)
    log.info("Email sent to %s: %s", to, subject)


async def send_password_reset(to: str, username: str, link: str) -> None:
    body = _wrap("Reset your password", (
        f"<p>Hi <strong>{username}</strong>,</p>"
        f"<p>A password reset was requested for your account. "
        f"Click the button below to set a new password. "
        f"This link expires in <strong>1 hour</strong>.</p>"
        f'<a href="{link}" class="btn">Reset Password</a>'
        f"<p style='font-size:11px;color:#6b7280'>"
        f"If you didn't request this, ignore this email.</p>"
    ))
    await send_email(to, "Reset your Grevikt password", body)


async def send_email_verify(to: str, username: str, link: str) -> None:
    body = _wrap("Verify your email address", (
        f"<p>Hi <strong>{username}</strong>,</p>"
        f"<p>Please verify your email address to continue using Grevikt. "
        f"This link expires in <strong>24 hours</strong>.</p>"
        f'<a href="{link}" class="btn">Verify Email</a>'
    ))
    await send_email(to, "Verify your email — Grevikt", body)


async def send_announcement(to: str, username: str, ann_type: str, message: str) -> None:
    body = _wrap(f"Announcement — {ann_type.upper()}", (
        f"<p>Hi <strong>{username}</strong>,</p>"
        f"<p>{message}</p>"
    ))
    await send_email(to, f"[Grevikt] {ann_type.capitalize()} announcement", body)
