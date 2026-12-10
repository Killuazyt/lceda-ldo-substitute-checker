# 贴片缺料时的 LDO 替代料核验助手

#嘉立创EDA AI生态热身赛

本项目参加嘉立创 EDA AI 驱动硬件开发工具生态热身赛的 AI Agent 赛道。目前可以从 PCB 按位号导出器件料号、封装和焊盘网络。手册解析和替代料判定处于开发计划中。

PCB 设计完成后遇到贴片缺料，工程师可以给出目标位号、候选料号和原厂数据手册。项目计划通过嘉立创 EDA 专业版 CLI 读取 `.eprj3` 工程中的 BOM、原理图网表和 PCB 焊盘网络，由模型提取对应封装的引脚功能和电气规格，再根据现有接线和给定工况运行核验。报告将列出冲突的焊盘、网络和数据手册页码，资料不足时提示人工确认。

首版覆盖固定输出 LDO，使用一块 5 V 输入、3.3 V 输出的小型传感器板验证。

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
| 读取真实 EDA 工程 | 能按位号导出料号、封装、焊盘编号及其网络 | 官方样板 U1、U4 已通过，参赛样板待验证 |
| 所检条件匹配 | 报告列出通过的引脚和电气项目，附原厂手册页码 | 待实现 |
| 引脚冲突 | 能指出 AP7333 两种封装版本的输入与地互换所涉及的焊盘和网络 | 待实现 |
| 资料不足 | 缺少完整型号、对应封装信息或必要工况时，提示待人工确认并列出缺项 | 待实现 |
| 模型验证 | 用同一版本、同一组案例实测 DeepSeek、OpenAI、Google 和 Anthropic，记录模型版本、运行命令及结果 | 待实测 |
| 节省核对时间 | 用同一批案例比较人工查表和工具辅助的核验耗时，记录漏判和误判 | 待实测 |

## 验证资料

- [赛事规则](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)
- [嘉立创 EDA 专业版 CLI 指南](https://prodocs.lceda.cn/cn/api/guide/cli.html)
- [Diodes AP7333 数据手册](https://www.diodes.com/datasheet/download/AP7333.pdf#page=2)
