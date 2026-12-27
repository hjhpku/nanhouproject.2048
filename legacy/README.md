# 2020 年项目档案

这份档案记录了北大地空数据结构与算法课程对战 2048 项目从早期选手到竞赛定稿的迭代过程。

- [`early/`](early/) 保存原仓库已有的 v0、v1.0、v1.1、v2.0 和 v2.2，沿用原文件名。
- [`versions/`](versions/) 保存从队伍本地归档 `nanhouproject.rar` 选出的七个后续快照。仅调整文件名，源文件字节保持原样。
- [`champion.py`](champion.py) 是 2020 年 6 月 1 日队伍定稿 `最终版.py`，与归档中该文件及现代复赛冻结副本字节一致。SHA-256 为 `25823d75b2b4d50b406e449f76111f1b9fbdf691ae8611dd6b920437bb8e9b7e`。服务器提交件的确切版本未经核实。

| 快照 | 阅读线索 |
| --- | --- |
| [v2.7](versions/player_v2_7.py) | 2.x 后期的棋盘表示与搜索 |
| [v3.1](versions/player_v3_1.py) | 3.x 早期 `Player` 和 `MyChessboard` 的实现 |
| [v3.5](versions/player_v3_5.py) | 专用移子路径与独立的盘面评分函数 |
| [v3.9](versions/player_v3_9.py) | 对立局面识别和落子候选筛选 |
| [v4.1](versions/player_v4_1.py) | 自适应分配搜索用时与内联优化 |
| [v4.2](versions/player_v4_2.py) | 归档标注的尾盘判断版本 |
| [v5.0](versions/player_v5_0.py) | 5.x 版的时间管理机制 |

历史选手以 Python 3 源码保存，按照当年竞赛的 `Player(isFirst, array)` 和 `output(currentRound, board, mode)` 接口工作。更早的快照以对应源文件内的接口为准。现代复赛入口见 [`arena/`](../arena/)。

## 离线工具

- [`tools/round_robin.py`](tools/round_robin.py) 源自 `tools/养蛊程序1.2_混战版本.py`，为每对本地选手轮换先后手并生成统计和逐局文本。入口改为接受本地目录和参数。运行时需要自行提供兼容的 2020 离线赛制 `Platform`（`_plat.py` 或 `plat.py`）及 `constants.py`，并把框架目录加入 `PYTHONPATH`。将可信的选手模块放入一个专用目录后运行。
- [`tools/analyze_matches.py`](tools/analyze_matches.py) 源自 `tools/analyser1.3_混战版本.py`，读取旧离线工具输出的逐局文本，分别计算先手与后手胜率。入口改为一次性读取指定目录，支持输入编码，默认使用 UTF-8。逐局图表由 `--plot` 打开，需要 Matplotlib。工具保留了原棋盘和散点函数辅助代码。固定路径、平台日志入口、参数试验片段及定时循环已移除。

```bash
python legacy/tools/round_robin.py PLAYERS RESULTS --repeat 1
python legacy/tools/analyze_matches.py MATCH_LOG_DIRECTORY
```

`MATCH_LOG_DIRECTORY` 是 `RESULTS` 下本次运行生成的时间戳目录。旧离线工具按运行机器的文本编码写日志。遇到 GBK 文件时，分析命令可加 `--encoding gbk`。
