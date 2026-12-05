#!/usr/bin/env bash
# Rerun one model on every task, then grade everything in results/.
# Usage: OPENAI_API_KEY=... scripts/reproduce_results.sh MODEL BASE_URL
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/run_tasks.py --model "$1" --base-url "$2"
python3 scripts/run_grader.py
