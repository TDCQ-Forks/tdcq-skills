"""开新一期：从引擎模板建好本期文件夹。

  python new_episode.py --dest 20270101-主题名 --title "本期标题"
成片和字幕的文件名用去掉日期的主题名。
已有的文件（如先写好的 script.md）不会被覆盖。
"""
import argparse
import json
import re
import shutil
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
ENGINE = SKILL / "assets" / "engine" / "src"

CONFIG = {
    "fps": 24, "width": 1920, "height": 1080,
    "tts_voice": "zh-CN-YunxiNeural", "tts_rate": "+16%", "tts_pitch": "+2Hz",
    "tts_subs": [], "num_replacements": [], "num_protect": ["一个", "两个"], "subtitle_merge_short": False,
    "bgm": {"enabled": True, "bpm": 116, "gain": 0.095, "file": None},
    "watermark": {"text": "", "position": "top-left", "opacity": 0.6, "size": 30, "on_cover": True},
}


def main():
    ap = argparse.ArgumentParser(description="建 StoryReel 新一期的文件夹")
    ap.add_argument("--dest", required=True, help="本期文件夹，如 20270101-主题名")
    ap.add_argument("--title", required=True, help="本期标题")
    a = ap.parse_args()

    dest = Path(a.dest).resolve()
    slug = re.sub(r"^\d{8}-", "", dest.name)
    if (dest / "src" / "episode.json").exists():
        raise SystemExit(f"{dest} 已经建过工程，不重复建")

    for sub in ("src", "assets/audio", "output/keyframes"):
        (dest / sub).mkdir(parents=True, exist_ok=True)
    for f in ENGINE.iterdir():
        if f.is_file() and not (dest / "src" / f.name).exists():
            shutil.copy2(f, dest / "src" / f.name)
    cfg = {"slug": slug, "title": a.title, **CONFIG,
           "cover": {"pill_16x9": "今日副本 · 沙雕剧场", "title_16x9": a.title, "subtitle_16x9": "待填写",
                     "pill_3x4": "今日人生副本", "title_3x4": a.title, "subtitle_3x4": "待填写"},
           "segments": {}}
    (dest / "src" / "episode.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"已建好：{dest}")
    if not (dest / "script.md").exists():
        print("还缺 script.md，格式见 references/script_format.md")
    print("下一步：填 src/episode.json，再运行 python src/tts_mix.py")


if __name__ == "__main__":
    main()
