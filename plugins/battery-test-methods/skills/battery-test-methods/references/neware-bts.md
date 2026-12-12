# 新威（Neware）BTS 工步文件格式

依据：BTS Client 8.0（2023.11、2024.02 版）写出的 8 个真实 `.ndax` 里的 `Step.xml` / `EditStep.xml`（0.2C、1C 循环，倍率，GITT），并用 NewareNDA 读出的实测数据逐工步核对了单位、循环遍数和跳转规则。没有出现在这些文件里的字段和类型，下面都标为“未验证”。

## 文件在哪

| 文件 | 说明 |
|---|---|
| BTS 客户端保存的 `*.xml`（如 `C-Cycle.xml`） | 工步编辑器保存 / 导入的格式（“编辑格式”）；全局保护和记录条件写在 `Whole_Prt` |
| `.ndax`（zip）里的 `EditStep.xml` | 启动测试时用的那份编辑格式，和客户端保存的同构 |
| `.ndax` 里的 `Step.xml` | 下发到设备的“展开格式”：没有 `Whole_Prt`，每个工步自带 `Record` 和 `Protect` |
| `.ndax` 里的 `TestInfo.xml` | `StepName`（工步文件名）、开始 / 结束时间、电流量程 `CurrRange`（mA）、通道号 |

两种格式逐字段等价（8 个样例都对过）。给用户生成文件时用编辑格式（`gen` 默认）。

## 编码和排版

- 声明 `<?xml version="1.0" encoding="GB2312"?>`，正文 GB2312（中文备注只能用 GB2312 里有的字）。
- CRLF 换行，两空格缩进，空元素写成 `<X Value="1" />`（斜杠前有空格），文件末尾没有换行。
- Python 的 ElementTree 不接受 GB2312 声明：先按 gb18030 解码、去掉声明再解析（脚本已处理）。
- 例外：BTS 8.0 安装目录 `StepManager\Template\` 里的官方模板大多声明 GB2312、实际是 UTF-8。脚本先按 UTF-8 严格解码，失败再按 GB2312。

## 结构

```xml
<root>
  <config type="Step File" version="17" client_version="BTS Client 8.0.0.530(2024.02.23)(R3)" date="20250710171526" Guid="…">
    <Head_Info>
      <Operate Value="66" />  <Scale Value="1" />  <Start_Step Value="1" Hide_Ctrl_Step="0" />
      <Creator Value="…" />   <PN Value="条码" />   <Remark Value="备注（可选）" />
      <RateType Value="104" />
      <SCQ Value="1280" />  <SCQ_F Value="1.28E-05" />  <SpecificCap Value="372" />
    </Head_Info>
    <Whole_Prt>                                   ← 仅编辑格式
      <Protect><Main><Volt><Upper Value="50000" /><Lower Value="-100" /></Volt></Main></Protect>
      <Record><Main><Time Value="30000" /></Main></Record>
    </Whole_Prt>
    <Step_Info Num="14">
      <Step1 Step_ID="1" Step_Type="4"> <Limit><Main><Time Value="43200000" /></Main></Limit> </Step1>
      …
    </Step_Info>
    <User_Info Count="170"> <VAR1 User_Name="Voltage" User_Remark="Voltage" /> … </User_Info>  ← 有跳转条件时（BTS 8.0.0.530 写出）
    <SMBUS><SMBUS_Info Num="0" AdjacentInterval="0" /></SMBUS>
  </config>
</root>
```

## 单位（全部从样例和实测数据反推）

| 字段 | 单位 | 证据 |
|---|---|---|
| `Time`（Limit、Record） | ms | 静置 `180000` 实测 180 s；`1800000` 的脉冲实测 1800 s；`43200000` = 12 h；记录 `30000` 实测每 30 s 一点 |
| `Stop_Volt`、`Protect/Volt/*`、跳转条件里的电压 | 0.1 mV | `100` 的放电步实测停在 0.0100 V；`20000` 的充电步停在 2.000 V |
| `Curr` | mA，正数 | 放电步实测电流为负，文件里仍是正数；方向由 `Step_Type` 决定 |
| `Rate` | C | 和 `Curr` 一起写 |
| `SCQ` | 活性物质质量，µg，取整 | 1.1936 mg → `1194` |
| `SCQ_F` | 质量(mg) × 1e-5，格式 `%.6G` | 1.1936 mg → `1.1936E-05`；`.ndax` 的 `NdaxConfig.xml` 里 `BatteryMass` 同值 |
| `SpecificCap` | 标称比容量 mAh/g | 石墨 372 |
| `RateType` | 用户文件都是 `104`（按质量 × 比容量换算倍率）。官方模板：`103`（多数，倍率直接写 `Rate`，可无质量）、`105`（HPPC，带 `MultCap` = 标称容量 mA·s，6 Ah ↔ 21600000） | 103 / 105 的界面含义未上机确认 |

**实际施加的电流是 `Curr`，不是 Rate × 质量 × 比容量。** 0.2c 样例：0.2 × 372 × 1.1936 mg = 0.0888 mA，文件写 `0.089`，实测 0.089 mA。BTS 客户端按 3 位小数取整写 `Curr`（去掉尾零，如 `0.56`）；`gen` 同样处理。有一个样例里出现过未取整的 `0.4559232`，说明手工改过质量后客户端可能保留原值，读文件时以 `Curr` 为准，`show` 会提示电流和倍率对不上的步。

## 工步类型 `Step_Type`

| 代码 | gen 里的名字 | 含义 | 状态 |
|---|---|---|---|
| 1 | `cc_chg` | 恒流充电 | 已验证 |
| 2 | `cc_dchg` | 恒流放电 | 已验证 |
| 4 | `rest` | 静置 | 已验证 |
| 5 | `cycle` | 循环 | 已验证 |
| 6 | `end` | 结束 | 已验证 |
| 3 / 7 / 19 / 20 | `cv_chg` / `cccv_chg` / `cv_dchg` / `cccv_dchg` | 恒压充、恒流恒压充、恒压放、恒流恒压放 | 见于官方模板（下注），没有实测数据：恒流恒压 `Main` 里是 `Curr`（mA）、`Volt`（恒压值，0.1 mV）、可选 `Time`、`Stop_Curr`（截止电流，mA），与 `gen` 的写法一致 |
| 13 | `pause` | 暂停 | 见于官方模板，`Limit` 为空 |
| 8 / 9 / 10 / 13 / 16 | 恒功率放 / 充、恒阻放、暂停、脉冲 | 同上 | 未验证 |

官方模板：BTS 8.0 安装目录 `StepManager\Template\` 下 15 个 xml（GITT、PITT、CITT、HPPC、DCIR 等），可用 `show` 直接看，写新类型工步前先参考同类模板。模板里还有表达式条件（`ExpressionName`/`Expression`）和变量跳转（如 `CycleIndex`、`StepIndex`），`gen` 暂不生成。

用到模板里也没有的工步类型时，先请用户在工步编辑器里手工建一个，保存 xml 发过来，用 `show` 看清字段名再生成。

## 每个工步的内容

- 恒流步：`Limit/Main` 里依次 `Curr`、`Rate`、`Time`（最长时间，可选）、`Stop_Volt`（截止电压，可选）。充电步的 `Stop_Volt` 是“≥ 时停”，放电步是“≤ 时停”。
- 静置步：`Limit/Main/Time`。
- 循环步：`Limit/Other/Start_Step`（回到第几步）、`Cycle_Count`。**`Cycle_Count` 是循环体总共执行的遍数**（含第一遍）：GITT 样例 `Cycle_Count=1` 时第 2–5 步只做了一遍；倍率样例每段 `10`，实测每段正好 10 圈（9 次回跳）。`50000`、`1000` 这类大数等于“一直做到手动停止或跳转条件触发”。
- 结束步：空元素，写成成对标签 `<StepN …>` / `</StepN>`。
- 跳转条件：`Limit/Other CndCount="n"` 下的 `Cnd1…`：

  ```xml
  <Cnd1 type="1" Function="0" CmpType="5" Jump_Line="10" Value="100" TimeGoto="0" ThrowParam=" 0"
        GlobleUserID="2147483647" GLobleType="1" GlobalVar="2147483647" Aux="0" />
  ```

  `type="1"` = 电压（User_Info 的 VAR1 是 Voltage，推测 type 是变量序号）；`Value` 单位 0.1 mV；`CmpType`：`5` = “<”、`3` = “>”（BTS 8.0 工步编辑器里显示的就是 < / >，没有“等于”；方向由 GITT 数据确认），`4` 见于官方模板的 CycleIndex / StepIndex 条件，含义未确认；`Jump_Line` 是目标工步号。其余属性照抄。**跳转优先于本步的 `Stop_Volt`**：GITT 实测放电脉冲到 0.01 V 时直接跳到第 10 步，没有执行紧随其后的静置和循环步。
- 静置步也能带跳转条件（GITT 充电段的弛豫步：电压 > 2.0 V 跳到结束）。

## 头部其他字段

`Operate=66`、`Scale=1`、`Start_Step=1 Hide_Ctrl_Step=0` 在所有样例里都一样，照抄。`config` 的 `date` 是保存时间（`YYYYMMDDhhmmss`），`Guid` 每个文件不同，`gen` 用当前时间和新的 uuid4。`client_version` 默认写 `BTS Client 8.0.0.530(2024.02.23)(R3)`。

## 数据里看到的循环号

NewareNDA 读出的 `Cycle` 在“先放电”的半电池里从第一次充电开始加一，和工步文件的 `Cycle_Count` 不是一回事；按程序核对时用数据的 `Step_Index`（就是 `Step_ID`）。

## 工步编辑器导入测试

2026-12-12，在 BTS 8.0.1.489 的工步编辑器（`BuildTest.exe`，不连仪器）里打开 `gen` 生成的 5 个文件：化成 + 循环、6 段倍率、GITT（带跳转）、恒流恒压充电、短程试跑。全部能打开，工步类型、时间、电流、截止电压、截止电流、循环起点和次数、跳转条件、活性物质质量、记录间隔、电压保护都和 `show` 的读数一致。恒流恒压充电（类型 7，`Curr` / `Volt` / `Stop_Curr`）因此在编辑器层面确认，但还没有实测数据。

### 工步编辑器另存后的变化

同一个生成文件在独立工步编辑器（8.0.1.484）里不做修改直接另存，和原文件逐字段比较：
- 编码改成 UTF-8（声明 `encoding="utf-8"`），`version` 从 17 变成 18，`client_version` 写成“工步编辑器 …”；
- `RateType` 从 104 变成 103，删掉 `SpecificCap` 和每个恒流步的 `Rate`；`Curr`（实际电流）、`SCQ` / `SCQ_F`（质量）不变，界面仍显示活性物质 1.2 mg；
- 末尾多出空的 `<User_Info Count="100" />`。

也就是说，施加的电流不变，但“倍率”信息丢了，以后在编辑器里改质量不会自动重算电流。新威官方模板的备注写着“可选择倍率模式，系统设置-调出倍率参数”，推测开了倍率模式后另存会保留 `Rate`，未验证。读这类文件时 `show` 只显示电流，不显示倍率。

## 还没验证的

- 能否真正启动、施加的电流是否正确，要在仪器上试跑。
- 恒压、恒功率、脉冲等工步；电流、容量类跳转条件；每步单独的记录条件或保护；`RateType` 其他取值。
