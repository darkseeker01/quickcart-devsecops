#!/usr/bin/env bash
# End-to-end smoke test against a running stack (make up && make seed first).
# Checks every /health, /ready and /metrics, then runs register -> login -> list -> order -> PAID|CANCELLED.
set -euo pipefail

HOST="${HOST:-localhost}"
U="http://$HOST:8001"; P="http://$HOST:8002"; O="http://$HOST:8003"; PAY="http://$HOST:8004"; N="http://$HOST:8005"
CID="smoke-$(date +%s)"
EMAIL="smoke-$(date +%s)@example.com"
fail() { echo "FAIL: $*" >&2; exit 1; }
json_field() { sed -E "s/.*\"$1\":\"?([^\",}]+)\"?.*/\1/"; }

echo "== ops endpoints"
for url in "$U" "$P" "$O" "$PAY" "$N"; do
  for ep in health ready metrics; do
    code=$(curl -s -o /dev/null -w '%{http_code}' "$url/$ep")
    [ "$code" = 200 ] || fail "$url/$ep returned $code"
  done
  echo "  $url ok"
done
code=$(curl -s -o /dev/null -w '%{http_code}' "http://$HOST:3000/")
[ "$code" = 200 ] || fail "frontend returned $code"
echo "  frontend ok"

echo "== register + login"
curl -sf -X POST "$U/auth/register" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"password123\"}" >/dev/null || fail "register"
TOKEN=$(curl -sf -X POST "$U/auth/login" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"password123\"}" | json_field access_token) || fail "login"
AUTH="Authorization: Bearer $TOKEN"
curl -sf "$U/users/me" -H "$AUTH" >/dev/null || fail "users/me"

echo "== products"
PRODUCTS=$(curl -sf "$P/products?page=1&size=5")
echo "$PRODUCTS" | grep -q '"total":0' && fail "no products; run 'make seed'"
PID=$(echo "$PRODUCTS" | sed -E 's/.*"items":\[\{"id":([0-9]+).*/\1/')
echo "  first product id: $PID"

echo "== create order (correlation id $CID)"
ORDER=$(curl -sf -X POST "$O/orders" -H "$AUTH" -H 'Content-Type: application/json' -H "X-Correlation-ID: $CID" \
  -d "{\"items\":[{\"product_id\":$PID,\"quantity\":1}]}") || fail "create order"
OID=$(echo "$ORDER" | sed -E 's/^\{"id":([0-9]+).*/\1/')
echo "  order $OID created: $(echo "$ORDER" | json_field status)"

for _ in $(seq 1 20); do
  STATUS=$(curl -sf "$O/orders/$OID" -H "$AUTH" | json_field status)
  [ "$STATUS" != "PENDING" ] && break
  sleep 0.5
done
case "$STATUS" in
  PAID|CANCELLED) echo "  order $OID final status: $STATUS" ;;
  *) fail "order $OID still $STATUS after 10s" ;;
esac

curl -sf "$PAY/payments/$OID" -H "$AUTH" >/dev/null || fail "payment record missing"
sleep 1
curl -sf "$N/notifications" -H "$AUTH" | grep -q "Order #$OID" || fail "notification missing"
curl -s "$O/metrics" | grep -q '^orders_created_total' || fail "orders_created_total missing"
echo "PASS"
