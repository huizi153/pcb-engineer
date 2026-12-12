# 只读检查

脚本只读本地文件或返回编辑器数据，不写项目、不上传。Python 3.10+ 标准库。例中当前目录为 Skill 根目录，输入路径按项目替换。Windows 可使用以下解释器；不要依赖指向应用商店的 python 别名。

```powershell
$py = "$HOME\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$env:PYTHONUTF8 = "1"
& $py -B scripts/review.py "D:\board\pcb\Main.epcb2" --detail
```

## 选择证据

- 磁盘文件用 [review.py](../scripts/review.py) 和 [epcb.py](../scripts/epcb.py)。确认已保存，按实际 PCB 页选择 `.epcb2`，避免把默认空板或同名旧版当目标。支持在 JLCEDA Pro 4.1.126 验证过的 EPRJ3 文本记录子集。新版本先查询本机 doc format 对应类型，字段变化时对照编辑器抽查。只读取 PCB、器件和封装相关记录，按文档分隔库图元；空记录撤销同 ID，按文件顺序读取。遇到压缩、增量分支、未解析的换脚、拼板或变体，改用编辑器或人工核对。
- 需要本次编辑器 DRC、飞线时查 [编辑器](editor.md) 获取实时快照，运行 `review.py live.json --require-live`。该选项检查快照中存在检查证据，**不会**自行启动 DRC 或判断快照是否最新。核对时间、项目和规则，改板后重新捕获。未覆铜或规则不匹配需单列。不要把磁盘几何和过期在线结果拼成一次通过。
- 默认输出 JSON 的 counts、checked、errors、unresolved、review、line_stats。退出 0 仅代表该次覆盖范围无阻断发现，仍查看 review。1 表示发现差异或证据不全，2 表示输入无效。保留 SHA-256 和版本便于复查。`--detail` 增加器件和焊盘表，注意项目保密。PowerShell 5.1 存 JSON 应明确 UTF-8 并先检查退出码，避免 UTF-16 或覆盖既有文件。

## 原理图或连接计划

从已确认的原理图导出独立网表。使用 [netlist.py](../scripts/netlist.py) 读取 UTF-8 Protel2 文本子集，每段圆括号中第一行为网络名，后面每行一个 Ref-Pad。方括号内的器件信息不参与解析。先对照导出原文抽查电源、连接器和极性件。若格式或引脚映射不同，直接用原理图导出的 JLCEDA JSON 的 components 和 pins 建立下列映射，验证实际字段后再转换。不得用待检板自动生成自己的验收标准。

```powershell
# 直接与网表比较，不需要中间文件
& $py -B scripts/review.py Main.epcb2 --netlist source.net
# 如需补充 NC 或工艺约束，先检查转换结果，另存到新的临时文件
$mapped = & $py -B scripts/netlist.py source.net
if ($LASTEXITCODE -eq 0) { $mapped | Out-File -LiteralPath intent.json -Encoding utf8 -NoClobber }
# 核实文件为本次结果，补完要求后再调用
& $py -B scripts/review.py Main.epcb2 --intent intent.json
& $py -B scripts/review.py live.json --intent intent.json --require-live
```

intent.json 示例，仅演示格式，数字不作为制板默认值。

```json
{
  "source": "接口定义 v3，J1 从板顶观察",
  "scope": "subset",
  "pins": {"J1.1":"+5V","J1.2":"GND","U1.8":"+5V","U1.1":"GND","U1.7":""},
  "parts": {"C1":{"value":"100nF","footprint":"C0805","layer":1}},
  "min_width_mil": {"*":6,"+5V":12},
  "min_drill_mil": 10,
  "min_ring_mil": 5,
  "max_center_mm": [["C1","U1",5]]
}
```

- 必需 source、scope、pins。可选 uuid 锁定 PCB。用位号和实际封装焊盘编号组合 `Ref.Pad`，数字也按字符串处理，保留前导零。空串表示要求不接网络，未列出的脚在 subset 下不比较。网表可能省略 NC，转换默认 subset，补齐无连接及特殊焊盘、核对封装映射后才改 full。full 检查全部**有编号器件焊盘**，同号等网按一个逻辑端点处理。独立焊盘、机械焊盘另看。位号含点号时需另行映射。
- 名称精确匹配。logical split/merge 意味着端点分组变化，需要排查逻辑断网或并网。网络重命名、NetTie、分电源地、跨页别名、pin swap 先核对意图，避免仅为通过检查而重命名。网络分组不能判定铜皮实际相连。
- parts 支持 supplier（立创 C 号）、mpn、footprint、value、layer，逐项精确比较。先统一单位、型号后缀、料号别名和装配变体。与采购表复核见 [投板复核](release.md)。
- 线宽限值按全局与网络两者较大值，长度只累计铜层 LINE 中心线，包含分支，不计圆弧、覆铜和过孔高度。过孔焊环按外径与钻孔直径差的一半计算。器件原点间距只作初筛，不能代表焊盘路径或回路电感。尺寸只对单一闭合直边 POLY 给出包围盒。复杂板框、开槽、边距、间隙、阻抗、长度匹配、爬电距离和电气功能另验。
- 首次接入某版本时，用同一已保存版本对比磁盘和实时结果，至少对照 UUID、位号、逐脚网络、器件数量与线段统计。出现差异先检查目标、保存状态、库解析和筛选范围。
