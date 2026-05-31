#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://127.0.0.1:8000}"
SESSION_ID="demo-session-1"

curl -sS -X POST "$BASE_URL/behavior/event" -H "Content-Type: application/json" -d '{
  "session_id": "'"$SESSION_ID"'",
  "event_type": "search",
  "payload": {"query": "alaska family cruise", "interests": ["alaska", "family"]}
}' >/dev/null

curl -sS -X POST "$BASE_URL/behavior/event" -H "Content-Type: application/json" -d '{
  "session_id": "'"$SESSION_ID"'",
  "event_type": "recommendation_impression",
  "product_id": "cruise-alaska-7d-001"
}' >/dev/null

curl -sS -X POST "$BASE_URL/behavior/event" -H "Content-Type: application/json" -d '{
  "session_id": "'"$SESSION_ID"'",
  "event_type": "recommendation_click",
  "product_id": "cruise-alaska-7d-001"
}' >/dev/null

echo "Seeded behavior events for $SESSION_ID"
