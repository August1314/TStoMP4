#!/bin/sh
set -eu

PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PYTHON_BIN="/opt/anaconda3/bin/python"

if [ ! -x "$PYTHON_BIN" ]; then
  echo "未找到 Anaconda Python：$PYTHON_BIN"
  echo "请确认 Anaconda 已安装，或按你的实际安装位置修改 setup_anaconda.sh。"
  exit 1
fi

cd "$PROJECT_DIR"
"$PYTHON_BIN" -m pip install -r requirements.txt

echo "依赖安装完成。现在可以运行："
echo "  sh \"$PROJECT_DIR/run.sh\""
