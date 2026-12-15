#!/usr/bin/env python3
import subprocess, sys, os, argparse
from pathlib import Path

# When run with sudo, user site-packages (~/.local/lib/...) aren't on sys.path.
# Detect the real invoking user via $SUDO_USER and add their site-packages.
try:
    import uvicorn  # noqa: F401
except ImportError:
    import glob as _glob
    _sudo_user = os.environ.get("SUDO_USER", "")
    if _sudo_user:
        _home = Path(f"/home/{_sudo_user}")
        _matches = _glob.glob(str(_home / ".local/lib/python3*/site-packages"))
        for _sp in sorted(_matches, reverse=True):
            if _sp not in sys.path:
                sys.path.insert(0, _sp)

ROOT     = Path(__file__).parent
DIST     = ROOT / "frontend_dist"
FRONTEND = ROOT / "frontend"

DEFAULT_CERT = ROOT / "grevikt.crt"
DEFAULT_KEY  = ROOT / "grevikt.key"


def build_frontend():
    print("[*] Building frontend...")
    r = subprocess.run(["npm", "run", "build"], cwd=str(FRONTEND))
    if r.returncode != 0:
        print("[!] Frontend build failed"); sys.exit(1)
    print("[+] Frontend ready")


def gen_self_signed(cert_path: Path, key_path: Path) -> None:
    import datetime, ipaddress
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key_path.write_bytes(
        key.private_bytes(serialization.Encoding.PEM,
                          serialization.PrivateFormat.TraditionalOpenSSL,
                          serialization.NoEncryption()))

    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "grevikt")])
    cert = (x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.now(datetime.timezone.utc))
        .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=3650))
        .add_extension(x509.SubjectAlternativeName([
            x509.DNSName("*"),
            x509.IPAddress(ipaddress.IPv4Address("0.0.0.0")),
        ]), critical=False)
        .sign(key, hashes.SHA256()))
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    print(f"[+] Self-signed certificate generated: {cert_path}")


p = argparse.ArgumentParser()
p.add_argument("--rebuild",   action="store_true")
p.add_argument("--host",      default="0.0.0.0")
p.add_argument("--port",      type=int, default=443)
p.add_argument("--local",        action="store_true", help="Bind to 127.0.0.1 only (overrides --host)")
p.add_argument("--service-name", default=None,        help="Systemd service name (used by server-stop to disable auto-start)")
p.add_argument("--ssl-cert",  default=None, help="Path to TLS certificate (PEM)")
p.add_argument("--ssl-key",   default=None, help="Path to TLS private key (PEM)")
p.add_argument("--no-ssl",    action="store_true", help="Disable TLS (plain HTTP)")
args = p.parse_args()

if args.local:
    args.host = "127.0.0.1"

# Expose service name so the backend can disable/stop it via systemctl
if args.service_name:
    os.environ.setdefault("GREVIKT_SERVICE_NAME", args.service_name)

if not DIST.exists() or args.rebuild:
    build_frontend()

ssl_certfile = None
ssl_keyfile  = None

if not args.no_ssl:
    if args.ssl_cert and args.ssl_key:
        ssl_certfile = args.ssl_cert
        ssl_keyfile  = args.ssl_key
    else:
        if not DEFAULT_CERT.exists() or not DEFAULT_KEY.exists():
            gen_self_signed(DEFAULT_CERT, DEFAULT_KEY)
        ssl_certfile = str(DEFAULT_CERT)
        ssl_keyfile  = str(DEFAULT_KEY)
    print(f"[+] HTTPS on {args.host}:{args.port} (cert: {ssl_certfile})")
else:
    print(f"[!] TLS disabled — running plain HTTP on {args.host}:{args.port}")

import uvicorn
sys.path.insert(0, str(ROOT))

# The DNS/SMB/ICMP/WS/deaddrop relays call this app over loopback. Tell them the
# real scheme and port, or they would keep using the old hardcoded 8443.
os.environ["GREVIKT_INTERNAL_URL"] = (
    f"{'http' if args.no_ssl else 'https'}://127.0.0.1:{args.port}")
# A TLS-terminating reverse proxy (for example cloudflared) connects from 127.0.0.1 and sends
# X-Forwarded-For / X-Forwarded-Proto. Trusting only the loopback address keeps
# the real client IP in the audit log without letting the internet spoof it.
from backend.logging_setup import setup_logging
from backend.secrets import report_secret_sources
_LOG_FILE = setup_logging(ROOT / "logs")
print(f"[+] Logging to {_LOG_FILE} (rotating, 5 x 10 MB)")
report_secret_sources()

uvicorn.run(
    "backend.app:app",
    host=args.host,
    port=args.port,
    reload=False,
    proxy_headers=True,
    forwarded_allow_ips="127.0.0.1",
    ssl_certfile=ssl_certfile,
    ssl_keyfile=ssl_keyfile,
)
