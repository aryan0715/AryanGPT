#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
[[ "$(uname -sm)" == "Darwin arm64" ]] || { echo "Use native arm64 macOS."; exit 1; }
mkdir -p .tools data
if [[ ! -x .tools/bin/uv ]]; then
  python3 -m pip install --target .tools uv==0.14.0
fi
[[ -x .venv/bin/python ]] || .tools/bin/uv venv --python 3.11 .venv
.tools/bin/uv pip sync requirements.txt
if [[ ! -x .tools/node/bin/node ]]; then
  (
    cd .tools
    name=node-v24.14.0-darwin-arm64.tar.gz
    url=https://nodejs.org/dist/v24.14.0
    curl -fsSLO --retry 3 "$url/$name"
    curl -fsSL --retry 3 "$url/SHASUMS256.txt" | grep " $name$" | shasum -a 256 -c -
    mkdir -p node
    tar -xzf "$name" -C node --strip-components=1
  )
fi
if [[ ! -x .tools/ollama/ollama ]]; then
  mkdir -p .tools/ollama
  curl -fLsS --retry 3 https://github.com/ollama/ollama/releases/download/v0.40.25/ollama-darwin.tgz -o .tools/ollama.tgz
  echo "156f23311c9c6fe4c103f9f8dcbb9333856993d670991ab77205cfe23eadd988  .tools/ollama.tgz" | shasum -a 256 -c -
  tar -xzf .tools/ollama.tgz -C .tools/ollama
fi
export PATH="$PWD/.tools/node/bin:$PATH"
(cd web && npm ci && npm run build)
echo "Ready. Run ./scripts/models.sh to fetch weights."
