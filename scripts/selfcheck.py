#!/usr/bin/env python3
"""离线自检：不联网，验证平台识别、分享口令解析、依赖与 ffmpeg 可见性。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import core  # noqa: E402

CASES = [
    ("https://v.douyin.com/abc123/", "douyin"),
    ("https://www.douyin.com/video/7123456789012345678", "douyin"),
    ("https://b23.tv/abcdef", "bilibili"),
    ("https://www.bilibili.com/video/BV1xx411c7mD", "bilibili"),
    ("https://xhslink.com/o/abc", "xiaohongshu"),
    ("https://xhslink.cn/o/abc", "xiaohongshu"),
    ("https://www.xiaohongshu.com/explore/000000000000000000000000", "xiaohongshu"),
    ("https://weibo.com/tv/show/1034:0000000000000000", "weibo"),
    ("https://www.ixigua.com/7123456789012345678", "ixigua"),
    ("https://www.tiktok.com/@user/video/7123456789012345678", "tiktok"),
    ("https://youtu.be/dQw4w9WgXcQ", "youtube"),
    ("https://example.com/video/1", "generic"),
]

failures: list[str] = []

print(f"插件目录: {ROOT}")
print(f"下载目录: {core.DOWNLOAD_ROOT}")
print(f"借用浏览器: {core.BROWSER_COOKIES}")

print("\n[1] 平台识别")
for url, expected in CASES:
    got = core.detect_platform(url)
    mark = "ok " if got == expected else "FAIL"
    if got != expected:
        failures.append(f"detect_platform({url}) = {got}, 期望 {expected}")
    print(f"  {mark} {expected:<12} {url[:58]}")

print("\n[2] 分享口令解析")
SAMPLE = "7.43 复制打开抖音，看看 #AI 沙龙 https://v.douyin.com/abc123/ 复制此链接"
try:
    got = core.extract_url(SAMPLE)
    ok = got == "https://v.douyin.com/abc123/"
    print(f"  {'ok ' if ok else 'FAIL'} 抠出: {got}")
    if not ok:
        failures.append(f"extract_url 结果不符: {got}")
except Exception as exc:  # noqa: BLE001
    failures.append(f"extract_url 抛异常: {exc}")
    print(f"  FAIL {exc}")

print("\n[3] 依赖")
checks = [
    ("venv python", core.VENV_PY.is_file()),
    ("yt-dlp", core.YTDLP.is_file()),
    ("douyin_fetch.py", core.DOUYIN_SCRIPT.is_file()),
    ("page_fetch.py", core.PAGE_SCRIPT.is_file()),
]
for name, ok in checks:
    print(f"  {'ok ' if ok else 'FAIL'} {name}")
    if not ok:
        failures.append(f"缺少 {name}")

ffdir = core._ffmpeg_dir()
if ffdir:
    print(f"  ok  ffmpeg ({ffdir})")
else:
    print("  warn 没找到 ffmpeg：B 站等 DASH 站点无法合并音视频")

print("\n[4] 第三方签名组件")
abogus = ROOT / "vendors" / "douyin" / "abogus.py"
print(f"  {'已存在（本地）' if abogus.is_file() else '未下载（首次跑抖音通道时按需获取）'}")

print()
if failures:
    print(f"自检失败 {len(failures)} 项：")
    for item in failures:
        print(f"  - {item}")
    raise SystemExit(1)
print("自检通过（离线，未发起任何网络请求）")
