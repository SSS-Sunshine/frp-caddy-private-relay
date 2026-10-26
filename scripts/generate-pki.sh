#!/usr/bin/env bash
# Run on a trusted OFFLINE provisioning machine; never copy the CA key to either host.
set -euo pipefail
domain="${1:?Usage: generate-pki.sh RELAY_DOMAIN}"
if [[ ! "$domain" =~ ^[a-zA-Z0-9][a-zA-Z0-9.-]*[a-zA-Z0-9]$ ]] || [[ "$domain" == *example.com ]]; then
  echo "Use your actual DNS hostname, without a scheme or port" >&2; exit 1
fi
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
out="$root/.local/pki"
[[ ! -e "$out" ]] || { echo "Refusing to overwrite existing PKI" >&2; exit 1; }
umask 077
mkdir -p "$out"
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out "$out/ca.key"
openssl req -new -x509 -sha256 -days 3650 -key "$out/ca.key" \
  -subj "/CN=Private FRP CA" -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" -out "$out/ca.crt"
for role in server client; do
  openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out "$out/$role.key"
  openssl req -new -key "$out/$role.key" -subj "/CN=frp-$role" -out "$out/$role.csr"
  {
    printf '%s\n' 'basicConstraints=critical,CA:FALSE' 'keyUsage=critical,digitalSignature,keyEncipherment'
    if [[ "$role" == server ]]; then
      printf '%s\n' 'extendedKeyUsage=serverAuth' "subjectAltName=DNS:$domain"
    else
      printf '%s\n' 'extendedKeyUsage=clientAuth'
    fi
  } > "$out/$role.ext"
  openssl x509 -req -sha256 -days 397 -in "$out/$role.csr" -CA "$out/ca.crt" \
    -CAkey "$out/ca.key" -CAcreateserial -extfile "$out/$role.ext" -out "$out/$role.crt"
done
openssl rand -hex 32 | tr -d '\n' > "$out/token"
openssl verify -CAfile "$out/ca.crt" -purpose sslserver -verify_hostname "$domain" "$out/server.crt"
openssl verify -CAfile "$out/ca.crt" -purpose sslclient "$out/client.crt"
echo "Fresh PKI and shared token generated in ignored .local/pki/"
echo "Copy only server.{crt,key}, ca.crt, token to relay; client.{crt,key}, ca.crt, token to edge."
echo "Keep ca.key offline. Schedule certificate rotation before the 397-day expiry."
