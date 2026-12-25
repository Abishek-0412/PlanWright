#!/usr/bin/env bash
# Starts Planwright at http://127.0.0.1:8010, with the local model server if it is needed.
set -euo pipefail
cd "$(dirname "$0")"

provider=ollama
[ -f backend/.env ] && provider=$(sed -n 's/^PLANWRIGHT_MODEL_PROVIDER=//p' backend/.env | tail -1)
if [ "${provider:-ollama}" = ollama ] && ! curl -fs -o /dev/null http://127.0.0.1:11434/api/version; then
  ollama=$(command -v ollama || echo "$PWD/.local/ollama/bin/ollama")
  if [ ! -x "$ollama" ]; then
    echo "Ollama is missing. See 'Set up' in README.md." >&2
    exit 1
  fi
  # Only the bundled copy keeps its models here; an installed Ollama uses its own folder.
  [ "$ollama" = "$PWD/.local/ollama/bin/ollama" ] && export OLLAMA_MODELS="$PWD/.local/models"
  # Four at once matches parallel_calls in core/config.py.
  OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NUM_PARALLEL=4 "$ollama" serve >.local/ollama.log 2>&1 &
  trap 'kill %1' EXIT
fi

[ -d frontend/node_modules ] || npm --prefix frontend ci
[ -d frontend/dist ] || npm --prefix frontend run build
cd backend
uv run planwright
