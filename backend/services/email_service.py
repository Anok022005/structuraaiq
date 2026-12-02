import json
import smtplib
import secrets
import socket
import urllib.request
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from backend.config import (
    SMTP_HOST,
    SMTP_PORT,
    SMTP_USER,
    SMTP_PASSWORD,
    SMTP_FROM_EMAIL,
    SMTP_FROM_NAME,
    BREVO_API_KEY,
    RESEND_API_KEY,
    EMAIL_WEBHOOK_URL,
    OTP_EXPIRE_MINUTES,
)

def generate_otp() -> str:
    """Generates a secure 6-digit numeric OTP code."""
    return f"{secrets.randbelow(900000) + 100000}"

def send_otp_email(to_email: str, otp_code: str, purpose: str = "signup") -> dict:
    """
    Sends an OTP email to the recipient.
    If SMTP credentials are configured, sends real email via smtplib.
    Otherwise, logs to console and returns simulated mode so testing and presentation never fail.
    """
    action_text = "complete your account registration" if purpose == "signup" else "sign in to your Structura workspace"
    title_text = "Sign Up Verification Code" if purpose == "signup" else "Sign In Verification Code"

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <title>{title_text}</title>
      <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #0b1120; color: #f8fafc; margin: 0; padding: 24px; }}
        .card {{ max-width: 500px; margin: 0 auto; background: #1e293b; border-radius: 12px; border: 1px solid #334155; padding: 32px; box-shadow: 0 10px 25px rgba(0,0,0,0.5); }}
        .brand {{ display: flex; align-items: center; gap: 10px; margin-bottom: 24px; }}
        .logo-text {{ font-size: 22px; font-weight: 800; letter-spacing: -0.5px; color: #38bdf8; }}
        .tagline {{ font-size: 11px; text-transform: uppercase; color: #94a3b8; letter-spacing: 1.5px; }}
        h2 {{ font-size: 20px; color: #ffffff; margin-top: 0; }}
        p {{ color: #cbd5e1; font-size: 14px; line-height: 1.6; }}
        .otp-box {{ background: #0f172a; border: 2px dashed #38bdf8; border-radius: 8px; padding: 20px; text-align: center; margin: 28px 0; }}
        .otp-code {{ font-size: 36px; font-weight: 900; letter-spacing: 12px; color: #38bdf8; font-family: monospace; }}
        .badge {{ display: inline-block; background: rgba(56, 189, 248, 0.15); color: #38bdf8; font-size: 12px; padding: 4px 10px; border-radius: 9999px; font-weight: 600; margin-top: 8px; }}
        .footer {{ border-top: 1px solid #334155; margin-top: 28px; padding-top: 16px; font-size: 12px; color: #64748b; text-align: center; }}
      </style>
    </head>
    <body>
      <div class="card">
        <div class="brand">
          <div>
            <div class="logo-text">STRUCTURAA</div>
            <div class="tagline">Enterprise Construction Intelligence</div>
          </div>
        </div>
        <h2>{title_text}</h2>
        <p>You requested a one-time verification code to {action_text}. Use the code below to proceed:</p>
        
        <div class="otp-box">
          <div class="otp-code">{otp_code}</div>
          <div class="badge">Expires in {OTP_EXPIRE_MINUTES} minutes</div>
        </div>
        
        <p style="font-size: 13px; color: #94a3b8;">
          If you did not request this code, you can safely ignore this email. Someone may have typed your email address by mistake.
        </p>
        
        <div class="footer">
          &copy; 2026 Structura Platform &bull; Predictive Construction Management &bull; Confidential
        </div>
      </div>
    </body>
    </html>
    """

    plain_content = f"""
STRUCTURA — AI Construction Management
{title_text}

Your 6-digit verification code is: {otp_code}
This code will expire in {OTP_EXPIRE_MINUTES} minutes.

Use this code to {action_text}. If you did not request this, please ignore this email.
    """

    print(f"\n[OTP SERVICE] Generated code {otp_code} for {to_email} (Purpose: {purpose})")
    sender_email = SMTP_FROM_EMAIL if (SMTP_FROM_EMAIL and "noreply@structura" not in SMTP_FROM_EMAIL) else (SMTP_USER or "structuraa999@gmail.com")
    subject_line = f"Structuraa Verification Code: {otp_code}"

    # 1. HTTPS Email Webhook (e.g. Google Apps Script for Gmail over port 443 - works on Render Free Tier)
    if EMAIL_WEBHOOK_URL:
        try:
            payload = json.dumps({
                "to": to_email,
                "subject": subject_line,
                "html": html_content,
                "text": plain_content,
                "otp": otp_code,
            }).encode("utf-8")
            req = urllib.request.Request(
                EMAIL_WEBHOOK_URL,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                if 200 <= resp.status < 300:
                    print(f"[OTP SERVICE] Sent email to {to_email} via HTTPS Webhook")
                    return {"success": True, "delivered_via": "https_webhook", "message": f"Verification code sent to {to_email}"}
        except Exception as e:
            print(f"[OTP SERVICE ERROR] HTTPS Webhook failed: {e}")
            return {"success": False, "delivered_via": "webhook_error", "message": f"Email webhook failed: {e}"}

    # 2. Brevo HTTPS Email API (port 443 - works on Render Free Tier)
    if BREVO_API_KEY:
        try:
            payload = json.dumps({
                "sender": {"name": SMTP_FROM_NAME, "email": sender_email},
                "to": [{"email": to_email}],
                "subject": subject_line,
                "htmlContent": html_content,
                "textContent": plain_content,
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.brevo.com/v3/smtp/email",
                data=payload,
                headers={"Content-Type": "application/json", "api-key": BREVO_API_KEY},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                if 200 <= resp.status < 300:
                    print(f"[OTP SERVICE] Sent email to {to_email} via Brevo HTTPS API")
                    return {"success": True, "delivered_via": "brevo_api", "message": f"Verification code sent to {to_email}"}
        except Exception as e:
            print(f"[OTP SERVICE ERROR] Brevo API failed: {e}")
            return {"success": False, "delivered_via": "api_error", "message": f"Brevo API failed: {e}"}

    # 3. Resend HTTPS Email API (port 443 - works on Render Free Tier)
    if RESEND_API_KEY:
        try:
            payload = json.dumps({
                "from": f"{SMTP_FROM_NAME} <{sender_email}>",
                "to": [to_email],
                "subject": subject_line,
                "html": html_content,
                "text": plain_content,
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.resend.com/emails",
                data=payload,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {RESEND_API_KEY}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                if 200 <= resp.status < 300:
                    print(f"[OTP SERVICE] Sent email to {to_email} via Resend HTTPS API")
                    return {"success": True, "delivered_via": "resend_api", "message": f"Verification code sent to {to_email}"}
        except Exception as e:
            print(f"[OTP SERVICE ERROR] Resend API failed: {e}")
            return {"success": False, "delivered_via": "api_error", "message": f"Resend API failed: {e}"}

    # 4. Direct SMTP (IPv4 forced - works locally and on paid cloud tiers)
    if SMTP_HOST and SMTP_USER and SMTP_PASSWORD:
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject_line
            msg["From"] = f"{SMTP_FROM_NAME} <{sender_email}>"
            msg["To"] = to_email

            part1 = MIMEText(plain_content, "plain")
            part2 = MIMEText(html_content, "html")
            msg.attach(part1)
            msg.attach(part2)

            # Resolve IPv4 address explicitly to avoid IPv6 Errno 101 in containers
            ipv4_addr = socket.getaddrinfo(SMTP_HOST, SMTP_PORT, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
            if SMTP_PORT == 465:
                server = smtplib.SMTP_SSL(ipv4_addr, SMTP_PORT, timeout=12)
            else:
                server = smtplib.SMTP(ipv4_addr, SMTP_PORT, timeout=12)
                server.ehlo(SMTP_HOST)
                server.starttls()
                server.ehlo(SMTP_HOST)

            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)
            server.quit()

            print(f"[OTP SERVICE] Successfully sent email to {to_email} via SMTP ({SMTP_HOST}:{SMTP_PORT})")
            return {
                "success": True,
                "delivered_via": "smtp",
                "message": f"Verification code sent to {to_email}",
            }
        except Exception as e:
            print(f"[OTP SERVICE ERROR] SMTP dispatch failed: {e}")
            return {
                "success": False,
                "delivered_via": "smtp_error",
                "message": f"SMTP email delivery failed: {str(e)}",
            }
    else:
        print(f"[OTP SERVICE] Email provider not configured in .env.")
        return {
            "success": True,
            "delivered_via": "not_configured",
            "message": "Email server is not configured yet.",
            "dev_otp": otp_code,
        }
