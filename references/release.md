# 制板和装配前复核

## 按交付目标决定范围

仅做布局评审时定位问题即可。请求制板文件时，将当前板页、版本、装配变体、层叠和规则与导出物对应起来。操作原件、对外上传、询价下单与付款遵循用户授权；默认本地复核。

- 逻辑与几何：原理图 ERC、PCB 网表对应、飞线、重铺后 DRC、板层和规则，记录检查失败项、未检查项与已接受的豁免。纯 PCB 任务缺原理图时写清依据。
- Gerber 与钻孔：用独立查看器复读实际导出包，核对板框尺寸及闭合、层序、底层方向、槽和内切、PTH/NPTH、阻焊开窗、钢网、丝印以及钻孔对齐。检查是否夹带旧版、无关板页或敏感文件。没有复读条件就标为仅导出。
- 工程归档：EPRJ3 文件夹含工程索引、pcb、sch 及相关资源。不要只交索引。BOM、坐标、贴片图、工程和生产文件保持同版。客户只要裸板时不强制生成装配清单。
- 首件验证计划按目标列出检查点、预期范围、仪器与停止条件。未试制时明确“样机未验”，区分仿真与实测。

## 核对采购与贴装

若坐标已统一，--same-frame 可按给定的单轴坐标误差和角度误差复核，按 360 度周期处理。缺省只检查数值是否有限。单独确认通孔器件是否支持目标装配工艺，不能根据坐标表存在该行就认定可机贴。

以原始导出表的副本在本地归一化，不改厂商原表。仅当装配方案已确定时区分不装、手焊、机器贴装；不要仅按封装猜测。厂商格式和角度约定查 [JLCPCB 贴装文件说明](https://jlcpcb.com/help/article/pick-place-file-for-pcb-assembly)及[匹配问题](https://jlcpcb.com/help/article/common-bom-and-cpl-matching-issues-and-explanations)。

[assembly.py](../scripts/assembly.py) 读取 UTF-8 逗号分隔的中间 CSV，首行区分大小写。Supplier 是项目里的供应商物料编码，示例只展示语法。BOM 的 MPN、Footprint 可省略。分组位号用双引号包住，不展开 R1-R5。CPL 每行一个位号，毫米、角度用纯数字。保留原表的原点与旋转基准，先做明确的单位换算。

```csv
Designator,Quantity,Supplier,MPN,Footprint
"R1,R2",2,C17414,0805W8F1002T5E,R0805
```

```csv
Designator,Side,X_mm,Y_mm,Rotation_deg
R1,Top,20,15,0
R2,Bottom,21,15,90
```

```powershell
& $py -B scripts/assembly.py Main.epcb2 bom.csv cpl.csv --dnp R8 R9 --hand J1
# 仅在双方原点、坐标轴、元件中心和角度基准一致时比较坐标。示例容差 0.01 mm 和 0.1 度
& $py -B scripts/assembly.py Main.epcb2 bom.csv cpl.csv --dnp R8 R9 --hand J1 --same-frame 0.01 0.1
```

默认所有位号同时出现在采购与贴装表；--dnp 两表都排除，--hand 只在采购表出现，无此项时省略参数。非装配器件及结构件按真实清单分类。检查位号、分组数量、料号、装配面与有限数值。退出 0 表示本次字段核对未发现阻断项，1 表示发现问题或证据不足，2 表示输入无效。另对照装配预览复核整体偏移、底面翻转、Pin 1、极性、中心坐标和旋转零点；脚本不验证三维干涉或实际贴装角度。
