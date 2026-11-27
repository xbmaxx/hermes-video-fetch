# hermes-video-fetch

一个 Hermes 插件：**在微信 / 飞书里丢一条短视频链接，机器人直接把视频文件发回来。**

给 Hermes Agent 注册一个 `video_fetch` 工具，把公开短视频链接取回成本地 mp4，返回 `MEDIA:` 标签，由 Hermes 的消息网关投递成聊天里的原生视频消息。适合「朋友发来一条视频，我想存下来」这种一次性、单条的交接场景。

> English: a Hermes plugin that turns a short-video URL sent in WeChat/Feishu into a video file sent back by the bot. Personal, single-item use only — see [DISCLAIMER.md](DISCLAIMER.md).

---

## 它解决什么问题

```
微信里发一条链接
      ↓
Hermes 收到消息 → 命中 skill → 调用 video_fetch(url)
      ↓
本地下载 mp4（不经过任何第三方服务器）
      ↓
工具返回 MEDIA:/path/to/video.mp4
      ↓
Hermes 网关把文件投递成微信视频消息
```

全程在本机完成：没有云端解析服务、没有 API key、没有中转服务器、内容不上传。

## 支持平台

| 平台 | 通道 | 是否需要登录 | 实测状态 |
|---|---|---|---|
| 抖音 | 游客态接口（ttwid + a_bogus 签名） | 不需要 | ✅ 15MB / 170MB 通过 |
| B 站 | yt-dlp | 不需要（1080P 上限） | ✅ 111MB 通过 |
| 微博 | yt-dlp | 不需要 | ✅ 11MB 通过 |
| 西瓜视频 | yt-dlp | 不需要 | 路由就绪，未逐条实测 |
| TikTok | yt-dlp | 不需要（需网络可达） | 路由就绪，未逐条实测 |
| YouTube | yt-dlp | 大部分不需要 | 路由就绪，未逐条实测 |
| 小红书 | 页面解析 + 借用本机浏览器登录态 | 匿名常被风控 | ⚠️ 需本机浏览器登录过小红书 |
| **快手** | — | — | ❌ 无公开免密接口，明确报不支持 |

「不需要登录」指不需要你在工具里输入账号密码；抖音走的是游客身份接口，不读取你的账号 cookie。

## 安装

要求：Python 3.10+、`ffmpeg`（B 站等 DASH 站点合并音视频用）、已装好的 Hermes。

```bash
git clone https://github.com/xbmaxx/hermes-video-fetch.git
cd hermes-video-fetch

# 1) 建插件自己的虚拟环境（不污染 Hermes 运行时）
./scripts/install.sh

# 2) 在 Hermes 里启用
hermes plugins enable video-fetch
```

装到某个 profile（profile 是独立岛屿，不共享插件）：

```bash
ln -sfn "$PWD" ~/.hermes/profiles/<profile>/plugins/video-fetch
hermes -p <profile> plugins enable video-fetch
```

> 插件目录名要能被 Hermes 识别：目录里的 `plugin.yaml` 的 `name` 是 `video-fetch`，启用时用这个名字。
> `plugins enable` 会热加载插件，但**工具 schema 在下一次会话才生效**。

## 用法

### 在聊天里

微信 / 飞书里直接把链接或整段分享口令发给机器人，例如：

```
7.43 复制打开抖音，看看 #AI 沙龙现场 https://v.douyin.com/xxxxxxx/
```

模型会调用工具，然后把视频 + 一行标题发回来。

### 直接调工具

```json
{
  "url": "https://v.douyin.com/xxxxxxx/",
  "platform": "auto",
  "quality": "best",
  "audio_only": false
}
```

| 参数 | 说明 |
|---|---|
| `url` | 链接，或整段分享口令（会自动抠出第一条 http 链接） |
| `platform` | `auto` 或指定 `douyin / bilibili / xiaohongshu / kuaishou / weibo / ixigua / tiktok / youtube` |
| `quality` | `best / 1080 / 720 / 480` |
| `audio_only` | `true` 只取音频（m4a），给转写用 |

返回：

```json
{
  "ok": true,
  "platform": "douyin",
  "title": "……",
  "uploader": "……",
  "duration_sec": 83,
  "path": "~/Downloads/hermes-video-fetch/20261127-123421-douyin/media_p01.mp4",
  "size_mb": 15.4,
  "media_tag": "MEDIA:~/Downloads/hermes-video-fetch/20261127-123421-douyin/media_p01.mp4"
}
```

失败返回 `{"ok": false, "error": "...", "hint": "..."}`，不抛异常。

### 环境变量

| 变量 | 默认 | 作用 |
|---|---|---|
| `VIDEO_FETCH_DIR` | `~/Downloads/hermes-video-fetch` | 下载落盘目录 |
| `VIDEO_FETCH_BROWSER` | `chrome` | 风控兜底时借用哪个浏览器的登录态（`chrome/safari/edge/firefox`） |

## 聊天端的「自动触发」

工具本身不会读消息。让模型在收到链接时主动调用，需要给对应 profile 一条 skill 规则（示例）：

```markdown
---
name: video-link-handoff
description: 收到短视频链接时直接取回文件发回，不转写不分析。
---
收到抖音/B站/微博/小红书/西瓜/TikTok/YouTube 链接或分享口令时：
1. tool_search("video_fetch") → tool_call video_fetch(url=原文)
2. ok:true 时把返回的 media_tag 原样放进回复
3. ok:false 时读 error + hint，一句原因 + 一句下一步，不贴 traceback
```

## 免责与合规（请务必读）

**本项目只面向个人、单条、公开内容的取回。** 完整条款见 [DISCLAIMER.md](DISCLAIMER.md)，摘要：

- 仅限**个人学习、研究、备份**用途；不得用于商业使用、批量采集、内容农场、二次分发。
- 只处理**公开可见**的内容；**不绕过登录、付费墙、会员限制、DRM、验证码或任何访问控制**。
- 下载内容的**著作权归原作者**；不得去除水印后传播、不得用于训练或商业产品。
- 抓取行为可能**违反平台用户协议**，可能导致账号被限流或封禁，风险由使用者自行承担。
- 在中国大陆法域，请自行评估《著作权法》《网络安全法》《数据安全法》《个人信息保护法》《反不正当竞争法》下的合规义务；其他法域请遵守当地法律（如美国 DMCA、欧盟 DSM 指令）。
- 本项目**不提供、不存储、不代理任何内容**；作者不对使用后果承担任何责任（亦见 MIT 许可的免责条款）。
- 权利人如认为本项目构成侵权，请开 issue 或邮件联系，会及时处理。

**不要用它做这些事**：批量下载他人账号内容、搬运他人作品发布、抓取含个人信息的页面、绕过付费/登录、对平台发起高频请求。

## 已知限制

- **快手不支持**：没有公开免密接口，页面数据依赖登录态与签名参数，硬做等于自建爬虫。
- **小红书**：匿名请求会被风控重定向到 404/登录页；工具会尝试借用本机浏览器的登录态（需要你先在该浏览器登录过小红书）。
- **抖音签名会变**：`a_bogus` 算法升级时会出现 403，需要更新第三方签名组件（见 [NOTICE.md](NOTICE.md)）。
- **大文件**：实测 170MB / 373 秒视频可投递；更大的文件取决于聊天平台的上传上限。
- **B 站清晰度**：免登录最高 1080P，高码率与大会员内容需要 cookie。
- 下载文件不会自动清理，建议自己加一个定期清理任务（`core.cleanup_old(keep_days=7)`）。

## 结构

```
hermes-video-fetch/
├── plugin.yaml          # Hermes 插件清单
├── __init__.py          # 注册 video_fetch
├── schemas.py           # 工具 schema
├── core.py              # 平台识别 / 路由 / 下载编排（纯标准库）
├── vendors/
│   ├── page_fetch.py    # 小红书 / 快手 页面解析
│   └── douyin/          # 抖音游客态抓取 + 签名组件按需获取
├── scripts/
│   ├── install.sh       # 建 venv、装依赖
│   └── selfcheck.py     # 离线自检（不联网）
├── DISCLAIMER.md
└── NOTICE.md            # 第三方来源与许可
```

## 开发

```bash
./scripts/install.sh
./.venv/bin/python scripts/selfcheck.py        # 离线自检
./.venv/bin/python fetch_cli.py "<链接>"        # 命令行直接跑（可选）
```

## 许可

本项目代码以 [MIT](LICENSE) 发布。第三方组件与来源见 [NOTICE.md](NOTICE.md)。
