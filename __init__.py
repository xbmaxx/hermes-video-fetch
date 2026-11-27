"""video-fetch 插件入口：注册 video_fetch 工具。

实现放在 core.py（只用标准库），通过 importlib 以私有模块名加载，
避免和其他插件的同名模块在 sys.modules 里互相覆盖。
"""
from __future__ import annotations

import importlib.util
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

TOOLSET = "video_fetch"
_PLUGIN_DIR = Path(__file__).resolve().parent


def _load_local(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, _PLUGIN_DIR / filename)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载 {filename}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_core = _load_local("video_fetch_core", "core.py")
_schemas = _load_local("video_fetch_schemas", "schemas.py")


def handle_video_fetch(args: dict, **kwargs) -> str:
    result = _core.fetch(
        url_or_text=str(args.get("url") or ""),
        platform=str(args.get("platform") or "auto"),
        quality=str(args.get("quality") or "best"),
        audio_only=bool(args.get("audio_only") or False),
    )
    return json.dumps(result, ensure_ascii=False)


def register(ctx) -> None:
    schema = _schemas.VIDEO_FETCH_SCHEMA
    ctx.register_tool(
        name=schema["name"],
        toolset=TOOLSET,
        schema=schema,
        handler=handle_video_fetch,
        description=schema.get("description", ""),
        emoji="🎞️",
    )
    logger.info("video-fetch plugin registered: video_fetch (toolset=%s)", TOOLSET)
