# MSDM5002 · 随机连通棋盘五子棋

[课程题目](project_.pdf)规定横、竖方向按棋盘上的边连接，两个斜向始终连通。同一方向的极大同色连通段恰好为五才获胜。满盘无胜线时，界面显示和局，竞赛将该局计给白方。

提交单个 Python 文件，只修改[课程骨架](project_skeleton.py)中的 `main`、`best_move` 和 `check_result`。策略须使用 MCTS，每手预算至多 5 秒。允许的库为 Pygame、NumPy 和 time。

默认棋手先走能立即成五的一手，或堵住对手唯一的胜点，其余局面交给 UCT。纯 UCT 和战术版都从全盘空点扩展，在同一张边图上模拟。人类执黑、执白均可在 Pygame 窗口下完整局。[实现与接口](docs/architecture.md)

## 运行与回放

```bash
uv sync --locked
uv run --locked python project_skeleton.py
uv run --locked python -c 'from project_skeleton import main; main(-1)'
uv run --locked python -m dev.arena replay games/first-match.json
```

第一条窗口命令人执黑，第二条人执白。首盘使用种子 5002，每手 0.20 秒。黑方纯 UCT 第 45 手斜向成五。白方在第 42 手已经搜索过占住黑方造双位置的着法，棋谱保存了该手每个已展开候选的访问数和回报。[原始棋谱](games/first-match.json) · [逐手分析与测试记录](docs/first-match.md)

另打一盘可用 `uv run --locked python -m dev.arena play games/trial.json --seed 5003 --budget 0.20`。选择一个新的输出文件名，工具会在写入前重放整局。

## 开发环境

项目统一使用 uv 管理 Python、`.venv/` 和依赖。在仓库根目录执行以下命令。首次同步会准备 [.python-version](.python-version) 指定的 CPython 3.12.16，按 [uv.lock](uv.lock) 安装运行和开发依赖。本项目已用 uv 0.13.9 验证。

```bash
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m unittest discover -s tests -v
```

三项质量检查用 `uv run --locked python tools/quality.py`。它在临时副本里用 Crapper、Dryer 和 Mutator 检查提交文件、对局器和检查脚本，将原始结果写入本地 `.metrics/`。首次安装需要下载锁定的工具和 Python 语法解析器。脚本对课程保护代码也执行严格门槛，当前一个等价变异使它返回 1。[质量检查结果](docs/first-match.md#质量检查)

日常命令统一使用 `--locked`。修改依赖用 `uv add`、`uv add --dev` 或 `uv remove`，同时提交 [pyproject.toml](pyproject.toml) 和锁文件。[uv 锁定与同步](https://docs.astral.sh/uv/concepts/projects/sync/)

## 提交与发版

所有进 `main` 的变更都开 PR，包括文档和管理员自己的改动。必需检查 `Submission CI` 使用锁定依赖，核对课程骨架保护区的原始字节，运行 Ruff 与完整 unittest。若合并前 `main` 已更新，将它合入 PR 分支或用 GitHub 的 **Update branch** 更新，再等待检查通过。

维护者从已合入 `main` 且包含发布工作流的提交中选版。GitHub 从标签指向的提交读取工作流。下面的版本号仅作示例，`commit` 也可指定符合条件的较早提交。首次发版的推送会创建 `release` 分支，以后的推送沿分支历史向前推进。

```bash
git fetch origin main --tags
version=v0.1.0
commit=$(git rev-parse origin/main)
git merge-base --is-ancestor "$commit" origin/main &&
  git cat-file -e "$commit:.github/workflows/release.yml" &&
  [[ $version =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] &&
  git tag -a "$version" "$commit" -m "$version" &&
  git push --atomic origin "$commit:refs/heads/release" "refs/tags/$version:refs/tags/$version"
```

标签使用 `vX.Y.Z`。Actions 核对该提交在 `main` 和 `release` 的历史中，重新运行同一套 CI，并从标签提交中取出 `project_skeleton.py` 发布。交作业时，从 [GitHub Releases](https://github.com/imsf04/03_project/releases) 下载 **project_skeleton.py** 附件。页面附带的 ZIP 和 tar.gz 包含整个仓库。

完整质量报告可在 Actions 页选择 **Quality report → Run workflow** 生成。运行结束后可下载原始报告，包括严格变异检查失败时的记录。

## Python 代码约定

- 开发代码使用 Python 3.12 语法，源文件为 UTF-8，四空格缩进，Ruff 格式化目标行宽 88。函数、变量和模块用英文 `snake_case`，类用 `PascalCase`，常量用 `UPPER_CASE`。坐标统一用 `(row, col)`。[PEP 8](https://peps.python.org/pep-0008/)
- 新增开发函数为参数和返回值写类型标注，`self`、`cls` 依惯例省略。Ruff 检查标注、未定义名称、未使用导入和导入顺序等。用 `uv run --locked ruff format .` 格式化开发代码，具体规则以 [Ruff 项目配置](pyproject.toml) 为准。
- 课程文件只在三个指定区域内编辑，沿用原签名、标识符和 CRLF 换行。Ruff 对它做 lint 并跳过整文件格式化，原件已有的单行语句、未用导入与变量、导入顺序以及未标注的课程接口有文件级例外。新增代码遵守上述风格。提交文件中各处的静态导入限于 `pygame`、`numpy`、`time`，由[提交约束测试](tests/test_submission.py)检查。
