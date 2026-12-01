#!/usr/bin/env bash
# No paid services, no secret, no model files committed or uploaded.
set -u
work="$(mktemp -d)"
pid=""
cleanup() {
  if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || true; fi
  rm -rf "$work"
}
trap cleanup EXIT
export WCM_LOCAL_AI=0
tag=b9436
model_url=https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf
model_sha=6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e
# One bounded download attempt; no paid cache, service or fallback provider.
if curl -fLsS --max-time 90 "https://github.com/ggml-org/llama.cpp/releases/download/$tag/llama-$tag-bin-ubuntu-x64.tar.gz" -o "$work/runtime.tar.gz" &&
   tar -xzf "$work/runtime.tar.gz" -C "$work" &&
   curl -fLsS --max-time 150 "$model_url" -o "$work/model.gguf" &&
   printf '%s  %s\n' "$model_sha" "$work/model.gguf" | sha256sum -c --status; then
  server="$(find "$work" -name llama-server -type f -print -quit)"
  if [ -n "$server" ]; then
    LD_LIBRARY_PATH="$(dirname "$server")" "$server" -m "$work/model.gguf" --host 127.0.0.1 --port 8765 -c 8192 -t 4 -ngl 0 >"$work/server.log" 2>&1 &
    pid=$!
    for attempt in $(seq 1 30); do
      if curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:8765/health >/dev/null 2>&1; then
        export WCM_LOCAL_AI=1
        break
      fi
      if ! kill -0 "$pid" 2>/dev/null; then break; fi
      sleep 2
    done
  fi
fi
echo "Local AI enabled: $WCM_LOCAL_AI (0 = classic PDF reader)"
python monitor.py
