#!/usr/bin/env python3
"""Monitor clipboard for changes and query Groq for quick Kahoot answers."""
import json
import os
import shutil
import subprocess
import sys
import time
from collections import OrderedDict
from typing import Iterable, Optional

import requests

API_URL = "https://api.groq.com/openai/v1/chat/completions"
POLL_INTERVAL_SECONDS = 0.10  # balance responsiveness vs CPU usage
MAX_CACHE_ENTRIES = 16  # small LRU cache to avoid repeat submissions
SESSION = requests.Session()
SESSION.headers.update({"Content-Type": "application/json"})

SYSTEM_PROMPT = (
    "You are KahootAI, a penetration-testing study buddy. Answer only the exact "
    "question asked with the shortest correct phrase, command, or acronym. "
    "Prefer actionable remediation tips when applicable and keep answers under "
    "10 words."
)

FEW_SHOT_EXAMPLES = [
    {
        "role": "user",
        "content": "What does an Nmap SYN scan reveal during recon?",
    },
    {"role": "assistant", "content": "Open TCP ports without full handshake"},
    {
        "role": "user",
        "content": "Which tool mirrors exploit-db queries from the terminal?",
    },
    {"role": "assistant", "content": "searchsploit"},
    {
        "role": "user",
        "content": "Best mitigation when SMB signing is disabled on servers?",
    },
    {"role": "assistant", "content": "Enable SMB signing and restrict legacy protocols"},
]

COLOR_RESET = "\033[0m"
COLOR_REQUEST = "\033[33m"
COLOR_RESPONSE = "\033[32m"
COLOR_ERROR = "\033[31m"


def read_clipboard() -> Optional[str]:
    """Return current clipboard text, or None if clipboard cannot be read."""
    commands: Iterable[Iterable[str]] = []

    if _is_wsl() and shutil.which("powershell.exe"):
        commands = [
            ["powershell.exe", "-NoProfile", "-Command", "Get-Clipboard"],
        ]
    else:
        commands = []

    # Try common clipboard utilities in priority order (WSL fallback first).
    commands = list(commands) + [
        ["wl-paste", "--no-newline"],
        ["xclip", "-selection", "clipboard", "-o"],
        ["xsel", "--clipboard", "--output"],
        ["pbpaste"],
    ]
    for cmd in commands:
        try:
            completed = subprocess.run(
                cmd,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=False,
            )
            raw = completed.stdout
            if raw is None:
                continue
            content = _decode_clipboard_output(raw)
            if not content:
                continue
            return content.replace("\r\n", "\n")
        except FileNotFoundError:
            continue
        except subprocess.CalledProcessError:
            continue
    return None


def send_request(prompt: str, api_key: str) -> str:
    """Send prompt to Groq API and return the assistant reply."""
    payload = {
        "model": "llama-3.1-8b-instant",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            *FEW_SHOT_EXAMPLES,
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
        "top_p": 0.9,
        "stream": False,
        "max_completion_tokens": 128,
    }

    response = SESSION.post(
        API_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        data=json.dumps(payload),
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    choices = data.get("choices", [])
    if not choices:
        raise ValueError("Groq response did not include choices")
    message = choices[0].get("message", {})
    content = message.get("content")
    if not content:
        raise ValueError("Groq response did not include message content")
    return content.strip()


def show_toast(title: str, body: str) -> None:
    """Display toast notification if notify-send is available; fallback to stdout."""
    if _is_wsl() and shutil.which("powershell.exe"):
        _show_windows_toast(title, body)
        print(f"[{title}] {body}")
        return

    try:
        subprocess.run(
            ["notify-send", "--expire-time=3000", title, body],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        print(f"[{title}] {body}")
    else:
        print(f"[{title}] {body}")


def _show_windows_toast(title: str, body: str) -> None:
    """Use PowerShell to trigger a 3-second Windows toast when running in WSL."""
    ps_script = f"""
$ErrorActionPreference = "Stop"
$title = {json.dumps(title)}
$body = {json.dumps(body)}
if (Get-Module -ListAvailable -Name BurntToast) {{
    Import-Module BurntToast
    New-BurntToastNotification -Text $title, $body | Out-Null
}} else {{
    Add-Type -AssemblyName System.Windows.Forms | Out-Null
    Add-Type -AssemblyName System.Drawing | Out-Null
    $icon = [System.Drawing.SystemIcons]::Information
    $notify = New-Object System.Windows.Forms.NotifyIcon
    $notify.Icon = $icon
    $notify.Visible = $true
    $notify.BalloonTipTitle = $title
    $notify.BalloonTipText = $body
    $notify.ShowBalloonTip(3000)
    Start-Sleep -Milliseconds 3100
    $notify.Dispose()
}}
"""
    process = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            ps_script,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if process.returncode != 0:
        print(
            _colorize(
                "⚠ Could not show Windows toast. Install the BurntToast PowerShell module or enable notifications.",
                COLOR_ERROR,
            )
        )


def _is_wsl() -> bool:
    """Detect whether we are running under Windows Subsystem for Linux."""
    if "WSL_DISTRO_NAME" in os.environ:
        return True
    try:
        with open("/proc/sys/kernel/osrelease", "r", encoding="utf-8") as fh:
            return "microsoft" in fh.read().lower()
    except FileNotFoundError:
        return False


class PromptCache:
    """Simple LRU cache to remember recently handled clipboard values."""

    def __init__(self, capacity: int):
        self.capacity = capacity
        self._items: OrderedDict[str, None] = OrderedDict()

    def __contains__(self, item: str) -> bool:
        key = item.strip()
        if not key:
            return True
        exists = key in self._items
        if exists:
            self._items.move_to_end(key)
        return exists

    def add(self, item: str) -> None:
        key = item.strip()
        if not key:
            return
        if key in self._items:
            self._items.move_to_end(key)
        else:
            self._items[key] = None
        if len(self._items) > self.capacity:
            self._items.popitem(last=False)


def _colorize(text: str, color: str) -> str:
    if not sys.stdout.isatty():
        return text
    return f"{color}{text}{COLOR_RESET}"


def _decode_clipboard_output(raw: bytes) -> str:
    """Decode clipboard bytes using sensible fallbacks for WSL/Windows data."""
    if not raw:
        return ""
    for encoding in ("utf-8", "utf-16-le", "utf-16", "utf-8-sig", "cp1252", "latin-1"):
        try:
            decoded = raw.decode(encoding)
            return decoded.replace("\ufeff", "")
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _sanitize_prompt(raw: str) -> str:
    """Strip scoreboard noise and keep the latest question block concise."""
    if not raw:
        return ""

    lines = [line.strip() for line in raw.splitlines()]
    filtered = []
    for line in lines:
        if not line:
            continue
        lower = line.lower()
        if lower.startswith("new page"):
            continue
        if lower.endswith("seconds left to answer"):
            continue
        if lower in {"quiz", "kahoot!", "quiz!", "quiz?", "kahoot"}:
            continue
        if lower.startswith("quiz,"):
            continue
        if lower in {"lotu"}:
            continue
        if line.isdigit():
            continue
        if lower.startswith("giit") or "giit" in lower:
            continue
        if all(ch in "0123456789:% " for ch in line):
            continue
        if len(line) > 96 and sum(1 for ch in set(line) if ch.isalpha()) <= 3:
            continue
        filtered.append(line)

    if not filtered:
        filtered = [raw.strip()]

    trimmed = filtered[-8:]
    sanitized = "\n".join(trimmed)
    if len(sanitized) > 480:
        sanitized = sanitized[-480:]
    return sanitized


def main() -> int:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        print("GROQ_API_KEY environment variable is not set.", file=sys.stderr)
        return 1

    print("Watching clipboard for new Kahoot prompts... (Ctrl+C to stop)")
    cache = PromptCache(MAX_CACHE_ENTRIES)
    last_clipboard = None
    while True:
        clipboard_text = read_clipboard()
        if clipboard_text is None:
            time.sleep(POLL_INTERVAL_SECONDS)
            continue

        cleaned = clipboard_text.strip()
        sanitized = _sanitize_prompt(cleaned)
        if sanitized and sanitized != last_clipboard:
            if sanitized in cache:
                time.sleep(POLL_INTERVAL_SECONDS)
                continue
            last_clipboard = sanitized
            cache.add(sanitized)
            print(_colorize(f"→ Prompt: {sanitized}", COLOR_REQUEST))
            try:
                answer = send_request(sanitized, api_key)
                if answer:
                    cache.add(answer)
                    show_toast("Kahoot Answer", answer)
                    print(_colorize(f"✓ Answer: {answer}", COLOR_RESPONSE))
                else:
                    show_toast("Kahoot Answer", "(no response)")
                    print(_colorize("✓ Answer: (no response)", COLOR_RESPONSE))
            except Exception as exc:  # intentionally broad to keep loop alive
                error_msg = str(exc)
                show_toast("Kahoot Error", error_msg)
                print(_colorize(f"! Error: {error_msg}", COLOR_ERROR))
        time.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Stopped clipboard watcher.")
