#!/usr/bin/env python3
"""命令行入口：不经过 Hermes，直接取一条视频。

用法:
    .venv/bin/python fetch_cli.py "<链接或分享口令>"
    .venv/bin/python fetch_cli.py "<链接>" --quality 720

成功时最后一行打印 MEDIA:<本地路径>；失败打印 JSON 并返回非 0。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import core  # noqa: E402


def main() -> int:
    args = [a for a in sys.argv[1:]]
    quality = "best"
    if "--quality" in args:
        idx = args.index("--quality")
        quality = args[idx + 1]
        del args[idx:idx + 2]
    if not args:
        print(__doc__)
        return 2

    result = core.fetch(args[0], quality=quality)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result.get("ok"):
        print(f"\nMEDIA:{result['path']}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
