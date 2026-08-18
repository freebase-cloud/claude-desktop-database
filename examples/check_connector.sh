#!/usr/bin/env bash
# Setup guide: https://freebase.cloud  |  Free instance: https://freebase.cloud
# check_connector.sh - is the endpoint healthy, or is the app?
#
# Claude Desktop reports connector failures with very little detail. This script
# does what Desktop does - the MCP initialize handshake over Streamable HTTP, then
# tools/list - and prints each step, so you can tell a bad token from a bad build.
#
#   export FREEBASE_MCP_URL="https://freebase.cloud/api/mcp/YOUR_TOKEN"
#   ./check_connector.sh
#
# or pass the URL directly:
#
#   ./check_connector.sh https://freebase.cloud/api/mcp/YOUR_TOKEN
#
# Needs curl. jq is optional; without it the raw JSON is printed.

set -uo pipefail

ENDPOINT="${1:-${FREEBASE_MCP_URL:-}}"
PROTOCOL="2026-07-28"

if [[ -z "$ENDPOINT" ]]; then
  cat >&2 <<'USAGE'
No endpoint given.

  export FREEBASE_MCP_URL="https://freebase.cloud/api/mcp/YOUR_TOKEN"
  ./check_connector.sh

The URL is the same one you paste into Settings -> Connectors -> Add custom connector.
USAGE
  exit 1
fi

pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; }

echo "Checking ${ENDPOINT%%/api/mcp/*}/api/mcp/<token>"
echo

# --- 1. shape of the URL -----------------------------------------------------

echo "1. URL"
if [[ "$ENDPOINT" =~ ^https://[^/]+/api/mcp/[A-Za-z0-9._-]+$ ]]; then
  pass "looks like a complete MCP endpoint"
else
  fail "does not match https://HOST/api/mcp/TOKEN"
  echo "        A truncated paste is the single most common cause of a failed"
  echo "        connector. Re-copy the whole URL from Settings -> MCP."
fi

TOKEN="${ENDPOINT##*/}"
if [[ ${#TOKEN} -lt 12 ]]; then
  fail "the token segment is only ${#TOKEN} characters - likely cut short"
else
  pass "token segment is ${#TOKEN} characters"
fi
echo

# --- 2. reachability ---------------------------------------------------------

echo "2. Reachability"
HEADERS="$(mktemp)"
BODY="$(mktemp)"
trap 'rm -f "$HEADERS" "$BODY"' EXIT

INIT_PAYLOAD=$(cat <<JSON
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{
 "protocolVersion":"${PROTOCOL}","capabilities":{},
 "clientInfo":{"name":"check_connector.sh","version":"1.0.0"}}}
JSON
)

STATUS="$(curl -sS -o "$BODY" -D "$HEADERS" -w '%{http_code}' \
  --max-time 30 -X POST "$ENDPOINT" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H "MCP-Protocol-Version: ${PROTOCOL}" \
  --data "$INIT_PAYLOAD" 2>&1)" || {
    fail "curl could not reach the host"
    echo "        Check your network, VPN or proxy. Desktop uses the same route."
    exit 1
  }

case "$STATUS" in
  200|202) pass "HTTP $STATUS from initialize" ;;
  401|403)
    fail "HTTP $STATUS - the token was rejected"
    echo "        Issue a new one at Settings -> MCP -> New Token and update the connector."
    exit 1 ;;
  404)
    fail "HTTP 404 - no such endpoint. The token may have been revoked."
    exit 1 ;;
  *)
    fail "HTTP $STATUS"
    head -c 400 "$BODY"; echo
    exit 1 ;;
esac

SESSION_ID="$(tr -d '\r' < "$HEADERS" | awk 'BEGIN{IGNORECASE=1} /^mcp-session-id:/ {print $2}' | tail -n1)"
if [[ -n "$SESSION_ID" ]]; then
  pass "session established"
else
  echo "  note  no Mcp-Session-Id header; the server may be running stateless"
fi
echo

# --- 3. tools ----------------------------------------------------------------

echo "3. Tools"

rpc() {
  local payload="$1"
  local -a session_header=()
  [[ -n "$SESSION_ID" ]] && session_header=(-H "Mcp-Session-Id: ${SESSION_ID}")
  curl -sS --max-time 30 -X POST "$ENDPOINT" \
    -H 'Content-Type: application/json' \
    -H 'Accept: application/json, text/event-stream' \
    -H "MCP-Protocol-Version: ${PROTOCOL}" \
    "${session_header[@]}" --data "$payload" \
  | sed -e 's/^data: //' | tr -d '\r' | awk 'NF' | tail -n1
}

rpc '{"jsonrpc":"2.0","method":"notifications/initialized"}' >/dev/null

TOOLS_JSON="$(rpc '{"jsonrpc":"2.0","id":2,"method":"tools/list"}')"

if command -v jq >/dev/null 2>&1; then
  COUNT="$(printf '%s' "$TOOLS_JSON" | jq -r '.result.tools | length' 2>/dev/null || echo 0)"
  if [[ "$COUNT" =~ ^[0-9]+$ && "$COUNT" -gt 0 ]]; then
    pass "$COUNT tool(s) available"
    printf '%s' "$TOOLS_JSON" | jq -r '.result.tools[] | "        " + .name'
  else
    fail "no tools returned"
    printf '%s\n' "$TOOLS_JSON" | head -c 500
  fi
else
  echo "  (install jq for a tidier listing)"
  printf '%s\n' "$TOOLS_JSON" | head -c 800
  echo
fi

echo
echo "If everything above passed and Claude Desktop still shows an error, the endpoint"
echo "is fine. Remove and re-add the connector, and check it is toggled on for the"
echo "conversation via the + button next to the composer."
