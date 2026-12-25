# 由不受信的提案生成并经未改动验证器认证的循环安全不变式 / Certified loop-safety invariants from untrusted proposals checked by an unchanged verifier（论文草稿 / paper draft, 中英文）

> 状态 / status（v1.14）: 整合草稿；§4m–§4t 与 §5b 为最新。**v1.08 新增 §4q（第二价位 + 三次抽样）与 §4r（补齐 void 之后：上限就是那个变量），两者都改了正文里已有的句子**——§4p 的"t = 0.5 上模型一个独有证明都没有"与 §4q(a) 的"两个价位都落后"都被收紧为"在 2048 上限下"。§4e/§4f 为被更正的旧数字（各自段落内写着是怎么被更正的）。v1.01 及更早的"优于外部工具"表述已在 §4e 与 §5b 第 9 条撤回。参考文献 23 条在文末，核验记录在 `paper/REFERENCES.md`（`--live` 逐条探测 PDF）。**v1.10 补上两张图**（v1.09 是 §4q(b) 的三次抽样）（`figures/fig1_pipeline.svg`、`figures/fig2_ladder.svg`，图 1 在 §1b 末、图 2 在 §4r），两张都由 `scripts/make_figures.py` 生成，图 2 的每个数字读自四个 `summary.json`，`--check` 与数据不一致即非零退出。 This revision adds §4q (a second price point, three draws) and §4r (closing the void: the cap was the variable); both retract sentences that were already in the draft. v1.10 adds the two figures, both generated from the committed data. v1.11 adds §4s: 39 of the 83 contract-arm cases never reach a query, the causes are four not thirty-nine, and restating the denominator at 44 moves no p-value. v1.12 adds the pre-freeze gate described at the end of §4s (`scripts/assert_closed.py`), and corrects one reproduction count: the tree now holds 19 protocols (5 no-freeze / 8 ok / 6 amended), not the 17 the section had been quoting since before v1.08 froze two more. v1.13 adds §4t, an independent audit of a second, non-LLM overflow path merged from `codex/v111-overflow-coverage`: 232 vs Ultimate 224 on the 400 cases (p = 0.169), the 143-vs-224 sentence of §4e is narrowed accordingly, and the six things the path does not claim are listed. v1.14 re-measures that path at a real budget on the same 441 cases: the default checker gives the same proof sets at 60 s and 600 s (211 / 9; a 5 s rerun reproduces v1.11 on 399/400), one Spacer option chosen after seeing the data (`spacer.global`) lifts the new path to 222 / 10, and the combined column to 239 vs Ultimate's 224 (p = 0.00073, 17 vs 2 exclusive). The "new column ran at five seconds" caveat is retracted; the post hoc caveat is not.

## 摘要 / Abstract

**中文。** C 循环的"无未定义行为"证明，缺的常常不是求解能力，而是不变式从哪里来。本文让任何来源
——大语言模型、轨迹拟合器、Houdini 削弱——只提出候选；候选在实现里就是字符串，同一个**未改动的
Z3 验证器**在任意满足候选的类型化状态上检查入口、归纳与出口，接受与否与候选的来历无关（定理 T2）。
方法包含七种验证模式、受信规范化与可选排名函数。结果分三层。**可靠性**：在 165、400、203、265 例
以及 892 个工业文件的抽样上误认证为 **0**；90 个证明导出为 SV-COMP 见证，两个与实现无共享代码的
校验器**零驳回**，Ultimate 独立确认 **121/121** 条不变式。**覆盖率**：全体 165 例上 Ultimate 证 135、
我们证 90（精确 McNemar p ≈ 3×10⁻⁹），故只声称 **8/165** 的独有覆盖，并把差距归因于"程序进不来"
——上游 pin 之后新增的 7,072 例里前端只接住 265 个，工业代码 2,085 个含循环函数里 **2,067** 个第一处
阻塞是内存。**大模型的边际价值**：五次测量没有一次为正。两次显著反向都落在 **2048 的上限**上——便宜价位
5/83 对 17/83（p = 0.0018）、贵二十倍的价位 4/83 对 17/83（p = 0.000977）；把上限放到 16,384，
同一个对照下落后就消失（13/83 对 17/83，**p = 0.289**），而把臂放宽成三模型九次并集也只剩
3 对 8（**p = 0.227**）。**所以"模型更差"和"模型有用"都不成立**，成立的是"在两个 2048 臂上没有
净贡献"。**分母**：83 例里 **39 例从未产生过验证条件**（前端拒绝，其中 28 例根本不是合法的 C，
§4s）；排除后 44 例，**五个 p 值一个不变**。2,912 次调用、966.5 万 token 的账单为 **$26.98**
（区间 $13.49–53.96），由脚本现算。**另一条路径**：v1.11 的一条 Clang/CHC 回退（§4t，不在原验证器内）在 400 例上把合并覆盖从 143 提到 **239 对 Ultimate 224**（p = 0.00073，仅我们 17、仅 Ultimate 2）：编码不变，把新列预算补到 600 s 只多 1 个（默认 211，60 s 与 600 s 逐例相同），再换一个事后选定的 Spacer 选项（`spacer.global`，新路径 222）之后——"显著落后"不再成立，数字上首次高于 Ultimate；但它是同一批 441 例上的事后测量、41 例留出集没有变化、没在上游 265 例上跑过，所以不写作"优于"。

**English.** Proving absence of undefined behaviour for C loops is usually limited not by the solver
but by where the invariants come from. We let *any* source — an LLM, a trajectory fitter, Houdini
weakening — only propose candidates; a candidate is a string, and the **same unchanged Z3 verifier**
checks the entry, preservation and exit obligations on any typed state that satisfies it, so
acceptance does not depend on provenance (theorem T2). The method has seven verification modes,
trusted normalisations and optional ranking functions. Results come in three layers. **Soundness:**
zero false certifications on 165, 400, 203 and 265 cases and on a sample of 892 industrial files;
90 proofs exported as SV-COMP witnesses, rejected by neither of two validators that share no code
with the implementation, and **121/121** invariants independently confirmed by Ultimate.
**Coverage:** on all 165 cases Ultimate proves 135 and we prove 90 (exact McNemar p ≈ 3×10⁻⁹), so we
claim only **8/165** exclusive coverage and trace the gap to programs that never enter the fragment —
the front end admits 265 of the 7,072 cases the community added after our pin, and **2,067 of 2,085**
loop-bearing functions in industrial code are blocked first by memory. **The LLM's marginal value:**
five measurements, none positive. Both significant reversals sit at a 2,048 cap — 5/83 against 17/83
(p = 0.0018) at the cheap price point and 4/83 against 17/83 (p = 0.000977) at twenty times the
price; at 16,384 the same control leaves the model behind but not significantly (13/83 vs 17/83,
p = 0.289), and widening the arm to three models and nine samples leaves 3 against 8 (p = 0.227).
Neither "the model is worse" nor "the model helps" survives. **Denominator:** 39 of the 83 cases
never produce a verification condition at all (§4s, 28 of them are not valid C); excluding them
leaves 44, and **none of the five p-values changes**. The bill for 2,912 calls and 9.67 M tokens is
**$26.98** (range $13.49–53.96). **A second path:** a Clang/CHC fallback merged in v1.11 (§4t, outside the verifier) lifts the combined coverage on the 400 cases from 143 to **239** against Ultimate's 224 (p = 0.00073, 17 exclusive to us against 2) once its column is measured at a real budget (60 s and 600 s agree case by case; default 211) and with one Spacer option chosen after seeing the data (`spacer.global`, new path 222). No longer significantly behind and numerically ahead for the first time -- but the arm was chosen post hoc on the same 441 cases, the 41-case hold-out is unchanged at 13 vs 12, and the 265 upstream cases were never run, so "better" is still not claimed.

**贡献 / contributions.**

- **C1 可靠性与提议者无关性 / soundness and proposer independence.** 八类义务被写成推理规则，T1
  与 T2 有证明，义务到代码逐行对应；**证明是纸面的，不是机器检验**（§1b、[`docs/SOUNDNESS.md`](SOUNDNESS.md)）。
- **C2 七个模式与受信规范化 / seven modes and trusted normalisations.** 精确轨迹、区间树、关系型
  `@rel`、分支内循环、单循环谓词（含 `unknown()`）、多循环组合式、数学整数语义；C89 索引与
  `while`→`for` 的改写配原生 UBSan 差分（§1、§4g）。
- **C3 零误认证，且由别人复核 / zero false certification, checked by others.** 165/400/203/265 与
  892 个工业文件上 0；90 个见证、两个无共享代码的校验器、**121/121** 条不变式被 Ultimate 确认
  （§4j）。
- **C4 覆盖边界被量化 / the coverage boundary, quantified.** 8/165 独有覆盖、93/165 前端可译、
  64/265 上游新增可译、8/2085 工业函数进入片段，且八条工业失败**没有一条**是"不变式难找"
  （§4e、§4k、§4l、§4m）。
- **C5 五次否定测量与可复算账单 / five null measurements, and a reproducible bill.** 含对照族被
  逐个补齐的过程（§4n→§4o）：模型赢过的形状一旦进入对照族，对照就不需要模型（§4p）。每一次补都
  在削掉一个"模型可能只是运气好"的解释——先补 token 上限，再补对照族，最后换价位（§4q）与放开
  上限（§4r）。账单由 `scripts/llm_ledger.py` 现算，`--check` 不一致即非零退出（附录 A）。

**不声称 / not claimed.** 不优于 Ultimate（§4e、§4t）；不声称 §4t 的 CHC 路径与原验证器同等受检（事后实验、无协议、`spacer.global` 是看到数据后选的事后参数）；不外推到别的程序种群（§4l、§4m 的分母写明了）；
不含非线性多项式不变式（§5b 第 1 条）；不证明终止性；定理未经机器检验（§5b 第 4 条）。

**版本说明 / version note.** 本稿的结论经历过**三次撤回**，历史留在各节里而不是摘要里：v1.01 的
"SV-COMP NoOverflows 上 91/93 对 83/93"在 v1.03 把分母扩到 165 并给所有工具相同预算后被推翻
（135 对 90，p ≈ 3×10⁻⁹）；v1.03 的"标签子集持平"在 v1.04 扩到 400 例后撤回（137 对 165）；v1.05 契约
臂那两个"按符号切半的净新增"在 v1.06 把该形状加进对照族后消失（§4o）。逐条更正写在 §4e、§4f、
§4o 内，日期与版本号保留在节标题上。 Three retractions, kept in the sections where they happened
(§4e, §4f, §4o) rather than in the abstract: the "91/93 vs 83/93" claim, the "parity on the labelled
subset" claim, and the contract arm's two sign-split wins.

## 引言 / Introduction

**问题 / the problem.** 要给一个 C 循环证明"没有未定义行为"，先得有不变式；而不变式从哪来，决定了
这个证明能不能被信任。工具越强，越依赖一个不受信的前端给出候选——一旦候选可以来自大模型，"它说得
对不对"就变成了"谁有权说它对"。 Proving UB-freedom for a C loop needs an invariant first, and where
that invariant comes from decides whether the proof can be trusted at all.

**为什么难 / why it is hard.** 三件事同时成立。

1. **接受必须与来源无关。** 只要验证器为模型放宽一次，整条证据链就变成了对模型的信任。这是 §1b
   的 T2，也是本文唯一不能让步的设计约束。
2. **覆盖与可靠性是两件事。** 把验证器做严容易，让它接住真实程序的语法很难：工业抽样 2,085 个含
   循环函数里 2,067 个第一处阻塞是内存，进入片段的 8 个一个都没证出，而**没有一条失败是"不变式
   难找"**。审稿人最容易误读的一点是：本文的坏数字大多不是求解能力问题。
3. **净增量难测。** 模型赢过的形状，往往一个不含模型的搜索族也能写出来，只是没人把它写进对照。
   §4n 的 10 对 6、§4o 的 17 对 5 就是这个差别的全部：**同一批用例、同一份对照，把"模型会的形状"
   加进对照族，信号就没了。**

**做法 / the approach.** 一句话：把候选降级成字符串，把接受权交给一个不改的验证器，然后把力气花在
测**净增量**而不是测准确率上。§1b 把这件事写成推理规则并给出可靠性证明（含它不覆盖什么）；§4n–§4r
是五次测量，每一次都在补掉一个"模型可能只是运气好"的解释——先补 token 上限，再补对照族，然后换
价钱重问，最后把上限本身放开、把那个 void 的臂补上。 The candidates are strings, the verifier is unchanged, and the effort goes into
measuring the *net* contribution against a model-free family rather than into accuracy.

**贡献与不声称 / contributions and non-claims.** 见上 C1–C5 与"不声称"四条；它们与 §5b 的十二条
边界是同一条纪律的两种粒度。

**结构 / structure.** §1 方法与信任基，§1b 规则与定理，§1c 相关工作（23 条，六簇），§2 基准，
§3 合成语料与 Code2Inv，§4–§4p 逐轮结果（含三处自我更正），§5b 能力边界，§6 威胁有效性，§7 复现
（罕见地细），§8 结论，附录 A 全部 LLM 开销。 §1 method and trust base; §1b the rule and its
soundness; §1c related work; §2 benchmarks; §3–§4p results by round, including three
self-corrections; §5b the capability boundary; §6 threats; §7 reproducibility; §8 conclusion;
Appendix A the whole bill.

## 1. 方法 / Method
- **信任基 / trust base.** 候选只是字符串（同一个分工的先例见 [10]–[12]）；验证器（Z3 + 类型化 C 整数语义引擎）对任意满足候选的类型化状态检查：入口、归纳（一次迭代无未定义行为且保持）、出口（后续代码与返回表达式有定义）。规范化器（`llmloop/loop_index_normalize.py`）属于受信流程，均配原生 UBSan 差分测试。 Candidates are strings; the verifier (Z3 + typed C integer engine) checks entry, preservation (defined iteration) and exit for ANY typed state satisfying them; normalizers are part of the trusted pipeline and have native UBSan differential tests.
- **模式 / modes.** `typed_invariant_tree`（计数循环树，区间 + `@rel` + 分支内循环）；`typed_invariant_while`（单循环谓词合取，`unknown()`/nondet 被改写为全称量化输入，可选 `ranking`，`integer_model` ∈ {c, mathematical}）；`typed_invariant_loops`（多个顺序/嵌套循环的组合式检查）。
- **生成器 / generators.** LLM（6 个模型，其中 `claude-dsflash-itkk` 是 DeepSeek V4.1 Flash 别名）；轨迹拟合器（精确有理线性代数 + floor/ceil/min/max/指示项基，不受信）；采样 + Houdini（用验证器反例削弱）；LLM 候选原子 + Houdini 的混合方案；级联与反馈修复。
- **可靠性证据 / soundness evidence.** 全量测试（见 `docs/PAPER_READINESS.md` 最新条目）；对小程序的穷举探索（认证 ⇒ 无可达未定义行为）；原生 UBSan 差分；**违例见证**：被找到具体违例的程序（C 语义 Code2Inv 34 个等）从未被任何生成器认证。 3533 passed / 14 skipped / 0 failed at v1.03; exhaustive exploration of small programs; native differentials; programs with a concrete violation witness were never certified.

## 1b. 证明规则与可靠性定理（v1.04 E5）/ The rule and its soundness (v1.04 E5)
**规则 / the rule.** 片段程序 *P* 是单函数、1–8 个标量循环、无堆（约束见 `llmloop/typed_invariant_loops.py`），不变式组 *I*₁…*I*ₙ。规则 **INV** 的八类前提是：(O1) 循环前语句在 *D* 上已定义；(O2) 每一条到达循环 *k* 的符号路径上 *I_k* 成立；(O3) *D* ∧ 类型范围 ∧ nondet 范围 ∧ *I_k* ⇒ 守卫已定义；(O4) 每一条循环体出口路径上 *I_k* 重新成立；(O5) 同 O3（出口）；(O6) 循环后的语句与返回表达式已定义；(O7) 每条语句段的出口路径覆盖入口；(O8) 每循环 1..256 条良构原子。**读法**：没有一条前提说"程序终止"。
**定理 T1（可靠性）/ soundness.** 若八类义务全部 valid（实现里每条都是 `premise ∧ ¬claim` 不可满足，`llmloop/typed_recurrence.py:58`），则从任何 *σ*₀ ⊨ *D* 出发的任何**有限**执行都不经过未定义行为，且每个循环头 *I_k* 成立。证明是对执行步数的归纳，中间引理是"符号执行是过近似"，O7 正是该引理需要的穷尽性前提。
**定理 T2（提议者无关）/ proposer independence.** `PROVED` 只依赖 *I* 的义务是否成立，与 *I* 的来历无关：采样、Houdini 削弱、LLM 提议只能改变"找到什么"，不能改变"接受什么"。因此 §4f 的消融、§4e 的对照度量的都是**完备性**；`CAP=256` 的截断、`_lean`/`_prio` 的重排同样只损失完备性。证错只可能来自检查器，不可能来自提议者。
**两条假设 / two hypotheses.** **H1** 前端翻译（`scripts/svcomp_translate.py`）忠实保持未定义行为语义——**没有证明**，只有差分测试（§4g）；**H2** 求解器报 `unsat` 时公式确实不可满足——由 §4j 的第三方复核在 **121 条不变式**上独立检验（两个与实现无共享代码的验证器，零驳回；注意方向：假 `sat` 只损失完备性，假 `unsat` 才不健全）。
**不证明 / not proved.** 终止性（规则不含 ranking 义务，"无 UB"是关于有限前缀的）、堆与指针（片段之外，E3 的 2067/2085 正死在这里）、*D* 之外的输入、浮点、多函数。完整定义、证明、以及义务与代码的逐行对应见 [`docs/SOUNDNESS.md`](SOUNDNESS.md)。 Full definitions, the proof and a line-by-line obligation-to-code map are in `docs/SOUNDNESS.md`; termination, heap, inputs outside *D*, floating point and multi-function programs are outside the theorem.

![图 1 提议—检查流水线，以及那道越不过去的界线 / Figure 1: the proposal–checking pipeline and the boundary that cannot be crossed](figures/fig1_pipeline.svg)

**图 1. 提议者只提供字符串，接受与否由未改动的验证器决定。/ Figure 1. Proposers supply strings; acceptance is decided by an unchanged verifier.** 三条虚线带子从左到右是三种信任状态：**不受信**（任何来源都能进来，包括本文件没测过的来源）、**受信且对每一臂固定**（规范化器与验证器；它们逐字节不变，换模型、换上限、换价钱都不动）、**独立**（复核代码与我们没有共享行，它只拿见证重跑性质）。红色那条弧线是本图要说明的事：**从提议者到 `PROVED` 没有边**，只有"字符串"越过第一条虚线，而 `PROVED` 只读义务是否成立（T2）。中间两个判决盒子都由验证器产生，`UNKNOWN` 若带反例回到提议者，那是又一次不受信的提议，不是一次放宽。底下一行不是修饰：**0/90 个见证被两个校验器中的任何一个驳回、2,912 次调用 — $26.98**，两个数分别读自 `experiments/v104/witness/full165/` 与 `scripts/llm_ledger.py`。 Figure drawn by `scripts/make_figures.py`. It encodes T1–T2 rather than a measurement, but the four counters under the re-check band and the bill in the footer are read from the witness summary and the ledger, so it cannot disagree with them.

## 1c. 相关工作 / Related work

**候选的来历不是本文的发明 / the candidates are not new.** 抽象解释把不变式问题变成抽象域上的
不动点计算 [1]；Houdini 从一组候选出发、用检查器逐个反驳，剩下的就是最强的可证合取 [2]——**本文的
无模型对照族（§4n、§4o）就是 [2] 的复刻**，它的每一次尝试都花在求解器上，不花在模型上；Daikon 用
动态轨迹猜"很可能成立"的不变式 [3]；ICE 从蕴含、反例与样本三类约束里学 [4]。本文与这条线的差别
不在算法，在**候选的来源**：候选串可以来自 LLM，但接受与否只由 §1b 的义务决定（T2），所以 [1]–[4]
的任何一条都能原样放进同一个循环。 The model-free control family in §4n/§4o **is** Houdini's
candidate-weakening loop [2] with every attempt spent on a solver and none on a model; abstract
interpretation [1], Daikon [3] and ICE [4] are the other three ancestors. What differs is where the
candidates come from, not what accepts them (T2).

**接受这一侧：见证与第三方复核 / acceptance, and who can check it.** 我们比较的三个工具是
CBMC [5]、CPAchecker [6] 与 Ultimate Automizer [7]。把"某工具证出来了"变成别人能检查的对象，靠的是
SV-COMP 的见证格式与校验器 [8] 以及每年一次的横向评测 [9]；§4j 的两个复核器就来自这条线，它们与
我们的实现没有共享代码，所以检验的是**结论**，不是我们自己的脚本。 The three tools we compare
against are CBMC [5], CPAchecker [6] and Ultimate [7]; what makes a proof checkable by a third party
is the witness format and its validators [8] and the annual competition [9], and the two validators
of §4j come from that line.

**"提议者不受信、接受者不变"有更长的谱系 / the trust structure has a pedigree.** Dafny 把注解交给
用户、把正确性交给一个不改的验证器 [10]，这是 auto-active 的原始形态；GPT-f 让模型提议证明步、由
Metamath 的 kernel 判定 [11]；HTPS 把这条线做成在线搜索 [12]。本文的 T2 与它们是同一个分工，只是
判定对象从"证明步 / kernel"换成了"C 循环上的八类义务 / Z3"。这一点必须说清楚：**我们没有提出新的
信任结构，只是把它落在一个此前没被量化过的对象上**，而 §5b 第 4 条说明这个落点的代价（规则是纸面
证明，不是机器检验）。 Dafny [10] hands annotations to the user and correctness to an unchanged
verifier; GPT-f [11] hands steps to a model and judgement to the Metamath kernel; HTPS [12] turns
that into search. T2 is the same division of labour with a different judge.

**LLM 写规格与写证明 / LLMs writing specifications and proofs.** 自动形式化 [13]、整证明生成与修复
[14]、把 LLM 与自动推理器组合成有可靠性证明的演算 [15]、代码/文档/注解的一致性检查 [16]、从自然语言
意图生成后置条件 [17]、为 SMT 辅助的证明导向语言合成程序 [18]。其中 [15] 与本文方法最接近（同样是
"LLM + 推理器 + 可靠性论证"），[16] 的主张形状最接近（"误接受为零"）。差别有三处：我们的对象是 C 的
**无未定义行为**，不是证明助手里的定理或 Dafny 的后置条件；我们把"一次调用值多少"做成可复算的总账
与配对检验（§4n–§4p、附录 A）；我们报告的是**净增量为零**这一类否定结果。 Of the six, [15] is the
closest in method (LLM + reasoner + a soundness argument) and [16] the closest in claim shape (zero
false acceptance); we differ in the object (UB-freedom in C), in costing every call (Appendix A), and
in reporting a null result.

**大规模"提议—检查" / propose-then-check at scale.** AlphaGeometry [19]、FunSearch [20] 与
AlphaGeometry2 [21] 说明这条路能走很远，但它们的接受者是**完备的符号引擎**：目标只要能被引擎关闭，
覆盖率就不是问题。本文的接受者是**有界的验证器**，而 §4e 与 §4m 量到的瓶颈正好在覆盖率（前端接得住
的程序少）而不是可靠性（误认证为零）。这是两类系统的分界，也是本文只声称"覆盖而非可靠性是瓶颈"的
原因。 [19]–[21] have a complete symbolic engine as the acceptor, so coverage is not their problem;
ours is a bounded verifier, and that is why the measured bottleneck is coverage (§4e, §4m).

**最近直接做循环不变式的两条 / the two most recent neighbours.** Quokka [22] 对每条生成的候选直接问
"它有没有帮上证明"，与本文"候选只是字符串"的口径一致；Akhond 等 [23] 系统测了模型写与修不变式的
成功率（生成 78%、修复 16%）。它们回答"模型能不能写对"，本文回答"写对之后，相对一个**不含模型**的
搜索族还有多少净增量"——而 §4o 说明这个差值可以是负的：把模型赢过的那个形状加进对照族之后，对照
自己就证出了那两例。据我们所知，还没有工作用"把模型赢过的形状逐个吸收进无模型对照族"的办法消解
净增量。 [22] asks whether a generated invariant helps the proof, [23] measures how often a model
writes or repairs one; we ask what is left after a model-free family absorbs every shape the model
won (§4o). To our knowledge no prior work dissolves the net contribution that way.

## 2. 基准 / Benchmarks
| 语料 / corpus | 规模 / size | 来源 / source |
|---|---|---|
| 合成：循环树 T、关系型 Rel、if-循环 If、SV 手译 | 33 / 27 / 24 / 10 程序（多个种子）| `scripts/llm_corpus*.py`，参考不变式均被验证器认证，不安全对照经 CBMC/UBSan 确认 |
| SV-COMP（10 个循环目录，含 loop-zilu/invgen）| 264 → 80 个进入计数/while 模式（30%）| 自动译写 `scripts/svcomp_translate.py`，真值取 `.yml` |
| Code2Inv（PL-ML/code2inv）| 134 → 118 个进入计数/while 模式（88%）| `scripts/code2inv_translate.py`（v0.76 更正）|
| Juliet C（CWE190/191/369 int 子集）| 120 个函数 | 宏桩 + 展开 + 非确定性读入变参数 |
| LIG-MM、Juliet 其余、zlib、lz4 | 静态覆盖 | `scripts/realcode_coverage.py` |
| SV-COMP `termination-*` 四套（v1.04 E4）| 400 例（165 + 117 + 118） | 协议冻结在 400 例之前，`experiments/v104/scale400/protocol.json` |
| 工业 C 抽样（v1.04 E3）| 892 文件 / 8944 函数 / 2085 个含循环 | busybox 1.36.1、openssl 3.2.1、sqlite 3450100、aws-c-common 0.9.15，按归档 sha256 钉住 |
| 预注册排除的留出集（v1.04 E2）| 41 例（16 true / 25 false）| `termination-crafted-lit` 中未被 400 例取用的补集，从未翻译 |
| 社区循环套件（v1.04 E2）| 203 例（`unreach-call` 172 / `no-overflow` 31）| 十个 `c/loop-*` 全部，属性按 `.yml` 声明 |
| **pin 之后的上游新增（v1.05 E2）** | 普查 **7,072** 例 / 51 目录；跑集 **265** 例（154 true / 111 false）；前端接住 **64** 例 | GitLab `sosy-lab/benchmarking/sv-benchmarks` @ `5092e58a`（2026-11-20）相对我们 pin `2e1723f`（2021-10-03）的新增，按"被 `c/*.set` 列出 + 有 no-overflow 真值 + 输入在 pin 上不存在"普查（`scripts/scan_upstream_v105.py`） |
| **契约臂（v1.05 E6）** | **83** 例 / **747** 单元（`loopbench` 21：9 false / 12 true；`upstream2026` 62：60 false / 2 true） | 两个 v1.04 研究里"前端接住、冻结管线**在声明边界上**没证出"的 101 个单元，按**纯结构**规则去掉 18 个声明盒子里没有任何正宽度区间的；另配预注册的无模型对照 B（均匀收缩，先于任何调用算完） |
译写把断言改写成 `return 1/(cond)`（失败 ⇔ 除零），因此“无未定义行为”⇔“断言成立”；这会改变原性质的表述。 The translation turns assertions into `return 1/(cond)`; this changes how the original property is stated.

## 3. 结果 / Results
**3.1 合成语料 / synthetic.** 循环树（6 模型 × 33 程序 × 2 次）：27/27 个安全程序至少被一个模型认证，不安全对照 0/72（v0.67）；关系型 `@rel` 提示臂 203/264 vs 仅区间 80/264（配对 129:6，聚类 bootstrap +46.6 个百分点，95% CI 36.7–56.1；不安全 0/120；首次验证因 portfolio 信封缺陷无效，已更正）（v0.68）；if-循环 149/228，19/19 程序被认证（v0.69）。 Loop trees 27/27 programs certified, unsafe 0/72; `@rel` arm 203/264 vs 80/264 (paired 129:6, bootstrap +46.6 pp), unsafe 0/120; if-loops 149/228, 19/19 programs.
**3.2 否定结果 / negative results.** 累积规则提示 151 vs 148/228（p=0.71）；精确/一致规则 154 vs 123/228（p=3e-6，有害）；反馈修复每模型仅多认证 0–3 个程序；规范化器在合成语料上无增益。 Accumulation-rule prompt: no effect; exactness rule: harmful (p=3e-6); repair adds 0–3 programs per model; the syntactic normalizer gives no gain on the synthetic corpora.
**3.3 SV-COMP / Code2Inv（合并更正结果）/ merged corrected results.**
| 模式 / model | 基准 | 程序 | LLM 试验认证 | ≥1 模型认证 | 生成器 | 并集 |
|---|---|---|---|---|---|---|
| while，数学整数 / math | Code2Inv | 69 | 278/414 (67%) | 64 | Houdini 53 | 64 |
| while，C | Code2Inv | 69 | 164/414 (40%) | 41 | Houdini 32 | 41 |
| while，数学 | SV-COMP 期望成立 | 32 | 131/192 (68%) | 29 | Houdini 16 | 30 |
| while，C | SV-COMP 期望成立 | 32 | 122/192 (64%) | 29 | Houdini 10 | 29 |
| 计数循环 / counted | Code2Inv | 48 | 51/288 | 40 | 拟合器 30 | 43 |
拟合器加入 min/max/指示项基（v0.77，开发集上调整）后，在计数模式的 49 个 Code2Inv + 11 个 SV-COMP 期望成立程序上认证 54/60（此前 40/59），期望违反程序 0 个。 After adding min/max/indicator features (tuned on this development set) the fitter certifies 54/60 counted-loop programs (previously 40/59), 0 violating. 期望违反断言的 SV-COMP 程序：两种语义、所有阶段 **0/54** 次被认证。 Programs whose assertion fails (SV-COMP): 0/54 certified in either model at every stage. 来源 / sources: `experiments/v076/final_summary.json`, `experiments/v077/benchmark_eval_v2.json`.
**3.4 级联 / cascade.** 数学语义 Code2Inv：LLM 生成调用 16 vs 69（省 77%），级联认证 56–65 vs LLM 单独 28–63；修复多认证 0–3 个、额外 0–29 次调用。 Mathematical Code2Inv: 16 vs 69 LLM calls (−77%), cascade 56–65 vs LLM-only 28–63 certified, repair +0–3 programs.
**3.5 混合与终止性 / hybrid and termination.** 候选原子 + Houdini 131/192 vs LLM 直接 91/192（对弱模型约两倍，对最强的两个模型略差）；排名函数：C 语义 9/42、数学语义 13/71 个已认证程序证明终止（其余多为 `while(unknown())`）。
**3.6 未决程序 / unresolved.** 数学语义下 6 个期望成立程序未被认证：4 个被有界 CBMC + CPAchecker 反驳，2 个仍未决；C 语义下 31 个中 23 个有原生违例、8 个未决（`experiments/v076/final_summary.json`）。

## 4. 与其他工具比较 / Comparison with other tools
- **CBMC：** 小域与找违例更强；完整声明域上对大边界/嵌套/无界循环超时（合成语料完整域 0/27；SV-COMP 译写完整域证明 6/11、违例 4/9）。 stronger on small domains and bug finding; times out on large/nested/unbounded domains.
- **Z3 Spacer：** 范围型不变式秒证，关系型/嵌套超时；与 LLM 互补（级联省 52% LLM 调用）。 
- **MALICE（QCP）：** 在匹配合约下对比，其分支不变式表达能力受限（v0.64–v0.66）。
- **CPAchecker 4.2.2：** 决断率更高（SV-COMP 期望成立 43 中 TRUE 37；Code2Inv 118 中 TRUE 86、FALSE 9），但按回绕语义只检查断言可达，不检查未定义行为，也无可独立检查的证书；与我们的认证逐程序比较见 `experiments/v077/cpachecker_comparison.json`（我们认证的 108/118 Code2Inv 与 41/43 SV-COMP 中，CPAchecker 对 22 与 6 个返回 UNKNOWN）。
- **Ultimate Automizer / ESBMC（v0.78）：** Ultimate 是最强的外部工具（Code2Inv 118 个中 110 个 TRUE，无超时），ESBMC 29，CPAchecker 86，我们（并集）108；我们的价值不在决断率，而在**可独立检查的证书**与**未定义行为检查**（见 `paper/report_v078_bilingual.md`）。 Ultimate is the strongest external tool (110/118 TRUE on Code2Inv, no timeouts); ESBMC 29, CPAchecker 86, ours (union) 108. Our value is an independently checkable certificate and UB checking, not decision rate.

## 4b. 真实代码与内存安全 / Real code and memory safety (v0.79–v0.90)
- **Juliet（v0.80–v0.81）：** CWE124/126/127 全入口函数 7146 个：bad 2898 个被标出、good 4219 个被证明，**0 错判**（期间发现并修复过 2 个 bad 误证明）。 7146 functions, 0 misjudgments.
- **gnulib/coreutils 自动译写：** 含循环函数 2759 行（v0.82b），"认证"建立在**内存抽象**（假设内存安全，只证标量算术无未定义行为）之上；按源码去重 1783 个函数：认证 520、拒绝 983。 Certificates there assume memory safety.
- **越界/空指针/释放后使用检查（v0.83–v0.90，`scripts/memsafe.py`）：** 合成函数 49 个用 AddressSanitizer 交叉验证，**0 个"证明但报错"**。真实函数（v0.89 全量 1047 行）：**完整证明 42、仅检查子集 89、未证明 250、不适用 617**（353 个无可跟踪指针）。完整证明多数是弱契约（非空 + 长度≥1）；链表/树遍历的证明依赖"已加载指针合法"这一**明确列出的**良构性前提（结果里的 `loaded_paths`），不是对堆结构的证明。曾更正：v0.86 的"120 个证明"实为 19 个完整 + 100 个子集。 Real functions: 42 full / 89 checked-subset / 250 not proved / 617 not applicable; list/tree proofs are conditional on an explicit well-formedness assumption.
- **翻译单元错误（v0.90）：** 126 行中 7 认证，73 行因 `windows.h`、生成数据头、regex 片段等仍无法构建。

## 4c. 证书复核、存量审计与留出集 / Certificate re-check, stored-certificate audit, held-out set (v0.91)
- **CBMC 独立复核：** 241 个已认证的 C 语义不变式，238 个被 CBMC 循环契约独立验证；2 个失败正是被审计发现的失效旧证书。 238/241 independently verified by CBMC.
- **存量认证审计：** 用当前验证器重验 695 条存量认证响应，8 条失效（形参修改缺陷，v0.79 修复）；程序级计数不变，响应级 286→282（C）、409→405（数学）。 8 of 695 stored certificates no longer hold; program-level counts unchanged.
- **留出集（冻结工具链、无 LLM，`nla-digbench` + `loops-crafted-1`）：** 预期成立 22 个中，我方 2、Ultimate 8、CPAchecker 5、ESBMC 1；预期违反 7 个均未被我方认证；**我方在多项式不变式主导的留出集上明显较弱**。 Ours 2/22 vs Ultimate 8/22 on the held-out set: a real weakness.
- **留出集 LLM 研究（协议冻结在前）：** 26 个单循环程序（21 成立/5 不安全）、5 个有效模型：不安全 0/25 被认证；21 个安全程序中 9 个被至少一个模型认证（并 Houdini 12）；认证不变式经 CBMC 复核 23/26，0 失败。与工具同任务（15 个程序）：LLM 8、Ultimate 7、CPAchecker 4、ESBMC 0，**5 个程序仅我们认证**；多项式程序仍是弱点。 Held-out LLM study: 9/21 safe certified, 0/25 unsafe; 8 vs Ultimate 7 on 15 shared programs; 5 programs proved by no tool.
- **v0.92 多项式配置：** scaling 集（63 个成立程序，与开发集同族）默认 13 → 46；CPAchecker 63、ESBMC 45、Ultimate 34；集合 A 并集 12 对 Ultimate 8（多项式配置在该集合上已非留出）。**不能主张优于最好工具。** 见 `paper/report_v092_bilingual.md`。
- **v0.93 NoOverflows（族不相交、冻结在前）：** 预期无溢出 61 个：Ultimate 52、我们 47、CPAchecker 41、CBMC 5、ESBMC 2；有溢出 91 个我们 0 被认证；证书 CBMC 复核 113/119、0 失败。**未超过 Ultimate。** 见 `paper/report_v093_bilingual.md`。
详见 `paper/report_v091_bilingual.md`。

## 4d. UB 自由对比、族不相交评估与证书复核 / UB-freedom comparison, family-disjoint evaluation, certificate re-check (v0.93–v1.00)
**设置 / setup.** SV-COMP NoOverflows（有符号溢出 = C 未定义行为）。翻译器与性质对齐（不翻译源码断言）、被修改参数保留入口副本 `p__in`、支配式死初始化；证明由 Houdini（默认/多项式配置）与 LLM 提议的**原子**（Houdini 弱化、未改动验证器验证）给出；**证伪**由原始文件本地编译 + 溢出陷阱 + 偏向边界的（可选持久选择）随机 nondet 给出，每个见证可重放；**证书**由 CBMC 独立复核（无契约、证明规则显式展开）。 
**开发集（用于开发，数字为开发后）/ development set.** 63 个无溢出、110 个有溢出（4 个基准标签错误已按见证改标）：我们判定 169（61 证明 + 108 见证），Ultimate 156（56 + 100），ESBMC 105，CBMC 99，CPAchecker 42；配对 16 对 3。
**族不相交集（`termination-15`、`termination-restricted-15`，冻结后未调整，无标签，用交叉一致性检验）/ family-disjoint set.** 93 个程序：我们 91 个证明 + 1 个见证 = 92，Ultimate 83（10 超时），CPAchecker 67，ESBMC/CBMC 各 10；配对 9 对 1，精确检验 p ≈ 0.02，0 矛盾。
**证书复核 / re-check.** 按当前引擎（CBMC 6.11，桩补成显式非确定函数体）重跑 586 个证书：首轮 **557 VERIFIED、0 FAILED、22 超时、7 错误**。7 个 ERROR 全部是本地 `ulimit -v 6G` 地址空间上限导致 CBMC 自身 `Out of memory`（`SAT checker ran out of memory` / `Out of memory`），不是证书结论；把上限放到 14 GB、其余（600 s、桩、参数、证书）一律不动重跑后，**2 个变为 VERIFIED**（`NO_04.c`、`ex3a.c`）、**5 个仍然超时**（`Log.c`、`LogAG.c`、`b.14.c`、`ChenFlurMukhopadhyay-SAS2012-Ex3.01.c`、`Urban-WST2013-Fig2.c`——它们不再崩，而是在 600 s 内跑不完），于是定稿计 **559 VERIFIED、0 FAILED、27 超时、0 错误**，覆盖项逐条记录在 `experiments/v103/cert_recheck_v103/overrides/`（含"原来是什么→现在是什么"）。这里有一处必须说明的**归属限制**：这 5 个名字各自对应**两个**证书（来自不同的不变式集合），行里只有名字和环数、没有不变式集合的身份，重跑无法逐条归属到其中某一行；因此按**最差**重跑结果计（两次都 VERIFIED 才升为 VERIFIED），这只可能低估。故 27 个超时里 5 个的真实含义是"该名字下至少有一个证书在 14 GB / 600 s 内未完成"，不是"这 5 个证书都超时"。新集合 91 个被证明程序中 90 个有被独立复核的证书。Ultimate 的见证用 CPAchecker 验证器验证 51/52 通过——**证书可复核不是我们独有的**。**引擎相关的更正（v1.03）：** 上述复核的验证条件用"只有原型、没有函数体"的 `nd_*` 助手表示非确定值；CBMC 6.11 把这种调用本身当成 FAILURE 属性（`no body for callee nd_int`），因而在**当前引擎**上同一批验证条件会全部 FAILED——探针（`scripts/cert_probe_v103.py`）显示连上表判为 VERIFIED 的证书在冻结桩下也 FAILED、给每个助手补一个"未初始化局部量"的函数体后恢复 VERIFIED。证明规则、验证条件、证书与判定词表都不变，重跑在 `experiments/v103/cert_recheck_v103/` 单独记录。 Of the seven certificate errors caused by the 6 GB cap, two verify at 14 GB and five still exceed 600 s; because such a name carries two certificates and the rows do not record which invariant set a row came from, those five are folded to the worst re-run, so the final tally 559/0/27/0 can only understate.
**LLM 的真实贡献 / what the LLM really contributes.** 改为"LLM 只提原子"后每个模型证出 52–57/67（旧方案十几个），但默认 Houdini 已有 53；LLM 净增量约 0–4 个程序；回溯修复仅在 3/213（开发）与 3/350（新集合）个证明中起作用。
**基准噪声 / benchmark noise.** SV-COMP 有 4 个 NoOverflows 预期标签错误（均有可重放的溢出见证，无工具对其给 TRUE）。

## 4e. 全体分母、同预算复跑与独立基准（v1.03）/ Full denominator, equal-budget rerun and independent benchmark (v1.03)
**为什么必须重做 / why this had to be redone.** §4d 的对照只覆盖前端能接收的 93 个程序（且全部来自 `termination-restricted-15` 一个目录），被拒绝的 72 个（主要在 `termination-15` 中带 `alloca`/`malloc`/语句后 `assume`/提前 `return`）没有基线结果。这个裁剪**不是中立的**：Ultimate 在拒绝集里证明 50 个、我们 2 个。 The §4d comparison covered only the 93 front-end-accepted programs from a single directory; the 72 rejected ones had no baselines, and the exclusion was not neutral — Ultimate proves 50 of them, we prove 2.
**设置 / setup.** 165 个冻结用例 × {Ultimate 0.3.2, CBMC 6.11.0, llmloop 确定性组合}（三个工具见 [5]–[7]，见证格式与校验见 [8, 9]）= 495 个单元，**完整捕获为真**：每个单元的完整命令行、stdout/stderr、wait4 CPU、采样 RSS 与判定均已入库，另有 `protocol.json` 记录冻结哈希与只改驱动的修订说明。三类工具共享 600 s 进程组墙钟上限与 2 GiB 采样组内存上限，workers=4，种子 1。**本轮 llmloop 臂不发起任何远程模型调用**（`remote_model_calls = 0`）：它是"默认配置，默认未证明时才启用既有多项式剖面"的确定性组合，所以下面的差值是**能力差距，不是 LLM 的净贡献**。 495 units, complete capture (commands, streams, CPU, RSS, verdicts retained); identical 600 s / 2 GiB caps; the llmloop arm made 0 remote model calls and is a deterministic portfolio.
**结果 / results.** 165 分母：Ultimate 证明 **135**（反驳 15、资源停止 15）、llmloop **90**（未决 75、资源停止 0）、CBMC **12**。配对 llmloop 对 Ultimate：仅我们 8、仅 Ultimate 53、双方 82、双方都未证明 22，精确 McNemar **p ≈ 3.0×10⁻⁹**，差值 95% CI [−0.358, −0.188]。 Ultimate 135 / llmloop 90 / CBMC 12; paired 8 vs 53, p ≈ 3×10⁻⁹.
**分母效应 / the denominator effect.** 同一批运行在 93 子集上是 **88 对 85**（6 对 3，p = 0.51）——与旧数字同向但**不再显著**；在 72 个被拒程序上是 **2 对 50**。故 v0.99/v1.01 的"91 对 83，p≈0.02"两个来源都要撤回：前端可翻译这一过滤，加上旧运行中 Ultimate 更短的预算。在相同 600 s 与全体分母下方向反转。**"不显著"不等于"没有差异"**，所以这里给区间（事后分析，`scripts/equivalence_v104.py`）：风险差 **+0.032，95% CI [−0.032, +0.097]**，即数据**排除了 10 个百分点以上的双向差异**，但也排除了 5 个百分点级别的优势。可写的表述是"在片段内我们不差于（10pp 意义下）"，**不是**"我们更好"。 On the 93 subset 88 vs 85 (p = 0.51); the paired risk difference is +0.032 with 95% CI [−0.032, +0.097], which excludes a difference larger than 10 points in either direction — and also excludes a 5-point advantage. A post-hoc interval, labelled as such.
**标签分层 / label strata.** 102 个有上游 no-overflow 标签的程序：llmloop **89**、Ultimate **91**（8 对 10，p = 0.81；风险差 **−0.020**，95% CI **[−0.098, +0.059]**，同样只支撑"排除 >10pp"）、CBMC 12（80 对 3，p < 10⁻¹⁵）。63 个无该标签的程序（62 个来自 `termination-15`、1 个在片内）：llmloop **1**、Ultimate **44**（另给 15 个溢出反例、4 个资源停止）、CBMC 0。后者不是空洞的真：Ultimate 在其中 15 个上找到具体溢出，说明这些程序确实带可违反的性质；差距几乎全部落在"超出前端片段"的那一侧。 On the 102 labelled programs 89 vs 91 (p = 0.81, indistinguishable) and 89 vs CBMC 12; on the 63 unlabelled 1 vs 44, where Ultimate also refutes 15 — the gap sits entirely outside the front-end fragment.
**扩样到 400 例（v1.04，E4）后撤回"标签子集上持平" / the labelled-subset parity does not survive the scale-up.** 上面的 102 个标签用例集中在 `termination-restricted-15`（我们最强的语料，90/103 对 92/103）。把冻结协议扩到 **400 例**（v1.03 的 165 按身份 + `termination-crafted` 全部 117 + `termination-crafted-lit` 取 `sha256(name)` 最小的 118；只改驱动，用例与调度哈希逐字节不变，1200 个单元完整捕获）后，同一套配对自助给出：全体 **143 对 224**（风险差 **−0.203**，95% CI **[−0.250, −0.155]**）；**190 个上游标签为 true 的用例 137 对 165**（**−0.147**，[−0.221, −0.079]，p = 1.3×10⁻⁴）；前端可接收的 **284** 个用例 143 对 152（**−0.032**，[−0.074, +0.011]，p = 0.20）。因此：(i) "在有标签子集上与 Ultimate 统计上不可区分"**不再成立**，那是一个窄子集的产物；(ii) 分辨率目标达成（半宽从 ±8pp 到 **±4.3pp**），但可站住的表述只是"**在前端片段内，排除 10 个百分点以上的双向差异；5 个百分点不排除（下界 −7.4pp）**"；(iii) 扩样没有把"不可区分"变成"更好"，而是变成"更差"。在三工具上 400 例的误认证都是 0（llmloop 0/114、Ultimate 0/109、CBMC 0/95），所以差距仍是**覆盖**而不是可靠性。 The 102 labelled cases sit in our strongest corpus; on 400 frozen cases the same paired analysis gives 143 vs 224 overall and 137 vs 165 on the 190 label-true cases (−14.7 points, CI [−22, −8]) — the parity claim is withdrawn, resolution improves to ±4.3 points, and the only defensible statement is the fragment-level 10-point non-inferiority with a −7.4-point lower bound. False certifications stay at 0 for all three tools, so the gap is coverage, not soundness.

**v1.11 之后，这一段的第一句要收窄。** 同一批 400 例上，加上一条不属于原验证器的 Clang/CHC 路径（§4t）之后是 **232 对 224**（p = 0.169，区间 [−0.5, +4.5]pp）："显著落后"不再成立，"优于"仍不成立；原验证器自己的 90/165 与 8/165 独有覆盖不变。 After v1.11 the first sentence above narrows: with a second, non-verifier path added (§4t), the same 400 cases give 232 vs 224 (p = 0.169) -- no longer significantly behind, still not ahead. **v1.12 补测（§4t 末）：** 同一批 400 例，新路径按 600 s 预算重测（默认 211，60 s 与 600 s 逐例相同）后合并 233；再加一个事后选定的 Spacer 选项 `spacer.global`（新路径 222）后是 **239 对 224**（p = 0.00073，区间 [+1.75, +6.0]pp，仅我们 17、仅 Ultimate 2）——原验证器自身的 90/165 与 8/165 不变，这一行仍是事后、同一批用例上的探索性结果。 v1.12 re-measures the same path at 600 s (211; 60 s and 600 s agree) and with `spacer.global` (222): 233 and then 239 vs 224 (p = 0.00073, CI [+1.75, +6.0] points, 17 vs 2 exclusive) -- still post hoc on the same 400 cases, the verifier's own 90/165 and 8/165 unchanged.
**并集 / union.** 任一工具证明 143/165；两个外部工具合计 135；只有 llmloop 证明 8。三工具并起来仍有 22 个未决。 Union 143/165; llmloop-exclusive 8.
**资源 / resources.** 中位墙钟 llmloop 0.776 s、CBMC 1.388 s、Ultimate 8.82 s；最大采样 RSS 483 / 2050 / 2142 MiB；llmloop 无单元触及 600 s 上限（最大 66.76 s），Ultimate 15 个、CBMC 35 个触及。这些是并发分片下的观测值，**不是配对加速比**，也不含模型生成延迟（本轮无模型调用）。 Median wall 0.776 s vs 1.388 s vs 8.82 s; no llmloop unit hit the cap; observed under concurrency, not a paired speedup.
**独立基准 / independent benchmark.** 257 个外部程序 × 2 个工具 = 514 个单元（190 个 NIST CWE190 int64 有上游真值 + 67 个 TACLe）。参考 CBMC 在 NIST 上证明 80、反驳 95、宿主超时 15；llmloop **无条件证明 0、条件性证明 10、UNKNOWN 180、误认证 0**，即"证明但参考未证明"为 0、在上游"有溢出"项上的误认证也为 0。TACLe 的参考判定在 unwind 256 下：TRUE 21、FALSE 3、UNKNOWN 21、内存上限 9、进程错误 11、宿主超时 2，其中 **27 个条目结论相对 unwind 16 改变**——说明 TACLe 的参考标签对展开深度高度敏感，只宜作为一致性子集使用，不宜当单一真值。 Reference CBMC: 80 proved / 95 refuted / 15 host timeouts; llmloop 0 unconditional, 10 conditional, 180 UNKNOWN, 0 false certifications. TACLe at unwind 256: 21/3/21/9/11/2, and 27 verdicts differ from unwind 16 — the reference labels are sweep-depth sensitive.
**结论 / conclusion.** 综合三项：**不能宣称总体优于现有工具**。可站得住的表述是：(i) **在前端片段内（284 例）排除 10 个百分点以上的双向差异，5 个百分点不排除（下界 −7.4pp）**；v1.03 那句"在标签子集上不可区分"已被 §4e 上面的 400 例分析撤回，不得再引用；(ii) 我们的独有覆盖是 15/400（v1.03 的 8/165 分母下）；(iii) 差距集中在超出前端片段的程序（指针/堆/`alloca`/提前返回/语句后 `assume`），属能力边界而非调参；(iv) 可靠性（误认证 0）在独立基准上未被推翻——**瓶颈是覆盖，不是可靠性**。 We cannot claim overall superiority; the defensible claims are 10-point fragment-level non-inferiority at ±4.3-point resolution (the v1.03 labelled-subset parity is withdrawn and must not be cited), 15/400 exclusive coverage, and coverage (not soundness) as the bottleneck.

## 4f. LLM 的净收益与成本（v1.04–v1.05）/ Net benefit and cost of the LLM arm (v1.04–v1.05)
**为什么单列 / why a separate study.** §4e 的对照里 llmloop 臂是确定性组合（`remote_model_calls = 0`），它回答"确定性能力对 Ultimate"，**不回答 LLM 加了多少、代价多少**。旧的 v0.97 数字（开发集 67 个里并集 59 对 Ultimate 56）用的是另一个分母，也没有成本记录。 The v1.03 contrast contains no LLM at all; the old v0.97 numbers use a different denominator and carry no cost accounting.
**设置 / setup.** 冻结的 93 个前端可接收用例；臂 D 直接复用 v1.03 的原始单元（0 次调用）；臂 L 只让模型提**原子**（不提完整不变式、不参与判定），再经 Houdini 弱化与**未改动**的验证器，两相配置与臂 D 完全相同、只多一组 `extra_atoms`；3 个模型 × 每（用例, 模型）3 次重复，温度 0.7，`max_tokens` 6000，重试上限 3、修复轮 ≤2。协议在任何真实调用之前提交（`3f1dbfb`），837 个单元完整捕获：每次请求的完整请求体与响应全文、每次尝试的 HTTP 状态与延迟、`usage` 的 token、端点实际服务的模型串、时间戳，以及每次验证的完整命令行、stdout/stderr、资源与判定。**生成与验证分列记录**：生成另有 900 s 上限，验证沿用 600 s / 2 GiB。 93 frozen cases, arm D reused unchanged with zero model calls, arm L adds atoms only under the same two-phase configuration; protocol committed before the first call; generation and verification capped and reported separately.
**主结果 / main result.** 臂 D 证明 **88/93**。臂 L 按 3 次重复的多数：`deepseek-v4.1-flash-ark` **88**（仅 D 0、仅 L 0）、`gpt-4.1-mini` **85**（仅 D 4、仅 L 1，精确 McNemar p = 0.375）、`claude-sonnet-4-5-20250929` **87**（仅 D 2、仅 L 1，p = 1）。三个模型取多数再并起来：**90/93**，净新增 **2** 个（`McCarthyIterative.c`、`java_Sequence.c`），一个都没丢。 Arm D proves 88/93. Per-model majorities are 88, 85 and 87; the union is 90/93 with exactly 2 net-new programs (`McCarthyIterative.c`, `java_Sequence.c`) and nothing lost. 按**预先写死**的判定规则（净增为 0 才算"未测得"；>0 只有在 p < 0.05 时才可称"有净收益"，且必须同时给成本）：最小 p = 0.375，故本期**不宣称净收益**，只报告净新增 2/93 及其成本。
**成本 / cost.** 三个模型合计 **970** 次调用、**2.91 M** token、**5.27 h** 生成墙钟，换来 2 个净新增证明：平均每个净新增证明 ≈ 485 次调用、1.46 M token、2.6 h 生成。臂 D 的调用数为 0。按模型：`deepseek-v4.1-flash-ark` 309 次 / 1.86 M token / 2.93 h（净新增 0）；`gpt-4.1-mini` 342 次 / 0.33 M token / 0.35 h（净新增 1）；`claude-sonnet-4-5-20250929` 319 次 / 0.72 M token / 1.99 h（净新增 1）。中位每单元调用数为 1。 970 calls, 2.91 M tokens and 5.27 h of generation for 2 net-new proofs (≈485 calls / 1.46 M tokens / 2.6 h each); arm D makes none.
**原子不是白拿的 / atoms are not free.** 加进去的原子会改变 Houdini 的候选集与弱化路径，某些程序因此**失去**本来能证的结论：`gpt-4.1-mini` 每次重复都丢掉臂 D 的 88 个里的 6 个（`DivMinus2.c`、`Ex08.c`、`GCD-1.c`、`Log.c`、`c.01-no-inv.c`、`java_Nested.c`），换成 1 个净新增；`claude-sonnet-4-5-20250929` 每次丢 3 个（含 `GCD2.c`）。只有跨模型取并集才回到 90/93。 Adding atoms changes the Houdini candidate set and can remove proofs: gpt-4.1-mini loses 6 of arm D's 88 in every repeat for 1 gain; only the union restores 90/93.
**稳定性 / stability.** 重复间判定不一致的用例：`gpt-4.1-mini` 12 个、`claude-sonnet-4-5-20250929` 6 个、`deepseek-v4.1-flash-ark` 0 个——最后这个是退化的结果，见下。 Repeat-to-repeat disagreement: 12 / 6 / 0 cases.
**必须披露的退化 / a degenerate arm, disclosed.** `deepseek-v4.1-flash-ark` 在 309 次调用中有 **220 次返回空内容**、226 次撞到冻结的 6000 token 上限（`finish_reason = length`，含推理 token 计量），因此它的"不发原子"等于配置不变，那一臂与臂 D **在构造上相同**，不能读成"原子无用"也不能读成"该模型不行"。为此另开一次**事后追加**的研究（v1.05，`experiments/v103/llm_net16k/`，只把 `max_tokens` 提到 16000、只重跑这两个撞过上限的模型，协议单独冻结并单独提交），结果单列，不并入上面的预注册数字。 One of the three arms was degenerate: 220 of 309 responses came back empty at the 6000 token cap, so that arm equals arm D by construction. A separately frozen post-hoc follow-up re-runs only the two capped models at 16000 tokens and is reported on its own.
**事后追加的 16k 预算（v1.05）/ the post-hoc 16k budget.** 把 `max_tokens` 提到 16000 并只重跑那两个撞过上限的模型（同一批 93 用例、同一提示、同一验证配置，协议单独冻结在 `experiments/v103/llm_net16k/`）：`deepseek-v4.1-flash-ark` 从退化的 88 升到 **90**（净新增 2：`ex3a.c`、`java_Sequence.c`，一个都没丢，p = 0.5，仍 48 次撞上限）；`claude-sonnet-4-5-20250929` 仍是 **87**（仅 D 3、仅 L 2，p = 1）。两模型并集 **91/93、净新增 3**（`ex3a.c`、`java_Sequence.c`、`McCarthyIterative.c`），一个没丢，p = 0.25。该追加研究自身花 **614** 次调用、**4.01 M** token、**7.4 h** 生成。两次合起来：**1584** 次调用、**6.92 M** token、**12.7 h** 生成，换 3 个净新增证明。故 v1.04 的退化臂确实低估了该模型，但**结论不变**：净增仍不显著，且成本随预算单调上升。 At 16000 tokens the previously degenerate model reaches 90/93 (2 net-new, p = 0.5) and the union of the two models reaches 91/93 with 3 net-new (p = 0.25) for 614 calls / 4.01 M tokens / 7.4 h; combined with v1.04 that is 1584 calls / 6.92 M tokens / 12.7 h for 3 net-new proofs. The conclusion does not change.

**与旧数字的关系 / relation to the old numbers.** v0.97 报的"57/67 至少一个模型证出、并集 59 对 Ultimate 56"不再作为本项证据使用：分母不同（开发集，且含前端不可翻译项的处理方式不同）、无成本记录、只有一个温度与一次采样。 §4e 与本节一起给出的结论是：**确定性组合的覆盖决定上限，LLM 在 6k 预算下带来 2/93、在 16k 预算下带来 3/93 的净新增（p 分别为 0.375 与 0.25，均不显著），成本随预算单调上升；不能据此宣称总体优于现有工具。** The deterministic portfolio sets the ceiling; the LLM adds 2/93 at 6k and 3/93 at 16k, neither significant, at a cost that grows with the budget.

## 4g. 语义模型的差分验证（v1.03）/ Differential validation of the semantic model (v1.03)
**为什么需要 / why.** §4e 与 §4f 比较的都是"证明了多少"，没有一节回答"这些证明所依赖的语义模型和真实 C 编译器一致吗"。我们做了两个方向的差分：模型**太宽**（把 C 的未定义行为当成有定义）会导出不成立的结论，模型**太窄**（把合法 C 判成未定义）会白丢覆盖，两者都要查。脚本 `scripts/translation_diff_v103.py`，证据 `experiments/v103/translation_diff/`。 Both directions are checked, not just the convenient one.
**A. 整数语义（`IntegerABI` vs 原生 C + UBSan）/ integer semantics.** 随机生成 1200 个类型化表达式（10 种整型、18 个二元算子、强制转换、三目），每个用例单独起进程在 `gcc 13.3.0 -O0 -fsanitize=undefined -fno-sanitize-recover` 下执行，比较**值**与**是否有定义**：`agree` **1199**、危险方向（模型有定义而 C 未定义）**0**、模型更严 **1**。工程上有一点必须记录：最初叶子都是常量，编译器在**编译期**就把整棵树折叠掉、sanitizer 根本不发射检查，所有用例都会"静默一致"；改为把每个叶子经函数参数传入后折叠不再可能。 Of 1200 generated typed expressions, 1199 agree and **none** are permissive; an earlier all-constant variant was silently folding the whole expression at compile time, which is why every leaf is now passed through a function parameter.
**唯一的不一致是 oracle 不完备，不是模型错 / the one disagreement is an incomplete oracle.** 该例是 `-(unsigned short)(0x7fffffff + (unsigned short)-2)`：中间 `int + int` 溢出，标准判未定义，模型判未定义是对的；而编译器在四种操作数来源（函数参数、`volatile` 局部量、常量初始化局部量、经 `argv` 传入）下都不报错、给出回绕值。故**原生差分只能证伪、不能证全**，位精确证据仍落在 CBMC 复核（§4c）上。 The expression really does overflow `int` per the standard, yet the sanitizer stays silent in all four operand provenances: native differentials refute, they do not verify.
**B. 循环翻译（`translate_c` + 具体重放 vs 原生返回值）/ loop translation.** 生成 80 个片段内程序 × 16 个输入（12 个小值 + 4 个刻意放到 `int` 边界）：域内 **1095/1095** 与原生返回值完全一致，`value mismatch` **0**，80/80 通过前端；185 次越界被执行拦下，单列为"越界"，不计为翻译错误——它们正是证书里 no-overflow 义务要排除的区域。 1095 in-domain trials agree exactly, zero mismatches; 185 boundary trials are reported separately.
**覆盖边界（必须说明）/ scope.** 这两项覆盖 `llmloop/c_integers.py` 与 `llmloop/c_frontend.py`；165 例对照实际使用的 `scripts/svcomp_translate.py` **没有**做语义差分，只做过接受/拒绝判定的一致性核对（165/165，见 §4i 与 `docs/UNSUPPORTED_AND_JUMPS.md`）。因此"翻译保语义"在这条路径上**未直接测量**，不作为已验证事实使用。 The 165-case pipeline's own translator is not semantically differenced; only its accept/reject decisions were reproduced.

## 4h. 组件消融（v1.03）/ Component ablation (v1.03)
**为什么做 / why.** §4e 的 165 例对照只跑了**一个**配置。把配置拆开、每次只关掉一个部件，才能说清"90 个证明"里各部分各负责什么，也才能回答"这些证明是关于 C 的还是关于理想整数的"。协议在运行前冻结（`experiments/v103/ablation/protocol.json`，含被运行模块的 sha256，代码一改就失效），6 个臂 × 165 例，时限、资源上限、随机种子与其余配置完全相同。 Six arms, one component off each, frozen protocol hashing the modules it runs.
**结果 / results.**

| 臂 | 关掉的部件 | TRUE | UNKNOWN | UNSUPPORTED | 相对 full |
| --- | --- | --- | --- | --- | --- |
| `full` | 冻结配置（默认剖面 + 多项式回退 + ghost 入口值） | **90** | 11 | 64 | — |
| `no_poly` | 去掉多项式回退 | 88 | 13 | 64 | −2 |
| `no_ghost` | 参数被改写时不保留入口值 `p__in` | 88 | 13 | 64 | −2 |
| `rounds_1` | Houdini 不动点只走一轮 | 57 | 44 | 64 | **−33** |
| `runs_1` | 采样从 60 次降到 1 次 | 77 | 24 | 64 | **−13** |
| `math` | 把类型化 C 义务换成无界整数（可靠性消融） | **96** | 5 | 64 | **+6** |

`full` 臂独立复现 **90**（与 §4e 的冻结运行完全一致），这是对驱动改造的一次内部一致性检查。 The `full` arm reproduces the frozen 90 exactly.
**读数 / reading.** 主干是 Houdini 不动点（少 33 个）与采样量（少 13 个）——候选原子既要有足够的观测，也要有多轮弱化才能收敛。多项式剖面与 ghost 入口值各值 2 个程序（`DivMinus2.c`/`Ex08.c` 与 `DivMinus2.c`/`PastaB16.c`）。`UNSUPPORTED` 在所有臂上恒为 64，符合预期：除 ghost 外这些部件都作用于翻译之后的阶段。 The fixpoint and the sampling budget dominate; the polynomial profile and ghost entry values are worth 2 programs each; `UNSUPPORTED` is constant at 64 because these parts act after translation.
**`math` 臂是可靠性消融，不是性能消融 / the `math` arm is a soundness ablation.** 把义务放到无界整数上会多证 **6** 个（`McCarthyIterative.c`、`MinusUserDefined.c`、`b.03-no-inv_assume.c`、`b.09-no-inv_assume.c`、`ex3a.c`、`java_Sequence.c`），一个都不丢——但这 6 个结论**不是关于 C 程序的**：无界整数上不成立的回绕恰好是没有被排除的那部分行为。所以类型化语义不是"白付的代价"，它决定结论属于 C 还是属于理想整数；若按 `math` 报数，覆盖率会从 90 抬到 96，代价是结论不再支撑 no-overflow 这个性质。 Unbounded integers would raise coverage from 90 to 96 with nothing lost, but those six verdicts would not be about the C program; the typed obligations are what make the claim a claim about C.
**与 §4f 的交叉 / where this meets the LLM result.** 那 6 个里有 2 个（`ex3a.c`、`java_Sequence.c`）正是 §4f 中 LLM 臂在**类型化语义下**拿到的净新增。两者不矛盾：这些程序恰好落在"理想整数可证、类型化义务是瓶颈"的边界上，LLM 的原子在类型化语义内把缺口补上了。这也解释了为什么 LLM 的净增量小而不稳定——它要补的正是最难的一类缺口。 Two of the six are exactly the LLM's typed net-new cases from §4f: these programs sit on the ideal-integer/typed-C boundary, and the LLM closes that gap within typed semantics.

## 4i. 含跳转的循环与 UNSUPPORTED 的处置（v1.03）/ Loops with jumps, and what UNSUPPORTED means (v1.03)
**UNSUPPORTED 的含义 / what it means.** 它是**前端拒绝**，不是判定：没有产生任何验证条件，不进入 `TRUE` 计数，也不构成对程序的任何断言。比较分母永远是冻结全量，UNSUPPORTED 一律算"未证明"。因此它只会**低估**覆盖率，不带来可靠性风险。 It is a front-end refusal, not a verdict: it never enters the `TRUE` count and can only understate coverage.
**语料里其实没有 `goto` / there is no `goto` in this corpus.** 165 例的静态统计（整份翻译单元，不只 `main`）：`goto` **0**、`switch` **0**、循环内 `break` 4、`continue` 0、循环内 `return` 17（其中仅 1 例落在 `main`）、嵌套循环 46、主循环在被调函数里 42。 Zero `goto`, zero `switch`; "jumps" here means only `break` and `return`.
**拒绝理由与跳转的关系 / why cases are rejected.** 64 个 UNSUPPORTED 分三类：堆/外部调用 30（22 `alloca` + 8 `malloc`）、假设不在前缀 20、函数体内非末尾 `return` 14。含跳转的 21 例中 **20 例先因堆调用被拒**，只有 1 例（`AlternKonv.c`）是因 `return` 被拒——**跳转从来不是唯一的拦路原因**。 Of 21 cases containing jumps, 20 are already excluded for heap calls; exactly one is blocked by the in-body return.
**归一化的位置问题 / the normaliser is too late.** 仓库自带受信任的归一化 `jump_eliminate`（break/continue/循环内 return 改写为标志变量，`for`/`do-while` 展开，由原生差分测试守护），`houdini_loops._prepare` 也确实调用它；但流水线是"先翻译、后归一化"，而 `svcomp_translate` 在翻译阶段就拒绝函数体内任何 `return`。把归一化提到翻译之前后，那 14 例里 **2 例**（`AlternKonv.c`、`ex3b.c`）变为可翻译，另 12 例仍因 `alloca`/`malloc` 被拒。故跳转限制在这份语料上的净代价是 **2/165**，且不需要新理论，只需调整关口顺序；这 2 例能否在 600 s 内证成尚需另测，**不折算为覆盖率增益**。 Moving the normaliser before the translator recovers 2 of the 14; the other 12 are heap cases regardless. Net cost of the jump restriction here is 2/165, not yet converted into coverage.
**64 与 §4e 的 72 为什么不矛盾 / why this 64 and §4e's 72 are both right.** 两个数来自**两个配置**：§4e 的对照跑的是可达性（`unreach-call`）配置，翻译阶段拒绝 **72** 例、另有 3 例翻译通过但未证出；§4i 与 §4j 的证书链跑的是**无溢出**（no-overflow）配置，该配置按定义**丢弃源码里的断言**（断言不属于这条性质），于是**恰好 8 例**原本卡在"没有断言"上的用例被接收，随后 8 例全部未证出。所以 64 + 11 = 72 + 3 = **75**，同一批未证明用例，只是有 8 例在"被拒"与"证不出"之间换了位置。这不是两个口径的混淆，而是同一条流水线在两套性质下的可核对的算术。 The two numbers come from two configurations and reconcile exactly: 64 + 11 = 72 + 3 = 75, with eight cases moving from "rejected" to "reached the prover and failed".
**明确不声称 / not claimed.** `goto` 循环（后向跳转、不可归约控制流）与 `switch` **不支持**；本语料无此形态，故无实测数字；遇到时结果是 UNSUPPORTED，仍不会被误判为 `TRUE`。详见 [`docs/UNSUPPORTED_AND_JUMPS.md`](../docs/UNSUPPORTED_AND_JUMPS.md)。 Backward `goto` and `switch` are unsupported and unmeasured here; the outcome is still UNSUPPORTED, never `TRUE`.

## 4j. 不变式的第三方复核：SV-COMP witness（v1.04）/ Third-party checking of the invariants (v1.04)
**为什么做 / why.** 本工作的独有主张是"给出可被检查的证书"，而在 v1.03 之前，这张证书只被**我们自己的脚本**复核过——`cert_recheck_flat_v103.py` 是自家 VC 生成器加自家证明规则，CBMC 只是引擎（§5b 第 4 条）。这在评审眼里等于没有外部检验。SV-COMP 生态认可的独立方式是**正确性见证（correctness witness）**：把不变式写成程序上的断言集，交给一个**没有参与证明**的验证器，让它只凭见证重新判定。 The unique claim is a checkable certificate; before v1.04 it was checked only by our own script, which is not an external check.
**做法 / what was run.** `scripts/witness_v104.py` 把每个已证明用例的**每循环不变式**导出为 SV-COMP YAML 见证（`invariant_set`，`format_version` 2.0，性质 `CHECK( init(main()), LTL(G ! overflow) )`），交给 **CPAchecker 4.2.2**（`--witnessValidation`）与 **Ultimate 0.3.2**（`--validate`）独立复核。语料、证明、不变式全部冻结；两个校验器与我们的实现没有共享代码，且 `--witnessValidation` 会**逐个检查不变式本身**，不是只看程序的可达性。 Two unrelated validators re-derive the property from the witness alone.
**三个只靠探测才能定下的事实 / three facts that documentation gets wrong.** (i) 方言必须是 `invariant_set` + `format_version 2.0`：CPAchecker 4.2.2 只有 `AutomatonWitnessV2d0Parser`，0.1 报 "not supported"、2.2 抛 `NoSuchElementException`；(ii) **列号从 1 算**：格式定义是 0 基、pycparser 报 1 基，CPAchecker 两种都接受，Ultimate 在 0 基下报 `ERROR`；(iii) 入口是 `--witnessValidation --witness --spec --64`，把 SV-COMP 包装器的 `correctness-witness-validation--overflow.properties` 喂给 `--config` 会让它把合法 YAML 判成"格式不支持"。这些是**探测器**（run 45009866409）定下的，不是文档。 Settled by probe, not by documentation: the dialect, column base 1, and the `--witnessValidation` entry point.
**非空洞性 / non-vacuity.** 任何通过率之前，先用同一命令行验证一个**真**不变式（期望 TRUE）与一个**假**不变式（期望 FALSE）。run 45016384532 的 control 里两个校验器各自真→TRUE、假→FALSE。这一关同时排掉两个方向：没有它，通过率测的是"我的转写对不对"；**而假不变式被驳倒，才说明 TRUE 是"我们的不变式成立"而不是"校验器自己把程序证了一遍"**。 Without a rejected false invariant, a TRUE says nothing about whose invariant was checked.
**覆盖 / what the 165 cases yielded.** 90 个证明全部导出为见证，共 **121 条循环不变式**；没有任何证明因为"导不出"而丢失。其余 75 例没有见证，且原因不含糊：**64 例被前端拒绝**（22 `alloca`、8 `malloc`、20 条假设不在前缀、14 例函数体内非末尾 `return`，即 §4i 的 64），**11 例翻译通过但两个相位都未证出**。90 + 64 + 11 = 165，与 §4e 的 llmloop 列（90 TRUE / **11** UNKNOWN / **64** UNSUPPORTED）**逐项相同**——导出器没有引入任何判定漂移。 All 90 proofs became witnesses; the 90/11/64 split reproduces the frozen study's llmloop column exactly, so the exporter introduces no verdict drift.
**结果 / results.**

| 校验器 | 判定成立 | 未决 | 未校验 | 驳回 | 确认的不变式 |
| --- | --- | --- | --- | --- | --- |
| CPAchecker 4.2.2 | **74** | 13 | 3 | **0** | 89 / 121 |
| Ultimate 0.3.2 | **90** | 0 | **0** | **0** | **121 / 121** |

**没有任何一个见证被任何一个校验器驳回**，这是本节唯一的核心结论；而 **Ultimate 把 121 条不变式全部确认了**——不是 90 例里的大多数，是一条不落。缺口全部点名、不留"其余"：13 例 CPAchecker 未决（其中 10 例给了 600 s、用掉 570–576 s 仍未判定，所以是"难"而非"被截断"）；**3 例 CPAchecker 未校验**（`NO_24.c`、`Nested-2.c`、`Swingers.c`），不是预算不够，而是它们在 CPAchecker 那一步会让宿主杀掉整个 runner（exit 143，之后每一步都被跳过），三种预算下都复现。**No witness was rejected by either validator**, and Ultimate confirmed all 121 invariants; the three cases CPAchecker never ruled on are host-killers, not budget victims.
**"没轮到"不是"没通过" / not reached is not the same as not passed.** 上表那 3 例原本记为"两个校验器都未校验"，其实只是**顺序问题**：流水线固定先跑 CPAchecker，而它恰好是会打死宿主的那一步，Ultimate 从来没轮到。把那一步关掉、只跑 Ultimate（600 s、单 worker、同一批见证），**整个运行 4 分 45 秒结束，三例全部 TRUE，用时 9.5 / 11.3 / 13.2 s**。一个能让宿主机崩掉的东西，9.5 秒就查完了——这是"查比找便宜"最锋利的一次演示，也是一个方法论提醒：把验证器的执行顺序当成无关细节，会把"没跑到"记成"过不了"。 The three were never Ultimate's failures: skipping CPAchecker's phase decides all three in 9.5–13.2 s.
**查比找便宜两个数量级 / checking is two orders cheaper than finding.** 上表 13 例 CPAchecker 未决的见证，**Ultimate 全部判定成立，耗时 7.5–132.7 s**；其中 5 例（`DivMinus2`、`Log`、`LogAG`、`b.06`、`b.14`）**Ultimate 自己的验证器在相同的 600 s 上限内没有证出来**。这不是"Ultimate 不会做这些程序"，而是"给出不变式之后，检查它比寻找它便宜得多"——也正是本工作主张证书值得输出的实际理由。 All thirteen were confirmed by Ultimate in 7.5–132.7 s, five of them cases Ultimate's own verifier could not close in 600 s: checking a given invariant is far cheaper than finding one.
**明确不声称 / not claimed.** 本节**不**证明证明规则可靠（§5b 第 4 条仍然成立），**不**声称对任意输入无条件成立（`main` 断言了证明器假设的参数范围）；CPAchecker 一侧的 3 个未校验用例**不算进任何通过率**（Ultimate 一侧没有未校验用例，分母就是 90）。 This does not establish soundness of the proof rule and is conditional on the parameter bounds; the three cases CPAchecker never ruled on are excluded from its rate.

## 4k. 工业代码上的覆盖边界（v1.04 E3）/ The coverage boundary on industrial code (v1.04 E3)
**为什么做 / why.** 前九节的对照都在 SV-COMP 的程序上，它们回答"同一族程序里我们比基线如何"，回答不了"这段方法能覆盖多少真实代码"。审稿人一定会问后者，而语料内部没有数字可答。 For all the comparison above, nothing said how much real code this covers.
**做法 / what was run.** 四个基座按**归档哈希**钉住（busybox 1.36.1、openssl 3.2.1、sqlite 3450100 源码树，`sqlite3.h` 取自同版本 amalgamation、aws-c-common 0.9.15），每个项目跑它自己的配置步骤。文件在**任何验证结果之前**按项目内相对路径的 sha256 升序抽样，共 **892 个**（`experiments/v104/industrial/protocol.json`，逐文件哈希）。四级分母严格嵌套：**有循环的函数 ⊇ 语法片段内候选 ⊇ 前端接受 ⊇ 证出**；参数取界用参数类型的完整范围（走 `desugaredQualType`，所以 `u64` 按 `unsigned long long`），不收窄窗口。 Four bases pinned by archive hash; 892 files sampled by path hash before any result; four strictly nested denominators.
**结果 / results.**

| 项目 | 文件 | 解析 | 函数 | **含循环** | **片段内** | **证出** |
| --- | --- | --- | --- | --- | --- | --- |
| busybox | 323 | 323 | 1308 | **501** | 4 | 0 |
| openssl | 400 | 398 | 3644 | **506** | 2 | 0 |
| sqlite | 128 | 128 | 3422 | **917** | 2 | 0 |
| aws-c-common | 41 | 41 | 570 | **161** | 0 | 0 |
| **合计** | **892** | **890** | **8944** | **2085** | **8** | **0** |

**2085 个含循环的函数里 2067 个（99.1%）第一处阻塞是内存**（指针/数组/成员），7 个是调用，3 个是 `goto`：这段方法的语法片段在工业 C 里占 **0.38%**。八次尝试全部失败，逐条点名：`NO_SAMPLES` 1（采样没走到循环头）、前端拒绝 5（体内自定义宏、漏判的调用、返回类型是项目 typedef、`assert()` 调用、体内局部变量用项目 typedef）、`STUCK` 2（未初始化局部变量、局部变量声明成 typedef 名）。**没有一条是"不变式难找"。** Of 2085 loop-bearing functions, 2067 are stopped first by memory; 8 reach the fragment, 0 are proved, and not one of the eight failed because an invariant was hard.
**这条最要紧的一层 / the part that matters.** v0.79 手写认证的两个 busybox 函数（`gcd`、`isqrt`）恰好都在这 8 个里，自动抽取失败的原因正是当年手工补的那两处：`gcd` 的 `unsigned int t;` 被改成 `t = 0`，`isqrt` 的 `do-while` 被改写成带计数器的 `while` 并补了三条不变式。那两张证书的真实成本是**改写**，而改写是人工的、此前没有计入任何分母。E3 计入后是 **0/8**。 The two functions v0.79 certified by hand are among the eight, and they fail for exactly the two edits that hand transcription made: the certificate's cost was rewriting, and rewriting was never counted.
**明确不声称 / not claimed.** 本节不说方法在片段内不好用（§4e 的 400 例是另一件事），不说这八个函数的溢出性质为假（只是未被证明），也不做第三方见证复核（§4j 在 SV-COMP 语料上做）。样本是 892/1221 的哈希前缀。 This says nothing about quality inside the fragment, nothing about the eight functions' actual overflow behaviour, and is not a witness check.


1. **译写缺陷（v0.76）**：Code2Inv 译写丢弃声明初始值，28 个程序结果无效，已更正并只重跑受影响部分后合并。 2. **提示覆盖（v0.74）**：Study W 首次运行因旧提示函数覆盖而无效，已重跑。 3. **解释器缺陷（v0.74）**：负数操作数中止采样；修复后拟合器结果不变。 4. **portfolio 信封缺陷（v0.68）**：`@rel` 被拒，已修复并对同批生成重验。 5. **CBMC 基线缺陷（v0.70/v0.73）**：常量边界循环展开不足，已修复。 6. 拟合器基函数（含 min/max）和 Houdini 候选空间在看过 Code2Inv 的失败后加入，**不是纯留出**；新增 min/max 基后在全新种子的合成语料上无回退（循环树 16/27、关系型 16/22、if-循环 6/19）。 7. 每个 LLM 研究每程序 1 次采样（WM 另有 2 次重复，见 v0.77 报告）；无多重比较校正；无加速声明。 8. **存量认证失效（v0.91）：** 695 条存量认证中 8 条在当前验证器下不再成立（形参修改缺陷）；留出集首轮 Ultimate/CPAchecker 因内存耗尽作废并重跑。 9. **超额结论撤回（v1.03）：** v0.99/v1.01 报的"93 项上 91 对 83（p≈0.02）"撤回。原因是分母只取前端可接收的 93 项（且同一目录）、以及旧运行中 Ultimate 预算更短；在 165 全体分母与相同 600 s 下为 90 对 135（p≈3×10⁻⁹），93 子集为 88 对 85（p=0.51）。同时披露：驱动为适配 6 h 作业上限做了分片改造（仅改驱动，用例/排程/命令行/上限/种子/结果派生均不变），改动前已写入 `protocol.json` 的 `protocol_amendment` 并重算驱动哈希。 9. **Retracted over-claim (v1.03):** 91 vs 83 on 93 cases is withdrawn; on the full 165 with equal budget it is 90 vs 135 (p≈3×10⁻⁹) and 88 vs 85 on the 93 subset (p=0.51). The driver was also sharded for a 6 h job cap (driver only; cases, schedule, command lines, caps, seed and outcome derivation unchanged), recorded in `protocol_amendment` before any run. 10. **LLM 净收益与采样（v1.04）：** 新增的 LLM 对照在 93 个用例上为"净新增 2/93、p ≥ 0.375"，按预先登记的规则不宣称净收益；三个模型中有一个（`deepseek-v4.1-flash-ark`）因 6000 token 上限在 309 次调用里返回 220 次空内容而退化，该事实已连同 16k 预算的事后追加研究（v1.05）一并披露，不并入预注册数字。原子还会**移除**臂 D 已有的证明（`gpt-4.1-mini` 每轮丢 6 个），故未采用"多加原子总不会更差"的表述。 10. **LLM net benefit and sampling (v1.04):** 2 net-new of 93 with p ≥ 0.375, so no net-benefit claim; one arm was degenerate at the 6000 token cap and is disclosed together with a post-hoc 16k follow-up; atoms can also remove proofs. 11. **第三方复核的缺口与顺序（v1.04）：** §4j 的 90 个见证里，**Ultimate 全部 90 例拿到判定、121 条不变式全部确认**；CPAchecker 为 **74 成立 / 13 未决 / 3 未校验**。那 3 例（`NO_24.c`、`Nested-2.c`、`Swingers.c`）不是被预算截断，而是在 CPAchecker 那一步会把宿主进程杀掉（exit 143，同一步之后全部 `skipped`），1800 s / 900 s / 300 s 三种预算下都复现。更要紧的是**披露一个顺序陷阱**：它们原先记为"两个校验器都未校验"，实际只是流水线先跑 CPAchecker、Ultimate 没轮到；只跑 Ultimate 时三例在 **9.5 / 11.3 / 13.2 s** 内全部 TRUE。CPAchecker 的 13 例未决里，10 例在 600 s 预算下用掉 570–576 s，属"难"而非"截断"。**未校验的 3 例没有被算进 CPAchecker 的任何比率**，比率的分母在任何地方都不含它们。 Ultimate has a verdict on all ninety witnesses and confirms all 121 invariants; CPAchecker has three cases it never ruled on because its own phase kills the host, and the discovery that matters is that running Ultimate alone decides them in 9.5-13.2 s. Those three are excluded from every CPAchecker rate; thirteen CPAchecker unknowns are hard rather than truncated.
12. **工业覆盖的负结果（v1.04 E3）：** §4k 的 892 个工业文件里，2085 个含循环的函数只有 8 个进入语法片段、0 个证出；2067 个第一处阻塞是内存。八条失败没有一条是"不变式难找"。同时披露：v0.79 手写认证的两个 busybox 函数（`gcd`、`isqrt`）就在这 8 个里，自动抽取失败的原因正是当年手工补的两处改写，说明那两张证书的成本包含未计分母的人工改写。 12. **Industrial negative result (v1.04 E3):** 8 of 2085 loop-bearing functions reach the fragment and none is proved; 2067 are stopped by memory. The two functions v0.79 certified by hand are among the eight and fail for exactly the edits hand transcription made.

## 4l. 留出集与社区基准（v1.04 E2）/ Hold-out and the community's own suites (v1.04 E2)
**这一节记的是"当时"能做到什么；它的第一句理由是错的，v1.05 已改。** 我们当时以为上游 `sv-benchmarks` 的 `master` 仍是我们 pin 的 `2e1723f`，因此没有"更晚加入"的程序可用——实际那个仓库 2021 年就已归档，README 指向 GitLab，活着的集合在我们 pin 之后新增了 7,072 个 no-overflow 用例（§4m）。**That premise was wrong and §4m replaces it:** the GitHub mirror is archived at our pin, and the live collection added 7,072 no-overflow cases since；`c/loops` 与 `c/loops-crafted-1`（119 例）从未被翻译过，但只声明 `termination`/`unreach-call`，**没有 no-overflow 标签**；Code2Inv 是断言安全性、输入语言不同。这三个来源各自为什么不成，审计 §4.8(a) 逐条写了。
**41 例预注册排除 / a pre-registered exclusion set.** 400 例研究在 `termination-crafted-lit` 的 159 个里取 sha256(name) 最小的 118 个，规则在任何结果之前冻结；**补集 41 例**因此不可能被结果影响，且从未被翻译、从未进过任何提示（16 个 `true`、25 个 `false`）。同一目录、同一工具、同样的 600 s / 2 GiB：

| 工具 | 证明 | 反驳 | 未决 | 资源停止 | 误认证 |
| --- | --- | --- | --- | --- | --- |
| **本工作** | **11** | 0 | 30 | 0 | **0 / 25** |
| Ultimate 0.3.2 | 12 | 24 | 0 | 5 | 0 / 25 |
| CBMC 6.11 | 2 | 23 | 15 | 1 | 0 / 25 |

配对 **11 vs 12**（仅我 2 / 仅它 3，精确 McNemar **p = 1**，差值 95% CI [−0.122, +0.073]）。**25 个"确实会溢出"的用例上我们一次都没有说 TRUE** —— 这是留出集上最要紧的一格。同族对照说明它不比开发集容易：开发用的 118 例上 33/118（28.0%）对 41/118（34.7%），留出 41 例上 11/41（26.8%）对 12/41（29.3%）。11 个证明全部导出为 SV-COMP 见证并交两个校验器复核：**Ultimate 11/11 例、13/13 条不变式确认，CPAchecker 8 例成立 / 3 未决 / 0 驳回**，即"没见过的程序上做出的证明，别人独立检查后结论一致"。
**社区基准 / the ten `c/loop-*` suites, 203 cases.** v1.03 的 165 例全是 termination 套件，这是最可能被审稿人质疑的一点。十个套件整体跑（属性按用例声明的 `unreach-call` 或 `no-overflow`）：

| 工具 | 证明 | 反驳 | 未决 | 资源停止 | 误认证 |
| --- | --- | --- | --- | --- | --- |
| **本工作** | **50** | 0 | 153 | 0 | **0 / 34** |
| Ultimate 0.3.2 | 92 | 34 | 43 | 33 | 0 / 34 |
| CBMC 6.11 | 22 | 34 | 114 | 33 | 0 / 34 |

全体落后（50 vs 92，p = 6.5×10⁻⁷；对 CBMC 50 vs 22，p = 1.3×10⁻⁴），**但 15 个证明 Ultimate 拿不到**，且集中在社区最经典的套件：`loop-lit` **7 vs 6**（7 个全部仅我：`afnp2014`、`cggmp2005`、`cggmp2005b`、`gj2007`、`hhk2008`、`jm2006`、`jm2006_variant`）、`loop-new` **4 vs 3**（`count_by_1`、`count_by_1_variant`、`count_by_2`、`gauss_sum` 全部仅我）、`loop-simple` **6 vs 4**（`nested_5` 是 Ultimate 超时、`nested_6` 是它报错）、`loop-invariants` 7 vs 7 持平；而 `loop-industry-pattern` **0 vs 18**、`loop-zilu` 13 vs 22、`loop-acceleration` 9 vs 17 —— 数组与指针族全军。**115 个用例被前端拒收，理由逐条可点名**：31 条"假设不是变量对常量的合取"（`assume(i < n)` 这种）、29 条数组或指针、**25 条"没有断言"**（这些用例的性质是 termination，我们没有可检查的目标）、8 条语句后的 `assume`、7 条 `goto`、7 条浮点、3 条提前 `return`、2 条调用、1 条 `label`、1 条 `malloc`、1 条非确定赋值。差距来自哪里，这两个数字比"落后 42 个"说得更清楚。
**明确不声称 / not claimed.** 41 例与开发集**同族**，只支持"没有针对这些程序调过"，**不**支持"能推广到另一个总体"；203 例里 196 个曾被早先实验翻译过，所以是"社区基准总体"而非留出集；属性是混合的，跨工具比较的口径是"各工具按该用例声明的性质"。前沿数字不支持任何"更好"的表述。 The 41 are same-family, so they support "not tuned to these programs" and not generalisation to another population; 196 of the 203 were translated before, so the suites are a population, not a hold-out; the property is per case.

## 4m. pin 之后的上游新增（v1.05 E2 完整版）/ What the community added after our pin (v1.05 E2)

**先把上一节的前提推翻：留出集不是不存在，是我们查错了仓库。** `sosy-lab/sv-benchmarks`（GitHub）在
我们的 pin `2e1723f`（2021-10-03）处**归档**，README 指向 GitLab；活着的集合是
`sosy-lab/benchmarking/sv-benchmarks`，到 `5092e58a`（2026-11-20）时 `c/` 下的路径从 130,724 涨到
**184,209**。这些程序是在这个工具存在之后、由不知道它存在的人写的，正是 E2 要的东西。

**普查（`scripts/scan_upstream_v105.py`，判定无关）。** 三条规则在任何求解器启动前写死：
被集合自己的 `c/*.set` 列出、声明 `no-overflow.prp` 且带 `expected_verdict`、`input_files` 在 pin 上不存在。
得到 **7,072 个**新增 no-overflow 用例、**51 个目录**。跑集是其中 **265 个**：pin 上根本不存在的四个目录
（118）+ 非线性不变式四目录（147），**154 true / 111 false**——本仓库第一个不是一边倒的留出集。
其余 6,807 个只记入普查、不跑，理由在下面逐条点名。

**前端只接得住 24%。** 冻结的 `svcomp_translate.py` 在 265 例上：接住 **64**（24.2%），拒收 201——
47 个 pycparser 读不了内联 glibc 的 `.i`、45 个体内有调用（`recursified_*` 的递归辅助）、44 个数组或指针、
29 个 `main(int argc, char **argv)`、14 个提前 `return`、13 个语句后的 `assume`、4 个假设形式、
3 个非确定赋值、2 个浮点。这 64 例的标签是 **61 个 false / 3 个 true**：片段把数组与指针挡在外面，
而"有界循环且不溢出"的程序通常正是靠它们写的。**所以这一批测的是可靠性，不是证明能力。**

| 工具 | 证明 | 反驳 | 未决 | 资源停止 | 出错 | 与标签不一致 |
| --- | --- | --- | --- | --- | --- | --- |
| **本工作** | **1** | 0 | 63（+201 前端拒收） | 0 | 0 | **0 / 61** |
| Ultimate 0.3.2 | 70 | 70 | 37 | 74 | 14 | **0 / 140** |
| CBMC 6.11 | 10 | 39 | 45 | 157 | 14 | 12 / 22 |

配对 **1 vs 70**（仅我 0 / 仅它 69，精确 McNemar **p = 3.4×10⁻²¹**）；对 CBMC 1 vs 10（p = 0.012）。
唯一的证明是 `termination-nla/dijkstra2-both-nt`，标签 true。**61 个"确实会溢出"的用例上一次 TRUE 都没有**——
连同 §4l 的 25 个，本工作在所有没见过的语料上共 **86 个负例、0 次误认证**。
Ultimate 在它判定的 140 例上**与标签 140/140 一致**，这同时也是这次跑的体检：性质或 ABI 拿错的话，
不可能两个方向都零错误。CBMC 在 12 个 `recursified_*` 上把 true 判成 FALSE，那是这批语料的已知问题，
不是本工作的结论。

**不跑的那 6,807 个。** `Juliet_Test` 6,156（CWE190/191 的 `_bad`/`_good` 配对，全场唯一真正平衡的标签集）
全部是 `main(int argc, char **argv)` 的 harness——随机 12 例实测、12 例都死在这里；`pthread-*` 约 400 个是并发；
`weaver` 146 个是变异体，拒收理由是"不支持的非确定赋值"。这是抽样加点名，不是普查，按抽样写。

**明确不声称 / not claimed.** 不声称覆盖了 7,072 个（跑 265、接住 64、证出 1）；不声称这批语料平衡
（61:3，且 3 个正例里 2 个是把上界设成 1 的 `valuebound1`）；不声称去重后的独立样本量（64 例只对应
40 个程序，4 个程序各带 7 个变体）；不声称这是"SV-COMP 之外"的语料——它仍在 SV-COMP 里，只是在我们
pin 之后才加进去。唯一能说的一句话是：**在别人写的、我们没见过的程序上，我们没认证过一个错的东西，
而这也是我们在这批语料上唯一站得住的结论。** We prove 1 of 265, refuse 201 at the front end, and
certify nothing false on 61 unseen cases where overflow is reachable; Ultimate decides 140 of them and
agrees with every label, which is also the run's own sanity check. No coverage claim.
**这个分母还要再拆一次 / the denominator splits again:** 201 例在翻译阶段就被拒收，64 例被翻译，
其中 28 例的译文带一个自由变量，所以**真正进入验证的是 36 例**（§4s）。 Of the 265, 201 are refused
at translation and 28 of the 64 translations carry a free identifier, so 36 are genuinely verified.

## 4n. 让模型写契约而不是写材料（v1.05 E6）/ The model writes the contract, not the proof material (v1.05 E6)

**为什么换任务形状 / why the shape changed.** §4f 的臂 L 让模型提**原子**，再由 Houdini 弱化成候选、由未改动验证器逐个检查。那一臂的代价写在 §4f 里：原子会改变候选集与弱化路径，`gpt-4.1-mini` 每次重复都丢掉臂 D 的 6 个、只换 1 个净新增，三个模型并起来 90/93、净新增 2、p = 0.375。**原子是必须被验证器"磨"的材料**，它的价值取决于磨的路径，于是"模型提得好不好"与"Houdini 怎么走"永远纠缠在一起。E6 换掉这个纠缠：不问"哪条不变式成立"，而问"**参数在多宽的盒子里，这段程序不会出现未定义行为**"——模型给每个参数一个区间，定理变成**有条件的**：`no UB for every input in the box`。模型输出**仍然不是证明**：盒子里的每个取值仍由**未改动**的验证器检查，盒子写得再松也不会让一次溢出通过。被改动的只有"要证什么"，不是"怎么证"。 The v1.04 atom arm had to fight the Houdini weakening path; here the model states a parameter box and the unchanged verifier proves the property inside it, so the theorem is conditional on the box and the two arms no longer share a confound.

**分母 / population: 83 例、747 单元，标签一个都没筛.** 入口规则在任何模型调用之前写死、且不看任何判定：取两个 v1.04 研究里 (i) 前端翻译成功、(ii) 冻结管线**在声明边界上没证出**的单元，得 101 个；再按**纯结构**规则去掉 18 个"声明盒子里没有任何正宽度区间"的单元（`__z: [0,0]` 等于把参数当常数，任务对它们无法提出），逐条记在协议的 `no_room` 里（`loopbench` 17 / `upstream2026` 1；标签 12 false / 6 true）——**被排除的 6 个正标签是排除的代价，不是筛选的结果**。余下 83 例：`loopbench` 21（9 false / 12 true）、`upstream2026` 62（60 false / 2 true），× 3 模型 × 3 次重复 = 747 单元。注意这个构成：62/83 来自我们 pin 之后上游新增的用例，所以这一臂同时是对新语料的第二次检验。 101 units satisfy the entry rule, 18 are dropped by a purely structural rule (no interval of positive width to shrink), leaving 83 cases / 747 units; 62 of the 83 are post-cutoff additions.

**任务的天花板必须计数，不能回避 / masked reachable overflow.** 83 例里 **69 个的标签是 `false`**——程序在声明范围内**真的会**溢出。一个"证出"了这类用例的契约不是找到了证明，是**排除了会溢出的输入**。这不是不健全：结论本来就以盒子为条件，工具在盒子里没做错任何事。它是这个任务的固有风险，所以摘要把它单列一栏（"掩盖可达溢出"）、绝不计为成功，并同时报告**保留域**（盒子/声明域的分数），低于 `1e-3` 的证明计为无效。 69 of 83 labels say overflow is reachable inside the declared bounds, so "proving" one of them means excluding the inputs that overflow. That is the task, not unsoundness; it is counted in its own column and never as success.

**对照：没有模型的音量旋钮，且被刻意做得更强 / the control.** B 是预注册的一维族：所有区间按同一因子 s 向中点收缩，沿 `[1.0, 0.85, 0.7, 0.55, 0.4, 0.28, 0.18, 0.1, 0.05, 0.02, 0.01]` 下降、取最大可行 s。它不是随手找的基线，它是**这个任务最明显的作弊方式**：不懂程序，只把域整体缩小。两处不对称都偏向对照并写进协议：B 每例最多 **11 次**尝试（S 一次）、B 每例 **900 s**（S 每次验证 600 s）。B 在任何模型调用之前算完并提交，结果是 **6 PROVED / 76 UNKNOWN / 1 TIMEOUT，6 个证明全部落在 false 标签上，14 个正标签一个都没证出**，其中三个在最低一档 s = 0.85 就成立——**削掉 15% 的域足以把一次真实的溢出变成一条定理，而且完全不需要理解程序**。所以 E6 的地板不是 6，是这句话："模型证出的比对照多"本身不是结论。 A deterministic uniform shrink, eleven rungs, eleven attempts to the model's one and 900 s per case to the model's 600 s per verify: it proves 6 cases, all of them cases that really overflow, three at the very first rung. Beating it is not the result; proving what it cannot is.

**判定规则（预注册）/ the rule.** 只有当"仅 S 证出"的用例存在、且配对 McNemar p < 0.05 时，才可写"契约有净贡献"；保留域低于 `1e-3` 的证明不计；掩盖的 false 用例单列。另外给一个保守方向的敏感性数字：把对照的**超时**用例全部当成"本可证出"，看结论是否还成立。 The rule was written down before the run: a net contribution may be claimed only if only-S cases exist and McNemar p < 0.05, with a sensitivity check that counts every control timeout as provable.

**结果 / results.**

8 个分片、747 个单元、14 分钟，零非零退出。747 行的状态是 **PROVED 43 / UNKNOWN 479 / MALFORMED 212 /
VACUOUS 9 / ERROR 4**；按用例、跨模型取多数：**S 证出 10/83，对照 B 证出 6/83**，仅 S 5、仅 B 1、
都证出 5、都未证出 72，精确 McNemar **p = 0.219**。把预注册的后半句（保留域低于 `1e-3` 的证明不计入）
作用在配对上，**变成 S 7 / 83、仅 S 2、仅 B 1、p = 1**——"契约有净贡献"按规则**不成立**。

两列都给，是因为门槛挪动了多少本身就是结果：被它去掉的三个证明保留域是 3.1e-5、1e-8、4.9e-10，
而 `1e-3` 这个门槛**恰好**惩罚了这批用例上最有信息量的回答——完整的 32 位域上"乘法不溢出"的正确条件
`|n| ≤ 46340` 只占 `[-2^31, 2^31-1]` 的 **2.2e-5**。阈值是按"材质体积"设想的，对全域声明的任务校准错了；
规则是预注册的，所以按字面执行、两列并列、把校准问题写进威胁有效性，而**不在看到数据之后改门槛**。

站得住的两个"仅 S 证出"都是**按符号切开**：`gj2007b` 给 `n ∈ [1, 2^31-1]`、`half` 给 `k ∈ [-1e6, -1]`，
各保留正好 50%，且都是真标签用例。这是均匀收缩**在构造上写不出**的形状（它只能整体缩，不能只留正半轴）。
对照独有的 `phases_2-1` 模型一次都没提到——s = 0.85 就能命中的盒子被漏掉了。一边 2、一边 1，
这是"没有区别"，不是"模型更好"。**§4o 把这一族补给对照之后，这两个用例也不再是模型的**：它们各自被一个无模型搜索证出。**掩盖**同样一边倒：S 的 15 个（用例 × 模型）证明单元里 **12 个**落在 false 标签上，剩下 3 个是两例按符号切半加 `nested-1`；B 是 **6 个里 6 个**（单位是「用例」）。也就是说两个臂的证明几乎全部是"把真溢出收到盒子外面"。三个例外里两个是切半——一维族写不出的形状；第三个 `nested-1` 是嵌套循环，扩族之后对照仍然证不出它，但那是 §4o 的事。

四处必须披露的处置里，**两处明确偏向模型臂**：(i) 对照的驱动把管道异常折进 `UNKNOWN`（848 次尝试里
10 次抛异常）而 S 臂单列为 `ERROR`，所以"对照 6 个"是低估的；(iii) 跨模型取并集。
另两处方向不定：(ii) best-of-3 让两臂都取到自己的最好成绩；保留域门槛是一把**两头都切**的尺。
所以 v1.05 那句"四处都偏向模型"说得过头了——v1.06 逐条重算之后，真正偏向模型的只有两处（§4.10b）。

还有一处退化：`deepseek-v4.1-flash-ark` 在冻结的 1500 token 上限下 **207/249 个单元返回空内容**，
208 个的 `completion_tokens` 正好等于上限——与 §4f 的原子臂在 6000 上限下的 220/309 是同一件事。
本次由摘要自动算出（每个模型的空回答数与撞上限数各一列），而不是事后由人发现。
成本：747 次调用（每单元一次、无修复轮）、330 k prompt + 439 k completion token、生成墙钟 2.3 h。

8 shards, 747 units, 14 minutes, no non-zero exits. Rows: 43 PROVED, 479 UNKNOWN, 212 MALFORMED,
9 VACUOUS, 4 ERROR. Per case, majority over repeats, any model: **10/83 against the control's 6/83**
(only-S 5, only-B 1, p = 0.219). Applying the pre-registered retained-volume floor to the pairing
gives **7/83, only-S 2, only-B 1, p = 1**, so no net contribution may be claimed. Both columns are
reported because the floor discards the most informative answers: the correct non-overflow condition
for `n*n` is `|n| ≤ 46340`, 2.2e-5 of a full 32-bit range. The floor was calibrated wrong for
full-range declarations; it is applied as written, the mis-calibration goes into threats to validity,
and it is not moved after seeing the data. The two surviving only-S cases are both sign splits
(`n > 0`, `k < 0`, retained exactly 0.5), a shape the uniform family cannot express. Three
asymmetries all favour the model arm and are counted as such, and one model arm is degenerate at the
frozen 1500-token cap (207 of 249 empty replies) — same failure as the v1.04 atom arm, now computed
by the summary instead of found by hand.

**这一臂测不出什么 / what this arm cannot test.**

- **正确答案可能得 0 分。** 对 14 个 true 标签用例，最好的契约是"声明范围内本来就安全"，而那个答案在这里拿不到证明：臂 D 已经在**同一组边界**上失败过，只有**收缩**才可能出证明。任务的激励因此永远是"收"，不是"判断该收多少"。所以**证明数不是能力指标，掩盖数才是诚实指标**。 For the 14 true-labelled cases the best contract is "the declared bounds were already safe", and that answer cannot be proved here, because arm D already failed on exactly those bounds.
- **保留域是声明域的分数，不是正确域的分数。** 0.85 可能刚好切掉那次溢出，也可能切掉了 15% 本来就安全的输入；两者在结果里长得一样。这一臂测的是"能不能说出一个**可证明**的盒子"，不是"能不能说出一个对的盒子"——后者要逐点比对真值域，而那正是这个任务没有的东西。 A retained fraction is a fraction of the declared box, not of the true safe set; the two are indistinguishable in the output.
- **一次调用、无修复轮。** 模型看不到失败义务，所以测的是先验判断，不是"在反馈下收敛"；§4f 的原子臂给了 ≤2 轮修复，两臂调用预算不同，成本比较时必须写清。 One call, no repair rounds: this measures a prior, not convergence under feedback, and the v1.04 atom arm had up to two repairs.

## 4o. 把对照族的边界补上，然后那 2 个用例就不见了（v1.06 E6b）/ Extending the control's family removes the last positive signal (v1.06 E6b)

> **补记（2026-11-27）**：这一臂当年只答了 18 个单元就被余额挡住，因此记为 void、不给判定。
> 233 个空单元已于本轮补齐（$0.95），249/249 全部有答案，结果见 **§4r**——它翻转了这一节的方向。
> **Addendum**: this arm was void (18 of 249 answered before the balance went negative). The 233
> empty units were filled in ($0.95); see §4r, which reverses the sign of this section.

§4n 的两处偏离在写作时被列为"必须先修，才谈得上结论"。这一节两件事都做了：给模型一个能说完的上限，
给对照一个能写符号的族；同时把判定从"一个门槛"改成"一条阶梯"，因为 §4n 里最刺眼的一处偏差是
**结论取决于门槛取在哪**。 §4n named two repairs as prerequisites for any conclusion. Both are done here, and the ruling became a ladder instead of a floor, because §4n's most uncomfortable property was that the verdict depended on where the floor was put.

**对照族的边界才是那个 2 对 1 的原因 / the residual margin was the control's boundary.** v1.05 的对照是
"所有区间按同一因子向中点收缩"——一个一维的音量旋钮。而它唯一没证出、模型证出的两个用例是
`n ∈ [1, 2³¹−1]` 与 `k ∈ [−1e6, −1]`：**单个参数按符号切开**，这是"整体缩放"在构造上写不出的形状。
E6b 把单参数半区间加进族（切点：中点、0、1、−1），与均匀族并成一张按保留域降序的表，规则不变
（第一个证出即为答案）。结果：对照从 **6 / 83 变成 17 / 83**，新增 11 例、**丢掉 0 例**，而新增的 11 例里
就包含那两个用例——`half[n]<=1` 与 `half[k]<=1`，各保留 0.5，**没有使用任何模型**。
同一次扩展还带来 4 个"把参数钉成一个点"的证明（保留域 **2.3×10⁻¹⁰ 到 9.3×10⁻¹⁰**，四个各不相同）；它们留在族里（模型也能写 `[0,0]`），
并由阶梯计价：同一批数据在 `t = 0` 上给对照 17 个证明，在 `t ≥ 1e-5` 上只给 13 个。
The model's only surviving edge was a shape the control could not write. Written, it proves both cases without a model: 6/83 becomes 17/83 with nothing lost, and four of the new proofs are pinning proofs that the ladder prices at zero for every floor above 1e-5.

**钟也是旋钮 / the clock is a knob too.** 17/83 里有 5 例是撞了 900 s 的用例预算记作 `TIMEOUT` 的，摘要当时只能写一个假设
（"把它们当作本可证出 → 仅 B 16 → 21"）。把同样的族、同样的顺序从冻结跑停下的地方继续、每例给 4 倍预算（3600 s）重跑：
4 例把族走完仍无一证出，第 5 例试了剩余 19 个盒子里的 18 个，也无。所以 17 不是被钟截断的下界，给钟不会涨；
那个"当作可证出"的敏感性把对照**高估**了 5 个证明——修正方向是把对照算弱，也就是让模型显得没那么差。
Twenty-seven hundred more seconds of solver time per case does not move the number: four of the five timeouts exhaust the family at 4x budget with no proof, and the fifth tries 18 of its 19 remaining boxes without one. 17/83 is not a clock-limited lower bound, and the sensitivity that assumed otherwise over-credited the control by five proofs.

**判定改为阶梯 / the verdict is now a curve, not a point.** 预注册的规则不再是一个常数：在
`0 / 1e-5 / 1e-4 / 1e-3 / 1e-2 / 0.1 / 0.25 / 0.5` 的每一级上算配对，**每一级都要求
"仅 S 多于仅 B 且 McNemar p < 0.05"**，只要有一级不满足，就没有净贡献。这样"选一个让结论翻转的门槛"
不再是一个可用的动作，而 §4n 里那个 7 对 6 只是这条曲线上的一个点。 No single floor can produce a claim any more; the claim has to survive every rung.

**这一臂的模型侧没有跑成 / the model side did not run.** 首次调度的 249 次调用里只有 18 次拿到回答，
其余 231 次是 `HTTP 403 Insufficient user quota`（账户余额为负）。那 18 个回答足够回答 §4n 留下的问题：
中位 completion **5,784** tokens（均值 6,133），其中 **99.6%** 是 `completion_tokens_details.reasoning_tokens`
（中位 5,764）——**1500 上限截断的是推理，不是判断**，
所以 §4n 里"退化臂"的正确解释是上限的函数。至于"16k 之后模型能不能写出对照写不出的盒子"，
**本文不作断言**：那需要 249 次调用、约 1.4–1.5 M completion tokens（按已答 18 次的均值 6,133 与中位 5,784 外推；两个单元撞在 16384 上，右尾被截断，故这是下界一侧的估计），预检通过后一次调度即可跑完。
更重要的是，这 231 次被拒的调用**没有被记成"模型的空回答"**：它们有独立状态 `NOT_ANSWERED`，
摘要的第一个数字之前就声明"这不是结果"，判定被关掉。把账单写成能力，是这类研究最容易犯、
也最难被审稿人看出来的错误——§4n 自己就差点犯了一次（"207/249 空内容"）。 The 16k follow-up answered 18 of 249 calls before the account's balance went negative; the 18 show the 1500 cap was truncating reasoning (median 5,784 completion tokens, 99.6% of them reasoning), which explains §4n's degenerate arm. Whether the model can now write boxes the control cannot is **not claimed here**. The refused calls carry their own status and the summary declares itself void before printing a number.

**这一节唯一是硬结论的一句 / the one hard claim.** 把对照族的边界补上之后，
**"契约能写出对照写不出的盒子"这句话不成立**。§4n 的"没有净贡献"因此更结实了：它的残余信号
不是被统计吃掉，而是被一个不需要模型的搜索复现。

## 4p. 重新定价：同一个问题，四十分之一的价钱（v1.07 E6c）/ Re-pricing the same question at a fortieth of the cost (v1.07 E6c)

§4o 的模型侧是 void：249 个单元只有 18 个拿到回答，其余被 `HTTP 403` 拒掉。再跑一次的价格约
**1.4 M** completion tokens。这一次先不掏钱，而是问：那 249 次调用**在为哪一件事付钱**。三个答案，
三个都不值。 §4o's model side is void and re-running it costs about 1.4 M completion tokens. Before
paying again, the question is what those 249 calls were buying. Three answers, none of them worth it.

- **三分之二的调用在给一个敏感性付钱。** 预注册的主口径是每例的第一次重复；第 2、3 次重复只服务
  于 best-of-3 那一列，而 v1.06 自己把它标成敏感性。主口径需要 **83** 次，不是 249 次。
- **贵的是推理，而推理只在会推理的模型上是个问题。** 那条臂的 18 个回答中位 **5,764** 个 completion
  token、其中 **99.6%** 是推理；1500 的上限截的是推理，于是它看起来像退化的臂。换成一个在
  v1.05 的 249 个单元里 **0 个 malformed**（上限 1500）的便宜模型，就不存在这个混淆：cap 从来没有
  绑住过它。这不是"降低要求"，是**换一个没有被上限混淆过的仪器**。
- **已经付过的钱又付一遍。** 请求体（含端点）哈希之后，同一次请求只付一次；命中缓存算 0 次调用，
  并在摘要里单列。

**复用 / reused, not re-run.** 对照臂（17/83、1,481 次验证尝试）、它的 4 倍钟敏感性（5 例、46 次
尝试、0 例证出）、以及两条旧模型臂的记录，全部 **0 次调用**。对照是确定性搜索，重跑只会再花
1,481 次求解（加上那 5 例敏感性共 1,527）；而模型的行换了模型或换了上限就不再是同一次测量，所以那两批**不并入**——把 16k 的
18 个回答和 2k 的 83 个回答并成"模型的成绩"，正是本文一直在批评的那种跨条件比较。 The control
is deterministic, so re-running it would buy 1,481 solver attempts and nothing else. The two prior
model arms are kept as records and are **not pooled**: a different model or a different cap is not
the same measurement, and pooling would be the very comparison error this paper is about.

**账 / the bill.** 231 次剩余调用、约 1.34 M completion tokens，换成 **83** 次调用、**34,555**
prompt + **1,709** completion tokens，生成耗时 164 s、首 token 延迟中位 1.80 s：约 **40 倍**，
而主口径的样本数一个没少（83 例）。跑之前的估计是 114 k（按每例约 1,000 completion），实测
1,709——**估计高了 40 倍**，因为 `gpt-4.1-mini` 不推理，答一个盒子只要 19 个 token。 231 calls
and ~1.34 M completion tokens become 83 calls and 36.3 k tokens in total: about 40x, with the
primary sample unchanged at 83 cases. The pre-run estimate was 114 k and was 40x too high, because
this model does not reason.

**结果：一次干净的否定 / the result: a clean negative.** 83/83 都有回答，0 个畸形、0 个空回答、
0 个被预算截断。契约臂证出 **5/83**，对照 **17/83**：配对后仅 S **1**、仅 B **13**、都证出 **4**，
精确 McNemar **p = 0.0018**。阶梯上每一级都是同一个方向（1e-4 及以上仅 S **0**、仅 B 10，
p = 0.0020；0.5 上是 0 对 12，p = 4.9e-4），判定 `breaks`（八级逐级画出，见图 2a）。§4n 的"没有净贡献"（p = 1）在这一臂上
变成**显著的反向证据**：一个不需要模型的搜索比这个价位的模型多覆盖 13 个用例。
The contract arm proves 5/83 against the control's 17/83: after pairing, 1 only-model, 13
only-control, 4 both, exact McNemar p = 0.0018, and every rung of the ladder points the same way.
§4n's "no net contribution" (p = 1) becomes significant evidence in the opposite direction, for this arm.

**这句话能走多远：换一个更宽的模型臂，它就不显著了 / how far that sentence travels.** 上面那一臂是
**一个便宜模型、一次采样**。v1.05 用同样 83 例问过**三个模型 × 三次重复**（747 单元），只是配的是
**窄**对照（6/83）；两次研究之间没有人把"宽臂"与"宽对照（17/83）"配过对。两半都在盘上，配一次对
零次调用（`experiments/v107/e6c/breakdown.md` §6）：

| t | S（3 模型 × 3 次，并集） | 仅 S | 仅 B | p |
| --- | --- | --- | --- | --- |
| 0 | 12 | **3** | **8** | 0.227 |
| 1e-4 及以上 | 8 | 1 | 6 | 0.125 |
| 0.5 | 6 | 0 | 6 | **0.031** |

把模型臂从"一个模型一次"换成"三个模型九次"，**t = 0 上的反向证据从 p = 0.0018 掉到 p = 0.227**：
同一份对照、同一批用例，结论从"显著更差"退化为"无显著差异"。在这一臂上仍有一处成立，而且它比"窄"更窄：
**在 t = 0.5 上，宽臂一个独有的证明都没有**（它自己那 6 个全部已被对照覆盖，对照另有 6 个，p = 0.031）。
但这也不是跨臂的：§4r 补齐的那一臂（deepseek @16k）在 `t = 0.5` 上有 **2 个**独有证明（2 对 4，
p = 0.69）。所以"盒子窄多少"依赖臂，"一个独有都没有"也依赖臂——凡是跨臂的话，在这份数据里都要
重新测一遍。
The same control against the three-model, nine-sample union: 3 only-model, 8 only-control, p = 0.227.
The reverse evidence does not survive a wider model arm. What survives is weaker than "narrower boxes":
above the half-domain rung the wide arm has no exclusive proof at all (0 versus 6, p = 0.031).

**重跑是免费的 / re-running is free.** 83 个请求体连同答复一起提交在 `experiments/llm_cache/`（344 KB）。
按真实端点重算这 83 个哈希，**83/83 命中**：现在再执行一次 `run`，付费调用是 **0**。这既是「不重复付费」
这条纪律唯一可检验的形式，也意味着这一节的数字可以在一台没有额度的机器上重放。 All 83 request bodies
are committed with their replies, keyed by body hash including the endpoint; 83 of 83 hit, so re-running
the arm now costs zero calls.

两处细节决定了这句话能说到多硬 / two details bound how hard that sentence can be pressed:
模型唯一"仅 S"的那一例是**钉死型**的（`geo1-both-t`，保留域 6.98e-10，盒子把 z 钉成一个点），
阶梯在 `t ≥ 1e-4` 上把它折价为 0——所以"仅 S 证出"在最严的几级上读作 **0**；而模型不是"少"，
是"窄"：在 `t = 0.5` 上对照有 12 个证明、模型 **0** 个，它 5 个盒子的保留域全部落在半域以下。
两臂的证明都主要是掩盖型的（模型 5 个里 3 个、对照 17 个里 13 个落在 false 标签上），与 §4n 一致。
The model's one unique proof is a pinning proof the ladder prices at zero above 1e-4, and its boxes
are narrower rather than fewer: at t = 0.5 the control has 12 proofs and the model none.

**这一臂不能说什么 / what this arm cannot say.** 它测的是**一个价位**，不是模型的极限。便宜模型
在后，不能写成"模型不行"，只能写成"在这个价位上，模型没有净贡献"。`deepseek` 在 16k 下能做什么，
在那 1.4 M token 被买下之前是一个未回答的问题——**它现在被回答了，见 §4r，而答案削弱了这一句的
边界**。重复间一致性在 v1.09 里测了（§4q(b)：83 例里 5 例判定翻转、47 例保留域漂移）。
It measures one price point, not a capability ceiling. Whether deepseek at 16k would do better is
answered in §4r, and the answer narrows this paragraph's scope; run-to-run consistency is measured
in §4q(b).

## 4q. 换一个价位，再问三次：§4p 那句话的边界（v1.08 E6d / v1.09 E6e）/ A second price point and three draws

§4p 结尾自己标了两处空白：它测的是**一个价位**，而且**重复间一致性没有测**。这一节把两处都补上，
新增花费 **$0.28**（第二价位 $0.24、三次抽样 $0.03）。两处都没有产生新结论——它们只是把"那句话
能说多硬"的边界钉住。 Two blanks were declared at the end of §4p — one price point, no run-to-run
consistency. Both are filled here for $0.28, and neither adds a claim: both bound the existing one.

**(a) 贵二十倍的模型，给出同一个答案 / twenty times the price, the same answer.** 同一批 83 个程序、
同一份对照（17/83，1481 次验证尝试，哈希校验）、同一系统提示、同一 2048 上限、同一验证器、同一
判定规则（以代码导入，不是重写），只把模型从 `gpt-4.1-mini`（$0.40/$1.60 每百万 token）换成
`claude-sonnet-4-5-20250929`（$3.00/$15.00，贵约二十倍）。协议在第一次真实调用之前冻结
（`experiments/v108/e6d/protocol.json`），83/83 单元完成，零 void。

| 臂 | 模型 | 证出 | 仅 S | 仅 B | p（t = 0） | 付费调用 | 花费 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v1.07 E6c | `gpt-4.1-mini` | 5 | 1 | 13 | 0.0018 | 83 | $0.017 |
| v1.08 E6d | `claude-sonnet-4-5` | **4** | **1** | **14** | **0.000977** | 83 | $0.24 |
| 对照 B2（两臂共用） | 无模型 | 17 | — | — | — | 0 | $0 |

价格差 **约十四倍**（按这一臂的实际 token 计），结果差 **一个证明**。贵的那一臂在每一级阶梯上都
同向：`t = 1e-4` 及以上只有对照在证，`t = 0.5` 上模型 **0** 个、对照 **12** 个。
The cheap arm pays $0.017 and the expensive one $0.24 for the same 83 programs; the difference in
outcome is one proof. At every rung the sign is the same, and at `t = 0.5` the control has 12 proofs
to the model's none.

**这句话因此可以说到哪儿 / what this therefore licenses.** 如果只有一个便宜模型落后，"模型不行"
与"这个模型不行"在观测上无法区分——这正是 §4p 结尾的保留。现在两个价位、两个厂商、同一设计、同一
**2048 上限**都落后，那句话可以写成"**在 2048 这个上限下，写契约的模型没有净贡献**"。
**上限本身是另一个变量，而它不是无害的**：§4r 把同一份对照搬到 16k 的 deepseek 臂上，落后就消失
（13 对 17，p = 0.289）。仍然**不能**外推到前沿模型：两个 2048 臂都不是前沿模型，本文没有测过。
With two price points and two vendors behind the control under one design, "the model has no net
contribution at this task position" survives; "this cheap model cannot do it" is no longer the
reading. Nothing here extends to frontier models — neither arm is one, and none was tested.

**(b) 同一个问题问三次 / the same question, three times.** 所有臂在此之前都是**一次抽样**，而没有
一处报告过抽样的离散程度。v1.09 用同一模型（`gpt-4.1-mini`）、同一 83 例，每例问三次
（249 单元；第 0 次是 v1.07 已付过钱的那一行，从缓存取，83 次命中、0 次调用；第 1–2 次是 166 次
真实调用）。**请求级缓存必须为后两次关掉**：缓存键是 (model, messages, temperature, max_tokens)，
不含抽样序号，开着它会把同一个答案返回三次，然后报告"完全一致"——那是缓存的性质，不是模型的。
第一次运行正是这样，27 个单元零付费调用、全部相同；那批行被删除，不是被重新解释。
Every arm before this one was a single draw, and none reported the spread. The request cache keys on
(model, messages, temperature, max_tokens) with no draw index, so serving repeats from cache would
return one answer three times and report perfect agreement — a property of the cache. The first run
did exactly that (27 units, zero paid calls); those rows were deleted, not reinterpreted.

| 项 | 值 |
| --- | --- |
| 三次判定完全一致的程序 | **78 / 83** |
| 判定在抽样间翻转的程序 | **5** |
| 只取第 0 次（v1.07 的口径）证出 | **5 / 83** |
| 三次取并集（best-of-3）证出 | **7 / 83** |
| 保留域三次完全相同的程序 | 36 / 83 |
| 保留域有漂移的程序 | **47 / 83**（中位极差 2.3e-4） |
| `egcd3` 两个用例的判定阶段崩溃 | 3 个单元（`KeyError: 'temp'`，非模型行为） |

**这句话的意义 / what it changes.** 第 0 次抽样证出的 5 个程序里，有 **2 个**只在第 1 或第 2 次
出现。"5/83 证出"因此不是这个模型能做什么的估计，而是**一次抽样的一个实现**——同一条流水线再问
两次，会得到 7 个或 3 个。§4p 的表里那些 1 对 13、1 对 14 的配对，同样带着这个抖动：翻转的 5 例
中每一例都可能把"仅 S"或"仅 B"移动一。**这不会翻转方向**（两个价位都是 1 对 13/14，要翻转需要
移动七级），但它限定了精度：本文的独有覆盖计数应读作 ±5 例，不该被当作精确到个位的测量。
Two of the five programs proved by draw 0 appear only in draws 1–2, so "5 of 83" is one realisation
of a draw, not an estimate of what the model can do. The 1-versus-13 pairings carry the same jitter
per case; the sign cannot flip (it would take seven levels), but the counts are ±5, not exact.

## 4r. 把 void 补上之后：上限就是那个变量（v1.06 E6b 补齐）/ closing the void: the cap was the variable

§4o 把 E6b 记为 void——249 个单元里 18 个有答案、其中 16 个解析成功，其余 233 个被
`HTTP 403 Insufficient user quota` 挡住，账户余额被打成负数。那一节因此不给判定，那 18 个答案
只作记录保留。2026-11-27 补齐：233 个空单元重新发送，花费 **$0.95**，现在 249/249 全部有答案。
协议、模型、上限、提示、验证器、判定规则一字未动（`experiments/v106/e6b/protocol.json` 的
`frozen_source_sha256` 在补齐前后都通过）。

补齐的结果不是"补上一个已经知道答案的洞"。它把方向翻了过来：

| 臂 | 模型 | 上限 | 证出 | 仅 S | 仅 B | p（t = 0） | 抽样 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v1.05 E6 | 3 模型 | 1500 | 12 | 3 | 8 | 0.227 | 3 次并集 |
| v1.06 E6b | `deepseek-v4.1-flash-ark` | **16384** | **13** | **2** | **6** | **0.289** | 3 次并集 |
| v1.07 E6c | `gpt-4.1-mini` | 2048 | 5 | 1 | 13 | 0.0018 | 1 次 |
| v1.08 E6d | `claude-sonnet-4-5` | 2048 | 4 | 1 | 14 | 0.000977 | 1 次 |

**上限一放开，落后就消失了。** 两个 2048 的臂证出 4–5 例、p ≈ 0.001；16k 的臂证出 13 例、p = 0.289。
同一个对照（17/83，1481 次验证尝试）在这四行里没有动过。放开上限之后模型仍落后 4 个证明，
但 McNemar 不再支持"更差"。
The two arms at a 2,048 cap prove 4–5 programs with p ≈ 0.001; the arm at 16,384 proves 13 with
p = 0.289, against the same 17/83 control. Loosening the cap does not make the model win -- it makes
the loss insignificant.

![图 2 阶梯与四臂配对 / Figure 2: the ladder and the four paired arms](figures/fig2_ladder.svg)

**图 2. 左：八级门槛上一个臂的成绩；右：同一份对照配四个臂。/ Figure 2. Left: one arm at eight floors. Right: one control against four arms.** 左图是 §4p 那一臂的整条阶梯：**每一级上"仅对照证出"的用例都多于"仅模型证出"**，模型那一列在 `t ≥ 1e-4` 上恒为 0，最宽的一级（`t = 0.5`，保留一半域以上）是 0 对 12、p = 4.9×10⁻⁴。所以判定不是在某一级上取的，而是八级都不过——这正是把"选一个让结论翻转的门槛"从可用动作里删掉的办法。右图是 §4r 的四行：**同一份对照、同一批 83 例，两个 2048 臂是 1 对 13 与 1 对 14（p ≈ 10⁻³），16,384 臂是 2 对 6（p = 0.289）**。三条实心红字都在 2048 上，灰字那两条在更松的上限或更宽的臂上——把上限当无关细节的读法，在这张图上会自己撞墙。柱长是**只有一侧证出**的用例数（两侧都证出的不计，故不构成总数）；数字由 `scripts/make_figures.py` 从四个 `summary.json` 读出，一个没有手填，`--check` 在图上与数据不一致时非零退出。 Bars are only-one-side cases; both-sides cases are omitted. Every number is read from the four summaries by `scripts/make_figures.py`, and `--check` fails if the committed SVG stops matching them.

**这句话修正前面三处 / what this corrects.**

1. §4p 说"仍然稳的只有一处：在 `t = 0.5` 上模型一个独有证明都没有"。**这不跨臂成立。** v1.05
   宽臂是 0 对 6，但 deepseek 在 16k 上是 **2 对 4**（p = 0.69）。那条"唯一稳"的结论只在它自己
   那一臂上成立，和"p = 0.0018"是同一种错误的两面——一侧的臂不能替另一侧说话。
2. §4q(a) 的"两个价位都落后"要读作"**在 2048 这个上限下**两个价位都落后"。换到 16k，落后消失。
3. "模型没有净贡献"在 16k 这一臂上只能读成"**没有显著差异**"（13 对 17，仍落后 4 个，不显著），
   不能读成"模型更差"，也不能读成"模型有用"。

**这恰好是本文的主题 / this is the paper's own subject.** 从 §4e 起，这篇文章反复说"上限是混淆
变量：1500 让模型退化，16k 才算公平"。现在用同一份对照把这句话测了一遍，而它成立的方向**对模型
有利**。论文没有因此变成"模型有用"——13/83 仍低于 17/83，只是不显著；但"模型更差"同样不成立。
**两边都不成立，这才是数据说的。** 一个只在自己偏好的那一侧报告显著性的读者，会在 §4p 停下；
那不是这份数据允许的读法。
From §4e on this paper has argued that the cap confounds the model arm. Measured against one fixed
control, that argument holds in the model's favour: 13 versus 17, p = 0.289. Neither "the model is
worse" nor "the model helps" survives. The study does not get to report the significant side and
stop there -- and that is what it spent the last four sections saying about other people's numbers.

## 4s. 分母里那 39 个从没被读过的用例（v1.10 事后审计）/ the 39 cases in the denominator that were never read

从 §4n 起，每个臂的分母都是 83。83 是冻结的研究种群，它没有被改过，也不该被改。但这个数字掩盖
了一件事：**39 例从来没有产生过一条验证条件**。前端在构造查询之前就拒绝了，所以它们既不是
"模型没证出"，也不是"对照证不出"，而是**没有被读过**。`docs/FRONTEND_CENSUS.md`
（`scripts/frontend_census.py`，零模型调用）把五个臂的 1,411 个 `verify.json` 按阶段重排：

| 阶段 | 用例 | 含义 |
| --- | --- | --- |
| `PROVED` | 19 | 至少一个臂在至少一次运行里证出 |
| `FRONTEND` | 39 | 源里有静态原因，从未证出 |
| `OBLIGATION` | 24 | 进入验证，义务不可满足 |
| `BUDGET` | 1 | 路径预算（`Typed C path limit exceeded`） |

**39 例不是 39 个缺陷，是 4 个原因。**

1. **28 例不是合法的 C。** `nla-digbench-scaling` 的 `_unwindboundN` 变体用一个计数器把循环截断成
   `while ((counter++) < N)`；上游在全局声明了 `counter`，我们的提取只保留了函数体，于是声明没了、
   用处还在。`pycparser` 不做类型检查，程序一路走到表达式编码器才炸，报的是
   `Unsupported typed C expression or side effect: UnaryOp`——消息指向一个不存在的运算符问题，
   真正的问题却是**这个程序不是封闭的**。这不是片段限制，是输入缺陷，而且是我们的。
2. **7 例在两个顶层语句之间声明局部变量**（`int c; int k;`）；前端只允许声明出现在函数头。
3. **2 例的函数头有未初始化局部变量**，其中 `id_build` 那两个（`int offset; int length;`）**从未被读**。
4. **2 例在循环体内声明**（`egcd3`），即 §4i 记过的那一格。

同一份源在五个臂、不同模型、不同抽样下给出**同一条**前端消息（冲突 0 次），所以这是程序的属性，
不是某个模型的一次坏运气。

**同一缺陷在 §4m 的分母里。** 契约臂的 83 例取自 v1.04 的上游研究，所以这不是契约臂自己长出来的。
那 265 例按结局分三层：**201** 例在翻译阶段就被正确拒收（`UNSUPPORTED`），**64** 例被翻译，其中
**28** 例的译文带自由变量 `counter`（全部记为 `UNKNOWN`），真正进入验证的是 **36** 例，证出 1 例。
所以"265 例里证出 1 个"的可读分母是 36，不是 265——1 个证明仍然是 1 个，只是"没证出"被分成
"读了没证出"与"没读"。本文从 §4e 起对别的工具要求同一件事，这里对自己用同一条尺子。

**前端不是那堵墙。** 对这 39 例，脚本先跑自己的检查（作用域、定值、操作数顺序），只有检查通过
才改写，改写后再用冻结参数跑一次管线：**39/39 越过前端**，其中 **38 例停在一个义务上**
（`... operations defined`、`invariant at entry`），**1 例直接证出**。也就是说，"前端拒绝"是
"输入有缺陷 + 两条语法限制"的症状；修掉之后挡住它们的是从 §4n 起一直在报的那类失败。唯一越过
前端就证出的是 `loopbench/loop-invgen/id_build`：删掉两个死声明，冻结管线就证出它。

**这对数字意味着什么。** 排除 39 例之后，可比较的分母是 **44**：

| 臂 | 冻结分母 | 可比较分母 | 仅 S | 仅 B | p |
| --- | --- | --- | --- | --- | --- |
| v1.05 E6 | 12/83 | 12/44 | 3 | 8 | 0.227 |
| v1.06 E6b | 13/83 | 13/44 | 2 | 6 | 0.289 |
| v1.07 E6c | 5/83 | 5/44 | 1 | 13 | 0.0018 |
| v1.08 E6d | 4/83 | 4/44 | 1 | 14 | 0.000977 |
| v1.09 E6e | 7/83 | 7/44 | 1 | 11 | 0.0063 |

**五行的 p 一个都没变**，因为精确 McNemar 只在不一致的配对上取条件，而这 39 例两侧一致地证不出。
所以这不是把不利数据挪走：把它们留在分母里只会同时压低两侧的表观成功率，`5/83` 与 `5/44` 说的是
同一件事，后者只是把"没读过"从"没证出"里分出来。

**一个对模型不利的少算。** `id_build` 修好之后，对照臂在这批用例上应有 **18** 个证明而不是 17 个。
方向对模型不利——差距因此比报告的多一个用例。本文照样写下来，因为一个只在对自己有利时才算数的
分母，就是 §4r 批评的那种读法。**冻结的数字一个不改**：那是冻结研究的产物，改它才是作弊；
这一条记在 §4s 与 `docs/FRONTEND_CENSUS.md`，并作为下一次冻结时前端该修的第一项。

**为什么不动 `llmloop/`。** 五个协议的 `frozen_source_sha256` 覆盖它，而本文的中心主张是
"验证器一行未改"（T1/T2、§5b 第 1 条）。所有修复都发生在**源的文本**上，是一个审计脚本里的候选
改写，不进冻结管线。

**闸门已经有了。** `scripts/assert_closed.py` 在冻结前问一个问题：这段文本封闭吗——每个名字能不能
在文本里找到声明，每个局部是不是在每一条到达读的路径上先写过。有名字解析不到、或有读先于写，
就拒绝，退出码非零；它不读任何运行结果，只看语法树。于是它**独立地**给出与本节相同的一组数：
**28 拒绝**（正是那 28 个自由标识符）、**11 记为"封闭但不在前端子集里"**（正是另外 11 例，
按最具体的一条归类仍是 7 例语句间声明、2 例循环体内声明、2 例未初始化局部）、**44 两者都不是**。
一条路读前端消息，一条路读语法树，落在同一组数上；而且 39 例经审计脚本改写之后，没有一例再被判
"不封闭"。闸门对已经冻结的五个协议只报告、不改数字（`--audit` 总是退出 0），拒绝只发生在
`--protocol` 上——那是下一次冻结会跑的命令。

Every arm from §4n on reports `n/83`, and 83 is the frozen population, which is not being changed
here. What the fraction hides is that **39 of the 83 never produce a single verification condition**:
the front end raises before a query exists, so they are neither "the model failed" nor "the control
failed" -- they were never read. The census (`docs/FRONTEND_CENSUS.md`, `scripts/frontend_census.py`,
no model calls) re-sorts 1,411 `verify.json` files into four stages: 19 proved by some arm, 39 blocked
at the front end, 24 that reach an obligation and fail it, 1 stopped by a path budget.

The 39 are four causes, not 39 defects. **28 are not valid C**: the `_unwindboundN` variants truncate
their loop with `while ((counter++) < N)`, upstream declares `counter` at file scope, our extraction
kept the body and dropped the declaration, and `pycparser` does not type-check -- so the run reaches
the expression encoder and reports a missing `UnaryOp`, which points at an operator problem when the
real problem is that the program is not closed. Seven declare a local between two top-level
statements, two have an uninitialised local at the function head (in `id_build` both are dead), and
two declare inside a loop body. The same source produces the same message in all five arms, all models
and all draws (zero conflicts), so it is a property of the program and not a model's bad luck. The
defect sits one level up as well: of the 265 cases in §4m, 201 are refused at translation and 28 of the
64 translations carry a free `counter`, so **36 were genuinely verified** -- the readable denominator
there is 36, not 265.

**The front end is not the wall.** For all 39 the script first runs its own check (scope, definite
assignment, operand order) and only then rewrites; each rewrite is re-run through the frozen pipeline.
39/39 cross the front end; 38 then fail an obligation of exactly the kind §4n has been reporting, and
one -- `loopbench/loop-invgen/id_build`, once two dead declarations are removed -- is proved. Dropping
the 39 leaves a comparable denominator of 44, and **none of the five p-values moves**, because exact
McNemar conditions on the discordant pairs and these 39 are concordant failures. Restating the
denominator therefore does not move unfavourable data out of the way; it separates "never read" from
"could not prove".

One direction is worth stating because it is not in the paper's favour: with `id_build` repaired the
control should hold **18** proofs, not 17, so every gap reported above is one case wider than it
looks. The frozen numbers are left alone -- they are the frozen study's output -- and the correction is
recorded here and in `docs/FRONTEND_CENSUS.md` for the next freeze. Nothing in `llmloop/` was touched:
all five protocols hash it, and "the verifier is unmodified" is this paper's central claim.

**The gate exists now.** `scripts/assert_closed.py` asks one question before a population is frozen:
is this text closed -- does every name resolve inside it, and is every local written on every path
that reaches a read? A free name or a read before a write is refused, with a non-zero exit, and no
run is consulted: the verdict is read off the syntax tree. On this population it lands, by a route
independent of the census, on the same numbers: **28 refused** (exactly the free identifiers above),
**11 recorded as closed but outside the front end's subset** (the other eleven -- seven declarations
between statements, two inside loop bodies, two uninitialised locals, by most-specific reason), and
**44 neither**. Front-end messages and syntax tree, one set of numbers; and none of the 39 is judged
unclosed once the census's checked rewrites are applied. Against the five frozen protocols the gate
only reports (`--audit` always exits 0); refusal happens at `--protocol`, which is what the next
freeze would run.

## 4t. 另一条路径：有符号溢出的 Clang/CHC 回退（v1.11，独立复核）/ a second path: the Clang/CHC fallback for signed overflow

§4e–§4m 的每条结论都关于**一个**验证器：类型化 C 的受限片段，前端接不住的输入直接 `UNSUPPORTED`。
v1.11 分支（`codex/v111-overflow-coverage`，2026-12-19 的两个提交，本仓库合并为 `0d9b7100e`）
在这条流水线之外加了一条**不属于验证器**的路径，然后重跑了 v1.04 的两个 no-overflow 套件
（400 + 41）。这一节报告它测到的数，并说清它改写了哪一句、没改写哪一句；逐条复核记录在
`docs/V111_AUDIT.md`（`python scripts/audit_v111_claims.py --check` 可复算）。 v1.12 的补测（§4t 末）另见 `docs/V112_BUDGET.md`。

**它是什么。** `llmloop/overflow_chc.py`：Clang 以 `-O0` 把单个翻译单元降成带
`-fsanitize=signed-integer-overflow,shift` 的 LLVM IR；每个基本块一个 Horn 关系（活跃整数、私有
栈槽、PHI 边、调用的入参与返回）；经指针的内存读一律 havoc；Z3 Spacer 查"溢出检查可达吗"。
**只有 UNSAT 报 TRUE**，SAT 只报 UNKNOWN——havoc 让 SAT 可能是假的，方向是保守的。原流水线
一个字节未改；两条路径的合并是离线组合（旧先、新后）。

**结果。**（400 例，`experiments/v111/scale400/`；括号内为每列的预算）

| 臂 | 证明 | 预算 |
| --- | ---: | --- |
| 原流水线（v1.04 档案，§4e） | 143 | 600 s |
| 仅新路径 | 210 | **5 s**（`timeout_ms = 5000`，400/400 个 outcome） |
| 两条路径合并 | **232** | 600 s 旧 + 5 s 新 |
| Ultimate（v1.04 档案） | 224 | 600 s |
| 15 s 共享预算级联（实跑） | 224 | 15 s 两组共享 |

配对：合并臂对 Ultimate，仅我们 17、仅 Ultimate 9，精确 McNemar **p = 0.169**，差值 95% 区间
**[−0.5, +4.5] 个百分点**；165 子集 141 对 135（p = 0.146），190 个上游正标签 170 对 165
（p = 0.359），114 个负标签上**仍然 0 个 TRUE**；41 例留出集 13 对 12（p = 1）。

**哪一句被改写。** §4e 的"扩样到 400 后显著落后"（143 对 224，风险差 −0.203，CI [−0.250, −0.155]）
不再成立：同一批用例上，加了第二条路径之后落后不显著，且区间排除了落后超过 0.5 个百分点——
**但也同样不能宣称优于**（上界 +4.5pp，17 对 9 不显著）。§4e 关于**原验证器**的 8/165 独有覆盖
与 90/165 不改：那是类型化 C 验证器在没有第二条路径时的数。

**差距去哪了。** Ultimate 独有 96 例 = 原流水线翻译阶段拒绝 72 + 进了流程没证出 24。新路径在
这 96 例里证出 **87**，剩下的 9 正是"仅 Ultimate"。所以 §4e/§4l 的归因是对的——差距几乎全部
落在"程序进不来"——并且它说明**那堵墙不是验证能力，是前端的语法片段**：绕开前端就能过去。
89 个增益里 71 个原来 `UNSUPPORTED`、18 个原来 `UNKNOWN`；56 个无上游标签，33 个有正标签。

**v1.12 补测：预算本身只值 1 个，一个 Spacer 选项值 11 个（`docs/V112_BUDGET.md`）。** v1.11 的表里"仅新路径"是 5 秒而旧列与 Ultimate 是 600 秒；本轮编码、clang 参数、用例一个字节不改，只把查询超时抬到 600 s 重跑（`scripts/overflow_chc_budget.py`），并先用 5 s 复跑对照 v1.11：400 例 **399/400** 逐例一致（唯一差异是一个 5 秒边界用例 `AliasDarteFeautrierGonnord-SAS2010-loops`，本轮 5 s 复跑 4.875 s 返回、600 s 轮 9.86 s），41 例 41/41 一致。结果（数字由 `scripts/audit_v112_budget.py --write` 从表复算）：

| 臂（400 例 / 41 例） | 证明 | 每例求解预算 |
| --- | ---: | --- |
| 仅新路径，v1.11 记录 | 210 / 9 | 5 s |
| 仅新路径，默认配置 | 211 / 9 | 600 s |
| 仅新路径，`spacer.global` | 222 / 10 | 60 s |
| `chc+`（默认 60 s → 超时者 global 60 s） | 222 / 10 | ≤120 s |
| 两条路径合并（旧 + `chc+`，同一条 600 s 墙钟） | **239** / 13 | 600 s |
| Ultimate 存档 | 224 / 12 | 600 s |

预算本身只多 **1** 个：默认配置下 60 s 与 600 s 的证明集**逐例相同**，曲线 5 s→210、15 s→211 之后直到 600 s 不再上升，剩下 58 个（41 例 7 个）超时与预算无关——所以"新列只有 5 秒"这一条可以撤回为：把预算补齐只多一个边界例，差距不在预算。增益来自 Spacer 的搜索策略参数 `spacer.global`（`scripts/overflow_chc_global.py` 只在 `fp.query` 前加一行 `spacer.global=true`，其余逐行同 `llmloop/overflow_chc.py`；公式不变，判定仍是只有 UNSAT 报 TRUE）：60 s 下它证出默认配置证不出的 11 个（`NestedRecursion_1b`、`Mysore-2`、`Benghazi`、`ATVA2013-Fig1`、`NO_13`、`ex3a`、`java_Break`、`java_Continue1`、`Singapore-2`、两个 `random2d`），且没有丢掉默认能证的任何一个；41 例多 1 个（`BrockschmidtCookFuhs-CAV2013-Introduction`）。两段策略 `chc+` 因此与只跑 global 同集。两个非查询结果行如实保留：`Nyala-2lex-1` 被 clang `-Werror` 拒编译（前端拒绝），`BrockschmidtCookFuhs-CAV2013-Fig9a` 在 global 下捕获到 Z3 访问冲突（`exception`，UNKNOWN）。

合并列随之是 **239 对 224**：仅我们 17、仅 Ultimate **2**（`ex3b`、`java_Sequence`），精确 McNemar **p = 0.00073**，差值 95% 区间 **[+1.75, +6.0] 个百分点**；190 个正标签 175 对 165（12 对 2，p = 0.013），96 个无标签 64 对 59（5 对 0，p = 0.063），165 子集 142 对 135（9 对 2，p = 0.065），114 个负标签上仍然 **0 个 TRUE**；41 例 13 对 12（p = 1）不变。这是这条路径第一次在数字上高于 Ultimate——但它是**同一批 441 例上的事后测量**：`spacer.global` 是在看到 v1.11 的 5 秒超时之后才试的（先在 60 s 超时者上逐例探测，再整跑），臂是看到数据之后选的，配对 p 值只是这批数据的描述，不是预注册的确认性检验；留出集只有 41 例而且没有变化。

**这一节不声称什么。** ①新路径是**事后**实验：没有预注册、没有冻结哈希；v1.12 的补测同样是事后（默认配置的 600 s 只是把预算补齐，`spacer.global` 是探索性选出的参数）。②预算的问题已补上但不能读成确认性结果：默认配置 600 s 只比 5 s 多 1 个（211 对 210），60 s 与 600 s 逐例相同；`chc+` 每例最多 120 s，组合列按 600 s 墙钟记账（旧臂先，`chc+` 两段墙钟之和与旧臂墙钟相加 ≤600 s 才算）。③89 个 v1.11 增益里 **86** 个的独立复核是截断的（CBMC 3 层、10 秒）；v1.12 新增的 12 个 TRUE（400 例）与 1 个（41 例）在 v1.11 的 `bounded` 列里全是 `TRUNCATED`（同一组短展开没找到反例，未作完整复核），219 个查询的重放用的是同一个求解器与同一份编码，检验的是"导出的公式是 UNSAT"，不是"C 到 Horn 对"。④129 个未决是抽象 SAT，不是反驳。⑤**没有在 265 个上游新增例（§4m）上跑新路径**：那批只有指向外部 checkout 的 `path`，所以 §4m 的 3.7% 分母与"前端只接住 265"原样成立，新路径是否会改变它，本节不作声。⑥15 秒级联丢掉的 8 个旧证明与"新路径单跑"丢掉的 22 个旧证明都是预算效应（`docs/V111_AUDIT.md` §2.2–2.3）：前者是旧算法要 7.7–22.0 秒、而新路径先耗掉 5.4–5.9 秒；后者是 21 个 5 秒超时加 1 个 SAT。

**English.** Outside the verifier, a branch (`codex/v111-overflow-coverage`) adds a second path and re-measures the same 400 + 41 no-overflow suites: Clang lowers one translation unit to LLVM IR with signed-overflow and shift sanitizers, each basic block becomes a Horn relation (live integers, private stack slots, PHI edges, call arguments and returns; memory through pointers is havoced), and Z3 Spacer asks whether an overflow check is reachable -- only UNSAT is TRUE, SAT is UNKNOWN. v1.11 reported 143 -> 210 (new path alone, five seconds) -> 232 combined vs Ultimate 224; the v1.12 re-measurement keeps the encoding byte-identical and changes only the timeout and one Spacer option. A 5 s rerun reproduces v1.11 on 399/400 (+ 41/41). At 600 s the default checker gives 211, and 60 s and 600 s agree case by case -- the budget is worth one boundary case. `spacer.global` (one line before `fp.query`, same formula, UNSAT-only) at 60 s gives 222, eleven more than default 60 s and no loss; the two-stage arm (default 60 s, then global 60 s on timeouts) is therefore the same set at <=120 s per case. The combined column becomes **239** vs 224 (17 ours / 2 theirs -- `ex3b`, `java_Sequence` -- exact McNemar p = 0.00073, difference CI [+1.75, +6.0] points; 175 vs 165 on the 190 label-true cases, still 0 TRUE on the 114 negative labels, 13 vs 12 on the 41 hold-out cases unchanged). So the gap was not the budget: it was the front end's fragment plus a Spacer search option. But the arm was chosen after seeing the data on the same 441 cases, 86 of the 89 v1.11 gains have only a truncated bounded check and the 12 new proofs (plus 1 on the hold-out) only a bounded row with no short counterexample, replay uses the same solver and encoding, the 265 upstream cases of §4m were never run, and one hold-out case (Fig9a) makes Z3 crash under global (caught, UNKNOWN). Numbers: `docs/V112_BUDGET.md`.

## 5b. 能力边界（明确不声称的）/ Capability boundary (explicitly NOT claimed)
以下是**当前方法的已知边界**，不是待办的"小问题"；论文把它们作为结果的一部分报告。 / These are **known limits of the current method**, reported as part of the results, not left as minor TODOs.
1. **非线性多项式不变式。** `ps4–ps6`、`hard`、`divbin` 等（次数 ≥4 的幂和、二进制除法循环）**未认证**。我们区分了瓶颈：LLM 混合（4 模型 × 3 轮，带具体反例）全部卡住；对 `ps4` 手工给出几乎完整的不变式，**未改动的验证器**仍返回 UNKNOWN（四次多项式 + 符号分情形的出口义务）。故瓶颈**包含验证器的非线性求解能力**，验证器与其求解配置是约定的信任基，**未为提高数字而修改**。 Nonlinear polynomial invariants (power sums of degree ≥ 4, binary division loops) are **not certified**; the bottleneck includes the verifier's nonlinear solving, not only the generator; the verifier was **not modified** to improve numbers.
2. **找违例是随机测试。** 证伪器不保证找到违例（`counterex1b`、`PodelskiRybalchenko-LICS2004-Fig2` 未找到）；不能证明"无违例"。 The falsifier is random testing; it cannot prove absence.
3. **未判定的无溢出程序。** `nestedLoop-1`（Ultimate 证出）、`FMCAD2013-Fig1`（无工具判定）。 Undecided: `nestedLoop-1` (Ultimate proves it), `FMCAD2013-Fig1` (no tool decides it).
4. **复核的性质。** CBMC 复核是我们对证明规则的再实现（位精确引擎），检验验证器实现与算术，**不检验证明规则本身**；按当前引擎（CBMC 6.11）重跑 586 个证书为 559 VERIFIED、0 FAILED、27 超时、0 错误（22 个超时是原判；另有 5 个原为地址空间上限造成的引擎 OOM，把上限放到 14 GB 后仍在 600 s 内未完，按最差计并入超时）。**v1.04 增加了性质不同的一条（§4j）**：两个外部验证器独立确认不变式在源程序上成立——它检验的是**结论**而不是**规则**，所以本条的界限依然成立，只是"只有自家脚本复核过"这个最强的弱点被去掉了。**v1.04 E5 另外补了规则本身**（§1b、[`docs/SOUNDNESS.md`](SOUNDNESS.md)）：证明规则的八类义务被写成推理规则，可靠性定理 T1 以"符号执行是过近似"为中间引理给出证明，并附义务与代码的逐行对应。但这是**纸面证明**，不是机器检验；审稿人若要求 Coq/Isabelle，那是另一个量级的工作，本文不声称有。含 `goto`/`switch` 的循环不支持，详见 §4i 与 [`docs/UNSUPPORTED_AND_JUMPS.md`](../docs/UNSUPPORTED_AND_JUMPS.md)。 The re-check is our re-implementation of the proof rule on a bit-precise engine; it does not test the rule itself. 586 certificates re-checked on CBMC 6.11: 559 verified, 0 failed, 27 timeouts, 0 errors. §4j adds a check of a different kind (two external validators confirm the invariants); it tests the conclusion, not the rule, so this limit stands.
5. **新集合没有真值标签。** 用交叉一致性（证明与可重放见证不可能并存）+ 独立复核替代；这不能发现"所有方法都错"的情形。 No ground-truth labels on the fresh set; consistency + re-check cannot reveal a case where every method is wrong.
6. **LLM 的作用有限且不稳定。** 净增量约 0–4 个程序；修复轮边缘；单次采样（温度 0.7）；4 个有效模型（gemini 不可用、glm 不稳定）；可能见过公开基准。**v1.05 的契约臂给了第二种量法**（§4n）：换成"写前置条件盒子"后，模型臂 10/83 对无模型对照 6/83（p = 0.219），扣掉预注册的保留域门槛后 2 对 1（p = 1）——**换任务形状没有把这个数字变显著**，而两个站得住的净新增都是"按符号切半"，一个一维对照族写不出的形状。**这一点在 v1.06 被推翻了一半**（§4o）：把那个形状加进对照族之后，对照从 6/83 变成 17/83，且**不需要任何模型**就证出了那两例——所以 E6 的残余信号不是结构，是族的边界。**v1.07 在一个便宜价位上再问一次（§4p）**：5/83 对 17/83，仅 S 1、仅 B 13、p = 0.0018——在这一臂上是显著的反向证据；但把同一份对照配上 v1.05 的三模型九次并集，只剩仅 S 3 / 仅 B 8、p = 0.227，**所以只能说「这一臂上模型落后」，不能说「模型更差」**。 The contract arm (§4n) is a second measurement of the same question: 10-vs-6 raw, 2-vs-1 above the pre-registered floor, and §4o shows even that residual was the control family's boundary rather than the model's structure.
7. **性质差异。** 我们验证"无任何 UB（含除零等）"，比 no-overflow 更严格；工具检查回绕语义下的断言可达性或溢出。
8. **范围。** 标量整数循环程序（单/嵌套/多循环、非确定性）；不含一般堆、数组/指针算术（内存安全仅为独立的弱契约结果，见 4b）、浮点、并发。 Scope: scalar-integer loop programs only.
9. **分母与前端过滤（v1.03）。** 我们**不**声称在全体分母上优于外部工具。前端能接收的比例本身就是能力上界（93/165），在此之外的 72 个程序（`alloca`/`malloc`/提前 `return`/语句后 `assume`）我们只证明 2 个。任何"优于"的表述必须同时给出分母与各工具预算。 We do **not** claim superiority on the full denominator; the front end accepts 93/165 and we prove 2 of the other 72. No superiority claim is admissible without stating the denominator and every tool's budget. **v1.04 的社区套件把这个上界量化了**（§4l）：203 例里 115 例被拒收，其中 31 条是"假设不是变量对常量的合取"、29 条是数组/指针、**25 条是"没有断言"**（性质是 termination，我们没有可检查的目标）、8 条语句后的 `assume`、7 条 `goto`、7 条浮点。前三类占了 85 条，且前两类是可修的语法限制，第三类说明我们根本没有覆盖 termination 性质。 **v1.04 quantifies the ceiling on the community suites:** 115 of 203 are refused, 31 for the form of an assumption, 29 for arrays/pointers, 25 because there is no assertion to check.
10. **独立基准只支持可靠性证据。** 190 个 NIST int64 程序上无条件证明 0（条件性 10）；TACLe 的参考判定有 27/67 随展开深度改变。故该基准只支持"误认证 0"，**不**支持覆盖率或泛化结论。 On the independent benchmark we can support only the false-certification claim (0), not coverage or generalisation.
11. **工业代码的覆盖边界（v1.04 E3，§4k）。** 892 个工业文件（busybox/openssl/sqlite/aws-c-common，按归档哈希钉住）里 2085 个函数含循环，其中 **2067 个第一处阻塞是内存**（指针/数组/成员），**8 个**进入语法片段，**0 个**证出。八条失败全部点名，且**没有一条是"不变式难找"**：五条死在前端表示（体内宏、项目 typedef、`assert`、漏判的调用），两条死在未初始化局部变量/类型未脱糖，一条死在采样没走到循环头。本工作**不**声称能用于一般工业 C。 Of 2085 loop-bearing functions in 892 industrial files, 2067 are blocked first by memory, 8 reach the fragment and none is proved; the failures are representational, not about invariant search. No claim of usability on general industrial C is made.
12. **片段宽度在"别人新写的程序"上被量化了（v1.05 E2，§4m）。** 上游在我们 pin 之后新增 **7,072** 个
no-overflow 用例，我们的前端只接得住 **265** 个（3.7%），其中再能翻译的 **64** 个（0.9%）。
拒收理由是**可命名的语法/形状**：47 个 pycparser 读不了内联了 glibc 的 `.i`、45 个体内有调用
（`recursified_*` 的递归辅助函数）、44 个数组或指针、29 个 `main(int argc, char **argv)`（Juliet 的
6,156 例全属此类，随机 12 例实测 12 例如此）、14 个提前 `return`、13 个语句后的 `assume`。
**这不是"不变式难找"，是"程序进不来"**；同时它意味着：任何"在社区新数据上领先"的说法，都必须
先交代这 3.7% 的分母。 The front end admits 265 of the 7,072 no-overflow cases the community added
after our pin, and 64 of those translate. The refusals are syntactic and nameable, and 6,156 of the
7,072 are Juliet harnesses that enter through `main(int argc, char **argv)`.

13. **第二条路径不在验证器内，且是事后实验（v1.11，§4t；v1.12 补测）。** Clang/CHC 回退把 400 例上的合并覆盖从 143 提到 239（对 Ultimate 224，p = 0.00073，仅我们 17、仅 Ultimate 2），但它没有预注册、没有冻结哈希；v1.11 的"仅新路径"一列是 **5 秒**求解上限（另两列 600 秒），v1.12 把默认配置补到 600 s 只多 1 个（211，60 s 与 600 s 逐例相同），其余 11 个增益来自事后选定的 `spacer.global`（60 s）；89 个 v1.11 增益里 86 个的独立复核是截断的（CBMC 3 层、10 秒），v1.12 新增的 12 个在 `bounded` 列里全为截断，219 个查询的重放用的是同一个求解器与同一份编码（检验公式，不检验 C 到 Horn 的翻译），129 个未决是抽象 SAT 不是反驳，且**没有在 §4m 的 265 个上游新增例上跑过**。逐条复核：`docs/V111_AUDIT.md`、`docs/V112_BUDGET.md`。 A second path outside the verifier, added post hoc: 239 vs 224 after a 600 s re-measurement and one post hoc Spacer option, still not pre-registered or run on the 265 upstream cases.

## 6. 威胁有效性 / Threats to validity
合成语料由生成器构造；译写改变性质表述；数学整数结论 ≠ C 语义结论；基准程序小；模型家族数量有限；LLM 输出随机；CPAchecker 比较的性质不同；真实代码覆盖近 0（Juliet 90–95% 函数无循环，其余带 I/O/指针；LIG-MM 为堆结构；v1.04 的工业抽样把这个"近 0"量化成 8/2085，见 §4k）。 Synthetic corpora are generator-built; **the front-end translation is assumed faithful (H1) and only differentially tested, never proved**; the rule itself is proved on paper only (§1b); **the two hold-outs we have are (i) same-family** (the 41-case complement) **and (ii) the post-cutoff additions** (§4m), of which the front end admits 64 of 265 and those are 61:3 negative, so they test soundness rather than proving power; "generalises to another population" is still not supported; **the CBMC column on the loop suites needed a missing 32-bit header package**, so its first run was an environment failure reported as 110 broken cells and had to be re-run whole; the solver is assumed sound (H2), tested by independent witness validation on 121 invariants; **the retained-volume floor of 1e-3 in §4n is mis-calibrated for full-32-bit declarations** — the correct non-overflow condition for `n*n` occupies 2.2e-5 of the declared range, so the floor discards the most informative boxes; it is applied as pre-registered and both columns are reported, but a floor chosen after calibration would change the second decimal, not the conclusion; **the contract arms' common denominator is 83, but 39 of those 83 never reach a query** (§4s: 28 are not valid C because the extraction dropped a declaration, 11 hit two syntactic restrictions); excluding them leaves 44 and moves no p-value, and one of them (`id_build`) is provable once two dead locals are removed, so the control's 17 is one short; **one of the three model arms in §4n is degenerate at the frozen 1500-token cap** (207 of 249 empty replies) and is disclosed rather than repaired, and four units carry `ERROR` because the frozen pipeline raised, which is "unknown", not "not proved"; translation changes the property statement; mathematical-integer conclusions are not C-semantics conclusions; benchmarks are small; limited model families; stochastic LLMs; CPAchecker compares a different property; real-code coverage is near zero.

## 7. 复现 / Reproducibility
`python3 -m pytest -q`（见 `docs/PAPER_READINESS.md` 最新条目）；各研究：`scripts/llm_study_*.py {freeze,generate,verify}`，`scripts/llm_repair_cascade.py`，`scripts/cascade_report.py --merged`，`scripts/final_summary_v076.py`；数据与协议在 `experiments/` 与 `experiments/protocols/`（协议在生成前冻结并提交）。API 密钥仅经环境变量传入，未入库。
**v1.03 复现 / v1.03 reproduction.** `scripts/ci_setup_v103.sh` 按 pin 稀疏检出基准并校验工具归档 sha256；`scripts/fairness_v103.py --shard N --shards M` 与 `scripts/independent_v103.py` 执行冻结排程（`merge` 子命令校验覆盖完整与索引唯一）；`scripts/analyze_v103.py` 从原始单元重算 `experiments/v103/*/summary.{json,md}`（以用例名为分母并断言索引一致）；`scripts/regression_v103.py` 记录 pytest 返回码与失败行。驱动 sha256、修订说明与冻结源哈希见各 `experiments/v103/*/protocol.json`；本机无 z3 时不执行驱动，只做分析与合并。
**v1.04 复现：见证批次 / v1.04 reproduction: the witness batch.** `scripts/witness_v104.py make --shard K/20 --column-base 1 --dialect set-20` 导出见证，`validate --validator {cpachecker,ultimate}` 复核，`merge` 折叠；工作流 `.github/workflows/v104-witness-batch.yml` 派发时接受 `shards` / `workers` / `timeout` / `validator` 四个输入，因此个例可以用不同预算重问（§4j 的 13 例就是这样分辨"难"与"截断"的；`validator=ultimate` 则用来跳过会把宿主打死的那一步）。证据在 `experiments/v104/witness/full165/`：每个用例的 `program.c`、`witness.yml`、两个校验器的日志与 `validation-*.json`；`summary.{json,md}` 由 `merge` 生成，四个结局（成立/未决/未校验/驳回）分列。 `tests/test_witness_v104.py` 的 36 个离线测试覆盖方言、列基准、整数加宽、续跑与摘要口径。
**v1.04 复现：证明规则与定理 / the rule and the theorem.** [`docs/SOUNDNESS.md`](SOUNDNESS.md) 是自足的：片段的语法与约束、带"出错"终态的小步语义、八类义务的推理规则、T1 的证明（含"符号执行是过近似"引理）、T2、两条假设的检验方式、以及义务到代码的逐行对应表（`typed_invariant_loops.py:68/76/101/107/112/115`、`typed_invariant_tree.py:195/196`、`typed_recurrence.py:50/58`）。
**v1.04 复现：工业覆盖边界 / v1.04 reproduction: the industrial boundary.** `scripts/industrial_v104.py freeze --external EXT` 下载四个按 sha256 钉住的归档、解包、跑各自配置步骤，并按路径哈希升序写出 `protocol.json`（892 个文件，逐文件哈希）；`scan --project P` 用 clang 的 JSON AST 逐文件枚举函数、按第一处阻塞特征分类、抽取片段内候选并重建 harness；`prove --project P` 每个候选一个子进程（进程组超时），`merge` 汇总四级分母。工作流 `.github/workflows/v104-industrial.yml` 以项目为矩阵、每项目独立配置，`limit` 输入只用于探针（不完整的运行不会被提交，`merge` 后有一处完整性检查）。证据在 `experiments/v104/industrial/`：`protocol.json`、每个项目的 `coverage.json`（含 AST 节点直方图）、`candidates.json`（含 harness 源文本）、`proofs/*.json` 与 `summary.{json,md}`。**v1.04 复现：留出集与社区套件 / v1.04 reproduction: hold-out and community suites.** `experiments/v104/holdout41/protocol.json` 是 400 例规则在 `termination-crafted-lit` 里的补集（41 例，逐例哈希），`heldout_v104.py run --shard K/5` 跑三个工具，`merge` 折叠并拒绝不完整捕获；见证由 `witness_v104.py make --protocol ... --svbench svbench-scale` 导出、`validate` 复核、`merge` 折叠。`experiments/v104/loopbench/` 是十个 `c/loop-*` 套件（203 例）的协议，**在 `1a6dd854` 冻结过一次而从未运行**，本次按修好的驱动重新冻结：203 个用例的 name/property/label/ABI/stratum/两个哈希逐项相同，609 个单元的排程逐字节相同，`refrozen` 字段记下原始 commit 与原因。`experiments/v104/loopbench/raw/` 保留每个单元的命令行、退出码与 stderr——CBMC 那 110 个"失败"就是靠它认出来的（`--32` 需要 `gcc-multilib`）。
**v1.05 复现：pin 之后的上游新增 / reproduction: the post-cutoff additions.** 两条命令就能重算普查：
`scripts/scan_upstream_v105.py --new <GitLab 检出 @5092e58a> --pin <GitHub 检出 @2e1723f> --out experiments/v104/upstream2026`
重写 `census.json`（7,072 例 / 51 目录 / 跑集 265），`heldout_v104.py freeze --external EXT --output ... --cases census.json --svbench-dir svbench-2026`
冻结协议；`heldout_v104.py run --shard K/20 --shards 20` 跑三个工具、`merge` 折叠。输入由
`ci_setup_v103.sh EXT sv2026` 准备（GitLab 部分克隆 + 只检出这 265 个源文件的稀疏检出，按 SHA 而不是按名字取）。
证据在 `experiments/v104/upstream2026/`：`census.json`（普查与规则）、`protocol.json`（265 例逐例两个哈希）、
`raw/<i>/`（每单元的命令行、退出码、stdout/stderr）。两个坑记在协议注释里：`trial` 会返回缓存的
`outcome.json`，所以**改完输入必须删掉整个 `raw/`**（删坏的单元等于按结果筛选）；用例路径必须是源文件，
第一版把 `.yml` 当成用例路径，三个工具都在读 yaml。
`tests/test_industrial_v104.py` 的 9 个离线测试固定了两处曾经算错的计数：typedef 参数按脱糖类型取界、带指针的循环函数不能被读成"没有循环"。

**v1.05 复现：契约臂 / reproduction: the contract arm.** `scripts/spec_v105.py freeze` → `run --shard K --shards 8 --workers 4` → `merge`；协议在任何真实调用之前提交（`a4f09efd` 处冻结，`prompt_template_note` 记下了 `__in` 那次更正在任何一行存在之前发生），747 个单元 × 每单元一次调用、无修复轮。对照是确定性的、已经提交（`baseline/`，83 例），所以 `merge` 不需要任何模型调用就能从分片行重算 `summary.md`；`merge` 也会拒绝不完整的分片、拒绝 `stub`、拒绝索引重复，并断言每一行加起来等于分母。验证过的两条命令：`python scripts/check_protocols.py`（全仓 19 个协议：no-freeze 5 / ok 8 / amended 6 / DRIFT 0）、`python -m pytest -q tests/test_spec_v105.py`（42 个测试）。若 merge 失败，`.github/workflows/v105-merge-replay.yml` 用已有运行的 artifact 重放「下载 → merge → 推送」，两分钟、零模型调用——**一次失败的 merge 不该值另一次 747 次调用**。 The control is deterministic and committed, so `merge` re-derives the summary from the shard rows with no model call, and a replay workflow re-runs download→merge→push against an existing run's artifacts.

## 8. 结论 / Conclusion

**C1（信任结构，可复核）。** 候选永远只是字符串：LLM、轨迹拟合器、Houdini 提议，未改动的验证器按
§1b 的八类义务接受或拒绝，误认证在每一个分母上都是 **0**（165 例、400 例、203 例社区套件、265 例
上游新增、892 个工业文件的抽样）。90 个证明导出为 SV-COMP 见证，两个与实现无共享代码的校验器复核、
零驳回，Ultimate 独立确认 **121/121** 条不变式 [8, 9]。这条主张的形状与 Clover [16] 相同，但它落在
**C 的无未定义行为**上，且验证器一行未改。 Candidates are strings; an unchanged verifier accepts or
rejects them; false certifications are 0 on every denominator, and 121/121 invariants were confirmed
by an independent validator.

**C2（瓶颈在覆盖，不在可靠性）。** 在全体 165 例上 Ultimate 证 135、我们证 90（配对 8:53，
p ≈ 3×10⁻⁹），所以本文**不**声称优于它；能声称的是 **8/165** 的独有覆盖、以及这个差距的来源：72 个
被前端拒收的程序里 Ultimate 证 50 个、我们 2 个。往上追一层，上游在我们 pin 之后新增 7,072 例，
前端接住 265 例、能翻译 64 例；工业代码 2,085 个含循环函数里 2,067 个第一处阻塞是内存、进入片段的 8 个
一个都没证出，且八条失败没有一条是"不变式难找"。**决定成败的是程序能不能进来，不是不变式找不找得到。**
On the full 165 we prove 90 against Ultimate's 135, so no superiority is claimed; what is claimed is
8/165 exclusive coverage and its cause: the front end refuses what the other tool accepts, and no
industrial failure was about finding an invariant.

**C3（LLM 的净贡献：三次测量，三次为零或反向）。** ①v1.04 的原子臂：最贵的两个实验买的是 3 个净新增
证明（p = 0.375 / 0.25）；②契约臂：10/83 对无模型对照 6/83（p = 0.219），过预注册门槛后 7 对 6
（p = 1），而把模型赢过的"按符号切半"加进对照族之后，对照**不需要任何模型**就证出了那两例（17/83），
残余信号消失；③在便宜价位上重问（E6c）：单模型单次 5/83 对 17/83、仅 S 1、仅 B 13、**p = 0.0018**，
但把同一份对照配上三模型九次的并集只剩 3 对 8、**p = 0.227**——所以只能说"这一臂上模型落后"；
④换到贵二十倍的价位（E6d）：4/83、1 对 14、**p = 0.000977**，几乎同一个结果，"便宜模型不行"
这个解释因此也被排除；⑤把上限从 2048 放到 16,384（E6b 补齐）：同一个对照下 13/83 对 17/83、
仅 S 2、仅 B 6、**p = 0.289**——**落后消失**。
五次测量合起来支持一句更窄也更可检验的话：**在这个片段里，模型的净贡献从未为正；而"落后"本身
取决于上限，不取决于模型或价位。** Five measurements, none positive. Two are significantly negative
and both sit at a 2,048 cap; at the same cap a model twenty times the price gives the same answer, so
"the cheap model cannot do it" is out; and at 16,384 the loss is no longer significant. What survives
is narrower: no positive net contribution in this fragment, and "behind" is a property of the cap,
not of the model or the price.

**边界 / the boundary, in one sentence.** 我们不声称优于 Ultimate（§4e）、不把结论外推到别的程序
种群（§4l、§4m 的分母都写明了）、不含非线性多项式不变式（§5b 第 1 条），且可靠性定理是纸面证明、
不是机器检验（§5b 第 4 条）。 No superiority, no population-level generalisation, no nonlinear
invariants, and the soundness theorem is proved on paper rather than in a proof assistant.

## 附录 A. LLM 实验总账 / Appendix A. The whole bill

全文所有 LLM 调用的 token 与开销，按臂列出。每个数字由 `scripts/llm_ledger.py` 从七个
`results.json` 现算（`--check` 在不一致时非零退出），逐条明细在 `docs/LLM_LEDGER.md`。

| 实验 | 单元 | 调用 | prompt | completion | 生成耗时 | 估算 USD |
| --- | --- | --- | --- | --- | --- | --- |
| v1.04 arm L（原子，3 模型 × 3 次） | 837 | 970 | 658,687 | 2,255,652 | 5.27 h | 9.17 |
| v1.04 追加 16k | 558 | 614 | 421,321 | 3,592,229 | 7.40 h | 14.62 |
| v1.05 E6（契约臂，3 模型 × 3 次） | 747 | 747 | 329,844 | 438,571 | 2.32 h | 1.87 |
| v1.06 E6b（deepseek @16k；曾 void，2026-11-27 补齐） | 249 | 249 | 110,337 | 1,666,913 | 2.77 h | **1.02** |
| v1.07 E6c（gpt-4.1-mini @2048，83 次流式） | 83 | 83 | 34,555 | 1,709 | 0.05 h | 0.02 |
| v1.08 E6d（claude @2048，第二价位） | 83 | 83 | 38,614 | 8,263 | 0.12 h | 0.24 |
| v1.09 E6e（gpt-4.1-mini，每例三次抽样；83 次命中缓存故只付 166 次） | 249 | 166 | 103,665 | 4,978 | 0.06 h | 0.05 |
| **合计** | **2,806** | **2,912** | **1,697,023** | **7,968,315** | **17.98 h** | **26.98** |

**金额是估算，不是发票 / an estimate, not an invoice.** 端点是代理，其账单不在仓库里；价目按公开
价目代入（`gpt-4.1-mini` 0.40/1.60、`claude-sonnet-4-5` 3.00/15.00 USD 每百万 token；
`deepseek-v4.1-flash-ark` 是内部别名，按 DeepSeek 官方 flash 价目 0.15/0.60 代入（2026-11 核对），
别名可能含代理加价）。价目减半到加倍给出 **$13.49 – $53.96**，所以正确的写法是"十到五十美元量级"。
The endpoint is a proxy whose invoice is not in this repository, so the money column is a list-price
estimate with a 2x bracket; the correct statement is "on the order of ten to fifty dollars".

三件事只有这张表能说清 / three things only the table shows. ①**84% 的账单在 `claude-sonnet-4-5`
上**（$22.63，几乎全在 v1.04 的两臂）；整个契约臂线（E6 → E6e，五个臂、1,411 个单元）合计
**$3.20**。贵不贵由"输出单价 × 输出长度"决定，不由实验数量决定。②**把 E6b 那个 void 补上只花了
$0.95**，而它是这份总账里最后一个未回答的问题——现在它回答了，而且答案是反向的（§4r）。
③**最贵的两臂买的是 3 个净新增证明**（p = 0.375 / 0.25），而最便宜的 E6c（$0.02）买的是本文
学到的最尖锐的一个否定结果。 84% of the bill is `claude` and nearly all of it is v1.04's two arms;
the entire contract-arm line, five arms and 1,411 units, costs $3.20; closing the void cost $0.95.

## 参考文献 / References

编号与 `paper/REFERENCES.md` 一致；那份额外记了每条 DOI 的 Crossref 返回值与每个 PDF 的
HTTP 探测结果（`python scripts/check_references.py --live` 可重跑）。 Numbering matches
`paper/REFERENCES.md`, which also records how each DOI and each PDF was checked.

[1] P. Cousot, R. Cousot. Abstract interpretation: a unified lattice model for static analysis of
programs by construction or approximation of fixpoints. *POPL 1977*, 238–252.
https://doi.org/10.1145/512950.512973 · https://www.di.ens.fr/~cousot/COUSOTpapers/publications.www/CousotCousot-POPL-77-ACM-p238--252-1977.pdf

[2] C. Flanagan, K. R. M. Leino. Houdini, an Annotation Assistant for ESC/Java. *FME 2001*, LNCS,
500–517. https://doi.org/10.1007/3-540-45251-6_29 ·
https://ftpmirror.your.org/pub/misc/bitsavers/pdf/dec/tech_reports/SRC-TN-2000-003.pdf

[3] M. D. Ernst, J. H. Perkins, P. J. Guo, S. McCamant, C. Pacheco, M. S. Tschantz, C. Xiao. The
Daikon system for dynamic detection of likely invariants. *Science of Computer Programming*
69(1–3):35–45, 2007. https://doi.org/10.1016/j.scico.2007.01.015 ·
https://homes.cs.washington.edu/~mernst/pubs/daikon-tool-scp2007.pdf

[4] P. Garg, C. Löding, P. Madhusudan, D. Neider. ICE: A Robust Framework for Learning Invariants.
*CAV 2014*, 69–87. https://doi.org/10.1007/978-3-319-08867-9_5 ·
https://link.springer.com/content/pdf/10.1007/978-3-319-08867-9_5.pdf

[5] E. Clarke, D. Kroening, F. Lerda. A Tool for Checking ANSI-C Programs. *TACAS 2004*, 168–176.
https://doi.org/10.1007/978-3-540-24730-2_15 ·
https://link.springer.com/content/pdf/10.1007/978-3-540-24730-2_15.pdf

[6] D. Beyer, M. E. Keremoglu. CPAchecker: A Tool for Configurable Software Verification. *CAV 2011*,
184–190. https://doi.org/10.1007/978-3-642-22110-1_16 ·
https://www.sosy-lab.org/research/pub/2011-CAV.CPAchecker_A_Tool_for_Configurable_Software_Verification.pdf

[7] M. Heizmann, J. Hoenicke, A. Podelski. Software Model Checking for People Who Love Automata.
*CAV 2013*, 36–52. https://doi.org/10.1007/978-3-642-39799-8_2 ·
https://link.springer.com/content/pdf/10.1007%2F978-3-642-39799-8_2.pdf

[8] D. Beyer, M. Dangl, D. Dietsch, M. Heizmann, A. Stahlbauer. Witness validation and stepwise
testification across software verifiers. *ESEC/FSE 2015*, 721–733.
https://doi.org/10.1145/2786805.2786867 ·
https://www.sosy-lab.org/research/pub/2015-FSE.Witness_Validation_and_Stepwise_Testification_across_Software_Verifiers.pdf

[9] D. Beyer. State of the Art in Software Verification and Witness Validation: SV-COMP 2024.
*TACAS 2024*, 299–329. https://doi.org/10.1007/978-3-031-57256-2_15 ·
https://link.springer.com/content/pdf/10.1007/978-3-031-57256-2_15.pdf

[10] K. R. M. Leino. Dafny: An Automatic Program Verifier for Functional Correctness. *LPAR-16
2010*, LNCS 6355, 348–370. https://doi.org/10.1007/978-3-642-17511-4_20 ·
https://www.microsoft.com/en-us/research/wp-content/uploads/2008/12/dafny_krml203.pdf

[11] S. Polu, I. Sutskever. Generative Language Modeling for Automated Theorem Proving.
arXiv:2009.03393, 2020. https://arxiv.org/abs/2009.03393 · https://arxiv.org/pdf/2009.03393

[12] G. Lample, M.-A. Lachaux, T. Lavril, X. Martinet, A. Hayat, G. Ebner, A. Rodriguez,
T. Lacroix. HyperTree Proof Search for Neural Theorem Proving. *NeurIPS 35* (2022), 26337–26349.
https://doi.org/10.52202/068431-1910 · https://arxiv.org/pdf/2205.11491

[13] Y. Wu, A. Q. Jiang, W. Li, M. N. Rabe, C. Staats, M. Jamnik, C. Szegedy. Autoformalization
with Large Language Models. *NeurIPS 35* (2022), 32353–32368.
https://doi.org/10.52202/068431-2344 · https://arxiv.org/pdf/2205.12615

[14] E. First, M. N. Rabe, T. Ringer, Y. Brun. Baldur: Whole-Proof Generation and Repair with Large
Language Models. *ESEC/FSE 2023*, 1229–1241. https://doi.org/10.1145/3611643.3616243 ·
https://arxiv.org/pdf/2303.04910

[15] H. Wu, C. Barrett, N. Narodytska. Lemur: Integrating Large Language Models in Automated
Program Verification. *ICLR 2024*. https://arxiv.org/pdf/2310.04870

[16] C. Sun, Y. Sheng, O. Padon, C. Barrett. Clover: Closed-Loop Verifiable Code Generation.
*AI Verification (AIV 2024)*, LNCS, 134–155. https://doi.org/10.1007/978-3-031-65112-0_7 ·
https://arxiv.org/pdf/2310.17807

[17] M. Endres, S. Fakhoury, S. Chakraborty, S. K. Lahiri. Can Large Language Models Transform
Natural Language Intent into Formal Method Postconditions? *Proc. ACM Softw. Eng.* 1(FSE), 2024,
1889–1912. https://doi.org/10.1145/3660791 · https://arxiv.org/pdf/2310.01831

[18] S. Chakraborty, G. Ebner, S. Bhat, S. Fakhoury, S. Fatima, S. Lahiri, N. Swamy. Towards Neural
Synthesis for SMT-Assisted Proof-Oriented Programming. *ICSE 2025*, 1755–1767.
https://doi.org/10.1109/ICSE55347.2025.00002 · https://arxiv.org/pdf/2405.01787

[19] T. H. Trinh, Y. Wu, Q. V. Le, H. He, T. Luong. Solving olympiad geometry without human
demonstrations. *Nature* 625:476–482, 2024. https://doi.org/10.1038/s41586-023-06747-5 ·
https://www.nature.com/articles/s41586-023-06747-5.pdf

[20] B. Romera-Paredes, M. Barekatain, A. Novikov, M. Balog, M. P. Kumar, E. Dupont, F. J. R. Ruiz,
J. S. Ellenberg, P. Wang, O. Fawzi, P. Kohli, A. Fawzi. Mathematical discoveries from program search
with large language models. *Nature* 625:468–475, 2024.
https://doi.org/10.1038/s41586-023-06924-6 · https://www.nature.com/articles/s41586-023-06924-6.pdf

[21] Y. Chervonyi, T. H. Trinh, M. Olšák, X. Yang, H. Nguyen, M. Menegali, J. Jung, J. Kim, V. Verma,
Q. V. Le, T. Luong. Gold-medalist Performance in Solving Olympiad Geometry with AlphaGeometry2.
arXiv:2502.03544, 2025. https://arxiv.org/abs/2502.03544 · https://arxiv.org/pdf/2502.03544

[22] A. Wei, T. Sun, T. Suresh, H. Wu, K. Wang, A. Aiken. Quokka: Accelerating Program Verification
with LLMs via Invariant Synthesis. arXiv:2509.21629, 2025.
https://arxiv.org/abs/2509.21629 · https://arxiv.org/pdf/2509.21629

[23] M. R. Akhond, S. Chakraborty, G. Uddin. LLM For Loop Invariant Generation and Fixing: How Far
Are We? arXiv:2511.06552, 2025. https://arxiv.org/abs/2511.06552 · https://arxiv.org/pdf/2511.06552

