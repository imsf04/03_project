# Prior Art：CPU 约束下的五子棋算法路线

日期：2026-12-04  
范围：17×13、每手 ≤5s、纯 Python、单文件 `gomoku.py`、课程要求与 MCTS 相关、CPU i5-1135G7。  
结论级别：**ESCALATE**（MCTS 是课程硬约束，纯 alpha-beta 不合规；下一步仅批准 MCTS 内 SPIKE）

## 0. 结论先行

1. **现有证据不支持“继续打磨 V6 的 MCTS + 手工威胁评估就能到 SOTA”。**  
   MCTS 在 Gomocup 历史上通常打不过 alpha-beta + VCF/VCT；CPU 上真正的强引擎是 alpha-beta + 置换表 + 威胁空间搜索（+ NNUE）。
2. **在“必须保留 MCTS”的约束内，证据最强的是 UCT-ADP 路线**：MCTS + VCF/VCT 剪枝 + 用学习型评估替代长随机模拟。论文里 20 秒内 2 万次迭代，而随机模拟只有约 500 次；对 Pisq7 的战绩 27:3，纯模拟是 0:30。
3. **但 UCT-ADP 是 2019 年的 15×15、90 秒/15 秒配置，不是我们 5 秒/手的直接 SOTA。**  
   它是“MCTS 家族内最值得验证的路线”，不是“保证超过 alpha-beta”。
4. **课程要求已确认：策略必须与 MCTS 相关，允许结合其他战术，但不允许纯 alpha-beta 重写。** 因此 SPIKE-2 不再是可选项；真正的 SOTA 方向（Rapfi/SlowRenju）与课程约束冲突。
5. 另外，棋盘是随机连通图（水平 0.85、垂直 0.7，对角恒连通），标准五子棋引擎的固定线模式假设不能直接迁移；V6 的 `edgeH/edgeV` 处理反而是必要的。
6. 所以我的建议是：**先做 bounded spike；不要现在直接改 `gomoku.py`。**

### 课程要求补读（2026-12-04）

- 原文要求：策略必须与 MCTS 相关，允许并鼓励结合其他战术；不能改成纯 alpha-beta。
- 随机连通图：水平连通概率 0.85、垂直 0.7，对角恒连通；Rapfi/SlowRenju 的固定线模式假设不直接适用，标准五子棋文献只能部分迁移。
- 提交限制：单文件 `gomoku.py`、只改三个函数、只 import pygame/numpy/time；不能加原生扩展或外部权重文件；每手 ≤5 秒，超时可能被冻结。
- 胜负规则：恰好 5 连（6 连不算）；满盘和棋按白胜。V6 的 `best_move`/`check_result` 已按 `edgeH/edgeV` 处理随机连通性，未发现这几条硬伤。
## 1. 研究问题与约束

**Trigger**：V6 执黑在关键局面（种子 2026 第 13 手）反复收敛到和棋手；自对弈 8192 次全和；对 kWang 因 1:1 总用时输掉比赛。用户问是否存在“现代 CPU、可工程落地、不是屎上雕花”的更高维算法。

**Scope**：搜索算法、评估函数、数据布局/缓存利用、课程合规性；不涉及 UI、报告写作、比赛编排。

**验收约束**：

- 每手 ≤5s；当前 V6 实战预算约 2.4s。
- 只能提交 `gomoku.py` 单文件；导入仅 `pygame`/`numpy`/`time`。
- 课程要求“与 MCTS 相关”；比赛只 import `best_move(state, color)`。
- CPU 为 i5-1135G7，无 GPU；不能加 C/C++/Rust 原生扩展。
- 现有 V6：1253 行，位图、360 条胜线、`analyze`、`pair_windows`、`solve_vcf`、PUCT+RAVE、12 手 `tactical_rollout`。

**本地已观测（不是外部证据）**：

| 观测 | 数值 | 含义 |
| --- | --- | --- |
| 6 个真实局面 cProfile 合计 | 2.770s | `tactical_rollout` 1.615s（58.3%）、`analyze` 0.717s（25.9%）、`new_wins_at_move` 0.492s（17.8%） |
| `generate_candidates` | 0.362s（13.1%） | 候选生成不是首要热点 |
| `evaluate_cutoff` | 0.655s（23.6%） | 评估/截断占比高，但低于模拟 |
| 2026-b13 同局面 | 0.630s 选 (12,6)；0.874s 选 (11,8) | 墙钟截止导致落点不可复现 |
| 固定 8192 vs 131072 | 6/6 同点；b13 均 (13,4) | 加搜索量不改变选择，问题不在“算得不够多” |
| 131072 预算 | 均值 4.895s，最大 15.078s | 纯加迭代会爆 5s |

## 2. 外部证据

### S1. Allis：威胁空间搜索 + proof-number search

- 来源：Allis 1994 *Searching for Solutions in Games and Artificial Intelligence*，PDF 链接由 pn-search 仓库给出：<http://fragrieu.free.fr/SearchingForSolutions.pdf>；实现说明：<https://github.com/davda54/pn-search>（访问 2026-12-04）。
- 观测：该仓库是 Allis 1994 的 proof-number + dependency-based search 的 C++ 实现；README 明确“proof-number and dependency-based search for gomoku by Louis Victor Allis (1994)”。
- 相关背景：Rapfi 论文把 threat-space search（Allis 1993）和 proof-number search（Allis 1994）列为五子棋“显著减少证明计算”的经典方法（见 S3 的 Related Work）。
- 对我们：VCF/VCT 是威胁空间搜索的分支；**证明“有杀/无杀”与“打分猜杀”是两种问题**。V6 的 `solve_vcf` 只覆盖连续冲四，不覆盖 VCT/证明搜索。
- 限制：PDF 全文抓取失败（工具不支持 `application/pdf`），只验证了仓库说明与论文引用关系；未验证实现正确性/性能。

### S2. UCT-ADP：MCTS + VCF/VCT + 学习型评估

- 来源：Cao & Lin, *UCT-ADP Progressive Bias Algorithm for Solving Gomoku*, arXiv:1912.05407v1（2019-12-11），HTML：<https://arxiv.org/html/1912.05407v1>；代码：<https://github.com/IrohXu/Gomoku-XYH19>（访问 2026-12-04）。
- 关键观测（论文原文）：
  - “Although MCTS was already applied to solving Gomoku, it did not work better than conventional Alpha-Beta Pruning algorithm based on VCF and VCT heuristic function in gomocup competition.”（Related Work）
  - 用 2-adjacent 网格作为候选，降低分支因子。
  - 用 32 种线模式的指数启发式 + Progressive Bias 给 UCT 加先验；VCF/VCT 局面进入 preferred list，做选择阶段剪枝。
  - 用 3 层 MLP（输入 32 种模式计数 + 行棋方 one-hot）替代随机模拟，ADP 自对弈训练；论文说 32 种模式约需 1 万局收敛。
  - 20 秒预算：UCT-ADP/UCT-ADP-PB 超过 20,000 次迭代；UCT-SIMULATION 约 500 次。
  - 对 Pisq7：UCT-SIMULATION 0:30，UCT-ADP 23:7，UCT-ADP-PB 27:3；对 Mushroom/PureRocky 30:0。
- 对我们：这是“保留 MCTS”约束下最直接的证据；它说明 **MCTS 的瓶颈可以不是树，而是模拟/评估**。V6 已经把随机模拟换成 12 手战术 rollout，但仍是手工评估；换成学习型评估是下一步可验证的升级。
- 限制：15×15、90 秒总时长、每手 15 秒，不是 17×13/5 秒；ADP 需要训练数据和权重嵌入；代码质量/测试/许可证未验证。

### S3. Rapfi：CPU 上的 alpha-beta + NNUE

- 来源：Jin, Duan, Hang, *Rapfi: Distilling Efficient Neural Network for the Game of Gomoku*, arXiv:2503.13178v1（2025-03-17），HTML：<https://arxiv.org/html/2503.13178v1>；代码镜像：<https://github.com/hekunzai/rapfi>（访问 2026-12-04）。
- 关键观测：
  - 明确以“有限计算、无 GPU”为目标；Rapfi 是 2024 Gomocup 冠军、Botzone 520 个五子棋 agent 第一（论文摘要）。
  - 搜索是 **alpha-beta**，评估是 pattern codebook + Mixnet（由 CNN 蒸馏），并用 **增量更新** 只重算落子影响的局部特征。
  - Mixnet small：前向 37 MFLOPs；MCTS 47,575 次/s，alpha-beta 428K 次/s（论文 Table 1 的 Infer. Speed 列；单位是每秒搜索节点/推演，不是同一基准，不能直接等同）。
  - 论文把“局部线模式查表 + 增量更新 + depth-first”作为 CPU 友好的核心；这正是“数据结构/缓存友好”在真实引擎里的落点，而不是抽象地讲链表 vs 数组。
- 对我们：如果目标是“CPU 上的 SOTA”，这是最强证据；但它是 C++/NNUE、15×15，且课程要求 MCTS，不能直接搬。
- 限制：许可证未从仓库验证（不能复用代码）；论文的 strength 结果依赖训练数据和调参，不能假设 Python 复刻能保持。

### S4. SlowRenju：迭代加深 alpha-beta + 置换表

- 来源：<https://github.com/windpipe/SlowRenju>，README（访问 2026-12-04）。
- 观测：2012 年起开发，基于“iteratively deepening alpha-beta pruning algorithm with a transposition table”；2013 年起参加 Gomocup；支持 Freestyle/Standard/Renju、5–20 棋盘；**GPLv3**。
- 对我们：证明“alpha-beta + TT”是长期工程路线，不是一次性 trick；GPLv3 意味着不能把代码抄进课程提交（许可证污染），只能借鉴算法。
- 限制：C++；无 Python 性能数据；不能直接嵌入。

### S5. 缓存/数据布局：数组 vs 链表

- 来源：Microsoft Archival, *Unrolled linked lists*：<https://learn.microsoft.com/ar-sa/archive/blogs/devdev/unrolled-linked-lists>（访问 2026-12-04）。
- 原文要点：若 cache line 大小为 B，数组顺序访问的 cache miss 约 n/B；链表最坏每个节点访问一次 miss，即使节点连续分配，因为节点更大也可能多几倍 miss。
- 对我们：用户“数组秒杀链表”的直觉在 C/C++ 的紧凑数据布局上成立；但**当前 V6 的 profile 没有显示内存/cache 是首要瓶颈**：58% 在 `tactical_rollout`，26% 在 `analyze`，都是 Python 逐手计算。把 MCTS 节点改成 NumPy/数组可能有用，但收益要先测量；不应把它当作第一杠杆。
- 限制：该文是 2005 年工程文章，不是五子棋基准；Python 对象模型与 C 结构体差异很大。

### S6. 课程/规则约束（本地）

- `project_.pdf` 第 4 节：4–5 人组、16 组淘汰赛；每场 2 局换色、不同 seed；单局和棋白胜；1:1 比两局总思考时间；每手 ≤5s；Competition 15%、Program 35%、Report 35%、Peer 15%。
- 当前 `gomoku.py` 必须保留三个标记区；比赛只 import `best_move`；因此“换语言/加原生扩展”不是可选项。

## 3. 候选方案对比

| 候选 | 架构/适配 | 维护与测试 | 安全/许可证 | 集成成本 | 结论 |
| --- | --- | --- | --- | --- | --- |
| V6 现状（MCTS + 手工威胁） | 已适配 17×13/5s/单文件 | 本地 43 测试、ruff 通过 | 自有代码 | 0 | 基线；证据不支持继续微调即可 SOTA |
| UCT-ADP 概念（MCTS + VCF/VCT + MLP） | 保留 MCTS；论文证明 CPU 可行 | 论文/代码原型；未验证测试 | 许可证未验证，不能复用代码 | 中高：离线训练 + 权重嵌入 + 5s 调参 | **MCTS 约束下首选 spike** |
| SlowRenju 概念（alpha-beta + TT） | 实际强；但非 MCTS | 长期 Gomocup 项目 | GPLv3，不能抄代码 | 高：Python 重写 + 期限风险 | 课程约束冲突；备选 |
| Rapfi 概念（alpha-beta + NNUE） | CPU SOTA；非 MCTS | 2024 冠军；研究充分 | 许可证未验证；C++ | 极高：训练/推理/单文件 | 真 SOTA 方向，但不可直接落地 |
| pn-search（proof-number/dependency） | 战术证明强；全局弱 | Allis 参考实现；小仓库 | 许可证未声明，不能复用代码 | 中：移植/内存/时间风险 | 只适合局部战术验证，不是全局答案 |
| 原生 SIMD/AVX-512 | 可能 9× 局部加速 | 无 Python 路径 | 不适用 | 课程禁止/不可移植 | 排除 |

说明：这些是学术/工程参考，不是可复制代码；仓库星数低是因为问题域窄，不能拿星数当质量证明。许可证未验证的仓库一律“只看思想，不抄代码”。

## 4. 被推翻/需要承认的假设

1. **“V6 的问题是搜索预算不够”** → 被固定迭代实验推翻：8192 与 131072 在 6/6 局面同点，b13 仍选 (13,4)；131072 还会超 5s。问题是评估/对手模型，不是预算。
2. **“自对弈能证明强度”** → 被外部结果推翻：V6 对 V5 20/20 场，但在正式盘对 kWang 的逼和+时间策略输过（多场 1-1 后输总用时）；formal6 的 (11,8) 胜局来自白方 (7,4) 失误，同强 8192 自对弈全和。自对弈只能当回归测试。
3. **“白方配对是通用优势”** → 需要限定：它是 freestyle 规则下的构造性求和，依赖对手无法制造覆盖外的强制胜；面对 alpha-beta 强引擎不保证。
4. **“缓存/数据布局是第一杠杆”** → 未被本地 profile 支持：当前热点是 `tactical_rollout`/`analyze` 的 Python 计算，不是 cache miss；数据布局优化应排在算法/评估之后。
5. **“MCTS 路线可以做到 SOTA”** → 证据不利：Gomocup 历史上 MCTS 不如 alpha-beta+VCF/VCT；UCT-ADP 是 MCTS 家族内显著改进，但仍是 2019 年的原型，不是 2024 冠军路线。不能说数学上不可能，但当前证据不支持。

## 5. 建议与下一步

**Action：ESCALATE。**

需要用户做的决定不是“选哪个函数”，而是：

- **A. 课程约束已确认：MCTS 是硬性相关要求，纯 alpha-beta 不合规。**
  - 只走 **SPIKE-1**：MCTS 核心 + VCF/VCT/学习评估，在 `dev/` 验证，不改 `gomoku.py`。
  - **SPIKE-2（alpha-beta 重写）取消**，不能作为课程提交。
- **B. 是否接受“MCTS 内最强 ≠ 绝对 SOTA”？**  
  如果必须保留 MCTS，合理目标是“课程内最强 MCTS”，不是 Gomocup SOTA；如果必须 SOTA，则要接受 alpha-beta/C++/NNUE 方向的约束变更。

**SPIKE-1 细化（建议优先）**：

- 问题：在 2.4s/手内，把 V6 的 12 手手工 rollout 换成一个 32 模式的小型学习评估（或线性/小 MLP），并加 VCT 根节点验证，能否提升黑方转化率？
- 范围：`dev/` 独立实验；训练数据用现有棋谱 + 快速自对弈；不新增运行时依赖；权重可序列化进实验代码；不改 `gomoku.py` 的保护区。
- 成功：20 held-out seeds 对 V6 基线 ≥55% 场胜；b13 至少不再无条件走 (13,4)；无一手 >5s。
- 停止：两天内无显著提升，或训练数据/权重无法在单文件约束内落地；清理实验分支，不提交。
- 风险：训练成本、过拟合、课程对“学习型评估”的接受度；需要用户批准后才能开始。

**如果只能选一句话**：  
**当前 V6 是“优秀的课程 MCTS”，不是 CPU SOTA；要 SOTA，证据指向 alpha-beta + 威胁空间 + 学习评估，而这与“必须 MCTS”的约束冲突。请先决定约束，再决定是否让我做 SPIKE。**

## 6. Evidence Record

- **Trigger**：V6 黑方关键局面收敛到和棋、自对弈 8192 全和、对 kWang 输时间；用户要求 CPU 可落地的更高维算法；高风险架构决策。
- **Sources**：
  - S1 Allis 1994 PDF（链接由 pn-search README 给出；PDF 抓取失败，未全文验证）+ <https://github.com/davda54/pn-search>；2026-12-04。
  - S2 arXiv:1912.05407v1 + HTML + <https://github.com/IrohXu/Gomoku-XYH19>；2026-12-04。
  - S3 arXiv:2503.13178v1 + <https://github.com/hekunzai/rapfi>（镜像）；2026-12-04。
  - S4 <https://github.com/windpipe/SlowRenju> README；2026-12-04；GPLv3。
  - S5 Microsoft unrolled linked lists；2026-12-04。
  - 本地：`docs/architecture.md`、`gomoku.py`、`pyproject.toml`、`dev/iteration_probe.py`、`candidates/results/2026-12-03/*`；2026-12-04。
  - 失败源：Agner Fog PDF（unsupported content type）、MSDN en-us URL（404）、Allis PDF（unsupported content type）；未计入已验证证据。
- **Alternatives**：V6 基线；UCT-ADP 概念；SlowRenju 概念；Rapfi 概念；pn-search；原生 SIMD（排除）。许可证未验证的仓库只借鉴思想，不复用代码。
- **Decision**：课程要求 MCTS，排除纯 alpha-beta 重写；只保留 SPIKE-1（MCTS + VCF/VCT/学习评估），在 `dev/` 验证，不改 `gomoku.py`。
- **Confidence**：外部事实高（论文/仓库原文可核）；本地适用性中（15×15/90s 与 17×13/5s 不同，Python 常数未验证）；未解决：课程对“MCTS 相关”的解释、ADP 训练成本、Python alpha-beta 5 秒内可行性。
- **Action**：`ESCALATE`。课程约束已明确，当前等待用户批准 SPIKE-1；研究本身不授权实现、不提交、不推送。
