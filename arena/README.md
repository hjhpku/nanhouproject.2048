# Duel 2048 Arena

这里的工具评测两个冻结选手：Zero 第 500 代（gain、搜索深度上限为 3）和 2020 年最终版。每个种子生成同一条公开序列，再交换先后手各打一局。接手实验的组合方先用旧版 150 或 250 回合，从第 151 或 251 回合开始改用 Zero，保留棋盘、座位、序列与剩余时间。每个交接点分别对阵全程 Zero 和全程旧版。

## 复盘归档

在仓库根目录运行。使用 Python 3.10 或更新版本及 NumPy，原实验使用 Python 3.12.6 和 NumPy 2.1.1。

```sh
python -B arena/analyze.py arena/paired --out arena/review
python -B arena/switch_summary.py arena/switch-paired --baseline arena/paired --out arena/review-switch
```

- [对战归档](paired/)和[接手归档](switch-paired/)保留原始 `spec.json`、逐局记录和汇总。两种分析工具都可读取目录内的逐局 JSON，或读取 `games.zip` 内同名的记录。
- `analyze.py` 逐步重放，核对终盘和赛果，输出 `summary.json`、`results.csv` 和 `replay.html`。浏览器直接打开生成的 `replay.html` 即可逐步查看、跳到终局或切换同一种子下的先后手。页面所需数据已内嵌。
- `switch_summary.py` 核对接手盘面、终盘、用时与赛果，按种子块计算胜率、区间和配对差异。基线必须包含相同种子。默认要求 `spec.json` 中的全部种子块，`--current` 只分析齐备的种子块并生成 `partial.json`。
- 两个分析脚本默认把输出写入输入目录。复核随仓库发布的归档时可使用上例的 `--out` 保留原汇总。运行时请保留 Python 默认的断言检查。

## 重新实战

下列命令用一个种子做小规模复跑，生成两个新目录。对战为两局，接手实验为八局。省略 `--pairs` 和 `--workers` 时分别默认为 64 组和 4 个进程。两种实验的 `--start` 默认都是归档使用的首个种子，指定其他种子做配对比较时应在两个命令里同时调整。输出目录必须尚未创建，其父目录须已存在。

```sh
python -B arena/match.py arena/repeat --pairs 1 --workers 1
python -B arena/crossover.py arena/repeat-switch --pairs 1 --workers 1
python -B arena/analyze.py arena/repeat
python -B arena/switch_summary.py arena/repeat-switch --baseline arena/repeat
```

- 每个选手每局有 5 秒累计墙钟时间。计入选手初始化、模型和特征表加载、所有决策及跳过时的调用。组合方共用一只时钟，交接时 Zero 的初始化也计入。裁判、棋盘复制和进程导入另计。按调用返回时的用时判负，进程内未设置强制中止或内存限制。
- 每局逐步比对两套裁判。选手按剩余时间调整搜索，换硬件或并发设置后，落子、用时和赛果都可能变化。固定记录复核只运行规则引擎和统计程序。
- [official.py](official.py) 是 2020 年赛事框架精简裁判的原样存档，来源为 2026-12-27 Arena 实验冻结的 `frozen/official.py`。SHA-256 为 `61785ae5bae770abe33d2bce975bdb3859a7542f748aad42f9d4c58d96ed606b`。对局绑定仓库内的 [2020 最终版](../legacy/champion.py)、[Zero 源码](../zero/src/) 与 [第 500 代模型](../zero/artifacts/models/zero-v100/final.npz)。[shared.py](shared.py) 集中提供六个冻结文件的路径和哈希校验。
