---
name: koubo-video-factory
description: 口播成片工厂 —— 两种片型一键出片：①「动效口播片」真人口播/数字人 + 空镜（默认自动剪辑表，可选知识卡动效）；②「图文口播片」无真人出镜，AI 配音 + 图片推拉 + 字幕。输入逐字稿 + 口播视频（可选）+ 空镜（可选）+ 想要的片型，产出 1080×1920 竖屏成片、视频号封面和剪辑表。
agent_created: true
version: 1.1
---

# 口播成片工厂

两种片型，同一种交付物：`成片.mp4`（1080×1920 / 30fps / h264+aac / -16 LUFS）+ `成片.cover.jpg` + `成片.json`。

| 片型 | 什么时候用 | 需要什么素材 | 一条片耗时 |
|---|---|---|---|
| **动效口播片** Motion Talk | 有真人口播或数字人 | 逐字稿 + 口播视频（+ 空镜更佳） | 10 秒片约 75 秒；60 秒片约 7~9 分钟 |
| **图文口播片** Photo Talk | 没有真人出镜 | 逐字稿 + 图片 3 张起 | 约 1.5 分钟 |

> **先跑默认路径**：两条片型都有一条命令的入口，默认路径不写 JSON、不做设计决策，直接出片。只有用户明确要「动效卡片 / 知识卡 / 像鉴峰那条」时，才走升级路径手写 `plan.json`。

## 第一步：判断片型（自己判断，不要问用户）

- 用户提到「动效 / 卡片 / 知识卡 / 像某条参考片 / 要质感」→ **动效口播片**（升级路径）
- 用户给了口播视频但没提片型 → **动效口播片**（默认路径）
- 用户只给文案和图片、没有口播视频 → **图文口播片**
- 用户说了片型名 → 照做

## 片型 A：动效口播片（Motion Talk）

### A-默认路径（推荐，一条命令）

```bash
python motion/scripts/edit.py \
  --talk 口播.mp4 --script 逐字稿.md --broll 空镜目录 \
  --output 输出/成片.mp4 \
  --pill "配镜避坑"                   # 封面标题留空会自动提炼，想指定再加 --title
```

要做的事：工程归位 → 抽人声 → 自动剪辑表（首幕钩子 + 口播/空镜交替）→ 对时 → 逐帧渲染 → **封面设计 + 片头插入** → 响度标准化，**全自动**。

- `--broll` 可省略：没有空镜就全部用口播画面 + 字幕，照样能发
- `--plan plan.json`：想上知识卡动效时传进来（见 A-升级路径）
- `--keep-work`：保留工程目录便于复查（默认清掉中间文件）
- 出错会直接报具体原因；渲染慢是正常的（CPU 逐帧），不要重复点同一个任务

### A-升级路径（用户要动效卡片时）

```bash
python motion/scripts/new_project.py "<工程>"      # 建工程：script.md / talk.mp4 / broll/
python motion/scripts/prepare.py "<工程>"          # 抽人声 voice.wav + meta.json
# —— 写 plan.json（唯一需要动脑的一步，规则见 motion/references/plan_schema.md）——
python motion/scripts/align.py "<工程>"            # 对时 → timeline.json
node   motion/assets/engine/render.mjs --project "<工程>" --stills 3,12,25,40   # 先看静帧
node   motion/assets/engine/render.mjs --project "<工程>"                        # 出整片
python motion/scripts/edit.py --plan "<工程>/plan.json" --talk ... --script ... --output ...  # 或直接用 edit.py 收尾
```

**写 plan.json 的铁律**：每幕 `text` 必须是口播原文的**连续片段，逐字照抄**；所有 `text` 按顺序拼起来必须等于整篇口播稿——这是自动对时的唯一依据。没把握就用 `python motion/scripts/auto_plan.py "<工程>"` 先出一条能发的，再逐幕升级。

模板判定表：

| 段落特征 | 模板 |
|---|---|
| 首段、反问、反差开场 | `hero` |
| 「三个/第一第二」、并列原因 | `list` |
| 「以为是…其实」、「不是…而是」 | `compare` |
| 具体数值、验光单式表格 | `data` |
| 「先…再…最后」、操作顺序 | `flow` |
| 段尾单句、≤12 字、要停顿 | `quote` |
| 有对应空镜 | `broll` |
| 需要一直露脸讲信任 | `talk` |

## 片型 B：图文口播片（Photo Talk）

一条命令，不用口播视频：

```bash
python stills/scripts/edit.py --script 逐字稿.md --images 图片目录 --output 输出/成片.mp4 \
    --pill "配镜避坑"
```

可选：`--voice-rate 7`（5 慢 / 7 常规 / 9 快）、`--no-bgm`、`--ffmpeg <路径>`、`--node <路径>`、`--cover-time <秒>`。

图片按顺序循环，运镜自动交替（推近 / 左移 / 上移 / 拉远 / 右移）。没有图片时先抓可商用素材：

```bash
node stills/scripts/fetch_assets.mjs      # Wikimedia Commons，CC0/CC BY
python stills/scripts/make_clips.py        # 图片 → 3~5 秒空镜素材包
```

## 封面（默认就会做，不用手动加）

两条流水线都会自动完成三件事：

1. **自动提炼标题**：从逐字稿里挑最有钩子的一句（有问号、有数字、有「千万别 / 其实 / 为什么」这类词加分），压成 ≤9 字的两行；
2. **自动设计封面**：动效片用 `card` 模式，图文片用 `overlay` 模式（满幅图 + 压暗渐变 + 标题）。`card` 下有三种排布，默认 `corner`：
   - `corner`：文字左上 + 圆形人像右下（和片里的圆窗呼应，最稳）
   - `fullbody`：文字在上 + 半身像贴底（人物存在感最强，适合口播人设号）
   - `classic`：文字在上 + 居中圆形人像（留白多，适合短标题）
3. **自动放进视频**：封面作为片头停留 0.9 秒（前面补等长静音，音画不错位），平台抓首帧缩略图就是封面。

产物：`成片.cover.jpg` + 首帧即封面的 `成片.mp4`。

单独调封面时：

```bash
# 圆形人物卡片版（真人口播片）
python cover/design.py --mode card --talk 口播.mp4 --script 逐字稿.md --pill "配镜避坑" --out 封面.jpg

# 满幅图片版（图文片 / 无人物）
python cover/design.py --mode overlay --image 首图.jpg --script 逐字稿.md --out 封面.jpg

# 已有封面，只插片头（不想重渲染时）
python cover/inject.py --video 成片.mp4 --cover 封面.jpg --out 成片_带封面.mp4 --seconds 0.9
```

参数：`--title` 指定标题、`--sub` 副标题、`--layout corner|fullbody|classic` 换排布、`--time` 取帧秒数、`--portrait-y` / `--portrait-side` 调人像取景。
不想带封面片头加 `--cover-open 0`；完全不要封面加 `--no-cover`。
## 视觉规范（已固化，非必要不改）

- 色板：暖白 `#F7F5F1` / 墨蓝 `#14304A` / 专业青 `#1F7A78` / 琥珀 `#BE8A2E`；换主题只动 `motion/assets/engine/style.css` 的 `:root`
- 字幕：单条 ≤13 字，深墨胶囊底 + 白字；文案里 `*关键词*` 自动转青高亮
- 圆窗：动效幕要露脸时设 `showCam: true`；圆心 (785,1440)，直径 356
- 响度：统一 **-16 LUFS / true peak -1.5 dB**（两条流水线都内置）

## 合规红线

- 不编数字：`data` 幕数值必须来自用户脚本或资料，否则改定性表述或标「示意」
- 不写疗效 / 绝对化承诺（治愈、第一、最好、保证不涨）
- 用户没给的品牌名、账号名、口号一律不加（`pill` 留空）
- 不出现顾客真实姓名、可识别的对比肖像
- AI 生成素材带平台水印时，流水线会自动裁掉 b-roll 底部 8%；水印会移动的素材应换无水印导出，别硬裁

## 常见故障

| 现象 | 原因 | 处理 |
|---|---|---|
| `浏览器未能启动调试端口` | 无头浏览器起不来（受限环境会拦 mojo 管道） | 先在外部启动：`msedge --headless=new --remote-debugging-port=9333 --user-data-dir=<临时目录> about:blank`，脚本会自动退回复用它；或用 `BROWSER_EXE` 指定浏览器 |
| 渲染卡住 / 越跑越慢 | 上一轮残留的浏览器进程占着端口 | v1.1 已改为每次运行独立端口 + 结束整棵进程树；仍异常就 `taskkill /IM msedge.exe /F` 后重跑 |
| 字幕开头多一个方块 | 逐字稿带 UTF-8 BOM | v1.1 已按 `utf-8-sig` 读取；仍出现就重存为无 BOM 的 UTF-8 |
| 字幕整体提前 / 滞后 | `script.md` 与录音不一致 | 看 align 的「字/秒」，正常 4~6.5；异常就改对应幕 `text` |
| 字幕把词切碎 | 停顿被当成断句点 | 已调成停顿 ≥0.75s 且已攒 ≥6 字才切 |
| 配音失败 / 返回非音频 | 公开 TTS 接口限流 | `tts.mjs` 内置 4 次重试；仍失败就重跑该步 |
| `TTS 失败` 且找不到 node | PATH 没有 node | 用 `--node <node路径>` |
| 空镜上还有「豆包AI生成」等水印 | 水印会随画面移动（裁底边 8% 只能解决固定位置） | 这条属于素材问题：请在原平台导出无水印版本，或换实拍素材；不要用放大裁切硬盖，会把构图裁坏 |

## 目录

```
koubo-video-factory/
├── motion/                       # 动效口播片
│   ├── scripts/                  edit.py（一键）· auto_plan.py · prepare.py · align.py · verify.py · new_project.py
│   ├── assets/engine/            index.html · overlay.html · style.css · templates.js · runtime.js · render.mjs · cdp.mjs
│   └── references/               plan_schema.md · design.md · pitfalls.md
├── stills/                       # 图文口播片
│   └── scripts/                  edit.py（一键）· tts.mjs · make_clips.py · fetch_assets.mjs
├── cover/                        # 封面：design.py（自动标题+两种版式）· inject.py（片头插入）
├── examples/                     # 示例逐字稿 + 动效 plan.json
└── CHANGELOG.md
```





