#!/usr/bin/env bash
# 建插件自己的虚拟环境并安装依赖。
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON_BIN="${PYTHON:-python3}"
DEPS=(yt-dlp gmssl httpx brotli browser-cookie3)

if command -v uv >/dev/null 2>&1; then
  echo "==> 用 uv 建 venv（Python 3.12，不依赖系统 python 版本）"
  uv venv --python 3.12 .venv
  uv pip install --python .venv/bin/python "${DEPS[@]}"
else
  echo "==> 检查系统 Python"
  "$PYTHON_BIN" -c 'import sys; assert sys.version_info >= (3, 10), "需要 Python 3.10+（或先装 uv）"; print(sys.version.split()[0])'
  echo "==> 用 venv + pip 建环境"
  "$PYTHON_BIN" -m venv .venv
  .venv/bin/python -m pip install --upgrade pip >/dev/null
  .venv/bin/python -m pip install "${DEPS[@]}"
fi

echo "==> 检查 ffmpeg（B 站等 DASH 站点合并音视频必需）"
if command -v ffmpeg >/dev/null 2>&1; then
  ffmpeg -version | head -1
else
  echo "!! 没找到 ffmpeg。macOS: brew install ffmpeg；Debian/Ubuntu: sudo apt install ffmpeg" >&2
  echo "!! 不装也能跑抖音/微博，但 B 站会把音视频分成两个残片。" >&2
fi

echo "==> 离线自检"
.venv/bin/python scripts/selfcheck.py

cat <<'EOF'

安装完成。下一步：

  hermes plugins enable video-fetch

装到某个 profile（profile 之间不共享插件）：

  ln -sfn "$PWD" ~/.hermes/profiles/<profile>/plugins/video-fetch
  hermes -p <profile> plugins enable video-fetch

注意：工具 schema 在下一次会话才生效。
EOF
