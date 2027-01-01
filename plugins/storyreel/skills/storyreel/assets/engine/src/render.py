"""关键帧、封面、全片、局部重渲。

  python src/render.py --keyframes                  全部关键帧 + 两版封面
  python src/render.py --keyframes --only seg01,3   只出这几段
  python src/render.py --preview                    每 0.75 秒一帧拼图，查提前露底、背景露边和透底（不渲视频）
  python src/render.py --cover-only                 只出封面
  python src/render.py --video                      1080p 全片
  python src/render.py --patch-segments 3,5         只重渲这几段，拼回已有成片
"""
import argparse
import io
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from ffutil import ff_cmd, ff_path, find_font

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
OUT_DIR = ROOT / "output"
TMP_DIR = ROOT / ".tmp"
FULL_MIX = ROOT / "assets" / "audio" / "full_mix.wav"
META = SRC_DIR / "render_meta.json"  # 成片渲染时每段的帧号，局部重渲前用来核对
X264 = ["-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p"]


def find_browser_exe():
    local = os.environ.get("LOCALAPPDATA", "")
    for c in (
        os.environ.get("STORYREEL_BROWSER", ""),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.join(local, r"Google\Chrome\Application\chrome.exe") if local else "",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ):
        if c and os.path.exists(c):
            return c
    return None


class Stage:
    """打开 index.html；脚本报错就中断，不会悄悄渲出空画面。"""

    def __init__(self, pw, tl):
        kw = {"headless": True, "args": ["--disable-dev-shm-usage", "--font-render-hinting=none"]}
        exe = find_browser_exe()
        if exe:
            kw["executable_path"] = exe
        self.browser = pw.chromium.launch(**kw)
        self.page = self.browser.new_page(viewport={"width": tl["width"], "height": tl["height"]})
        errors = []
        self.page.on("pageerror", lambda e: errors.append(str(e)))
        self.page.goto((SRC_DIR / "index.html").resolve().as_uri(), wait_until="load")
        if errors:
            raise SystemExit("画面脚本报错，先改好再渲染：\n  " + "\n  ".join(errors))

    def shot(self, t, path=None, alpha=False):
        self.page.evaluate(f"window.renderAt({t:.6f})")
        return self.page.screenshot(type="png", omit_background=alpha, **({"path": str(path)} if path else {}))


def load_timeline():
    p = SRC_DIR / "timeline.json"
    if not p.exists():
        raise SystemExit("还没有时间轴，先运行 python src/tts_mix.py")
    return json.loads(p.read_text(encoding="utf-8"))


def seg_nums(text):
    return {int(x.strip().lower().replace("seg", "")) for x in text.split(",") if x.strip()}


def check_nums(nums, tl):
    bad = nums - {s["num"] for s in tl["segments"]}
    if bad:
        raise SystemExit(f"没有第 {sorted(bad)} 段")


def render_keyframes(only=None, frames=True, covers=True):
    tl = load_timeline()
    check_nums(only or set(), tl)
    kf_dir = OUT_DIR / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        st = Stage(pw, tl)
        for s in tl["segments"] if frames else []:
            if only and s["num"] not in only:
                continue
            for old in kf_dir.glob(f"kf_{s['id']}_*.png"):
                old.unlink()
            offs = s.get("keyframe_offsets") or [
                s["dur"] * k for k in ((0.16, 0.48, 0.80) if s["kind"] == "hook" else (0.5, 0.88))]
            for i, off in enumerate(offs, 1):
                t = min(s["end"] - 0.08, s["start"] + float(off))
                p = kf_dir / f"kf_{s['id']}_{i}.png"
                st.shot(t, p)
                print(f"  {p.name} @ {t:.2f}s")
        if covers:
            for ratio, w, h in (("16x9", 1920, 1080), ("3x4", 1080, 1440)):
                st.page.set_viewport_size({"width": w, "height": h})
                st.page.evaluate(f"window.renderCover('{ratio}')")
                st.page.screenshot(path=str(OUT_DIR / f"cover_{ratio}.png"), type="png")
                print(f"  cover_{ratio}.png")
        for w in st.page.evaluate("Object.keys(window.__storyWarnings || {})"):
            print(f"  [注意] {w}")
        st.browser.close()


def find_leaks(im):
    """预览截图的网页底色是透明的：哪里没画满，哪里就透。返回（露边的方向，画面中间透底的范围或 None）。"""
    from PIL import ImageFilter
    w, h = im.size
    hole = im.getchannel("A").point(lambda a: 255 if a < 243 else 0)  # 透 5% 以上才算
    if not hole.getbbox():
        return [], None
    sides = {"上": (0, 0, w, 2), "下": (0, h - 2, w, h), "左": (0, 0, 2, h), "右": (w - 2, 0, w, h)}
    edges = [k for k, box in sides.items() if hole.crop(box).histogram()[255] > 20]
    # 先缩一圈：两个图形拼接处 1–2 像素的抗锯齿细线不算
    box = hole.crop((4, 4, w - 4, h - 4)).filter(ImageFilter.MinFilter(3)).getbbox()
    return edges, box and (box[0] + 3, box[1] + 3, box[2] + 5, box[3] + 5)


def render_preview(only=None, step=0.75, per_sheet=30):
    from PIL import Image, ImageDraw, ImageFont
    tl = load_timeline()
    check_nums(only or set(), tl)
    out = TMP_DIR / "preview"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    fp = find_font()
    font = ImageFont.truetype(fp, 17) if fp else ImageFont.load_default()
    tw, th, hdr, cols = 480, 270, 24, 6
    thumbs, bad = [], []
    with sync_playwright() as pw:
        st = Stage(pw, tl)
        st.page.evaluate("document.documentElement.style.background = document.body.style.background = 'transparent'")
        for s in tl["segments"]:
            if only and s["num"] not in only:
                continue
            last, sub = s["dur"] - 0.05, max(1, round(step / 0.25))  # 露边和透底每 0.25 秒查一次，震屏很短
            ts, k = [], 0
            while 0.05 + k * step / sub < last:
                ts.append((0.05 + k * step / sub, k % sub == 0))
                k += 1
            for t, keep in ts + [(last, True)]:
                raw = Image.open(io.BytesIO(st.shot(s["start"] + t, alpha=True))).convert("RGBA")
                edges, gap = find_leaks(raw)
                if edges or gap:
                    at = "".join(edges), gap and f"x {gap[0]}–{gap[2]}，y {gap[1]}–{gap[3]}"
                    bad.append(f"[{'露边' if edges else '透底'}] {s['id']} {t:.2f}s（{'；'.join(filter(None, at))}）")
                im = Image.new("RGB", raw.size, (255, 0, 255))  # 没盖住的地方在拼图里显示成品红
                im.paste(raw, mask=raw.getchannel("A"))
                if keep:
                    thumbs.append((f"{s['id']}  {t:.2f}s" + ("  露边" if edges else "  透底" if gap else ""), im.resize((tw, th), Image.Resampling.LANCZOS)))
        warns = st.page.evaluate("Object.keys(window.__storyWarnings || {})")
        st.browser.close()
    for n in range(0, len(thumbs), per_sheet):
        part = thumbs[n:n + per_sheet]
        sheet = Image.new("RGB", (cols * tw, (len(part) + cols - 1) // cols * (th + hdr)), (18, 22, 36))
        draw = ImageDraw.Draw(sheet)
        for i, (cap, im) in enumerate(part):
            x, y = i % cols * tw, i // cols * (th + hdr)
            draw.text((x + 6, y + 2), cap, fill=(255, 224, 102), font=font)
            sheet.paste(im, (x, y + hdr))
        p = out / f"preview_{n // per_sheet + 1}.jpg"
        sheet.save(p, quality=86)
        print(f"  {p}")
    for w in warns:
        print(f"  [注意] {w}")
    for b in bad:
        print(f"  {b}")
    print(f"预览 {len(thumbs)} 帧，" + (f"背景没盖满 {len(bad)} 处：只在画面边上的用 A.camera() 改；范围在画面中间的是背景有缝，把色块接上或垫一层底色" if bad else "没有露边和透底"))


def run_ff(args, what):
    r = subprocess.run(ff_cmd("ffmpeg") + ["-v", "error", "-y", *args],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if r.returncode != 0:
        raise SystemExit(f"{what}失败：\n" + r.stderr.decode("utf-8", "replace"))


def encode_frames(tl, f0, f1, out, audio=None):
    """逐帧截图，直接喂给 ffmpeg，不落盘。"""
    fps = tl["fps"]
    cmd = ff_cmd("ffmpeg") + ["-v", "error", "-nostats", "-y",
                              "-f", "image2pipe", "-vcodec", "png", "-framerate", str(fps), "-i", "-"]
    if audio:
        cmd += ["-i", ff_path(audio)]
    cmd += X264
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
    err_log = TMP_DIR / "ffmpeg.log"  # 写到文件：管道没人读，写满会把渲染卡死
    t0, n = time.time(), f1 - f0
    with open(err_log, "wb") as ef, sync_playwright() as pw:
        st = Stage(pw, tl)
        proc = subprocess.Popen(cmd + [ff_path(out)], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ef)
        try:
            for i, f in enumerate(range(f0, f1), 1):
                proc.stdin.write(st.shot(f / fps))
                if i % 120 == 0 or i == n:
                    print(f"  {i}/{n} 帧（{i / n * 100:.0f}%），{time.time() - t0:.0f}s", flush=True)
            proc.stdin.close()
        except OSError:
            pass  # ffmpeg 提前退出，原因见下面的日志
        except BaseException:
            proc.kill()
            raise
        code = proc.wait()
        st.browser.close()
    if code != 0:
        raise SystemExit("编码失败：\n" + err_log.read_text(encoding="utf-8", errors="replace"))


def seg_bounds(tl):
    return [[s["id"], s["start_frame"], s["end_frame"]] for s in tl["segments"]]


def render_full_video():
    tl = load_timeline()
    if not FULL_MIX.exists():
        raise SystemExit("没有 assets/audio/full_mix.wav，先运行 python src/tts_mix.py --mix-only")
    out = OUT_DIR / f"{tl['slug']}.mp4"
    part = TMP_DIR / "full.mp4"
    print(f"渲染 {tl['total_frames']} 帧（{tl['total_dur']:.2f}s，{tl['fps']} fps）-> {out.name}")
    encode_frames(tl, 0, tl["total_frames"], part, FULL_MIX)
    shutil.move(str(part), str(out))
    META.write_text(json.dumps(seg_bounds(tl)), encoding="utf-8")
    print(f"已写出全片 {out}（{out.stat().st_size / 1048576:.1f} MB）")


def patch_segments(nums):
    tl = load_timeline()
    check_nums(nums, tl)
    out = OUT_DIR / f"{tl['slug']}.mp4"
    if not out.exists():
        raise SystemExit(f"没有成片 {out.name}，先运行 --video")
    if not META.exists() or json.loads(META.read_text(encoding="utf-8")) != seg_bounds(tl):
        raise SystemExit("口播改过，各段时长和成片对不上了，局部重渲会错位。请用 --video 重渲全片")

    patch_dir = TMP_DIR / "patch"
    shutil.rmtree(patch_dir, ignore_errors=True)
    patch_dir.mkdir(parents=True)
    runs = []  # 连续的同类段并成一块：[是否重渲, 起始帧, 结束帧]
    for s in tl["segments"]:
        new = s["num"] in nums
        if runs and runs[-1][0] == new:
            runs[-1][2] = s["end_frame"]
        else:
            runs.append([new, s["start_frame"], s["end_frame"]])
    lines = []
    for i, (new, f0, f1) in enumerate(runs):
        part = patch_dir / f"{i:02d}.mp4"
        if new:
            encode_frames(tl, f0, f1, part)
        else:
            run_ff(["-i", ff_path(out), "-an", "-vf", f"trim=start_frame={f0}:end_frame={f1},setpts=PTS-STARTPTS",
                    "-r", str(tl["fps"]), *X264, ff_path(part)], "截取旧片段")
        lines.append(f"file '{ff_path(part)}'")
    concat = patch_dir / "concat.txt"
    concat.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # 混音文件清理掉了就沿用成片里的声音
    audio = (["-i", ff_path(FULL_MIX)], ["-c:a", "aac", "-b:a", "192k"]) if FULL_MIX.exists() \
        else (["-i", ff_path(out)], ["-c:a", "copy"])
    done = patch_dir / "patched.mp4"
    run_ff(["-f", "concat", "-safe", "0", "-i", ff_path(concat), *audio[0], "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", *audio[1], "-movflags", "+faststart", ff_path(done)], "拼接")
    shutil.move(str(done), str(out))
    shutil.rmtree(patch_dir, ignore_errors=True)
    print(f"已重渲第 {sorted(nums)} 段并拼回 {out.name}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="StoryReel 渲染")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--keyframes", action="store_true")
    g.add_argument("--preview", action="store_true")
    g.add_argument("--cover-only", action="store_true")
    g.add_argument("--video", action="store_true")
    g.add_argument("--patch-segments", metavar="N,N")
    ap.add_argument("--only", help="配合 --keyframes 或 --preview，只出这几段，如 seg01,seg03")
    ap.add_argument("--step", type=float, default=0.75, help="配合 --preview，隔几秒一帧")
    a = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    if a.keyframes:
        render_keyframes(seg_nums(a.only) if a.only else None, covers=not a.only)
    elif a.preview:
        render_preview(seg_nums(a.only) if a.only else None, max(0.1, a.step))
    elif a.cover_only:
        render_keyframes(frames=False)
    elif a.video:
        render_full_video()
    else:
        patch_segments(seg_nums(a.patch_segments))
