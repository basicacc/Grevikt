import secrets
import string
import time
from urllib.parse import quote

import bcrypt
import pyotp

ISSUER = "Grevikt"
DIGITS = 6
PERIOD = 30

# Accept the previous/next 30s window as well (±1 step). Phones drift by a few
# seconds and users often type a code right as it rolls over.
VALID_WINDOW = 1

BACKUP_CODE_ALPHABET = string.ascii_uppercase + string.digits  # A-Z0-9, 36 symbols

BACKUP_CODE_LENGTH = 32  # 4 groups × 8 chars = XXXXXXXX-XXXXXXXX-XXXXXXXX-XXXXXXXX
BACKUP_CODE_COUNT  = 10


def generate_totp_secret() -> str:
    """Cryptographically random base32 secret (160 bits, no padding)."""
    return pyotp.random_base32()


def _clean_username(username: str) -> str:
    # A colon inside the label breaks RSA SecurID / some Android parsers unless
    # the issuer prefix is also present; strip whitespace defensively.
    return (username or "operator").strip() or "operator"


def get_totp_uri(secret: str, username: str) -> str:
    """otpauth:// URI understood by Google Authenticator, Authy, Aegis, etc.

    Built explicitly (algorithm=SHA1, digits=6, period=30) because some scanner
    apps and older libraries assume those defaults but mis-handle URIs that omit
    them, and some corporate scanners require the explicit parameters.
    """
    label = f"{quote(ISSUER, safe='')}:{quote(_clean_username(username), safe='')}"
    params = "&".join([
        f"secret={secret}",
        "issuer=" + quote(ISSUER, safe=""),
        "algorithm=SHA1",
        f"digits={DIGITS}",
        f"period={PERIOD}",
    ])
    return f"otpauth://totp/{label}?{params}"


def totp_now(secret: str, for_time: int | None = None) -> str:
    """Current code for a secret — used by self-tests and the health endpoint."""
    totp = pyotp.TOTP(secret, digits=DIGITS, interval=PERIOD)
    return totp.at(int(for_time or time.time()))


def verify_totp(secret: str, code: str, valid_window: int = VALID_WINDOW) -> bool:
    """Verify a 6-digit TOTP code (TOTP only — never a backup code).

    Returns False for malformed secrets/codes instead of raising, so a corrupt
    DB row can't 500 the login endpoint.
    """
    if not secret:
        return False
    code = (code or "").strip().replace(" ", "").replace("-", "")
    if len(code) != DIGITS or not code.isdigit():
        return False
    try:
        totp = pyotp.TOTP(secret, digits=DIGITS, interval=PERIOD)
        return bool(totp.verify(code, valid_window=valid_window))
    except Exception:
        return False


def totp_step(secret: str, code: str) -> int | None:
    """Return the absolute time-step (unix/30) a code matched, or None.

    Storing the step (instead of the raw code) in ``totp_secrets.last_used_at``
    makes replay detection exact: the same step can never be redeemed twice,
    no matter when within the window the second attempt happens.
    """
    code = (code or "").strip().replace(" ", "").replace("-", "")
    if not secret or len(code) != DIGITS or not code.isdigit():
        return None
    try:
        totp = pyotp.TOTP(secret, digits=DIGITS, interval=PERIOD)
        now = int(time.time())
        for offset in range(-VALID_WINDOW, VALID_WINDOW + 1):
            step = now // PERIOD + offset
            if secrets.compare_digest(totp.at(step * PERIOD), code):
                return step
    except Exception:
        return None
    return None


def get_totp_qr_png_b64(secret: str, username: str) -> str:
    """Return base64-encoded PNG of the QR code (generated locally, no external calls)."""
    import io, base64, qrcode
    uri = get_totp_uri(secret, username)
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M,
                       box_size=8, border=2)
    qr.add_data(uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def generate_backup_codes() -> list[str]:
    codes = []
    for _ in range(BACKUP_CODE_COUNT):
        raw = ''.join(secrets.choice(BACKUP_CODE_ALPHABET) for _ in range(BACKUP_CODE_LENGTH))
        # Format as XXXXXXXX-XXXXXXXX-XXXXXXXX-XXXXXXXX
        codes.append('-'.join(raw[i:i+8] for i in range(0, BACKUP_CODE_LENGTH, 8)))
    return codes


_PREFIX = "GVRK-"


def _normalize_backup_code(code: str) -> str:
    c = (code or "").strip().upper().replace('-', '').replace(' ', '')
    if c.startswith("GVRK"):
        c = c[4:]
    return c


def hash_backup_code(code: str) -> str:
    return bcrypt.hashpw(_normalize_backup_code(code).encode(), bcrypt.gensalt(rounds=10)).decode()


def verify_backup_code(code: str, hashed: str) -> bool:
    norm = _normalize_backup_code(code)
    if len(norm) != BACKUP_CODE_LENGTH:
        return False
    try:
        return bcrypt.checkpw(norm.encode(), hashed.encode())
    except Exception:
        return False
