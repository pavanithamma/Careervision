"""
Generate a self-signed TLS certificate (`certs/cert.pem`, `certs/key.pem`) using Python `cryptography`
so CareerVision can serve HTTPS locally and across a college Wi-Fi LAN (required by browsers
for Camera / Microphone / Web Speech APIs on non-localhost IP addresses).
"""

from __future__ import annotations

import ipaddress
import socket
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

ROOT_DIR = Path(__file__).resolve().parent.parent
CERT_DIR = ROOT_DIR / "certs"


def _detect_local_ips() -> list[str]:
    ips = {"127.0.0.1"}
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ips.add(s.getsockname()[0])
    except OSError:
        pass
    return sorted(ips)


def generate_self_signed_cert(cert_dir: Path = CERT_DIR) -> tuple[Path, Path]:
    cert_dir.mkdir(parents=True, exist_ok=True)
    cert_path = cert_dir / "cert.pem"
    key_path = cert_dir / "key.pem"

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COMMON_NAME, "CareerVision Local HTTPS"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "CareerVision Academic Project"),
        ]
    )

    san_entries: list[x509.GeneralName] = [x509.DNSName("localhost")]
    for ip_str in _detect_local_ips():
        san_entries.append(x509.IPAddress(ipaddress.ip_address(ip_str)))

    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName(san_entries), critical=False)
        .sign(key, hashes.SHA256())
    )

    key_path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path


if __name__ == "__main__":
    c, k = generate_self_signed_cert()
    print(f"Generated TLS certificate: {c}")
    print(f"Generated TLS private key: {k}")
    print(f"Covered SAN IPs: {_detect_local_ips()}")
    print("Run HTTPS server with:")
    print(f'  python -m uvicorn backend.main:app --host 0.0.0.0 --port 8443 --ssl-keyfile "{k}" --ssl-certfile "{c}"')
