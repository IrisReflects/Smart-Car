# 缩微智能车一体板 R2 · 单页修订

嘉立创 EDA 专业版个人空间「缩微智能车主控驱动一体板-R2 单页」→ MiniCar → MiniCar_Main → MiniCar R2。使用 4.1.123 内置 CLI 将原在线工程导入独立副本，沿用原位号、器件及网络，合并为一张横向 A4。原工程及上级目录的四页版保留。R2 未布局。

[原生工程](MiniCar-R2.epro) · [单页图纸](MiniCar-R2.pdf) · [48 脚分配](MCU.csv) · [BOM](BOM.csv) · [电气检查](checks/ERC.json) · [全部引脚](checks/pins.csv)

## 修改清单

| 项目 | 旧版 | R2 |
| --- | --- | --- |
| 电源 | AP63203 固定 3.3 V，VM 接保护后电池 | 保持不变，明确画出 EN、FB、BST、输入输出滤波回路 |
| 晶振 | C14、C15 各 30 pF | 各 20 pF，三星 C1648，0603、C0G、50 V，保留 Y1 |
| J4 | 五针含 NRST | 四针 C124378，2.54 mm。1 为 3V3 参考，2 为 SWDIO，3 为 SWCLK，4 为 GND |
| 复位 | R5、C16、SW1 | 保留，NRST 仅在板内。下载器不能通过 J4 驱动复位 |
| 编码器 B | PA2、PA3 外部中断 | PB6、PB7 使用 TIM4。PA2、PA3 标为未连接 |
| I²C1 | PB6、PB7 | PB8、PB9，保留两只 4.7 kΩ 上拉 |
| 绘图 | 四页、167 组导线 | 一页、115 组导线。模块内部优先直连，跨区用同名网络 |

J1 电池供电，J4 的 3V3 用作调试器目标电压参考，调试器电源输出保持断开。J5 为 3.3 V 串口，TX、RX 以主控为准。J6 和 J7 沿用传感器接口，不新增器件。J8、J9 按 3.3 V 推挽信号预留。TP1–4 只用通孔焊盘。

## 关键参数

### 动力和逻辑供电

J1 正极 VBAT → F1（2 A）→ Q1 漏极 → 源极 VM → U3 的 13、14、24 脚及 U1 的 VIN 和 EN。Q1 导通时电流可双向流过沟道。假设 2S 电池标称 7.4 V、满电 8.4 V，VM 随电池电压变化，实际还要扣除线路和保护器件压降。回馈时需确认电池能吸收能量。

U1 为 AP63203WU-7，芯片内部设定反馈比。按 DS41326 图 21 和表 2，1 脚 FB 接 L1 后的 3V3，外部反馈电阻 **0 颗**。可调型号的分压公式不适用。板上无二次稳压。近端输出供 U2 的 1、9、24、36、48 脚及 U3 的 20 脚，测试点分别为 TP2（VM）和 TP3（3V3）。

- 输入范围 3.8–32 V。C3 为 10 µF / 25 V，C4 为 100 nF / 50 V，跨 BST–SW，C5 和 C6 各 22 µF / 25 V。输出标称总电容 44 µF，实际有效值随直流偏压变化。C1 和 C2 保留输入储能、滤波。
- L1 为 SRN6028C-3R9M，3.9 µH，额定电流 3.3 A、典型饱和电流 3.9 A。按连续导通、标称 1.1 MHz、最大假定输入 8.4 V 计算，理想占空比 D ≈ 3.3 / 8.4 = 39.3%。纹波峰峰值 ΔI ≈ (8.4 − 3.3) × D / (3.9 µH × 1.1 MHz) = 0.47 A。按芯片 2 A 负载估算峰值 2 + ΔI / 2 ≈ 2.23 A。3.3 A 高于手册建议的 2 × 1.35 = 2.70 A。此处 2 A 用于核算降压器，与整板允许的电池电流和实测负载不同。
- C7–C9 各 100 nF，分别靠近三个 VDD，C10 为 4.7 µF，C11/C12 为 VDDA 的 100 nF 和 1 µF，C13 旁路芯片 VBAT。布板时 C17/C18 紧靠 U3 的 VM，C19/C20 紧靠 VCC。R9 下拉 STBY，上电待机。

### 时钟和复位

Y1 仍为 X49SM8MSD2SC，8 MHz、标称负载 20 pF。等效负载约为 C14 × C15 / (C14 + C15) + 杂散电容。两颗 20 pF 串联贡献 10 pF，沿用旧版 5 pF 杂散假设，合计约 **15 pF**，低于晶体标称值。按要求保留 20 pF，布板后需实测起振和频偏。R5 × C16 = 10 kΩ × 100 nF = 1 ms，为外部 RC 时间常数。BOOT0、BOOT1 保持下拉。

## 引脚核查与固件配置

| 功能 | 引脚和资源 | 接口顺序，自 1 脚起 |
| --- | --- | --- |
| 编码器 A | PA0/PA1，TIM2 CH1/CH2 | J8 · 3V3、EA_A、EA_B、GND |
| 编码器 B | PB6/PB7，TIM4 CH1/CH2 | J9 · 3V3、EB_A、EB_B、GND |
| 电机 PWM | PA6/PA7，TIM3 CH1/CH2 | 两路独立占空比，共用 PWM 频率 |
| 方向与待机 | PB12–PB15、PB10 | J2 · AO1、AO2。J3 · BO1、BO2 |
| I²C1 | PB8/PB9，开漏 | J6 · 3V3、SCL、SDA、GND |
| 模拟输入或 GPIO | ADC1 IN4/5/8/9 | J7 · 3V3、PA4、PA5、PB0、PB1、GND |
| USART1 | PA9/PA10 | J5 · GND、TX、RX |
| SWD | PA13/PA14 | J4 · 3V3、SWDIO、SWCLK、GND |

启用 AFIO 时钟，在 AFIO_MAPR 中设置 I2C1_REMAP = 1，即让 I²C1 使用 PB8/PB9。TIM2、TIM3、TIM4、USART1 保持默认映射。TIM2、TIM4 分别使用编码器模式，原 PA2/PA3 是 TIM2 CH3/CH4，无法作为独立的第二个计数器。J7 的引脚作 ADC 时设为模拟输入，不同时配置为数字输出。上述分配无引脚冲突。

## 验证范围

关闭并重开 R2 后，原生 sch_Drc.check 严格模式通过，0 错误、0 警告。对照旧网表加本次修改，176 个连接脚逐脚一致，12 个未用脚有未连接标记。检查 41 个网络及全部 52 个元件的封装焊盘编号，原生包完整。未做 PCB、样板上电、实际编码器计数、电机堵转及制动回馈测试，也未将最终导出的本地包再次导入。电池和电机按设计假设处理。

- [原生回读](checks/readback.json) 和 [原始 BOM](checks/BOM-native.csv) 为验证快照。运行 python scripts/verify.py 可离线复查并生成表格。
- scripts/layout.py 从上级四页版的 checks/readback.json 派生本版规格。scripts/native.js 汇总实际编辑逻辑，使用 CLI invoke --code-file，参数 project、page、action、spec 分别为工程 ID、图页 ID、动作和 checks/spec.json 的内容。audit 在 R2 实际运行通过。place、wire、format 供独立副本的空白合并页复用，汇总后未再从头生成另一份工程。仅在独立副本完成合并，避免原图页重复位号。

## 厂商资料

[Diodes DS41326 图 21、表 2](https://www.diodes.com/assets/Datasheets/AP63200-AP63201-AP63203-AP63205.pdf) · [Bourns SRN6028C](https://www.bourns.com/docs/product-datasheets/SRN6028C.pdf) · [STM32F103x8/xB 引脚表](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf) · [ST RM0008](https://www.st.com/resource/en/reference_manual/rm0008-stm32f101xx-stm32f102xx-stm32f103xx-stm32f105xx-and-stm32f107xx-advanced-armbased-32bit-mcus-stmicroelectronics.pdf) · [东芝 TB6612FNG](https://toshiba.semicon-storage.com/info/docget.jsp?did=10660&prodName=TB6612FNG)
