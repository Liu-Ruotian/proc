#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 GRAPH_PATH [MIN_SCORE=10] [TOP_K_MD=50] [DOWNSTREAM_DEPTH=3] [EXTRACT_TOP_K=] [EXTRACT_MAX_DEPTH=2]" >&2
  exit 2
fi

GRAPH_PATH="$1"
MIN_SCORE="${2:-10}"
TOP_K_MD="${3:-50}"
DOWNSTREAM_DEPTH="${4:-3}"
EXTRACT_TOP_K="${5:-}"
EXTRACT_MAX_DEPTH="${6:-2}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
POINT_SCRIPT="${POINT_SCRIPT:-$SCRIPT_DIR/pointv3_fixed.py}"
EXTRACT_SCRIPT="${EXTRACT_SCRIPT:-$SCRIPT_DIR/extract_node_fields_fixed.py}"
[[ -f "$POINT_SCRIPT" ]] || POINT_SCRIPT="$SCRIPT_DIR/pointv3.py"
[[ -f "$EXTRACT_SCRIPT" ]] || EXTRACT_SCRIPT="$SCRIPT_DIR/extract_node_fields.py"
OUT_DIR="${OUT_DIR:-$(dirname "$GRAPH_PATH")/risk_nodes}"

mkdir -p "$OUT_DIR"

python "$POINT_SCRIPT" \
  --input "$GRAPH_PATH" \
  --output_dir "$OUT_DIR" \
  --min_score "$MIN_SCORE" \
  --top_k_md "$TOP_K_MD" \
  --downstream_depth "$DOWNSTREAM_DEPTH"

extract_args=("$OUT_DIR/inducible_risk_nodes.json" -o "$OUT_DIR/extracted_nodes.json" --max-depth "$EXTRACT_MAX_DEPTH")
if [[ -n "$EXTRACT_TOP_K" ]]; then
  extract_args+=(--top-k "$EXTRACT_TOP_K")
fi

python "$EXTRACT_SCRIPT" "${extract_args[@]}"

echo "[OK] extracted: $OUT_DIR/extracted_nodes.json"
