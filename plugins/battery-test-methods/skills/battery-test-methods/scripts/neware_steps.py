#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
新威（Neware）BTS 工步文件工具，只用 Python 标准库（3.8+）。

子命令
  extract  从 .ndax 里复制出 Step.xml / EditStep.xml / TestInfo.xml（.ndax 只读，不改原文件）
  show     把工步文件（BTS 保存的 .xml、.ndax 里的 Step.xml / EditStep.xml，或直接给 .ndax）
           解析成可读的步骤表；--spec 输出等价的 JSON 描述，可再交给 gen
  gen      从 YAML / JSON 描述生成 BTS 工步 XML（GB2312，CRLF）
  diff     逐字段比较两个工步文件（BTS 编辑格式和 .ndax 里的展开格式可以互相比较）

用法示例
  python neware_steps.py extract 样品.ndax -o 输出目录
  python neware_steps.py show 样品.ndax
  python neware_steps.py show C-Rate.xml --spec > c_rate.json
  python neware_steps.py gen c_rate.yaml -o C-Rate.xml
  python neware_steps.py diff 原文件.xml 新文件.xml

单位（从真实文件和测试数据反推，见 SKILL.md）
  时间 ms；电压 0.1 mV（Value=100 即 0.01 V）；电流 mA（正数，方向由工步类型决定）；
  倍率 C；SCQ = 活性物质质量（µg，取整）；SCQ_F = 质量(mg) × 1e-5；SpecificCap = 标称比容量 mAh/g。
"""
from __future__ import annotations

import argparse
import datetime as _dt
import io
import json
import re
import sys
import uuid
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

# ----------------------------------------------------------------------------
# 常量
# ----------------------------------------------------------------------------

# 工步类型。VERIFIED：在用户的真实工步文件和实测数据里对照过。TEMPLATE：代码和字段写法见于
# BTS 8.0 安装目录 StepManager\Template 里的新威官方模板，但没有实测数据。其余取自 NewareNDA 的
# 数据状态码表，工步文件里的写法没有样例。
STEP_TYPES = {
    1: ("cc_chg", "恒流充电"),
    2: ("cc_dchg", "恒流放电"),
    3: ("cv_chg", "恒压充电"),
    4: ("rest", "静置"),
    5: ("cycle", "循环"),
    6: ("end", "结束"),
    7: ("cccv_chg", "恒流恒压充电"),
    8: ("cp_dchg", "恒功率放电"),
    9: ("cp_chg", "恒功率充电"),
    10: ("cr_dchg", "恒阻放电"),
    13: ("pause", "暂停"),
    16: ("pulse", "脉冲"),
    19: ("cv_dchg", "恒压放电"),
    20: ("cccv_dchg", "恒流恒压放电"),
}
VERIFIED_TYPES = {1, 2, 4, 5, 6}
TEMPLATE_TYPES = {3, 7, 13, 19, 20}
TYPE_BY_NAME = {v[0]: k for k, v in STEP_TYPES.items()}

# 跳转条件的比较符。只见过 3（电压 ≥）和 5（电压 ≤），由 GITT 数据确认。
CMP_TYPES = {3: ">=", 5: "<="}
CMP_BY_OP = {v: k for k, v in CMP_TYPES.items()}
# 跳转条件的变量：type="1" 为电压（User_Info 里 VAR1=Voltage），值的单位 0.1 mV。
CND_VARS = {1: "V"}

# BTS 8 写出的 User_Info（变量表），用到跳转条件时一并写出。
_USER_VARS_BASE = [
    "Voltage", "VolMax", "VolMin", "Current", "CurMax", "CurMin", "StepTime", "TestTime",
    "Ah", "ChargeAh", "DischargeAh", "SumAh", "Wh", "ChargeWh", "DischargeWh", "SumWh",
    "AuxVMax", "AuxVMin", "AuxTMax", "AuxTMin", "MMAuxCur", "StepIndex", "CycleIndex",
    "ACIR", "EnvT", "CycleVMax",
]
_LS = ["Voltage", "VolMax", "VolMin", "Current", "CurMax", "CurMin", "StepTime", "Ah",
       "ChargeAh", "DischargeAh", "Wh", "ChargeWh", "DischargeWh", "AuxVMax", "AuxVMin",
       "AuxTMax", "AuxTMin", "MMAuxCur", "StepIndex", "CycleIndex", "ACIR", "EnvT"]
USER_VARS = (_USER_VARS_BASE + ["LS_" + s for s in _LS] + ["LC_" + s for s in _LS]
             + ["User%d" % i for i in range(1, 101)])

DEFAULT_CLIENT = "BTS Client 8.0.0.530(2024.02.23)(R3)"
CND_DEFAULT_ATTRS = {"Function": "0", "TimeGoto": "0", "ThrowParam": " 0",
                     "GlobleUserID": "2147483647", "GLobleType": "1",
                     "GlobalVar": "2147483647", "Aux": "0"}

# ----------------------------------------------------------------------------
# 读写 XML（保持 BTS 的排版：两空格缩进、CRLF、" />"）
# ----------------------------------------------------------------------------


def read_bytes(path: str | Path, member: str = "Step.xml") -> bytes:
    """读工步文件的字节。给 .ndax 时读其中的 member（默认 Step.xml）。只读。"""
    p = Path(path)
    if p.suffix.lower() == ".ndax" or zipfile.is_zipfile(p):
        with zipfile.ZipFile(p) as z:
            names = z.namelist()
            if member not in names:
                raise SystemExit(f"{p.name} 里没有 {member}（有：{', '.join(names)}）")
            return z.read(member)
    return p.read_bytes()


def parse_xml(data: bytes) -> ET.Element:
    """BTS 的 XML 声明是 GB2312；ElementTree 不支持多字节编码声明，先解码再去掉声明。"""
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    m = re.match(rb'<\?xml[^>]*encoding="([^"]+)"', data)
    enc = m.group(1).decode().lower() if m else "utf-8"
    if enc in ("gb2312", "gbk"):
        enc = "gb18030"
    # 新威官方模板（StepManager\Template）声明 GB2312，实际是 UTF-8：先按 UTF-8 严格解码，
    # 失败再按声明的编码（真正的 GB2312 中文几乎不可能是合法 UTF-8）。
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode(enc)
    text = re.sub(r"^\s*<\?xml[^>]*\?>", "", text)
    return ET.fromstring(text)


def _esc(v: str) -> str:
    return (v.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def serialize(root: ET.Element) -> bytes:
    """按 BTS 客户端的格式输出：GB2312、CRLF、两空格缩进，文件末尾没有换行。"""
    lines = ['<?xml version="1.0" encoding="GB2312"?>']

    def emit(e: ET.Element, depth: int) -> None:
        pad = "  " * depth
        attrs = "".join(f' {k}="{_esc(v)}"' for k, v in e.attrib.items())
        kids = list(e)
        if kids:
            lines.append(f"{pad}<{e.tag}{attrs}>")
            for c in kids:
                emit(c, depth + 1)
            lines.append(f"{pad}</{e.tag}>")
        elif re.fullmatch(r"Step\d+", e.tag):      # 空工步（结束）写成成对标签
            lines.append(f"{pad}<{e.tag}{attrs}>")
            lines.append(f"{pad}</{e.tag}>")
        else:
            lines.append(f"{pad}<{e.tag}{attrs} />")

    emit(root, 0)
    text = "\r\n".join(lines)
    try:
        return text.encode("gb2312")
    except UnicodeEncodeError as exc:
        raise SystemExit(f"有字符不能用 GB2312 编码（BTS 文件要求）：{text[exc.start:exc.end]!r}")


# ----------------------------------------------------------------------------
# 数值换算
# ----------------------------------------------------------------------------


def fmt_num(x: float, decimals: int = 6) -> str:
    """去掉多余的 0：0.0560 → 0.056，1.0 → 1。"""
    s = f"{x:.{decimals}f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


def parse_time_s(v) -> float:
    """'30s' '3min' '2h' '1h30min' 或数字（秒）→ 秒。"""
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().lower().replace(" ", "")
    if re.fullmatch(r"[\d.]+", s):
        return float(s)
    total, pos = 0.0, 0
    for m in re.finditer(r"([\d.]+)(ms|s|sec|min|m|h|hr|d)", s):
        if m.start() != pos:
            break
        n, u = float(m.group(1)), m.group(2)
        total += n * {"ms": 0.001, "s": 1, "sec": 1, "min": 60, "m": 60, "h": 3600,
                      "hr": 3600, "d": 86400}[u]
        pos = m.end()
    if pos != len(s) or pos == 0:
        raise SystemExit(f"看不懂的时间：{v!r}（可写 30s、3min、2h、1h30min 或秒数）")
    return total


def human_time(ms: float) -> str:
    s = ms / 1000.0
    if s >= 3600 and abs(s / 3600 - round(s / 3600, 2)) < 1e-9:
        return fmt_num(s / 3600, 2) + " h"
    if s >= 60 and abs(s / 60 - round(s / 60, 2)) < 1e-9:
        return fmt_num(s / 60, 2) + " min"
    return fmt_num(s, 3) + " s"


def v_to_raw(v: float) -> str:
    return str(int(round(float(v) * 10000)))


def raw_to_v(r: str) -> float:
    return int(float(r)) / 10000.0


# ----------------------------------------------------------------------------
# 解析：XML → 程序模型（字典）
# ----------------------------------------------------------------------------


def _val(e, path, default=None):
    x = e.find(path) if e is not None else None
    return x.get("Value") if x is not None else default


def load_program(root: ET.Element) -> dict:
    cfg = root.find("config")
    if cfg is None or cfg.get("type") != "Step File":
        raise SystemExit("不是新威 BTS 工步文件（找不到 config type=\"Step File\"）")
    head = cfg.find("Head_Info")
    prog = {"config": dict(cfg.attrib), "head": {}, "whole": None, "steps": [],
            "has_user_info": cfg.find("User_Info") is not None}
    for e in head if head is not None else []:
        prog["head"][e.tag] = dict(e.attrib)
    wp = cfg.find("Whole_Prt")
    if wp is not None:
        prog["whole"] = {"protect": _protect(wp.find("Protect")),
                         "record_ms": _val(wp, "Record/Main/Time")}
    for st in cfg.find("Step_Info"):
        s = {"id": int(st.get("Step_ID")), "type": int(st.get("Step_Type")),
             "record_ms": _val(st, "Record/Main/Time"),
             "protect": _protect(st.find("Protect")),
             "main": [], "other": [], "cnds": [], "unknown": []}
        lim = st.find("Limit")
        if lim is not None:
            for e in lim.findall("Main/*"):
                s["main"].append((e.tag, e.get("Value")))
            oth = lim.find("Other")
            if oth is not None:
                for e in oth:
                    if re.fullmatch(r"Cnd\d+", e.tag):
                        s["cnds"].append(dict(e.attrib))
                    else:
                        s["other"].append((e.tag, e.get("Value")))
            for e in lim:
                if e.tag == "LimitCndData" and len(e) == 0 and not (e.text or "").strip():
                    continue                    # 官方模板里常见的空节点
                if e.tag not in ("Main", "Other"):
                    s["unknown"].append(ET.tostring(e, encoding="unicode").strip())
        for e in st:
            if e.tag not in ("Record", "Limit", "Protect"):
                s["unknown"].append(ET.tostring(e, encoding="unicode").strip())
        prog["steps"].append(s)
    return prog


def _protect(p) -> dict:
    """Protect 节点 → {'Volt/Upper': '35000', ...}，保持顺序。"""
    out = {}
    if p is None:
        return out

    def walk(e, prefix):
        for c in e:
            key = f"{prefix}/{c.tag}" if prefix else c.tag
            if c.get("Value") is not None:
                out[key] = c.get("Value")
            walk(c, key)

    main = p.find("Main")
    walk(main if main is not None else p, "")
    return out


# ----------------------------------------------------------------------------
# show：程序模型 → 可读的表
# ----------------------------------------------------------------------------


def mass_mg(prog) -> float | None:
    h = prog["head"]
    if "SCQ_F" in h:
        return float(h["SCQ_F"]["Value"]) * 1e5
    if "SCQ" in h:
        return float(h["SCQ"]["Value"]) / 1000.0
    return None


def one_c_mA(prog) -> float | None:
    mc = prog["head"].get("MultCap", {}).get("Value")
    if mc:                       # RateType 105：标称容量，单位 mA·s（官方 HPPC 模板：6 Ah ↔ 21600000）
        return float(mc) / 3600.0
    m = mass_mg(prog)
    cap = prog["head"].get("SpecificCap", {}).get("Value")
    if m is None or cap is None:
        return None
    return float(cap) * m / 1000.0


def describe_cnd(c: dict) -> str:
    t = int(c.get("type", -1))
    var = CND_VARS.get(t) or (f"{USER_VARS[t - 1]}(变量{t})" if 1 <= t <= len(USER_VARS) else f"变量{t}")
    op = CMP_TYPES.get(int(c.get("CmpType", -1)), f"比较{c.get('CmpType')}")
    op = {">=": "≥", "<=": "≤"}.get(op, op)
    val = c.get("Value")
    if var == "V":
        val = fmt_num(raw_to_v(val), 4) + " V"
    return f"{var} {op} {val} → 跳到第 {c.get('Jump_Line')} 步"


def describe_step(s: dict, prog: dict):
    """返回 (类型名, 参数, 截止/跳转, 备注)。"""
    code, name = STEP_TYPES.get(s["type"], (f"type{s['type']}", f"未知类型 {s['type']}"))
    main = dict(s["main"])
    params, stops, notes = [], [], []
    if s["type"] == 5:
        o = dict(s["other"])
        start, n = o.get("Start_Step"), o.get("Cycle_Count")
        params.append(f"回到第 {start} 步，共 {n} 遍")
        if n and int(n) >= 1000:
            notes.append("次数很大，相当于一直循环到手动停止")
        return name, "；".join(params), "", "；".join(notes)
    if "Curr" in main or "Rate" in main:
        cur = main.get("Curr")
        rate = main.get("Rate")
        txt = []
        if rate is not None:
            txt.append(f"{fmt_num(float(rate), 4)} C")
        if cur is not None:
            txt.append(f"{fmt_num(float(cur), 7)} mA")
        params.append(" = ".join(txt))
        c1 = one_c_mA(prog)
        if rate is not None and cur is not None and c1:
            expect = float(rate) * c1
            if abs(expect - float(cur)) > max(0.0006, 0.002 * expect):
                notes.append(f"电流和倍率对不上：{fmt_num(float(rate),4)}C × 1C({fmt_num(c1,4)} mA)"
                             f" = {fmt_num(expect,4)} mA")
    if "Volt" in main:
        params.append(f"恒压 {fmt_num(raw_to_v(main['Volt']), 4)} V")
    if "Time" in main:
        (params if s["type"] == 4 else stops).append(
            ("时长 " if s["type"] == 4 else "最长 ") + human_time(float(main["Time"])))
    if "Stop_Volt" in main:
        stops.append(("V ≥ " if s["type"] in (1, 3, 7, 9) else "V ≤ ")
                     + fmt_num(raw_to_v(main["Stop_Volt"]), 4) + " V")
    if "Stop_Curr" in main:
        stops.append(f"I ≤ {fmt_num(float(main['Stop_Curr']), 6)} mA")
    for k, v in s["main"]:
        if k not in ("Curr", "Rate", "Volt", "Time", "Stop_Volt", "Stop_Curr"):
            stops.append(f"{k}={v}")
    for k, v in s["other"]:
        stops.append(f"{k}={v}")
    for c in s["cnds"]:
        stops.append(describe_cnd(c))
    if s["unknown"]:
        notes.append("其他字段：" + " ".join(s["unknown"]))
    if s["type"] in TEMPLATE_TYPES:
        pass
    elif s["type"] not in VERIFIED_TYPES:
        notes.append("此类型没有样例验证")
    return name, "；".join(params), "；".join(stops), "；".join(notes)


def render_table(prog: dict, title: str = "") -> str:
    out = []
    h = prog["head"]
    g = lambda k: h.get(k, {}).get("Value")
    out.append(f"## {title or '工步程序'}")
    out.append("")
    meta = []
    for k, label in (("PN", "条码"), ("Remark", "备注"), ("Creator", "创建者")):
        if g(k):
            meta.append(f"{label} {g(k)}")
    m = mass_mg(prog)
    if g("MultCap"):
        meta.append(f"标称容量 {fmt_num(float(g('MultCap')) / 3600, 3)} mAh")
    elif m is not None and g("SpecificCap"):
        meta.append(f"活性物质 {fmt_num(m, 4)} mg")
    elif m is not None:
        meta.append(f"SCQ {g('SCQ')}（没有比容量，含义未确认）")
    if g("SpecificCap"):
        meta.append(f"标称比容量 {g('SpecificCap')} mAh/g")
    c1 = one_c_mA(prog)
    if c1:
        meta.append(f"1C = {fmt_num(c1, 4)} mA")
    if g("RateType"):
        meta.append(f"RateType {g('RateType')}")
    out.append("；".join(meta))
    rec, prot = None, {}
    if prog["whole"]:
        rec, prot = prog["whole"]["record_ms"], prog["whole"]["protect"]
    else:   # 展开格式：取第一个有记录条件的工步
        for s in prog["steps"]:
            if s["record_ms"]:
                rec, prot = s["record_ms"], s["protect"]
                break
    line = []
    if rec:
        line.append(f"记录间隔 {human_time(float(rec))}")
    if prot:
        up, lo = prot.get("Volt/Upper"), prot.get("Volt/Lower")
        if up is not None or lo is not None:
            line.append("电压保护 " + (f"{fmt_num(raw_to_v(lo),4)} V" if lo else "—")
                        + " ~ " + (f"{fmt_num(raw_to_v(up),4)} V" if up else "—"))
        extra = {k: v for k, v in prot.items() if k not in ("Volt/Upper", "Volt/Lower")}
        if extra:
            line.append("其他保护 " + " ".join(f"{k}={v}" for k, v in extra.items()))
    if line:
        out.append("；".join(line) + ("（全局）" if prog["whole"] else "（每步相同时只列一次）"))
    out.append("")
    out.append("| 步 | 类型 | 设定 | 截止 / 跳转 | 备注 |")
    out.append("|---|---|---|---|---|")
    for s in prog["steps"]:
        name, p, stp, note = describe_step(s, prog)
        if not prog["whole"] and (s["record_ms"] != rec or s["protect"] != prot) and s["type"] not in (5, 6):
            note = "；".join(x for x in (note, f"本步记录/保护不同：{s['record_ms']} {s['protect']}") if x)
        out.append(f"| {s['id']} | {name} | {p} | {stp} | {note} |")
    out.append("")
    out.append("流程：")
    out.extend("- " + x for x in flow_summary(prog))
    return "\n".join(out)


def flow_summary(prog: dict) -> list:
    """把循环工步翻译成“第 a–b 步共 n 遍”。"""
    lines = []
    for s in prog["steps"]:
        if s["type"] == 5:
            o = dict(s["other"])
            a, n = int(o.get("Start_Step", 0)), int(o.get("Cycle_Count", 0))
            body = [x for x in prog["steps"] if a <= x["id"] < s["id"]]
            kinds = []
            for x in body:
                nm, p, _, _ = describe_step(x, prog)
                if x["type"] in (1, 2, 3, 7, 19, 20):
                    kinds.append(f"{nm} {p.split(' = ')[0]}")
            lines.append(f"第 {a}–{s['id'] - 1} 步共执行 {n} 遍"
                         + (f"（{'，'.join(kinds)}）" if kinds else ""))
        for c in s["cnds"]:
            lines.append(f"第 {s['id']} 步：{describe_cnd(c)}（优先于本步的截止电压）")
    return lines


# ----------------------------------------------------------------------------
# 程序模型 → 描述（spec），和 gen 的输入格式相同
# ----------------------------------------------------------------------------


def program_to_spec(prog: dict, keep_meta: bool = False) -> dict:
    h = prog["head"]
    g = lambda k: h.get(k, {}).get("Value")
    spec = {}
    for k, key in (("Creator", "creator"), ("PN", "barcode"), ("Remark", "remark")):
        if g(k) is not None:
            spec[key] = g(k)
    if g("SCQ_F") is not None:
        spec["mass_mg"] = float(fmt_num(float(g("SCQ_F")) * 1e5, 6))
    if g("SpecificCap") is not None:
        spec["specific_capacity"] = float(g("SpecificCap"))
    if g("RateType") not in (None, "104"):
        spec["rate_type"] = int(g("RateType"))
    rec, prot = None, {}
    if prog["whole"]:
        rec, prot = prog["whole"]["record_ms"], prog["whole"]["protect"]
    else:
        for s in prog["steps"]:
            if s["record_ms"]:
                rec, prot = s["record_ms"], s["protect"]
                break
    if rec:
        spec["record_interval"] = human_time(float(rec)).replace(" ", "")
    if prot:
        spec["protect"] = {}
        if "Volt/Upper" in prot:
            spec["protect"]["v_upper"] = raw_to_v(prot["Volt/Upper"])
        if "Volt/Lower" in prot:
            spec["protect"]["v_lower"] = raw_to_v(prot["Volt/Lower"])
    steps = []
    for s in prog["steps"]:
        code = STEP_TYPES.get(s["type"], (f"type{s['type']}",))[0]
        d = {"type": code}
        main = dict(s["main"])
        if s["type"] == 5:
            o = dict(s["other"])
            d["from"] = int(o["Start_Step"])
            d["count"] = int(o["Cycle_Count"])
        else:
            if "Rate" in main:
                d["rate"] = float(main["Rate"])
            if "Curr" in main:
                d["current_mA"] = float(main["Curr"])
            if "Volt" in main:
                d["cv_v"] = raw_to_v(main["Volt"])
            if "Time" in main:
                d["time"] = human_time(float(main["Time"])).replace(" ", "")
            if "Stop_Volt" in main:
                d["stop_v"] = raw_to_v(main["Stop_Volt"])
            if "Stop_Curr" in main:
                d["stop_current_mA"] = float(main["Stop_Curr"])
            extra = [(k, v) for k, v in s["main"] if k not in
                     ("Rate", "Curr", "Volt", "Time", "Stop_Volt", "Stop_Curr")]
            if extra:
                d["raw_main"] = extra
            if s["cnds"]:
                d["jumps"] = []
                for c in s["cnds"]:
                    j = {"if": f"{CND_VARS.get(int(c['type']), 'var' + c['type'])} "
                               f"{CMP_TYPES.get(int(c['CmpType']), 'cmp' + c['CmpType'])} "
                               f"{fmt_num(raw_to_v(c['Value']), 4) if c['type'] == '1' else c['Value']}",
                         "goto": int(c["Jump_Line"])}
                    rest = {k: v for k, v in c.items()
                            if k not in ("type", "CmpType", "Jump_Line", "Value")
                            and CND_DEFAULT_ATTRS.get(k) != v}
                    if rest:
                        j["raw_attrs"] = rest
                    d["jumps"].append(j)
        steps.append(d)
    spec["steps"] = steps
    if keep_meta:
        spec["meta"] = {"config": prog["config"],
                        "head_order": list(h.keys()),
                        "user_info": prog["has_user_info"]}
    return spec


# ----------------------------------------------------------------------------
# gen：描述 → XML
# ----------------------------------------------------------------------------


def _sub(parent, tag, **attrs):
    e = ET.SubElement(parent, tag)
    for k, v in attrs.items():
        e.set(k, str(v))
    return e


def _protect_elem(parent, prot: dict):
    p = _sub(parent, "Protect")
    m = _sub(p, "Main")
    v = _sub(m, "Volt")
    if "v_upper" in prot:
        _sub(v, "Upper", Value=v_to_raw(prot["v_upper"]))
    if "v_lower" in prot:
        _sub(v, "Lower", Value=v_to_raw(prot["v_lower"]))


def _record_elem(parent, rec_ms: int):
    r = _sub(parent, "Record")
    m = _sub(r, "Main")
    _sub(m, "Time", Value=str(rec_ms))


def build_xml(spec: dict, style: str = "edit", warn=print) -> ET.Element:
    """style='edit'：BTS 客户端保存 / 导入的格式（全局保护放在 Whole_Prt）。
       style='expanded'：.ndax 里 Step.xml 的格式（每步自带 Record 和 Protect）。"""
    meta = spec.get("meta", {})
    steps_in = spec.get("steps") or []
    if not steps_in:
        raise SystemExit("描述里没有 steps")
    # 标签 → 步号
    labels = {}
    for i, s in enumerate(steps_in, 1):
        if isinstance(s, dict) and s.get("label"):
            labels[str(s["label"])] = i

    def ref(x, where):
        if isinstance(x, int):
            n = x
        elif str(x) in labels:
            n = labels[str(x)]
        elif str(x).isdigit():
            n = int(x)
        else:
            raise SystemExit(f"{where}：找不到工步 {x!r}")
        if not 1 <= n <= len(steps_in):
            raise SystemExit(f"{where}：工步号 {n} 超出范围 1–{len(steps_in)}")
        return n

    mass = spec.get("mass_mg")
    cap = spec.get("specific_capacity")
    c1 = float(cap) * float(mass) / 1000.0 if mass and cap else None
    decimals = int(spec.get("current_decimals", 3))
    rec_ms = int(round(parse_time_s(spec.get("record_interval", "30s")) * 1000))
    prot = spec.get("protect") or {}

    root = ET.Element("root")
    cfg_attrs = dict(meta.get("config") or {})
    cfg_attrs.setdefault("type", "Step File")
    cfg_attrs.setdefault("version", "17")
    cfg_attrs.setdefault("client_version", spec.get("client_version", DEFAULT_CLIENT))
    cfg_attrs.setdefault("date", _dt.datetime.now().strftime("%Y%m%d%H%M%S"))
    cfg_attrs.setdefault("Guid", str(uuid.uuid4()))
    cfg = _sub(root, "config", **cfg_attrs)

    head = _sub(cfg, "Head_Info")
    _sub(head, "Operate", Value="66")
    _sub(head, "Scale", Value="1")
    _sub(head, "Start_Step", Value=str(spec.get("start_step", 1)), Hide_Ctrl_Step="0")
    _sub(head, "Creator", Value=str(spec.get("creator", "")))
    _sub(head, "PN", Value=str(spec.get("barcode", "")))
    if spec.get("remark") not in (None, ""):
        _sub(head, "Remark", Value=str(spec["remark"]))
    if mass is not None:
        _sub(head, "RateType", Value=str(spec.get("rate_type", 104)))
        _sub(head, "SCQ", Value=str(int(round(float(mass) * 1000))))
        _sub(head, "SCQ_F", Value=f"{float(mass) * 1e-5:.6G}")
    if cap is not None:
        _sub(head, "SpecificCap", Value=fmt_num(float(cap), 6))
    order = meta.get("head_order")
    if order:   # 复现原文件的字段顺序
        kids = {e.tag: e for e in head}
        for e in list(head):
            head.remove(e)
        for t in order:
            if t in kids:
                head.append(kids.pop(t))
        for e in kids.values():
            head.append(e)

    if style == "edit":
        wp = _sub(cfg, "Whole_Prt")
        if prot:
            _protect_elem(wp, prot)
        _record_elem(wp, rec_ms)

    info = _sub(cfg, "Step_Info", Num=str(len(steps_in)))
    any_cnd = False
    for i, s in enumerate(steps_in, 1):
        if not isinstance(s, dict) or "type" not in s:
            raise SystemExit(f"第 {i} 步缺少 type")
        tname = str(s["type"]).lower()
        if tname not in TYPE_BY_NAME:
            raise SystemExit(f"第 {i} 步：不认识的类型 {s['type']!r}（可用：{', '.join(TYPE_BY_NAME)}）")
        code = TYPE_BY_NAME[tname]
        if code in TEMPLATE_TYPES:
            warn(f"提示：第 {i} 步 {tname} 的写法照新威官方模板，但还没有实测数据验证；导入 BTS 后核对一遍。")
        elif code not in VERIFIED_TYPES:
            warn(f"警告：第 {i} 步 {tname} 没有样例，字段名是推测的；导入 BTS 后务必逐项核对，"
                 f"最好先在 BTS 里手工建一个同类工步作样例。")
        st = _sub(info, f"Step{i}", Step_ID=str(i), Step_Type=str(code))
        if code == 6:
            continue
        if code == 5:
            lim = _sub(st, "Limit")
            o = _sub(lim, "Other")
            _sub(o, "Start_Step", Value=str(ref(s.get("from"), f"第 {i} 步 from")))
            cnt = int(s.get("count", 1))
            if cnt < 1:
                raise SystemExit(f"第 {i} 步：count 至少为 1（表示循环体总共执行的遍数）")
            _sub(o, "Cycle_Count", Value=str(cnt))
            continue
        if style == "expanded":
            _record_elem(st, rec_ms)
        lim = _sub(st, "Limit")
        main = _sub(lim, "Main")
        if code in (1, 2, 7, 20, 3, 19, 8, 9, 10):
            rate, cur = s.get("rate"), s.get("current_mA")
            if code in (1, 2, 7, 20):
                if rate is None and cur is None:
                    raise SystemExit(f"第 {i} 步 {tname}：要给 rate（C）或 current_mA")
                if cur is None:
                    if c1 is None:
                        raise SystemExit(f"第 {i} 步按倍率设定电流，需要 mass_mg 和 specific_capacity")
                    cur = round(float(rate) * c1, decimals)
                if float(cur) <= 0:
                    raise SystemExit(f"第 {i} 步：电流写正数（方向由工步类型决定）")
                _sub(main, "Curr", Value=fmt_num(float(cur), 7))
                if rate is not None:
                    _sub(main, "Rate", Value=fmt_num(float(rate), 6))
        if code in (3, 7, 19, 20):
            if s.get("cv_v") is None:
                raise SystemExit(f"第 {i} 步 {tname}：要给恒压电压 cv_v（V）")
            _sub(main, "Volt", Value=v_to_raw(s["cv_v"]))
        if s.get("time") is not None:
            _sub(main, "Time", Value=str(int(round(parse_time_s(s["time"]) * 1000))))
        elif code == 4:
            raise SystemExit(f"第 {i} 步 rest：要给 time")
        if s.get("stop_v") is not None:
            _sub(main, "Stop_Volt", Value=v_to_raw(s["stop_v"]))
        if s.get("stop_current_mA") is not None:
            _sub(main, "Stop_Curr", Value=fmt_num(float(s["stop_current_mA"]), 7))
        for k, v in s.get("raw_main", []) or []:
            _sub(main, k, Value=str(v))
        if code in (1, 2) and s.get("stop_v") is None and s.get("time") is None and not s.get("jumps"):
            warn(f"警告：第 {i} 步 {tname} 没有截止电压、时长或跳转条件，只能靠保护参数停下。")
        if len(main) == 0:
            lim.remove(main)
        jumps = s.get("jumps") or []
        if jumps:
            any_cnd = True
            o = _sub(lim, "Other", CndCount=str(len(jumps)))
            for k, j in enumerate(jumps, 1):
                m = re.fullmatch(r"\s*V\s*(>=|<=|≥|≤)\s*([-\d.]+)\s*(V)?\s*", str(j.get("if", "")))
                if not m:
                    raise SystemExit(f"第 {i} 步跳转条件 {j.get('if')!r} 看不懂；"
                                     f"目前只支持电压条件，写成 'V <= 0.01' 或 'V >= 2.0'")
                op = {"≥": ">=", "≤": "<="}.get(m.group(1), m.group(1))
                attrs = {"type": "1"}
                attrs.update(CND_DEFAULT_ATTRS)
                attrs.update(j.get("raw_attrs") or {})
                c = _sub(o, f"Cnd{k}", type="1", Function=attrs["Function"],
                         CmpType=str(CMP_BY_OP[op]),
                         Jump_Line=str(ref(j.get("goto"), f"第 {i} 步跳转")),
                         Value=v_to_raw(m.group(2)))
                for a in ("TimeGoto", "ThrowParam", "GlobleUserID", "GLobleType", "GlobalVar", "Aux"):
                    c.set(a, attrs[a])
        if style == "expanded" and prot:
            _protect_elem(st, prot)

    want_ui = meta.get("user_info", any_cnd)
    if style == "edit" and want_ui:
        ui = _sub(cfg, "User_Info", Count=str(len(USER_VARS)))
        for k, n in enumerate(USER_VARS, 1):
            _sub(ui, f"VAR{k}", User_Name=n, User_Remark=n)
    sm = _sub(cfg, "SMBUS")
    _sub(sm, "SMBUS_Info", Num="0", AdjacentInterval="0")
    check_program(spec, steps_in, ref, warn)
    return root


def check_program(spec, steps_in, ref, warn):
    """常见错误检查：没有结束步、循环指向自己后面、保护范围不含截止电压等。"""
    if str(steps_in[-1].get("type")).lower() != "end":
        warn("警告：最后一步不是 end。")
    prot = spec.get("protect") or {}
    for i, s in enumerate(steps_in, 1):
        t = str(s.get("type")).lower()
        if t == "cycle" and ref(s.get("from"), f"第 {i} 步 from") >= i:
            raise SystemExit(f"第 {i} 步：循环的起点必须在本步之前")
        sv = s.get("stop_v")
        if sv is not None and prot:
            lo, up = prot.get("v_lower"), prot.get("v_upper")
            if (lo is not None and float(sv) <= float(lo)) or (up is not None and float(sv) >= float(up)):
                warn(f"警告：第 {i} 步截止电压 {sv} V 不在保护范围 {lo}~{up} V 之内，会先触发保护。")
        if t == "cc_dchg" and sv is not None and float(sv) > 3.0:
            warn(f"提示：第 {i} 步放电截止 {sv} V——石墨半电池放电（嵌锂）一般截止到 0.005–0.01 V。")


# ----------------------------------------------------------------------------
# 极简 YAML（只支持描述文件用到的子集：映射、列表、行内 {…} […]、标量、# 注释）
# ----------------------------------------------------------------------------


def _scalar(s: str):
    s = s.strip()
    if s == "":
        return None
    if s[0] in "\"'" and s[-1] == s[0]:
        return s[1:-1]
    if s[0] in "{[":
        return _flow(s)
    low = s.lower()
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    if low in ("null", "~"):
        return None
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        return s


def _split_top(s: str, sep=","):
    out, depth, cur, q = [], 0, "", None
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
            continue
        if ch in "\"'":
            q = ch
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
        if ch == sep and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return out


def _flow(s: str):
    s = s.strip()
    if s.startswith("{"):
        d = {}
        for part in _split_top(s[1:-1]):
            k, _, v = part.partition(":")
            d[k.strip().strip("\"'")] = _scalar(v)
        return d
    if s.startswith("["):
        return [_scalar(p) for p in _split_top(s[1:-1])]
    return _scalar(s)


def _strip_comment(line: str) -> str:
    q = None
    for i, ch in enumerate(line):
        if q:
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i].rstrip()
    return line.rstrip()


def load_yaml(text: str):
    lines = []
    for raw in text.splitlines():
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise SystemExit("YAML 缩进请用空格，不要用 Tab")
        ln = _strip_comment(raw)
        if ln.strip():
            lines.append([len(ln) - len(ln.lstrip()), ln.strip()])

    def block(i, ind):
        if lines[i][1].startswith("- ") or lines[i][1] == "-":
            return seq(i, ind)
        return mapping(i, ind)

    def seq(i, ind):
        out = []
        while i < len(lines) and lines[i][0] == ind and (lines[i][1].startswith("- ") or lines[i][1] == "-"):
            rest = lines[i][1][1:].strip()
            if rest == "":
                i += 1
                v, i = block(i, lines[i][0])
                out.append(v)
            elif re.match(r"^[^{\[\"'][^:]*:(\s|$)", rest):
                lines[i] = [ind + 2, rest]       # "- key: v" → 缩进 +2 的映射
                v, i = mapping(i, ind + 2)
                out.append(v)
            else:
                out.append(_scalar(rest))
                i += 1
        return out, i

    def mapping(i, ind):
        out = {}
        while i < len(lines) and lines[i][0] == ind:
            k, sep, v = lines[i][1].partition(":")
            if not sep:
                raise SystemExit(f"YAML 这一行看不懂：{lines[i][1]!r}")
            k = k.strip().strip("\"'")
            v = v.strip()
            i += 1
            if v == "":
                if i < len(lines) and lines[i][0] > ind:
                    out[k], i = block(i, lines[i][0])
                elif i < len(lines) and lines[i][0] == ind and lines[i][1].startswith("- "):
                    out[k], i = seq(i, ind)
                else:
                    out[k] = None
            else:
                out[k] = _scalar(v)
        if i < len(lines) and lines[i][0] > ind:
            raise SystemExit(f"YAML 缩进不对：{lines[i][1]!r}")
        return out, i

    if not lines:
        return {}
    v, i = block(0, lines[0][0])
    if i != len(lines):
        raise SystemExit(f"YAML 没有读完，停在：{lines[i][1]!r}")
    return v


def load_spec(path: str) -> dict:
    text = Path(path).read_text(encoding="utf-8-sig")
    if path.lower().endswith(".json") or text.lstrip().startswith("{"):
        return json.loads(text)
    return load_yaml(text)


# ----------------------------------------------------------------------------
# diff：逐字段比较
# ----------------------------------------------------------------------------


def flatten(prog: dict, with_header: bool = True) -> dict:
    """把程序展平成 {字段路径: 值}。全局保护 / 记录展开到每一步，两种格式可直接比较。"""
    out = {}
    if with_header:
        for k, a in prog["head"].items():
            for ak, av in a.items():
                out[f"Head/{k}/{ak}"] = av
    wp = prog["whole"]
    for s in prog["steps"]:
        p = f"Step{s['id']}"
        out[f"{p}/Step_Type"] = str(s["type"])
        rec = s["record_ms"] or (wp["record_ms"] if wp and s["type"] not in (5, 6) else None)
        if rec:
            out[f"{p}/Record/Time"] = rec
        prot = s["protect"] or (wp["protect"] if wp and s["type"] not in (5, 6) else {})
        for k, v in prot.items():
            out[f"{p}/Protect/{k}"] = v
        for k, v in s["main"]:
            out[f"{p}/Limit/Main/{k}"] = v
        for k, v in s["other"]:
            out[f"{p}/Limit/Other/{k}"] = v
        for n, c in enumerate(s["cnds"], 1):
            for k, v in c.items():
                out[f"{p}/Limit/Other/Cnd{n}/{k}"] = v
    return out


def diff_programs(a: dict, b: dict, with_header=True) -> list:
    fa, fb = flatten(a, with_header), flatten(b, with_header)
    rows = []
    for k in list(fa) + [k for k in fb if k not in fa]:
        va, vb = fa.get(k), fb.get(k)
        if va != vb:
            same_num = False
            try:
                same_num = va is not None and vb is not None and float(va) == float(vb)
            except ValueError:
                pass
            if not same_num:
                rows.append((k, va, vb))
    return rows


# ----------------------------------------------------------------------------
# 命令行
# ----------------------------------------------------------------------------


def cmd_extract(args):
    src = Path(args.ndax)
    out = Path(args.out) if args.out else Path(src.stem + "_steps")
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(src) as z:     # 只读打开
        names = z.namelist()
        for m in ("Step.xml", "EditStep.xml", "TestInfo.xml"):
            if m in names:
                (out / m).write_bytes(z.read(m))
                print(f"{m} → {out / m}")
        if "TestInfo.xml" in names:
            ti = parse_xml(z.read("TestInfo.xml")).find("config/TestInfo")
            if ti is not None:
                print(f"工步文件名 {ti.get('StepName')}；开始 {ti.get('StartTime')}；"
                      f"结束 {ti.get('EndTime', '（未结束）')}；电流量程 {ti.get('CurrRange')} mA")


def cmd_show(args):
    member = args.member
    data = read_bytes(args.file, member)
    prog = load_program(parse_xml(data))
    if args.spec:
        print(json.dumps(program_to_spec(prog, keep_meta=args.keep_meta), ensure_ascii=False, indent=2))
    else:
        title = Path(args.file).name + (f" / {member}" if args.file.lower().endswith(".ndax") else "")
        print(render_table(prog, title))


def cmd_gen(args):
    spec = load_spec(args.spec)
    warns = []
    root = build_xml(spec, style=args.style, warn=warns.append)
    for w in warns:
        print(w, file=sys.stderr)
    data = serialize(root)
    if args.out:
        Path(args.out).write_bytes(data)
        print(f"已写出 {args.out}（{len(data)} 字节，GB2312）", file=sys.stderr)
    else:
        sys.stdout.write(data.decode("gb2312"))


def cmd_diff(args):
    a = load_program(parse_xml(read_bytes(args.a, args.member)))
    b = load_program(parse_xml(read_bytes(args.b, args.member)))
    rows = diff_programs(a, b, with_header=not args.no_header)
    if not rows:
        print(f"逐字段一致（{len(flatten(a, not args.no_header))} 个字段）")
        return
    print(f"{len(rows)} 处不同：")
    for k, va, vb in rows:
        print(f"  {k}: {va} | {vb}")
    sys.exit(1)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="新威 BTS 工步文件：提取、读、生成、比较")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("extract", help="从 .ndax 复制出 Step.xml 等（原文件只读）")
    p.add_argument("ndax")
    p.add_argument("-o", "--out", help="输出目录（默认 <文件名>_steps）")
    p.set_defaults(func=cmd_extract)
    p = sub.add_parser("show", help="工步文件 → 步骤表")
    p.add_argument("file", help="BTS 工步 .xml，或 .ndax")
    p.add_argument("--member", default="Step.xml", help="给 .ndax 时读哪个文件（Step.xml 或 EditStep.xml）")
    p.add_argument("--spec", action="store_true", help="输出 JSON 描述（gen 的输入格式）")
    p.add_argument("--keep-meta", action="store_true", help="--spec 时保留原文件的 Guid、日期等，用于逐字节复现")
    p.set_defaults(func=cmd_show)
    p = sub.add_parser("gen", help="YAML/JSON 描述 → BTS 工步 XML")
    p.add_argument("spec")
    p.add_argument("-o", "--out", help="输出 .xml（默认打印到屏幕）")
    p.add_argument("--style", choices=["edit", "expanded"], default="edit",
                   help="edit=BTS 客户端保存/导入的格式（默认）；expanded=.ndax 里 Step.xml 的格式")
    p.set_defaults(func=cmd_gen)
    p = sub.add_parser("diff", help="逐字段比较两个工步文件")
    p.add_argument("a")
    p.add_argument("b")
    p.add_argument("--member", default="Step.xml")
    p.add_argument("--no-header", action="store_true", help="不比较 Head_Info（质量、条码等）")
    p.set_defaults(func=cmd_diff)
    args = ap.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
