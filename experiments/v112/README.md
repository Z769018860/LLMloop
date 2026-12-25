# 溢出路径的 600 秒复测与一个 Spacer 选项 / the v1.11 overflow path at 600 s and one Spacer option

v1.11（`experiments/v111/`）的 Clang/CHC 路径给每次 Z3 查询 5 秒，而旧臂与 Ultimate 的档案是
600 秒（`docs/V111_AUDIT.md` §2.1）。本轮在**同一批 441 例**（400 冻结 + 41 留出）上重测，编码、
clang 参数、翻译单元、源文件哈希一个字节没改，只动两件事：

1. 查询超时抬到 600 s（默认 Spacer 配置），看预算本身值多少证明；
2. 在 `fp.query` 前加一行 `spacer.global=true`（`scripts/overflow_chc_global.py`，其余逐行与
   `llmloop/overflow_chc.py` 相同），在 60 s 预算下重测；并以"默认 60 s，超时者再跑 global 60 s"
   的两段策略（每例 ≤120 s 求解）作为改进臂 `chc+`。

**这是事后实验**：没有预注册协议（用例清单沿用 `experiments/v104` 的冻结
`protocol.json`/`schedule.json`，不含本轮的臂或超时），`spacer.global` 是在看到 v1.11 的 5 秒
超时之后才试的，所以增益是同一批用例上的探索性结果，不是留出集上的确认。数字以
`docs/V112_BUDGET.md` / `docs/v112_budget.json` 为准，由 `scripts/audit_v112_budget.py --write`
生成。

## 环境与可比性

- Windows x86-64、Python 3.10.10（MSVC 构建）、Clang 19.1.7（LLVM 19.1.7 Windows 发行包，
  `-target x86_64-linux-gnu`，glibc 头文件在 `H:/usr/include`）、llvmlite 0.50.0、Z3 4.15.8、
  pycparser 3.00、SymPy 1.12。外部输入为 `scripts/ci_setup_v103.sh EXT scale`，pin
  `2e1723fde6aa65a250dcb677efa45edaa4b6b631` 并逐例核对源文件哈希。
- 与 v1.11 的 Linux/Z3 环境不同，**跨轮时间不可比**。可比性只由 5 秒复跑检验：默认检查器在
  5 秒下重跑，400 例 **399/400** 与 `experiments/v111/scale400/cases.csv` 逐例一致（`chc`、
  `reason`、`checks` 三列），41 例 **41/41** 一致。唯一差异是
  `termination-crafted-lit/AliasDarteFeautrierGonnord-SAS2010-loops`：v1.11 记为 `timeout`
  （墙钟 5.37 s），本轮 5 s 复跑 4.875 s 返回 `unsat`，600 s 轮里它用 9.86 s——它在 5 秒边界上，
  跨不跨过去取决于负载，不是行为差异。
- 未改：`llmloop/overflow_chc.py`（sha256 `dfa46a84…`，与 v1.11 summary 记录相同）、clang 参数
  （`-O0 -fsanitize=signed-integer-overflow,shift -fno-sanitize-recover=all
  -Werror=uninitialized -Werror=integer-overflow -S -emit-llvm`）、冻结的
  `experiments/v104/{scale400,holdout41}/{protocol,schedule}.json`，
  以及**任何既有脚本**——`scripts/overflow_portfolio.py`（`19553934…`）等与 v1.11 summary 记录的
  哈希相同，`scripts/audit_v111_claims.py --check` 仍通过。新增的只有三个文件：
  `scripts/overflow_chc_budget.py`（真实预算运行器，`--timeout-ms`/`--checker`）、
  `scripts/overflow_chc_global.py`、`scripts/audit_v112_budget.py`。5 秒对照（`cases_t5.csv`）也是
  用同一个运行器 `--timeout-ms 5000` 跑的。
- `spacer.global` 是 Spacer 的搜索策略参数：导出公式不变，判定仍只有 UNSAT 才报 TRUE，与默认
  配置共享同一个信任面（同一台 Z3 4.15.8 对同一份 Horn 公式的回答），没有独立证书。

## 结果一览

| 400 例 | 证明 | 每例求解预算 |
| --- | ---: | --- |
| 仅新路径（v1.11 记录） | 210 | 5 s |
| 仅新路径，默认配置 | 211 | 600 s |
| 仅新路径，`spacer.global` | 222 | 60 s |
| `chc+`（默认 60 s → 超时者 global 60 s） | 222 | ≤120 s |
| 旧流水线 + `chc+`（离线组合，600 s 墙钟记账） | 239 | 600 s |
| Ultimate 存档 | 224 | 600 s |

| 41 例 | 证明 | 每例求解预算 |
| --- | ---: | --- |
| 仅新路径（v1.11 记录） | 9 | 5 s |
| 仅新路径，默认配置 | 9 | 600 s |
| 仅新路径，`spacer.global` | 10 | 60 s |
| `chc+` | 10 | ≤120 s |
| 旧流水线 + `chc+` | 13 | 600 s |
| Ultimate 存档 | 12 | 600 s |

- 默认配置下 60 s 与 600 s 的逐例证明集**完全相同**（`audit_v112_budget.py` 断言）：预算曲线
  5 s → 210、15 s → 211，之后直到 600 s 不再上升；剩下 58 个（41 例 7 个）超时与预算无关。
- `spacer.global` 60 s 单独跑：400 例 **222**，比默认 60 s 多 11 个、**没有丢掉**默认的任何证明
  （11 个名字见 `docs/V112_BUDGET.md` §3）；41 例 10 个，多 1 个
  （`BrockschmidtCookFuhs-CAV2013-Introduction`），也不丢。两段策略 `chc+` 因此与"只跑 global"同集。
- 组合臂（旧流水线 + `chc+`，离线按 600 s 共享墙钟记账）对 Ultimate：400 例 **239 对 224**，
  仅我们 17、仅 Ultimate 2，双侧精确 McNemar **p = 0.00073**，配对重采样差值 95% 区间
  **[+1.75, +6.0] 个百分点**；41 例 **13 对 12**（仅我们 2、仅 Ultimate 1，p = 1），未变。
  239 = 旧 143 + 新路径 96 个：新路径的 89 个增益加默认配置下多出的 Alias…loops 边界例加 6 个
  同时被 Ultimate 证明的（ATVA2013-Fig1、Benghazi、Mysore-2、NestedRecursion_1b、Singapore-2、
  ex3a）。**p 值只是这批数据的描述**：臂是事后选的，不是确认性检验。
- 本轮相对 v1.11 新增的 TRUE 共 12 个（400 例：11 个来自 `spacer.global` + 1 个默认 600 s 的
  边界例）与 1 个（41 例）。它们在 v1.11 的 `bounded` 列（CBMC 3 层、10 s 短展开）里全是
  `TRUNCATED`：没有短反例，但**不是**独立完整复核；`cbmc` 列也没有 `FALSE`。
- 两个非查询结果行：`termination-crafted/Nyala-2lex-1` 是 clang 以 `-Werror=uninitialized`
  拒绝编译（`frontend rejection`，没有查询）；`termination-crafted-lit/BrockschmidtCookFuhs-CAV2013-Fig9a`
  在 global 60 s 下由检查器捕获到 Z3 访问冲突（`exception: access violation …`，`checks: 2`），
  记为 UNKNOWN，**不计 TRUE，也不是前端拒绝**。

## 目录

```
experiments/v112/
  scale400/
    cases.csv            默认检查器 600 s 的逐例结果
    cases_t5.csv         默认检查器 5 s 重跑（与 v1.11 对照）
    cases_t60.csv        默认检查器 60 s
    summary.json         600 s 的 summary（timeout_ms、sources 哈希）
    summary_t5.json      5 s 重跑（同一运行器 --timeout-ms 5000）
    summary_t60.json     60 s
    checks.tar.xz        chc/NNNN/{command.json,outcome.json,query.smt2,resources.jsonl,stdout.txt,stderr.txt}
  holdout41/             同构（41 例）
  global/
    scale400/            spacer.global 60 s：cases.csv、summary.json、checks.tar.xz
    holdout41/           同构
```

用例清单与哈希不在这里放副本：运行目录里的 `protocol.json`/`schedule.json` 与
`experiments/v104/{scale400,holdout41}/` 的冻结文件逐字节相同（`prepare` 断言），复核时直接读
冻结的那份（`check_protocols.py` 因此仍数 19 个协议：5 no-freeze / 8 ok / 6 amended）。

`cases.csv` 列：`index,name,label,chc,reason,checks,chc_s,rss,stop,query_sha256`。`reason` 约定：
`unsat`/`sat`/`timeout` 来自检查器或主机墙钟上限（`stop` 非空表示被宿主上限杀掉，记 UNKNOWN）；
`frontend rejection` 是 clang 诊断（长消息折叠）；`exception` 是检查器捕获的求解器异常。

**派生表修正。** `overflow_chc_budget.py` 原先把所有长度 ≥40 的 `reason` 都记成
`frontend rejection`，于是 BrockschmidtCookFuhs-CAV2013-Fig9a 在 global 下的 Z3 访问冲突被误标成
前端拒绝。现在 `exception:` 开头单列为 `exception`；只重建了 `cases.csv`/`summary.json`
（`--from-outcomes`，逐个校验 `outcome.json` 的 `timeout_ms`），`outcome.json` 与 `query.smt2` 未动。

## 复核

```bash
python scripts/audit_v112_budget.py --verify-raw
python scripts/audit_v112_budget.py --check
```

`--verify-raw` 直接从四个运行目录的 `checks.tar.xz` 读 `outcome.json` 与 `query.smt2`，校验：
`program` 与源 `source_sha256` 对齐冻结的 `experiments/v104/<suite>/protocol.json`，`timeout_ms` 对齐 `summary.json`，
`engine` 对齐 checker（`clang-ubsan-spacer` / `clang-ubsan-spacer-global`），查询 sha256 与
`cases.csv` 一致，`chc_s` 等于 `outcome.json` 的 `wall_seconds`（4 位）；每个 TRUE 必须
`status=TRUE`、`reason=unsat`、`exit_code=0`、无 `stop_reason`、有查询；负标签 0 TRUE。
`--check` 用同一套计算比对已提交的 `docs/v112_budget.json`。

解包查看：`mkdir -p DIR && tar -xJf experiments/v112/scale400/checks.tar.xz -C DIR`。

## 复现

环境：见上（Windows 需要 `tools/wincompat` 的 `PYTHONPATH` shim 与 PATH 里的 clang 19.1.7；
Linux 上换回系统 clang 19 亦可，时间不可与这些数直接比）。

```bash
EXT=$(mktemp -d); OUT=$(mktemp -d)
bash scripts/ci_setup_v103.sh "$EXT" scale
for S in scale400 holdout41; do
  python scripts/overflow_chc_budget.py --suite "$S" --external "$EXT" \
      --output "$OUT/$S" --timeout-ms 600000 --workers 12
  python scripts/overflow_chc_budget.py --suite "$S" --external "$EXT" \
      --output "$OUT/$S-t60" --timeout-ms 60000 --workers 12
  python scripts/overflow_chc_budget.py --suite "$S" --external "$EXT" \
      --output "$OUT/$S-t5" --timeout-ms 5000 --workers 12
  python scripts/overflow_chc_budget.py --suite "$S" --external "$EXT" \
      --output "$OUT/g-$S" --checker scripts/overflow_chc_global.py --timeout-ms 60000 --workers 12
done
python scripts/audit_v112_budget.py --verify-raw --scale-run ... --holdout-run ... \
    --global-scale ... --global-holdout ... --write
```
