# Repository Guidelines

## Project Structure & Module Organization
- `clipboard_watcher.py` is the primary Python entry point; it polls the clipboard, sanitizes noisy Kahoot dumps, caches recent prompts/responses, and queries Groq while driving toast + terminal output.
- `run_agent.sh` bootstraps the watcher (optional venv activation + env sourcing) so the agent can be started with a single command.
- `kahooter2.sh` and `kahooter3.sh` are experimental shell wrappers around the Groq API; keep shared helper logic in `scripts/` if you split them further.
- `export_env.sh` sets local environment variables; never commit personalized API keys—prefer `.env.local` (gitignored) when you add new configuration.

## Setup & Environment
- Target Python 3.11+ and create an isolated env with `python -m venv .venv && source .venv/bin/activate`.
- Install runtime dependencies explicitly: `python -m pip install requests`.
- Export `GROQ_API_KEY` (or chain valid keys in `GROQ_API_KEYS`) before running any agent. Treat `export_env.sh` as local-only—never commit secrets.

## Build, Test, and Development Commands
```bash
./run_agent.sh                     # Launch watcher with env sourcing + optional venv activation
python clipboard_watcher.py        # Run watcher directly (no bootstrap helpers)
./kahooter2.sh                     # Send the current clipboard text through the shell prototype
./kahooter3.sh                     # Alternate shell flow; keep both in sync when iterating
```
Run scripts with `set -euo pipefail` during development to surface silent failures early.

## Coding Style & Naming Conventions
- Python: follow PEP 8 with 4-space indents; format via `python -m black clipboard_watcher.py` and lint with `python -m ruff check .`.
- Shell: prefer lowercase, hyphenated filenames; enforce `shellcheck` on any script you touch.
- Name functions after their intent (`read_clipboard`, `_sanitize_prompt`); keep environment variables uppercase with underscores.
- Keep ANSI color codes centralized; use `_colorize` for terminal styling.

## Testing Guidelines
- Add lightweight unit tests under `tests/` using `pytest`; target ≥80% coverage for core modules, especially sanitizer logic and caching.
- Stub external calls (`requests.post`) so tests run offline; capture representative Groq payloads in fixtures.
- For shell scripts, include smoke tests via `bats` or assertive subshells in CI (e.g., `./tests/run_shell_smoke.sh`).

## Commit & Pull Request Guidelines
- Use imperative, scope-prefixed commit subjects (`watcher: handle empty clipboard`) and keep body lines ≤72 chars.
- Reference related issues in the body (`Refs #12`) and note security-impacting changes explicitly.
- Pull requests should summarize behavior changes, list test evidence, and attach screenshots or terminal captures when altering user workflows.

## Security & Configuration Tips
- Rotate Groq keys regularly and store them in your shell keyring or secret manager; never echo real values in issues.
- When capturing clipboard data for debugging, run raw samples through `_sanitize_prompt` before sharing logs to strip user data.
- Review rate limits before adding polling or concurrency—tune `POLL_INTERVAL_SECONDS` and cache size instead of spawning parallel threads.
- When adjusting toast behavior for WSL users, prefer PowerShell modules (e.g., BurntToast) and keep `_show_windows_toast` fallbacks consistent across scripts.
