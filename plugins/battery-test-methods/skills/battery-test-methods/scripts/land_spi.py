#!/usr/bin/env python3
"""蓝电（LAND）工步方案：读 .spi、从 .cex 里取出方案、读 LANDProc 导出的 .json，生成可导入 LANDProc 的 .json。

用法：
  python land_spi.py show 方案.spi|数据.cex|导出.json [--raw]
  python land_spi.py extract 数据.cex -o 方案.spi        # .cex 里存着完整方案，取出来存成 .spi
  python land_spi.py gen 描述.yaml|.json -o 方案.json    # 生成 JSON，在 LANDProc 里“Json 导入”后另存为 .spi

.spi 格式（对照 LANDProc 的 Json 导出和用户的 10 个方案得出，见 references/land.md）：
  文件头 16 字节（15 11 09 88 …），之后从 0x10 起的内容和 .cex 里嵌的方案逐字节相同。
  0x50 起是目录：每项 8 字节（u16 偏移，相对 0x50；u8 记录类型；0xff；4 字节 0），类型 0xfd 结束。
  记录类型：1 开始 / 结束标记，2 普通工步（56 字节），0x0b 跳转，0x0c 循环，5 字符串（方案名等），
            0x15 / 0x0a 全局设置（保护），0x13 未知。
只用标准库。
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from land_cex_steps import MODE_NAMES  # noqa: E402
from neware_steps import fmt_num, load_yaml  # noqa: E402

SPI_HEAD = bytes.fromhex("15110988ff000000 00000000 ea110988".replace(" ", ""))
BODY_MAGIC = b"\x22\x11\x09\x88"

COND_TYPES = {1: "单步时间", 2: "电压", 6: "充放循环"}          # TypeId
COMP = {0: "≤", 1: "≥", 6: "→"}                                 # CompSymbol（6 = 时间到）
MODES = dict(MODE_NAMES)
MODES.update({144: "跳转", 146: "循环"})


# ----------------------------------------------------------------------------
# 读二进制
# ----------------------------------------------------------------------------

def spi_bytes(path: Path) -> bytes:
    """返回完整的 .spi 字节（.cex 里嵌的方案补上 16 字节文件头）。"""
    data = path.read_bytes()
    if data[:4] == SPI_HEAD[:4]:
        return data
    i = data.find(BODY_MAGIC)
    if i < 0:
        raise SystemExit(f"{path.name}：不是蓝电 .spi，也没在里面找到嵌入的方案")
    n = struct.unpack_from("<H", data, i + 6)[0]
    return SPI_HEAD + data[i:i + n]


def _conds(d: bytes, start: int, n: int) -> list[dict]:
    out = []
    for k in range(n):
        o = start + 8 * k
        if o + 8 > len(d):
            break
        _, tid, cmp_, _ = d[o:o + 4]
        out.append({"type": tid, "cmp": cmp_, "value": struct.unpack_from("<f", d, o + 4)[0]})
    return out


def parse_spi(b: bytes) -> dict:
    ents, i = [], 0x50
    while True:
        off, typ = struct.unpack_from("<HB", b, i)
        if typ == 0xFD:
            break
        ents.append((0x50 + off, typ))
        i += 8
    ents.append((len(b), None))
    prog = {"version": struct.unpack_from("<H", b, 0x14)[0], "name": "", "strings": [],
            "steps": [], "protect": None, "unknown": []}
    for k, (a, typ) in enumerate(ents[:-1]):
        d = b[a:ents[k + 1][0]]
        if typ == 1:
            if d[2:4] == b"\xfe\xff":
                prog["steps"].append({"kind": "end"})
        elif typ == 2:
            mode, p1, p2 = struct.unpack_from("<Iff", d, 0)
            flags, log_ms = struct.unpack_from("<II", d, 0x10)
            n = struct.unpack_from("<I", d, 0x20)[0]
            prog["steps"].append({"kind": "step", "mode": mode, "p1": p1, "p2": p2, "flags": flags,
                                  "log_s": log_ms / 1000.0, "conds": _conds(d, 0x28, n), "raw": d})
        elif typ == 0x0B:
            target = struct.unpack_from("<H", d, 0)[0]
            n = struct.unpack_from("<I", d, 8)[0]
            prog["steps"].append({"kind": "jump", "mode": 144, "target": target,
                                  "conds": _conds(d, 0x10, n), "raw": d})
        elif typ == 0x0C:
            count, frm = struct.unpack_from("<HH", d, 0)
            prog["steps"].append({"kind": "cycle", "mode": 146, "count": count, "from": frm, "raw": d})
        elif typ == 5:
            idx = struct.unpack_from("<H", d, 0)[0]
            s = d[4:].split(b"\x00")[0].decode("gb18030", "replace")
            prog["strings"].append((idx, s))
            if idx == 0:
                prog["name"] = s
        elif typ == 0x15 and len(d) >= 0x38:
            fl, lo, up, ic, idc = struct.unpack_from("<I4xffff", d, 0x20)
            prog["protect"] = {"flags": fl, "v_lower": lo, "v_upper": up, "i_chg_A": ic, "i_dchg_A": idc}
        elif typ == 0x0A and len(d) >= 0x18:        # 旧版（格式号 50）的全局设置
            fl = struct.unpack_from("<I", d, 8)[0]
            lo, up = struct.unpack_from("<ff", d, 0x10)
            prog["protect"] = {"flags": fl, "v_lower": lo, "v_upper": up, "i_chg_A": 0.0, "i_dchg_A": 0.0}
        elif typ != 0x13:
            prog["unknown"].append((typ, d.hex(" ")))
    for no, s in enumerate(prog["steps"], 1):
        s["no"] = no
    return prog


# ----------------------------------------------------------------------------
# 读 LANDProc 导出的 JSON
# ----------------------------------------------------------------------------

def load_json_export(path: Path) -> dict:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "gb18030"):           # 新方案导出 UTF-8，旧方案可能是 GBK
        try:
            d = json.loads(raw.decode(enc))
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SystemExit(f"{path.name}：编码认不出")
    steps = []
    for s in d.get("RealStep", []):
        conds = [{"type": c["TypeId"], "cmp": c["CompSymbol"], "value": c["Value"],
                  "type_desc": c.get("TypeDesc"), "cmp_desc": c.get("CompSymbolDesc")}
                 for g in s.get("EndCond", []) for c in g]
        if s["StepMode"] == 144:
            steps.append({"no": s["StepNo"], "kind": "jump", "mode": 144,
                          "target": s.get("MainParam1Ex"), "conds": conds})
        else:
            steps.append({"no": s["StepNo"], "kind": "step", "mode": s["StepMode"], "p1": s["MainParam1"],
                          "log_s": s.get("LogCond", {}).get("DltTime"), "conds": conds})
    for s in d.get("OtherStep", []):
        if s["StepMode"] == 146:
            steps.append({"no": s["StepNo"], "kind": "cycle", "mode": 146,
                          "count": s["nParam1"], "from": s["nParam2"]})
        else:
            steps.append({"no": s["StepNo"], "kind": "other", "mode": s["StepMode"], "raw": s})
    steps.sort(key=lambda x: x["no"])
    steps.append({"no": len(steps) + 1, "kind": "end"})
    prot = None
    for g in d.get("GlobalConfig", []):
        if g.get("GlobalConfigType") == 2:
            prot = dict(prot or {}, v_lower=g["fParam1"], v_upper=g["fParam2"],
                        flags=(1 if g["bParam1"] else 0) | (2 if g["bParam2"] else 0))
        if g.get("GlobalConfigType") == 3:
            prot = dict(prot or {}, i_chg_A=g["fParam1"], i_dchg_A=g["fParam2"])
    return {"name": d.get("GeneralAttribute", {}).get("SpiName", ""), "steps": steps,
            "protect": prot, "json": d}


# ----------------------------------------------------------------------------
# 显示
# ----------------------------------------------------------------------------

def fmt_time(s: float) -> str:
    s = float(s)
    h, rem = divmod(round(s), 3600)
    m, sec = divmod(rem, 60)
    if s >= 3600 and m == 0 and sec == 0:
        return f"{h} h"
    if s >= 60 and sec == 0 and h == 0:
        return f"{m} min"
    if s >= 60:
        return f"{h}:{m:02d}:{sec:02d}"
    return f"{fmt_num(s, 4)} s"


def fmt_current(a: float) -> str:
    ma = a * 1000
    if 0 < abs(ma) < 1:
        return f"{fmt_num(ma * 1000, 4)} µA"
    return f"{fmt_num(ma, 4)} mA"


def describe_cond(c: dict) -> str:
    t, v = c["type"], c["value"]
    name = COND_TYPES.get(t, f"条件{t}")
    op = COMP.get(c["cmp"], f"比较{c['cmp']}")
    if t == 1:
        return f"单步时间 {fmt_time(v)}" if op == "→" else f"单步时间 {op} {fmt_time(v)}"
    if t == 2:
        return f"电压 {op} {fmt_num(v, 5)} V"
    if t == 6:
        return f"充放循环 {op} {fmt_num(v, 6)}"
    return f"{name} {op} {fmt_num(v, 6)}"


def render(prog: dict, title: str, raw: bool = False) -> str:
    out = [f"## {title}", ""]
    meta = [f"方案名 {prog['name'] or '（无）'}"]
    if prog.get("version"):
        meta.append(f"格式号 {prog['version']}")
    out.append("；".join(meta))
    p = prog.get("protect")
    if p:
        parts = []
        if p.get("flags", 0) & 1:
            parts.append(f"欠压 {fmt_num(p['v_lower'], 5)} V")
        if p.get("flags", 0) & 2:
            parts.append(f"过压 {fmt_num(p['v_upper'], 5)} V")
        if p.get("i_chg_A"):
            parts.append(f"充电过流 {fmt_current(p['i_chg_A'])}")
        if p.get("i_dchg_A"):
            parts.append(f"放电过流 {fmt_current(p['i_dchg_A'])}")
        out.append("保护：" + ("、".join(parts) if parts else "未启用"))
    out += ["", "| 步 | 类型 | 设定 | 结束条件 | 记录间隔 |", "|---|---|---|---|---|"]
    notes = []
    for s in prog["steps"]:
        k = s["kind"]
        if k == "end":
            out.append(f"| {s['no']} | 结束 |  |  |  |")
            continue
        name = MODES.get(s["mode"], f"未知({s['mode']})")
        conds = "；".join(describe_cond(c) for c in s.get("conds", []))
        if k == "cycle":
            out.append(f"| {s['no']} | 循环 | 回到第 {s['from']} 步，共 {s['count']} 遍 |  |  |")
            notes.append(f"第 {s['from']}–{s['no'] - 1} 步共执行 {s['count']} 遍")
            continue
        if k == "jump":
            out.append(f"| {s['no']} | 跳转 | 满足条件时回到第 {s['target']} 步 | {conds} |  |")
            notes.append(f"第 {s['no']} 步：{conds} 时跳到第 {s['target']} 步，否则往下走")
            continue
        if k == "other":
            out.append(f"| {s['no']} | {name} | （未解析） |  |  |")
            continue
        m, p1 = s["mode"], s.get("p1", 0.0)
        if m in (117, 118):
            setv = f"{fmt_num(p1, 4)} C"
        elif m in (2, 3):
            setv = fmt_current(p1) if p1 else "（电流为 0，见注意）"
        elif m == 112:
            setv = ""
        else:
            setv = f"主参数 {fmt_num(p1, 6)}"
        log = fmt_time(s["log_s"]) if s.get("log_s") else ""
        out.append(f"| {s['no']} | {name} | {setv} | {conds} | {log} |")
        if raw and "raw" in s:
            out.append(f"|  | 原始 | `{s['raw'].hex(' ')}` |  |  |")
    if notes:
        out += ["", "流程："] + [f"- {n}" for n in notes]
    if prog.get("unknown"):
        out += ["", "没解析的记录："] + [f"- 类型 {t:#x}：{h[:120]}" for t, h in prog["unknown"]]
    return "\n".join(out)


# ----------------------------------------------------------------------------
# 生成 LANDProc 可导入的 JSON
# ----------------------------------------------------------------------------

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "land" / "landproc_template.json"
GEN_MODES = {"rest": 112, "rate_dchg": 117, "rate_chg": 118, "cc_dchg": 2, "cc_chg": 3}
SEC = {"s": 1, "min": 60, "h": 3600}


def parse_time(v) -> float:
    if isinstance(v, (int, float)):
        return float(v)
    import re
    total, s = 0.0, str(v).replace(" ", "")
    for num, unit in re.findall(r"([\d.]+)(h|min|s)", s):
        total += float(num) * SEC[unit]
    if not total and s:
        raise SystemExit(f"时间 {v!r} 看不懂，写成 30s、5min、12h、1h30min 或秒数")
    return total


def gen_json(spec: dict) -> dict:
    tpl = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    real_tpl = {m: s for s in tpl["RealStep"] for m in [s["StepMode"]]}
    cyc_tpl = tpl["OtherStep"][0]
    labels, steps = {}, spec.get("steps") or []
    for i, s in enumerate(steps, 1):
        if s.get("label"):
            labels[str(s["label"])] = i

    def ref(x, what):
        if isinstance(x, int) or (isinstance(x, str) and x.isdigit()):
            n = int(x)
        elif str(x) in labels:
            n = labels[str(x)]
        else:
            raise SystemExit(f"{what}：找不到工步 {x!r}")
        if not 1 <= n <= len(steps):
            raise SystemExit(f"{what}：工步号 {n} 超出范围 1–{len(steps)}")
        return n

    log_s = parse_time(spec.get("record_interval", 60))
    real, other = [], []
    for i, s in enumerate(steps, 1):
        t = str(s.get("type", "")).lower()
        if t == "cycle":
            c = json.loads(json.dumps(cyc_tpl))
            c["StepNo"] = i
            c["nParam1"] = int(s["count"])
            frm = ref(s.get("from"), f"第 {i} 步 from")
            if frm >= i:
                raise SystemExit(f"第 {i} 步循环要回到前面的工步")
            c["nParam2"] = frm
            other.append(c)
            continue
        if t not in GEN_MODES:
            raise SystemExit(f"第 {i} 步：不认识的类型 {s.get('type')!r}（可用：{', '.join(GEN_MODES)}、cycle）")
        mode = GEN_MODES[t]
        base = real_tpl[112] if mode in (112, 2, 3) else real_tpl[117]
        st = json.loads(json.dumps(base))
        st.update(StepNo=i, StepMode=mode, ModeDesc=MODES[mode])
        if mode in (117, 118):
            st["MainParam1"] = float(s["rate"])
        elif mode in (2, 3):
            st["MainParam1"] = float(s["current_mA"]) / 1000.0
            st["MainParam1Desc"], st["MainParam2Desc"] = "主参数", "限制参数"
            if float(s["current_mA"]) > 5:        # 用户的蓝电通道量程是 5 mA
                print(f"提示：第 {i} 步电流 {s['current_mA']} mA，注意不要超过通道量程。", file=sys.stderr)
        cond = []
        if s.get("time") is not None:
            cond.append({"TypeId": 1, "TypeDesc": "单步时间", "CompSymbol": 6, "CompSymbolDesc": "→",
                         "Value": parse_time(s["time"]), "SubLmtType": 0, "ExpressionVar": ""})
        if s.get("stop_v") is not None:
            ge = mode in (118, 3)
            cond.append({"TypeId": 2, "TypeDesc": "电压*", "CompSymbol": 1 if ge else 0,
                         "CompSymbolDesc": "≥" if ge else "≤", "Value": float(s["stop_v"]),
                         "SubLmtType": 0, "ExpressionVar": ""})
        if len(cond) != 1:
            raise SystemExit(f"第 {i} 步要有且只有一个结束条件（time 或 stop_v）；"
                             f"多个条件在 JSON 里怎么组合（“且”还是“或”）还没有样例，暂不支持")
        st["EndCond"] = [cond]
        st["LogCond"] = dict(st["LogCond"], UsingDltTime=True, DltTime=parse_time(s.get("record_interval", log_s)))
        real.append(st)
    tpl["RealStep"], tpl["OtherStep"] = real, other
    tpl["GeneralAttribute"]["SpiName"] = str(spec.get("name", "未命名"))
    prot = spec.get("protect") or {}
    for g in tpl["GlobalConfig"]:
        if g["GlobalConfigType"] == 2:
            g["bParam1"] = "v_lower" in prot
            g["bParam2"] = "v_upper" in prot
            g["fParam1"] = float(prot.get("v_lower", 0.0))
            g["fParam2"] = float(prot.get("v_upper", 0.0))
        if g["GlobalConfigType"] == 3:
            g["bParam1"] = "i_chg_mA" in prot
            g["bParam2"] = "i_dchg_mA" in prot
            g["fParam1"] = float(prot.get("i_chg_mA", 0.0)) / 1000.0
            g["fParam2"] = float(prot.get("i_dchg_mA", 0.0)) / 1000.0
    return tpl


# ----------------------------------------------------------------------------

def load_any(path: Path) -> dict:
    if path.suffix.lower() == ".json":
        return load_json_export(path)
    return parse_spi(spi_bytes(path))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show", help="把 .spi / .cex / 导出的 .json 列成工步表")
    p.add_argument("files", nargs="+")
    p.add_argument("--raw", action="store_true", help="附上每个工步的原始字节")
    p = sub.add_parser("extract", help="从 .cex 取出方案存成 .spi")
    p.add_argument("file")
    p.add_argument("-o", "--out", required=True)
    p = sub.add_parser("gen", help="由 YAML / JSON 描述生成可导入 LANDProc 的 JSON")
    p.add_argument("spec")
    p.add_argument("-o", "--out", required=True)
    a = ap.parse_args()
    if a.cmd == "show":
        for f in a.files:
            print(render(load_any(Path(f)), Path(f).name, a.raw))
            print()
    elif a.cmd == "extract":
        b = spi_bytes(Path(a.file))
        Path(a.out).write_bytes(b)
        print(f"已写出 {a.out}（{len(b)} 字节）")
    elif a.cmd == "gen":
        sp = Path(a.spec)
        spec = json.loads(sp.read_text(encoding="utf-8")) if sp.suffix.lower() == ".json" else load_yaml(sp.read_text(encoding="utf-8"))
        d = gen_json(spec)
        Path(a.out).write_bytes(json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        print(f"已写出 {a.out}。在 LANDProc 里用 Json 导入，核对后另存为 .spi。")


if __name__ == "__main__":
    main()
