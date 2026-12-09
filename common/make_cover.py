#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""make_cover.py — 生成 1080x1920 视频号封面（取口播原帧 + 高对比标题）

用法：
  python make_cover.py --talk 口播.mp4 --title "镜框越大，戴着越累？" \
      --sub "配镜避坑 · 60 秒讲清" --out 成片.cover.jpg [--time 38.5]

标题会自动按标点/长度拆成 1-2 行；不给标题时取口播中段一帧、无字封面。
"""
import argparse
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FF = r"C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
FONT_REG = "C:/Windows/Fonts/msyh.ttc"


def split_title(title, max_chars=7):
    """优先在标点后断行，否则按字数均分，最多两行"""
    if len(title) <= max_chars:
        return [title]
    for i, ch in enumerate(title):
        if ch in "，。？！、：； " and 0 < i < len(title) - 1:
            a, b = title[:i + 1].strip(), title[i + 1:].strip()
            if a and b:
                return [a, b]
    mid = (len(title) + 1) // 2
    return [title[:mid], title[mid:]]


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--talk", help="口播视频（从视频取帧）")
    g.add_argument("--image", help="图片（图文口播片用）")
    ap.add_argument("--title", default="", help="封面标题（留空则出无字封面）")
    ap.add_argument("--sub", default="", help="副标题，可留空")
    ap.add_argument("--out", required=True)
    ap.add_argument("--time", type=float, default=None, help="截帧秒数，默认取视频 60% 处")
    ap.add_argument("--ffmpeg", default=FF)
    args = ap.parse_args()

    tmp = Path(args.out).with_suffix(".frame.jpg")
    if args.image:
        # 图片模式：直接铺满画幅
        subprocess.run([args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                        "-i", str(args.image), "-frames:v", "1",
                        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1",
                        str(tmp)], check=True)
    else:
        talk = Path(args.talk)
        t = args.time
        if t is None:
            # 取 60% 处，通常是人讲得最自然的位置
            p = subprocess.run([args.ffmpeg, "-hide_banner", "-i", str(talk)],
                               capture_output=True, text=True, errors="replace")
            import re
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", p.stderr)
            dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 10.0
            t = round(dur * 0.6, 2)
        subprocess.run([args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", str(t),
                        "-i", str(talk), "-frames:v", "1",
                        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1",
                        str(tmp)], check=True)

    canvas = Image.open(tmp).convert("RGB")
    tmp.unlink(missing_ok=True)

    if args.title:
        # 中下部压一层柔和暗场，保证标题对比度（不遮脸）
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        top = int(H * 0.52)
        for y in range(top, H):
            a = int(150 * min(1.0, (y - top) / (H * 0.22)))
            od.line([(0, y), (W, y)], fill=(12, 22, 32, a))
        canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")

        draw = ImageDraw.Draw(canvas)
        lines = split_title(args.title)
        size = 132 if max(len(l) for l in lines) <= 7 else 104
        f_title = ImageFont.truetype(FONT_BOLD, size)
        y0 = int(H * (0.60 if len(lines) > 1 else 0.64))
        step = int(size * 1.28)
        for i, line in enumerate(lines):
            bb = draw.textbbox((0, 0), line, font=f_title)
            x = (W - (bb[2] - bb[0])) / 2
            for dx, dy in ((3, 5), (2, 3)):
                draw.text((x + dx, y0 + i * step + dy), line, font=f_title, fill=(0, 0, 0))
            draw.text((x, y0 + i * step), line, font=f_title, fill=(255, 255, 255))
        # 标题下一条琥珀短线
        bb = draw.textbbox((0, 0), lines[-1], font=f_title)
        uw = int((bb[2] - bb[0]) * 0.42)
        ux = (W - uw) / 2
        uy = y0 + (len(lines) - 1) * step + int(size * 1.12)
        draw.rounded_rectangle([ux, uy, ux + uw, uy + 9], radius=5, fill=(190, 138, 46))

        if args.sub:
            f_sub = ImageFont.truetype(FONT_REG, 46)
            bb = draw.textbbox((0, 0), args.sub, font=f_sub)
            draw.text(((W - (bb[2] - bb[0])) / 2, uy + 44), args.sub, font=f_sub, fill=(238, 238, 238))

    canvas.save(args.out, quality=92)
    src = f"图片 {Path(args.image).name}" if args.image else f"截帧 {args.time or '60%'}s"
    print(f"[ok] 封面 → {args.out}  ({W}x{H}, {src})")


if __name__ == "__main__":
    main()
