# Duel 2048 Zero

Zero 是一个从随机权重开始、只用自博弈训练的 4×8 双人合并棋玩家。这里包含冻结权重、CPU 推理、人机对战、从零训练代码和可重复运行的评测。游戏规则和状态接口见 [RULES.md](RULES.md)。

## 运行与依赖

Python 3.10 或更高版本。CPU 推理和评测只依赖 NumPy。图形界面另需 Python 自带的 Tkinter，部分 Linux 发行版将其单独打包。以下命令在本目录执行。

```bash
python -m pip install numpy
python -I -B tools/play.py
python -I -B tools/play.py --demo --ai A --seed 742015
```

Windows 可双击 [Play.cmd](Play.cmd)。鼠标点击带 `+` 的空格落子，方向键移动，`R` 开新局，`X` 换边。`--demo` 让 Zero 与合法动作均匀随机玩家打一局，并打印终盘。

其他程序可从本目录导入 `src.duel` 和 `src.player.Player`。`Player()` 默认加载 [第 500 代权重](artifacts/models/zero-v100/final.npz)。`choose(state, remaining_seconds)` 接收参考裁判的 `State` 和本方剩余秒数，返回动作编号。

```python
from src.duel import new_game, step
from src.player import Player

state = new_game(742015)
state = step(state, Player().choose(state, remaining_seconds=5.0))
```

## 训练方法和结果

训练器用 C++ 枚举合法后继，双方用同一份指数滑动平均网络做带探索的一步自博弈。共享领地编码的 MLP 有 168,936 个参数。同时回归八个来自实际轨迹的目标，包括终局胜负、若干时距的面值差变化和空位差。更新使用 AdamW、最近三代回放和梯度裁剪。部署时用 NumPy 对叶子打分，组合网络输出及当前面值、空位特征，最多做三阶段极小极大搜索，按剩余时限及分支数调整深度。

交付模型在单张 V100 上训练，记录的总墙钟为 3,179.39 秒。500 代共完成 512,000 局自博弈、678,054,097 个未做终局填充的阶段和 165,296 次参数更新。第 500 代 `gain` 由开发赛选出。同为 `gain` 的第 500 和 454 代在开发赛中仅打成 97–95。

- [训练配置](configs/zero.json) · [逐代指标](analysis/zero-v100/learning.csv) · [开发赛汇总](analysis/zero-v100/development.csv) · [训练及评测证据](analysis/zero-v100/evidence.json)
- 最终权重 SHA-256 `beeea9a7fece6b37374b4b52137a38afb66e8340943969af4ad8d7e0fd16bc80`

![逐代训练误差、有效阶段和开发赛成绩](analysis/zero-v100/learning.svg)

### 从零训练

训练入口面向 Linux，需支持 OpenMP 的 GNU C++ 编译器和支持 CUDA 的 PyTorch。原训练使用 PyTorch 2.7.1、CUDA 12.6、NumPy 2.2.5。先在本机建立相容的 Python 环境，再选择一张可见 CUDA 卡和一个尚未存在的输出目录。

```bash
CUDA_VISIBLE_DEVICES=0 python -I -B src/train.py --seconds 3300 --output runs/zero-local
```

训练入口随机初始化权重，按配置从空盘生成全部训练样本。循环在预算内保存冻结快照并留出选型时间。计时从本地训练入口开始，代数和精确权重会随机器吞吐量和计时变化。发布版保留训练和选型算法，改用本地命令行管理单卡和输出目录。

训练输出包含 `final.npz`、`early.npz`、阶段快照和本次运行的指标。达到配置中的中期时间点时另存 `middle.npz`。`--smoke` 是临时目录内的 CPU 冒烟测试，会编译 C++，核对模拟器，并用新生成的小批样本检查反向传播和模型导出。此命令不使用 CUDA。

## 冻结评测

原独立评测对每个对手用 32 组公开序列，每组换边各打一局。192 局均走满 2,000 阶段且无故障。下列置信区间按公开序列配对重采样。

| 对手 | Zero 胜–和–负 | 得分率 | 配对 95% 区间 |
| --- | ---: | ---: | ---: |
| 合法动作均匀随机 | 64–0–0 | 100% | 100%–100% |
| 第 1 代 `blend` | 62–0–2 | 96.88% | 92.19%–100% |
| 第 211 代 `blend` | 46–0–18 | 71.88% | 59.38%–82.81% |

第 500 代使用 `gain`。表中差异衡量权重和打分组合共同构成的玩家。随机基线的区间因 32 组样本全部双胜而退化。每方最多累计 5 秒策略调用墙钟，模型预加载和裁判另计，超时在调用返回或抛异常时判定。搜索深度随实际用时调整。

用随附的冻结快照复跑这批评测。输出目录可换为任意空目录。

```bash
python -I -B tools/arena.py --model artifacts/models/zero-v100/final.npz --early artifacts/models/zero-v100/early.npz --middle artifacts/models/zero-v100/middle.npz --pairs 32 --workers 4 --out runs/arena
```

快速检查规则、CPU 推理和评测逻辑。

```bash
python -I -B tests/check.py
python -I -B tests/check_player.py
python -I -B tests/check_arena.py
```

