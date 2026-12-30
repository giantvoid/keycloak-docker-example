#!/usr/bin/env bash
# Smoke-test a running stack: client credentials, password grant, docs page.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -f .env ]]; then
  # shellcheck disable=SC1091
  set -a
  source .env
  set +a
fi

PUBLIC_URL="${PUBLIC_URL:-http://localhost:8080}"
DOCS_URL="${DOCS_URL:-http://localhost:8000}"

echo "Waiting for Keycloak discovery at ${PUBLIC_URL}"
for _ in $(seq 1 60); do
  if curl -fsS "${PUBLIC_URL}/realms/shop/.well-known/openid-configuration" >/dev/null; then
    break
  fi
  sleep 2
done
curl -fsS "${PUBLIC_URL}/realms/shop/.well-known/openid-configuration" >/dev/null

echo "Client credentials grant (shop-service)"
cc_json="$(curl -fsS -X POST "${PUBLIC_URL}/realms/shop/protocol/openid-connect/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "grant_type=client_credentials" \
  --data-urlencode "client_id=shop-service" \
  --data-urlencode "client_secret=shop-service-dev-secret")"
echo "$cc_json" | grep -q '"access_token"'

echo "Password grant (shop-cli / alice)"
pw_json="$(curl -fsS -X POST "${PUBLIC_URL}/realms/shop/protocol/openid-connect/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "grant_type=password" \
  --data-urlencode "client_id=shop-cli" \
  --data-urlencode "client_secret=shop-cli-dev-secret" \
  --data-urlencode "username=alice" \
  --data-urlencode "password=alice-dev-password")"
echo "$pw_json" | grep -q '"access_token"'

echo "Docs page"
docs_html="$(curl -fsS "${DOCS_URL}/")"
echo "$docs_html" | grep -q "Keycloak development stack"
shop_html="$(curl -fsS "${DOCS_URL}/shop.html")"
echo "$shop_html" | grep -q "shop-service"
echo "$shop_html" | grep -q "Login with PKCE"
echo "$shop_html" | grep -q "grant_type=client_credentials"
echo "$shop_html" | grep -q "Example configurations"
curl -fsS "${DOCS_URL}/examples/shop/spring-boot/application.yaml" | grep -q "shop-service-dev-secret"
curl -fsS "${DOCS_URL}/examples/shop/quarkus/application.properties" | grep -q "auth-server-url"
curl -fsS "${DOCS_URL}/examples/shop/node/server.js" | grep -q "shop-api"
curl -fsS "${DOCS_URL}/examples/shop/shop.http" | grep -q "grant_type=client_credentials"
curl -fsS "${DOCS_URL}/examples/shop/shop.postman_collection.json" | grep -q "collection/v2.1.0"
curl -fsS "${DOCS_URL}/examples/shop/bruno/client-credentials.bru" | grep -q "client_credentials"
curl -fsS "${DOCS_URL}/callback.html" | grep -q "access-decoded"
curl -fsS "${DOCS_URL}/style.css" >/dev/null
curl -fsS "${DOCS_URL}/app.js" >/dev/null
curl -fsS "${DOCS_URL}/keycloak-health/health/ready" | grep -q '"status"'

echo "Second realm discovery"
curl -fsS "${PUBLIC_URL}/realms/internal/.well-known/openid-configuration" >/dev/null

echo "Smoke test passed"
