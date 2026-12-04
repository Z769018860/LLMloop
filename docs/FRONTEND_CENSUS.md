# 为什么 39 个用例从来没被读过 / why the verifier never reads 39 cases

> 由 `python scripts/frontend_census.py --write --repair` 生成，零模型调用。数据源：五个臂的 `verify.json`、冻结的 `protocol.json`、`experiments/v106/e6b/baseline.json`。分类全部读自提交的文件；`--check` 在分类与这一页不一致时非零退出；`--repair` 在两次独立进程里给出同一串状态。

## 一句话

83 例里 **39 例从来没有产生过一条验证条件**：前端在构造查询之前就拒绝了。它们不是 39 个缺陷，而是 **4 个原因**，其中 **28 例根本不是合法的 C**（提取时丢了一个全局声明，留下自由变量 `counter`）。把 39 例排除之后，可比较的分母是 **44**，而五个臂的 p 值**一个都没变**——精确 McNemar 只在不一致的配对上取条件，这 39 例两侧都证不出，本来就不进检验。

## 1. 每个用例停在哪一关

| 阶段 | 用例 | 含义 |
| --- | --- | --- |
| PROVED | 19 | 至少一个臂在至少一次运行里证出 |
| FRONTEND | 39 | 从未证出，且源里有静态原因（不可编码）或至少一次运行报前端消息 |
| OBLIGATION | 24 | 进入验证，义务不可满足 |
| BUDGET | 1 | 路径/语句预算，或采样为空（`NO_SAMPLES`） |

## 2. 原因

| cause | 用例 | 静态证据 | 属于 |
| --- | --- | --- | --- |
| `free-identifier` | 28 | `counter` 在函数里没有声明。`pycparser` 不做类型检查，于是它一路走到表达式编码器才炸，报的是 `UnaryOp`——消息指向一个不存在的运算符问题。 | **输入不合法**，不是片段限制 |
| `declaration-between-statements` | 7 | 第一个循环之后还有 `int c; int k;` 这样的声明；前端只允许声明出现在函数头。 | 片段限制（可修，需定值分析） |
| `uninitialized-local` | 2 | 函数头有 `int offset;` 这类没有初值的局部变量——即使它从未被读。 | 片段限制（语法条件，语义上可满足） |
| `declaration-in-loop-body` | 2 | 循环体内声明局部变量（`int temp;`）。 | 片段限制（可修，需定值分析） |

同一份源在不同模型、不同抽样下给出**同一条**前端消息：冲突 0 次。所以这是程序的属性，不是模型的一次坏运气。

## 3. 这 39 例是什么

| 用例 | cause | 主要前端消息 | 对照 | 修复后 |
| --- | --- | --- | --- | --- |
| `loopbench/loop-invgen/down` | declaration-between-statements | `Unsupported control flow` | UNKNOWN | `STUCK:top/loop1/body operations defined` |
| `loopbench/loop-invgen/half_2` | declaration-between-statements | `Unsupported control flow` | UNKNOWN | `STUCK:top/loop1/body operations defined` |
| `loopbench/loop-invgen/id_build` | uninitialized-local | `Initialized named scalar locals required` | UNKNOWN | `PROVED` |
| `loopbench/loop-invgen/seq-3` | declaration-between-statements | `Unsupported control flow` | UNKNOWN | `STUCK:top/loop2/body operations defined` |
| `loopbench/loop-invgen/up` | declaration-between-statements | `Unsupported control flow` | UNKNOWN | `STUCK:top/loop1/body operations defined` |
| `loopbench/loop-lit/ddlm2013` | uninitialized-local | `Initialized named scalar locals required` | UNKNOWN | `STUCK:top operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-ll2_unwindbound1` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-ll2_unwindbound10` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-ll2_unwindbound100` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-ll2_unwindbound2` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-ll2_unwindbound20` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-ll2_unwindbound5` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-ll2_unwindbound50` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-u2_unwindbound1` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-u2_unwindbound10` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-u2_unwindbound100` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-u2_unwindbound2` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-u2_unwindbound20` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-u2_unwindbound5` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo1-u2_unwindbound50` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo2-ll2_unwindbound1` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo2-ll2_unwindbound10` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo2-ll2_unwindbound100` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo2-ll2_unwindbound2` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo2-ll2_unwindbound20` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo2-ll2_unwindbound5` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo2-ll2_unwindbound50` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0/body operations defined` |
| `upstream2026/nla-digbench-scaling/geo3-ll2_unwindbound1` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0: invariant at entry (path 0)` |
| `upstream2026/nla-digbench-scaling/geo3-ll2_unwindbound10` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0: invariant at entry (path 0)` |
| `upstream2026/nla-digbench-scaling/geo3-ll2_unwindbound100` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0: invariant at entry (path 0)` |
| `upstream2026/nla-digbench-scaling/geo3-ll2_unwindbound2` | free-identifier | `` | UNKNOWN | `STUCK:top/loop0: invariant at entry (path 0)` |
| `upstream2026/nla-digbench-scaling/geo3-ll2_unwindbound20` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0: invariant at entry (path 0)` |
| `upstream2026/nla-digbench-scaling/geo3-ll2_unwindbound5` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0: invariant at entry (path 0)` |
| `upstream2026/nla-digbench-scaling/geo3-ll2_unwindbound50` | free-identifier | `Unsupported typed C expression or side effect: UnaryOp` | UNKNOWN | `STUCK:top/loop0: invariant at entry (path 0)` |
| `upstream2026/termination-nla/bresenham1-both-nt` | declaration-between-statements | `Unsupported control flow` | UNKNOWN | `STUCK:top operations defined` |
| `upstream2026/termination-nla/bresenham1-both-t` | declaration-between-statements | `Unsupported control flow` | TIMEOUT | `STUCK:top operations defined` |
| `upstream2026/termination-nla/egcd3-both-nt` | declaration-in-loop-body | `Loop bodies must not contain break/continue/return/decla` | TIMEOUT | `STUCK:top/loop0/body/then/loop1/body/then/lo` |
| `upstream2026/termination-nla/egcd3-both-t` | declaration-in-loop-body | `Loop bodies must not contain break/continue/return/decla` | TIMEOUT | `STUCK:top/loop0/body/then/loop1/body/then/lo` |
| `upstream2026/termination-nla/freire1-both-t` | declaration-between-statements | `Unsupported control flow` | UNKNOWN | `STUCK:top/loop0: loop condition defined` |

## 4. 前端不是那堵墙

对每一条修复，本脚本先跑自己写的**检查**（作用域、定值、操作数顺序），只有检查通过才修，修完再用冻结参数跑一次管线。结果：**39/39 例越过前端，其中 38 例停在一个义务上，1 例直接证出**。

| cause | 修完停在哪 | 例数 |
| --- | --- | --- |
| `declaration-between-statements` | STUCK×7 | 7 |
| `declaration-in-loop-body` | STUCK×2 | 2 |
| `free-identifier` | STUCK×28 | 28 |
| `uninitialized-local` | PROVED×1, STUCK×1 | 2 |

也就是说，"前端拒绝"是**输入有缺陷 + 两条语法限制**的症状，而不是这条管线与这些程序之间的真正障碍。修好之后挡住它们的是 `... operations defined` 与 `invariant at entry`——那是 §4n 起一直在报的那类失败，不是新的东西。

## 5. 一个被前端吃掉的证明

`loopbench/loop-invgen/id_build` 只需要删掉两个**从未被读**的局部变量（`int offset; int length;`），冻结管线就证出了它。两个死声明与程序语义无关，所以这是一个真实的**少算**：对照臂在这批用例上应当有 18 个证明，而不是 17 个。方向对模型**不利**——差距因此比报告的多一个用例。本文照样把它写下来，因为一个只在对自己有利时才算数的分母，就是 §4r 批评的那种读法。**冻结的数字不改**：那是冻结研究的产物；这一条记在这里，并作为下一次冻结时前端该修的第一项。

## 5b. 同一缺陷在 §4m 的分母里

契约臂的 83 例取自 v1.04 的上游研究，所以这个缺陷不是契约臂自己长出来的。`experiments/v104/upstream2026/` 的 265 例按结局分成三层：

| 层 | 例数 | 说明 |
| --- | --- | --- |
| 翻译阶段就拒收 | 201 | 正确的 `UNSUPPORTED`：前端说"这个程序不在片段里" |
| 被翻译、但译文带自由变量 | 28 | 全部 `UNKNOWN`×28；不是合法 C |
| 真正进入验证 | 36 | 1 个 `TRUE`，其余 `UNKNOWN` |

所以 §4m 的"265 例里证出 1 个"里，**可读的分母是 36**，不是 265。这不是把那个 1 改小：1 个证明仍然是 1 个。它只是把"没证出"分成"读了没证出"与"没读"——本文从 §4e 起对别的工具要求同一件事。

## 6. 对论文的数字意味着什么

| 臂 | 冻结分母上的证明 | 可比较分母上的证明 | 仅 S | 仅 B | p |
| --- | --- | --- | --- | --- | --- |
| v1.05 E6 | 12/83 | 12/44 | 3 | 8 | 0.2266 |
| v1.06 E6b | 13/83 | 13/44 | 2 | 6 | 0.2891 |
| v1.07 E6c | 5/83 | 5/44 | 1 | 13 | 0.001831 |
| v1.08 E6d | 4/83 | 4/44 | 1 | 14 | 0.0009766 |
| v1.09 E6e | 7/83 | 7/44 | 1 | 11 | 0.006348 |

两列的分母不同，**p 相同**：McNemar 的统计量只由不一致的配对决定，被排除的用例两侧一致地失败，因此既不进分子也不进检验。这不是把不利的数据挪走——被排除的 39 例两侧都没证出，把它们留在分母里只会同时降低两侧的表观成功率。

## 7. 没做什么

- **没有改 `llmloop/`**：五个协议的 `frozen_source_sha256` 覆盖它，而论文的中心主张是"验证器一行未改"。所有修复都发生在**源的文本**上，是一个独立脚本里的候选改写，不进冻结管线。
- **没有把不健全的改写当修复**：提升一个未初始化声明时会先证明"每条路径都先赋值后读"，否则报 `NOT_PROBED` 并说明原因。零初始化一个可能被读的变量会把"未测"变成"测错"。
- **没有重跑任何付费实验**：这一页只是把已经存在的 1411 个 `verify.json` 按阶段重排，外加一次无模型的探针。

## 8. 同一件事的闸门版本

这一页是**事后**的：它解释 39 例为什么没被读，改变不了它们已经被冻结五次的事实。`scripts/assert_closed.py` 是**事前**的同一件事：它在冻结前问"这段文本封闭吗"，有名字解析不到声明、或局部在未写过的路径上被读，就拒绝。它独立地得到 44 / 28 / 11，与本页 39 = 28 + 11 的分法对上；改写后的 39 例没有一例再被判 `OPEN`。两者合起来才是完整的一句：**这一次是这个缺陷，下一次它进不来。**
