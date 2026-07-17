CUDA_VISIBLE_DEVICES=3 \
VLLM_USE_DEEP_GEMM=0 \
vllm serve /data/trustai_16t/lrt_data/LLM/Qwen3.5-27B \
  --served-model-name qwen3-27b \
  --host 127.0.0.1 \
  --port 8008 \
  --dtype float16 \
  --max-model-len 32768 \
  --gpu-memory-utilization 0.7 \
  --max-num-seqs 512

nohup env \
CUDA_VISIBLE_DEVICES=3 \
VLLM_USE_DEEP_GEMM=0 \
vllm serve /data/trustai_16t/lrt_data/LLM/Qwen3.5-27B \
  --served-model-name qwen3-27b \
  --host 127.0.0.1 \
  --port 8008 \
  --dtype float16 \
  --max-model-len 32768 \
> qwen3-27b-vllm.log 2>&1 &

nohup env CUDA_VISIBLE_DEVICES=3 VLLM_USE_DEEP_GEMM=0 vllm serve /data/trustai_16t/lrt_data/LLM/qwen3-27b --served-model-name qwen3-27b --host 127.0.0.1 --port 8008 --dtype float16 --max-model-len 32768 --gpu-memory-utilization 0.7 --max-num-seqs 512 > vllm_8008.log 2>&1 &
CUDA_VISIBLE_DEVICES=3 \
VLLM_USE_DEEP_GEMM=0 \
vllm serve /data/trustai_16t/lrt_data/LLM/Qwen3.5-27B \
  --served-model-name qwen3-27b \
  --host 127.0.0.1 \
  --port 8008 \
  --dtype float16 
#   #!/usr/bin/env bash
# set -euo pipefail