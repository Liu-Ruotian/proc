#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Do not pass EXTRACT_TOP_K. This keeps all nodes that pass pointv3 scoring.
bash "$SCRIPT_DIR/run_point_extract.sh" \
  "/data/trustai/lrt/benchmark/suites/airport/tasks/airport_t01/docs/graph/graph.jsonl" \
  10 50 3 3 3
