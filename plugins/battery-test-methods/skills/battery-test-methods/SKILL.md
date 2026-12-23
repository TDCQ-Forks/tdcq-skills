---
name: battery-test-methods
description: 读懂和编写电池 / 电化学测试仪器的测试程序：新威 Neware BTS 工步文件（.xml、.ndax 里的 Step.xml）、蓝电 LAND（.spi 方案、.cex 里嵌的方案；写方案生成 LANDProc 可导入的 .json）、辰华 CHI 宏脚本（.mcr）、东华 DH 方法文件（.xml）。用户要看懂某个测试程序 / 工步 / 宏 / 方法文件，或要写恒流充放电、化成 + 循环、倍率、GITT、恒流恒压、多扫速 CV、原位 EIS 等程序时使用。
---

# 电池 / 电化学测试程序：读懂和编写

四种仪器，四种文件。脚本都只用 Python 标准库（3.9+），在 `scripts/` 下；用户的原文件一律只读。

| 仪器 | 程序文件 | 读 | 写 | 详细格式 |
|---|---|---|---|---|
| 新威 BTS（充放电） | 客户端保存的 `*.xml`；`.ndax` 里的 `Step.xml` / `EditStep.xml` | `neware_steps.py show` | `neware_steps.py gen` | [references/neware-bts.md](references/neware-bts.md) |
| 蓝电 LAND（充放电） | 方案 `.spi`（二进制，已解析）；数据 `.cex` 里嵌一份完整方案 | `land_spi.py show`（.spi / .cex / 导出的 .json）；`land_cex_steps.py`（实际执行了哪些步） | `land_spi.py gen` → JSON → 用户在 LANDProc 里 Json 导入、另存 .spi（倍率、恒流都已验证） | [references/land.md](references/land.md) |
| 辰华 CHI 工作站 | 宏 `.mcr` | `chi_macro.py show` | `chi_macro.py gen` | [references/chi-macro.md](references/chi-macro.md) |
| 东华 DH 工作站 | 方法 `.xml` | `donghua_method.py show` | `donghua_method.py gen` | [references/donghua.md](references/donghua.md) |

```bash
S=<本 skill 目录>/scripts      # 本 SKILL.md 所在文件夹里的 scripts；PowerShell 写 $S = '…\scripts'
python $S/neware_steps.py extract 样品.ndax -o 输出目录     # 从 .ndax 复制出 Step.xml、EditStep.xml、TestInfo.xml
python $S/neware_steps.py show 样品.ndax                    # 或 show 某个工步.xml
python $S/neware_steps.py show 工步.xml --spec > 描述.json   # 现有程序 → 可编辑的描述，改完再 gen
python $S/neware_steps.py gen 描述.yaml -o 新程序.xml
python $S/neware_steps.py diff 甲.xml 乙.xml                # 逐字段比较（两种格式可以互比）
python $S/land_spi.py show 方案.spi|数据.cex|导出.json   # 蓝电方案工步表（.cex 里嵌着当时的完整方案）
python $S/land_spi.py extract 数据.cex -o 方案.spi        # 从 .cex 取回方案
python $S/land_spi.py gen 描述.yaml -o 方案.json         # 生成 LANDProc 可导入的 JSON
python $S/land_cex_steps.py 数据.cex [--all]           # 实际执行了哪些工步、多少遍
python $S/chi_macro.py show 宏.mcr ;  python $S/chi_macro.py gen 描述.yaml -o 宏.mcr
python $S/donghua_method.py show 方法.xml [--all] ;  python $S/donghua_method.py gen 描述.yaml -o 方法.xml
```

Windows 上 `python` 换成用户的 Python 路径（例如 `C:\Python\Python311\python.exe`）。脚本输出 UTF-8；在 PowerShell 里把输出接到管道（`| Select-Object`）时中文会乱码，先设 `[Console]::OutputEncoding = [Text.Encoding]::UTF8`，或用 `-o` 写文件 / `> 文件` 重定向。

## 读懂一个程序

1. 看扩展名和开头判断仪器：`.ndax`（zip）/ 含 `<config type="Step File"` 的 xml → 新威；`.cex` → 蓝电；`tech=`、`folder:` 的文本 → 辰华；根节点 `ExperimentParam` → 东华。
2. 跑对应的 `show`，把表格和“流程”讲给用户：每一步做什么、电流和倍率、截止条件、循环几遍、跳转去哪。
3. 结合活性物质质量和标称比容量核对电流（新威 `show` 会自动提示对不上的步），指出可疑之处：截止电压不在保护范围内、循环起点不对、缺结束步、恒流没有截止条件等。

## 编写一个程序

1. 问清（缺一不可，不要自己编数）：仪器；电池类型和电压窗口（石墨半电池常用 0.01–2.0 V）；**活性物质质量（mg）和标称比容量（mAh/g）**（新威按倍率算电流要用）；各段倍率或电流、圈数；静置时间；记录间隔；保护电压；条码 / 文件名；CHI 的保存路径。
2. 从 `examples/` 里挑最接近的描述文件复制一份改，然后 `gen`。
3. 生成后马上用 `show` 读回来，把步骤表给用户确认；新威可以再 `diff` 和用户以前的程序比较。
4. 把文件交给用户时说明：**生成的文件还要在仪器电脑上导入核对**（见下面的上机清单）。

描述文件是 YAML（脚本自带一个只支持简单写法的解析器：映射、列表、`{…}` 行内写法、`#` 注释）或 JSON。

### 新威描述的写法

```yaml
creator: user
barcode: G-01                 # BTS 里的条码 PN
mass_mg: 1.20                 # 活性物质质量
specific_capacity: 372        # 标称比容量 mAh/g；1C 电流 = 372 × 1.20 / 1000 mA
record_interval: 30s
protect: {v_upper: 3.5, v_lower: -0.5}
steps:
  - {type: rest, time: 3min}
  - {type: rest, time: 2s, label: loop}          # label 可代替步号，被 cycle / jumps 引用
  - {type: cc_dchg, rate: 0.1, stop_v: 0.01}     # 或 current_mA: 0.045；可加 time: 30min
  - {type: rest, time: 2s}
  - {type: cc_chg, rate: 0.1, stop_v: 2.0}
  - {type: cycle, from: loop, count: 3}          # 第 2–5 步总共 3 遍
  - {type: end}
```

工步类型：`rest`、`cc_chg`、`cc_dchg`、`cycle`、`end`（已用实测数据验证）；`cccv_chg`、`cv_chg`、`cccv_dchg`、`cv_dchg`、`pause` 的字段写法照新威官方模板（BTS 安装目录 `StepManager\Template\`），还没有实测数据，脚本会提示；其余类型字段名是推测的，脚本会警告。跳转条件 `jumps: [{if: "V < 0.01", goto: 步号或 label}]`，目前只支持电压，比较符可写 `<`、`<=`、`>`、`>=`（对应 BTS 的 <、≤、>、≥）。时间写 `30s`、`3min`、`2h`、`1h30min` 或秒数。

### 常见程序（`examples/` 里都有，可直接 gen）

| 程序 | 新威 | 蓝电 | 辰华 | 东华 |
|---|---|---|---|---|
| 化成 0.1C × 3 + 0.5C 长循环 | `neware_formation_cycle.yaml` | `land_formation_cycle.yaml` | | |
| 倍率 0.1 / 0.2 / 0.5 / 1 / 2C 各 5 圈再回 0.1C | `neware_rate.yaml` | | | |
| GITT（0.1C × 30 min 脉冲 + 2 h 弛豫，到截止电压跳出） | `neware_gitt.yaml` | | | |
| 恒流恒压充电 | `neware_cccv_experimental.yaml` | | | |
| 多扫速 CV | | | `chi_cv_multirate.yaml` | `donghua_cv.yaml` |
| 原位 EIS（恒流到各电位点后测 EIS） | | | `chi_insitu_eis.yaml` | `donghua_insitu_eis.yaml` |

用户自己的 ECSuite 程序里也有“方法生成器”界面，能为辰华、东华生成原位 EIS 和多扫速 CV；本 skill 的 `chi_macro.py`、`donghua_method.py` 与它逐字节一致，适合写界面之外的组合。

## 注意事项

- **方向和符号**：半电池里“放电”= 工作电极嵌锂（石墨降到 0.01 V），“充电”= 脱锂。新威文件里电流写正数，方向看工步类型；东华恒电流的电流 mA 带符号（放电为负）；CHI 用 `pn=p/n` 区分，`ic`、`ia` 写正数（单位 A）。
- **截止条件**：每个恒流步都要有截止电压或最长时间；新威充电步的截止是“≥”，放电步是“≤”。截止电压必须在保护范围之内，否则先触发保护、通道报警停机。
- **保护参数**：新威全局电压保护写在 `protect`（石墨半电池常用 −0.5 ~ 3.5 V；GITT 样例用 −0.01 ~ 5 V）。
- **循环遍数**：新威 `count` 是总遍数（含第一遍），不是“再重复几次”；写很大的数（1000、50000）表示一直跑到手动停止或跳转条件触发。
- **跳转优先**：新威的跳转条件优先于本步的截止电压（GITT 实测）。GITT 脉冲步要同时写截止电压和跳转，跳到弛豫之后的步骤。
- **电流取整**：新威按 3 位小数写电流（mA），实际施加的就是这个值；电流很小时（< 0.01 mA）取整误差大，可在描述里加 `current_decimals: 4` 或直接写 `current_mA`。
- **编码**：新威 GB2312（备注里的中文要是常用字）；CHI 只能 ASCII（路径、文件名不能有中文）；东华 UTF-8。
- **单位差异**：CHI 的 CV `cl` 是段数（圈数 × 2），东华 CV 是圈数；CHI EIS `amp` 是幅值，东华是有效值 RMS。
- **蓝电**：不直接写 `.spi` 二进制，生成 JSON 让用户在 LANDProc（`D:\Program Files\LAND\LANDProc.exe`）里 Json 导入、另存 .spi。循环次数是总遍数；跳转是“条件成立就跳”。只支持静置、倍率充放电、恒流充放电和循环，每步一个结束条件。LANDProc 导出的 JSON 会把很小的恒流电流写成 0，读方案以 .spi 为准。

## 上机清单（生成的文件第一次用之前）

新威：工步编辑器是 BTS 安装目录里的 `BuildTest.exe`（例如 `D:\Program Files\NEWARE\BTSClient80\BuildTest.exe`），不连仪器也能打开；也可以从 BTS 客户端的工步编辑按钮进入。单独打开时第一次会先弹“设置”窗口，量程要手填（按用户的仪器填，例如电压 5 V、电流 10 mA、多量程 1 / 5 / 10 mA；辅助通道电压、温度没接也要填个数，如 5 V、100 °C），确定后才进入工步表。打开生成的 xml；逐步核对类型、电流 / 倍率、截止电压、时间、循环起点和遍数、跳转目标；在“工步信息”里核对活性物质质量和标称比容量；先在空闲通道用一个截短的程序（静置 10 s → 小电流放电 1 min → 结束）试跑，确认能启动、数据正常再上正式程序。
辰华：CHI 软件 Control → Macro Command，把宏内容粘贴进编辑框，点 **Test**，应提示“Macro test succeeded”（不连仪器也能做；没连仪器时用 Read 读文件可能报“unknown error occurred while accessing …”，那是软件的问题，不是宏的问题）。也可以在 `folder:` 之后加一行 `macrotest` 再运行。
东华：东华软件导入方法 xml → 逐个节点核对参数（尤其恒电流的电流符号和比较符）→ 先在假电池或空闲通道上跑一遍截短版。

## 验证情况

- 新威：8 个真实 `.ndax`（0.2C / 1C 循环、倍率、GITT）的 `Step.xml`、`EditStep.xml` 解析后重新生成，逐字节一致；手写描述重新生成倍率程序和 GITT 程序，和原文件逐字段一致（只有日期和 Guid 不同）；单位、循环遍数、跳转规则和实测数据逐工步对过。生成的 5 个程序（含 GITT 跳转、恒流恒压充电）在 BTS 8.0 工步编辑器里打开，各项数值和 `show` 一致；本 skill 直接生成的文件还没有单独上机的记录；ECSuite 的电池方法生成器移植自本 skill（示例逐字节一致），用户 2026-12-21 反馈 ECSuite 在新威上已上机实测，能正常用。
- 蓝电：`land_spi.py` 读 3 个方案的 `.spi` 和 LANDProc 导出的 JSON 逐字段一致（只有 JSON 丢掉的小电流不同）；8 个真实 `.cex` 里嵌的方案和实际执行的每一步类型、倍率一致，循环次数和实测遍数一致。`land_cex_steps.py` 和用蓝电 DLL 验证过的读取器逐工步一致。生成的倍率方案和恒流方案 JSON 在 LANDProc 7.4 里导入成功，流程图逐项正确，另存的 .spi 读回一致。
- 辰华：多扫速 CV 宏在 CHI 660E 软件里 Test 通过（2026-12-12，未连仪器）。
- 东华：生成的多扫速 CV、原位 EIS 方法在 DHMultiElec 里导入，参数全部一致（2026-12-12，未连仪器）。用户 2026-12-21 反馈 ECSuite 在东华上已上机实测，能正常用。
- 辰华、蓝电：没有上机反馈。
- 辰华、东华：生成结果和 ECSuite 方法生成器逐字节一致（三种电池类型的原位 EIS、多扫速 CV），ECSuite 的结果已对照用户真实方法文件验收。
