#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://127.0.0.1:8000}"

curl -sS -X POST "$BASE_URL/search" -H "Content-Type: application/json" -d '{
  "query": "family alaska cruise with glacier views",
  "product_types": ["cruise", "excursion"],
  "limit": 5,
  "session_id": "demo-session-1"
}' | jq

echo

curl -sS -X POST "$BASE_URL/conversation/chat" -H "Content-Type: application/json" -d '{
  "message": "I prefer wildlife and easy excursions for kids",
  "session_id": "demo-session-1"
}' | jq
