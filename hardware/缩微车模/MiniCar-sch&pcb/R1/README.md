# 缩微智能车主控驱动一体板

在嘉立创 EDA 专业版个人空间打开「缩微智能车主控驱动一体板」，或导入 [MiniCar.epro](MiniCar.epro)。选择 **MiniCar → MiniCar_Main**。客户端自动建立的 Board1 是空白模板，未布板。工程包包含符号、器件属性与封装，无需 KiCad 库。四页按接口、电源、主控、驱动排列，同名网络跨页相连。

[四页原理图](MiniCar.pdf) · [BOM](BOM.csv) · [主控引脚](MCU.csv) · [全部引脚](checks/pins.csv) · [检查结果](checks/ERC.json)

## 电源与控制

- 假设两节串联锂电池，标称 7.4 V、满电 8.4 V。J1 的 1 脚接 VBAT 正极，2 脚接地。VBAT 经 F1 2 A 快断保险丝至 Q1 漏极，源极输出 VM，栅极由 10 kΩ 拉到地。正接时体二极管先导通，随后 P 沟道 MOS 管导通，电流可双向流动。反接时体二极管截止，栅源间无开启电压。只考虑单电池供电。电池保护板断开或满电拒收回馈时，VM 仍可能上升，100 µF 电容不能保证限压。未设计充电功能。
- VM 一路给 U3，一路进 U1。AP63203 输入范围 3.8–32 V。按 DS41326 图 21、表 2，EN 接 VM，FB 接 3V3，C3 为 10 µF，C4 为 BST 到 SW 的 100 nF，L1 为 3.9 µH，C5/C6 各 22 µF。L1 典型额定 3.3 A、饱和 3.9 A。按 8.4 V、1.1 MHz、2 A 估计峰值约 2.23 A。布局时缩小输入和开关回路，FB 从输出电容正端取样。D1 指示逻辑电源。TP1–4 使用单针通孔焊盘，默认不装顶针。
- U2 的三组 VDD 各配 100 nF，另有 4.7 µF。VDDA 配 100 nF 和 1 µF，芯片 VBAT 脚接 3V3 并配 100 nF，所有地脚共地。8 MHz 晶体负载 20 pF，假设杂散 5 pF，两侧各 30 pF。NRST 由 10 kΩ 上拉、100 nF 滤波，SW1 按下复位。BOOT0 和 PB2 各 10 kΩ 下拉，默认从 Flash 启动。PC13 低电平点亮 D2。
- 两台低功率有刷电机分别接 J2、J3。U3 的 13、14、24 接 VM，20 接 3V3，3、4、9、10、18 接地。1/2、5/6、7/8、11/12 各自并联。两路电源各配 10 µF 和 100 nF。控制输入有内部约 200 kΩ 下拉，STBY 另加 10 kΩ 下拉。3.3 V 时输入高电平门限为 2.31 V，STM32 在轻负载下可满足。PA6/PA7 使用 TIM3 默认 CH1/CH2，独立占空比、共用频率。先设方向与 PWM，再拉高 PB10。使能且 PWM 高时，IN1/IN2 为 10 和 01 时换向，11 短路制动，00 高阻停止。STBY 低时待机。
- J4 按 1–5 为 3V3 参考、SWDIO、SWCLK、NRST、GND。板由 J1 供电，调试器必须使用电压检测输入，不接其电源输出。J5 为地、TX、RX，使用 3.3 V TTL，交叉接收发。J6 的 PB6/PB7 各有 4.7 kΩ 上拉。J7 引出 PA4、PA5、PB0、PB1。J8/J9 预留 3.3 V 推挽编码器，A 用 TIM2，B 用 PA2/PA3 中断计数。无引脚重映射。

## 检查与复用

2026-12-17 使用 D:/lceda-pro/lceda-pro.exe 4.1.123.e61f456f 内置 CLI，在线模式。官方 Skill 安装至 ~/.codex/skills/easyeda-cli，来源版本 0bbcd31。doctor 连接和版本匹配。独立 CLI-Verify-20261217-2245 图页放置、保存、关闭再读取 R1，10 kΩ，C25804，R0603。正式工程另建，未操作已有工程。

关闭重开正式图页后运行原生原理图规则检查，严格模式通过，错误和警告均为零。177 个引脚与设计表一致，另 12 个均有未连接标记。复查 52 个位号、41 个网络、167 组导线和封装焊盘编号。原生数据见 [回读记录](checks/readback.json) 和 [原始 BOM](checks/BOM-native.csv)（UTF-16，制表符分隔）。BOM.csv 为 UTF-8，含装配备注。

- python scripts/verify.py 离线核对交付快照并重建表格。修改电路后需重新导出，旧快照无法证明新设计。
- scripts/native.js 汇总本次实际使用的放置、布线、注释与检查逻辑，已按修正后的坐标整理。用 lceda-pro invoke --session 会话ID --code-file scripts/native.js --args 传入 JSON 对象，字段 project 为工程 UUID，pages 按四页顺序列出 UUID，action 依次使用 place、wire、notes、audit。仅在另建的四张空图页重建，原工程脚本只允许 audit。脚本整理后通过语法检查，未重新全量生成第二份正式工程。
- 未做 PCB、制板、实测或对本地副本二次导入。双层板布局前确认车模尺寸、电池极性和回馈能力、电机额定电压与堵转电流，按启动浪涌复核 F1、Q1 和驱动散热。核对采购件尺寸、陶瓷电容直流偏压下有效容量。样板检查晶振起振、复位、供电纹波和制动时 VM 峰值。2S、电机和负载数据均为设计假设。

## 参考资料

查阅 [OyeYom 项目](https://github.com/OyeYom/pcb-robot-car-combined) 的设计 PDF、schematic-mcu 和 schematic-motor。保留 F103 与双桥结构，将参考驱动图的 5 V 逻辑改为 3.3 V，增加电池保护、独立降压、受控待机及接口，补齐模拟电源、后备域去耦，省略低速晶振和 USB。

- [ST 数据手册](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf) · [AN2586](https://www.st.com/resource/en/application_note/an2586-getting-started-with-stm32f10xxx-hardware-development-stmicroelectronics.pdf)
- [Toshiba TB6612FNG 引脚及第 7 页典型应用](https://toshiba.semicon-storage.com/info/docget.jsp?did=10660&prodName=TB6612FNG)
- [Diodes AP63203](https://www.diodes.com/assets/Datasheets/AP63200-AP63201-AP63203-AP63205.pdf) · [Bourns SRN6028C](https://www.bourns.com/docs/product-datasheets/SRN6028C.pdf)
- [官方 Skill](https://github.com/easyeda/easyeda-cli-skill) · [命令行客户端](https://prodocs.lceda.cn/cn/api/guide/cli.html) · [AI 操作指南](https://prodocs.lceda.cn/docs/cli-for-ai.md) · 当前客户端 doc api 的 SYS_FileManager.getProjectFile、SCH_ManufactureData 和 SCH_Drc 接口。
