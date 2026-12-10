# 口播成片工厂 · koubo-video-factory

**v1.7** ｜ 把「逐字稿 + 口播视频 + 空镜」变成能直接发的竖屏成片，两种片型可选：

| 片型 | 长相 | 输入 | 出片耗时 |
|---|---|---|---|
| **① 纯口播片**（非图文） | 口播 + 胶囊字幕；有给空镜就插空镜，没给就是纯口播；**不出知识卡** | 逐字稿 + 口播视频（空镜可选） | 10 秒片约 75 秒；60 秒片约 7~9 分钟 |
| **② 图文口播片** | 在①的基础上插入图文知识卡（要点/对比/数据/流程/金句），卡片与口播交替 | 逐字稿 + 口播视频（空镜可选） | 同上 |
| 兜底：无口播视频 | AI 配音 + 空镜视频（或图片）+ 字幕 + BGM，无真人出镜 | 逐字稿 + 空镜 3~4 段 / 图片 3 张起 | 约 1.5 分钟 |

产物统一为：`成片.mp4`（1080×1920 / 30fps / h264+aac / -16 LUFS，**首帧即封面**）+ `成片.cover.jpg` + `成片.json`（每幕时间轴，方便回看和二次修改）。

## 封面（默认排版知识卡，无人物）

不用传标题、不用单独出图。默认封面**不放口播人脸**，靠排版讲清内容：

- 顶部：栏目标签 + 期号
- 线框眼镜主题符号（与片子同一套配色）
- 双色大标题（墨蓝 + 专业青）+ 琥珀短线
- 副标题 / 三个关键词胶囊（01 02 03）
- 底部墨蓝色带：只放品牌名

标题和副标题会自动从逐字稿提炼；**关键词胶囊建议由 agent 从脚本里提炼 3 个要点传进来**：

```bash
python stills/scripts/edit.py --script 脚本.md --clips 空镜目录 --output 输出/成片.mp4 \
    --pill "门店介绍" --brand "门店名" --title "千万别盲目选择超大框" \
    --cover-chips "框型,鼻托,镜片" --brand "配镜避坑指南"
```

封面会自动作为片头插进成片 0.9 秒（前补等长静音，音画不错位），平台抓首帧就是封面。

需要人物版本时才切回备选：

```bash
python cover/design.py --mode card --talk 口播.mp4 --script 逐字稿.md --layout corner --out 封面.jpg
python cover/design.py --mode overlay --image 首图.jpg --script 逐字稿.md --out 封面.jpg
```

`--cover-mode type|card|overlay`（默认 type）、`--cover-open 0` 不要片头、`--no-cover` 完全不要封面。
## 直接跑（本机命令行）

### ① 纯口播片：一条命令（不出知识卡）

```bash
python motion/scripts/edit.py \
  --talk 口播.mp4 --script 脚本.md --broll 空镜目录 \
  --output 输出/成片.mp4 \
  --title "镜框越大，戴着越累？" --sub "配镜避坑 · 60 秒讲清"
```

默认自动出剪辑表（首幕钩子 + 口播/空镜交替），不需要写 JSON。想做知识卡动效时，用 `--plan plan.json` 传入手写的剪辑表（规则见 `motion/references/plan_schema.md`）。

### 兜底：无口播视频时（AI 配音 + 图片）

```bash
python stills/scripts/edit.py --script 脚本.md --images 图片目录 --output 输出/成片.mp4 \
    --pill "配镜避坑"
```

### ② 图文口播片：手动分步（加知识卡）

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

- **v1.7**：兜底方案支持空镜视频（`--clips`），门店介绍类「4 段空镜 + 文案 → AI 配音成片」可跑通。
- **v1.6**：片型体系改为「①纯口播（非图文）/ ②图文口播（加知识卡）」两种，原 AI 配音 + 图片版降为无口播时的兜底。
- **v1.5**：字幕断词修复（虚词回退 + 常见双字词保护 + 碎片合并），SKILL 增加「字幕硬约束」5 条。
- **v1.4**：封面改为默认「排版知识卡」（无人物），底部只留品牌名，去掉时长/引导语；新增 `--cover-chips` / `--brand` / `--episode`。
- **v1.3**：封面人像取景修正、标题不再被切断、`card` 三种排布（corner / fullbody / classic）。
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




