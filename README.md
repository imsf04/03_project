# MSDM5002 · 随机连通棋盘五子棋

**当前棋手为 V6，课程提交文件是 [gomoku.py](gomoku.py)。** 竞赛主程序可单独导入它的 `best_move(state, color)`。运行这个文件可与电脑对弈。

默认棋盘为 17 行 × 13 列。横、竖按棋盘上的边连接，两个斜向始终连通。一条极大同色连通段恰好五子才获胜。满盘无胜线时，界面显示和局，竞赛计白胜。课程规定使用蒙特卡洛树搜索（MCTS），每手最多 5 秒。

## 和电脑下棋

在仓库根目录同步依赖。下面两条窗口命令分别让人执黑、执白。

```bash
uv sync --locked
uv run --locked python gomoku.py
uv run --locked python -c 'from gomoku import main; main(-1)'
```

## 对测与重放

下面用种子 6200 让 V6 执黑、V5 执白。棋谱请使用新的文件名。

```bash
uv run --locked python -m dev.arena play games/trial.json --seed 6200 --white archive/players/v5.py
uv run --locked python -m dev.arena replay games/trial.json
uv run --locked python -m dev.arena replay games/v6/results.json
uv run --locked python -m dev.arena replay games/first-match.json
```

`--black` 和 `--white` 都默认为 `gomoku.py`，也可指定提供 `best_move(state, color)` 的其他 Python 文件。V6 使用内置的分阶段预算，`--budget` 只设置归档 UCT 的每手秒数。重放使用保存的边图和落点，逐手检查合法性、终局和胜线。

- [设计与接口](docs/architecture.md) · [棋形与算法术语](docs/glossary.md)
- [V6 对局、反例与性能](docs/evaluation.md) · [40 局原始数据](games/v6/results.json)
- [历史棋手和复现方法](archive/README.md) · [首盘 UCT 复盘](docs/first-match.md)

## 开发与检查

项目使用 uv 0.13.9、CPython 3.12.16 和锁定依赖。首次同步会准备解释器和 `.venv/`。[解释器版本](.python-version) · [锁文件](uv.lock)

```bash
uv sync --locked
uv run --locked python tools/check_skeleton.py
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m unittest discover -s tests -v
uv run --locked python -m unittest discover -s archive/tests -v
```

本地运行 `uv run --locked python tools/quality.py` 或在 Actions 页选择 **Quality report → Run workflow** 可单独生成质量报告。Crapper、Dryer、Mutator 在临时副本中分析提交文件、对局器和质量脚本，原始报告写入 `.metrics/` 和 `target/coverage/`。首次运行可能需要下载语法解析器。[质量检查脚本](tools/quality.py)

日常命令统一使用 `--locked`。修改依赖用 `uv add`、`uv add --dev` 或 `uv remove`，同时提交 [pyproject.toml](pyproject.toml) 和锁文件。[uv 锁定与同步](https://docs.astral.sh/uv/concepts/projects/sync/)

## 提交与发版

所有进 `main` 的变更都开 PR，包括文档和管理员自己的改动。必需检查 `Submission CI` 使用锁定依赖，核对课程骨架保护区的原始字节，运行 Ruff 与完整 unittest。若合并前 `main` 已更新，将它合入 PR 分支或用 GitHub 的 **Update branch** 更新，再等待检查通过。

维护者从已合入 `main` 且包含发布工作流的提交中选版。GitHub 从标签指向的提交读取工作流。下面的版本号仅作示例，`commit` 也可指定符合条件的较早提交。首次发版的推送会创建 `release` 分支，以后的推送沿分支历史向前推进。

```bash
git fetch origin main --tags
version=v0.6.0
commit=$(git rev-parse origin/main)
git merge-base --is-ancestor "$commit" origin/main &&
  git cat-file -e "$commit:.github/workflows/release.yml" &&
  [[ $version =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] &&
  git tag -a "$version" "$commit" -m "$version" &&
  git push --atomic origin "$commit:refs/heads/release" "refs/tags/$version:refs/tags/$version"
```

发版标签采用 `vX.Y.Z`。发布工作流确认提交同时属于 `main` 和 `release` 的历史，再运行 `Submission CI`。CI 输出已检查的文件名和 Git 对象编号，发布步骤按编号下载源码，上传后逐字节核对附件。交作业时下载 **gomoku.py**。[发布工作流](.github/workflows/release.yml) · [GitHub Releases](https://github.com/imsf04/03_project/releases)

## Python 代码约定

- 开发代码使用 Python 3.12 语法，源文件为 UTF-8，四空格缩进，Ruff 格式化目标行宽 88。函数、变量和模块用英文 `snake_case`，类用 `PascalCase`，常量用 `UPPER_CASE`。坐标统一用 `(row, col)`。[PEP 8](https://peps.python.org/pep-0008/)
- 新增开发函数为参数和返回值写类型标注，`self`、`cls` 依惯例省略。Ruff 检查标注、未定义名称、未使用导入和导入顺序等。用 `uv run --locked ruff format .` 格式化开发代码，具体规则以 [Ruff 项目配置](pyproject.toml) 为准。
- 课程文件只编辑 `main`、`best_move` 和 `check_result` 的三个标记区域，保留原签名、CRLF 和保护区字节。静态导入限于 `pygame`、`numpy`、`time`。Ruff 检查 `gomoku.py` 并跳过整文件格式化。历史棋手按原始字节归档。[提交约束测试](tests/test_submission.py) · [Git 换行配置](.gitattributes)
