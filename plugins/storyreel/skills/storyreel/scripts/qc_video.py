"""成片质检：格式、时长、帧数、完整解码、有没有声音，再从成片抽帧拼图供肉眼复核。

  python qc_video.py [本期文件夹]
任何一项不合格退出码为 1。抽帧图每秒一帧，在 .tmp/qc/sheet_1.jpg、sheet_2.jpg……
"""
import json
import re
import subprocess
import sys
from pathlib import Path


sys.dont_write_bytecode = True  # 不在 skill 文件夹里留 __pycache__


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    sys.path.insert(0, str(root / "src"))
    from ffutil import ff_cmd, ff_path, find_font
    from make_overview import contact_sheet

    def run(cmd):
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")

    tl = json.loads((root / "src" / "timeline.json").read_text(encoding="utf-8"))
    mp4 = root / "output" / f"{tl['slug']}.mp4"
    if not mp4.exists():
        raise SystemExit(f"没有成片 {mp4}")

    code, out, e = run(ff_cmd("ffprobe") + ["-v", "error", "-count_packets", "-print_format", "json",
                                            "-show_streams", "-show_format", ff_path(mp4)])
    if code != 0:
        raise SystemExit("读不了成片：" + e)
    info = json.loads(out)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    if not v or not a:
        raise SystemExit("成片缺少视频轨或音频轨")

    bad = []

    def item(ok, text):
        print(("  通过  " if ok else "  不合格 ") + text)
        if not ok:
            bad.append(text)

    dur = float(info["format"]["duration"])
    item(v["codec_name"] == "h264" and (v["width"], v["height"]) == (tl["width"], tl["height"]),
         f"视频 {v['codec_name']} {v['width']}x{v['height']} {v['r_frame_rate']} fps")
    item(a["codec_name"] == "aac", f"音频 {a['codec_name']} {a['sample_rate']} Hz")
    item(int(v["nb_read_packets"]) == tl["total_frames"], f"帧数 {v['nb_read_packets']}（应为 {tl['total_frames']}）")
    item(abs(dur - tl["total_dur"]) < 0.2, f"时长 {dur:.2f}s（应为 {tl['total_dur']:.2f}s）")
    av = abs(float(v.get("duration", dur)) - float(a.get("duration", dur)))
    item(av < 0.2, f"音画时长差 {av:.3f}s")
    code, _, e = run(ff_cmd("ffmpeg") + ["-v", "error", "-i", ff_path(mp4), "-f", "null", "-"])
    item(code == 0 and not e.strip(), "完整解码" + ("无报错" if not e.strip() else "报错：" + e.strip()[:300]))
    _, _, e = run(ff_cmd("ffmpeg") + ["-hide_banner", "-nostats", "-i", ff_path(mp4), "-vn", "-af", "volumedetect", "-f", "null", "-"])
    vol = {k: float(x) for k, x in re.findall(r"(mean|max)_volume: (-?[\d.]+) dB", e)}
    item(vol.get("mean", -99) > -35, f"音量 平均 {vol.get('mean')} dB，最大 {vol.get('max')} dB")

    qc = root / ".tmp" / "qc"
    qc.mkdir(parents=True, exist_ok=True)
    for old in qc.glob("*.jpg"):
        old.unlink()
    fps = round(tl["fps"])
    code, _, e = run(ff_cmd("ffmpeg") + ["-v", "error", "-y", "-i", ff_path(mp4), "-vf", f"framestep={fps},scale=640:-2",
                                         "-q:v", "3", ff_path(qc / "f_%04d.jpg")])
    if code != 0:
        raise SystemExit("抽帧失败：" + e)
    thumbs = []
    for i, p in enumerate(sorted(qc.glob("f_*.jpg"))):
        s = next((s for s in tl["segments"] if i * fps < s["end_frame"]), tl["segments"][-1])
        thumbs.append((f"{s['id']}  {i}s", p))
    sheets = []
    for n in range(0, len(thumbs), 30):
        sheets.append(qc / f"sheet_{n // 30 + 1}.jpg")
        contact_sheet(thumbs[n:n + 30], sheets[-1], find_font, cols=5, tw=480, th=270, pad=8, hdr=34)
    for _, p in thumbs:
        p.unlink()
    print(f"抽帧图（每秒一帧，共 {len(thumbs)} 帧，都要打开看）：")
    for p in sheets:
        print(f"  {p}")
    print(f"质检不合格 {len(bad)} 项" if bad else "质检全部通过")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
