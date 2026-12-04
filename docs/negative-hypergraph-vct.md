# 负结果：超图 VCT 未确认 V6 漏杀

## 问题

V6 在随机连通棋盘上只有扁平的 `wins/fours/doubles/threes/crosses` 计数；
如果把它提升为“窗口超图 + 威胁完成集 + 最小命中集 + AND/OR 证明”，
是否能找到 V6 看不到的强制结构，进而提升执黑胜率？

## 做了什么

- 61 份棋谱、11 个 V6 已有强制候选的局面、27 个强制候选。
- 额外扫描 196 个 V6 未标强制、但超图给出四/三/双四入口的候选。
- 用 bounded VCT 证明；再用 `strict=True`（守方存在未处理反四就拒绝）复验。
- 5 个单测、43 个主测试、7 个 archive 测试；Ruff 通过。

## 结果

| 检查 | 结果 |
| --- | --- |
| 27 个 V6 强制候选 | 默认 15 证、12 abort；strict 18 证、4 no proof、5 abort |
| 196 个额外候选 | 默认 9 证、186 abort、1 no proof |
| 9 个额外证明 strict 复验 | 0 个通过（全部拒绝） |
| 9 个额外证明长预算复验 | 7 个默认仍证、2 个 abort |

9 个“证明”是候选，不是裁决；strict 在 6–1776 nodes 内就拒绝，
说明默认 `VCTProver` 的守方反四/自由着建模不完整。186/196 个额外候选
在 0.15s/10k nodes 内 abort，预算也不足。

## 决定

停止超图 VCT 路线（用户选 B）。不据此修改 `gomoku.py`，不集成。

保留 `dev/hypergraph_threat.py`、`dev/hypergraph_vct.py`、`dev/compare_hypergraph_forcing.py`、
`dev/scan_hypergraph_extra.py` 作为诊断原型；它们不是生产代码。

## 重新开启条件

1. 有一个可复现的具体局面，能给出完整强制线，证明 V6 漏杀；或
2. 证明器补上守方反四/自由着的 sound 分支，且 strict/默认结论一致。

## 下一步

回到 V6 棋力实验：优先做能影响实战胜率的结构性改动，而不是继续扩大
证明器。候选方向：MCTS 候选生成/排序、`tactical_rollout` 与 `analyze`
的热点优化、黑方中盘评估；任何改动先走 dev 和固定种子对拍。
