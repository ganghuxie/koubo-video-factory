#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""inject.py — 把封面图作为片头放进成片（前面补等长静音，音画不错位）

用法：
  python cover/inject.py --video 成片.mp4 --cover 封面.jpg --out 成片_带封面.mp4 [--seconds 0.9]

这样做的好处：
- 用户打开视频第一帧就是设计好的封面，平台抓帧缩略图也和封面一致
- 片头静音 0.9 秒，口播不会盖在封面上
"""
import argparse
import subprocess
import sys
from pathlib import Path

FF = r"C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--cover", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=0.9, help="封面停留秒数，0 表示不插")
    ap.add_argument("--ffmpeg", default=FF)
    args = ap.parse_args()

    if args.seconds <= 0:
        Path(args.out).write_bytes(Path(args.video).read_bytes())
        print("[skip] 封面停留 0s，直接复制成片")
        return

    ms = int(args.seconds * 1000)
    cmd = [
        args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-loop", "1", "-t", f"{args.seconds:.3f}", "-i", args.cover,
        "-i", args.video,
        "-filter_complex",
        # 封面标准化 → 主片标准化 → 视频拼接；音频整体后移（补静音）
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
        "setsar=1,fps=30,format=yuv420p[c];"
        "[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
        "setsar=1,fps=30,format=yuv420p[m];"
        "[c][m]concat=n=2:v=1:a=0[v];"
        f"[1:a]adelay={ms}|{ms},apad=whole_dur=100000[a]",
        "-map", "[v]", "-map", "[a]", "-shortest",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        args.out,
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        sys.exit("[错误] 封面注入失败：\n" + p.stderr[-1500:])
    print(f"[ok] 片头封面 {args.seconds}s 已注入 → {args.out}")


if __name__ == "__main__":
    main()
