#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""edit.py — 图文口播片（Photo Talk）自动成片

一条命令：逐字稿 + 图片素材 → 1080x1920 竖屏成片（AI 配音 + 图片推拉运镜 + 逐句字幕 + BGM）

用法：
  python stills/scripts/edit.py --script 脚本.md --images 图片目录 --output 输出/成片.mp4
                                [--title "封面标题"] [--voice-rate 7] [--no-bgm]
                                [--ffmpeg 路径] [--node 路径]

产物：成片.mp4 / 成片.cover.jpg（给了 --title 时）/ 成片.json
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent.parent
DEFAULT_FF = r"C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"
PUNCT = "，。！？；：、,.!?;:…—"
DANGLING = set("不的得地和与把被在是就都也还又很更最了着过吗呢吧啊呀嘛")
# 常见双字词（切在词中间会显得很蠢，例如「选/择」「舒/服」）
KEEP_TOGETHER = set("""
选择 决定 舒服 度数 瞳距 镜片 镜框 边缘 切削 鼻梁 下滑 验光 中心 佩戴 重量 压力
材料 材质 价格 预算 孩子 家长 门店 顾客 服务 专业 建议 方案 检查 测量 调整 更换
时间 习惯 长期 短期 影响 效果 问题 原因 办法 步骤 细节 关键 重点 标准 范围 距离
注意 千万 盲目 其实 结果 真相 反而 一定 好看 舒适 轻薄 稳定 清晰 疲劳 头晕 干涩
近视 远视 散光 老花 屈光 矫正 配镜 选框 试戴 加工 磨边 装配 取镜 复查 建档
""".split())


# ---------------- 基础工具 ----------------
def find_ffmpeg(explicit=None):
    for c in (explicit, os.environ.get("FFMPEG"), DEFAULT_FF):
        if c and Path(c).exists():
            return str(c)
    p = shutil.which("ffmpeg")
    if p:
        return p
    sys.exit("[错误] 找不到 ffmpeg。用 --ffmpeg 指定，或设置 FFMPEG 环境变量。")


def run(args, **kw):
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if p.returncode != 0:
        raise RuntimeError(f"命令失败:\n{' '.join(map(str, args))}\n{p.stderr[-1500:]}")
    return p


DUR_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)")


def duration(ff, path):
    p = subprocess.run([ff, "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = DUR_RE.search(p.stderr)
    if not m:
        raise RuntimeError(f"读不到时长: {path}")
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def split_cues(text, maxlen=13):
    """按标点优先切字幕；不得把词组切断"""
    cues, i, n = [], 0, len(text)
    while i < n:
        hard = min(n, i + maxlen)
        cut = -1
        for j in range(i + 1, hard + 1):
            if text[j - 1] in PUNCT:
                cut = j
        if cut > i:
            end = cut
        else:
            end = hard
            while end > i + 3:
                a = text[end - 1]
                b = text[end] if end < n else ""
                if a in DANGLING:
                    end -= 1
                    continue
                if a == "不" and end + 1 < n and b == text[end - 2]:
                    end -= 1
                    continue
                break
            # 切点落在双字词中间就往回挪（最多挪 2 个字）
            for _ in range(2):
                if end > i + 2 and end < n and (text[end - 1] + text[end]) in KEEP_TOGETHER:
                    end -= 1
                else:
                    break
            if end <= i + 1:
                end = hard
        seg = text[i:end].strip()
        if seg:
            cues.append(seg)
        i = end

    # 以虚词结尾的与下一条合并
    merged = []
    for c in cues:
        if merged and merged[-1].rstrip()[-1:] in DANGLING and len(merged[-1]) + len(c) <= maxlen + 2:
            merged[-1] += c
        else:
            merged.append(c)
    return merged


def split_script(text):
    """逐字稿 → 句子列表（一行为一句；过长按句末标点再分）"""
    lines = [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]
    out = []
    for line in lines:
        if len(line) <= 42:
            out.append(line)
        else:
            buf = ""
            for ch in line:
                buf += ch
                if ch in "。！？；" and len(buf) >= 12:
                    out.append(buf.strip())
                    buf = ""
            if buf.strip():
                out.append(buf.strip())
    return out


def ts(sec):
    h = int(sec // 3600)
    return f"{h:d}:{int(sec % 3600 // 60):02d}:{sec % 60:05.2f}"


# ---------------- 镜头 ----------------
MOVES = ["in", "left", "up", "out", "right"]


def zoompan(move, frames):
    n = max(frames - 1, 1)
    if move == "in":
        return f"z='min(1.0+0.14*on/{n},1.14)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    if move == "out":
        return f"z='max(1.14-0.14*on/{n},1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    if move == "left":
        return f"z='1.10':x='(iw-iw/zoom)*(on/{n})':y='ih/2-(ih/zoom/2)'"
    if move == "right":
        return f"z='1.10':x='(iw-iw/zoom)*(1-on/{n})':y='ih/2-(ih/zoom/2)'"
    return f"z='1.10':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(1-on/{n})'"


# ---------------- BGM ----------------
def make_bgm(path, total, sr=48000):
    """numpy 合成柔和和弦垫音（无版权风险）"""
    n = int(total * sr)
    chords = [[110.0, 164.81, 220.0, 329.63], [87.31, 130.81, 174.61, 261.63],
              [130.81, 196.0, 261.63, 392.0], [98.0, 146.83, 196.0, 293.66]]
    bar = total / len(chords)
    sig = np.zeros(n)
    tt = 0
    for i, ch in enumerate(chords):
        dur = bar * 1.15 if i < len(chords) - 1 else total - tt / sr
        t = np.arange(int(dur * sr)) / sr
        s = np.zeros_like(t)
        for f in ch:
            s += np.sin(2 * np.pi * f * t) * 0.16
            s += np.sin(2 * np.pi * (f + 0.6) * t) * 0.08
        s *= 1 + 0.06 * np.sin(2 * np.pi * 0.22 * t)
        s *= np.minimum(1, t / 1.6) * np.minimum(1, (dur - t) / 1.8)
        end = min(n, tt + len(s))
        sig[tt:end] += s[: end - tt]
        tt += int(bar * sr)
    for _ in range(2):
        sig = np.convolve(sig, [0.25, 0.75], mode="same")
    sig = sig / (np.max(np.abs(sig)) + 1e-9) * 0.30
    idx = np.arange(n)
    sig *= np.minimum(1, idx / (1.5 * sr)) * np.minimum(1, (n - idx) / (2.0 * sr))
    pcm = (np.stack([sig, np.roll(sig, 137)], axis=1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ---------------- 主流程 ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", required=True, help="逐字稿 txt/md，一行一句")
    ap.add_argument("--images", default=None, help="图片目录，或单张图片（与 --clips 二选一）")
    ap.add_argument("--clips", default=None, help="空镜视频目录，或单个视频（与 --images 二选一）；给了空镜就不用图片")
    ap.add_argument("--output", required=True)
    ap.add_argument("--title", default="", help="封面标题，留空则从逐字稿自动提炼")
    ap.add_argument("--pill", default="", help="封面左上角小标签")
    ap.add_argument("--cover-mode", default="type", choices=["type", "card", "overlay"],
                    help="封面模式：type 排版知识卡（默认，无人物）/ card 圆形人物 / overlay 满幅图")
    ap.add_argument("--cover-chips", default="", help="封面关键词胶囊，逗号分隔（建议 3 个）")
    ap.add_argument("--brand", default="", help="封面底部品牌名")
    ap.add_argument("--episode", default="EP.01", help="封面右上角期号")
    ap.add_argument("--cover-layout", default="corner", choices=["corner", "fullbody", "classic"], help="card 模式下的封面排布")
    ap.add_argument("--cover-open", type=float, default=0.9, help="封面作为片头停留秒数，0=不插")
    ap.add_argument("--no-cover", action="store_true", help="不出封面")
    ap.add_argument("--sub", default="", help="封面副标题")
    ap.add_argument("--cover-time", type=float, default=None, help="封面取第几张图（从 0 开始）")
    ap.add_argument("--voice-rate", default="7", help="TTS 语速 5慢/7正常/9快")
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--no-bgm", action="store_true")
    ap.add_argument("--ffmpeg", default=None)
    ap.add_argument("--node", default=None)
    args = ap.parse_args()

    t_all = time.time()
    FF = find_ffmpeg(args.ffmpeg)
    W, H = (int(x) for x in args.size.lower().split("x"))
    FPS = 30
    LEAD, GAP = 0.30, 0.18

    out = Path(args.output)
    outdir = out.parent
    work = outdir / "_work"
    audio_dir = work / "audio"
    clip_dir = work / "clips"
    for d in (outdir, work, audio_dir, clip_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1) 逐字稿 → 句子
    script = Path(args.script).read_text(encoding="utf-8-sig")
    lines = split_script(script)
    if not lines:
        sys.exit("[错误] 逐字稿是空的")
    print(f"[1/7] 逐字稿 {len(lines)} 句")

    # 2) 配音
    seg_json = work / "segments.json"
    seg_json.write_text(json.dumps([{"id": i + 1, "text": t} for i, t in enumerate(lines)],
                                   ensure_ascii=False), encoding="utf-8")
    node = args.node or os.environ.get("NODE_EXE") or shutil.which("node")
    if not node:
        sys.exit("[错误] 找不到 node（TTS 脚本需要）。用 --node 指定。")
    env = dict(os.environ, TTS_SPD=str(args.voice_rate))
    p = subprocess.run([node, str(HERE / "tts.mjs"), str(seg_json), str(audio_dir)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if p.returncode != 0:
        sys.exit("[错误] 配音失败：\n" + (p.stdout or "") + (p.stderr or ""))
    print(f"[2/7] 配音完成 {len(lines)} 句")

    # 3) 句子时长
    segs = []
    for i, text in enumerate(lines, 1):
        mp3 = audio_dir / f"seg{i:02d}.mp3"
        wav = audio_dir / f"seg{i:02d}.wav"
        run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(mp3),
             "-ar", "48000", "-ac", "2", str(wav)])
        d = duration(FF, wav)
        segs.append({"id": i, "text": text, "wav": wav, "voice": d, "dur": round(LEAD + d + GAP, 3)})
    total = sum(s["dur"] for s in segs)
    print(f"[3/7] 口播 {sum(s['voice'] for s in segs):.1f}s → 成片约 {total:.1f}s")

    # 4) 素材 → 镜头（空镜视频优先；没有空镜才用图片推拉）
    imgs = []
    clip_pool = []
    if args.clips:
        cp = Path(args.clips)
        clip_pool = sorted([x for x in cp.iterdir()
                            if x.suffix.lower() in (".mp4", ".mov", ".m4v")]) if cp.is_dir() else [cp]
    if not clip_pool and args.images:
        src = Path(args.images)
        imgs = sorted([x for x in src.iterdir()
                       if x.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")]) if src.is_dir() else [src]
    if not clip_pool and not imgs:
        sys.exit("[错误] 给 --clips（空镜视频目录）或 --images（图片目录），至少一个")

    clips = []
    for i, s in enumerate(segs):
        frames = int(round(s["dur"] * FPS))
        c = clip_dir / f"clip{i + 1:02d}.mp4"
        if clip_pool:
            # 空镜视频：循环取用，裁到该句时长，统一 9:16
            src_clip = clip_pool[i % len(clip_pool)]
            vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                  f"setsar=1,fps={FPS},format=yuv420p")
            run([FF, "-hide_banner", "-loglevel", "error", "-y",
                 "-stream_loop", "-1", "-t", f"{s['dur']:.3f}", "-i", str(src_clip),
                 "-vf", vf, "-frames:v", str(frames), "-an",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(FPS), str(c)])
        else:
            img = imgs[i % len(imgs)]
            move = MOVES[i % len(MOVES)]
            vf = (
                f"crop=2*trunc(iw/2):2*trunc(ih*0.92/2):0:0,"
                f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,"
                f"crop={W*2}:{H*2}:(iw-{W*2})*0.5:(ih-{H*2})*0.5,"
                f"zoompan={zoompan(move, frames)}:d={frames}:s={W}x{H}:fps={FPS},"
                f"eq=contrast=1.05:saturation=1.06:brightness=0.012,vignette=PI/4.5,format=yuv420p"
            )
            run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(img), "-vf", vf,
                 "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "20", "-r", str(FPS), str(c)])
        clips.append(c)
    if clip_pool:
        print(f"[4/7] 镜头 {len(clips)} 段（{len(clip_pool)} 条空镜循环使用）")
    else:
        print(f"[4/7] 镜头 {len(clips)} 条（{len(imgs)} 张图循环）")

    # 5) 字幕
    events, cur = [], 0.0
    for s in segs:
        caps = split_cues(s["text"])
        weights = [max(len(c), 1) for c in caps]
        wsum, tt = sum(weights), cur + LEAD * 0.6
        for c, w in zip(caps, weights):
            d = s["voice"] * w / wsum
            events.append((tt, tt + d - 0.04, c))
            tt += d
        cur += s["dur"]
    ass = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour,"
        " Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow,"
        " Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Cap,Microsoft YaHei,72,&H00FFFFFF,&H000000FF,&H00141414,&H96000000,"
        "-1,0,0,0,100,100,1,0,1,3.6,1.2,2,80,80,330,1", "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for a, b, txt in events:
        ass.append(f"Dialogue: 0,{ts(a)},{ts(b)},Cap,,0,0,0,,{txt}")
    ass_file = work / "subs.ass"
    ass_file.write_text("\n".join(ass), encoding="utf-8")
    print(f"[5/7] 字幕 {len(events)} 条")

    # 6) 音轨 + BGM
    filt, parts = [], []
    for i, s in enumerate(segs):
        filt.append(f"[{i}:a]aresample=48000,adelay={int(LEAD*1000)}|{int(LEAD*1000)},"
                    f"apad=pad_dur={GAP:.3f}[a{i}]")
        parts.append(f"[a{i}]")
    filt.append("".join(parts) + f"concat=n={len(segs)}:v=0:a=1[voice]")
    cmd = [FF, "-hide_banner", "-loglevel", "error", "-y"]
    for s in segs:
        cmd += ["-i", str(s["wav"])]
    if args.no_bgm:
        filt.append("[voice]anull[out]")
    else:
        bgm = audio_dir / "bgm.wav"
        make_bgm(bgm, total)
        cmd += ["-i", str(bgm)]
        filt.append(f"[{len(segs)}:a]volume=0.55,atrim=0:{total:.3f}[bed]")
        filt.append("[voice][bed]amix=inputs=2:normalize=0:duration=first[out]")
    cmd += ["-filter_complex", ";".join(filt), "-map", "[out]", "-c:a", "pcm_s16le",
            str(audio_dir / "mix.wav")]
    run(cmd)
    print("[6/7] 混音完成")

    # 7) 合成 + 响度 + 封面
    lst = clip_dir / "clips.txt"
    lst.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips), encoding="utf-8")
    silent = clip_dir / "silent.mp4"
    run([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
         "-i", str(lst), "-c", "copy", str(silent)])
    vf = (f"ass={ass_file.name},fade=t=in:st=0:d=0.35,"
          f"fade=t=out:st={max(total-0.55,0):.2f}:d=0.55")
    tmp = out.with_suffix(".tmp.mp4")
    run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(silent),
         "-i", str(audio_dir / "mix.wav"), "-vf", vf,
         "-af", f"afade=t=in:st=0:d=0.35,afade=t=out:st={max(total-0.9,0):.2f}:d=0.9,loudnorm=I=-16:TP=-1.5:LRA=11",
         "-ar", "48000", "-ac", "2", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)], cwd=str(work))
    tmp.replace(out)

    # 封面：默认从逐字稿提炼标题，设计好后作为片头插进成片
    cover = out.with_suffix(".cover.jpg")
    if not args.no_cover:
        cover_cmd = [sys.executable, str(SKILL / "cover" / "design.py"),
                     "--mode", args.cover_mode, "--layout", args.cover_layout,
                     "--chips", args.cover_chips, "--brand", args.brand, "--episode", args.episode,
                     "--script", str(Path(args.script)), "--title", args.title,
                     "--sub", args.sub, "--pill", args.pill,
                     "--out", str(cover), "--ffmpeg", FF]
        if imgs:
            cover_cmd += ["--image", str(imgs[0])]
        subprocess.run(cover_cmd, check=False)
        if args.cover_open > 0 and cover.exists():
            with_cover = out.with_suffix(".withcover.mp4")
            rc = subprocess.run([sys.executable, str(SKILL / "cover" / "inject.py"),
                                 "--video", str(out), "--cover", str(cover),
                                 "--out", str(with_cover), "--seconds", str(args.cover_open),
                                 "--ffmpeg", FF], capture_output=True, text=True,
                                encoding="utf-8", errors="replace")
            if rc.returncode == 0:
                with_cover.replace(out)
            else:
                print("      [warn] 片头封面注入失败，保留无片头版本：" + (rc.stderr or "")[-300:])
        print(f"      封面 → {cover}")

    stats = {"video": str(out), "duration": round(duration(FF, out), 2),
             "scenes": [{"no": s["id"], "text": s["text"], "voice_seconds": round(s["voice"], 2)} for s in segs],
             "wall_seconds": round(time.time() - t_all, 1)}
    (outdir / "成片.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[7/7] 完成 → {out}")
    print(f"      {stats['duration']}s / {out.stat().st_size/1024/1024:.1f}MB / 全流程 {stats['wall_seconds']}s")


if __name__ == "__main__":
    main()



