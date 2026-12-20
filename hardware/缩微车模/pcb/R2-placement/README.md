# MiniCar R2 · PCB 布局验收

已在嘉立创 EDA 专业版「缩微智能车主控驱动一体板-R2 单页」的 PCB1 直接保存。当前停在布局，等待人工验收。

[原生工程](MiniCar-R2.epro) · [位号与飞线](placement.png) · [功能分区](zones.png) · [器件坐标与料号](placement.csv) · [逐焊盘网络](checks/pad-nets.csv) · [检查结果](checks/verification.json) · [原生 DRC](checks/drc.json)

## 验收重点

- 双层板，52 个器件均在顶面。十字原点为板框左上外接角，板向右、向下展开。按[车模参数](../../mechanical/Car/params.tsv)和 [MC_Board](../../mechanical/Car/MiniCar/MC_Board.SLDPRT) 的建模定义设置 92 × 47 mm，圆角半径 2 mm。板框与四孔锁定，器件可移动。
- 安装孔为 Ø2.4 mm 非金属化通孔。横向孔距 85.6 mm，纵向孔距 19.8 − (−21) = 40.8 mm。以左上为基准，孔心 X 为 3.2、88.8，Y 向下为 3.1、43.9，单位 mm。预览虚线圈按 Ø4.6 mm 螺钉头和圆螺母预留。
- 暂按图上方对应模型 +Y。请重点看电池和电机线能否从上边接入，两路编码器能否从下边接入，以及 SWD 和串口插头能否同时使用。尚未进行带插头线束的装车验证。
- 两张图按导出工程的封装、焊盘、坐标、角度和位号位置绘制。飞线取自[编辑器回读](checks/actual.json)，135 条线的两端均逐一核对。颜色、字体、功能轮廓和孔位提示仅用于看图。

![分区](zones.png)

## 接口速查

从顶面看，下表按画面中的物理顺序列出。预览中金点表示第 1 脚，TX/RX 均从主控一侧命名。

|位置|接口|从左到右，J7 从上到下|1 脚位置|
|---|---|---|---|
|上|J1 电池|VBAT、GND|左|
|上|J3 电机 B|BO1、BO2|左|
|上|J2 电机 A|AO2、AO1|右|
|上|J4 SWD|3V3、SWDIO、SWCLK、GND|左|
|上|J5 串口|UART_RX、UART_TX、GND|右|
|右|J7 模拟输入|GND、PB1、PB0、PA5、PA4、3V3|下|
|下|J9 编码器 B|3V3、EB_A、EB_B、GND|左|
|下|J6 I²C|GND、I2C_SDA、I2C_SCL、3V3|右|
|下|J8 编码器 A|3V3、EA_A、EA_B、GND|左|

## 参考板与本板取舍

以下距离均为平面距离。参考板只用来确定相对位置和出线方向，电气连接及封装以 R2 为准。

1. **整板**　[SharkPepper 工程](https://oshwhub.com/SharkPepper/stm32-ping-heng-ju-f103c8t6) 的[实际 PCB 数据](https://lceda.cn/api/documents/d942f1a8d39f4fc6ab367620cf121a29)有 45 个封装、172 个 TRACK、128 个过孔和两个铺铜区域。主控和驱动中心相隔约 18.2 mm，电机接口并排靠边，供电在另一侧。R2 采用左侧电源、上边双电机、主控内移的分区，U2 与 U3 中心相距约 17.0 mm。
2. **主控与驱动相对位置**　[OyeYom 仓库快照](https://github.com/OyeYom/pcb-robot-car-combined/tree/86ca3abf78aa81ce94441dce28db56156863dc9d) 未提供可编辑 PCB 源文件。已对照其 [顶层](https://github.com/OyeYom/pcb-robot-car-combined/blob/86ca3abf78aa81ce94441dce28db56156863dc9d/images/top-layer.png)、[底层](https://github.com/OyeYom/pcb-robot-car-combined/blob/86ca3abf78aa81ce94441dce28db56156863dc9d/images/bottom-layer.png)和设计 PDF。沿用双路输出向板边、控制脚向主控、扩展口靠外的思路。R2 的 U2 取 0°，使方向控制朝上、晶振朝下、模拟脚朝右，未照搬斜放主控，也未据此设计电源。
3. **AP63203**　[BabyBuck 单板 EAGLE 文件](https://github.com/sparkfun/Buck_Regulator_AP63203/blob/63cdc8eadd1258e32630f4e8ce2c1978d6ed62a5/SparkFun%20BabyBuck%20Regulator%20-%20AP63203/Hardware/SparkFun%20BabyBuck%20Regulator%20-%20AP63203.brd) 中 U1 为 270°，输入、自举电容和电感与 U1 中心分别相距约 2.93、2.67、5.26 mm。开关节点就近接自举电容和电感，输出电容并排。结合 [Diodes 布局建议](https://www.diodes.com/assets/Datasheets/AP63200-AP63201-AP63203-AP63205.pdf)，本板 U1 转至 90°，C3 正对输入和地，C4 靠自举脚，L1 在左、C5/C6 并排在电感下方。C3 两焊盘到相应芯片脚中心距均约 2.01 mm。右侧留反馈引出空间，开关节点朝左。
4. **TB6612FNG**　[SparkFun v11 EAGLE 文件](https://github.com/sparkfun/Motor_Driver-Dual_TB6612FNG/blob/76bbcba16c4510c8bd9ab6b4622172a7d70bfd22/Hardware/SparkFun_Motor_Driver-TB6612FNG_v11.brd) 将输出与控制分向两边，输出同名脚在芯片附近汇合。其 U1 为 270°，VM 与 VCC 旁路电容距芯片中心均约 5.24 mm。R2 的 U3 取 180°，两组输出分别面对 J3 和 J2，给大电流留出独立通道。C17、C18 分靠两端 VM 脚，焊盘中心分别相距 2.33、2.28 mm，C19/C20 靠逻辑电源。
5. **最小系统**　[Mini Pill 实际 PCB](https://github.com/serisman/stm32-mini-pill/blob/93afdd4e81bd8b23e8d3ed2d50d817f772aaaf5b/pcb-kicad/pcb.kicad_pcb) 的 U1 是 STM32F072C8T6，取 180°。只借鉴 LQFP-48 四周分散去耦、晶振朝外及负载电容置于芯片和晶振之间的布局。R2 的 C7/C8/C9 对应 U2 第 24/36/48 脚，焊盘中心距 2.24–2.28 mm。C11/C12 靠模拟电源，C13 靠备用电源。Y1 和 C14/C15 对准第 5、6 脚，保留 R2 原有大晶振封装，振荡脚到晶振相应焊盘中心约 9.17 mm。两路编码器沿下边分开，模拟接口在右侧，均避开左侧开关区和上方电机输出。

## 检查与留档

- 使用 R2 原理图向 PCB 单向同步，消除旧 PCB 中与单页原理图不一致的引脚记录。未反向修改原理图。除导出时重建的图框标识外，前后原理图记录一致。J4 为四针，U2 第 22 脚悬空，42/43 为编码器 B，45/46 为 I²C。
- 逐项比对[原理图网络表](checks/sch.json)、编辑器回读和工程文件。52 个位号、料号、封装标识一致，涉及 20 种封装。188 个器件焊盘中 176 个分属 41 个网络，12 个未分配网络。4 个机械孔另计。
- 依据封装外形、焊盘及部分器件标称尺寸做二维包围框检查，未发现碰撞或越界。最小器件间隙 0.825 mm（C3 与 U1），计入封装丝印后 0.37 mm。器件到板边最小 1.53 mm，到紧固件预留圆最小 2.75 mm。实际插头、线束和外壳仍需装配确认。
- 原生设计规则检查（DRC）只报 176 个焊盘未连接，未见其他类别错误。飞线 135 条等于 176 个有网络的焊盘减去 41 个网络。走线、过孔、铺铜均为零。当前仅供布局验收。
- [在线 R2 修改前导出](backup/R2-online-before.epro)和[本地归档副本](backup/MiniCar-R2-before.epro)分别保留。原本地归档与副本校验一致。最新布局以本目录工程和在线 PCB1 为准。
- scripts 保留布局操作、只读回读、解析、复核和绘图方法。Python 3.11、Shapely 2 和 Pillow 环境下，可运行 `python -B scripts/verify.py` 复查本次存档，再运行 `python -B scripts/render.py` 生成预览（Windows 微软雅黑及 Consolas）。检查脚本读取本次保存的报告，不会重新调用在线 DRC。
