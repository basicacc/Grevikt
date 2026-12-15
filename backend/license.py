import hashlib
import json
import secrets
import time
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey, Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
import base64

LICENSE_PUBKEY_HEX = "c04ca26db74e3f5245fb9880998db0811b08232d6981f0f3220eb17295148146"  # public key, not a secret — allowlist-secret
_KEYS_DIR = Path(__file__).parent.parent / "keys"
_PRIVATE_KEY_PATH = _KEYS_DIR / "ed25519_private.pem"


def _get_public_key() -> Ed25519PublicKey:
    raw = bytes.fromhex(LICENSE_PUBKEY_HEX)
    return Ed25519PublicKey.from_public_bytes(raw)


def _get_private_key() -> Ed25519PrivateKey | None:
    if not _PRIVATE_KEY_PATH.exists():
        return None
    pem = _PRIVATE_KEY_PATH.read_bytes()
    return serialization.load_pem_private_key(pem, password=None)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def generate_license(org: str, tier: str = "basic", days: int = 30,
                     seats: int = 1, discord_id: str | None = None,
                     discord_username: str | None = None) -> str | None:
    pk = _get_private_key()
    if pk is None:
        return None

    now = int(time.time())
    payload = {
        "id": secrets.token_hex(8),
        "org": org,
        "tier": tier,
        "iat": now,
        "exp": now + days * 86400,
    }
    if discord_id and discord_id.isdigit() and len(discord_id) >= 15:
        payload["uid"] = discord_id
    elif discord_username:
        payload["uname"] = discord_username.lstrip("@")
    else:
        payload["seats"] = seats

    payload_b64 = _b64url_encode(json.dumps(payload).encode())
    sig = pk.sign(payload_b64.encode())
    sig_b64 = _b64url_encode(sig)

    return f"GREVIKT-{payload_b64}.{sig_b64}"


def _b64url_decode(s: str) -> bytes:
    s = s.replace("-", "+").replace("_", "/")
    while len(s) % 4:
        s += "="
    return base64.b64decode(s)


def verify_license(license_key: str) -> dict | None:
    if not license_key.startswith("GREVIKT-"):
        return None

    body = license_key[8:]
    dot = body.find(".")
    if dot < 0:
        return None

    payload_b64 = body[:dot]
    sig_b64 = body[dot + 1:]

    try:
        sig_bytes = _b64url_decode(sig_b64)
        pub = _get_public_key()
        pub.verify(sig_bytes, payload_b64.encode())
    except Exception:
        return None

    try:
        payload = json.loads(_b64url_decode(payload_b64))
    except Exception:
        return None

    if payload.get("exp") and time.time() > payload["exp"]:
        return None

    return payload


def license_key_hash(license_key: str) -> str:
    return hashlib.sha256(license_key.encode()).hexdigest()


# Tiers are the four commercial plans. Permission *templates* (windows_only,
# all_platforms, …) are a different axis and must never be written into a tier
# column: users would silently fall back to basic limits while the UI showed a
# plan-looking name.
VALID_TIER_ALIASES = {
    "standard": "basic",
    "enterprise": "elite",
}


def canonical_tier(tier: str | None, default: str = "basic") -> str:
    """Return a real tier name, mapping the legacy aliases. Raises on junk."""
    from .database import TIER_LIMITS
    raw = (tier or "").strip().lower()
    if not raw:
        return default
    raw = VALID_TIER_ALIASES.get(raw, raw)
    if raw not in TIER_LIMITS:
        raise ValueError(f"Unknown tier '{tier}'")
    return raw
