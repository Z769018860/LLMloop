# v1.12 溢出路径：600 秒预算与一个 Spacer 选项 / the v1.11 overflow path at 600 s and one Spacer option

> 由 `python scripts/audit_v112_budget.py --write` 生成。数字不手填。

## 0. 这次改了什么

v1.11（`experiments/v111/`）的新路径每次 Z3 查询被 `timeout_ms = 5000` 限住，而旧臂与 Ultimate
的档案是 600 s（`docs/V111_AUDIT.md` §2.1）。本轮**编码、编译参数、用例、clang 调用一个字节
没改**，只改了两件事，仍在这 441 例上：

1. 把查询超时抬到 600000 ms（默认 Spacer 配置），看预算本身值多少证明。
2. 在 `fp.query` 前加一行 `spacer.global=true`（`scripts/overflow_chc_global.py`，其余逐行同
   `llmloop/overflow_chc.py`），在 60 s 预算下重测；并以"默认 60 s → 超时者再跑 global 60 s"
   的两段策略（每例 ≤120 s 求解）作为改进臂 `chc+`。

仍是**事后**测量（没有预注册协议）；环境与 v1.11 不同：Windows、clang 19.1.7（`-target
x86_64-linux-gnu`）、Z3 4.15.8、Python 3.10。任何 UNSAT 都来自同一台 Z3 对同一份 Horn 公式的回答；
`spacer.global` 是 Spacer 的搜索策略参数，不改变公式，也不改变"只有 UNSAT 才报 TRUE"。

**一处派生表修正。** `overflow_chc_budget.py` 原先把所有长度 ≥40 的 `reason` 都记成
`frontend rejection`；一个在 global 下被检查器捕获的 Z3 访问冲突因此误标成前端拒绝，现单列为
`exception`（仍是 UNKNOWN、不计 TRUE）。只重建了 `cases.csv`/`summary.json`（`--from-outcomes`，
校验每个 `outcome.json` 的 `timeout_ms`），`outcome.json` 与原查询未动。

## 1. 5 s 对照：与 v1.11 逐例一致吗

默认检查器用 5 s 重跑（`cases_t5.csv`）：400 例 **399/400** 与 `experiments/v111` 逐例一致
（`chc`、`reason`、`checks` 三列全同），41 例 **41/41** 一致。
- 不一致：`termination-crafted-lit/AliasDarteFeautrierGonnord-SAS2010-loops`（v1.11 记为 `timeout` 且墙钟略高于 5 s，本轮 5 s 内返回；5 s 边界上的机器速度差）

## 2. 预算本身：默认配置的 5 s → 60 s → 600 s

400 例：`chc_s`（进程组墙钟，含约 0.4 s 编译）≤ 预算的 TRUE 数。

| 预算 | 1 s | 5 s | 15 s | 30 s | 60 s | 300 s | 600 s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TRUE ≤ 预算 | 18 | 210 | 211 | 211 | 211 | 211 | 211 |

41 例：`chc_s`（进程组墙钟，含约 0.4 s 编译）≤ 预算的 TRUE 数。

| 预算 | 1 s | 5 s | 15 s | 30 s | 60 s | 300 s | 600 s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TRUE ≤ 预算 | 9 | 9 | 9 | 9 | 9 | 9 | 9 |

查询超时 600000 ms 的整轮默认配置：400 例 **211**（v1.11 的 5 s 为 210，+1：`termination-crafted-lit/AliasDarteFeautrierGonnord-SAS2010-loops`），41 例 **9**（5 s 为 9）。
60 s 与 600 s 两轮的逐例结果**完全相同**（脚本断言这一点），曲线在 15 s 之后不再上升：
预算从 5 s 加到 600 s 只多这一个边界用例，剩下 58 个（+ 41 例的 7 个）超时与预算无关。
未决原因（默认 600 s）：400 例 frontend rejection 1 / sat 130 / timeout 58 / unsat 211；41 例 sat 25 / timeout 7 / unsat 9。

非查询行：400 例 `termination-crafted/Nyala-2lex-1 (frontend rejection)`；41 例 无。`frontend rejection` 是 clang 用 `-Werror` 拒绝编译该用例（没有查询、没有解），记 UNKNOWN，不计 TRUE。

## 3. 改进臂：`spacer.global`

**单独跑 global 60 s**：400 例 **222**（v1.11 默认 5 s 为 210；默认 600 s 为 211）；41 例 **10**。
它证出默认配置 60 s 证不出的 **11** 个：`termination-crafted-lit/AliasDarteFeautrierGonnord-SAS2010-random2d`, `termination-crafted-lit/ChawdharyCookGulwaniSagivYang-ESOP2008-random2d`, `termination-crafted-lit/HeizmannHoenickeLeikePodelski-ATVA2013-Fig1`, `termination-crafted/Benghazi`, `termination-crafted/Mysore-2`, `termination-crafted/NestedRecursion_1b`, `termination-crafted/Singapore-2`, `termination-restricted-15/NO_13`, `termination-restricted-15/ex3a`, `termination-restricted-15/java_Break`, `termination-restricted-15/java_Continue1`；同时丢掉 **0** 个默认能证的：无。
41 例：新证出 1（`termination-crafted-lit/BrockschmidtCookFuhs-CAV2013-Introduction`），丢掉 0（无）。

**两段策略 `chc+`**（默认 60 s，超时者再 global 60 s；单例求解时间 ≤ 120 s）：400 例 **222**，41 例 **10**。
本轮 global 60 s **没有丢掉任何**默认 60 s 的证明（`g_lost` 两套都是空），所以 `chc+` 的证明集就是"只跑 global 60 s"的证明集：较默认多 11 / 1。
（默认 60 s 的证明集与 600 s 相同，所以这是与 §2 同一组默认证明的并集）。
global 60 s 单独跑时 400 例的非查询行是 `termination-crafted/Nyala-2lex-1 (frontend rejection)`，41 例是 `termination-crafted-lit/BrockschmidtCookFuhs-CAV2013-Fig9a (exception)`。`exception` 是检查器捕获到的求解器异常（Windows 上 Z3 访问冲突，无答案）：按 UNKNOWN 记，**不算证明，也不是前端拒绝**。

（本轮相对 v1.11 新增的 TRUE：400 例 12 个、41 例 1 个；它们在 v1.11 的 `bounded` 列里是 TRUNCATED 12，没有短反例，但也**不是**独立完整复核——只是同一组 CBMC 3 层 10 s 短展开没找到反例。）

| 400 例 | n | 默认 600 s | global 60 s | chc+ | Ultimate |
| --- | ---: | ---: | ---: | ---: | ---: |
| 全部 | 400 | 211 | 222 | 222 | 224 |
| label_True | 190 | 152 | 161 | 161 | 165 |
| label_False | 114 | 0 | 0 | 0 | 0 |
| label_None | 96 | 59 | 61 | 61 | 59 |
| v103-165 | 165 | 127 | 131 | 131 | 135 |
| added | 235 | 84 | 91 | 91 | 89 |

## 4. 组合列（同一条 600 s 墙钟）

400 例：
- v1.11 合并 **232**（旧 + 5 s 新）
- 旧 + 默认 600 s：**233**，仅我们 17、仅 Ultimate 8，p = 0.1078，区间 [-0.0025, +0.0475]
- 旧 + chc+：**239**，仅我们 17、仅 Ultimate 2，p = 0.0007286，区间 [+0.0175, +0.0600]（chc+ 新增的组合增益 6：termination-crafted-lit/HeizmannHoenickeLeikePodelski-ATVA2013-Fig1, termination-crafted/Benghazi, termination-crafted/Mysore-2, termination-crafted/NestedRecursion_1b, termination-crafted/Singapore-2, termination-restricted-15/ex3a）
- 组合后仅 Ultimate 证出的 2 个：`termination-restricted-15/ex3b`, `termination-restricted-15/java_Sequence`；仅我们 17 个。
41 例：
- v1.11 合并 **13**（旧 + 5 s 新）
- 旧 + 默认 600 s：**13**，仅我们 2、仅 Ultimate 1，p = 1，区间 [-0.0488, +0.1220]
- 旧 + chc+：**13**，仅我们 2、仅 Ultimate 1，p = 1，区间 [-0.0488, +0.1220]（chc+ 新增的组合增益 0：无）
- 组合后仅 Ultimate 证出的 1 个：`termination-crafted-lit/HarrisLalNoriRajamani-SAS2010-Fig3`；仅我们 2 个。

| 400 例分组 | 旧+chc+ | Ultimate | 仅我们 | 仅 Ultimate | p |
| --- | ---: | ---: | ---: | ---: | ---: |
| all | 239 | 224 | 17 | 2 | 0.0007286 |
| label_True | 175 | 165 | 12 | 2 | 0.01294 |
| label_False | 0 | 0 | 0 | 0 | 1 |
| label_None | 64 | 59 | 5 | 0 | 0.0625 |
| v103-165 | 142 | 135 | 9 | 2 | 0.06543 |
| added | 97 | 89 | 8 | 0 | 0.007812 |

## 5. 不声称什么

- 仍是事后测量；`spacer.global` 是在看到 v1.11 的 59 个 5 s 超时（41 例 7 个）之后才试的：先在 60 s 超时者上逐例探测，再在 441 例上整跑，所以"多 11 个"是**同一批用例上的探索性增益**，不是留出集上的；配对 p 值只是这批数据的描述，不是预注册的确认性检验。
- 环境是 Windows + clang 19.1.7 Windows 构建 + Z3 4.15.8，不是 Linux；跨工具时间不可比。
- `chc+` 每例最多用 120 s 求解（默认 60 s + global 60 s）；组合列按 600 s 墙钟记账：旧臂先，
  chc+ 的墙钟（两段之和）与旧臂墙钟相加 ≤ 600 s 才算。
- `spacer.global` 是搜索策略开关：它不改变 Horn 公式、不改变 UNSAT 的判定，但也没有独立证书；
  与默认配置共享同一个信任面（Z3 Spacer 对同一份编码的回答）。

## 6. 用法

```bash
# 运行（EXT 为 scripts/ci_setup_v103.sh EXT scale 的检出）
python scripts/overflow_chc_budget.py --suite SUITE --external EXT --output OUT \
    --timeout-ms 600000 --workers 12
python scripts/overflow_chc_budget.py --suite SUITE --external EXT --output OUT \
    --checker scripts/overflow_chc_global.py --timeout-ms 60000 --workers 12

# 只从已跑的 outcome.json 重建 cases.csv / summary.json（标签规则变了时）
python scripts/overflow_chc_budget.py --suite SUITE --external EXT --output OUT \
    --timeout-ms 600000 --workers 12 --from-outcomes

# 复核
python scripts/audit_v112_budget.py --verify-raw --scale-run DIR --holdout-run DIR \
    --global-scale DIR --global-holdout DIR
python scripts/audit_v112_budget.py --write
python scripts/audit_v112_budget.py --check
```

