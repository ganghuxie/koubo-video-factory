# 口播成片工厂 · koubo-video-factory

**v1.2** ｜ 把「逐字稿 + 口播视频 + 空镜」变成能直接发的竖屏成片，两种片型可选：

| 片型 | 长相 | 输入 | 出片耗时 |
|---|---|---|---|
| **动效口播片** Motion Talk | 真人口播 + 空镜（可选知识卡动效），右下圆形口播窗 | 逐字稿 + 口播视频 + 空镜（可选） | 10 秒片约 75 秒；60 秒片约 7~9 分钟 |
| **图文口播片** Photo Talk | AI 配音 + 图片推拉运镜 + 胶囊字幕 + 合成 BGM，无真人出镜 | 逐字稿 + 图片 3 张起 | 约 1.5 分钟 |

产物统一为：`成片.mp4`（1080×1920 / 30fps / h264+aac / -16 LUFS，**首帧即封面**）+ `成片.cover.jpg` + `成片.json`（每幕时间轴，方便回看和二次修改）。

## 封面（默认自动做）

不用传标题、不用单独出图。流水线会：

1. 从逐字稿里自动挑最有钩子的一句，压成 ≤9 字两行标题；
2. 按片型自动排版：动效片 → 暖白卡片 + 双色标题 + 圆形人物（默认 `corner` 圆窗右下，也可 `fullbody` 半身贴底 / `classic` 居中圆）；图文片 → 满幅图 + 压暗渐变 + 标题；
3. 把封面作为片头插进成片 0.9 秒（前补等长静音，音画不错位），平台抓首帧缩略图就是封面。

单独调封面：

```bash
python cover/design.py --mode card --talk 口播.mp4 --script 逐字稿.md --pill "配镜避坑" --out 封面.jpg
python cover/design.py --mode overlay --image 首图.jpg --script 逐字稿.md --out 封面.jpg
python cover/inject.py --video 成片.mp4 --cover 封面.jpg --out 成片_带封面.mp4 --seconds 0.9
```

想指定标题加 `--title`；换封面排布加 `--cover-layout fullbody|classic`；不要片头加 `--cover-open 0`；完全不要封面加 `--no-cover`。

## 怎么用（发给 WorkBuddy / Claude Code / Codex）

把仓库链接、逐字稿、口播视频、空镜一起发过去，附上这段话：

> 请下载仓库里的完整 `koubo-video-factory`，打开 `SKILL.md`，按里面的流程执行。
> 素材我放在这里：逐字稿 `<路径>`、口播视频 `<路径>`、空镜目录 `<路径>`。
> 这次要 **动效口播片**（想要无真人口播的就说「图文口播片」）。
> 口播原声保留，开头和结尾用口播人物，中间按我讲的内容配画面。
> 封面标题用：`<标题原文>`；如果我给了标题就用原文，不要改写。
> 返回 MP4、封面 JPG 和剪辑表。

如果只给文案和图片（没有真人出镜），就说要 **图文口播片**，AI 会自动配音。

## 直接跑（本机命令行）

### 动效口播片：一条命令

```bash
python motion/scripts/edit.py \
  --talk 口播.mp4 --script 脚本.md --broll 空镜目录 \
  --output 输出/成片.mp4 \
  --title "镜框越大，戴着越累？" --sub "配镜避坑 · 60 秒讲清"
```

默认自动出剪辑表（首幕钩子 + 口播/空镜交替），不需要写 JSON。想做知识卡动效时，用 `--plan plan.json` 传入手写的剪辑表（规则见 `motion/references/plan_schema.md`）。

### 图文口播片：一条命令

```bash
python stills/scripts/edit.py --script 脚本.md --images 图片目录 --output 输出/成片.mp4 \
    --pill "配镜避坑"
```

### 手动分步（想逐幕调的时候）

```bash
python motion/scripts/new_project.py "工程目录"        # 1. 建工程，放 script.md / talk.mp4 / broll/
python motion/scripts/prepare.py "工程目录"            # 2. 抽人声 voice.wav + meta.json
python motion/scripts/auto_plan.py "工程目录"          # 3a. 兜底自动剪辑表
#   或手写 plan.json 用动效模板
python motion/scripts/align.py "工程目录"              # 3b. 对时 → timeline.json
node   motion/assets/engine/render.mjs --project "工程目录" --stills 3,12,25,40
node   motion/assets/engine/render.mjs --project "工程目录"   # 4. 出整片
python cover/design.py --mode card --talk "工程目录/talk.mp4" --script "工程目录/script.md" --out "工程目录/成片.cover.jpg"
```

## 环境要求

| 依赖 | 说明 |
|---|---|
| Python 3.10+ | 需要 `numpy`、`Pillow`（BGM / 封面 / 成片统计） |
| Node.js 22+ | 动效片逐帧渲染用 Node 自带 `WebSocket`，**不需要** puppeteer / playwright |
| FFmpeg | 需要 `libx264`、`libass`、`libfreetype`、`zoompan`；Windows 可用 gyan.dev 的 essentials build |
| 浏览器 | 动效片需要 Edge 或 Chrome（`BROWSER_EXE` 可指定） |
| 中文字体 | Windows 默认 Microsoft YaHei；macOS/Linux 用 Noto Sans CJK SC |

FFmpeg / FFprobe 不在 PATH 时用环境变量指定：

```bash
set FFMPEG=D:\tools\ffmpeg.exe
set FFPROBE=D:\tools\ffprobe.exe
```

## 关键约定

1. **逐字稿必须和录音一字不差**（一行一句）。动效片靠「人声停顿 + 字数比例」对时，不跑 ASR；少一句、多一句、改一个说法，后面的字幕和切点都会漂。
2. **手写 plan.json 时**，每幕 `text` 是连续片段，所有 `text` 按顺序拼起来等于整篇稿子（`auto_plan.py` 会自动校验）。
3. **空镜文件名写清楚内容**（`01_镜架陈列.mp4`、`02_验光仪.mp4`），脚本按关键词自动匹配；不匹配就保留口播画面。
4. AI 生成素材带平台水印时，流水线会自动裁掉 b-roll 底部 8%。

## 版本

- **v1.2**：新增封面模块（自动提炼标题 + 自动排版 + 作为片头插进成片）；修复 BOM、人像取景。
- **v1.1**：动效片一键入口；浏览器进程泄漏/卡死修复；BOM 导致字幕出方块修复；默认走自动剪辑表，知识卡动效改为可选升级。
- v1.0：动效口播片 + 图文口播片两条流水线、通用封面、示例。

详见 [CHANGELOG.md](CHANGELOG.md)。

## 已知限制

- 动效片是 **CPU 逐帧渲染**：1 分钟片约 4~8 分钟，2 分钟片约 8~15 分钟。先用 `--stills` 看静帧再出整片。
- 图文片配音走公开 TTS 接口，音色偏播报；正式投放建议换商用 TTS 或真人补录。
- 字幕单条上限 13 字，超长句会被拆成多条，这是竖屏可读性的取舍。

## License

MIT。`motion/` 目录基于 [Capper-Zou](https://github.com/Capper-Zou) 的 koubo-studio 改造（已修复 Windows 无头浏览器启动、DevToolsActivePort、浏览器进程泄漏、字幕断句等问题）。


