#!/bin/sh
set -eu

PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PYTHON_BIN="/opt/anaconda3/bin/python"

if [ ! -x "$PYTHON_BIN" ]; then
  echo "未找到 Anaconda Python：$PYTHON_BIN"
  echo "请确认 Anaconda 已安装，或按你的实际安装位置修改 run.sh。"
  exit 1
fi

if ! "$PYTHON_BIN" - <<'PY' >/dev/null 2>&1
import tkinter
import tkinterdnd2
PY
then
  echo "当前 Anaconda 环境缺少运行依赖。"
  echo "请先执行："
  echo "  sh \"$PROJECT_DIR/setup_anaconda.sh\""
  exit 1
fi

cd "$PROJECT_DIR"
exec "$PYTHON_BIN" "$PROJECT_DIR/index.py"
