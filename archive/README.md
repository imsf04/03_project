# 历史棋手

这里的四个 Python 文件保留原始字节，供复盘和对测。当前课程提交使用根目录的 [gomoku.py](../gomoku.py)。

| 棋手 | 版本特征与已知局限 |
|---|---|
| [UCT](players/uct.py) | 原名 `project_skeleton.py`，是合入 `main` 的首版棋手。可切换纯 UCT 与根节点战术，输出访问数和平均回报。 |
| [V3](players/v3.py) | 用位图和连续冲四搜索，配合带先验的树搜索。种子 5057 的构造局面中漏算挡棋后的反击。 |
| [V4](players/v4.py) | 更重视两子交叉点，能发现多条同时成立的威胁。保留 V3 的反击问题，模拟到第 12 手时还可能把对方已有双胜点的局面估得过高。 |
| [V5](players/v5.py) | 增加连续冲四防守与分阶段预算。种子 118 的构造局面中把挡棋一方当作下一手行棋方，错排唯一必胜着。 |

V3–V5 的换行和保护区空白与课程原件有差异。历史棋手保留这些差异，正式版单独检查保护区。[反例与评测](../docs/evaluation.md)

## 运行

在仓库根目录执行。以下两盘分别让 V6 对 V5、纯 UCT 对战术 UCT。

```bash
uv run --locked python -m dev.arena play games/versus-v5.json --seed 6200 --white archive/players/v5.py
uv run --locked python -m dev.arena play games/uct.json --seed 5002 --black archive/players/uct.py --white archive/players/uct.py --budget 0.20
uv run --locked python -m dev.arena replay games/first-match.json
uv run --locked python -m unittest discover -s archive/tests -v
```

只有双方都选 UCT 时，黑方关闭根节点战术。单独与其他版本对局时，UCT 默认启用战术。首次实测使用提交 `2a37294`，保存了访问数与平均回报。[首盘复盘](../docs/first-match.md)

## V5 Fast 实验

原文件 `project_gomoku_v5 _fast.py` 与 V5 逐字节相同。Fast 的实测用内存副本改动六处，行号对应归档的 [V5](players/v5.py)。

| 行 | 原值或条件 | Fast |
|---:|---|---|
| 706 | 1.15 秒 | 0.55 秒 |
| 708 | 1.45 秒 | 1.10 秒 |
| 710 | 2.40 秒 | 1.75 秒 |
| 726 | 至少 384 次迭代 | 至少 288 次 |
| 731 | 首选至少 200 次访问 | 至少 150 次 |
| 735 | 估值早停含 `and not opp_vct_forks` | 移除这一项，第 513 行的同名条件保留 |

## 早期拓扑实验

标签 `research/reply-search` 指向提交 `9fc41b6`，保留当时的脚本、棋谱与 `HANDOFF.md`。可用独立工作目录复现。[查看实验快照](https://github.com/imsf04/03_project/tree/research/reply-search)

```bash
git fetch origin tag research/reply-search
git worktree add --detach ../reply-search refs/tags/research/reply-search
```
