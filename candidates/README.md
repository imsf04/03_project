# 组内候选方案 PK（初筛）

日期：2026-12-03；开赛：17:30（Asia/Singapore）。目的：在提交前从组内候选里选出代表方案，只做初筛，不做多轮确认赛。

## 候选

| 文件 | 来源 | sha256 | 预检结论 |
| --- | --- | --- | --- |
| `yPeng.py` | 当前 `gomoku.py`（V6）完整副本 | `2be6b6b52514a34d7da68800f4b3df40980f20d561456a4f69a235f49db7d2b0` | 可参赛，可整文件采用 |
| `zhZhang.py` | 组内同学独立实现（v2，2026-12-03） | `5adfd7e039fc3f9d44ac637ab305a2d4006cb3e16ab66c84662280701078f5f2` | 可参赛，**不可整文件采用**；若胜只移植 `best_move` |
| `kWang.py` | 组内同学实现（2026-12-03） | `7250c80b38dd8ac9c34d457fff8efb5fc796c2345c8861ea6f52551ba338e1cb` | 可参赛，**不可整文件采用**（LF + 保护区不过）；若胜只移植 `best_move` |

`zhZhang.py` 的主要问题是保护区校验不过（`Course skeleton changed outside its three marked regions`）：它是独立重写，不是官方骨架格式，不能整文件提交。它的 `check_result` 和 V6 一样只认“恰好 5 连”，6 连不判胜；这不是它独有的问题，也不影响 PK（比赛裁判用 `gomoku.py` 的 `check_result`）。它仍可参赛，因为比赛只调用 `best_move`；若它胜出，只能把 `best_move` 移植进官方骨架再跑保护区校验。
`kWang.py` 同样保护区不过，且是 LF 行尾（不是 CRLF）；可参赛，不可整文件采用。它用约 0.32s 的 UCT + 五连窗口评分。

v2 相对 v1 只改了 `main`：支持 AI 自对弈（`human_color=0`，每步间隔 180ms）；`best_move`/`check_result` 与 v1 逐字节一致，因此 PK 结论沿用 v1 的 10 对结果。
v2 冒烟 1 个种子对：`yPeng` 2-0（`candidates/results/2026-12-03/zhZhang-v2-smoke/`）。

## 协议

- 3 人单循环；本次三人赛用 3 组离散种子（6 个）、每组 2 局 = 12 局/人；yPeng vs zhZhang 另扩到 10 个种子对（20 局）复核。
- 本次种子：42/5002、2026/31、51/79（刻意不连续）；yPeng vs zhZhang 的 10 对复跑用 7101–7120。
- 和局按课程规则判白胜；两局 1:1 时比较两名候选在这两局的总思考时间，少者胜。
- 每人使用自己的内部预算，硬上限 5 秒/手：`yPeng` 实战最长约 2.4 秒，`zhZhang` 写死 0.22 秒，`kWang` 约 0.32 秒。`dev/arena.py` 不做超时强制，PK 记录里会保留每手耗时。
- 仅初筛；不安排“胜者 vs 特定对手”的确认赛。最终课程比赛仍是每场 2 局，初筛结论只用于选定代表方案。

## 预检（两层门槛）

1. **可参赛**：单文件、可加载、`best_move` 存在且能返回合法点、加载时不启动 GUI。
2. **可整文件采用**：在第一层之上，还要求保护区 digest 正确、`check_result` 能识别五连、不把四连误判为胜。只有 `yPeng.py` 通过第二层。

## 运行

```bash
# 预检
uv run --locked python dev/pk.py precheck

# 完整初筛（默认 3 个种子对 = 6 局/对）
uv run --locked python dev/pk.py run

# 指定候选/输出目录/轮数
uv run --locked python dev/pk.py run candidates/yPeng.py candidates/zhZhang.py \
  --rounds 3 --out candidates/results/2026-12-03/smoke3

# 本次三人赛：6 个离散种子
uv run --locked python dev/pk.py run candidates/yPeng.py candidates/zhZhang.py candidates/kWang.py \
  --seeds 42 5002 2026 31 51 79 --out candidates/results/2026-12-03/three-way-spread
```

输出：

- `summary.md`：排名、每场对局、胜者、用时、可采用性。
- `summary.json`：完整结构化结果（含每局种子、黑白、胜者、每手 seconds）。
- `games/*.json`：每局完整记录，可用 `dev/arena.py replay` 复验。

## 方差说明

同一对候选、同样种子，2 局冒烟跑过两次，结果一次是 `zhZhang` 靠总用时赢，一次是 `yPeng` 2-0；原因是两份实现都带时间预算，搜索深度和落子会随机器负载波动，不能把单场 2 局当成稳定结论。因此初筛用 3 个种子对起步，必要时扩到 10 对；仍然只是初筛，正式课程比赛的单场 2 局结果会有类似波动。

## 小样本波动与 10 对复跑

3 个种子对（6 局）曾出现 `zhZhang` 3-0：三场都是 1-1，靠总用时 64.9s vs 186.8s；但六局里 `yPeng` 有 3 个实际五连胜局，`zhZhang` 实际胜局 0。这个 3-0 是小样本结果。

扩大到 10 个种子对（20 局，课程规则：每对两局换色、和局白胜、1:1 比总用时）：以下由 v1（sha `2cc27ccb...`）跑出，v2 仅 main 改动，结论沿用。

- `yPeng` 8-2 场，18-2 局；其中实际五连胜局 13 个，和局判白胜 5 个。
- `zhZhang` 2-0 场；实际五连胜局 1 个，和局判白胜 1 个；另外 6 局和棋。
- `yPeng` 总用时 425.8s，`zhZhang` 150.7s；`yPeng` 最大一手 2.414s，`zhZhang` 0.222s。
- 结论：按课程规则，10 对样本下 `yPeng` 明显第一；6 局那次 `zhZhang` 3-0 是方差，不是稳定强弱。

正式课程比赛仍是单场 2 局，单场仍可能被“白棋求和 + 时间”翻掉；但多 seed 复跑不支持“`zhZhang` 更强”的结论。

## 三人赛结果（6 个离散种子）

种子：42/5002、2026/31、51/79；3 人单循环，9 场、18 局。

| 排名 | 候选 | 场分 | 场胜-负 | 实际五连 | 和局 | 总用时 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | `kWang` | 5 | 5-1 | 0 | 10 | 37.2s |
| 2 | `zhZhang` | 2 | 2-4 | 0 | 10 | 175.6s |
| 3 | `yPeng` | 2 | 2-4 | 4 | 8 | 369.1s |

按课程规则 `kWang` 第一：5 场胜局全部是 1-1 后靠总用时（37.2s）赢，18 局里没有一场实际五连；两场 0-2 负于 `yPeng`。`yPeng` 实际 4 胜 8 和 0 负，但总用时 369.1s，1-1 时按时间输给 `zhZhang`/`kWang`；`zhZhang` 实际 0 胜 10 和 2 负。

若按课程规则选代表，`kWang` 第一；若看真实棋力/可整文件采用，`yPeng` 更稳（实际 4 个五连且 0 负、可整文件提交）。`kWang`/`zhZhang` 都不可整文件采用，选它们需只移植 `best_move`。

## 后续

- `kWang.py` 已到位并纳入三人赛；预检见下，10 对 yPeng vs zhZhang 复跑另列。
- 胜者若可整文件采用：从当前 `you.peng/gomoku-v6` 分支建 PR 合入 `main`，跑 `uv run --locked python tools/check_skeleton.py`、`uv run --locked ruff check .`、`uv run --locked ruff format --check .`。
- 胜者若不可整文件采用：只把 `best_move` 移植进 `gomoku.py`，保持 `check_result`/`main` 与骨架一致，再跑上述检查。
- 结果与 `summary.md` 归档到 `candidates/results/2026-12-03/`。
