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

## 开发与来源说明

本项目由 [huizi153](https://github.com/huizi153) 提出需求和使用场景，OpenAI Codex 根据这些要求编写了技能说明、工程参考文档和 `scripts/` 下的六个脚本，并用双层 NE555 示例板进行测试。项目采用独立实现，使用了已有的工程方法、公开资料和嘉立创 EDA 接口。它是社区项目，与下列工具和资料的发布方没有官方隶属关系。

| 来源 | 在本项目中的用途 |
| --- | --- |
| OpenAI [skill-creator](https://github.com/openai/skills/tree/main/skills/.system/skill-creator)（[Apache-2.0](https://github.com/openai/skills/blob/main/skills/.system/skill-creator/LICENSE.txt)） | 初始化技能目录、生成界面元数据、检查技能格式。生成器与校验器未随仓库分发。 |
| EasyEDA [easyeda-cli-skill](https://github.com/easyeda/easyeda-cli-skill)（[Apache-2.0](https://github.com/easyeda/easyeda-cli-skill/blob/main/LICENSE)） | 开发和测试时使用了本地调整版，参考其会话管理、接口查询和安全操作方法。该技能与安装检测脚本未随仓库分发。 |
| 嘉立创 EDA 专业版 4.1.126 | `live.js` 根据客户端内置 `doc api` 调用编辑器接口；`epcb.py` 根据 `doc format`、工程附带的 `eprj3-intro.md` 和实际文件记录编写。 |
| [easyeda-api-skill](https://github.com/easyeda/easyeda-api-skill) 和 [text-to-cad 的 KiCad PCB 技能](https://github.com/earthtojake/text-to-cad/blob/main/skills/pcb/SKILL.md) | 前期调研时查阅了公开项目介绍或技能摘要，未集成其代码。 |

电路公式、布线方法与制造要求可按主题追溯到原始资料：[TI 定时器](references/circuit.md)、[ADI 去耦](references/layout.md)、[Espressif、ST、TI 与 ADI 的专项设计资料](references/domains.md)、[JLCPCB 装配说明](references/release.md)。各文档在相关段落给出了原厂链接。

本仓库自行编写的代码和文档采用 [MIT 许可证](LICENSE)。第三方工具、数据手册、软件和元器件库仍适用各自的许可与使用条款。
