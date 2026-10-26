#!/usr/bin/env python3
"""Render deployment templates into ignored dist/; never install or restart anything."""
import argparse
import json
import os
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
KEYS = {"RELAY_DOMAIN", "EDGE_USER", "FRPS_DASHBOARD_PASSWORD", "WEB_PASSWORD_HASH"}

def load_config(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if set(data) != KEYS or any(not isinstance(v, str) for v in data.values()):
        raise ValueError("Config must contain exactly the four string keys in config.example.json")
    domain = data["RELAY_DOMAIN"]
    if not re.fullmatch(r"(?=.{1,253}$)[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?", domain):
        raise ValueError("Invalid relay DNS hostname")
    if any(not part or len(part) > 63 or part.startswith("-") or part.endswith("-") for part in domain.split(".")):
        raise ValueError("Invalid DNS label")
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", data["EDGE_USER"]):
        raise ValueError("Invalid Linux user name")
    password = data["FRPS_DASHBOARD_PASSWORD"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{24,128}", password):
        raise ValueError("Use a 24-128 character random URL-safe dashboard password")
    if not re.fullmatch(r"\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}", data["WEB_PASSWORD_HASH"]):
        raise ValueError("Provide a real bcrypt hash from caddy hash-password")
    if domain.endswith(".example.com") or domain == "example.com":
        raise ValueError("Replace the documentation hostname before deployment")
    return data

def render(config, output):
    output = Path(output).resolve()
    # Generated secrets must stay in this repository's ignored deployment directory.
    if output != (ROOT / "dist").resolve():
        raise ValueError("Output must be this repository's ignored dist/ directory")
    if output.exists():
        raise FileExistsError("dist/ already exists; back it up or remove it yourself first")
    os.umask(0o077)
    output.mkdir(mode=0o700)
    for src in sorted((ROOT / "templates").glob("*.tmpl")):
        text = src.read_text(encoding="utf-8")
        for key, value in config.items():
            text = text.replace("{{" + key + "}}", value)
        if re.search(r"{{[A-Z_]+}}", text):
            raise ValueError("Unresolved template variable")
        target = output / src.name.removesuffix(".tmpl")
        target.write_text(text, encoding="utf-8")
        target.chmod(0o600)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, help="Ignored .local/config.json")
    args = parser.parse_args()
    render(load_config(args.config), ROOT / "dist")
    print("Rendered dist/ locally. No services changed.")
