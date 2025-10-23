# KahootAI Clipboard Agent

KahootAI watches your clipboard for penetration-testing quiz prompts and feeds them to Groq’s `llama-3.1-8b-instant` model. The agent is tuned for WSL users: anything you copy in Windows is answered instantly in the terminal (colored logs) and through a 3-second toast notification.

## Features
- **Fast loop:** 100 ms polling with an HTTP session reuse keeps response latency low.
- **Noise filtering:** Clipboard text is sanitized to strip Kahoot scoreboard clutter before the API call.
- **Duplicate guard:** A tiny LRU cache prevents resubmitting the same prompt or answer by mistake.
- **Dual output:** Answers appear in green in the terminal and as a toast (`notify-send` on Linux, PowerShell toast in WSL). Requests log in yellow; errors in red.

## Quick Start
1. *(Optional)* Create a virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   python -m pip install requests
   ```
2. Set your Groq credential:
   ```bash
   export GROQ_API_KEY=sk_your_key_here
   # or: source export_env.sh
   ```
3. Launch the agent:
   ```bash
   ./run_agent.sh
   ```

## How It Works
- `run_agent.sh` boots the watcher, sourcing `export_env.sh` and activating `.venv` if present.
- `clipboard_watcher.py` detects clipboard changes (preferring `powershell.exe Get-Clipboard` when under WSL), sanitizes each prompt, and sends a tiny payload with pre-baked penetration-testing few-shot examples.
- The response is cached, logged, and surfaced via toast + terminal in under a second.

## Companion Scripts
- `kahooter2.sh` / `kahooter3.sh` provide quick shell experiments with the same prompt template—handy for testing without the watcher loop.
- `export_env.sh` is for local secrets only. Replace any placeholder API keys before use and keep the file out of version control if you store real keys.

## Troubleshooting
- **No toast in WSL:** Confirm Windows notifications are enabled and `powershell.exe` is on PATH. For reliable pop-ups, open PowerShell as Admin (on Windows) and run:
  ```powershell
  Install-Module BurntToast -Scope CurrentUser
  ```
  The watcher auto-detects BurntToast and uses it when available.
- **Strange characters:** The watcher auto-detects UTF-8/UTF-16/CP1252; if you still see garbled text, share a sample sanitized prompt.
- **Too many prompts:** Adjust `POLL_INTERVAL_SECONDS` or the cache size in `clipboard_watcher.py` to match your workload.

## Contributing
See `AGENTS.md` for contributor guidelines, coding conventions, and testing expectations. PRs that improve stability, speed, or pentest coverage are especially welcome.
