"""检查本期文件有没有漏项、前后对不对得上。

  python check_episode.py [本期文件夹]                出完关键帧后
  python check_episode.py [本期文件夹] --stage final  交付前
有「必须改」的项时退出码为 1。
"""
import argparse
import json
import re
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(errors="replace")


def read(p):
    return p.read_text(encoding="utf-8") if p.exists() else None


def mmss(t):
    return f"{int(t) // 60:02d}:{int(t) % 60:02d}"


NUMBERED = re.compile(r"(?<![A-Za-z])EP\s*\.?\d+|第\s*[\d零一二三四五六七八九十百]+\s*[期集]", re.I)


def check_numbers(where, text, err):
    for m in sorted(set(NUMBERED.findall(text))):
        err.append(f"{where}里有期号「{m}」，这个系列不标期号")


def check_brief(txt, tl, err, warn):
    blocks = [b.strip() for b in re.findall(r"```text\r?\n(.*?)\r?\n```", txt, flags=re.S)]
    if len(blocks) != 7:
        err.append(f"发布简介应有 7 个 text 代码块（抖音正文、置顶评论、B站标题 ×3、简介、标签），现在 {len(blocks)} 个")
        return
    if len(re.findall(r"#\S+", blocks[0])) < 5:
        err.append("抖音正文里的 #话题 少于 5 个")
    for b in blocks[2:5]:
        if "\n" in b or len(b) > 80:
            err.append(f"B站标题要一行、不超过 80 字：{b[:20]}…")
    if len(blocks[6].split()) != 10 or "#" in blocks[6]:
        err.append("B站标签应为 10 个，空格分隔，不带 #")
    starts = {mmss(s["start"]) for s in tl["segments"]}
    stamps = re.findall(r"^(\d\d:\d\d)\s", blocks[5], flags=re.M)
    if not stamps:
        err.append("B站简介里没有时间戳")
    for t in stamps:
        if t not in starts:
            err.append(f"B站简介的时间戳 {t} 不是任何一段的开头（各段开头：{'、'.join(sorted(starts))}）")
    m = re.search(r"成片时长[：:]\s*(\d+):(\d\d)", txt)
    if not m:
        err.append("发布简介顶部没写成片时长")
    elif abs(int(m.group(1)) * 60 + int(m.group(2)) - tl["total_dur"]) > 1:
        err.append(f"发布简介写的时长 {m.group(1)}:{m.group(2)} 和时间轴 {tl['total_dur']:.1f}s 不一致")


def check(root, final):
    err, warn = [], []
    src, out = root / "src", root / "output"
    ep_txt, tl_txt = read(src / "episode.json"), read(src / "timeline.json")
    script, scenes = read(root / "script.md"), read(src / "scenes.js")
    if ep_txt is None:
        return ["缺少 src/episode.json"], warn
    ep = json.loads(ep_txt)
    if script is None:
        err.append("缺少 script.md")
    if "待填写" in json.dumps(ep.get("cover", {}), ensure_ascii=False):
        err.append("episode.json 的封面文字还有「待填写」")

    check_numbers("封面文字或标题", " ".join([ep.get("title", ""), ep.get("slug", ""), *map(str, ep.get("cover", {}).values())]), err)
    check_numbers("scenes.js ", scenes or "", err)

    if scenes is None:
        err.append("缺少 src/scenes.js")
        scenes = ""
    if "_isPlaceholder" in scenes or "PLACEHOLDER" in scenes:
        err.append("scenes.js 还是占位画面")
    if "renderCover" not in scenes:
        err.append("scenes.js 没写 renderCover，封面只有标题没有人物")
    for name in ("scenes.js", "episode_chars.js"):
        for bad in ("Math.random", "Date.now", "performance.now", "new Date"):
            if bad in (read(src / name) or ""):
                err.append(f"{name} 用了 {bad}：逐帧渲染会闪烁，改成只依赖 t 的公式")

    if tl_txt is None:
        err.append("缺少 src/timeline.json，先运行 python src/tts_mix.py")
        return err, warn
    tl = json.loads(tl_txt)
    for k in ("slug", "title", "cover", "watermark"):
        if (tl.get(k) or {}) != (ep.get(k) or {}):
            err.append(f"episode.json 的 {k} 改过但时间轴没更新，运行 python src/tts_mix.py --mix-only")
    if script is not None:
        said = [m.strip() for m in re.findall(r"^第\d+段：(.+)$", script, flags=re.M)]
        if said != [s["text"] for s in tl["segments"]]:
            err.append("script.md 的口播和时间轴不一致，重新运行 python src/tts_mix.py")

    newest = max((p.stat().st_mtime for p in (src / "scenes.js", src / "episode_chars.js", src / "timeline.json") if p.exists()))
    for s in tl["segments"]:
        sid = s["id"]
        if not re.search(rf"\b{sid}\b", scenes):
            err.append(f"scenes.js 里没有 {sid}")
        kfs = sorted((out / "keyframes").glob(f"kf_{sid}_*.png"))
        if not kfs:
            err.append(f"缺少 {sid} 的关键帧")
        elif kfs[0].stat().st_mtime < newest:
            warn.append(f"{sid} 的关键帧比场景代码或时间轴旧，这段改过就要重出")
        for sub in s["subtitles"]:
            if len(sub["text"]) > 15:
                warn.append(f"{sid} 字幕 {len(sub['text'])} 字，超过 15：{sub['text']}")
            if sub["end"] - sub["start"] < 0.4:
                warn.append(f"{sid} 字幕只停留 {sub['end'] - sub['start']:.2f}s：{sub['text']}")
    for c in ("cover_16x9.png", "cover_3x4.png"):
        if not (out / c).exists():
            err.append(f"缺少封面 output/{c}")

    if final:
        mp4 = out / f"{tl['slug']}.mp4"
        if not mp4.exists():
            err.append(f"缺少成片 output/{mp4.name}")
        elif mp4.stat().st_mtime < newest:
            warn.append("成片比场景代码或时间轴旧，确认改动已经渲染进去")
        if not (out / f"{tl['slug']}.srt").exists():
            err.append(f"缺少字幕 output/{tl['slug']}.srt")
        brief = read(out / "发布简介.md")
        if brief is None:
            err.append("缺少发布简介 output/发布简介.md")
        else:
            check_numbers("发布简介", brief, err)
            check_brief(brief, tl, err, warn)
    return err, warn


def main():
    ap = argparse.ArgumentParser(description="检查 StoryReel 本期文件")
    ap.add_argument("dir", nargs="?", default=".")
    ap.add_argument("--stage", choices=["keyframes", "final"], default="keyframes")
    a = ap.parse_args()
    err, warn = check(Path(a.dir).resolve(), a.stage == "final")
    print(f"[必须改] {len(err)} 项" + ("" if err else "，通过"))
    for e in err:
        print(f"  - {e}")
    if warn:
        print(f"[请确认] {len(warn)} 项")
        for w in warn:
            print(f"  - {w}")
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    main()
