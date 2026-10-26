#!/usr/bin/env python3
"""Offline export guard. No scanner can prove the absence of every possible secret."""
import ipaddress
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_NAMES = re.compile(r"(?:^|/)(?:\.env(?:\..+)?|id_rsa(?:\..+)?|id_ed25519(?:\..+)?|authorized_keys[^/]*|token)$|\.(?:pem|crt|key|p12|pfx|log|pcap|pcapng)$", re.I)
PATTERNS = [
    ("private key", r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    ("GitHub credential", r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b"),
    ("cloud access key", r"\b(?:AKIA[A-Z0-9]{16}|LTAI[A-Za-z0-9]{12,})\b"),
    ("bcrypt hash", r"\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}"),
    ("credentials in URL", r"https?://[^\s/]+:[^\s/@]+@"),
    ("live IPv6", r"\b(?:240[0-9a-f]|260[0-9a-f]|fdfe):[0-9a-f:]+"),
    ("personal Windows path", r"[A-Z]:\\Users\\(?!Public)[^\\\s]+"),
    ("JWT", r"\beyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\b"),
]
def scan(paths):
    errors = []
    for rel in paths:
        if FORBIDDEN_NAMES.search(rel):
            errors.append((rel, "forbidden credential/binary filename"))
        if rel.startswith((".local/", "dist/", "secrets/", "pki/")):
            errors.append((rel, "local-only directory"))
        body = (ROOT / rel).read_text(encoding="utf-8")
        for name, pattern in PATTERNS:
            if re.search(pattern, body, re.I):
                errors.append((rel, name))
        for address in re.findall(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])", body):
            ip = ipaddress.ip_address(address)
            if address not in {"127.0.0.1", "0.0.0.0"} and not any(
                ip in ipaddress.ip_network(net) for net in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")
            ):
                errors.append((rel, "non-documentation IPv4 address"))
    return errors

if __name__ == "__main__":
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    paths = [p for p in tracked if p]
    if not paths:
        raise SystemExit("Refusing to scan an empty Git index")
    errors = scan(paths)
    for path, reason in errors:
        print(f"{path}: {reason}")  # Never echo the matched secret.
    if errors:
        raise SystemExit(1)
    print(f"PASS: {len(paths)} tracked UTF-8 text files scanned")
