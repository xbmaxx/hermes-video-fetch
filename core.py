"""video-fetch 核心：平台识别 → 下载 → 统一结果。

只依赖标准库；所有网络/解析工作交给插件自己的 .venv 子进程，避免污染 Hermes 运行时。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

PLUGIN_DIR = Path(__file__).resolve().parent
VENV_PY = PLUGIN_DIR / ".venv" / "bin" / "python"
YTDLP = PLUGIN_DIR / ".venv" / "bin" / "yt-dlp"
DOUYIN_SCRIPT = PLUGIN_DIR / "vendors" / "douyin" / "douyin_fetch.py"
PAGE_SCRIPT = PLUGIN_DIR / "vendors" / "page_fetch.py"

DEFAULT_DOWNLOAD_ROOT = Path.home() / "Downloads" / "hermes-video-fetch"
DOWNLOAD_ROOT = Path(os.environ.get("VIDEO_FETCH_DIR") or DEFAULT_DOWNLOAD_ROOT).expanduser()
# 借用哪个浏览器的登录态（小红书/快手风控兜底）。chrome | safari | edge | firefox
BROWSER_COOKIES = (os.environ.get("VIDEO_FETCH_BROWSER") or "chrome").strip() or "chrome"

TIMEOUT_SECONDS = 600

# 域名 → 平台。顺序有意义：先匹配更具体的域。
SIGNATURES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("douyin", ("douyin.com", "iesdouyin.com")),
    ("bilibili", ("bilibili.com", "b23.tv")),
    ("xiaohongshu", ("xiaohongshu.com", "xhslink.com", "xhslink.cn", "rednote.com")),
    ("kuaishou", ("kuaishou.com", "chenzhongtech.com", "kwai.com", "gifshow.com")),
    ("weibo", ("weibo.com", "weibo.cn")),
    ("ixigua", ("ixigua.com",)),
    ("tiktok", ("tiktok.com",)),
    ("youtube", ("youtube.com", "youtu.be")),
)

URL_RE = re.compile(r"https?://[^\s\"'<>，。！？、）】]+")
HTML_PLATFORMS = {"xiaohongshu", "kuaishou"}

QUALITY_FILTERS = {
    "best": "bv*+ba/b",
    "1080": "bv*[height<=1080]+ba/b[height<=1080]",
    "720": "bv*[height<=720]+ba/b[height<=720]",
    "480": "bv*[height<=480]+ba/b[height<=480]",
}


def extract_url(text: str) -> str:
    """从分享口令里抠出第一条链接；本身就是链接时原样返回。"""
    text = (text or "").strip()
    match = URL_RE.search(text)
    if not match:
        raise ValueError("没找到 http(s) 链接，请发视频链接或整段分享口令")
    return match.group(0).rstrip(")，。】")


def detect_platform(url: str, override: str = "auto") -> str:
    if override and override != "auto":
        return override
    low = url.lower()
    for platform, domains in SIGNATURES:
        if any(domain in low for domain in domains):
            return platform
    return "generic"


def _ffmpeg_dir() -> str | None:
    """ffmpeg 所在目录：服务和守护进程环境的 PATH 常常不含包管理器目录，必须显式找。"""
    for candidate in ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"):
        if (Path(candidate) / "ffmpeg").exists():
            return candidate
    found = shutil.which("ffmpeg")
    return str(Path(found).parent) if found else None


def _run(cmd: list[str], timeout: int = TIMEOUT_SECONDS) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    ffdir = _ffmpeg_dir()
    if ffdir:
        env["PATH"] = ffdir + os.pathsep + env.get("PATH", "")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)


def _unique_outdir(platform: str) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    outdir = DOWNLOAD_ROOT / f"{stamp}-{platform}"
    outdir.mkdir(parents=True, exist_ok=True)
    return outdir


def _finalize(platform: str, path: Path, meta: dict[str, Any]) -> dict[str, Any]:
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(f"下载结果不存在或为空：{path}")
    size_mb = round(path.stat().st_size / 1024 / 1024, 2)
    return {
        "ok": True,
        "platform": platform,
        "title": (meta.get("title") or "").strip(),
        "uploader": (meta.get("uploader") or meta.get("owner") or "").strip(),
        "duration_sec": meta.get("duration_sec"),
        "path": str(path),
        "size_mb": size_mb,
        "media_tag": f"MEDIA:{path}",
    }


def _last_json(text: str) -> dict[str, Any] | None:
    for line in reversed((text or "").strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return None


def _tail_error(proc: subprocess.CompletedProcess, fallback: str) -> str:
    """只取子进程 stderr 最后一条有内容的行，避免把调试日志整段塞进工具结果。"""
    lines = [ln.strip() for ln in (proc.stderr or "").splitlines() if ln.strip()]
    return (lines[-1] if lines else (proc.stdout or fallback).strip())[-300:]


def download_douyin(url: str, outdir: Path) -> dict[str, Any]:
    proc = _run([str(VENV_PY), str(DOUYIN_SCRIPT), url, str(outdir)])
    meta = _last_json(proc.stdout)
    if proc.returncode != 0 or not meta:
        raise RuntimeError(_tail_error(proc, "抖音下载失败"))
    media = Path(meta.get("media") or "")
    if not media.is_absolute():
        media = outdir / media
    return _finalize("douyin", media, meta)


def download_html_platform(platform: str, url: str, outdir: Path, browser_cookies: str | None = None) -> dict[str, Any]:
    cmd = [str(VENV_PY), str(PAGE_SCRIPT), platform, url, str(outdir)]
    if browser_cookies:
        cmd += ["--browser-cookies", browser_cookies]
    proc = _run(cmd)
    meta = _last_json(proc.stdout)
    if proc.returncode != 0 or not meta:
        raise RuntimeError(_tail_error(proc, f"{platform} 解析失败"))
    media = Path(meta.get("media") or "")
    if not media.is_absolute():
        media = outdir / media
    return _finalize(platform, media, meta)


def download_ytdlp(url: str, outdir: Path, quality: str = "best", audio_only: bool = False,
                   cookies_from_browser: str | None = None) -> dict[str, Any]:
    if not YTDLP.is_file():
        raise RuntimeError(f"yt-dlp 不在插件环境里：{YTDLP}")

    template = str(outdir / "%(title).60s-%(id)s.%(ext)s")
    printer = "--print=after_move:%(title)s\x1f%(uploader)s\x1f%(duration)s\x1f%(filepath)s"
    base = [str(YTDLP), "--no-warnings", "--no-playlist", "-o", template, printer]
    if cookies_from_browser:
        base += ["--cookies-from-browser", cookies_from_browser]
    ffdir = _ffmpeg_dir()
    if ffdir:
        base += ["--ffmpeg-location", ffdir]

    if audio_only:
        attempts = [["-f", "ba/b", "-x", "--audio-format", "m4a"]]
    else:
        fmt = QUALITY_FILTERS.get(quality, QUALITY_FILTERS["best"])
        attempts = [["-f", fmt], ["-f", "b[ext=mp4]/b"]]

    last_error = "yt-dlp 下载失败"
    for extra in attempts:
        proc = _run(base + extra + [url])
        if proc.returncode != 0:
            last_error = _tail_error(proc, last_error)
            continue
        line = next(
            (ln for ln in reversed((proc.stdout or "").splitlines()) if "\x1f" in ln),
            "",
        )
        if not line:
            last_error = "yt-dlp 没有返回文件路径"
            continue
        title, uploader, duration, filepath = (line.split("\x1f") + ["", "", "", ""])[:4]
        target = Path(filepath)
        if not target.is_file():
            leftovers = sorted(p.name for p in outdir.iterdir() if p.is_file())
            raise RuntimeError(
                "yt-dlp 没产出合并后的文件（ffmpeg 缺失或合并失败）；目录里剩："
                + ", ".join(leftovers[:4])
            )
        try:
            duration_sec = int(float(duration)) if duration else None
        except ValueError:
            duration_sec = None
        return _finalize(
            "",
            Path(filepath),
            {"title": title, "uploader": uploader, "duration_sec": duration_sec},
        )
    raise RuntimeError(last_error)


def fetch(url_or_text: str, platform: str = "auto", quality: str = "best", audio_only: bool = False) -> dict[str, Any]:
    """主入口：返回统一结果 dict（永不抛异常）。"""
    try:
        url = extract_url(url_or_text)
    except ValueError as exc:
        return {"ok": False, "error": str(exc), "hint": "把 App 里『分享 → 复制链接』的整段文案发来即可。"}

    resolved = detect_platform(url, platform)
    outdir = _unique_outdir(resolved or "generic")

    try:
        if resolved == "douyin":
            return download_douyin(url, outdir)
        if resolved in HTML_PLATFORMS:
            errors: list[str] = []
            for browser in (None, BROWSER_COOKIES):
                try:
                    return download_html_platform(resolved, url, outdir, browser)
                except Exception as exc:  # 匿名被风控 → 用本机浏览器登录态再试
                    errors.append(str(exc))
            if resolved == "xiaohongshu" and YTDLP.is_file():
                try:
                    result = download_ytdlp(url, outdir, quality, audio_only, BROWSER_COOKIES)
                    result["platform"] = resolved
                    return result
                except Exception as exc:
                    errors.append(str(exc))
            raise RuntimeError("；".join(e[-200:] for e in errors if e))
        result = download_ytdlp(url, outdir, quality, audio_only)
        result["platform"] = resolved if resolved != "generic" else "yt-dlp"
        return result
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "platform": resolved,
            "error": f"下载超时（>{TIMEOUT_SECONDS}s），视频可能过大或网络卡住。",
            "hint": "稍后重试，或换清晰度 720。",
        }
    except Exception as exc:  # noqa: BLE001 — 工具必须返回结构化错误，不能把异常抛回模型循环
        return {
            "ok": False,
            "platform": resolved,
            "error": str(exc)[-500:],
            "hint": _hint_for(resolved),
        }


def _hint_for(platform: str) -> str:
    if platform == "kuaishou":
        return "快手没有公开免密接口（需要 did + sig3 签名），当前取不到；可让对方改发抖音/B站/微博版本。"
    if platform == "xiaohongshu":
        return (
            f"小红书匿名访问常被风控。在 {BROWSER_COOKIES} 里登录过小红书会自动借用登录态"
            "（可用 VIDEO_FETCH_BROWSER 换浏览器）；否则先在该浏览器打开一次小红书再重试。"
        )
    if platform == "douyin":
        return "若报签名错误，说明抖音升级了签名算法；签名组件首次运行会自动获取，必要时更新到最新版。"
    if platform == "bilibili":
        return "B 站免登录最高 1080P；高码率/大会员内容需要 cookie。"
    return "贴 App 分享出来的完整链接再试；私密/已删除内容取不到。"


def cleanup_old(keep_days: int = 7) -> int:
    """删除超过 keep_days 的下载目录，返回删除数量。"""
    if not DOWNLOAD_ROOT.is_dir():
        return 0
    cutoff = time.time() - keep_days * 86400
    removed = 0
    for entry in DOWNLOAD_ROOT.iterdir():
        try:
            if entry.is_dir() and entry.stat().st_mtime < cutoff:
                shutil.rmtree(entry, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    return removed
