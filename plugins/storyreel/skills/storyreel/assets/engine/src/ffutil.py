"""ffmpeg / ffprobe 调用：PATH 里有就直接用；Windows 上没装时改用 WSL 里的。"""
import os
import shutil
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")  # 终端编码打不出的字符不让脚本中断
    except Exception:
        pass


def _use_wsl(tool: str) -> bool:
    return shutil.which(tool) is None and os.name == "nt" and shutil.which("wsl") is not None


def ff_cmd(tool: str) -> list:
    if shutil.which(tool):
        return [tool]
    if _use_wsl(tool):
        # -e 不经过 shell：路径里的空格、滤镜里的 ; 和 | 都原样传过去
        return ["wsl", "-e", tool]
    raise SystemExit(f"找不到 {tool}：请安装 ffmpeg，或在 WSL 里安装（sudo apt install ffmpeg）")


def ff_path(path) -> str:
    p = str(Path(path).resolve())
    if _use_wsl("ffmpeg") and len(p) >= 2 and p[1] == ":":
        return f"/mnt/{p[0].lower()}{p[2:].replace(chr(92), '/')}"
    return p


def find_font():
    for c in (
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/System/Library/Fonts/PingFang.ttc",
    ):
        if os.path.exists(c):
            return c
    return None
