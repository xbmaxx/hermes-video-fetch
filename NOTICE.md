# 第三方组件与来源 / Third-Party Notices

本项目主体代码以 MIT 许可发布（见 [LICENSE](LICENSE)）。以下组件来自第三方，按各自条款使用。

## 1. `vendors/douyin/douyin_fetch.py`、`_hints.py`、`_net.py`

- 来源：[lucky-Luor/bilibili-douyin-notes](https://github.com/lucky-Luor/bilibili-douyin-notes)
- 许可：MIT License，Copyright (c) 2026 lucky-Luor
- 改动：**原样引入，未修改**（保留上游文件头与逻辑）；本插件只以子进程方式调用 `douyin_fetch.py`，不改变其行为。

## 2. `a_bogus` 签名组件（**不随本仓库分发**）

抖音接口需要 `a_bogus` 签名参数才能返回视频地址。实现该签名的 `abogus.py` 属于第三方代码，**本仓库不包含、也不分发该文件**。

- 使用方式：首次运行抖音通道时，`vendors/douyin/ensure_abogus.py` 从上游固定 commit 下载该文件到本地，并做 SHA-256 校验与编译校验，不合格则拒绝落盘。
- 上游溯源链：
  - [JoeanAmier/TikTokDownloader](https://github.com/JoeanAmier/TikTokDownloader)（原始实现）
  - → [Evil0ctal/Douyin_TikTok_Download_API](https://github.com/Evil0ctal/Douyin_TikTok_Download_API)
  - → [JefferyHcool/BiliNote](https://github.com/JefferyHcool/BiliNote)（本项目采用的下载源，commit `04dad3b`）
- 许可：**GPLv3**（上游同文件内的许可声明存在 GPLv3 / Apache-2.0 冲突，按更严格者从严认定）。
- 这意味着：下载到本地的 `abogus.py` 遵循 GPLv3；你若再分发包含该文件的产物，须同时遵守 GPLv3。本仓库自身不包含该文件，因此不受其传染。
- 若你所在组织不允许引入 GPLv3 组件，请不要使用抖音通道，其余平台（yt-dlp 系）不受影响。

## 3. yt-dlp

- 项目：[yt-dlp/yt-dlp](https://github.com/yt-dlp/yt-dlp)
- 许可：Unlicense（public domain）
- 用途：B 站、微博、西瓜、TikTok、YouTube 等站点的下载与格式合并。以独立虚拟环境安装，通过命令行调用，不修改其代码。

## 4. 其他依赖

| 组件 | 许可 | 用途 |
|---|---|---|
| gmssl | MIT | SM3 摘要（签名组件依赖） |
| httpx | BSD-3-Clause | 小红书 / 快手页面请求 |
| brotli | MIT | HTTP 压缩支持 |
| browser-cookie3 | MIT | 读取本机浏览器已存在的 cookie（可选兜底） |

## 5. 商标

抖音、快手、哔哩哔哩、微博、小红书、西瓜视频、TikTok、YouTube 等名称与标识为其各自权利人的商标。本项目为独立实现，与上述公司**无任何关联、合作或背书关系**。文中提及这些名称仅用于说明兼容性。

## 6. 无内容托管

本仓库不包含任何音视频内容、不提供内容下载服务、不运营任何中转或解析服务器。用户取得的全部内容来自用户自己指定的公开链接，且仅落在用户本机。

## 7. 许可边界

| 内容 | 许可 | 是否随仓库分发 |
|---|---|---|
| 本项目自有代码（`core.py`、`__init__.py`、`schemas.py`、`fetch_cli.py`、`scripts/`、`vendors/page_fetch.py`） | MIT | 是 |
| `vendors/douyin/douyin_fetch.py`、`_hints.py`、`_net.py`、`ensure_abogus.py` | MIT（上游） | 是 |
| `vendors/douyin/abogus.py`（签名组件） | GPLv3 | **否**，运行时按需获取 |

也就是说：克隆本仓库得到的全部内容都在 MIT 之下；GPLv3 只在你本地首次运行抖音通道、由 `ensure_abogus.py` 拉取该组件之后才进入你的环境，此后该文件遵循 GPLv3。
