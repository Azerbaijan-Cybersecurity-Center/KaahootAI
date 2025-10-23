#!/usr/bin/env bash
# Quick shell prototype that reuses KahootAI few-shot prompts.
set -euo pipefail

read_clipboard() {
  if command -v powershell.exe >/dev/null 2>&1; then
    powershell.exe -NoProfile -Command "Get-Clipboard" | tr -d '\r'
    return
  fi
  if command -v wl-paste >/dev/null 2>&1; then
    wl-paste --no-newline
    return
  fi
  if command -v xclip >/dev/null 2>&1; then
    xclip -out -selection clipboard -rmlastnl
    return
  fi
  if command -v pbpaste >/dev/null 2>&1; then
    pbpaste
    return
  fi
  echo "clipboard read not supported on this host" >&2
  exit 1
}

QUERY="$(read_clipboard)"
echo "$QUERY"

PAYLOAD=$(cat <<'JSON'
{
  "messages": [
    {
      "role": "system",
      "content": "You are KahootAI, a penetration-testing study buddy. Answer in the shortest precise phrase or command."
    },
    {
      "role": "user",
      "content": "What reconnaissance benefit does a SYN scan provide?"
    },
    {
      "role": "assistant",
      "content": "Lists open TCP ports quietly"
    },
    {
      "role": "user",
      "content": "Which CLI mirrors exploit-db from a Kali shell?"
    },
    {
      "role": "assistant",
      "content": "searchsploit"
    },
    {
      "role": "user",
      "content": "Fast mitigation when RDP is exposed to the internet?"
    },
    {
      "role": "assistant",
      "content": "Enable NLA and restrict firewall scope"
    },
    {
      "role": "user",
      "content": "PLACEHOLDER_QUERY"
    }
  ],
  "model": "llama-3.1-8b-instant",
  "temperature": 0.61,
  "max_completion_tokens": 8000,
  "top_p": 1,
  "stream": true,
  "stop": null
}
JSON
)

ESCAPED_QUERY=$(python3 - <<'PY' "$QUERY"
import json
import sys
print(json.dumps(sys.argv[1]))
PY
)
PAYLOAD="${PAYLOAD//\"PLACEHOLDER_QUERY\"/$ESCAPED_QUERY}"

RESPONSE=$(curl -s -m 2 "https://api.groq.com/openai/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${GROQ_API_KEY}" \
  --data-raw "$PAYLOAD")

echo "$RESPONSE" | sed 's/^data: //' | grep -oP '"content":"\K[^"]+'
