# 冻结前的闭包闸门 / the closure gate

> 由 `python scripts/assert_closed.py --write` 生成。数字不手填。

## 它拦什么

契约臂的 83 个源里有 **28 个不是封闭的程序**：v1.04 提取 `_unwindboundN` 时只留了函数体，
文件作用域的 `int counter;` 被丢掉，正文里于是写着 `while ((counter++) < bound)` 而
`counter` 在全文找不到声明。`pycparser` 不做类型检查，所以它照样解析；最先发现的是表达式
编码器，报 `Unsupported typed C expression or side effect: UnaryOp` —— 一句关于操作符的话，
说的是作用域。

事后普查能解释这件事，但不能阻止它。这道闸门阻止它：**文本没有被封闭的用例，不进冻结集。**

## 三个判定，只有一个算失败

| 判定 | 含义 | 闸门 |
| --- | --- | --- |
| `OPEN` | 有名字解析不到声明，或有局部在未写过的路径上被读 | **拒绝** |
| `FRAGMENT` | 封闭，但在前端接受的子集之外（循环体内声明、语句间声明、声明未初始化、文件作用域声明、`while ((i++) < n)`） | 放行，记录 |
| `CLOSED` | 两者都不是 | 放行 |

`FRAGMENT` 必须放行：那是**工具的子集**，不是程序的缺陷 —— `unsigned int i; i = 0;` 是合法的 C，
前端仍会因为 `Initialized named scalar locals required` 拒绝它。一道会为工具自己的限制报警的
闸门，一周之内就会被人关掉。

## 现在的树

| 协议 | 用例 | CLOSED | OPEN | FRAGMENT | UNREADABLE |
| --- | --- | --- | --- | --- | --- |
| `experiments/v105/spec/protocol.json` | 83 | 44 | 28 | 11 | 0 |
| `experiments/v106/e6b/protocol.json` | 83 | 44 | 28 | 11 | 0 |
| `experiments/v107/e6c/protocol.json` | 83 | 44 | 28 | 11 | 0 |
| `experiments/v108/e6d/protocol.json` | 83 | 44 | 28 | 11 | 0 |
| `experiments/v109/e6e/protocol.json` | 83 | 44 | 28 | 11 | 0 |

5 个协议共 415 个单元、83 个不同的源：**CLOSED 44 / OPEN 28 / FRAGMENT 11**。

五个协议共用同一批 83 个源，所以五行的计数相同。这不是五次独立发现，是同一个缺陷在五次冻结里
都在，而五次都没有一道闸门问过这个问题。

## 三个数怎么对上

| | 数 | 出处 |
| --- | --- | --- |
| `CLOSED` | 44 | 与 §4s 的可比较分母同数 —— 一条路读前端消息，一条路读 AST，落在同一个数上 |
| `OPEN` | 28 | 自由标识符 |
| `FRAGMENT` | 11 | 循环体内声明 2、语句间声明 7、声明未初始化 2 |

按最具体的一条归类，一例只记一次；逐例的全部理由在 `docs/closed_inputs.json` 里。

## 修好之后它就不响了

普查的 `repair()` 把 39 例逐条改写（作用域、定值、操作数顺序都先检查再改），改写后的文本
**没有一例还是 `OPEN`**。这一条由 `tests/test_assert_closed.py` 钉住：闸门与修复是两条独立的
判断，要是对不上，必须有人解释。

## 边界

- **判的是协议里的文本**。`spec_v105.prove` 把 `case['source']` 原样交给 `houdini_loops`，
  所以文本里保留下来的文件作用域声明算已声明。判输入，不判输入的来历。
- **只审带源码的协议**。v1.04 那 265 例只有 `path` 指向一个不在本仓库的外部 checkout，
  闸门读不到它们，也就不假装读得到。
- **不改冻结的数字**。这五个协议已经冻了，`--audit` 对它们只报告、总是退出 0；
  拒绝只发生在 `--protocol` 上，也就是下一次冻结时。

## 用法

```bash
python scripts/assert_closed.py --audit      # 五个协议，总是退出 0
python scripts/assert_closed.py --protocol experiments/v105/spec/protocol.json   # 闸门，
                                            # 有 OPEN 即退出 1
python scripts/assert_closed.py --check      # 提交的侧车文件与一次新审计不符即退出 1
```
