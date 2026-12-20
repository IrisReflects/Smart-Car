# SolidWorks 原生建模验证 · 2026-12-18

**第二阶段**　[车模设计说明](Car/README.md) · [底盘传动](Car/MiniCar/MC_Drive.SLDASM) · [带 PCB 占位板整车](Car/MiniCar/MC_Car.SLDASM)

[打开测试板](output/TestPlate.SLDPRT) · [STEP](output/TestPlate.step) · [STL](output/TestPlate.stl) · [原生视图截图](output/TestPlate.png) · [车模资料分析](车模分析.md)

## 实测结果

本机 Windows x64，SolidWorks Design Premium 2026 SP0.0，程序 34.0.0.5070，接口返回 34.0.0。初查未运行。COM 是 Windows 让外部程序操作桌面软件的通道。PowerShell 直接读取接口失败，错误 0x8002802B。C# 使用安装目录自带的 SolidWorks.Interop.sldworks.dll 成功启动并连接，后续可接管已运行实例。Python 3.11.9 原环境缺 pywin32，VBA 与 build123d 未实测。没有手动修改注册表、安装配置、安全选项或默认模板。

| 路线 | 已验证 | 用途 |
|---|---|---|
| C# + SolidWorks 原生接口 | 新建、尺寸驱动、拉伸、圆角、切除、保存、关闭重开、改尺寸重建、截图、导出 | 主路线。参数和历史特征保存在零件内 |
| CadQuery 2.8.0 → STEP → SolidWorks | 独立生成[对照件](output/Comparison.step)，导入后是一个 MBimport 特征。对两份 STEP 分别与 CadQuery 实体做双向相减，差异体积均为 0 mm³ | 通用交换和独立比对。若改用 build123d 也需另行验证其具体环境和导出结果 |
| STL | SolidWorks 加载成功。独立读取 796 个三角面，边双向闭合，外形、4 个孔圈和体积通过 | 网格备份，坐标和精度见下 |

## 打开与修改

双击 TestPlate.SLDPRT，在左侧展开 Base 和 ThroughHoles 查看两个草图。在「工具 → 方程式」修改全局变量，按 Ctrl+B 重建。尺寸单位 mm，六个变量依次对应 PlateLength 长、PlateWidth 宽、Thickness 厚、Bore 孔径、Margin 孔中心边距、CornerRadius 圆角半径。脚本读取 [plate.txt](plate.txt)，传给几何接口前转换成米。文件内修改不会自动回写参数表。

- Outline 为原点居中的矩形，Base 拉伸 3，Corners 选四条厚度方向的边做 R3。HoleLayout 用中心构造矩形定位四个等径圆，ThroughHoles 贯穿切除。两张草图的约束状态均为 3（完全定义）。6 个变量控制 7 条尺寸方程。
- [原生生成与重开](logs/20261218-224553-build.txt)显示单一实体，X 为 −30 至 30，Y 为 −20 至 20，Z 为 0 至 3。四孔坐标 (±25, ±15)，直径 3.2，孔距 50 × 30。四角圆心 (±27, ±17)。根据圆柱面半径、位置、轴向及面积复核。体积实测与解析值均为 7080.313275 mm³。保存和重开均 0 错误、0 警告。
- [改尺寸测试](logs/20261218-224614-edit.txt)仅在临时副本将板长改到 64，孔中心横坐标变为 ±27，边距维持 5。交付件仍为 60。
- [STEP 回读](logs/20261218-224618-step.txt)时 LoadFile4 直接打开报错 1。读到的默认模板 零件.prtdot 不存在，实际模板是 gb_part.prtdot。无法仅凭错误码确认唯一原因。脚本自动新建国标零件并调用 InsertImportedFeature，导入状态 0，尺寸和体积复核通过。部分孔壁被拆成两个半圆柱，按同一轴线累计面积。可用下方 step 命令复核，无需改软件选项。[对照件导入](logs/20261218-224728-cq.txt) · [独立布尔比对](logs/compare.txt)
- [STL 回读](logs/20261218-224623-stl.txt)及[网格检查](logs/stl-mesh.txt)通过。本机导出将网格平移 (+30,+20,0)，原点在底面外接矩形左下角。对齐原生坐标应减去该偏移。STL 按 mm 解读，体积 7080.418689 mm³，圆弧由短线近似。以上为数字模型验证，未验证制造公差、加工或打印。

## 复现

在本目录用 PowerShell 执行。先关闭同名测试件。默认输出已存在时生成器拒绝覆盖，重跑请换新目录。可用 -Install 和 -Template 指定其他安装路径和零件模板。脚本以 .NET Framework 自带编译器编译 [Plate.cs](Plate.cs)，临时程序和依赖放在系统临时目录 IrisCarSW26，逐次日志存入 [logs](logs/)。[Probe.cs](Probe.cs) 只供查看初始连接测试。

~~~powershell
./run.ps1 -OutDir run02
./run.ps1 -OutDir run02 -Mode check
./run.ps1 -OutDir run02 -Mode edit
./run.ps1 -OutDir run02 -Mode step
./run.ps1 -OutDir run02 -Mode stl
python check_stl.py run02
~~~

build 已包含重开检查，check 可独立复查。edit 在临时副本上测试长度增加 4。自动标注顺序与当前模板有关，程序会检查尺寸顺序、完全定义状态和几何，不匹配时停止。参数范围按当前四孔板设计，要求边距不小于圆角、孔不相交、板厚为正。

可选对照测试使用本次独立 Python 环境，若临时环境已清理，可重新执行前两行。

~~~powershell
$py = "$env:TEMP\IrisCarSW26\venv\Scripts\python.exe"
if (!(Test-Path $py)) { python -m venv "$env:TEMP\IrisCarSW26\venv"; & $py -m pip install cadquery==2.8.0 }
& $py compare.py run02
./run.ps1 -OutDir run02 -Mode cq
~~~

[执行日志](logs/)保留早期编译、欠定义、导入和坐标检查失败记录。以本页所链最终日志为准。脚本没有自动生成车模或装配体。

