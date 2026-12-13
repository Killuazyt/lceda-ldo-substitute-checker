# U1 · LDO 替代料核验

ap7333-power.eprj3 · Schematic1 / PCB1 · U1 · AP7333-33SAG-7 · SOT-23-3\_L2.9-W1.3-P1.90-LS2.4-BR

> 结果仅覆盖所列工况与引脚。电气项按正确接线计算。封装尺寸、贴装方向、瞬态响应及实板散热仍需复核，不能直接据此投产。

## 候选比较

| 料号 | 结果 | 依据 |
| --- | --- | --- |
| AP7313-33SAG-7 | 初筛通过 | 引脚一致，所列 12 项初筛通过。持续负载余量 50 mA。 |
| AP7333-33SRG-7 | 存在冲突 | 焊盘 1、3 功能冲突，不能按原方向替换。 |
| AP7333-30SAG-7 | 存在冲突 | 目标 3.3 V，候选 3 V。 |
| AP7333-33 | 待确认 | 候选器件 AP7333-33 缺少对应完整料号和封装的手册记录。 |

## 设计工况

演示假设，5 V 输入允许 ±5%，3.3 V 电源轨允许 ±5%。负载、环境温度、有效电容和 ESR 均非实测。

| 工况 | 值 |
| --- | --- |
| 最低输入电压 (V) | 4.75 |
| 最高输入电压 (V) | 5.25 |
| 目标输出电压 (V) | 3.3 |
| 允许输出误差 (%) | 5 |
| 持续负载 (mA) | 100 |
| 环境温度 (°C) | 25 |
| 有效输入电容 (µF) | 1 |
| 有效输出电容 (µF) | 1 |
| 输出电容 ESR (mΩ) | 50 |
| 输出电容介质 | X7R |

## AP7313-33SAG-7 · 初筛通过

引脚一致，所列 12 项初筛通过。持续负载余量 50 mA。

SOT23 · [AP7333 p.2](https://www.diodes.com/datasheet/download/AP7333.pdf#page=2) · [AP7333 p.3](https://www.diodes.com/datasheet/download/AP7333.pdf#page=3) · [AP7313 p.2](https://www.diodes.com/datasheet/download/AP7313.pdf#page=2) · [AP7313 p.3](https://www.diodes.com/datasheet/download/AP7313.pdf#page=3)

| 焊盘 | 网络 | 原件 | 候选 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | 5V | IN | IN | 一致 |
| 2 | 3V3 | OUT | OUT | 一致 |
| 3 | GND | GND | GND | 一致 |

| 项目 | 结果 | 说明 | 来源 |
| --- | --- | --- | --- |
| 输入电压 | 初筛通过 | 工况 4.75 至 5.25 V，推荐 2 至 6 V。绝对上限 7 V 不能作为工作上限。 | [p.4](https://www.diodes.com/datasheet/download/AP7313.pdf#page=4) |
| 标称输出 | 初筛通过 | 目标 3.3 V，候选 3.3 V。 | [p.2](https://www.diodes.com/datasheet/download/AP7313.pdf#page=2) |
| 持续负载 | 初筛通过 | 要求 100 mA，推荐上限 150 mA，余量 50 mA。 | [p.4](https://www.diodes.com/datasheet/download/AP7313.pdf#page=4) |
| 环境温度 | 初筛通过 | 工况 25 °C，推荐 -40 至 85 °C。 | [p.4](https://www.diodes.com/datasheet/download/AP7313.pdf#page=4) |
| 压差 | 初筛通过 | 最低输入与标称输出之差 1450 mV。以 25 °C、150 mA 下最大 300 mV 初筛，余量 1150 mV。典型值 150 mV 仅供参考。 | [p.5](https://www.diodes.com/datasheet/download/AP7313.pdf#page=5) |
| 输出误差估计 | 初筛通过 | 目标 ±5%。30 mA 下精度 ±2%，调整率参考输入下限 4.3 V。叠加负载及线性调整率后估计 ±2.79%，全工况精度需实测。 | [p.5](https://www.diodes.com/datasheet/download/AP7313.pdf#page=5) |
| 功耗估计 | 初筛通过 | 按 5.25 V、输出下沿 3.135 V、满载静态电流上限 85 µA 估算 211.95 mW。600 mW 为 25 °C 下的绝对额定值。 | [p.4](https://www.diodes.com/datasheet/download/AP7313.pdf#page=4) · [p.5](https://www.diodes.com/datasheet/download/AP7313.pdf#page=5) |
| 结温估计 | 初筛通过 | 典型热阻 207 °C/W，估计结温 68.9 °C，工作结温上限 125 °C。参考板为单面 2 oz 铜的 FR-4 板，实际散热需复核。 | [p.4](https://www.diodes.com/datasheet/download/AP7313.pdf#page=4) · [p.5](https://www.diodes.com/datasheet/download/AP7313.pdf#page=5) |
| 输入电容 | 初筛通过 | 有效值 1 µF，参考值 1 µF，需就近布置。 | [p.3](https://www.diodes.com/datasheet/download/AP7313.pdf#page=3) · [p.10](https://www.diodes.com/datasheet/download/AP7313.pdf#page=10) |
| 输出电容 | 初筛通过 | 有效值 1 µF，推荐 1 至 4.7 µF。 | [p.10](https://www.diodes.com/datasheet/download/AP7313.pdf#page=10) |
| 输出电容 ESR | 初筛通过 | 工况 50 mΩ，推荐 10 至 200 mΩ。 | [p.10](https://www.diodes.com/datasheet/download/AP7313.pdf#page=10) |
| 电容介质 | 初筛通过 | 工况 X7R，推荐 X7R 或 X5R。 | [p.10](https://www.diodes.com/datasheet/download/AP7313.pdf#page=10) |

## AP7333-33SRG-7 · 存在冲突

焊盘 1、3 功能冲突，不能按原方向替换。

SOT23R · [AP7333 p.2](https://www.diodes.com/datasheet/download/AP7333.pdf#page=2) · [AP7333 p.3](https://www.diodes.com/datasheet/download/AP7333.pdf#page=3)

| 焊盘 | 网络 | 原件 | 候选 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | 5V | IN | GND | 冲突 |
| 2 | 3V3 | OUT | OUT | 一致 |
| 3 | GND | GND | IN | 冲突 |

| 项目 | 结果 | 说明 | 来源 |
| --- | --- | --- | --- |
| 输入电压 | 初筛通过 | 工况 4.75 至 5.25 V，推荐 2 至 6 V。绝对上限 7 V 不能作为工作上限。 | [p.4](https://www.diodes.com/datasheet/download/AP7333.pdf#page=4) |
| 标称输出 | 初筛通过 | 目标 3.3 V，候选 3.3 V。 | [p.2](https://www.diodes.com/datasheet/download/AP7333.pdf#page=2) |
| 持续负载 | 初筛通过 | 要求 100 mA，推荐上限 300 mA，余量 200 mA。 | [p.4](https://www.diodes.com/datasheet/download/AP7333.pdf#page=4) |
| 环境温度 | 初筛通过 | 工况 25 °C，推荐 -40 至 85 °C。 | [p.4](https://www.diodes.com/datasheet/download/AP7333.pdf#page=4) |
| 压差 | 初筛通过 | 最低输入与标称输出之差 1450 mV。以 25 °C、300 mA 下最大 550 mV 初筛，余量 900 mV。典型值 300 mV 仅供参考。 | [p.5](https://www.diodes.com/datasheet/download/AP7333.pdf#page=5) |
| 输出误差估计 | 初筛通过 | 目标 ±5%。30 mA 下精度 ±2%，调整率参考输入下限 4.3 V。叠加负载及线性调整率后估计 ±2.79%，全工况精度需实测。 | [p.5](https://www.diodes.com/datasheet/download/AP7333.pdf#page=5) |
| 功耗估计 | 初筛通过 | 按 5.25 V、输出下沿 3.135 V、满载静态电流上限 85 µA 估算 211.95 mW。540 mW 为 25 °C 下的绝对额定值。 | [p.4](https://www.diodes.com/datasheet/download/AP7333.pdf#page=4) · [p.5](https://www.diodes.com/datasheet/download/AP7333.pdf#page=5) |
| 结温估计 | 初筛通过 | 典型热阻 230 °C/W，估计结温 73.7 °C，工作结温上限 125 °C。参考板为单面 2 oz 铜的 FR-4 板，实际散热需复核。 | [p.4](https://www.diodes.com/datasheet/download/AP7333.pdf#page=4) · [p.5](https://www.diodes.com/datasheet/download/AP7333.pdf#page=5) |
| 输入电容 | 初筛通过 | 有效值 1 µF，参考值 1 µF，需就近布置。 | [p.3](https://www.diodes.com/datasheet/download/AP7333.pdf#page=3) · [p.9](https://www.diodes.com/datasheet/download/AP7333.pdf#page=9) |
| 输出电容 | 初筛通过 | 有效值 1 µF，推荐 1 至 4.7 µF。 | [p.9](https://www.diodes.com/datasheet/download/AP7333.pdf#page=9) |
| 输出电容 ESR | 初筛通过 | 工况 50 mΩ，推荐 10 至 200 mΩ。 | [p.9](https://www.diodes.com/datasheet/download/AP7333.pdf#page=9) |
| 电容介质 | 初筛通过 | 工况 X7R，推荐 X7R 或 X5R。 | [p.9](https://www.diodes.com/datasheet/download/AP7333.pdf#page=9) |

## AP7333-30SAG-7 · 存在冲突

目标 3.3 V，候选 3 V。

SOT23 · [AP7333 p.2](https://www.diodes.com/datasheet/download/AP7333.pdf#page=2) · [AP7333 p.3](https://www.diodes.com/datasheet/download/AP7333.pdf#page=3)

| 焊盘 | 网络 | 原件 | 候选 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | 5V | IN | IN | 一致 |
| 2 | 3V3 | OUT | OUT | 一致 |
| 3 | GND | GND | GND | 一致 |

| 项目 | 结果 | 说明 | 来源 |
| --- | --- | --- | --- |
| 输入电压 | 初筛通过 | 工况 4.75 至 5.25 V，推荐 2 至 6 V。绝对上限 7 V 不能作为工作上限。 | [p.4](https://www.diodes.com/datasheet/download/AP7333.pdf#page=4) |
| 标称输出 | 存在冲突 | 目标 3.3 V，候选 3 V。 | [p.2](https://www.diodes.com/datasheet/download/AP7333.pdf#page=2) |
| 持续负载 | 初筛通过 | 要求 100 mA，推荐上限 300 mA，余量 200 mA。 | [p.4](https://www.diodes.com/datasheet/download/AP7333.pdf#page=4) |
| 环境温度 | 初筛通过 | 工况 25 °C，推荐 -40 至 85 °C。 | [p.4](https://www.diodes.com/datasheet/download/AP7333.pdf#page=4) |
| 压差 | 初筛通过 | 最低输入与标称输出之差 1750 mV。以 25 °C、300 mA 下最大 550 mV 初筛，余量 1200 mV。典型值 300 mV 仅供参考。 | [p.5](https://www.diodes.com/datasheet/download/AP7333.pdf#page=5) |
| 功耗估计 | 初筛通过 | 按 5.25 V、输出下沿 2.85 V、满载静态电流上限 85 µA 估算 240.45 mW。600 mW 为 25 °C 下的绝对额定值。 | [p.4](https://www.diodes.com/datasheet/download/AP7333.pdf#page=4) · [p.5](https://www.diodes.com/datasheet/download/AP7333.pdf#page=5) |
| 结温估计 | 初筛通过 | 典型热阻 207 °C/W，估计结温 74.8 °C，工作结温上限 125 °C。参考板为单面 2 oz 铜的 FR-4 板，实际散热需复核。 | [p.4](https://www.diodes.com/datasheet/download/AP7333.pdf#page=4) · [p.5](https://www.diodes.com/datasheet/download/AP7333.pdf#page=5) |
| 输入电容 | 初筛通过 | 有效值 1 µF，参考值 1 µF，需就近布置。 | [p.3](https://www.diodes.com/datasheet/download/AP7333.pdf#page=3) · [p.9](https://www.diodes.com/datasheet/download/AP7333.pdf#page=9) |
| 输出电容 | 初筛通过 | 有效值 1 µF，推荐 1 至 4.7 µF。 | [p.9](https://www.diodes.com/datasheet/download/AP7333.pdf#page=9) |
| 输出电容 ESR | 初筛通过 | 工况 50 mΩ，推荐 10 至 200 mΩ。 | [p.9](https://www.diodes.com/datasheet/download/AP7333.pdf#page=9) |
| 电容介质 | 初筛通过 | 工况 X7R，推荐 X7R 或 X5R。 | [p.9](https://www.diodes.com/datasheet/download/AP7333.pdf#page=9) |

## AP7333-33 · 待确认

候选器件 AP7333-33 缺少对应完整料号和封装的手册记录。


## 方法与来源

输入和负载按推荐工作范围核对。压差余量使用满载最大压差。误差估算叠加精度、负载调整率和线性调整率。功耗按 (最高输入 − 输出下沿) × 负载 + 最高输入 × 静态电流估算，结温按环境温度 + 功耗 × 典型热阻估算。估计值不代表全工况保证。

- [Diodes Incorporated AP7333](https://www.diodes.com/datasheet/download/AP7333.pdf) · Rev. 2, November 2009 · SHA-256 cc084f75d5f4566c3ebdb6a1b35d669ca29ea204cf65c3f6d94267efebdd9682
- [Diodes Incorporated AP7313](https://www.diodes.com/datasheet/download/AP7313.pdf) · Rev. 2, November 2009 · SHA-256 1ef834aad1c7bc4bc71e67fc6a468f62df10f7659a58af665e85d8e51da9244c
