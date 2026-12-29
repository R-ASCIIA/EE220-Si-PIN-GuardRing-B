# 硅 PIN 二极管保护环仿真复现

EE220 · 成员 B · 第十八轮 · Silvaco ATLAS 5.26.1.R 与 ATHENA

[阅读误差与机制分析报告](docs/report.md) · [查看逐点结果](data/results.csv) · [查看原论文](https://doi.org/10.1049/cds2.12120)

**无环耐压偏差为 +0.39%。单环和双环的耐压仍低于论文。** 图 14 未重现远距离平台，图 15 未重现 40 μm 附近的峰值，图 16 的三个采样点支持双环间距影响较小。以下曲线仅连接已完成的点。

![第十八轮仿真和论文的三图对照](figures/comparison.png)

|目标|论文参考值|实算值|实算减论文|
|---|---:|---:|---:|
|无环|498.57 V|500.53 V|+1.96 V|
|[图 14](figures/Fig14.png) · 首环净距 60 μm，宽 10 μm|约 680–690 V|558.02 V|约 −132 至 −122 V|
|[图 15](figures/Fig15.png) · 首环净距 60 μm，宽 40 μm|718.18 V|581.41 V|−136.77 V|
|[图 16](figures/Fig16.png) · 两环宽 40 μm，净距 50 μm|722 V|581.99 V|−140.01 V|

表中有环点采用向外延伸金属的浮环。图 14 的论文平台为读图范围。场板和界面电荷等参数是复现假设。报告另列纯扩散环和异常点。仓库共含 19 个合格算例，其中无环 1 个，图 14 两组共 10 个，图 15 有 5 个，图 16 有 3 个。

## 从已有数据复算

在仓库根目录运行以下命令。第一步计算误差只用 Python 标准库，画图和生成输入需要额外依赖。测试环境为 Windows 和 Python 3.12。

~~~powershell
python analyze.py
python -m pip install -r requirements.txt
python plot.py
~~~

默认绘图字体为微软雅黑，其他环境可将环境变量 PIN_FONT 设为本机已安装的中文字体。可直接阅读 [逐组误差](data/errors.csv)、[19 组输入参数](data/cases.csv)、[1,217 个扫压点](data/iv.csv) 和 [论文参考值](data/paper.csv)。

## 生成或运行 ATLAS 输入

N000 为无环。K 与 L 的数字为首环净距，分别带外伸金属和仅有扩散环。W 为首环宽度，S 为双环净距。尺寸均用 μm。K、W、S 均使用浮环金属。生成器仅接受已归档编号。

~~~powershell
python simulate.py N000 K060 W040 S050 --out prepared
~~~

每个目录包含 DeckBuild 输入 case.in、命令行输入 run.atl 和二维硼掺杂 boron.dat。将参数换成 all 可生成全部 19 组。使用不同输出目录可防止覆盖。下面的命令需要已授权的 Silvaco ATLAS。若程序未加入 PATH，用 --atlas 指定可执行文件路径。

~~~powershell
python simulate.py W040 --solve --out runs
python analyze.py --runs runs
~~~

新结果写入指定目录，归档表格保持不变。再分析时只选择已完成的目录。程序从零偏开始求解。原先从 450 V 重启的四点保留了对应的 *_restart.in 供核对，直接复跑请选普通 .in 文件。

## 文件说明

- [decks](decks) 保存 19 个从零偏起算的输入和 4 个重启输入。[simulate.py](simulate.py) 根据器件几何重建网格、浮环电极和掺杂。
- [model/edge.in](model/edge.in) 是 ATHENA 边缘注入和退火输入。[model/boron_profile.npz](model/boron_profile.npz) 保存提取的横纵坐标及受主浓度常用对数。复算可直接使用这一数组。[model/template.in](model/template.in) 提供无环网格和材料参数。
- [data/geometry.csv](data/geometry.csv) 记录结构中采样的 P 区边界、峰值和结深。[data/last_peak.csv](data/last_peak.csv) 是限流末态的碰撞电离产生率峰值位置。两者由原结构文件提取，独立于阈值插值。
- [analyze.py](analyze.py) 复算阈值、端电流平衡和误差。[plot.py](plot.py) 重建三张图和总图。归档保留用于分析的数值，省略 Silvaco 程序、原始控制台日志、大型结构文件和未完成扫描。

参考论文为 Rezaei、Dehghan Nayeri 和 Rezaeian 的 *A novel design of a silicon PIN diode for increasing the breakdown voltage*（2022）。项目起点为[成员 A 的模型交接仓库](https://github.com/Fanch945/EE220-PIN-GuardRing-Handover)。本仓库记录成员 B 的几何扫描与偏差分析。
