# 南方 Project · 双人 2048

**[打开网页版，立即对弈](https://hjhpku.github.io/nanhouproject.2048/)**　·　[2020 年项目报告](docs/F19-Uniform-2020.pdf)　·　[Zero 训练报告](docs/Zero-Training.md)　·　[新旧对战分析](docs/Duel2048-Strategy.pdf)

北京大学 2020 年课程项目 `nanhouproject.2048`。在一张 4×8 棋盘上，两名玩家轮流落子、移动和合并。把新棋子放进对方半场可以堵住对手，但这枚棋子归对方所有。500 回合结束后，从最高等级开始逐级比较棋子数量。

这个仓库保留了两条路线。**2020 版**用手写估值、候选落点筛选和 Alpha-Beta 剪枝。**Zero** 从随机权重自博弈训练，在 CPU 上用价值网络配合最多三个操作阶段的对抗搜索。两者都能离线运行。

[游戏规则](zero/RULES.md) · [2020 最终版](legacy/champion.py) · [Zero 第 500 代权重](zero/artifacts/models/zero-v100/final.npz) · [四页策略报告](docs/Duel2048-Strategy.pdf) · [离线复盘包](docs/replay.zip)

## 先玩一局

[网页版](https://hjhpku.github.io/nanhouproject.2048/)可挑战 Zero 或 2020 版，也能双人同屏、观看 AI 自动对弈。支持方向键、WASD、触屏滑动、悔棋和本机续局。下载 [单文件版](https://github.com/hjhpku/nanhouproject.2048/raw/refs/heads/master/web/index.html) 后可离线打开。模型随页面在本机运行。

### Python 桌面版

使用 Python 3.10 或更高版本。在仓库根目录运行以下命令，预训练权重已经随仓库提供。

```bash
python -m pip install -r requirements.txt
python -B zero/tools/play.py
```

图形界面需要 Tkinter。Windows 也可以双击 [zero/Play.cmd](zero/Play.cmd)。点击标有 `+` 的空格落子，用方向键移动，`R` 重新开局，`X` 交换先后手。没有桌面环境时可运行 `python -B zero/tools/play.py --demo` 查看一局自动对战。

## 查看源码与工具

| 目录 | 内容 |
| --- | --- |
| [web/](web/README.md) | 网页游戏、两代 AI 的 JavaScript 移植与离线构建工具 |
| [legacy/](legacy/README.md) | 原仓库五个早期版本、后续迭代、2020 年 6 月 1 日定稿和历史离线工具 |
| [zero/](zero/README.md) | 自博弈训练、C++ 模拟器、三代权重、NumPy 推理、人机对战、测试与训练曲线 |
| [arena/](arena/README.md) | 两代 AI 换边赛、双裁判校验、中盘交接实验、离线复盘生成器及本次评测数据 |
| [docs/](docs/README.md) | 2020 年项目报告、Zero 训练报告、四页对战分析、全局统计图和 128 局复盘 |

原仓库根目录的五份 `player v_*.py` 已原样移到 [legacy/early/](legacy/early/)。历史版本沿用当年的接口。对战工具默认加载 [legacy/champion.py](legacy/champion.py) 与 Zero 第 500 代。

## 跑一次换边赛

从仓库根目录启动。以下命令各执行一次，一条随机序列分别交换先后手，共两局。第二条命令会生成本次对战的统计和复盘页面。再次运行时请用新的输出目录。

```bash
python -B arena/match.py arena/local-demo --pairs 1 --workers 1
python -B arena/analyze.py arena/local-demo
```

只想看已有比赛时，下载 [离线复盘包](docs/replay.zip)，解压后用浏览器打开 `replay.html`。可切换种子、交换先后手、逐个操作查看盘面。无需 Python 或服务器。

## 新旧对战结果

Zero 在单张 V100 上用时 3,179.39 秒，完成 500 代、512,000 局自博弈。训练没有使用旧版代码、历史棋谱或外部权重。以下比赛在训练结束、模型冻结后用 CPU 进行。每组 64 条随机序列，各换边一次，每方每局累计限时 5 秒，包含初始化。

| 我方策略 | 对全程 Zero | 对全程 2020 版 |
| --- | ---: | ---: |
| 全程 Zero | 未测 | 87 胜 41 负（67.97%） |
| 旧版先下 150 回合，再由 Zero 接手 | 63 胜 65 负（49.22%） | 78 胜 50 负（60.94%） |
| 旧版先下 250 回合，再由 Zero 接手 | 53 胜 75 负（41.41%） | 93 胜 35 负（72.66%） |

对阵旧版时，晚接手比全程 Zero 多赢 6 局。胜率差的配对 95% 区间为 −6.25 至 16.41 个百分点，尚不能确认换人有优势。早接手对旧版的一局由旧版超时判负，其余 639 局正常结束。不同电脑上的计时会影响搜索深度，重跑可能得到不同走法。

[原始 128 局](arena/paired/results.csv) · [交接实验 512 局](arena/switch-paired/results.csv) · [复核方法](docs/README.md)

![128 局领先变化、空位、落子、行动能力与终局面值分析](docs/system-analysis.png)
