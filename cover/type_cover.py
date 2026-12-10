#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""type_cover.py — 无人物 · 纯排版知识卡封面（1080×1920，默认封面）

这是 koubo-video-factory 的默认封面样式：不放口播人脸，靠排版把内容说清楚。
设计语言与动效片一致：暖白底 / 墨蓝主色 / 专业青强调 / 琥珀短线 / 底部墨蓝色带。

结构：
  标签 pill + 期号 EP
  线框眼镜（主题符号）
  双色大标题（自动从逐字稿提炼，或 --title 指定）
  琥珀短线 + 副标题（可选）
  关键词胶囊（可选，建议由 agent 从脚本提炼 3 个要点）
  底部墨蓝色带：品牌名

CLI：
  python cover/type_cover.py --script 逐字稿.md --out 封面.jpg
  python cover/type_cover.py --title "镜框越大，戴着越累？" --sub "高度近视配镜，先看这 3 件事" \
      --chips "框型,鼻托,镜片" --brand "配镜避坑指南" --out 封面.jpg

作为模块：
  from type_cover import render
  render(lines=[...], chips=[...], out="封面.jpg")
"""
import argparse
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
BG = (247, 245, 241)
INK = (20, 48, 74)
TEAL = (31, 122, 120)
AMBER = (190, 138, 46)
GRAY = (122, 128, 134)
LINE = (226, 221, 212)
BAND = INK

FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
FONT_REG = "C:/Windows/Fonts/msyh.ttc"

QUESTION = "？?"
HOOK_WORDS = ["千万别", "为什么", "别", "其实", "结果", "真相", "注意", "一定", "反而"]
POINT_WORDS = ["三件事", "3 件事", "三点", "3 点", "几步", "3 步", "先看", "记住", "关键"]


def autotitle(lines, max_line=6):
    """挑最有钩子的一句，压成 ≤max_line 字的两行"""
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
        best = (lines[0] if lines else "配镜避坑").strip("。！？")

    clauses = [c.strip("，。！？、；：") for c in re.split(r"[，。！？、；：]", best) if c.strip()]
    if len(clauses) > 1:
        def hk(c):
            s = 0
            if any(w in c for w in HOOK_WORDS):
                s += 3
            if any(q in c for q in QUESTION):
                s += 2
            if 4 <= len(c) <= 10:
                s += 3
            return s
        pick = max(clauses, key=hk)
        if len(pick) <= max_line * 2:
            best = pick

    best = best.rstrip("？?")
    if len(best) <= max_line:
        return [best]
    mid = (len(best) + 1) // 2
    for cand in (mid, mid + 1, mid - 1):
        if 2 <= cand <= len(best) - 2:
            return [best[:cand], best[cand:]]
    return [best]


def autosub(lines):
    """从稿子里找一句“清单感”的话当副标题，找不到返回空"""
    for ln in lines:
        s = ln.strip().rstrip("。！？")
        if any(w in s for w in POINT_WORDS) and 6 <= len(s) <= 18:
            return s
    return ""


def draw_glasses(d, cx, cy, w=205, h=145, gap=40, stroke=8):
    """线框眼镜：圆角矩形镜片 + 细鼻梁 + 细镜腿"""
    r = 44
    half = w // 2
    for sign in (-1, 1):
        lx = cx + sign * (half + gap // 2)
        box = [lx - half, cy - h // 2, lx + half, cy + h // 2]
        d.rounded_rectangle(box, radius=r, outline=INK, width=stroke)
        d.arc([box[0] + 16, box[1] + 14, box[2] - 16, box[3] - 14], start=198, end=242,
              fill=TEAL, width=5)
        d.line([(lx + sign * (half - 6), cy - h // 2 + 26),
                (lx + sign * (half + 88), cy - h // 2 - 6)], fill=INK, width=stroke)
    d.arc([cx - gap // 2 - 10, cy - h // 2 + 2, cx + gap // 2 + 10, cy - h // 2 + 56],
          start=195, end=345, fill=INK, width=stroke)


def _title_font(title, base=150, max_width=W - 192):
    size = base
    while size > 96:
        f = ImageFont.truetype(FONT_BOLD, size)
        if max(f.getbbox(l)[2] - f.getbbox(l)[0] for l in title) <= max_width:
            return f, size
        size -= 8
    return ImageFont.truetype(FONT_BOLD, 96), 96


def render(lines=None, title="", sub="", pill="配镜避坑", chips=None,
           episode="EP.01", brand="配镜避坑指南", out="cover.jpg"):
    lines = lines or []
    tlines = autotitle([title]) if str(title).strip() else autotitle(lines)
    sub = str(sub).strip() or (autosub(lines) if not str(title).strip() else "")
    chips = [c.strip() for c in (chips or []) if c and c.strip()]

    canvas = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(canvas)

    for x in range(0, W, 90):
        d.line([(x, 0), (x, H)], fill=(243, 240, 234), width=1)
    for y in range(0, H, 90):
        d.line([(0, y), (W, y)], fill=(243, 240, 234), width=1)

    d.rounded_rectangle([44, 44, W - 44, H - 44], radius=6, outline=LINE, width=2)

    f_pill = ImageFont.truetype(FONT_BOLD, 34)
    bb = d.textbbox((0, 0), pill, font=f_pill)
    d.rounded_rectangle([96, 132, 96 + (bb[2] - bb[0]) + 56, 132 + (bb[3] - bb[1]) + 36],
                        radius=30, fill=INK)
    d.text((124 - bb[0], 150 - bb[1]), pill, font=f_pill, fill=(255, 255, 255))
    f_ep = ImageFont.truetype(FONT_REG, 30)
    bbe = d.textbbox((0, 0), episode, font=f_ep)
    d.text((W - 96 - (bbe[2] - bbe[0]), 148), episode, font=f_ep, fill=(160, 156, 148))

    draw_glasses(d, W // 2, 452)

    # 内容块纵向自适应：按标题/副标题/胶囊的实际高度，在图标和底部色带之间居中
    f_title, size = _title_font(tlines)
    step = int(size * 1.26)
    block_h = len(tlines) * step + 22 + 14 + 40
    if sub:
        block_h += 84
    if chips:
        block_h += 96
    band_top_pre = H - 300
    y = int(max(640, min(980, 560 + (band_top_pre - 560 - block_h) / 2)))

    for i, line in enumerate(tlines):
        d.text((96, y + i * step), line, font=f_title, fill=INK if i == 0 else TEAL)

    cursor = y + len(tlines) * step + 22
    d.rounded_rectangle([100, cursor, 310, cursor + 14], radius=7, fill=AMBER)
    cursor += 52

    if sub:
        f_sub = ImageFont.truetype(FONT_REG, 46)
        d.text((100, cursor), sub, font=f_sub, fill=GRAY)
        cursor += 84

    if chips:
        cursor += 24
        cx = 100
        f_chip = ImageFont.truetype(FONT_REG, 36)
        for i, c in enumerate(chips[:3]):
            label = f"{i + 1:02d}  {c}"
            cb = d.textbbox((0, 0), label, font=f_chip)
            cw = cb[2] - cb[0] + 44
            d.rounded_rectangle([cx, cursor, cx + cw, cursor + 72], radius=36,
                                outline=(206, 200, 190), width=2)
            d.text((cx + 22 - cb[0], cursor + 16 - cb[1]), label, font=f_chip, fill=INK)
            cx += cw + 20

    band_top = H - 300
    d.rectangle([0, band_top, W, H], fill=BAND)
    d.rectangle([0, band_top, W, band_top + 8], fill=AMBER)
    f_brand = ImageFont.truetype(FONT_BOLD, 46)
    d.text((96, band_top + 118), brand, font=f_brand, fill=(255, 255, 255))
    d.polygon([(W - 150, H - 96), (W - 72, H - 96), (W - 72, H - 174)], fill=TEAL)

    canvas.save(out, quality=94)
    print(f"[ok] 排版封面 → {out}  标题：{' / '.join(tlines)}" + (f"  副标：{sub}" if sub else ""))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script")
    ap.add_argument("--title", default="")
    ap.add_argument("--sub", default="")
    ap.add_argument("--pill", default="配镜避坑")
    ap.add_argument("--chips", default="", help="关键词，逗号分隔，最多 3 个")
    ap.add_argument("--episode", default="EP.01")
    ap.add_argument("--brand", default="配镜避坑指南")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    lines = []
    if args.script and Path(args.script).exists():
        lines = [l.strip() for l in Path(args.script).read_text(encoding="utf-8-sig").splitlines()
                 if l.strip() and not l.strip().startswith("#")]
    chips = [c.strip() for c in args.chips.split(",") if c.strip()]
    render(lines=lines, title=args.title, sub=args.sub, pill=args.pill, chips=chips,
           episode=args.episode, brand=args.brand, out=args.out)


if __name__ == "__main__":
    main()


