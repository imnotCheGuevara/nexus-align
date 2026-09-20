#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -x .venv/bin/python ]; then
  echo '请先使用 Python 3.10+ 创建 .venv，并安装 requirements.txt。'
  exit 1
fi
export HOST="${HOST:-127.0.0.1}"
export PORT="${PORT:-8766}"
export NEXUS_STORE="${NEXUS_STORE:-.nexus-runs/ui-validation}"
echo "Nexus Align: http://$HOST:$PORT/"
exec .venv/bin/python -m app.web_demo
