#!/usr/bin/env bash
# Launch the Kahoot clipboard watcher with a single command.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -f "${ROOT_DIR}/export_env.sh" ]]; then
  # shellcheck source=export_env.sh
  source "${ROOT_DIR}/export_env.sh"
fi

if [[ -d "${ROOT_DIR}/.venv" ]]; then
  # Activate existing virtual environment for dependencies.
  # shellcheck disable=SC1090
  source "${ROOT_DIR}/.venv/bin/activate"
fi

exec python3 "${ROOT_DIR}/clipboard_watcher.py"
