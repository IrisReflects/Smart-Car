# MiniCar R2 · 双面丝印验收

已直接保存至嘉立创 EDA 专业版 R2 单页工程 PCB1。保持板框、器件位置、角度、走线、过孔和铺铜不变，等待人工验收。

[可编辑工程](MiniCar-R2.epro) · [修改前备份](MiniCar-R2-before.epro) · [正面图](top.png) · [背面图](bottom.png) · [逐针定义](pinout.csv) · [原生 DRC 与飞线](checks/native.json) · [比对与间距](checks/verified.json)

## 接线速查

下表从元件面看，按实物从左到右排列，J7 从上到下。背面图为左右翻板后从焊接面看到的方向。

|接口|标注|正面针序|第 1 脚|
|---|---|---|---|
|J1|BAT|+、−|左，+ 接 VBAT，− 接 GND|
|J2|MOT A|AO2、AO1|右|
|J3|MOT B|BO1、BO2|左|
|J4|SWD|3V3、DIO、CLK、GND|左|
|J5|UART|RX、TX、GND|右|
|J6|I2C|GND、SDA、SCL、3V3|右|
|J7|ADC|GND、PB1、PB0、PA5、PA4、3V3|下|
|J8|ENC A|3V3、A、B、GND|左|
|J9|ENC B|3V3、A、B、GND|左|

- J4 的 DIO 是 SWDIO，CLK 是 SWCLK，3V3 是板载电压参考。J5 的 RX、TX 从主控侧命名，串口为 3.3 V 电平。
- 电机端标实际驱动输出编号，正反转时两端极性会互换。编码器接口的 A、B 表示两相输入。
- TP1–TP4 分别标注 VBAT、VM、3V3 和 GND。SW1 旁的 RST 表示复位，D1 的 PWR 表示电源，D2 的 USER 表示用户灯。

## 检查记录

- 52 个元件位号均保留为器件属性，正面统一水平阅读。新增 47 项正面和 40 项背面文字。31 个引脚的标注分别按焊盘位置和网络回读。
- 用保存后的原生丝印和阻焊开口图层检查文字外接框。距开口最小约 0.29 mm，文字之间最小约 0.35 mm，距封装原有丝印最小约 0.22 mm。正背面预览按导出图层绘制，板色仅供识别。
- 逐项比对 PCB 源记录，仅位号属性与新增文字发生变化。原有 423 段线、63 个过孔、两层铺铜及全部填充记录均保持一致。原理图除导出时自动更新的图框标识外一致。
- 保存后原生 DRC 0 项、飞线 0 条。checks/layers 仅含验收所用的正背面丝印及阻焊层。可用 Python、Shapely 2 和 Pillow 运行 `python -B scripts/silkverify.py` 复核存档并生成预览。

