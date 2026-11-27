#!/usr/bin/env python3
"""小红书 / 快手 免密解析：拿页面 HTML 里的视频直链，下载到本地。

用法:
    python page_fetch.py <xiaohongshu|kuaishou> <url> <outdir>

成功时 stdout 最后一行输出 JSON：{title, media, duration_sec}，其余日志走 stderr。
失败时退出码非 0，原因写 stderr。
"""
from __future__ import annotations

import html as html_lib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

import httpx

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": UA,
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _meta(html: str, prop: str) -> str | None:
    match = re.search(
        rf'<meta[^>]+(?:name|property)=["\']{re.escape(prop)}["\'][^>]+content=["\']([^"\']+)["\']',
        html,
        re.I,
    )
    return html_lib.unescape(match.group(1)) if match else None


def _title(html: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if not match:
        return ""
    return re.sub(r"\s+", " ", html_lib.unescape(match.group(1))).strip()[:120]


def _save(url: str, outdir: Path, referer: str) -> Path:
    target = outdir / "media_p01.mp4"
    headers = {"User-Agent": UA, "Referer": referer}
    log(f"downloading {url[:120]}")
    with httpx.stream("GET", url, headers=headers, follow_redirects=True, timeout=120) as resp:
        resp.raise_for_status()
        with target.open("wb") as fh:
            for chunk in resp.iter_bytes(65536):
                fh.write(chunk)
    if target.stat().st_size == 0:
        raise RuntimeError("下载到 0 字节文件")
    return target


def resolve_xiaohongshu(url: str) -> tuple[str, str | None]:
    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=30) as client:
        resp = client.get(url)
        resp.raise_for_status()
        page = resp.text
        final_url = str(resp.url)

    if "/404" in final_url or "/login" in final_url:
        raise RuntimeError("小红书返回 404/登录页（匿名访问被风控拦截，或笔记已失效）")

    title = _meta(page, "og:title") or _title(page)
    video = _meta(page, "og:video") or _meta(page, "og:video:url")

    # 优先无水印：originVideoKey → sns-video-bd 直链
    match = re.search(r'"originVideoKey"\s*:\s*"([^"]+)"', page)
    if match:
        key = json.loads(f'"{match.group(1)}"')  # 处理 \u002F
        video = "https://sns-video-bd.xhscdn.com/" + key.lstrip("/")
        log("using originVideoKey (no watermark)")

    if not video:
        raise RuntimeError("页面里没有找到视频地址（可能是图文笔记，或结构已变）")
    return title, video


def resolve_kuaishou(url: str) -> tuple[str, str | None]:
    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=30) as client:
        resp = client.get(url)
        resp.raise_for_status()
        page = resp.text
        final_url = str(resp.url)

    title = _meta(page, "og:title") or _title(page)
    video = _meta(page, "og:video") or _meta(page, "og:video:url")

    if not video:
        for pattern in (
            r'"photoUrl"\s*:\s*"(https:[^"]+?\.mp4[^"]*)"',
            r'"srcNoMark"\s*:\s*"(https:[^"]+?\.mp4[^"]*)"',
            r'"mainMvUrls"\s*:\s*\[\s*\{\s*"url"\s*:\s*"(https:[^"]+)"',
            r'"playUrl"\s*:\s*"(https:[^"]+?\.mp4[^"]*)"',
        ):
            match = re.search(pattern, page)
            if match:
                video = json.loads(f'"{match.group(1)}"') if "\\u" in match.group(1) else match.group(1)
                break

    if not video:
        raise RuntimeError("快手页面里没有找到视频直链（可能需要登录态或页面结构已变）")
    if video.startswith("//"):
        video = "https:" + video
    video = urljoin(final_url, video)
    return title, video


RESOLVERS = {"xiaohongshu": resolve_xiaohongshu, "kuaishou": resolve_kuaishou}


def load_browser_cookies(domain: str, browser: str = "chrome") -> dict[str, str]:
    """从本机浏览器读该域名的 cookie。读不到就返回空 dict（匿名请求继续跑）。"""
    try:
        import browser_cookie3
    except ImportError:
        log("browser-cookie3 未安装，跳过浏览器 cookie")
        return {}
    try:
        jar = getattr(browser_cookie3, browser, browser_cookie3.chrome)(domain_name=domain)
        cookies = {cookie.name: cookie.value for cookie in jar}
        log(f"browser cookies({browser},{domain}): {len(cookies)} 条")
        return cookies
    except Exception as exc:  # noqa: BLE001 — 读 cookie 失败不该阻断匿名路径
        log(f"读取浏览器 cookie 失败：{exc}")
        return {}


def apply_cookies(browser: str | None) -> None:
    if not browser:
        return
    hosts = {"xiaohongshu": "xiaohongshu.com", "kuaishou": "kuaishou.com"}
    domain = hosts.get(PLATFORM)
    if not domain:
        return
    cookies = load_browser_cookies(domain, browser)
    if cookies:
        HEADERS["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())


PLATFORM = ""


def main() -> int:
    global PLATFORM
    args = sys.argv[1:]
    browser = None
    if "--browser-cookies" in args:
        idx = args.index("--browser-cookies")
        browser = args[idx + 1]
        del args[idx:idx + 2]
    if len(args) < 3:
        log("usage: page_fetch.py <xiaohongshu|kuaishou> <url> <outdir> [--browser-cookies chrome]")
        return 2
    PLATFORM, url, outdir = args[0], args[1], Path(args[2])
    outdir.mkdir(parents=True, exist_ok=True)

    resolver = RESOLVERS.get(PLATFORM)
    if resolver is None:
        log(f"unsupported platform: {PLATFORM}")
        return 2

    apply_cookies(browser)

    try:
        title, video = resolver(url)
        media = _save(video, outdir, referer=url)
    except Exception as exc:  # noqa: BLE001
        log(f"{PLATFORM} 解析失败：{exc}")
        return 1

    print(json.dumps({
        "title": title,
        "media": str(media),
        "duration_sec": None,
        "source_url": video,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
