# 项目报告与对战复盘

- [F19 Uniform 组 · 数据结构与算法课程实习作业报告](F19-Uniform-2020.pdf)（2020 年 6 月 9 日，19 页）。取自原项目归档的 `F19-Uniform/F19-Uniform/F19-Uniform.pdf`，原文和署名保留。内容包括算法、程序结构、比赛与典型战局、团队分工和总结。
- [Zero 自博弈训练与独立评测](Zero-Training.md)。包括单张 V100 从零训练、模型选型、独立评测和复现方式。
- [双人 2048 在线对弈](https://hjhpku.github.io/nanhouproject.2048/) · [网页端实现说明](../web/README.md)

## 实战资料

[策略总结 PDF](Duel2048-Strategy.pdf) · [128 局全局分析图](system-analysis.png) · [离线复盘包](replay.zip)

解压后用浏览器打开 `replay.html`。页面内含原始 128 局的逐步盘面，可切换同一序列的先后手。中盘交接实验的 512 局单独统计。

## 评测口径

两套程序和权重均已冻结。64 条公开序列分别交换先后手。每局 500 回合，每方限时 5 秒，计入初始化和策略调用，裁判及复制棋盘另计。限时按调用返回后的累计墙钟判断。组合方先用旧版下完 150 或 250 回合，随后切换为 Zero，两次初始化与全部决策共用一份时间。每场独立对战，搜索会按剩余时间调整深度，同一序列可能产生不同走法。

| 记录 | 逐局统计 | 汇总 | 动作包 | 实验参数 |
| --- | --- | --- | --- | --- |
| 新旧版换边 128 局 | [CSV](../arena/paired/results.csv) | [JSON](../arena/paired/summary.json) | [ZIP](../arena/paired/games.zip) | [配置](../arena/paired/spec.json) |
| 中盘接手 512 局 | [CSV](../arena/switch-paired/results.csv) | [JSON](../arena/switch-paired/summary.json) | [ZIP](../arena/switch-paired/games.zip) | [配置](../arena/switch-paired/spec.json) |

胜负从 Zero 或组合方视角记录，1 表示胜，0 表示和，-1 表示负。每条序列的两局一起抽样，胜率区间使用 50,000 次重抽样。全局图各时点的区间使用 5,000 次重抽样。每个区间只针对该项比较。棋子面值可用于分析得失，最终判胜按[规则](../zero/RULES.md)从高到低比较各等级数量。

原始对照全部走完。交接实验中，序列 973161038 的组合方先手，150 回合后接手，对面的全程旧版累计用时 5.0028682 秒，按规则判负。统计保留这局，报告同时给出排除它后的结果。

## 从存档复核

以下命令在仓库根目录运行。先安装 [CPU 依赖](../requirements.txt)，使用 Python 3.10+，保留默认断言。程序直接读取压缩包，复核动作、终盘和结果，无需重新调用 AI。

```bash
python -B arena/analyze.py arena/paired --out arena/local-recheck
python -B arena/switch_summary.py arena/switch-paired --out arena/local-switch-check
```

原始 `spec.json` 保存比赛当天的脚本哈希。仓库运行程序已调整目录布局，读取随仓库交付的归档时，程序核对原始参数文件、动作包以及六个裁判和选手输入的哈希。新比赛则记录本仓库所用程序的哈希。新开对局和查看复盘的方法见 [Arena 说明](../arena/README.md)。

## 重新绘图和排版

下列脚本专用于本次数据，会校验已发布的局数和关键数值。新比赛的通用分析请用上面的命令。

```bash
python -m pip install matplotlib reportlab
python -B arena/plot_system.py
python -B arena/strategy_stats.py
python -B arena/strategy_report.py
```

全局图输出到 `arena/paired/system-analysis.*`，PDF 输出到 `arena/output/pdf/`。PDF 默认使用 Windows 的微软雅黑和 Arial。其他系统可设置 `DUEL_FONT_R`、`DUEL_FONT_B`、`DUEL_FONT_N`、`DUEL_FONT_NB`，分别指定本机中文常规、中文粗体、数字常规与数字粗体 TrueType 字体路径。不同字体可能影响换行。绘图需要系统有可用的中文字体。
