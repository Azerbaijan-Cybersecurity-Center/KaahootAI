#!/usr/bin/env bash
# Alternate prototype with the same prompt template for quick tweaks.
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
      "content": "What does CVSS AV:N indicate?"
    },
    {
      "role": "assistant",
      "content": "Remote network attack vector"
    },
    {
      "role": "user",
      "content": "Quick mitigation for outdated SMB1 on Windows servers?"
    },
    {
      "role": "assistant",
      "content": "Disable SMB1 and enable SMB signing"
    },
    {
      "role": "user",
      "content": "Which tool crafts custom buffer overflow payloads?"
    },
    {
      "role": "assistant",
      "content": "msfvenom"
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
