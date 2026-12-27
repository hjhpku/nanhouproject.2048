# 双人 2048 网页版

**[直接游玩](https://hjhpku.github.io/nanhouproject.2048/)** · [单文件下载](https://github.com/hjhpku/nanhouproject.2048/raw/refs/heads/master/web/index.html) · [2020 项目报告](../docs/F19-Uniform-2020.pdf)

用现代浏览器打开 [index.html](index.html) 即可运行。界面、规则、AI 和第 500 代权重都打包在这个文件中。对局无需联网，进度保存在当前浏览器的本地存储中。隐私模式、浏览器设置或移动文件位置都可能影响续局。项目报告和源码链接需要网络。

## 玩法

选择挑战 Zero、挑战 2020 版、双人同屏或 AI 自动对战，然后选择先后手。首页的示意盘面来自归档序列 973161041 的第 146 回合，正式开局从空棋盘开始。

- 点带虚线的 2 在自己半场放子，也可以点对面的加号给对方放一枚 2。空格键可直接选择己方落点。
- 移动用方向键、WASD、屏幕按钮或在棋盘上滑动。相同数字可以合并，也可吃掉对方等值棋子。
- 按 Z 悔棋，Esc 打开菜单。观战时可以加速和暂停。[完整规则](../zero/RULES.md)

## 技术说明

- [rules.js](rules.js) 对应 Python 参考裁判，包括序列生成、合法动作、逐子移动、合并保护和等级判胜。
- [zero.js](zero.js) 加载 [final.npz](../zero/artifacts/models/zero-v100/final.npz) 中的五层网络参数，使用第 500 代 gain 配置，最多前瞻三个操作阶段。估值接近并列时，浮点舍入可能改变选择。
- [legacy.js](legacy.js) 移植自 [2020 定稿](../legacy/champion.py)，保留候选落点、分段估值、方向优先级和 Alpha-Beta 剪枝。多个同分堵点按棋盘顺序处理。
- 浏览器使用 Web Worker 和节点预算，休闲对局不设比赛的累计 5 秒时钟。网页与 Python 的搜索深度、缓存和用时控制有差异。正式评测使用 [Arena 的冻结 Python 选手](../arena/README.md)。

在仓库根目录安装 NumPy 并构建。脚本先验证模型哈希，再把无损打包的浮点参数和网页源码写入单文件。测试另需 Node.js。

```bash
python -m pip install -r requirements.txt
python -B web/build.py
python -B web/test_zero.py
```

GitHub Pages 的 `gh-pages` 分支仅包含发布的页面、原版课程报告和 `.nojekyll`。主分支的 [page.html](page.html)、[style.css](style.css)、[art.svg](art.svg) 和 [ui.js](ui.js) 用于维护界面。
