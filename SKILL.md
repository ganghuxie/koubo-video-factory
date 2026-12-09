---
name: koubo-video-factory
description: 口播成片工厂 —— 两种片型一键出片：①「动效口播片」真人口播/数字人 + 知识卡动效 + 空镜；②「图文口播片」无真人出镜，AI 配音 + 图片推拉 + 字幕。输入逐字稿 + 口播视频（可选）+ 空镜（可选）+ 想要的片型，产出 1080×1920 竖屏成片、视频号封面和剪辑表。
agent_created: true
---

# 口播成片工厂

两种片型，同一套交付物：`成片.mp4`（1080×1920 / 30fps / h264+aac）+ `成片.cover.jpg` + `成片.json`（每幕对应哪句口播）。

| 片型 | 什么时候用 | 需要什么素材 | 一条片耗时 |
|---|---|---|---|
| **动效口播片** Motion Talk | 有真人口播或数字人；要有知识卡、清单、对比、流程等动效 | 逐字稿 + 口播视频 + 空镜（建议 3~6 条） | 约 4~8 分钟（CPU 逐帧渲染） |
| **图文口播片** Photo Talk | 没有真人出镜；用图片 + AI 配音也能发 | 逐字稿 + 图片（3 张起） | 约 1.5 分钟 |

## 第一步：判断片型（不要问用户，自己判断）

- 用户说「动效 / 卡片 / 知识卡 / 像鉴峰那条 / 要质感」→ **动效口播片**
- 用户只给了文案和图片，没有口播视频 → **图文口播片**
- 用户给了口播视频但没提片型 → 默认 **动效口播片**
- 用户明确说了片型名 → 照做

## 片型 A：动效口播片（Motion Talk）

需要：逐字稿 `script.md`、口播 `talk.mp4`、空镜目录 `broll/`（可选）。

### A1. 建工程

```bash
python motion/scripts/new_project.py "<工程目录>"
```

把逐字稿存成 `script.md`（一行为一句，**与录音一字不差**），口播视频存成 `talk.mp4`，空镜放 `broll/01_xxx.mp4`。

### A2. 抽人声、写 meta

```bash
python motion/scripts/prepare.py "<工程目录>"          # 需要 FFMPEG / FFPROBE 环境变量
```

### A3. 写 plan.json（唯一需要动脑的一步）

规则见 `motion/references/plan_schema.md`。**铁律：每幕 `text` 必须是口播原文的连续片段，逐字照抄；所有 `text` 按顺序拼起来必须等于整篇口播稿**——这是自动对时的唯一依据。

不想设计卡片时，先用兜底方案出一条能发的：

```bash
python motion/scripts/auto_plan.py "<工程目录>"        # 全 talk / b-roll，无卡片
```

有余力再按下面这张表把幕升级成动效模板：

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

### A4. 对时 → 静帧核对 → 出片

```bash
python motion/scripts/align.py "<工程目录>"                                  # → timeline.json
node   motion/assets/engine/render.mjs --project "<工程目录>" --stills 3,12,25,40
node   motion/assets/engine/render.mjs --project "<工程目录>"                # 出整片
python motion/scripts/verify.py "<工程目录>"
```

`align.py` 会打印每幕「字/秒」。正常中文口播 **4~6.5 字/秒**，出现「语速异常」说明该句脚本和录音对不上，回 A3 修 `text`。

封面（可选，但要发视频号就加上）：

```bash
python common/make_cover.py --talk "<工程>/talk.mp4" --title "镜框越大，戴着越累？" \
    --sub "配镜避坑 · 60 秒讲清" --out "<工程>/成片.cover.jpg"
```

## 片型 B：图文口播片（Photo Talk）

需要：逐字稿、图片目录。**一条命令跑完**：

```bash
python stills/scripts/edit.py --script 脚本.md --images 图片目录 --output 输出/成片.mp4 \
    --title "镜框越大，戴着越累？" --sub "配镜避坑 · 60 秒讲清"
```

可选参数：`--voice-rate 7`（5 慢 / 7 常规 / 9 快）、`--no-bgm`、`--ffmpeg <路径>`、`--node <路径>`。

产出 `成片.mp4` + `成片.cover.jpg` + `成片.json`。图片按顺序循环使用，运镜自动交替（推近 / 左移 / 上移 / 拉远 / 右移）。

没有图片时先抓一批可商用素材：

```bash
node stills/scripts/fetch_assets.mjs        # Wikimedia Commons，CC0/CC BY，自动写素材清单
python stills/scripts/make_clips.py          # 把图片批量做成 3~5 秒空镜素材包
```

## 视觉规范（已固化，非必要不改）

- 色板：暖白 `#F7F5F1` / 墨蓝 `#14304A` / 专业青 `#1F7A78` / 琥珀 `#BE8A2E`（改主题色只动 `motion/assets/engine/style.css` 的 `:root`）
- 字幕：单条 ≤13 字，深墨胶囊底 + 白字；文案 `*关键词*` 自动转青高亮
- 圆窗：动效幕需要露脸时设 `showCam: true`；圆心 (785,1440)，直径 356
- 成片响度统一 **-16 LUFS / true peak -1.5dB**（图文片脚本已内置 loudnorm）

## 合规红线

- 不编数字：`data` 幕的数值必须来自用户脚本或资料，否则改定性表述或标「示意」
- 不写疗效 / 绝对化承诺（治愈、第一、最好、保证不涨）
- 用户没给的品牌名、账号名、口号一律不加（`pill` 留空）
- 不出现顾客真实姓名、可识别的对比肖像
- AI 生成素材如果带平台水印，先裁掉底部 8% 再入片

## 常见故障

| 现象 | 原因 | 处理 |
|---|---|---|
| `浏览器未能启动调试端口` | 无头浏览器起不来 | 先 `edge --headless=new --remote-debugging-port=9333 --user-data-dir=<临时目录> about:blank` 分离启动，引擎会自动复用；或设 `BROWSER_EXE` |
| 两次 openPage 抢同一页 | 复用了同一个 target | 本仓库的 `cdp.mjs` 已修（复用时会新开 target） |
| 字幕整体提前 / 滞后 | `script.md` 与录音不一致 | 看 align 的「字/秒」，改对应幕 `text` |
| 字幕把词切碎 | 停顿被当成断句点 | 本仓库 `align.py` 已把停顿阈值提到 0.75s、最少 6 字才切 |
| 配音失败 / 返回非音频 | TTS 接口限流 | `tts.mjs` 内置 4 次重试；仍失败就重跑 |
| 空镜带平台水印 | AI 生成素材 | `render.mjs` 已对 b-roll 裁掉底部 8% |
| `TTS 失败` 且 node 找不到 | PATH 没有 node | 用 `--node <node路径>` |

## 目录

```
koubo-video-factory/
├── motion/                    # 动效口播片
│   ├── scripts/               prepare · auto_plan · align · verify · new_project
│   ├── assets/engine/         index.html · overlay.html · style.css · templates.js · runtime.js · render.mjs · cdp.mjs
│   └── references/            plan_schema.md · design.md · pitfalls.md
├── stills/                    # 图文口播片
│   └── scripts/               edit.py · tts.mjs · make_clips.py · fetch_assets.mjs
├── common/make_cover.py       # 视频号封面（两种片型通用）
└── examples/                  # 示例逐字稿 + plan.json
```
