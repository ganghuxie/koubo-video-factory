#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""auto_plan.py — 兜底方案：没有余力设计卡片时，自动生成 talk / b-roll 版 plan.json

用法：
  python motion/scripts/auto_plan.py <工程目录> [--max-chars 24]

生成：<工程>/plan.json
规则：首幕 hero 钩子 → 其余按「口播 / 空镜」交替，空镜按文件名关键词匹配当前句。
如果空镜目录为空，则全部用 talk（全屏口播 + 字幕），仍然能出片。
"""
import json
import re
import sys
from pathlib import Path

KEYWORDS = {
    "验光": ["验光", "验光仪", "电脑验光"],
    "选框": ["选框", "镜框", "镜架", "试戴", "陈列"],
    "加工": ["磨边", "加工", "镜片", "装框"],
    "清洁": ["清洁", "擦拭", "清洗"],
    "门店": ["门店", "店面", "柜台", "招牌"],
}


def pick_clip(sentence, clips, used):
    for kws in KEYWORDS.values():
        if any(k in sentence for k in kws):
            for c in clips:
                if c.name in used:
                    continue
                if any(k in c.name for k in kws):
                    return c
    for c in clips:
        if c.name not in used:
            return c
    return None


def main():
    proj = Path(sys.argv[1]).resolve()
    max_chars = 24
    if "--max-chars" in sys.argv:
        max_chars = int(sys.argv[sys.argv.index("--max-chars") + 1])

    script = (proj / "script.md").read_text(encoding="utf-8-sig")
    lines = [l.strip() for l in script.splitlines() if l.strip() and not l.strip().startswith("#")]
    if not lines:
        sys.exit("[错误] script.md 是空的")

    clips = sorted([p for p in (proj / "broll").glob("*.mp4")]) if (proj / "broll").exists() else []

    # 按字数把句子合并成 12~28 字的幕
    groups, buf = [], []
    for line in lines:
        buf.append(line)
        if sum(len(x) for x in buf) >= max_chars * 0.6:
            groups.append(buf)
            buf = []
    if buf:
        groups.append(buf)

    scenes, used = [], set()
    for gi, group in enumerate(groups):
        text = "".join(group)
        if gi == 0:
            # 首幕：钩子。title 取前两句压成两行
            t = group[0]
            half = max(1, len(t) // 2)
            scenes.append({
                "type": "motion", "template": "hero", "showCam": True, "pill": "",
                "title": [t[:half].rstrip("，。"), t[half:].rstrip("，。")],
                "text": text,
            })
            continue
        clip = pick_clip(text, clips, used) if clips and gi % 2 == 1 else None
        if clip:
            used.add(clip.name)
            scenes.append({"type": "broll", "clip": f"broll/{clip.name}", "mark": "实拍 · 门店", "text": text})
        else:
            scenes.append({"type": "talk", "text": text})

    joined = "".join(s["text"] for s in scenes)
    assert joined == "".join(lines), "拼接不一致"

    (proj / "plan.json").write_text(json.dumps({"fps": 30, "scenes": scenes}, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    print(f"[ok] auto_plan：{len(scenes)} 幕（{len(clips)} 条空镜可用）→ plan.json")
    for i, s in enumerate(scenes, 1):
        kind = s.get("template") or s["type"]
        print(f"  {i:02d} {s['type']:<6} {kind:<8} {s['text'][:26]}")


if __name__ == "__main__":
    main()

