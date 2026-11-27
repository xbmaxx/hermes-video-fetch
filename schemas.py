"""video-fetch 插件 — 工具 schema。"""

VIDEO_FETCH_SCHEMA = {
    "name": "video_fetch",
    "description": (
        "Fetch/download a short-video file locally without login (video download, video fetch, douyin, "
        "bilibili, xiaohongshu, weibo, kuaishou, ixigua, tiktok, youtube). "
        "免登录把短视频链接取回本地 mp4；返回本地路径与 MEDIA 标签，可在回复中直接投递给微信/飞书。"
        "支持抖音、B站、小红书、微博、西瓜视频、TikTok、快手；其他站点走 yt-dlp 通用通道。"
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "视频链接，或整段分享口令（含 v.douyin.com / xhslink.com 等短链的文案也可以）。",
            },
            "platform": {
                "type": "string",
                "enum": [
                    "auto", "douyin", "bilibili", "xiaohongshu",
                    "kuaishou", "weibo", "ixigua", "tiktok", "youtube",
                ],
                "description": "平台。默认 auto 按域名识别，识别不出走通用 yt-dlp。",
            },
            "quality": {
                "type": "string",
                "enum": ["best", "1080", "720", "480"],
                "description": "清晰度上限。默认 best（平台免登录能给到的最高）。",
            },
            "audio_only": {
                "type": "boolean",
                "description": "只要音频（m4a/mp3），用于转写。默认 false 取完整视频。",
            },
        },
        "required": ["url"],
    },
}

SCHEMAS = {VIDEO_FETCH_SCHEMA["name"]: VIDEO_FETCH_SCHEMA}
