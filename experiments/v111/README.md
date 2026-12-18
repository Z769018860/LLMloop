# 有符号整数溢出验证的覆盖差距与修复

本轮基于 `research/v103-exec` 的 `d0c2c304`。冻结实验为 v1.04 的 SV-Benchmarks no-overflow、LP64。三组对比工具仍按原协议的 TRUE 统计，FALSE 与未决单列。全程未调用远程模型。

## 差距来自哪里

在原有 400 项中，Ultimate 独有 96 项证明。其中 72 项在 LLMLOOP 的翻译阶段就被拒绝，另外 24 项进了原流程但没有通过证明。原流程要求先把程序转换为以 main 为中心的标量循环。提前退出、堆分配和跨函数调用容易让整段程序失去验证机会。例如 cstrcpy_malloc 需要证明长度减一安全，旧翻译器在处理分配和调用时已退出。扩大不变式候选池无法让这类输入通过前端。

## 改动与适用边界

1. 通过 Clang 19 生成不优化的带有符号溢出和移位检查的 LLVM IR。按基本块构建约束 Horn 子句，保留活跃整数、分支条件、PHI 边、函数调用和返回。通过入口关系限制递归和被调用函数的可达输入。
2. 单独跟踪地址未逃逸的栈槽。对普通别名读取使用任意值。仅在入口有对应写入、地址固定、后继只有一个前驱且期间没有可能写内存的操作时复用受条件限制的读值。Clang 报未初始化、无法编译、间接调用和不支持的控制流均保留未决。
3. 用 Z3 Spacer 查询溢出检查是否可达。只有 UNSAT 才报告 TRUE。抽象模型上的 SAT 不等同于真实的溢出反例。使用原算法与新路径的完整分母，不以翻译是否成功筛选。
4. 新的 CBMC 审计识别循环及递归展开失败。对旧记录中 CBMC 反驳而其他工具证明或有上游正标签的全部三例，以 CBMC 6.11.0 原预算展开 64 层复跑。NestedRecursion_2b、NestedRecursion_2c 和 RecursiveNonterminating-1 的失败项均为递归展开断言。保留原始 cbmc 列，另在 audit64 标 TRUNCATED。旧协议与原始论文数据均未改写。

本方法依赖 Clang 插桩和整数语义，限定为单翻译单元、从 main 入口执行的普通单线程 GNU C11。假定外部函数符合约定、头文件和构建环境可信、没有自定义禁用检查的机制。只验证该模型下的算术检查，不提供内存安全、所有未定义行为、终止性或功能正确性保证。编译器诊断无法捕获所有未初始化读。生成的查询可检查编码和求解过程，无法独立验证从 C 到子句的翻译。

## 固定历史对照的分项消融

| 集合 | 旧 LLMLOOP | 仅新路径实跑 | 两条路径合并 | Ultimate | CBMC |
| --- | ---: | ---: | ---: | ---: | ---: |
| 全部 400 | 143 | 210 | 232 | 224 | 23 |
| 其中原 165 | 90 | 127 | 141 | 135 | 12 |
| 其中新加 235 | 53 | 83 | 91 | 89 | 11 |
| 其中上游正标签 190 | 137 | 151 | 170 | 165 | 21 |
| 其中上游负标签 114 | 0 | 0 | 0 | 0 | 0 |
| 其中无标签 96 | 6 | 59 | 62 | 59 | 2 |
| 另列的 41 项 | 11 | 9 | 13 | 12 | 2 |

- 原算法、Ultimate 0.3.2 和 CBMC 6.11.0 的逐项数据来自相应的 v1.04 results.json。仅新路径在本轮完整运行。合并列按相同用例逐项先取旧证明，否则要求新路径在扣除旧耗时后的 600 秒总额内完成。每个进程组的采样内存上限为 2 GiB。此列是跨环境的离线估计，不能用于宣称同机加速或直接替代端到端结果。
- 新增 89 项中，71 项原为 UNSUPPORTED，18 项原为 UNKNOWN。新路径单独运行会丢失原流程的 22 项证明，因此保留两条路径。89 项增益中 56 项没有上游标签，33 项有正标签。400 项上双方独有 17 和 9 项，双侧精确 McNemar p = 0.169，配对重采样的差值 95% 区间为 −0.5 至 +4.5 个百分点。41 项上双方独有 2 和 1 项，p = 1。41 项在早期研究中用作留出集，本轮研发前已能看到旧结果。
- 未决的 168 项含 129 项抽象 SAT、38 项超时和 1 项前端拒绝。没有把未决归入 FALSE。114 项负标签中没有错误 TRUE，这也意味着零项得到本工具的可验证反驳。Ultimate 存档另有 129 项 FALSE。单看证明数不足以衡量缺陷检出能力。
- 在额外 41 项上，本轮曾完整复跑原算法，实得 10 项，合并为 12 项。环境重启前 400 项原算法复跑未完成，两组旧算法的临时日志均已丢失。为保持一致，表中所有旧算法列均使用可复核的冻结结果。已知变化包括 41 项中的 BrockschmidtCookFuhs-CAV2013-Introduction，以及 400 项中的 Mysore-2、2Nested-1。固定随机种子仍可能受到单次求解超时的影响。

## 复核

每个集合的 checks.tar.xz 保存新路径的命令、资源、结果、查询、CBMC 短展开和可用的展开 64 层复核记录。以 cases.csv 的 index 定位对应目录。CBMC 展开 3 层、上限 10 秒，只用于查找短反例。400 项中有 122 项反例、269 项截断和 9 项检查完成。新增的 89 项有 3 项检查完成，86 项截断。41 项中 24 项反例、17 项截断。所有新增证明均未发现短反例，截断项仍缺少独立完整复核。

两个集合合计 219 个新路径 TRUE 查询均在独立 Z3 进程中重放为 UNSAT。首次导出时，无检查点的 12 项缺少空关系声明，修复后重新导出并核对差异。最终命令行重放中有 2 项需要在默认选项超时后改用另一组求解选项。每次尝试均记录在 replay.json 中。这个复核使用相同的求解器和编码。

## 复现

使用 Linux x86-64、Python 3.12.16、Clang 19.1.7、llvmlite 0.46.0、Z3 4.15.8、pycparser 3.0、SymPy 1.14.0。确保 clang、gcc、z3 在 PATH 中。以下命令从仓库根目录执行。外部输入固定到 SV-Benchmarks 2e1723fde6aa65a250dcb677efa45edaa4b6b631，并检查每项源文件哈希。

```bash
python -m pip install -e '.[overflow,exp,test]' z3-solver==4.15.8.0 llvmlite==0.46.0
EXT=$(mktemp -d)
OUT=$(mktemp -d)
bash scripts/ci_setup_v103.sh "$EXT" scale
bash scripts/ci_setup_v103.sh "$EXT" cbmc
for S in scale400 holdout41; do
  DIR="$OUT/$S"
  python scripts/overflow_portfolio.py --suite "$S" --external "$EXT" --output "$DIR" --arm chc
  python scripts/overflow_refute.py --suite "$S" --external "$EXT" --output "$DIR"
  python scripts/overflow_refute.py --suite "$S" --external "$EXT" --output "$DIR" --unwind 64
  python scripts/overflow_portfolio.py --suite "$S" --external "$EXT" --output "$DIR" --arm archive
  python scripts/replay_overflow_queries.py "$DIR"
  python scripts/overflow_cascade.py --suite "$S" --external "$EXT" --output "$DIR-live" --seconds 15 --workers 8
done
```

仅复核存档时，用下列命令替代前三条 Python 实验命令，再执行 archive 和 replay。使用全新目录执行 `--arm both` 可以重跑旧算法与新路径的全部分项。原始案例保留在外部固定版本中。

```bash
mkdir -p "$DIR"
tar -xJf "experiments/v111/$S/checks.tar.xz" -C "$DIR"
```
