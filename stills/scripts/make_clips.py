#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把门店图片批量做成 3~5 秒竖屏短片段（无字幕，可直接当素材二次剪辑）"""
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FF = os.environ.get(
    "FFMPEG",
    r"C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe",
)
W, H, FPS = 1080, 1920, 30
OUT = ROOT / "02_素材" / "短片段"
OUT.mkdir(parents=True, exist_ok=True)

# (图片, 时长秒, 运镜, 取景焦点)
PACK = [
    ("01.jpg", 4.0, "in",    [0.50, 0.45]),
    ("01.jpg", 3.5, "right", [0.42, 0.50]),
    ("02.jpg", 4.0, "left",  [0.48, 0.55]),
    ("04.jpg", 4.0, "in",    [0.50, 0.50]),
    ("06.jpg", 3.5, "up",    [0.50, 0.48]),
    ("07.jpg", 4.5, "in",    [0.50, 0.28]),
]


def zpexpr(move, n):
    if move == "in":
        return f"z='min(1.0+0.16*on/{n},1.16)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    if move == "left":
        return f"z='1.10':x='(iw-iw/zoom)*(on/{n})':y='ih/2-(ih/zoom/2)'"
    if move == "right":
        return f"z='1.10':x='(iw-iw/zoom)*(1-on/{n})':y='ih/2-(ih/zoom/2)'"
    if move == "up":
        return f"z='1.10':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(1-on/{n})'"
    return f"z='1.08':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"


lines = []
for i, (img, dur, move, (fx, fy)) in enumerate(PACK, 1):
    frames = int(round(dur * FPS))
    src = ROOT / "02_素材" / "原图" / img
    out = OUT / f"broll_{i:02d}_{img.replace('.jpg', '')}_{move}.mp4"
    vf = (
        f"crop=2*trunc(iw/2):2*trunc(ih*0.92/2):0:0,"
        f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,"
        f"crop={W*2}:{H*2}:(iw-{W*2})*{fx}:(ih-{H*2})*{fy},"
        f"zoompan={zpexpr(move, frames)}:d={frames}:s={W}x{H}:fps={FPS},"
        f"eq=contrast=1.05:saturation=1.06:brightness=0.012,vignette=PI/4.5,format=yuv420p"
    )
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
                    "-vf", vf, "-frames:v", str(frames), "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(FPS), str(out)],
                   check=True)
    lines.append(f"| {out.name} | {dur}s | {move} |")
    print("OK", out.name)

(OUT / "素材清单.md").write_text(
    "# 眼镜门店 · 3~5 秒竖屏短片段（1080×1920 / 30fps / H.264）\n\n"
    "由 Wikimedia Commons 的 CC0 / CC BY 照片加推拉运镜生成，无水印、无字幕，可直接进剪辑软件。\n\n"
    "| 文件 | 时长 | 运镜 |\n|---|---|---|\n" + "\n".join(lines) + "\n",
    encoding="utf-8",
)
print("done ->", OUT)
