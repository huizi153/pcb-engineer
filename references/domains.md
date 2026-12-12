# 专项核查索引

按板上的真实功能选择相关条目。每个型号的阈值、布局尺寸和允许行为以对应料号与版本的资料为准。

## ESP32、STM32 与传感器板

- ESP32-C3 先区分裸芯片、带天线模组和外接天线版本。按具体模块资料确认启动采样引脚、EN、下载路径、供电峰值、复位时序和禁布图。外设上拉、指示灯、调试器和外部插座都可能改变启动电平。逐项核对上电、复位、下载、正常和深睡状态。参考 Espressif [原理图清单](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/schematic-checklist.html)与[布局指南](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/pcb-layout-design.html)。
- 天线净空按模组图覆盖要求的所有层，连同螺丝、电池、金属外壳与邻板一起检查。射频馈线用实际介质、铜厚、阻焊和邻铜几何让板厂复核阻抗，预留适配需要的调试位置。不要将一款模组的尺寸照搬到另一款。
- STM32 按完整后缀、封装、选项字节和电源模式核查 VDD、VDDA、VREF、VBAT、VCAP 等实际存在的引脚。复核 BOOT、NRST、SWD、串口下载与外设复用冲突，保留故障恢复入口。系统存储器启动支持查 [ST AN2606](https://www.st.com/resource/en/application_note/an2606-.pdf) 对应型号。
- I²C 考虑电压域、多个模块上拉并联、电容与上升时间、地址冲突和断电倒灌。SPI 关注片选默认态、总线争用、采样沿及支线。UART 区分逻辑电平与带收发器接口，按对端视角核对 TX、RX 和地。

## 开关电源与 USB

- 开关电源对照原厂布局，分别画导通与关断电流路径，优先缩小两者差异形成的高 di/dt 环路。输入旁路、电源开关、整流器件的相对位置优先；SW 节点兼顾铜面积、热和耦合。反馈与采样避开热节点，检查补偿、饱和电流和瞬态。参考 [TI AN-1149](https://www.ti.com/lit/an/snva021c/snva021c.pdf)。
- USB-C 区分供电角色、数据角色、支持的速率及 PD 需求。按设备角色核实两个方向的 CC、数据通路、VBUS 防反灌和电流预算。不能从连接器外形推断供电能力。ESD 器件靠近入口，检查回流与寄生参数。按实际协议、板厂叠层与速率控制差分阻抗、参考面、支路和时延，核对正反插。参考 [TI USB Type-C 与 PD](https://www.ti.com/lit/wp/slyy109b/slyy109b.pdf)。

## 低噪声、ADC 与肌电课程项目

先写出输入范围、共模、源阻抗、目标带宽、增益、偏置、供电、ADC 量程和采样率。逐级计算直流偏移与最大摆幅，检查饱和、恢复、噪声与抗混叠。平衡差分输入阻抗和滤波误差。把高阻节点、基准与传感器回流远离开关回路、时钟与天线。对地划分从电流路径和芯片手册出发，不按 AGND/DGND 名字直接切地。参考 [ADI MT-031](https://www.analog.com/media/en/training-seminars/tutorials/MT-031.pdf)。

涉及人体、电极、医用隔离或市电时单独识别适用的安全要求和专业审查需求。课程设计的性能验证优先使用信号源和等效负载，记录台架条件。不能以台架功能、DRC 或电池供电代替接触人体的安全评估。
