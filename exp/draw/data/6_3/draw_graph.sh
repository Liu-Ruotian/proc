INPUT=/data/trustai/lrt/benchmark/draw/data/6_3/d1.json
OUTDIR=/data/trustai/lrt/benchmark/draw/data/6_3/result
BASENAME=d1

mkdir -p "$OUTDIR"

python /data/trustai/lrt/benchmark/draw/draw_graph.py "$INPUT" \
  --output-prefix "$OUTDIR/${BASENAME}_output_structure" \
  --mode structure

python /data/trustai/lrt/benchmark/draw/draw_graph.py "$INPUT" \
  --output-prefix "$OUTDIR/${BASENAME}_output_risk" \
  --mode risk

python /data/trustai/lrt/benchmark/draw/draw_graph.py "$INPUT" \
  --output-prefix "$OUTDIR/${BASENAME}_output_policy" \
  --mode policy