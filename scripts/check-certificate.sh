#!/usr/bin/env bash
# Read-only alert. Caddy itself performs ACME renewal.
set -euo pipefail
: "${CERT_DOMAIN:?Set CERT_DOMAIN to your relay DNS name}"
storage="${CERT_STORAGE:-/var/lib/caddy/.local/share/caddy/certificates}"
minimum="${CERT_MINIMUM_SECONDS:-1814400}"
certificate="$(find "$storage" -type f -path "*/${CERT_DOMAIN}/${CERT_DOMAIN}.crt" -print -quit)"
if [[ -z "$certificate" ]]; then
  logger -t tunnel-cert-check "Certificate missing for $CERT_DOMAIN"
  exit 1
fi
openssl x509 -checkend "$minimum" -noout -in "$certificate"
