#!/bin/bash
# 生成独立分身图标及三开入口；只迁移已退出的分身程序，不修改聊天容器。
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
exec python3 -B "$SCRIPT_DIR/clone_launchers.py"
