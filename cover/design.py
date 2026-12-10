#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""design.py — 视频号封面设计（默认自动从逐字稿提炼标题）

两种版式：
  card     暖白卡片 + 双色标题 + 圆形人物（适合真人口播片）
  overlay  满幅画面 + 压暗渐变 + 标题（适合图片/无人物素材）

用法：
  python cover/design.py --mode card --talk 口播.mp4 --script 逐字稿.md --out cover.jpg
  python cover/design.py --mode overlay --image 首图.jpg --script 逐字稿.md --out cover.jpg
可选：--title "指定标题" --sub "副标题" --time 38.5（取帧秒数）
"""
import argparse
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H = 1080, 1920
FF = r"C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"

# 与动效片同一套色板
BG = (247, 245, 241)
INK = (20, 48, 74)
TEAL = (31, 122, 120)
AMBER = (190, 138, 46)
GRAY = (110, 118, 126)

FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
FONT_REG = "C:/Windows/Fonts/msyh.ttc"


# ---------------- 标题提炼 ----------------
QUESTION = "？?"
HOOK_WORDS = ["千万别", "为什么", "别", "其实", "结果", "真相", "注意", "一定", "反而"]


def autotitle(lines, max_line=9):
    """从逐字稿里挑最有钩子的一句，压成 ≤max_line 字的两行"""
    best, best_score = None, -1
    for ln in lines:
        s = re.sub(r"[。！？；…—]+$", "", ln.strip())
        if len(s) < 6:
            continue
        score = 0
        if any(q in ln for q in QUESTION):
            score += 3
        if re.search(r"\d", ln):
            score += 2
        if any(w in ln for w in HOOK_WORDS):
            score += 2
        if 8 <= len(s) <= 18:
            score += 2
        if len(s) > 24:
            score -= 3
        if score > best_score:
            best, best_score = s, score
    if not best:
        best = lines[0].strip("。！？") if lines else "配镜避坑"

    # 按标点切两行，否则取中点
    for i, ch in enumerate(best):
        if ch in "，。！？、；：" and 3 <= i <= len(best) - 3:
            a, b = best[:i], best[i + 1:]
            if len(a) <= max_line and len(b) <= max_line:
                return [a, b]
    if len(best) <= max_line:
        return [best]
    mid = (len(best) + 1) // 2
    return [best[:mid], best[mid:]]


# ---------------- 底图 ----------------
def frame_from_video(ff, talk, time_s, out):
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", str(time_s),
                    "-i", str(talk), "-frames:v", "1",
                    "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1",
                    str(out)], check=True)
    return Image.open(out).convert("RGB")


def video_duration(ff, path):
    p = subprocess.run([ff, "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", p.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 30.0


def circle_portrait(frame, size, center=(0.5, 0.33), ring=TEAL, crop_side=None):
    """从整帧里裁一个圆形人像，带描边"""
    side = crop_side or int(frame.width * 0.55)
    cx, cy = int(frame.width * center[0]), int(frame.height * center[1])
    box = (max(0, cx - side // 2), max(0, cy - side // 2),
           min(frame.width, cx + side // 2), min(frame.height, cy + side // 2))
    crop = frame.crop(box).resize((size * 2, size * 2), Image.LANCZOS)

    mask = Image.new("L", (size * 2, size * 2), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size * 2 - 1, size * 2 - 1], fill=255)
    out = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    out.paste(crop, (0, 0), mask)

    ring_w = 10
    d = ImageDraw.Draw(out)
    d.ellipse([ring_w // 2, ring_w // 2, size * 2 - ring_w // 2, size * 2 - ring_w // 2],
              outline=ring, width=ring_w)
    return out.resize((size, size), Image.LANCZOS)


# ---------------- 版式 ----------------
def draw_card(title, sub, pill, portrait, out_path):
    canvas = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(canvas)

    # 极浅的底部色块，避免死板
    for y in range(int(H * 0.62), H):
        t = (y - H * 0.62) / (H * 0.38)
        d.line([(0, y), (W, y)], fill=(int(BG[0] - 6 * t), int(BG[1] - 6 * t), int(BG[2] - 8 * t)))

    x = 96
    # 顶部 pill
    if pill:
        f_pill = ImageFont.truetype(FONT_BOLD, 34)
        bb = d.textbbox((0, 0), pill, font=f_pill)
        pw, ph = bb[2] - bb[0], bb[3] - bb[1]
        d.rounded_rectangle([x, 150, x + pw + 56, 150 + ph + 38], radius=32, fill=INK)
        d.text((x + 28, 150 + 19 - bb[1]), pill, font=f_pill, fill=(255, 255, 255))

    # 标题
    f_title = ImageFont.truetype(FONT_BOLD, 118)
    y = 420
    for i, line in enumerate(title):
        color = INK if i == 0 else TEAL
        d.text((x, y + i * 156), line, font=f_title, fill=color)

    # 琥珀短线
    ry = y + len(title) * 156 - 20
    d.rounded_rectangle([x + 4, ry, x + 150, ry + 12], radius=6, fill=AMBER)

    # 副标题
    if sub:
        f_sub = ImageFont.truetype(FONT_REG, 46)
        d.text((x + 4, ry + 44), sub, font=f_sub, fill=GRAY)

    # 圆形人像
    if portrait:
        p = portrait
        canvas.paste(p, ((W - p.width) // 2, int(H * 0.60)), p)

    # 底部细字
    f_foot = ImageFont.truetype(FONT_REG, 30)
    foot = "完整版在视频里"
    bb = d.textbbox((0, 0), foot, font=f_foot)
    d.text(((W - (bb[2] - bb[0])) // 2, H - 110), foot, font=f_foot, fill=(150, 156, 162))

    canvas.save(out_path, quality=93)
    return canvas


def draw_overlay(base, title, sub, pill, out_path):
    canvas = base.filter(ImageFilter.GaussianBlur(3)).convert("RGB")

    # 上压下提，保证文字对比
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for y in range(int(H * 0.30), H):
        a = int(190 * min(1.0, (y - H * 0.30) / (H * 0.30)))
        od.line([(0, y), (W, y)], fill=(8, 16, 26, a))
    for y in range(0, int(H * 0.22)):
        a = int(120 * (1 - y / (H * 0.22)))
        od.line([(0, y), (W, y)], fill=(8, 16, 26, a))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), ov).convert("RGB")

    d = ImageDraw.Draw(canvas)
    x = 96
    if pill:
        f_pill = ImageFont.truetype(FONT_BOLD, 34)
        bb = d.textbbox((0, 0), pill, font=f_pill)
        d.rounded_rectangle([x, 150, x + (bb[2] - bb[0]) + 56, 150 + (bb[3] - bb[1]) + 38],
                            radius=32, fill=(255, 255, 255))
        d.text((x + 28, 169 - bb[1]), pill, font=f_pill, fill=INK)

    f_title = ImageFont.truetype(FONT_BOLD, 112)
    y = int(H * 0.50)
    for i, line in enumerate(title):
        for dx, dy in ((3, 5), (2, 3)):
            d.text((x + dx, y + i * 148 + dy), line, font=f_title, fill=(0, 0, 0))
        d.text((x, y + i * 148), line, font=f_title, fill=(255, 255, 255))

    ry = y + len(title) * 148 - 6
    d.rounded_rectangle([x + 4, ry, x + 150, ry + 12], radius=6, fill=AMBER)
    if sub:
        f_sub = ImageFont.truetype(FONT_REG, 46)
        d.text((x + 4, ry + 40), sub, font=f_sub, fill=(235, 235, 235))

    canvas.save(out_path, quality=93)
    return canvas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["card", "overlay"], default="card")
    ap.add_argument("--talk", help="口播视频（card 模式取人像、overlay 模式也可取帧）")
    ap.add_argument("--image", help="图片（overlay 模式底图）")
    ap.add_argument("--script", help="逐字稿，用来提炼标题")
    ap.add_argument("--title", default="", help="指定标题，留空自动提炼")
    ap.add_argument("--sub", default="", help="副标题，留空自动生成")
    ap.add_argument("--pill", default="", help="左上角小标签")
    ap.add_argument("--time", type=float, default=None, help="取帧秒数")
    ap.add_argument("--portrait-y", type=float, default=0.36, help="圆形人像的纵向取景中心 0~1")
    ap.add_argument("--portrait-side", type=float, default=0.55, help="圆形人像取景框占画面宽度的比例")
    ap.add_argument("--out", required=True)
    ap.add_argument("--ffmpeg", default=FF)
    args = ap.parse_args()

    lines = []
    if args.script and Path(args.script).exists():
        lines = [l.strip() for l in Path(args.script).read_text(encoding="utf-8-sig").splitlines()
                 if l.strip() and not l.strip().startswith("#")]
    title = args.title.strip() if args.title else ""
    tlines = autotitle(lines) if not title else autotitle([title])
    sub = args.sub.strip()
    if not sub and lines:
        sub = f"{len(lines)} 句话 · 一次讲清"

    if args.mode == "card":
        if not args.talk:
            raise SystemExit("[错误] card 模式需要 --talk")
        dur = video_duration(args.ffmpeg, args.talk)
        t = args.time if args.time is not None else round(dur * 0.55, 2)
        tmp = Path(args.out).with_suffix(".src.jpg")
        frame = frame_from_video(args.ffmpeg, args.talk, t, tmp)
        tmp.unlink(missing_ok=True)
        portrait = circle_portrait(frame, 470, center=(0.5, args.portrait_y),
                                   crop_side=int(W * args.portrait_side))
        draw_card(tlines, sub, args.pill, portrait, args.out)
    else:
        if args.image:
            base = ImageOps.fit(Image.open(args.image).convert("RGB"), (W, H), Image.LANCZOS)
        elif args.talk:
            dur = video_duration(args.ffmpeg, args.talk)
            tmp = Path(args.out).with_suffix(".src.jpg")
            base = frame_from_video(args.ffmpeg, args.talk,
                                    args.time if args.time is not None else round(dur * 0.55, 2), tmp)
            tmp.unlink(missing_ok=True)
        else:
            raise SystemExit("[错误] overlay 模式需要 --image 或 --talk")
        draw_overlay(base, tlines, sub, args.pill, args.out)

    print(f"[ok] 封面 → {args.out}  标题：{' / '.join(tlines)}  副标：{sub}")


if __name__ == "__main__":
    main()


