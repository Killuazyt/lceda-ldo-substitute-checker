# 贴片缺料时的 LDO 替代料核验助手

#嘉立创EDA AI生态热身赛

本项目参加嘉立创 EDA AI 驱动硬件开发工具生态热身赛的 AI Agent 赛道。目前可以按位号读取 PCB 上的料号、封装和焊盘网络，与关联原理图逐脚核对，并用已核对的原厂手册证据定位 AP7333 替代料的引脚冲突。模型自动提取手册资料和电气规格核验处于开发计划中。

PCB 设计完成后遇到贴片缺料，工程师可以给出目标位号、候选料号和原厂数据手册。项目计划通过嘉立创 EDA 专业版 CLI 读取 `.eprj3` 工程中的 BOM、原理图网表和 PCB 焊盘网络，由模型提取对应封装的引脚功能和电气规格，再根据现有接线和给定工况运行核验。报告将列出冲突的焊盘、网络和数据手册页码，资料不足时提示人工确认。

首版覆盖固定输出 LDO。仓库附带一块面向传感器供电的 5 V 转 3.3 V 电源样板，作为后续替代料案例的接线基准。

## 案例一 · AP7333-33SRG-7 的引脚冲突

样板 U1 原装 `AP7333-33SAG-7`。缺料时拿到同为 3.3 V 的 `AP7333-33SRG-7`，可以检查它按原方向贴装时每个引脚会接到哪里。打开嘉立创 EDA 专业版，在仓库根目录运行以下 PowerShell 命令。

```powershell
$env:LCEDA_CLI = 'D:\Program Files\lceda-pro\lceda-pro.exe'  # 按本机安装位置调整
$project = 'examples/ap7333-power/ap7333-power.eprj3'
python scripts/check_pinout.py $project U1 --pcb PCB1 --candidate AP7333-33SRG-7
```

该命令输出中文 Markdown。实测焊盘 1 接 `5V`，原件需要输入，候选件在此脚接地。焊盘 3 接 `GND`，候选件在此脚需要输入。焊盘 2 的输出功能一致。因此这个候选件不能按原方向直接替换 U1。[实际运行报告](examples/ap7333-power/reports/ap7333-33srg-7.md)

每次运行都从工程副本读取 U1 的两侧接线，再用完整料号选择原件和候选件各自的封装列，逐焊盘比较。当前手册证据覆盖这两个完整料号，记录了原厂 PDF 的版本、页码和 SHA-256。第 2 页给出订购代码与顶视图，第 3 页列出各引脚的功能。[结构化证据](evidence/ap7333.json) · [原厂手册第 2 页](https://www.diodes.com/datasheet/download/AP7333.pdf#page=2) · [原厂手册第 3 页](https://www.diodes.com/datasheet/download/AP7333.pdf#page=3)

在同一块板上改变 `--candidate` 可复现实测对照。加 `--format json` 可获取机器可读的 `status`、逐脚结果和证据来源。

| 候选输入 | 判定 | 退出码 |
| --- | --- | --- |
| `AP7333-33SRG-7` | `pin_conflict`，焊盘 1、3 冲突 | 1 |
| `AP7333-33SAG-7` | `pin_match`，原型号的三个引脚功能均一致 | 0 |
| `AP7333-33` | `needs_review`，料号缺少封装后缀 | 2 |

即使接线相同，原理图与 PCB 的制造商料号、封装名称或封装标识不一致时，工具也会返回 `needs_review`。原理图符号的引脚名称还要和原件手册逐脚核对。当前支持输入 `IN/VIN`、输出 `OUT/VOUT` 和接地 `GND`，缺失或无法识别的名称转人工确认。工程或证据读取失败时退出码为 3。引脚匹配后，仍需单独核验电压、电流、散热和封装尺寸。

## 在本地验收参赛样板

测试其他模型前，先在本地运行下面的检查。单元测试只用 Python 标准库。后两条命令需要打开嘉立创 EDA 专业版，在仓库根目录运行。整个过程无需模型 API 或密钥。

```powershell
python -m unittest discover -s scripts -v
$env:LCEDA_CLI = 'D:\Program Files\lceda-pro\lceda-pro.exe'  # 按本机安装位置调整
$project = 'examples/ap7333-power/ap7333-power.eprj3'
python scripts/read_component.py $project U1 --pcb PCB1 --check-schematic
python scripts/verify_power_sample.py
```

整板验收会核对 5 个器件、11 个引脚，用同一次读取的 U1 验证上表 3 种输入，并将生成的冲突报告与仓库中的 Markdown 逐字对照。若要一并校验手册版本，将[原厂 PDF](https://www.diodes.com/datasheet/download/AP7333.pdf) 保存到本机后运行 `python scripts/verify_power_sample.py --datasheet "D:\Downloads\AP7333.pdf"`，路径按实际位置调整。未传入 PDF 时会显示 `SKIP`。文件摘要不一致时验收失败，需要重新核对版本和页码。

在 EDA 中打开工程索引时，保留旁边的 `sch` 和 `pcb` 文件夹。[样板工程](examples/ap7333-power/ap7333-power.eprj3) · [原理图预览](examples/ap7333-power/preview/schematic.png) · [PCB 预览](examples/ap7333-power/preview/pcb.png)

U1 为 Diodes `AP7333-33SAG-7`，立创编号 `C150746`，库封装 `SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR`。J1 引入 5 V，J2 引出 3.3 V，C1、C2 分别在输入和输出对地接一颗 1 µF、25 V、X7R 陶瓷电容。U1 的引脚功能取自原厂手册第 3 页的 SOT23 列。[原厂引脚功能表](https://www.diodes.com/datasheet/download/AP7333.pdf#page=3) · [U1 料号](https://www.lcsc.com/product-detail/C150746.html) · [电容料号](https://www.lcsc.com/product-detail/C116352.html)

| 位号 | 1 脚 | 2 脚 | 3 脚 |
| --- | --- | --- | --- |
| U1 稳压器 | `5V`（VIN） | `3V3`（OUT） | `GND` |
| J1 输入、C1 输入电容 | `5V` | `GND` | — |
| J2 输出、C2 输出电容 | `3V3` | `GND` | — |

在 Windows、专业版 `4.1.128.eafc08c8` 上重新打开工程副本，`Schematic1` 的网表、`PCB1` 的焊盘和上表三方一致。`read_component.py --check-schematic` 输出的 `connectionsMatch` 仅表示引脚编号、网络和出现次数一致。判断候选料时请使用 `check_pinout.py`，它还会核对两侧器件信息和原件的引脚功能。

另在临时副本中逐项改动 U1，并以原型号作为候选料。以下五种情况均实测返回 `needs_review`。

| 仅改动一项 | 核验发现 |
| --- | --- |
| 原理图实例改用 `AP7333-33SRG-7` | PCB 仍为 `AP7333-33SAG-7`，即使网络未变也要核对工程版本 |
| 原理图引入另一名称的封装 | 封装名称不同 |
| 新封装沿用原名称 | 封装标识不同 |
| 符号 1 脚改为 `GND` | 与原件手册的输入功能不符 |
| PCB 焊盘 1 改接 `GND` | 原理图仍为 `5V`，读取脚本也返回 `connectionsMatch=false` |

样板采用两层板，三条网络均通过顶层的 16 段铜线连接。保存并重新打开后，专业版原理图和 PCB 的严格 DRC 均返回 0 项。地线采用独立走线，离线布线检查有 1 条未铺地铜提示。当前验证覆盖 EDA 设计文件，实物输出电压和带载性能尚未测量。

样板的符号和封装取自嘉立创 EDA 系统器件库。工程生成和文件格式校验使用嘉立创官方工具，验收脚本只需 Python 和桌面客户端。[工程工具版本](https://github.com/easyeda/easyeda-eprj3-skill/tree/acb1ed3a8c25cd4365cff95198885e46902b054d) · [格式校验工具版本](https://github.com/easyeda/easyeda-pro-format-skill/tree/dd668f5ba5148365c89df0b45d5afc5e60ce8404)

## 读取一个 PCB 器件

运行前保存工程，保留 `.eprj3` 索引旁的工程子目录，打开嘉立创 EDA 专业版桌面客户端。脚本使用 Python 3 标准库，将工程索引及 `sch`、`pcb`、`panel` 目录复制到临时目录，在独立的隐藏会话中查询 PCB。已在 Windows 和客户端 `4.1.128.eafc08c8` 上实测。

在本仓库根目录执行以下 PowerShell 命令，下载指定版本的嘉立创提示符徽章工程。将 `$env:LCEDA_CLI` 设为本机客户端路径。[官方样板工程](https://github.com/easyeda/using-easyeda-cli-to-design-pcb-with-ai/tree/84560a02a06ae3804fc7fb548f816f890463e947/board/rev3-4layer)

```powershell
$sample = Join-Path $env:TEMP 'lceda-reference-badge'
git clone https://github.com/easyeda/using-easyeda-cli-to-design-pcb-with-ai.git $sample
git -C $sample checkout --detach 84560a02a06ae3804fc7fb548f816f890463e947
$project = Join-Path $sample 'board/rev3-4layer/prompt-badge-4layer.eprj3'
$env:LCEDA_CLI = 'D:\Program Files\lceda-pro\lceda-pro.exe'
python scripts/read_component.py $project U4 --pcb PCB1
```

输出为 JSON。官方样板 U4 应读出 `ME6211C33M5G-N`、立创编号 `C82942` 和封装 `SOT-23-5_L3.0-W1.7-P0.95-LS2.8-BL`。

| 焊盘 | 1 | 2 | 3 | 4 | 5 |
| --- | --- | --- | --- | --- | --- |
| U4 的 PCB 网络 | `5V` | `GND` | `5V` | `null` | `3V3` |

`null` 表示该焊盘在 PCB 中没有分配网络。将命令中的位号改为 `U1`，应读出 `CH32V203C8T6` 和 48 个焊盘。两个位号的焊盘与网络均已逐项对照该版本的 `PCB1.epcb2`。位号或 PCB 名称不存在时，脚本以非零状态退出并给出错误信息。

## 目标验收表

| 目标 | 预期结果 | 状态 |
| --- | --- | --- |
| 读取真实 EDA 工程 | 能按位号导出料号、封装、焊盘编号及其网络 | 官方样板 U1、U4 已通过。自建参赛样板原理图与 PCB 已核对 11/11 脚，差异反例已通过 |
| 所检条件匹配 | 报告列出通过的引脚和电气项目，附原厂手册页码 | 已用原型号对照验证 3 个引脚一致。电气规格待实现 |
| 引脚冲突 | 能指出 AP7333 两种封装版本的输入与地互换所涉及的焊盘和网络 | 已实测 SOT23R 候选件在原板焊盘 1（5V）、3（GND）上冲突，报告附原厂手册页码 |
| 资料不足 | 缺少完整型号、对应封装信息或必要工况时，提示待人工确认并列出缺项 | 已实测不完整料号转人工确认。电气工况缺项待实现 |
| 模型验证 | 用同一版本、同一组案例实测 DeepSeek、OpenAI、Google 和 Anthropic，记录模型版本、运行命令及结果 | 待实测 |
| 节省核对时间 | 用同一批案例比较人工查表和工具辅助的核验耗时，记录漏判和误判 | 待实测 |

## 验证资料

- [赛事规则](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)
- [嘉立创 EDA 专业版 CLI 指南](https://prodocs.lceda.cn/cn/api/guide/cli.html)
- [Diodes AP7333 数据手册](https://www.diodes.com/datasheet/download/AP7333.pdf#page=2)
