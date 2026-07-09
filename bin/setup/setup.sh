#!/bin/bash -eu
# Runs all setup scripts in this directory, except itself, in sorted order.

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

for script in "$SCRIPT_DIR"/*.sh; do
  [[ -e "$script" ]] || continue
  [[ "$(basename "$script")" == "setup.sh" ]] && continue
  echo "==> Running $(basename "$script")"
  "$script"
  echo ""
done

echo "Setup complete."
