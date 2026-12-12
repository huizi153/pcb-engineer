# pcb-engineer · PCB 工程师

给 Codex 使用的 PCB 设计与审查技能，重点适配嘉立创 EDA 专业版。可以在不打开 EDA 的情况下核对本地板文件，也可以配合编辑器读取焊盘坐标、飞线和 DRC 结果。

例如，一块板的 DRC 可以通过，但连接器的 1、2 脚仍可能与设计要求相反。用来自原理图的独立网表比对，就能把差异定位到具体引脚。

## 安装

将仓库克隆到个人技能目录。以下命令适用于 Windows PowerShell，使用自定义 Codex 目录时以实际配置为准。

```powershell
$root = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$skill = Join-Path $root 'skills\pcb-engineer'
git clone https://github.com/huizi153/pcb-engineer.git $skill
```

也可下载 ZIP，解压后确保目录为 `skills/pcb-engineer/SKILL.md`，避免多套一层文件夹。新开 Codex 会话，输入 `$pcb-engineer` 并描述任务。

- 本地分析使用 Python 3.10 或更高版本，仅依赖标准库。可脱离 Codex 单独运行。
- 编辑器联动需要支持 CLI 的嘉立创 EDA 专业版及可用的调用环境。可配合 [EasyEDA 官方 CLI 技能](https://github.com/easyeda/easyeda-cli-skill)。本仓库不包含该技能、EDA 客户端或元器件库。

## 可以这样问

> $pcb-engineer 请审查这块两层板。核对供电、连接器极性和去耦回路，按位号列出有证据的问题。先不要改板。

> $pcb-engineer 帮我设计一块 5 V 可调频率闪灯板，先画原理图，再同步到 PCB。请在前台分阶段展示布局、走线和覆铜，最后复核飞线和 DRC。

## 直接运行检查

在仓库根目录执行，替换命令中的文件名。使用 UTF-8 输入，示例中的 `python` 应指向合适的 Python 解释器。

```powershell
# 查看已保存的 EPRJ3 工程中的单张 PCB
python -B scripts/review.py ./pcb/Main.epcb2 --detail

# 核对从原理图独立导出的 Protel2 文本网表
python -B scripts/review.py ./pcb/Main.epcb2 --netlist ./design.net

# 检查已按文档归一化的采购表和贴装表，J1、J2 手焊
python -B scripts/assembly.py ./pcb/Main.epcb2 ./bom.csv ./cpl.csv --hand J1 J2
```

检查工具输出 JSON。退出码 0 表示所选范围内无阻断发现，1 表示有差异或证据不足，2 表示输入无效。核对网表时先检查覆盖了多少个焊盘，网表可能省略未连接脚。

| 想做什么 | 说明 |
| --- | --- |
| 核对网络、封装、线宽和过孔 | [检查工具、格式及限制](references/checks.md) |
| 读取实时 DRC 与飞线 | [编辑器接入](references/editor.md) |
| 比较同层 45° 短线候选 | [布局与走线](references/layout.md) |
| 检查 BOM 和贴装坐标 | [制板与装配](references/release.md) |
| 做电气设计或专项复核 | [电路与选型](references/circuit.md) · [专项核查](references/domains.md) |

## 验证范围

已用嘉立创 EDA 专业版 4.1.126 的一块双层 NE555 示例板交叉核对磁盘和实时数据。其他版本、复杂封装、拼板和多层高速设计需要额外验证。离线解析支持 EPRJ3 文本记录子集，不能替代编辑器的 DRC、实际铜连接检查或样机测试。短线工具只输出几何候选，不会自动写板。

脚本在本地使用。通过 AI 助手处理工程时，注意工程保密要求以及所用模型和工具的数据处理方式。提交问题时请使用脱敏的最小样例。
