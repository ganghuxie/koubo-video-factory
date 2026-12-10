#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""design.py — 视频号封面设计（默认自动从逐字稿提炼标题）

三种版式（--layout）：
  corner    文字左上 + 圆形人像右下（默认，和片中的圆窗呼应）
  fullbody  文字在上 + 半身像贴底（人物更有存在感）
  classic   文字在上 + 居中圆形人像（留白较多，适合短标题）

用法：
  python cover/design.py --mode card --talk 口播.mp4 --script 逐字稿.md --out cover.jpg
  python cover/design.py --mode card --talk 口播.mp4 --script 逐字稿.md --layout fullbody --out cover.jpg
  python cover/design.py --mode overlay --image 首图.jpg --script 逐字稿.md --out cover.jpg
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

QUESTION = "？?"
HOOK_WORDS = ["千万别", "为什么", "别", "其实", "结果", "真相", "注意", "一定", "反而"]


# ---------------- 标题提炼 ----------------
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

    # 先看整句能不能干净地切成两行（按标点），且不要比 max_line 长太多
    for i, ch in enumerate(best):
        if ch in "，。！？、；：" and 3 <= i <= len(best) - 3:
            a, b = best[:i].strip("，。！？、；："), best[i + 1:].strip()
            if len(a) <= max_line and len(b) <= max_line:
                return [a, b]

    # 整句太长：优先挑出含钩子的那个短语当标题（封面标题宜短）
    clauses = [c.strip() for c in re.split(r"[，。！？、；：]", best) if c.strip()]
    if len(clauses) > 1:
        def hook_score(c):
            sc = 0
            if any(w in c for w in HOOK_WORDS):
                sc += 3
            if any(q in c for q in QUESTION):
                sc += 2
            if 5 <= len(c) <= 12:
                sc += 3
            return sc
        pick = max(clauses, key=hook_score)
        if len(pick) <= max_line * 2:
            best = pick

    if len(best) <= max_line:
        return [best]
    # 避免把常见词切断：向左右找一个安全切点
    mid = (len(best) + 1) // 2
    for delta in range(0, 4):
        for cand in (mid - delta, mid + delta):
            if 3 <= cand <= len(best) - 3:
                left, right = best[:cand], best[cand:]
                if not any(w in left[-1] + right[0] for w in ["千万", "别", "其实", "为什", "么"]) and \
                   not any(left.endswith(w) or right.startswith(w) for w in ["千万别", "为什么", "其实"]):
                    return [left, right]
    return [best[:mid], best[mid:]]


# ---------------- 取帧 ----------------
def video_duration(ff, path):
    p = subprocess.run([ff, "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", p.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 30.0


def frame_from_video(ff, talk, time_s, out):
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", str(time_s),
                    "-i", str(talk), "-frames:v", "1",
                    "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1",
                    str(out)], check=True)
    return Image.open(out).convert("RGB")


def circle_portrait(frame, size, center=(0.5, 0.40), ring=TEAL, crop_side=None):
    """方形取景 → 圆形，头部留上半圈呼吸空间"""
    side = crop_side or int(frame.width * 0.72)
    cx, cy = int(frame.width * center[0]), int(frame.height * center[1])
    half = side // 2
    box = (max(0, cx - half), max(0, cy - half), min(frame.width, cx + half), min(frame.height, cy + half))
    crop = frame.crop(box).resize((size * 2, size * 2), Image.LANCZOS)

    mask = Image.new("L", (size * 2, size * 2), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size * 2 - 1, size * 2 - 1], fill=255)
    out = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    out.paste(crop, (0, 0), mask)
    d = ImageDraw.Draw(out)
    d.ellipse([5, 5, size * 2 - 6, size * 2 - 6], outline=ring, width=10)
    return out.resize((size, size), Image.LANCZOS)


def body_portrait(frame, width, top_ratio=0.40, fade=200):
    """半身像：从画面 top_ratio 处裁到底，铺满宽度，顶部渐隐"""
    y0 = int(frame.height * top_ratio)
    body = frame.crop((0, y0, frame.width, frame.height))
    scale = width / body.width
    body = body.resize((width, int(body.height * scale)), Image.LANCZOS)

    mask = Image.new("L", body.size, 255)
    md = ImageDraw.Draw(mask)
    for y in range(min(fade, body.height)):
        md.line([(0, y), (body.width, y)], fill=int(255 * y / fade))
    out = Image.new("RGBA", body.size, (0, 0, 0, 0))
    out.paste(body, (0, 0), mask)
    return out


# ---------------- 通用小件 ----------------
def _title_font(title, base=112, max_width=W - 192):
    for size in (base, 104, 96, 88, 80):
        f = ImageFont.truetype(FONT_BOLD, size)
        if max(f.getbbox(l)[2] - f.getbbox(l)[0] for l in title) <= max_width:
            return f, size
    return ImageFont.truetype(FONT_BOLD, 80), 80


def _bg_gradient(canvas, start_ratio=0.55):
    d = ImageDraw.Draw(canvas)
    for y in range(int(H * start_ratio), H):
        t = (y - H * start_ratio) / (H * (1 - start_ratio))
        d.line([(0, y), (W, y)], fill=(int(BG[0] - 7 * t), int(BG[1] - 7 * t), int(BG[2] - 9 * t)))


def _pill(d, text, x, y):
    if not text:
        return
    f = ImageFont.truetype(FONT_BOLD, 34)
    bb = d.textbbox((0, 0), text, font=f)
    d.rounded_rectangle([x, y, x + (bb[2] - bb[0]) + 56, y + (bb[3] - bb[1]) + 38], radius=32, fill=INK)
    d.text((x + 28, y + 19 - bb[1]), text, font=f, fill=(255, 255, 255))


def _title_block(d, title, x, y, base=112, color2=TEAL):
    f_title, size = _title_font(title, base=base)
    step = int(size * 1.34)
    for i, line in enumerate(title):
        d.text((x, y + i * step), line, font=f_title, fill=INK if i == 0 else color2)
    return y + len(title) * step


def _sub_and_rule(d, sub, x, y):
    d.rounded_rectangle([x + 4, y, x + 150, y + 12], radius=6, fill=AMBER)
    if sub:
        f_sub = ImageFont.truetype(FONT_REG, 46)
        d.text((x + 4, y + 46), sub, font=f_sub, fill=GRAY)
    return y + (46 + 56 if sub else 12)


# ---------------- 版式 ----------------
def draw_corner(title, sub, pill, frame, out_path):
    """文字左上 + 圆形人像右下（默认）"""
    canvas = Image.new("RGB", (W, H), BG)
    _bg_gradient(canvas, 0.60)
    d = ImageDraw.Draw(canvas)

    x = 96
    _pill(d, pill, x, 168)
    y_end = _title_block(d, title, x, 384)
    _sub_and_rule(d, sub, x, y_end + 6)

    portrait = circle_portrait(frame, 470, center=(0.5, 0.40))
    canvas.paste(portrait, (W - 470 - 96, H - 470 - 230), portrait)

    f_foot = ImageFont.truetype(FONT_REG, 30)
    d.text((96, H - 140), "完整版在视频里", font=f_foot, fill=(150, 156, 162))
    canvas.save(out_path, quality=93)
    return canvas


def draw_fullbody(title, sub, pill, frame, out_path):
    """文字在上 + 半身像贴底（人像顶部渐隐融进背景）"""
    canvas = Image.new("RGB", (W, H), BG)
    _bg_gradient(canvas, 0.50)

    body = body_portrait(frame, width=920, top_ratio=0.22, fade=170)
    canvas.paste(body, ((W - body.width) // 2, H - body.height), body)

    d = ImageDraw.Draw(canvas)
    x = 96
    _pill(d, pill, x, 170)
    y_end = _title_block(d, title, x, 250, base=118)
    _sub_and_rule(d, sub, x, y_end + 2)
    canvas.save(out_path, quality=93)
    return canvas


def draw_classic(title, sub, pill, frame, out_path):
    """文字在上 + 居中圆形人像（取景放宽、间距收紧）"""
    canvas = Image.new("RGB", (W, H), BG)
    _bg_gradient(canvas, 0.62)
    d = ImageDraw.Draw(canvas)

    x = 96
    _pill(d, pill, x, 168)
    y_end = _title_block(d, title, x, 372)
    _sub_and_rule(d, sub, x, y_end + 6)

    portrait = circle_portrait(frame, 520, center=(0.5, 0.40))
    canvas.paste(portrait, ((W - 520) // 2, int(H * 0.56)), portrait)

    f_foot = ImageFont.truetype(FONT_REG, 30)
    bb = d.textbbox((0, 0), "完整版在视频里", font=f_foot)
    d.text(((W - (bb[2] - bb[0])) // 2, H - 110), "完整版在视频里", font=f_foot, fill=(150, 156, 162))
    canvas.save(out_path, quality=93)
    return canvas


def draw_overlay(base, title, sub, pill, out_path):
    canvas = base.filter(ImageFilter.GaussianBlur(3)).convert("RGB")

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
    _pill(d, pill, x, 150)

    f_title, size = _title_font(title, base=112)
    step = int(size * 1.32)
    y = int(H * 0.50)
    for i, line in enumerate(title):
        for dx, dy in ((3, 5), (2, 3)):
            d.text((x + dx, y + i * step + dy), line, font=f_title, fill=(0, 0, 0))
        d.text((x, y + i * step), line, font=f_title, fill=(255, 255, 255))

    y_end = y + len(title) * step - 8
    d.rounded_rectangle([x + 4, y_end, x + 150, y_end + 12], radius=6, fill=AMBER)
    if sub:
        f_sub = ImageFont.truetype(FONT_REG, 46)
        d.text((x + 4, y_end + 40), sub, font=f_sub, fill=(235, 235, 235))

    canvas.save(out_path, quality=93)
    return canvas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["type", "card", "overlay"], default="type",
                    help="type 排版知识卡（默认，无人物）/ card 圆形人物 / overlay 满幅图")
    ap.add_argument("--layout", choices=["corner", "fullbody", "classic"], default="corner",
                    help="card 版式排布：corner 圆窗右下 / fullbody 半身贴底 / classic 居中圆")
    ap.add_argument("--talk", help="口播视频")
    ap.add_argument("--image", help="图片（overlay 模式底图）")
    ap.add_argument("--script", help="逐字稿，用来提炼标题")
    ap.add_argument("--title", default="", help="指定标题，留空自动提炼")
    ap.add_argument("--sub", default="", help="副标题，留空自动生成")
    ap.add_argument("--pill", default="", help="左上角小标签")
    ap.add_argument("--chips", default="", help="type 模式的关键词胶囊，逗号分隔（建议 3 个）")
    ap.add_argument("--brand", default="", help="type 模式底部品牌名")
    ap.add_argument("--episode", default="EP.01", help="type 模式右上角期号")
    ap.add_argument("--time", type=float, default=None, help="取帧秒数")
    ap.add_argument("--portrait-y", type=float, default=0.40, help="人像纵向取景中心 0~1")
    ap.add_argument("--portrait-side", type=float, default=0.72, help="人像取景框占画面宽度比例")
    ap.add_argument("--out", required=True)
    ap.add_argument("--ffmpeg", default=FF)
    args = ap.parse_args()

    lines = []
    if args.script and Path(args.script).exists():
        lines = [l.strip() for l in Path(args.script).read_text(encoding="utf-8-sig").splitlines()
                 if l.strip() and not l.strip().startswith("#")]
    title = args.title.strip()
    tlines = autotitle([title] if title else lines)
    sub = args.sub.strip() or (f"{len(lines)} 句话 · 一次讲清" if lines else "")

    if args.mode == "type":
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parent))
        import type_cover
        chips = [c.strip() for c in args.chips.split(",") if c.strip()]
        type_cover.render(lines=lines, title=args.title, sub=args.sub,
                          pill=args.pill or "配镜避坑", chips=chips,
                          episode=args.episode, brand=args.brand or "配镜避坑指南",
                          out=args.out)
        return

    if args.mode == "card":
        if not args.talk:
            raise SystemExit("[错误] card 模式需要 --talk")
        dur = video_duration(args.ffmpeg, args.talk)
        t = args.time if args.time is not None else round(dur * 0.55, 2)
        tmp = Path(args.out).with_suffix(".src.jpg")
        frame = frame_from_video(args.ffmpeg, args.talk, t, tmp)
        tmp.unlink(missing_ok=True)
        draw = {"corner": draw_corner, "fullbody": draw_fullbody, "classic": draw_classic}[args.layout]
        draw(tlines, sub, args.pill, frame, args.out)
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

    print(f"[ok] 封面({args.mode}/{args.layout}) → {args.out}  标题：{' / '.join(tlines)}  副标：{sub}")


if __name__ == "__main__":
    main()




