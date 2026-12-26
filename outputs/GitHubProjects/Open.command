#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if [ -x "$HOME/.github-projects/venv/bin/python" ]; then
  exec "$HOME/.github-projects/venv/bin/python" projects.py
fi
exec python3 projects.py
