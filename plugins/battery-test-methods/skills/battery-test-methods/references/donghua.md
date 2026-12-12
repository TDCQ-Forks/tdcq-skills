# 东华（DH7000 系列）方法文件 `.xml`

依据：用户从东华软件导出的两个方法文件（石墨多扫速 CV、石墨原位 EIS），以及 ECSuite 的东华生成器（对照这两个文件验收）。`scripts/donghua_method.py gen` 和 ECSuite 生成器逐字节一致；模板在 `assets/donghua/`（从 ECSuite 复制）。

## 格式

- `<?xml version="1.0"?>`，UTF-8 无 BOM，CRLF，两空格缩进。
- 根 `ExperimentParam` → `InstrumentType InstrumentType="400"` → 一个顶层 `ExperimentInfo`（一般是“循环试验”）。
- 每个 `ExperimentInfo` 是一个实验节点：
  - `BaseView`：`ExperimentType`（数字）、`ExperimentName`（中文名）、`OpenCircuitValue`（生成时写 0）……
  - `BaseView/UIParamList/UIParam`：`ParamId`、`ParamName`、`ParamValue`、`ParamValueList`（下拉选项，`|` 或 `,` 分隔）、`IsNeedExport`。
  - `AdvancedOpotionView`：电流 / 电压量程、滤波器等硬件参数，生成时照抄模板。
  - “循环试验”节点里可以嵌套子 `ExperimentInfo`，按顺序执行，整体重复“循环次数”遍。
- **按 `ParamId` 认参数**，不要按 `ParamName`：同一个节点里有好几个“最初电位(V)”“电位(V)”。

## 节点和参数

循环试验（ExperimentType 53）

| ParamId | 名称 | 说明 |
|---|---|---|
| 45 | 循环次数 | 子节点整体执行的遍数 |

控制电位EIS（ExperimentType 33）

| ParamId | 名称 | 说明 |
|---|---|---|
| 34 / 35 | 开始频率(Hz) / 结束频率(Hz) | 如 100000 → 0.1 |
| 36 | 振幅(V RMS) | **有效值**，0.005 = 5 mV RMS |
| 38 | 点数 | 每十倍频点数 |
| 43 | 测量延迟(s) | |
| 25 | 最初电位(V) | 直流电位 |
| 11 | 对于 | `vs OC`（相对开路）/ `vs Ref`；开路下测 EIS 写 25=0、11=vs OC |

恒电流（ExperimentType 38）

| ParamId | 名称 | 说明 |
|---|---|---|
| 25 | 阶跃电位(V) | **名字是错的：实际是电流，单位 mA，放电为负、充电为正**（用户文件里是 ±0.1） |
| 66 | 每点时间(s) | 记录间隔 |
| 10 | 持续时间(s) | 最长时间；ECSuite 默认 720000 |
| 77 | 电位(V) | 截止电位 |
| 76 | 电位(V)（比较符） | `None` / `≥` / `≤`：充电用 ≥，放电用 ≤ |
| 165 | 优先级 | `电压` / `时间`；到截止电位就停用“电压” |

循环伏安法(Multiple CV)（ExperimentType 158）

| ParamId | 名称 | 说明 |
|---|---|---|
| 48 / 52 / 61 | 最初电位(V) / 其参比 / 是否使用 | 开路起扫：48=0、52=vs OC、61=最初电位(V)；从顶点 1 起扫：61=不使用 |
| 49 / 50 | 顶点电位1 / 顶点电位2 | 负极半电池从 2.0 扫到 0.01：顶点1=2，顶点2=0.01 |
| 51 / 55 / 62 | 最终电位(V) / 参比 / 是否使用 | 62=不使用时 51 不生效 |
| 53 / 54 | 顶点电位参比 | vs Ref |
| 44 | 扫描速率(V/s) | 0.1 mV/s = 0.0001 |
| 56 | 循环次数 | 圈数（不是段数，和 CHI 不同） |
| 175 | 电位间隔(mV) | 采样间隔 |
| 57 | 静置时间(s) | |

## 读其他节点

`show --all` 列出每个节点的全部参数（ParamId、名称、值、可选值）。遇到上表以外的实验类型，先用它看清参数，再决定改哪些 ParamId；`gen` 的每一步都可以加 `params: {ParamId: 值}` 直接改模板里已有的参数。新类型的节点需要用户先在东华软件里建一个、导出 xml 作为模板。

## 容易错的地方

- 恒电流的电流单位和符号（mA，放电为负），以及比较符要和方向一致。
- EIS 振幅是 RMS；CHI 的 `amp` 是幅值。
- CV 的循环次数是圈数；CHI 的 `cl` 是段数（= 2 × 圈数）。
