"""配音 + 音效 + BGM 混音，生成时间轴和 SRT。

用法（在本期文件夹根目录）：
  python src/tts_mix.py               配音（只重配改过的段）+ 混音
  python src/tts_mix.py --only 2,4    强制重配第 2、4 段
  python src/tts_mix.py --force       全部重配
  python src/tts_mix.py --mix-only    不联网，只重混音效和 BGM
"""
import argparse
import asyncio
import hashlib
import inspect
import json
import math
import os
import re
import struct
import subprocess
import wave
from pathlib import Path

import edge_tts

from ffutil import ff_cmd, ff_path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
AUDIO_DIR = ROOT / "assets" / "audio"
OUT_DIR = ROOT / "output"

SR = 44100
SFX_TYPES = ("firework", "impact", "whoosh", "ding", "sparkle", "wechat_ding", "boing", "wind")
PUNCTS = set("，。！？；：、…,!?;")
MAX_SUB = 15  # 单条字幕最多字数


def ffprobe_duration(path: Path) -> float:
    cmd = ff_cmd("ffprobe") + [
        "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ff_path(path),
    ]
    return float(subprocess.check_output(cmd).decode("utf-8", "replace").strip())


def parse_script_md(path: Path) -> list:
    if not path.exists():
        raise SystemExit(f"找不到 {path}")
    segs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^第(\d+)段：(.+)$", line.rstrip())
        if m:
            num = int(m.group(1))
            segs.append({"num": num, "id": f"seg{num:02d}", "text": m.group(2).strip()})
    if not segs:
        raise SystemExit(f"{path} 里没有顶格的「第N段：……」（全角冒号，口播写在同一行）")
    nums = [s["num"] for s in segs]
    if nums != list(range(1, len(nums) + 1)):
        raise SystemExit(f"段号要从 1 连续编号，现在是 {nums}")
    return segs


# ---------- 读音替换和逐字时间 ----------

def map_subs(text: str, pairs: list):
    """做读音替换，同时记住念出来的每个字对应原文第几个字。"""
    chars = [(ch, i) for i, ch in enumerate(text)]
    for src, dst in pairs or []:
        if not src:
            continue
        s = "".join(c for c, _ in chars)
        out, pos = [], 0
        while True:
            k = s.find(src, pos)
            if k < 0:
                out += chars[pos:]
                break
            out += chars[pos:k]
            idx = [i for _, i in chars[k:k + len(src)]]
            out += [(d, idx[min(len(idx) - 1, j * len(idx) // len(dst))]) for j, d in enumerate(dst)]
            pos = k + len(src)
        chars = out
    return "".join(c for c, _ in chars), [i for _, i in chars]


def is_content(ch: str) -> bool:
    return ch not in PUNCTS and not ch.isspace()


def char_times(text: str, spoken: str, owner: list, words: list, audio_dur: float):
    """返回 (原文每个字的 [开始, 结束], 词首位置, 是否为真实逐词时间)。"""
    times = [None] * len(text)
    word_starts = set()
    cursor = 0
    for w in words:
        wt = w["text"].strip()
        k = spoken.find(wt, cursor) if wt else -1
        if k < 0:
            continue
        n = len(wt)
        word_starts.add(owner[k])
        for j in range(n):
            s = w["start"] + w["dur"] * j / n
            e = w["start"] + w["dur"] * (j + 1) / n
            i = owner[k + j]
            times[i] = [s, e] if times[i] is None else [min(times[i][0], s), max(times[i][1], e)]
        cursor = k + n

    content = [i for i, ch in enumerate(text) if is_content(ch)]
    exact = bool(content) and sum(times[i] is not None for i in content) >= 0.6 * len(content)
    if not exact:  # 没拿到逐词时间：按字数平均估算
        step = audio_dur / max(1, len(content))
        times = [None] * len(text)
        for n, i in enumerate(content):
            times[i] = [n * step, (n + 1) * step]
        word_starts = set()

    i = 0
    while i < len(text):  # 标点和没对上的字，用前后的时间补齐
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(text) and times[j] is None:
            j += 1
        t0 = times[i - 1][1] if i else 0.0
        t1 = times[j][0] if j < len(text) else max(t0, audio_dur)
        for k in range(i, j):
            times[k] = [t0 + (t1 - t0) * (k - i) / (j - i), t0 + (t1 - t0) * (k - i + 1) / (j - i)]
        i = j
    return times, word_starts, exact


def phrase_time(text: str, times: list, phrase: str, where: str) -> float:
    k = text.find(phrase)
    if k < 0:
        raise SystemExit(f"{where}：口播里找不到短语「{phrase}」。短语要照 script.md 的原文写")
    return times[k][0]


def resolve_time(v, text, times, where) -> float:
    """数字 = 段内秒数；{"at": "短语", "offset": 0.1} = 念到这个短语的时刻再加偏移。"""
    if isinstance(v, dict):
        t = phrase_time(text, times, v["at"], where) if v.get("at") else 0.0
        return max(0.0, t + float(v.get("offset", 0.0)))
    return float(v)


# ---------- 字幕 ----------

def apply_subs(text: str, pairs: list, protect: list = None) -> str:
    protected = {}
    for i, w in enumerate(protect or []):
        if w in text:
            tok = chr(0xE000 + i)
            protected[tok] = w
            text = text.replace(w, tok)
    for src, dst in pairs or []:
        text = text.replace(src, dst)
    for tok, w in protected.items():
        text = text.replace(tok, w)
    return text


def split_long(a: int, b: int, text: str, cuts: set) -> list:
    if b - a <= MAX_SUB:
        return [(a, b)]
    mid = (a + b) / 2
    ok = [c for c in cuts if a + 3 <= c <= b - 3]
    if not ok:
        return [(a, b)]
    c = min(ok, key=lambda x: abs(x - mid))
    return split_long(a, c, text, cuts) + split_long(c, b, text, cuts)


def make_subtitles(text, times, word_starts, audio_dur, cfg) -> list:
    spans, start = [], None
    for i, ch in enumerate(text + "。"):
        if ch in PUNCTS:
            if start is not None and text[start:i].strip():
                spans.append((start, i))
            start = None
        elif start is None:
            start = i

    # 默认一句一条：并句会让后一句的笑点提前露出来。subtitle_merge_short 为 true 时，2-3 个字的短句并到前一条
    merge = cfg.get("subtitle_merge_short", False)
    merged = []
    for a, b in spans:
        if merge and merged and 2 <= b - a <= 3 and (merged[-1][1] - merged[-1][0]) + (b - a) <= 13:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))

    # 太长的在词的边界断开，不拆开要替换的数字和保护词
    cuts = set(word_starts)
    for w in [p[0] for p in cfg.get("num_replacements", [])] + list(cfg.get("num_protect", [])):
        for m in re.finditer(re.escape(w), text):
            cuts -= set(range(m.start() + 1, m.end()))
    final = [x for a, b in merged for x in split_long(a, b, text, cuts)]

    subs = []
    for a, b in final:
        raw = "".join(" " if c in PUNCTS else c for c in text[a:b]).strip()
        subs.append({
            "text": apply_subs(raw, cfg.get("num_replacements", []), cfg.get("num_protect", [])),
            "start": times[a][0],
            "end": max(times[b - 1][1], times[a][0] + 0.35),
        })
    for i, s in enumerate(subs):
        if i + 1 < len(subs):
            nxt = subs[i + 1]["start"]
            s["end"] = max(s["start"] + 0.05, min(s["end"] + 0.12, nxt - 0.02))
        else:
            s["end"] = min(s["end"] + 0.25, audio_dur + 0.25)
        s["start"], s["end"] = round(s["start"], 3), round(s["end"], 3)
    return subs


# ---------- 配音 ----------

async def synth_tts(text: str, mp3_path: Path, voice: str, rate: str, pitch: str) -> list:
    kw = {"rate": rate, "pitch": pitch}
    # edge-tts 7.2 起默认只给整句时间，逐词时间要明确要
    if "boundary" in inspect.signature(edge_tts.Communicate.__init__).parameters:
        kw["boundary"] = "WordBoundary"
    tmp = mp3_path.with_suffix(".part")
    for attempt in range(3):
        words = []
        try:
            with open(tmp, "wb") as f:
                async for chunk in edge_tts.Communicate(text, voice, **kw).stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        words.append({
                            "text": chunk["text"],
                            "start": chunk["offset"] / 1e7,
                            "dur": chunk["duration"] / 1e7,
                        })
            os.replace(tmp, mp3_path)
            return words
        except Exception as e:
            print(f"  配音失败（第 {attempt + 1} 次）：{e}")
            if attempt == 2:
                tmp.unlink(missing_ok=True)
                raise
            await asyncio.sleep(2 * (attempt + 1))


# ---------- 合成音效和 BGM ----------

def gen_sfx_samples(sfx_type: str):
    out = []
    if sfx_type == "ding":
        for i in range(int(SR * 0.65)):
            t = i / SR
            out.append((math.sin(2 * math.pi * 1568 * t) * 0.7 + math.sin(2 * math.pi * 3136 * t) * 0.3) * math.exp(-t * 6.5))
    elif sfx_type == "sparkle":
        freqs = [1046.5, 1318.5, 1568.0, 2093.0]
        for i in range(int(SR * 0.55)):
            t = i / SR
            v = sum(math.sin(2 * math.pi * f * (t - k * 0.065)) * math.exp(-(t - k * 0.065) * 11.0) * 0.35 for k, f in enumerate(freqs) if t > k * 0.065)
            out.append(v)
    elif sfx_type == "wechat_ding":
        for i in range(int(SR * 0.55)):
            t = i / SR
            v = (math.sin(2 * math.pi * 1174.7 * t) * math.exp(-t * 14) * 0.65 if t < 0.14 else 0.0)
            if t >= 0.10:
                dt = t - 0.10
                v += math.sin(2 * math.pi * 1568.0 * dt) * math.exp(-dt * 8) * 0.75
            out.append(v)
    elif sfx_type == "impact":
        seed = 1234567
        for i in range(int(SR * 0.45)):
            t = i / SR
            freq = 160 * math.exp(-t * 10) + 38
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            noise = ((seed / 0x7FFFFFFF) * 2 - 1) * math.exp(-t * 25) * 0.35
            out.append(max(-1.0, min(1.0, math.sin(2 * math.pi * freq * t) * math.exp(-t * 8.5) * 0.9 + noise)))
    elif sfx_type == "firework":
        seed = 98765
        for i in range(int(SR * 0.85)):
            t = i / SR
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            n = (seed / 0x7FFFFFFF) * 2 - 1
            boom = math.sin(2 * math.pi * (95 * math.exp(-t * 6) + 30) * t) * math.exp(-t * 5.5)
            crackle = n * math.exp(-t * 4.2) * (0.45 if (i // 350) % 3 == 0 else 0.18)
            out.append(max(-1.0, min(1.0, boom * 0.7 + crackle)))
    elif sfx_type == "whoosh":
        seed, prev = 424242, 0.0
        for i in range(int(SR * 0.38)):
            t = i / SR
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            n = (seed / 0x7FFFFFFF) * 2 - 1
            env = math.sin(math.pi * t / 0.38)
            prev = prev + (0.08 + 0.35 * env) * (n - prev)
            out.append(prev * env * 0.9)
    elif sfx_type == "boing":
        for i in range(int(SR * 0.50)):
            t = i / SR
            f = 220 + 280 * (1 - math.exp(-t * 7)) + 45 * math.sin(2 * math.pi * 22 * t)
            out.append(math.sin(2 * math.pi * f * t) * math.exp(-t * 4.8) * 0.75)
    elif sfx_type == "wind":
        seed, prev = 77777, 0.0
        for i in range(int(SR * 1.0)):
            t = i / SR
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            n = (seed / 0x7FFFFFFF) * 2 - 1
            prev = prev + 0.06 * (n - prev)
            out.append((prev * 0.6 + math.sin(2 * math.pi * (520 - 110 * t) * t) * 0.15) * math.sin(math.pi * t))
    return out


def gen_bgm_and_sfx_wav(total_dur: float, sfx_events: list, bgm_cfg: dict, out_wav: Path):
    n_samples = int(SR * (total_dur + 0.5))
    buf = [0.0] * n_samples

    if bgm_cfg.get("enabled", True) and not bgm_cfg.get("file"):
        bpm = float(bgm_cfg.get("bpm", 116.0))
        beat = 60.0 / bpm
        bgm_gain = float(bgm_cfg.get("gain", 0.095))
        bass = [130.81, 196.00, 146.83, 196.00, 164.81, 196.00, 174.61, 146.83]
        mel = [
            (0.0, 523.25), (0.5, 659.25), (1.0, 783.99), (1.5, 659.25),
            (2.0, 587.33), (2.5, 659.25), (3.0, 523.25), (3.5, 392.00),
            (4.0, 523.25), (4.5, 659.25), (5.0, 880.00), (5.5, 783.99),
            (6.0, 659.25), (6.5, 587.33), (7.0, 523.25), (7.5, 587.33),
        ]
        for b in range(int(total_dur / (8.0 * beat)) + 2):
            bar_t0 = b * 8.0 * beat
            for idx, freq in enumerate(bass):
                s0 = int((bar_t0 + idx * beat) * SR)
                for j in range(int(0.24 * SR)):
                    pos = s0 + j
                    if pos >= n_samples:
                        break
                    tt = j / SR
                    env = math.exp(-tt * 12.0) * (1 - math.exp(-tt * 220))
                    buf[pos] += (math.sin(2 * math.pi * freq * tt) * 0.75 + math.sin(4 * math.pi * freq * tt) * 0.25) * env * bgm_gain
            for off, freq in mel:
                s0 = int((bar_t0 + off * beat) * SR)
                for j in range(int(0.16 * SR)):
                    pos = s0 + j
                    if pos >= n_samples:
                        break
                    tt = j / SR
                    env = math.exp(-tt * 18.0) * (1 - math.exp(-tt * 300))
                    buf[pos] += math.sin(2 * math.pi * freq * tt) * env * (bgm_gain * 0.55)

        fade_start = int(max(0, total_dur - 1.0) * SR)
        for pos in range(fade_start, n_samples):
            buf[pos] *= max(0.0, 1.0 - (pos - fade_start) / SR)

    for ev in sfx_events:
        if ev.get("type"):
            samples = gen_sfx_samples(ev["type"])
            s0 = int(ev["time"] * SR)
            gain = ev.get("gain", 0.5) * 0.55
            for j, smp in enumerate(samples):
                pos = s0 + j
                if 0 <= pos < n_samples:
                    buf[pos] += smp * gain

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        raw = bytearray()
        for v in buf:
            raw.extend(struct.pack("<h", int(max(-0.98, min(0.98, v)) * 32767)))
        wf.writeframes(raw)


def fmt_srt_time(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(timeline: list, out_path: Path):
    lines = []
    idx = 1
    for seg in timeline:
        for sub in seg.get("subtitles", []):
            lines.append(str(idx))
            lines.append(f"{fmt_srt_time(seg['start'] + sub['start'])} --> {fmt_srt_time(seg['start'] + sub['end'])}")
            lines.append(sub["text"])
            lines.append("")
            idx += 1
    out_path.write_text("\n".join(lines), encoding="utf-8")


async def main():
    ap = argparse.ArgumentParser(description="StoryReel 配音、混音、时间轴")
    ap.add_argument("--only", help="强制重配的段号，如 2,4")
    ap.add_argument("--force", action="store_true", help="全部重配")
    ap.add_argument("--mix-only", action="store_true", help="不配音，只重混音效和 BGM")
    args = ap.parse_args()

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    only = {int(x) for x in args.only.split(",") if x.strip()} if args.only else set()
    cfg = json.loads((SRC_DIR / "episode.json").read_text(encoding="utf-8"))
    script_segs = parse_script_md(ROOT / "script.md")
    fps = int(cfg.get("fps", 24))

    cache_path = AUDIO_DIR / "words_cache.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    voice = cfg.get("tts_voice", "zh-CN-YunxiNeural")
    rate = cfg.get("tts_rate", "+16%")
    pitch = cfg.get("tts_pitch", "+2Hz")
    seg_cfg = cfg.get("segments", {})
    unknown = set(seg_cfg) - {s["id"] for s in script_segs}
    if unknown:
        raise SystemExit(f"episode.json 的 segments 里有 script.md 没有的段：{sorted(unknown)}")

    timeline, sfx_events, cur_f = [], [], 0
    for s in script_segs:
        sid, text = s["id"], s["text"]
        mp3 = AUDIO_DIR / f"{sid}.mp3"
        spoken, owner = map_subs(text, cfg.get("tts_subs", []))
        key = hashlib.sha1("|".join([spoken, voice, rate, pitch]).encode("utf-8")).hexdigest()
        old = cache.get(sid)
        fresh = isinstance(old, dict) and old.get("key") == key and mp3.exists()
        if args.mix_only:
            if not fresh:
                raise SystemExit(f"{sid} 的口播或配音参数改过（或还没配音），不能用 --mix-only")
        elif args.force or s["num"] in only or not fresh:
            words = await synth_tts(spoken, mp3, voice, rate, pitch)
            cache[sid] = {"key": key, "words": words}
            cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        words = cache[sid]["words"]

        audio_dur = ffprobe_duration(mp3)
        meta = seg_cfg.get(sid, {})
        kind = meta.get("kind", "hook" if s["num"] == 1 else ("ending" if s["num"] == len(script_segs) else "story"))
        pad = float(meta.get("pad_after", 0.90 if kind == "ending" else 0.35))
        n_frames = math.ceil((audio_dur + pad) * fps)  # 段长取整数帧，局部重渲才能严丝合缝
        start, end = cur_f / fps, (cur_f + n_frames) / fps

        times, word_starts, exact = char_times(text, spoken, owner, words, audio_dur)
        for n, sx in enumerate(meta.get("sfx", []), 1):
            where = f"{sid} 第 {n} 个音效"
            if sx.get("file"):
                if not (ROOT / sx["file"]).exists():
                    raise SystemExit(f"{where}：找不到文件 {sx['file']}（路径从本期文件夹算起）")
            elif sx.get("type") not in SFX_TYPES:
                raise SystemExit(f"{where}：没有「{sx.get('type')}」这种音效，可用：{', '.join(SFX_TYPES)}")
            sfx_events.append({**sx, "time": round(start + resolve_time(sx, text, times, where), 3)})

        kf = meta.get("keyframe_offsets")
        timeline.append({
            "id": sid, "num": s["num"], "kind": kind, "text": text,
            "audio_file": mp3.name, "audio_dur": round(audio_dur, 3),
            "start_frame": cur_f, "end_frame": cur_f + n_frames,
            "start": round(start, 6), "end": round(end, 6), "dur": round(n_frames / fps, 6),
            "keyframe_offsets": [round(resolve_time(v, text, times, f"{sid} 关键帧"), 3) for v in kf] if kf else None,
            "char_t": [round(t[0], 3) for t in times],
            "subtitles": [] if kind == "hook" else make_subtitles(text, times, word_starts, audio_dur, cfg),
        })
        print(f"  {sid} ({kind}): 配音 {audio_dur:.2f}s，本段 {n_frames / fps:.2f}s（{start:.2f} -> {end:.2f}）"
              + ("" if exact else "  [注意] 没拿到逐词时间，字幕按字数估算"))
        cur_f += n_frames

    total_dur = cur_f / fps
    print(f"总时长 {total_dur:.2f}s")

    bgm = cfg.get("bgm", {})
    bgm_file = bgm.get("file") if bgm.get("enabled", True) else None
    if bgm_file and not (ROOT / bgm_file).exists():
        raise SystemExit(f"找不到 BGM 文件 {bgm_file}（路径从本期文件夹算起）")
    bgm_sfx_wav = AUDIO_DIR / "bgm_sfx.wav"
    gen_bgm_and_sfx_wav(total_dur, sfx_events, bgm, bgm_sfx_wav)

    inputs, filters, labels = [], [], []

    def add(path, chain, loop=False):
        n = len(labels)
        inputs.extend((["-stream_loop", "-1"] if loop else []) + ["-i", ff_path(path)])
        filters.append(f"[{n}:a]{chain}[a{n}]")
        labels.append(f"[a{n}]")

    for item in timeline:
        ms = int(round(item["start"] * 1000))
        add(AUDIO_DIR / item["audio_file"], f"adelay={ms}|{ms},volume=1.15")
    add(bgm_sfx_wav, "volume=0.85")
    for ev in sfx_events:
        if ev.get("file"):
            ms = int(round(ev["time"] * 1000))
            add(ROOT / ev["file"], f"adelay={ms}|{ms},volume={float(ev.get('gain', 0.6))}")
    if bgm_file:
        add(ROOT / bgm_file, f"volume={float(bgm.get('gain', 0.12))},afade=t=out:st={max(0, total_dur - 1):.2f}:d=1", loop=True)
    filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:dropout_transition=0:"
                   "normalize=0,alimiter=limit=0.95[out]")

    full_mix = AUDIO_DIR / "full_mix.wav"
    cmd = ff_cmd("ffmpeg") + [
        "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[out]",
        "-ar", "44100", "-ac", "2", "-t", f"{total_dur:.3f}", ff_path(full_mix),
    ]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if res.returncode != 0:
        raise SystemExit("混音失败：\n" + res.stderr.decode("utf-8", "replace"))

    data = {
        "slug": cfg.get("slug", ROOT.name), "title": cfg.get("title", ""),
        "cover": cfg.get("cover", {}), "watermark": cfg.get("watermark", {}), "total_dur": round(total_dur, 6), "total_frames": cur_f,
        "fps": fps, "width": int(cfg.get("width", 1920)), "height": int(cfg.get("height", 1080)),
        "segments": timeline,
    }
    (SRC_DIR / "timeline.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (SRC_DIR / "timeline_data.js").write_text(
        "window.STORY_TIMELINE = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    srt_path = OUT_DIR / f"{data['slug']}.srt"
    write_srt(timeline, srt_path)
    print(f"已写出 {full_mix.name}、timeline.json、timeline_data.js、{srt_path.name}")


if __name__ == "__main__":
    asyncio.run(main())
