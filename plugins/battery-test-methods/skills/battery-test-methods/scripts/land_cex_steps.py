#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
蓝电（LAND）.cex 数据文件 → 实际执行过的工步序列和反推的程序结构。只用标准库，只读。

蓝电的工步方案文件（.spi）格式不公开，这里不读它；.cex 数据文件里每个工步开始时有一条
控制记录（cd 22：程序工步号 + 工步类型），紧跟一条设定值记录（cc 23：设定电流 + 设定倍率）。
把这些记录按顺序列出来，再把“回到前面的工步号”识别为循环，就能看出测试实际按什么程序跑的。

格式（LANDdt V7，文件头偏移 6 处格式号为 4；来源：ECSuite 的 land_cex.py，用蓝电 DLL 逐点对照过）
  文件头 64 字节：0x00 魔数 10 11 09 88；0x18 u16 电压量程 V；0x1A u16 电流量程 mA；
                 0x1C f32 活性物质质量 g；0x30 u32 开始时间（Unix 秒）；0x38 f32 标称比容量 mAh/g
  之后是 16 字节对齐的单元：数据块 aa aa ff ff <4B 标识> … bb bb ff ff <同样 4B>（工步程序等）；
  控制记录第 2–4 字节为 cc ff ff：cd 22 = 新工步（+6 u16 工步号，最高位为 1；+8 u8 类型；+12 u32 开始时间），
  紧随其后的 cc 23 = 设定值（+10 i16 电流计数；+12 f32 倍率 C）。
  电流 mA = 计数 × 2 × 电流量程(A) / 32256 × 1000。

用法
  python land_cex_steps.py 文件.cex            # 程序结构 + 工步汇总
  python land_cex_steps.py 文件.cex --all      # 另外列出每个实际执行的工步
"""
from __future__ import annotations

import argparse
import datetime as _dt
import struct
import sys
from collections import OrderedDict
from pathlib import Path

MAGIC = b"\x10\x11\x09\x88"
MODE_NAMES = {
    2: "恒流放电", 3: "恒流充电", 4: "恒压放电", 5: "恒压充电",
    19: "恒功率放电", 20: "恒功率充电", 21: "恒阻充电", 22: "恒阻放电",
    26: "直流内阻检测", 112: "静置", 114: "CCCV放电", 115: "CCCV充电",
    116: "悬挂", 117: "倍率放电", 118: "倍率充电", 121: "随机静置", 127: "温箱联动",
}


def _block_ends(buf: bytes, start: int):
    """返回 {数据块起始单元号: 结束单元号}。"""
    out = {}
    pos = start
    n = (len(buf) - start) // 16
    k = 0
    while k < n:
        off = start + 16 * k
        if buf[off:off + 4] == b"\xaa\xaa\xff\xff":
            tail = b"\xbb\xbb\xff\xff" + buf[off + 4:off + 8]
            e = off + 16
            while True:
                e = buf.find(tail, e)
                if e < 0 or (e - start) % 16 == 0:
                    break
                e += 1
            if e < 0:
                out[k] = n          # 没有结尾：测试还在进行，之后全部忽略
                break
            out[k] = (e - start) // 16
            k = out[k] + 1
            continue
        k += 1
    return out


def read_steps(path: str):
    buf = Path(path).read_bytes()
    if buf[:4] != MAGIC:
        raise SystemExit("不是蓝电 .cex 文件（文件头不对）")
    if buf[6] != 4:
        raise SystemExit(f"格式号 {buf[6]}：只支持 LANDdt V7 保存的 .cex（格式号 4），请先用 LANDdt V7 打开另存")
    v_range, i_range = struct.unpack_from("<HH", buf, 0x18)
    mass_g = struct.unpack_from("<f", buf, 0x1C)[0]
    start_unix = struct.unpack_from("<I", buf, 0x30)[0]
    nominal = struct.unpack_from("<f", buf, 0x38)[0]
    if not (1.0 <= nominal <= 1e5):
        nominal = None
    blocks = _block_ends(buf, 0x40)
    n = (len(buf) - 0x40) // 16
    steps = []
    k, prev_mark = 0, False
    last_t = None
    while k < n:
        if k in blocks:
            k = blocks[k] + 1
            prev_mark = False
            continue
        off = 0x40 + 16 * k
        u = buf[off:off + 16]
        if u[1:4] == b"\xcc\xff\xff":
            if u[0] == 0xCD and u[4] == 0x22:
                prog = struct.unpack_from("<H", u, 6)[0] & 0x7FFF
                steps.append({"prog": prog, "mode": u[8], "start": struct.unpack_from("<I", u, 12)[0],
                              "rate": None, "cur": None, "t0": None, "t1": None})
                prev_mark = True
            elif prev_mark and u[0] == 0xCC and u[4] == 0x23:
                cnt = struct.unpack_from("<h", u, 10)[0]
                rate = struct.unpack_from("<f", u, 12)[0]
                cur = abs(cnt * 2 * i_range / 32256)
                steps[-1]["cur"] = round(cur, 4) if cur > 0 else None
                steps[-1]["rate"] = round(rate, 4) if 0 < rate < 1e4 else None
                prev_mark = False
            else:
                prev_mark = False
        else:
            prev_mark = False
            if steps:
                t = struct.unpack_from("<I", u, 0)[0] / 100.0
                s = steps[-1]
                if s["t0"] is None:
                    s["t0"] = t
                s["t1"] = t
        k += 1
    info = {"v_range": v_range, "i_range": i_range, "mass_mg": mass_g * 1000,
            "nominal": nominal, "start": start_unix}
    return info, steps


def loops(seq):
    """找出“回到前面的工步号”的回跳 b→a，每种回跳出现 N 次 ⇒ 步 a–b 共执行 N+1 遍。"""
    out = OrderedDict()
    for x, y in zip(seq, seq[1:]):
        if y <= x:
            out[(y, x)] = out.get((y, x), 0) + 1
    return out


def fmt_dur(s):
    if s is None:
        return "—"
    if s >= 3600:
        return f"{s / 3600:.2f} h"
    if s >= 60:
        return f"{s / 60:.1f} min"
    return f"{s:.0f} s"


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="蓝电 .cex → 实际执行的工步和程序结构（只读）")
    ap.add_argument("cex")
    ap.add_argument("--all", action="store_true", help="列出每个实际执行的工步")
    a = ap.parse_args(argv)
    info, steps = read_steps(a.cex)
    if not steps:
        raise SystemExit("文件里没有工步记录")
    print(f"## {Path(a.cex).name}")
    print()
    c1 = info["nominal"] * info["mass_mg"] / 1000 if info["nominal"] and info["mass_mg"] > 0 else None
    print(f"量程 {info['v_range']} V / {info['i_range']} mA；活性物质 {info['mass_mg']:.4f} mg；"
          f"标称比容量 {info['nominal'] if info['nominal'] else '未填'} mAh/g"
          + (f"；1C = {c1:.4f} mA" if c1 else "")
          + f"；开始 {_dt.datetime.fromtimestamp(info['start']).strftime('%Y-%m-%d %H:%M')}（测试电脑本地时间）")
    for i, s in enumerate(steps):
        nxt = steps[i + 1]["start"] if i + 1 < len(steps) else None
        s["dur"] = (nxt - s["start"]) if nxt else (s["t1"] - s["t0"] if s["t0"] is not None else None)
    table = OrderedDict()
    for s in steps:
        d = table.setdefault(s["prog"], {"modes": set(), "rates": set(), "curs": set(), "n": 0, "durs": []})
        d["modes"].add(s["mode"])
        if s["rate"]:
            d["rates"].add(s["rate"])
        if s["cur"]:
            d["curs"].add(s["cur"])
        d["n"] += 1
        if s["dur"] is not None:
            d["durs"].append(s["dur"])
    print()
    print("| 程序步 | 类型 | 设定倍率 | 设定电流 | 执行次数 | 时长（中位 / 最长） |")
    print("|---|---|---|---|---|---|")
    for p in sorted(table):
        d = table[p]
        durs = sorted(d["durs"])
        med = durs[len(durs) // 2] if durs else None
        print(f"| {p} | {'、'.join(MODE_NAMES.get(m, f'未知({m})') for m in sorted(d['modes']))} "
              f"| {'、'.join(f'{r:g} C' for r in sorted(d['rates'])) or '—'} "
              f"| {'、'.join(f'{c:g} mA' for c in sorted(d['curs'])) or '—'} | {d['n']} "
              f"| {fmt_dur(med)} / {fmt_dur(durs[-1] if durs else None)} |")
    print()
    seq = [s["prog"] for s in steps]
    print("循环（由“回到前面的工步号”反推）：")
    for (a_, b_), n in loops(seq).items():
        print(f"- 步 {a_}–{b_}：回跳 {n} 次，共执行 {n + 1} 遍")
    print(f"- 最后执行的是步 {seq[-1]}（{MODE_NAMES.get(steps[-1]['mode'], steps[-1]['mode'])}）；"
          "测试若被手动停止，最后一个循环会少于程序设定的遍数")
    print()
    print("程序里的循环 / 跳转控制步本身不产生记录，所以工步号会跳号（例如 5 → 7）。"
          "时长按相邻工步的开始时间算（秒级）。")
    if a.all:
        print()
        print("| # | 程序步 | 类型 | 倍率 | 电流 mA | 时长 |")
        print("|---|---|---|---|---|---|")
        for i, s in enumerate(steps):
            print(f"| {i} | {s['prog']} | {MODE_NAMES.get(s['mode'], s['mode'])} | {s['rate'] or ''} "
                  f"| {s['cur'] or ''} | {fmt_dur(s['dur'])} |")


if __name__ == "__main__":
    main()
