"""
otp_service.py
Handles TOTP (Time-based One-Time Password) generation and verification —
the same mechanism used by Google Authenticator / Authy.

Key concept: the server and the authenticator app share a secret key once
(via QR code at signup). After that, both sides independently compute the
same 6-digit code using the current time, with no network communication
needed at verification time.
"""

import pyotp
import qrcode
import io
import base64


def generate_totp_secret():
    """Generates a new random base32 secret — call this once per user at signup."""
    return pyotp.random_base32()


def generate_qr_code(secret, username, issuer_name="SecureVault"):
    """
    Builds the QR code image (as a base64 string, ready to embed in HTML)
    that the user scans into their authenticator app.
    """
    totp = pyotp.TOTP(secret)
    provisioning_uri = totp.provisioning_uri(name=username, issuer_name=issuer_name)

    img = qrcode.make(provisioning_uri)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    qr_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")

    return f"data:image/png;base64,{qr_base64}"


def verify_totp_code(secret, user_entered_code):
    """
    Checks if the 6-digit code the user typed matches what the server
    computes right now for this secret. valid_window=1 allows a ±30 second
    grace period in case of minor clock drift between phone and server.
    """
    totp = pyotp.TOTP(secret)
    return totp.verify(user_entered_code, valid_window=1)