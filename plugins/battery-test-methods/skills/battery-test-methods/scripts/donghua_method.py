#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
东华（DH7000 系列）电化学工作站方法文件（.xml）工具，只用标准库（Python 3.9+）。

子命令
  show  方法 XML → 层级步骤表（循环试验、控制电位EIS、恒电流、循环伏安法等），原文件只读
  gen   YAML / JSON 描述 → 方法 XML（UTF-8 无 BOM，CRLF，和东华软件导出的格式一致）

文件结构
  <ExperimentParam>
    <InstrumentType InstrumentType="400" />
    <ExperimentInfo>                      一个实验节点；“循环试验”节点里可以嵌套子节点
      <BaseView ExperimentType=.. ExperimentName="循环试验" ...>
        <UIParamList><UIParam ParamId=".." ParamName=".." ParamValue=".." ParamValueList="a|b" /></UIParamList>
      </BaseView>
      <AdvancedOpotionView>…硬件参数（量程、滤波器等），一般照抄模板…</AdvancedOpotionView>
      <ExperimentInfo>…子节点…</ExperimentInfo>
    </ExperimentInfo>
  </ExperimentParam>
参数按 ParamId 认，不按 ParamName（同名参数很多，例如几个“最初电位(V)”）。
生成时以 assets/donghua/ 里的模板节点为底（来自 ECSuite，对照用户真实方法文件验证），只改参数值。

已知的坑
  - “恒电流”节点 ParamId=25 在文件里叫“阶跃电位(V)”，实际是电流，单位 mA，负值放电、正值充电（软件界面显示“阶跃电流(mA)”）。
  - EIS 的振幅 ParamId=36 是有效值（V RMS）。
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from neware_steps import load_yaml, fmt_num as _fmt  # noqa: E402

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "donghua"

LOOP, EIS, CP, CV = "循环试验", "控制电位EIS", "恒电流", "循环伏安法(Multiple CV)"

# ParamId → 含义（只列生成 / 解读用到的）
P_LOOP = {"45": "count"}
P_EIS = {"34": "fh", "35": "fl", "36": "amp_rms", "38": "points", "43": "qt", "25": "ei", "11": "ei_vs"}
P_CP = {"25": "current_mA", "66": "interval", "10": "max_time", "77": "to_v", "76": "cmp", "165": "priority"}
P_CV = {"48": "start", "49": "vertex1", "50": "vertex2", "51": "end", "57": "qt", "44": "v",
        "56": "cycles", "175": "sample_mV", "52": "start_vs", "53": "v1_vs", "54": "v2_vs",
        "55": "end_vs", "61": "use_start", "62": "use_end"}


def fmt(x) -> str:
    if isinstance(x, str):
        return x
    xf = float(x)
    if xf == 0:
        return "0"
    return _fmt(xf, 10)


def _params(node) -> list:
    return node.findall("./BaseView/UIParamList/UIParam")


def _get(node, pid):
    for u in _params(node):
        if u.get("ParamId") == pid:
            return u.get("ParamValue")
    return None


def _set(node, pid, value):
    for u in _params(node):
        if u.get("ParamId") == str(pid):
            u.set("ParamValue", str(value))
            return
    raise SystemExit(f"模板节点 {node.find('BaseView').get('ExperimentName')} 里没有 ParamId={pid}")


def _name(node):
    bv = node.find("BaseView")
    return bv.get("ExperimentName") if bv is not None else "?"


# ---------------------------------------------------------------- show

def describe(node) -> str:
    n = _name(node)
    g = lambda pid: _get(node, pid)
    if n == LOOP:
        return f"循环 {g('45')} 次"
    if n == EIS:
        start = "开路电位" if g("11") == "vs OC" and float(g("25") or 0) == 0 else \
            f"{g('25')} V {g('11')}"
        return (f"恒电位 EIS @ {start}，{g('34')} → {g('35')} Hz，振幅 {fmt(float(g('36')) * 1000)} mV RMS，"
                f"每十倍频 {g('38')} 点，测量延迟 {g('43')} s")
    if n == CP:
        i = float(g("25"))
        stop = f"电位 {g('76')} {g('77')} V 停" if g("76") not in (None, "None") else "无电位截止"
        return (f"恒流 {'放电' if i < 0 else '充电'} {fmt(abs(i))} mA（ParamId 25，单位 mA），{stop}，"
                f"最长 {g('10')} s，每 {g('66')} s 记一点，优先级 {g('165')}")
    if n == CV:
        if g("61") == "不使用":
            start = f"从顶点1 开始"
        else:
            start = "起始 = 开路" if g("52") == "vs OC" else f"起始 {g('48')} V"
        end = f"，终止 {g('51')} V" if g("62") != "不使用" else ""
        return (f"{start}，{g('49')} ↔ {g('50')} V{end}，{fmt(float(g('44')) * 1000)} mV/s，"
                f"{g('56')} 圈，采样 {g('175')} mV，静置 {g('57')} s")
    vals = [f"{u.get('ParamName').strip()}({u.get('ParamId')})={u.get('ParamValue')}"
            for u in _params(node) if u.get("ParamValue")]
    return "；".join(vals)


def cmd_show(a):
    root = ET.fromstring(Path(a.file).read_bytes())
    if root.tag != "ExperimentParam":
        raise SystemExit("不是东华方法文件（根节点应为 ExperimentParam）")
    it = root.find("InstrumentType")
    print(f"## {Path(a.file).name}")
    print()
    print(f"InstrumentType {it.get('InstrumentType') if it is not None else '?'}")
    print()
    counter = {"n": 0}

    def walk(node, depth):
        counter["n"] += 1
        print(f"{'  ' * depth}- [{counter['n']}] **{_name(node)}**：{describe(node)}")
        for c in node.findall("ExperimentInfo"):
            walk(c, depth + 1)

    for c in root.findall("ExperimentInfo"):
        walk(c, 0)
    if a.all:
        print()
        for c in root.iter("ExperimentInfo"):
            print(f"### {_name(c)}")
            for u in _params(c):
                print(f"  {u.get('ParamId'):>4} {u.get('ParamName').strip()} = {u.get('ParamValue')!r}"
                      + (f"  可选 {u.get('ParamValueList')}" if u.get("ParamValueList") else ""))


# ---------------------------------------------------------------- gen

def _template(kind):
    fn = "cv_template.xml" if kind == "cv" else "insitu_template.xml"
    return ET.fromstring((ASSETS / fn).read_bytes())


def _tpl_node(tpl, name):
    loop = tpl.find("ExperimentInfo")
    if name == LOOP:
        node = copy.deepcopy(loop)
        for c in node.findall("ExperimentInfo"):
            node.remove(c)
        return node
    for c in loop.findall("ExperimentInfo"):
        if _name(c) == name:
            return copy.deepcopy(c)
    raise SystemExit(f"模板里没有 {name} 节点")


def build(spec: dict) -> bytes:
    items = spec.get("steps") or []
    kinds = set()

    def scan(lst):
        for it in lst:
            if "loop" in it:
                scan(it.get("steps") or [])
            else:
                kinds.add(it.get("exp"))
    scan(items)
    tpl = _template("cv" if kinds == {"cv"} else "insitu")
    cv_tpl = _template("cv") if "cv" in kinds else None

    def make(it, path):
        if "loop" in it:
            node = _tpl_node(tpl, LOOP)
            _set(node, 45, int(it["loop"]))
            for k, sub in enumerate(it.get("steps") or [], 1):
                node.append(make(sub, f"{path}.{k}"))
            return node
        exp = it.get("exp")
        if exp == "eis":
            node = _tpl_node(tpl, EIS)
            _set(node, 34, fmt(it.get("fh", 100000)))
            _set(node, 35, fmt(it.get("fl", 0.1)))
            amp = it.get("amp_rms", it.get("amp_mV_rms", 5) / 1000 if "amp_mV_rms" in it else 0.005)
            _set(node, 36, fmt(amp))
            _set(node, 38, str(int(it.get("points", 10))))
            _set(node, 43, fmt(it.get("qt", 0)))
            start = it.get("start", "ocp")
            if start == "ocp":
                _set(node, 25, "0")
                _set(node, 11, "vs OC")
            else:
                _set(node, 25, fmt(start))
                _set(node, 11, "vs Ref")
        elif exp == "cp":
            node = _tpl_node(tpl, CP)
            cur = it.get("current_mA")
            if cur is None:
                raise SystemExit(f"步骤 {path} cp：要写 current_mA")
            d = it.get("direction")
            if d == "discharge":
                cur = -abs(float(cur))
            elif d == "charge":
                cur = abs(float(cur))
            elif d is not None:
                raise SystemExit(f"步骤 {path} cp：direction 只能是 charge 或 discharge")
            cur = float(cur)
            if cur == 0:
                raise SystemExit(f"步骤 {path} cp：电流不能为 0")
            _set(node, 25, fmt(cur))
            _set(node, 66, fmt(it.get("interval", 10)))
            _set(node, 10, fmt(it.get("max_time", 720000)))
            if it.get("to_v") is None:
                raise SystemExit(f"步骤 {path} cp：要写截止电位 to_v（V）")
            _set(node, 77, fmt(it["to_v"]))
            _set(node, 76, "≤" if cur < 0 else "≥")
            _set(node, 165, {"voltage": "电压", "time": "时间"}[it.get("priority", "voltage")])
        elif exp == "cv":
            node = _tpl_node(cv_tpl, CV)
            v1, v2 = it.get("vertex1"), it.get("vertex2")
            if v1 is None or v2 is None:
                raise SystemExit(f"步骤 {path} cv：要写 vertex1、vertex2（V）")
            start = it.get("start")
            if start == "ocp":
                _set(node, 48, "0")
                _set(node, 52, "vs OC")
                _set(node, 61, "最初电位(V)")
            else:
                _set(node, 48, fmt(v1 if start is None else start))
                _set(node, 52, "vs Ref")
                use = it.get("use_start", start is not None)
                _set(node, 61, "最初电位(V)" if use else "不使用")
            _set(node, 49, fmt(v1))
            _set(node, 50, fmt(v2))
            end = it.get("end")
            _set(node, 51, fmt(v2 if end is None else end))
            for pid in (53, 54, 55):
                _set(node, pid, "vs Ref")
            _set(node, 62, "最终电位(V)" if it.get("use_end", end is not None) else "不使用")
            _set(node, 57, fmt(it.get("qt", 0)))
            v = it.get("v", it.get("rate_mV_s", 0) / 1000 if "rate_mV_s" in it else None)
            if not v:
                raise SystemExit(f"步骤 {path} cv：要写扫速 rate_mV_s 或 v（V/s）")
            _set(node, 44, fmt(v))
            _set(node, 56, str(int(it.get("cycles", 1))))
            _set(node, 175, fmt(it.get("sample_mV", 1)))
        else:
            raise SystemExit(f"步骤 {path}：exp 只支持 eis / cp / cv，或写 loop 嵌套")
        for pid, val in (it.get("params") or {}).items():     # 直接按 ParamId 改其他参数
            _set(node, pid, val)
        return node

    outer = _tpl_node(tpl, LOOP)
    _set(outer, 45, int(spec.get("repeat", 1)))
    for k, it in enumerate(items, 1):
        outer.append(make(it, str(k)))
    root = ET.Element("ExperimentParam")
    root.append(copy.deepcopy(tpl.find("InstrumentType")))
    root.append(outer)
    for bv in root.iter("BaseView"):
        if "OpenCircuitValue" in bv.attrib:
            bv.attrib["OpenCircuitValue"] = "0"
    ET.indent(root, space="  ")
    body = ET.tostring(root, encoding="unicode", short_empty_elements=True)
    text = '<?xml version="1.0"?>\n' + body
    return text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")


def cmd_gen(a):
    text = Path(a.spec).read_text(encoding="utf-8-sig")
    spec = json.loads(text) if a.spec.lower().endswith(".json") else load_yaml(text)
    data = build(spec)
    if a.out:
        Path(a.out).write_bytes(data)
        print(f"已写出 {a.out}", file=sys.stderr)
    else:
        sys.stdout.write(data.decode("utf-8").replace("\r\n", "\n"))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="东华方法 XML：读、生成")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show")
    p.add_argument("file")
    p.add_argument("--all", action="store_true", help="另外列出每个节点的全部参数")
    p.set_defaults(func=cmd_show)
    p = sub.add_parser("gen")
    p.add_argument("spec")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_gen)
    a = ap.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
