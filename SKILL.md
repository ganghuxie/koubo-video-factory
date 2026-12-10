---
name: koubo-video-factory
description: 口播成片工厂 —— 两种口播片型：①纯口播片（非图文）口播+字幕，给了空镜就插空镜、没给就是纯口播，不出知识卡；②图文口播片在①基础上按内容插入要点/对比/数据/流程知识卡。没有口播视频时用 AI 配音+图片兜底。产出 1080×1920 竖屏成片、排版封面和剪辑表。
agent_created: true
version: 1.7
---

# 口播成片工厂

两种片型，同一种交付物：`成片.mp4`（1080×1920 / 30fps / h264+aac / -16 LUFS）+ `成片.cover.jpg` + `成片.json`。

| 片型 | 是什么 | 需要什么素材 | 一条片耗时 |
|---|---|---|---|
| **① 纯口播片**（非图文） | 口播 + 字幕；给了空镜就插空镜，没给就是纯口播。**不出知识卡** | 逐字稿 + 口播视频（空镜可选） | 10 秒片约 75 秒；60 秒片约 7~9 分钟 |
| **② 图文口播片** | 在①的基础上，按讲到的内容插入**图文知识卡**（要点/对比/数据/流程/金句），卡片与口播交替 | 逐字稿 + 口播视频（空镜可选） | 同上 |
| 兜底：无口播视频 | AI 配音 + 空镜视频或图片 + 字幕，没有真人出镜（门店介绍走这条） | 逐字稿 + 空镜 3~4 段（或图片 3 张起） | 约 1.5 分钟 |

> **先跑默认路径**：两条片型都有一条命令的入口，默认路径不写 JSON、不做设计决策，直接出片。只有用户明确要「动效卡片 / 知识卡 / 像鉴峰那条」时，才走升级路径手写 `plan.json`。

## 第一步：判断片型（自己判断，不要问用户）

- 有口播视频 + 没提知识卡 → **① 纯口播片**（默认路径，无卡片）
- 有口播视频 + 提到「知识卡 / 动效 / 要点 / 对比 / 数据 / 图文」→ **② 图文口播片**（升级路径，手写 plan.json）
- 没有口播视频 → **兜底：AI 配音 + 图片**
- 用户说了片型名 → 照做

## 片型 ①②：口播片（纯口播 / 加知识卡）

### ① 纯口播片：一条命令（默认，不出知识卡）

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

### ② 图文口播片：手写 plan.json 加知识卡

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

## 兜底：没有口播视频时（AI 配音 + 图片 / 空镜视频 + 字幕）

没有真人口播时用这条。素材可以是**图片**，也可以是**空镜视频**（3~5 秒一段，循环使用）——门店介绍、产品介绍这类只有空镜的片子走这个。

```bash
# A. 空镜视频（最适合门店介绍：4 段 3~5 秒就够，按句子时长循环裁切）
python stills/scripts/edit.py --script 逐字稿.md --clips 空镜目录 --output 输出/成片.mp4 \
    --pill "门店介绍" --brand "门店名"

# B. 只有图片
python stills/scripts/edit.py --script 逐字稿.md --images 图片目录 --output 输出/成片.mp4 \
    --pill "配镜避坑"
```

`--clips` 与 `--images` 二选一；空镜视频会被统一裁成 1080×1920、30fps，按句子时长循环取用。

可选：`--voice-rate 7`（5 慢 / 7 常规 / 9 快）、`--no-bgm`、`--ffmpeg <路径>`、`--node <路径>`、`--cover-time <秒>`。

图片按顺序循环，运镜自动交替（推近 / 左移 / 上移 / 拉远 / 右移）。没有图片时先抓可商用素材：

```bash
node stills/scripts/fetch_assets.mjs      # Wikimedia Commons，CC0/CC BY
python stills/scripts/make_clips.py        # 图片 → 3~5 秒空镜素材包
```

## 封面（默认就会做，不用手动加）

**默认封面是「排版知识卡」：不放口播人脸**，靠排版把内容说清楚。结构从上到下：

1. 左上标签 pill + 右上期号 `EP.01`
2. 线框眼镜（主题符号，纯线条，和片子同色板）
3. 双色大标题（墨蓝 + 专业青，下方一道琥珀短线）
4. 副标题（可选）
5. 关键词胶囊 01/02/03（可选，建议 3 个）
6. 底部墨蓝色带：只放品牌名（不放时长、不放「完整版见视频」这类引导语）

标题/副标题默认从逐字稿自动提炼；能提炼的信息有限时，**agent 应该主动补三个参数**：

- `--title`：封面主标题，取脚本里最有钩子的一句，或压成 ≤12 字的两行
- `--cover-chips`：三个关键词，对应片子里讲的三个要点（如 `框型,鼻托,镜片`）
- `--brand`：账号/门店名，放底部色带
- `--sub`：一句价值承诺（可选，不传会自动找带「三件事/先看/记住」的句子）

封面会自动作为片头插进成片 0.9 秒（前补等长静音，音画不错位），平台抓首帧就是封面。

单独出封面：

```bash
# 默认：排版知识卡（无人物）
python cover/type_cover.py --script 逐字稿.md --sub "高度近视配镜，先看这 3 件事" \
    --chips "框型,鼻托,镜片" --brand "配镜避坑指南" --out 封面.jpg

# 备选：圆形人物卡片 / 满幅图（需要人物时再用）
python cover/design.py --mode card --talk 口播.mp4 --script 逐字稿.md --layout corner --out 封面.jpg
python cover/design.py --mode overlay --image 首图.jpg --script 逐字稿.md --out 封面.jpg
```

两条流水线都支持：`--cover-mode type|card|overlay`（默认 type）、`--cover-layout`、`--cover-chips`、`--brand`、`--episode`、`--cover-open`（默认 0.9s，0 不插片头）、`--no-cover`。
## 视觉规范（已固化，非必要不改）

- 色板：暖白 `#F7F5F1` / 墨蓝 `#14304A` / 专业青 `#1F7A78` / 琥珀 `#BE8A2E`；换主题只动 `motion/assets/engine/style.css` 的 `:root`
- 字幕：单条 ≤13 字，深墨胶囊底 + 白字；文案里 `*关键词*` 自动转青高亮
- **字幕硬约束（v1.5）**：
  1. 必须在**标点或停顿处**断开，**禁止把词切开**（「选择」不能拆成「选 / 择」，「舒不舒服」不能拆成「舒不 / 舒服」）；
  2. 代码已内置「虚词结尾回退 + 常见双字词保护」，长句没有标点时自动挪切点；
  3. 一句没讲完**不要拆成两条字幕**：以「的 / 了 / 是 / 不 / 和」等虚词结尾的碎片会自动并回上一条；
  4. 自动切分仍不理想时，**优先在 script.md 的那句里补一个逗号**（最有效），或把该句拆成两幕；
  5. 字幕原则：一句一屏，宁长勿碎。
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
| 字幕把词切碎 / 一句拆两屏 | 长句没标点，或停顿被当成断句点 | v1.5 已内置虚词回退 + 双字词保护；仍不理想就在 script.md 该句补一个逗号，或拆成两幕 |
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
├── cover/                        # 封面：type_cover.py（排版知识卡，默认）· design.py（人物/满幅备选）· inject.py（片头插入）
├── examples/                     # 示例逐字稿 + 动效 plan.json
└── CHANGELOG.md
```







