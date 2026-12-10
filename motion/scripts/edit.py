#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""edit.py — 动效口播片（Motion Talk）一键成片

默认走「自动剪辑表」：不需要手写 plan.json，直接出片（口播 / 空镜 / 首幕钩子）。
想上知识卡动效时，把写好的 plan.json 用 --plan 传进来即可。

用法：
  python motion/scripts/edit.py --talk 口播.mp4 --script 逐字稿.md --broll 空镜目录 \
      --output 输出/成片.mp4 [--title "封面标题"] [--sub "副标题"] \
      [--plan plan.json] [--work 工程目录] [--keep-work] [--no-cover]

产物：成片.mp4 + 成片.cover.jpg（给了 --title 时）+ 成片.json（时间轴）
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent.parent
DEFAULT_FF = r"C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"
DEFAULT_FFPROBE = r"C:\Program Files\EVCapture\ffprobe.exe"
DUR_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)")


def find(explicit, env_name, defaults, what):
    for c in [explicit, os.environ.get(env_name)] + list(defaults):
        if c and Path(c).exists():
            return str(c)
    p = shutil.which(what)
    if p:
        return p
    sys.exit(f"[错误] 找不到 {what}。用 --{what} 指定，或设置 {env_name} 环境变量。")


def run(args, env=None, cwd=None, echo=False):
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=env, cwd=cwd)
    if echo and p.stdout:
        for line in p.stdout.strip().splitlines()[-8:]:
            print("   " + line)
    if p.returncode != 0:
        raise RuntimeError(f"命令失败:\n{' '.join(map(str, args))}\n{(p.stdout or '')[-800:]}\n{(p.stderr or '')[-1200:]}")
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--talk", required=True, help="口播视频（真人 / 数字人）")
    ap.add_argument("--script", required=True, help="逐字稿，必须与录音一字不差，一行为一句")
    ap.add_argument("--broll", default=None, help="空镜目录（可选，没有就全用口播画面）")
    ap.add_argument("--output", required=True)
    ap.add_argument("--plan", default=None, help="自定义 plan.json（想上知识卡动效时传）")
    ap.add_argument("--title", default="", help="封面标题，留空则从逐字稿自动提炼")
    ap.add_argument("--sub", default="", help="封面副标题，留空自动生成")
    ap.add_argument("--pill", default="", help="封面左上角小标签")
    ap.add_argument("--cover-mode", default="type", choices=["type", "card", "overlay"],
                    help="封面模式：type 排版知识卡（默认，无人物）/ card 圆形人物 / overlay 满幅图")
    ap.add_argument("--cover-chips", default="", help="封面关键词胶囊，逗号分隔（建议从脚本提炼 3 个）")
    ap.add_argument("--brand", default="", help="封面底部品牌名")
    ap.add_argument("--episode", default="EP.01", help="封面右上角期号")
    ap.add_argument("--cover-layout", default="corner", choices=["corner", "fullbody", "classic"], help="封面排布：corner 圆窗右下 / fullbody 半身贴底 / classic 居中圆")
    ap.add_argument("--cover-open", type=float, default=0.9, help="封面作为片头停留秒数，0=不插")
    ap.add_argument("--work", default=None, help="工程目录，默认 <输出目录>/_project")
    ap.add_argument("--keep-work", action="store_true", help="保留工程目录里的中间文件")
    ap.add_argument("--no-cover", action="store_true", help="不出封面")
    ap.add_argument("--ffmpeg", default=None)
    ap.add_argument("--ffprobe", default=None)
    ap.add_argument("--node", default=None)
    args = ap.parse_args()

    t_all = time.time()
    stamp = {}

    def mark(name, t0):
        stamp[name] = round(time.time() - t0, 1)
        print(f"   ⏱ {name} {stamp[name]}s")

    FF = find(args.ffmpeg, "FFMPEG", [DEFAULT_FF], "ffmpeg")
    FFPROBE = find(args.ffprobe, "FFPROBE", [DEFAULT_FFPROBE], "ffprobe")
    NODE = args.node or os.environ.get("NODE_EXE") or shutil.which("node")
    if not NODE:
        sys.exit("[错误] 找不到 node。用 --node 指定。")
    env = dict(os.environ, FFMPEG=FF, FFPROBE=FFPROBE, NODE_EXE=NODE)

    out = Path(args.output).resolve()
    work = Path(args.work).resolve() if args.work else out.parent / "_project"
    (work / "broll").mkdir(parents=True, exist_ok=True)

    # 1) 工程归位
    t = time.time()
    # 用 utf-8-sig 读，避免 Windows 记事本/PowerShell 写入的 BOM 混进字幕
    (work / "script.md").write_text(Path(args.script).read_text(encoding="utf-8-sig"), encoding="utf-8")
    if Path(args.talk).resolve() != (work / "talk.mp4").resolve():
        shutil.copyfile(args.talk, work / "talk.mp4")
    if args.broll:
        src = Path(args.broll)
        files = sorted(src.glob("*.mp4")) if src.is_dir() else [src]
        for i, f in enumerate(files, 1):
            dst = work / "broll" / f"{i:02d}_{f.stem.split('_')[-1]}.mp4"
            if not dst.exists():
                shutil.copyfile(f, dst)
    print(f"[1/6] 工程：{work}")
    mark("归位素材", t)

    # 2) 抽人声 + meta
    t = time.time()
    run([sys.executable, str(HERE / "prepare.py"), str(work)], env=env, echo=True)
    mark("抽人声", t)

    # 3) 剪辑表：默认自动生成，传了 --plan 就用自定义
    t = time.time()
    if args.plan:
        shutil.copyfile(args.plan, work / "plan.json")
        mode = "自定义 plan.json（含动效卡片）"
    else:
        run([sys.executable, str(HERE / "auto_plan.py"), str(work)], env=env, echo=True)
        mode = "自动剪辑表（口播 / 空镜 / 首幕钩子）"
    print(f"[2/6] 剪辑表：{mode}")
    mark("剪辑表", t)

    # 4) 对时
    t = time.time()
    p = run([sys.executable, str(HERE / "align.py"), str(work)], env=env)
    for line in (p.stdout or "").strip().splitlines():
        if "语速异常" in line or "[warn]" in line:
            print("   " + line)
    mark("对时", t)

    # 5) 渲染
    t = time.time()
    run([NODE, str(SKILL / "motion" / "assets" / "engine" / "render.mjs"), "--project", str(work)],
        env=env, cwd=str(SKILL))
    mark("渲染出片", t)

    # 6) 交付：成片 + 封面 + 时间轴
    t = time.time()
    rendered = work / "成片.mp4"
    if not rendered.exists():
        sys.exit("[错误] 渲染没有产出成片.mp4，看上面日志")
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(rendered, out)

    # 封面：默认按逐字稿自动提炼标题设计，并作为片头插进成片
    cover = out.with_suffix(".cover.jpg")
    if not args.no_cover:
        t_cover = time.time()
        run([sys.executable, str(SKILL / "cover" / "design.py"),
             "--mode", args.cover_mode, "--layout", args.cover_layout, "--talk", str(work / "talk.mp4"),
             "--chips", args.cover_chips, "--brand", args.brand, "--episode", args.episode,
             "--script", str(work / "script.md"), "--title", args.title,
             "--sub", args.sub, "--pill", args.pill,
             "--out", str(cover), "--ffmpeg", FF], echo=True)
        if args.cover_open > 0:
            with_cover = out.with_suffix(".withcover.mp4")
            run([sys.executable, str(SKILL / "cover" / "inject.py"),
                 "--video", str(out), "--cover", str(cover),
                 "--out", str(with_cover), "--seconds", str(args.cover_open),
                 "--ffmpeg", FF], echo=True)
            with_cover.replace(out)
        mark("封面设计+片头", t_cover)

    # 时间轴
    tl = json.loads((work / "timeline.json").read_text(encoding="utf-8"))
    plan = json.loads((work / "plan.json").read_text(encoding="utf-8"))
    scenes = []
    for i, (p_sc, s) in enumerate(zip(plan["scenes"], tl["scenes"]), 1):
        scenes.append({
            "no": i, "t0": s["t0"], "t1": s["t1"],
            "type": p_sc["type"], "template": p_sc.get("template"),
            "source": p_sc.get("clip", "talk.mp4"),
            "text": p_sc["text"],
            "captions": [{"t0": c["t0"], "t1": c["t1"], "zh": c["zh"]}
                         for c in tl["cues"] if c["scene"] == i - 1],
        })

    # 响度标准化到 -16 LUFS
    tmp = out.with_suffix(".loud.mp4")
    run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(out),
         "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(tmp)])
    tmp.replace(out)

    dur = 0.0
    pr = subprocess.run([FF, "-hide_banner", "-i", str(out)], capture_output=True, text=True,
                        encoding="utf-8", errors="replace")
    m = DUR_RE.search(pr.stderr)
    if m:
        dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))

    stats = {"video": str(out), "cover": str(cover) if cover.exists() else None,
             "mode": mode, "duration": round(dur, 2),
             "size_mb": round(out.stat().st_size / 1024 / 1024, 2),
             "wall_seconds": round(time.time() - t_all, 1),
             "stages": stamp, "scenes": scenes}
    (out.parent / "成片.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    mark("交付整理", t)

    if not args.keep_work:
        for sub in ("_stills", "_work", "segments", "clips"):
            shutil.rmtree(work / sub, ignore_errors=True)

    print(f"\n[6/6] 完成 → {out}")
    print(f"      {dur:.2f}s / {stats['size_mb']}MB / 剪辑表：{mode}")
    print(f"      全流程 {stats['wall_seconds']}s（渲染占 {stamp.get('渲染出片', 0)}s）")
    if cover.exists():
        print(f"      封面 → {cover}")


if __name__ == "__main__":
    main()



