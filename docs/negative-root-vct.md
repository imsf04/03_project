# 根节点 VCT 负结果（2026-12-04）

## 问题

2026-b13 同 seed 下，formal6 黑方 `(11,8)` 37 手胜 kWang，three-way 黑方 `(13,4)` 221 手和。此前固定迭代实验已排除“搜索量不足”：8192 与 131072 次迭代都选 `(13,4)`。本轮检验一个更窄的假设：

> 在根节点加入 bounded VCT，能否找到 b13 的强制胜，并把选择从 `(13,4)` 改成 `(11,8)`？

## 实现

- `dev/spike_vct.py`：`gomoku.py` 的 dev 副本；5s 总预算；在根节点加入 win-only 威胁搜索，只考虑 `fours | doubles | crosses`，节点/时间上限，证不出回退 V6。
- `dev/smoke_vct.py`：6 个真实中盘局面的固定 smoke。
- 未改 `gomoku.py`；未提交。

## 结果

| 局面 | V6 | VCT spike | VCT 节点 |
|---|---|---|---|
| formal6 2026 b13 | (12,6) | (12,6) | 1，无 proof |
| threeway 2026 b13 | (11,8) | (11,8) | 1，无 proof |
| formal6 s42 b13 | (8,7) | (8,7) | 1 |
| seed10 s7101 b13 | (1,6) | (1,6) | 3 |
| seed10 s7102 b13 | (4,5) | (4,5) | 9 |
| threeway s79 w72 | (2,2) | (2,2) | 1 |

b13 根节点的 `wins/opp_wins/fours/doubles/crosses` 全为 0；根节点没有 VCT 可扩展的强制着。落点与 V6 完全相同，无超时。

## 结论

- 根节点 bounded VCT 在这个局面**没有信号**，不能解释或修复 b13。
- b13 不是“根节点 VCF/VCT 局面”；要证明它，需要从安静的中盘着开始，代价和复杂度都高得多。
- 按实验前约定，停在 40 局对局之前；不写 `gomoku.py`，不宣布反转。

## 下一步

转入对手防守建模实验：先以 kWang 为受控对手，测 b13 的 one-ply opponent-aware 选择是否会把 `(11,8)` 重新排到前面。若只在 kWang 上有效，标记为 opponent-specific，不作为通用棋力结论。
