#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
辰华（CHI660E / CHI604E 等）宏脚本 .mcr 工具，只用标准库。

子命令
  show  宏 → 可读的步骤表，并检查参数范围（.mcr 原文件只读）
  gen   YAML / JSON 描述 → .mcr（ASCII，CRLF，以 end 结尾）

宏的写法和参数范围取自 ECSuite 的方法生成器（对照 CHI660E 宏命令参考和用户实际用过的宏验证）：
  folder: 路径      保存目录，只能是 ASCII（不能有中文）
  fileoverride      覆盖同名文件不提示
  tech=cv|lsv|imp|cp|...   选择技术；之后是参数行 key=value 和开关行（eio、autosens、prioe…）
  run               运行；save=名 / tsave=名 分别存二进制和文本
  end               宏结束（之后的行被忽略）
参数单位：电位 V，扫速 V/s，电流 A，时间 s，频率 Hz，交流振幅 V。

用法
  python chi_macro.py show 宏.mcr
  python chi_macro.py gen 描述.yaml -o 宏.mcr
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from neware_steps import load_yaml, fmt_num as _fmt  # noqa: E402  共用极简 YAML

# 允许范围（闭区间）
RANGES = {
    "cv": {"ei": (-10, 10), "eh": (-10, 10), "el": (-10, 10), "ef": (-10, 10),
           "v": (1e-6, 2e4), "cl": (1, 10000), "si": (0.001, 0.064), "qt": (0, 100000)},
    "lsv": {"ei": (-10, 10), "ef": (-10, 10), "v": (1e-6, 2e4), "qt": (0, 100000)},
    "imp": {"ei": (-10, 10), "fh": (0.001, 100000), "fl": (0.0001, 10000),
            "amp": (0.001, 0.4), "qt": (0, 100000)},
    "cp": {"ic": (0, 0.25), "ia": (0, 0.25), "eh": (-10, 10), "el": (-10, 10),
           "tc": (0.05, 100000), "ta": (0.05, 100000), "si": (0.0025, 32), "cl": (1, 1000000)},
}
TECH_NAMES = {"cv": "循环伏安 CV", "lsv": "线性扫描 LSV", "imp": "交流阻抗 EIS", "cp": "计时电位（恒流）CP",
              "it": "电流-时间 i-t", "ca": "计时电流 CA", "ocpt": "开路电位-时间", "tafel": "Tafel",
              "dpv": "差分脉冲 DPV", "swv": "方波伏安 SWV"}
SWITCHES = {"eio": "起始电位 = 开路电位", "autosens": "自动灵敏度", "impautosens": "EIS 自动灵敏度",
            "prioe": "电位优先（到电位就停）", "priot": "时间优先", "fileoverride": "覆盖同名文件"}

# gen 时各技术参数的书写顺序（和 ECSuite / 用户宏一致）
ORDER = {
    "cv": ["ei", "eh", "el", "ef", "pn", "v", "cl", "si", "autosens", "qt"],
    "lsv": ["ei", "ef", "v", "autosens", "qt"],
    "imp": ["ei", "fh", "fl", "amp", "impautosens", "qt"],
    "cp": ["ic", "ia", "eh", "el", "pn", "tc", "ta", "si", "cl", "prio"],
}


def fmt(x) -> str:
    """定点、无科学计数法、去尾零（CHI 宏里不要写 1e-4）。"""
    if isinstance(x, str):
        return x
    if isinstance(x, bool):
        raise SystemExit("数值参数不能是 true/false")
    xf = float(x)
    if xf == int(xf) and abs(xf) < 1e15:
        return str(int(xf))
    return _fmt(xf, 10)


# ---------------------------------------------------------------- show

def parse_macro(text: str):
    """按顺序执行宏，返回 (folder, runs, notes)。runs 的每项是 run 时刻生效的参数。"""
    folder, runs, notes = None, [], []
    tech, params, switches = None, {}, set()
    pending_save = None
    loop = None
    for n, raw in enumerate(text.splitlines(), 1):
        ln = raw.strip()
        if not ln:
            continue
        low = ln.lower()
        if low == "end":
            break
        if low.startswith("folder"):
            folder = ln.split(":", 1)[1].strip() if ":" in ln else ln.split("=", 1)[-1].strip()
            continue
        if "=" in ln:
            k, v = [x.strip() for x in ln.split("=", 1)]
            k = k.lower()
            if k == "tech":
                tech, params, switches = v.lower(), {}, set()
                continue
            if k in ("save", "tsave"):
                if runs and runs[-1]["save"] is None and k == "save":
                    runs[-1]["save"] = v
                elif runs and k == "tsave":
                    runs[-1]["tsave"] = v
                continue
            if k == "for":
                loop = (v, len(runs))
                continue
            params[k] = v
            continue
        if low == "run":
            runs.append({"tech": tech, "params": dict(params), "switches": set(switches),
                         "save": None, "tsave": None, "line": n,
                         "loop": loop[0] if loop else None})
            continue
        if low == "next":
            loop = None
            continue
        if low in ("prioe", "priot"):
            switches.discard("prioe")
            switches.discard("priot")
        if low == "eio":
            params.pop("ei", None)
        switches.add(low)
        if low not in SWITCHES and low not in ("fileoverride", "macrotest", "beep", "celloff", "cellon"):
            notes.append(f"第 {n} 行：{ln!r}（未解释的命令，按原样保留）")
    return folder, runs, notes


def check_run(r) -> list:
    errs = []
    rng = RANGES.get(r["tech"], {})
    for k, (lo, hi) in rng.items():
        if k in r["params"]:
            try:
                v = float(r["params"][k])
            except ValueError:
                errs.append(f"{k}={r['params'][k]} 不是数字")
                continue
            if not (lo <= v <= hi):
                errs.append(f"{k}={r['params'][k]} 超出范围 [{fmt(lo)}, {fmt(hi)}]")
    p = r["params"]
    try:
        if r["tech"] == "cp" and "eh" in p and "el" in p and float(p["eh"]) - float(p["el"]) < 0.02 - 1e-9:
            errs.append("恒流要求 eh − el ≥ 0.02 V")
        if r["tech"] == "cv" and "eh" in p and "el" in p and float(p["eh"]) - float(p["el"]) < 0.01 - 1e-9:
            errs.append("CV 要求 eh − el ≥ 0.01 V")
    except ValueError:
        pass
    for k, v in p.items():
        if re.search(r"\d[eE][-+]?\d", v):
            errs.append(f"{k}={v} 用了科学计数法，CHI 宏里写成定点小数更稳妥")
    return errs


def describe_run(r) -> str:
    p, s, t = r["params"], r["switches"], r["tech"]
    parts = []
    if t in ("cv", "lsv", "imp"):
        parts.append("起始 = 开路" if "eio" in s else (f"起始 {p['ei']} V" if "ei" in p else ""))
    if t == "cv":
        parts.append(f"{p.get('el', '?')}–{p.get('eh', '?')} V")
        if "ef" in p:
            parts.append(f"终止 {p['ef']} V")
        parts.append("先负扫" if p.get("pn", "").lower() == "n" else "先正扫" if p.get("pn") else "")
        if "v" in p:
            parts.append(f"{fmt(float(p['v']) * 1000)} mV/s")
        if "cl" in p:
            cl = int(float(p["cl"]))
            parts.append(f"{cl} 段" + (f" = {cl // 2} 圈" if cl % 2 == 0 else ""))
        if "si" in p:
            parts.append(f"采样 {fmt(float(p['si']) * 1000)} mV")
    elif t == "lsv":
        parts.append(f"→ {p.get('ef', '?')} V")
        if "v" in p:
            parts.append(f"{fmt(float(p['v']) * 1000)} mV/s")
    elif t == "imp":
        parts.append(f"{p.get('fh', '?')} → {p.get('fl', '?')} Hz")
        if "amp" in p:
            parts.append(f"振幅 {fmt(float(p['amp']) * 1000)} mV")
    elif t == "cp":
        pn = p.get("pn", "").lower()
        cur = p.get("ia" if pn == "p" else "ic", p.get("ic") or p.get("ia"))
        if cur is not None:
            parts.append(f"{'充电（阳极）' if pn == 'p' else '放电（阴极）' if pn == 'n' else ''}"
                         f" {fmt(float(cur) * 1000)} mA")
        if pn == "p" and "eh" in p:
            parts.append(f"到 {p['eh']} V 停（下限 {p.get('el', '?')} V）")
        elif pn == "n" and "el" in p:
            parts.append(f"到 {p['el']} V 停（上限 {p.get('eh', '?')} V）")
        else:
            parts.append(f"{p.get('el', '?')}–{p.get('eh', '?')} V")
        if "tc" in p or "ta" in p:
            parts.append(f"最长 {p.get('tc') or p.get('ta')} s")
        if "si" in p:
            parts.append(f"每 {p['si']} s 记一点")
        if "cl" in p and p["cl"] != "1":
            parts.append(f"{p['cl']} 段")
        if "prioe" in s:
            parts.append("电位优先")
        elif "priot" in s:
            parts.append("时间优先")
    else:
        parts.append(" ".join(f"{k}={v}" for k, v in p.items()))
    if "qt" in p and t != "cp" and float(p["qt"] or 0) > 0:
        parts.append(f"静置 {p['qt']} s")
    return "，".join(x for x in parts if x)


def cmd_show(a):
    text = Path(a.file).read_bytes().decode("ascii", errors="replace")
    folder, runs, notes = parse_macro(text)
    print(f"## {Path(a.file).name}")
    print()
    print(f"保存目录 {folder or '（没写 folder，数据存到 CHI 默认目录）'}；共 {len(runs)} 次测量")
    if folder and not folder.isascii():
        print("**错误：保存路径含非 ASCII 字符，CHI 宏不支持**")
    if "\nend" not in text.replace("\r\n", "\n").lower() and not text.lower().strip().endswith("end"):
        print("**提示：宏没有以 end 结尾**")
    print()
    print("| # | 技术 | 设定 | 文件名 | 检查 |")
    print("|---|---|---|---|---|")
    for i, r in enumerate(runs, 1):
        errs = check_run(r)
        name = r["save"] or r["tsave"] or "（未保存！）"
        loop = f"（循环 {r['loop']} 次）" if r["loop"] else ""
        print(f"| {i} | {TECH_NAMES.get(r['tech'], r['tech'])}{loop} | {describe_run(r)} | {name} "
              f"| {'；'.join(errs) or '✓'} |")
    for n in notes:
        print("- " + n)


# ---------------------------------------------------------------- gen

def gen_macro(spec: dict, warn=print) -> str:
    folder = spec.get("folder")
    if not folder:
        raise SystemExit("描述里要写 folder（保存目录，ASCII 路径）")
    if not str(folder).isascii():
        raise SystemExit(f"CHI 宏的保存路径只能是 ASCII（不能有中文）：{folder}")
    lines = [f"folder: {folder}"]
    if spec.get("fileoverride", True):
        lines.append("fileoverride")
    lines.append("")
    prev_tech, prev = None, {}
    for i, st in enumerate(spec.get("steps") or [], 1):
        st = dict(st)
        tech = str(st.pop("tech", "")).lower()
        if tech not in ORDER:
            raise SystemExit(f"第 {i} 步：tech 只支持 {', '.join(ORDER)}（其他技术请直接写 raw 行）")
        save = st.pop("save", None)
        if not save:
            raise SystemExit(f"第 {i} 步：要写 save（文件名）")
        raw = st.pop("raw", []) or []
        # 便捷写法 → CHI 参数
        if "cycles" in st:
            st["cl"] = 2 * int(st.pop("cycles"))
        if "rate_mV_s" in st:
            st["v"] = float(st.pop("rate_mV_s")) / 1000
        if "sample_mV" in st:
            st["si"] = float(st.pop("sample_mV")) / 1000
        if "amp_mV" in st:
            st["amp"] = float(st.pop("amp_mV")) / 1000
        if tech == "cp":
            cur = st.pop("current_mA", None)
            if cur is not None:
                st.setdefault("ic", abs(float(cur)) / 1000)
                st.setdefault("ia", abs(float(cur)) / 1000)
            mode = st.pop("direction", None)
            target = st.pop("to_v", None)
            if mode is not None:
                if target is None:
                    raise SystemExit(f"第 {i} 步 cp：写了 direction 就要写 to_v（截止电位）")
                if mode == "charge":
                    st["pn"], st["eh"] = "p", target
                    st.setdefault("el", spec.get("lower"))
                elif mode == "discharge":
                    st["pn"], st["el"] = "n", target
                    st.setdefault("eh", spec.get("upper"))
                else:
                    raise SystemExit(f"第 {i} 步 cp：direction 只能是 charge 或 discharge")
                if st.get("el") is None or st.get("eh") is None:
                    raise SystemExit(f"第 {i} 步 cp：要给另一侧的电位限（描述顶层写 upper / lower，或本步写 eh / el）")
            st.setdefault("cl", 1)
            st.setdefault("prio", "e")
            if "tc" not in st and "ta" not in st:
                st["tc"] = st["ta"] = 100000
                warn(f"提示：第 {i} 步 cp 没写最长时间，用 100000 s（CHI 上限，约 27.8 h）。"
                     f"预计超时的长恒流要拆成几段相同的 cp（见 SKILL.md）。")
            st.setdefault("ta", st.get("tc"))
            st.setdefault("tc", st.get("ta"))
        start = st.pop("start", None)
        if start == "ocp":
            st["_eio"] = True
        elif start is not None:
            st["ei"] = start
        if tech in ("cv", "lsv"):
            st.setdefault("autosens", True)
            st.setdefault("qt", 0)
        if tech == "imp":
            st.setdefault("impautosens", True)
            st.setdefault("qt", 0)
            st.setdefault("amp", 0.005)
        if tech == "cv":
            st.setdefault("si", 0.001)
        unknown = [k for k in st if k not in ORDER[tech] and k not in ("_eio", "autosens", "impautosens")]
        if unknown:
            raise SystemExit(f"第 {i} 步 {tech}：不认识的参数 {unknown}；可用 {ORDER[tech]} 或用 raw: 直接写行")
        out = []
        compact = tech == "cv" and prev_tech == "cv" and spec.get("compact_cv", True)
        if compact:
            changed = [k for k in ORDER[tech] if k in st and prev.get(k) != st[k]]
            if any(k not in ("v", "cl") for k in changed) or st.get("_eio") != prev.get("_eio"):
                compact = False
        if not compact:
            out.append(f"tech={tech}")
            if st.get("_eio"):
                out.append("eio")
            for k in ORDER[tech]:
                if k == "autosens" or k == "impautosens":
                    if st.get(k):
                        out.append(k)
                elif k == "prio":
                    out.append("prioe" if st.get("prio", "e") == "e" else "priot")
                elif k in st and st[k] is not None:
                    if k == "ei" and st.get("_eio"):
                        continue
                    out.append(f"{k}={fmt(st[k])}")
        else:
            for k in ("v", "cl"):
                if k in st:
                    out.append(f"{k}={fmt(st[k])}")
        out.extend(raw)
        out += ["run", f"save={save}", f"tsave={save}", ""]
        r = {"tech": tech, "params": {k: fmt(v) for k, v in st.items() if not k.startswith("_")
                                      and k not in ("autosens", "impautosens", "prio")},
             "switches": set()}
        for e in check_run(r):
            raise SystemExit(f"第 {i} 步 {tech}：{e}")
        lines.extend(out)
        prev_tech, prev = tech, dict(st)
    lines.append("end")
    text = "\r\n".join(lines) + "\r\n"
    try:
        text.encode("ascii")
    except UnicodeEncodeError:
        raise SystemExit("CHI 宏只能含 ASCII 字符（文件名、路径都不能有中文）")
    return text


def cmd_gen(a):
    text = Path(a.spec).read_text(encoding="utf-8-sig")
    spec = json.loads(text) if a.spec.lower().endswith(".json") else load_yaml(text)
    warns = []
    out = gen_macro(spec, warn=warns.append)
    for w in warns:
        print(w, file=sys.stderr)
    if a.out:
        Path(a.out).write_bytes(out.encode("ascii"))
        print(f"已写出 {a.out}", file=sys.stderr)
    else:
        sys.stdout.write(out.replace("\r\n", "\n"))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="辰华 CHI 宏脚本：读、查、生成")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show")
    p.add_argument("file")
    p.set_defaults(func=cmd_show)
    p = sub.add_parser("gen")
    p.add_argument("spec")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_gen)
    a = ap.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
