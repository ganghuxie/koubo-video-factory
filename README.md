# 口播成片工厂 · koubo-video-factory

把「逐字稿 + 口播视频 + 空镜」变成能直接发的竖屏成片，两种片型可选：

| 片型 | 长相 | 输入 | 出片耗时 |
|---|---|---|---|
| **动效口播片** Motion Talk | 真人口播 + 知识卡动效（标题/清单/对比/数据/流程/金句）+ 空镜全屏，右下圆形口播窗 | 逐字稿 + 口播视频 + 空镜 3~6 条 | 4~8 分钟 |
| **图文口播片** Photo Talk | AI 配音 + 图片推拉运镜 + 胶囊字幕 + 合成 BGM，无真人出镜 | 逐字稿 + 图片 3 张起 | 约 1.5 分钟 |

产物统一为：`成片.mp4`（1080×1920 / 30fps / h264+aac / -16 LUFS）+ `成片.cover.jpg` + `成片.json`（每幕时间轴，方便回看和二次修改）。

## 怎么用（发给 WorkBuddy / Claude Code / Codex）

把仓库链接、逐字稿、口播视频、空镜一起发过去，附上这段话：

> 请下载仓库里的完整 `koubo-video-factory`，打开 `SKILL.md`，按里面的流程执行。
> 素材我放在这里：逐字稿 `<路径>`、口播视频 `<路径>`、空镜目录 `<路径>`。
> 这次要 **动效口播片**（如果想要图文片就说「图文口播片」）。
> 口播原声保留，开头和结尾用口播人物，中间按我讲的内容配画面。
> 封面标题用：`<标题原文>`；如果我给了标题就用原文，不要改写。
> 返回 MP4、封面 JPG 和剪辑表。

如果只给文案和图片（没有真人出镜），就说要 **图文口播片**，AI 会自动配音。

## 直接跑（本机命令行）

### 图文口播片：一条命令

```bash
python stills/scripts/edit.py --script 脚本.md --images 图片目录 --output 输出/成片.mp4 \
    --title "镜框越大，戴着越累？" --sub "配镜避坑 · 60 秒讲清"
```

### 动效口播片：四步

```bash
python motion/scripts/new_project.py "工程目录"        # 1. 建工程，放 script.md / talk.mp4 / broll/
python motion/scripts/prepare.py "工程目录"            # 2. 抽人声 voice.wav + meta.json
python motion/scripts/auto_plan.py "工程目录"          # 3a. 兜底：自动出 talk/b-roll 版 plan.json
#   或手写 plan.json 用动效模板（规则见 motion/references/plan_schema.md）
python motion/scripts/align.py "工程目录"              # 3b. 对时 → timeline.json
node   motion/assets/engine/render.mjs --project "工程目录" --stills 3,12,25,40
node   motion/assets/engine/render.mjs --project "工程目录"   # 4. 出整片
python common/make_cover.py --talk "工程目录/talk.mp4" --title "标题" --out "工程目录/成片.cover.jpg"
```

## 环境要求

| 依赖 | 说明 |
|---|---|
| Python 3.10+ | 需要 `numpy`、`Pillow`（图文片合成 BGM / 封面用） |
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

1. **逐字稿必须和录音一字不差**。动效片靠「人声停顿 + 字数比例」对时，不跑 ASR；少一句、多一句、改一个说法，后面的字幕和切点都会漂。
2. **每幕 `text` 是连续片段**，所有 `text` 按顺序拼起来等于整篇稿子（`auto_plan.py` 会自动校验）。
3. **空镜文件名写清楚内容**（`01_镜架陈列.mp4`、`02_验光仪.mp4`），脚本按关键词自动匹配；不匹配就保留口播画面。
4. AI 生成素材带平台水印时，流水线会自动裁掉 b-roll 底部 8%。

## 已知限制

- 动效片是 **CPU 逐帧渲染**：1 分钟片约 4~8 分钟，2 分钟片约 8~15 分钟。先用 `--stills` 看静帧再出整片。
- 图文片的配音走公开 TTS 接口，音色偏播报，正式投放建议换商用 TTS 或真人补录（保留 `--no-bgm` 后的 `voice.wav` 直接替换即可）。
- 字幕单条上限 13 字，超长句会被拆成多条，这是竖屏可读性的取舍。

## License

MIT。`motion/` 目录基于 [Capper-Zou](https://github.com/Capper-Zou) 的 koubo-studio 改造（已修复 Windows 下无头浏览器启动、DevToolsActivePort、字幕断句等问题）。
