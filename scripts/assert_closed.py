"""May this program enter a frozen population at all?

The census in `frontend_census.py` answers a postmortem question: of the 83 cases that were frozen,
why did 39 never reach an obligation? It answers it well, and one of its four causes turns out not
to be about this pipeline at all. Twenty-eight cases are not valid C. The v1.04 extraction that
produced the `_unwindboundN` variants kept the function and dropped the file-scope `int counter;`,
so the text says `while ((counter++) < bound)` with `counter` declared nowhere. `pycparser` does not
type-check, so it parses; the first component to notice is the expression encoder, which reports
`Unsupported typed C expression or side effect: UnaryOp` -- a message about the operator, about a
scope defect. Both our reading and the tool's message pointed at the wrong thing for a while.

A postmortem cannot prevent that. A gate can, and this is it: a case whose text is not closed --
whose every name resolves inside the text and whose every read has a write before it on every path
-- must not be frozen, whatever the pipeline does with it afterwards.

Three verdicts, and only one of them is a failure:

  OPEN        a name resolves to nothing, or a local is read on a path that has not written it.
              The program is not self-contained; no amount of front-end support would make its
              verdict mean what the study says it means. This fails the gate.
  FRAGMENT    closed, but outside the subset this front end accepts: a declaration between
              statements, a declaration in a loop body, `while ((i++) < n)`, a file-scope
              declaration, or a local that is declared without an initializer and never read.
              These are limits of the tool, not defects of the program, so they are reported and
              passed -- a gate that fails on a tool's own subset would be turned off within a week.
  CLOSED      neither of the above.

Two deliberate choices about scope:

  * The unit is the text the protocol carries, because that text is what `houdini_loops` receives
    (`spec_v105.prove` passes `case['source']` straight through). A file-scope declaration that the
    text kept therefore counts as declared here, even though the translator that built the text had
    dropped others -- the gate judges the input, not the provenance of the input.
  * Only protocols that carry their cases' sources can be audited. That is the five `spec`
    protocols. The 265 upstream cases of v1.04 name a `path` into an external checkout that is not
    in this repository, so a gate that read them would not run on a fresh clone.

usage:
  assert_closed.py --audit                 # every protocol that carries sources; always exits 0
  assert_closed.py --protocol PATH         # the gate; exits 1 if any case is OPEN
  assert_closed.py --write                 # regenerate docs/closed_inputs.json + docs/CLOSED_INPUTS.md
  assert_closed.py --check                 # verify the committed sidecar against a fresh audit
"""
import argparse
import collections
import json
import sys
from pathlib import Path

from pycparser import c_ast, c_parser

ROOT = Path(__file__).resolve().parents[1]
DOC_JSON = ROOT / 'docs' / 'closed_inputs.json'
DOC_MD = ROOT / 'docs' / 'CLOSED_INPUTS.md'

HARNESS_PREFIX = '__VERIFIER_'
LOOPS = (c_ast.While, c_ast.For, c_ast.DoWhile)
INCREMENT = ('p++', 'p--', '++', '--')

# Which fragment reason names a case when it has several. Most specific first: a declaration inside
# a loop body is also a declaration between statements, and the loop is the narrower complaint.
FRAGMENT_ORDER = ('declaration-in-loop-body', 'declaration-between-statements',
                  'uninitialized-declaration', 'globals', 'increment-in-expression')
FRAGMENT_LABEL = {'declaration-in-loop-body': '循环体内声明',
                  'declaration-between-statements': '语句间声明',
                  'uninitialized-declaration': '声明未初始化',
                  'globals': '文件作用域声明',
                  'increment-in-expression': '条件里自增'}


class Unreadable(Exception):
    """The text cannot be parsed or is not one function definition. Not a closure verdict."""


# --------------------------------------------------------------------------------------------------
# reading a unit
# --------------------------------------------------------------------------------------------------
def walk(node):
    if not isinstance(node, c_ast.Node):
        return
    yield node
    for _, child in node.children():
        yield from walk(child)


def unit(source):
    """The parsed file and its single function definition."""
    ast = c_parser.CParser().parse(source)
    funcs = [n for n in ast.ext if isinstance(n, c_ast.FuncDef)]
    if len(funcs) != 1:
        raise Unreadable('expected one function definition, found %d' % len(funcs))
    return ast, funcs[0]


def declared(func):
    """Every name the text itself binds: parameters, locals at any depth, and file-scope objects.

    File scope is collected by the caller and merged, because where a name is declared does not
    change whether it is declared -- only whether this front end will accept the declaration."""
    names = set()
    args = func.decl.type.args
    for p in (args.params if args is not None else []):
        if getattr(p, 'name', None):
            names.add(p.name)
    for n in walk(func.body):
        if isinstance(n, c_ast.Decl) and n.name:
            names.add(n.name)
    return names


def free_names(ast, func):
    """Names read in the body that the text never declares, excluding the harness vocabulary.

    A call target is not a variable read: `__VERIFIER_assert` and any other external function is a
    name in the text with no declaration, and it is the front end's business whether it accepts the
    call. Only an *object* with no declaration has no value to speak of."""
    declared_here = declared(func) | {d.name for d in ast.ext
                                     if isinstance(d, c_ast.Decl) and d.name}
    used, called = set(), set()
    for n in walk(func.body):
        if isinstance(n, c_ast.ID):
            used.add(n.name)
        elif isinstance(n, c_ast.FuncCall) and isinstance(n.name, c_ast.ID):
            called.add(n.name.name)
    return sorted(used - declared_here - called - {x for x in used if x.startswith(HARNESS_PREFIX)})


# --------------------------------------------------------------------------------------------------
# definite assignment, on the AST
# --------------------------------------------------------------------------------------------------
class Flow:
    """Is every read preceded by a write on every path that reaches it?

    A forward walk over one statement list, carrying a map from each local to "written on every path
    so far". Three rules make it sound for the only question asked: a loop body is analysed from the
    state at the loop's entry, because it may not run and may run again; an `if` without `else` joins
    with the state before it; and a declaration without an initializer resets its name, because
    re-entering the block makes the value indeterminate again.

    A condition is never rolled back after a loop: `while (C)` evaluates C at least once and again
    when it fails, so whatever C wrote is written on every path that leaves the loop."""

    def __init__(self, sure, bad):
        self.sure = dict(sure)
        self.bad = bad

    def fork(self):
        return Flow(self.sure, self.bad)

    def _write(self, target):
        if isinstance(target, c_ast.ID):
            if target.name in self.sure:
                self.sure[target.name] = True
            return
        self.read(target)          # `a[i] = v` reads `a` and `i`, and writes neither

    def read(self, expr):
        if expr is None:
            return
        if isinstance(expr, c_ast.Assignment):
            self.read(expr.rvalue)
            if expr.op != '=':
                self.read(expr.lvalue)          # `+=` reads its target
            self._write(expr.lvalue)
            return
        if isinstance(expr, c_ast.UnaryOp) and expr.op in INCREMENT:
            self.read(expr.expr)
            self._write(expr.expr)
            return
        if isinstance(expr, c_ast.ID):
            if not self.sure.get(expr.name, True):
                self.bad.append(expr.name)
            return
        for _, child in expr.children():
            self.read(child)

    def stmt(self, st):
        if st is None:
            return
        if isinstance(st, c_ast.Compound):
            for s in st.block_items or []:
                self.stmt(s)
            return
        if isinstance(st, c_ast.Decl):
            if st.init is not None:
                self.read(st.init)
                if st.name in self.sure:
                    self.sure[st.name] = True
            elif st.name in self.sure:
                self.sure[st.name] = False
            return
        if isinstance(st, c_ast.Assignment):
            self.read(st)
            return
        if isinstance(st, c_ast.UnaryOp):
            self.read(st)
            return
        if isinstance(st, c_ast.If):
            self.read(st.cond)
            then = self.fork()
            then.stmt(st.iftrue)
            if st.iffalse is not None:
                other = self.fork()
                other.stmt(st.iffalse)
                joined = {k: then.sure[k] and other.sure[k] for k in self.sure}
            else:
                joined = {k: then.sure[k] and self.sure[k] for k in self.sure}
            self.sure = joined
            return
        if isinstance(st, c_ast.While):
            self.read(st.cond)
            self.fork().stmt(st.stmt)           # may not run; body state is dropped
            return
        if isinstance(st, c_ast.DoWhile):
            self.stmt(st.stmt)                  # runs at least once
            self.read(st.cond)
            return
        if isinstance(st, c_ast.For):
            self.stmt(st.init)
            self.read(st.cond)
            self.fork().stmt(st.stmt)           # may not run
            return
        self.read(st)


def unassigned_reads(func):
    """Locals read on some path before being written, plus the locals they would need to be."""
    sure = {}
    for n in walk(func.body):
        if isinstance(n, c_ast.Decl) and n.name:
            sure[n.name] = n.init is not None
    args = func.decl.type.args
    for p in (args.params if args is not None else []):
        if getattr(p, 'name', None):
            sure[p.name] = True                 # a parameter arrives written
    bad = []
    Flow(sure, bad).stmt(func.body)
    return sorted(set(bad))


# --------------------------------------------------------------------------------------------------
# the subset this front end accepts, as facts about the text
# --------------------------------------------------------------------------------------------------
def blocks(func):
    for n in walk(func.body):
        if isinstance(n, c_ast.Compound) and n.block_items:
            yield n.block_items


def fragment_facts(ast, func):
    """Reasons a closed program may still be refused, each one a property of the text."""
    globals_ = sorted(d.name for d in ast.ext if isinstance(d, c_ast.Decl) and d.name)
    middle = []
    for items in blocks(func):
        seen = False
        for s in items:
            if isinstance(s, c_ast.Decl):
                if seen:
                    middle.append(s.name)
            else:
                seen = True
    loops = [n for n in walk(func.body) if isinstance(n, LOOPS)]
    loop_decls = sorted({n.name for l in loops for n in walk(l.stmt)
                         if isinstance(n, c_ast.Decl) and n.name})
    cond_increment = sorted({n.expr.name for l in loops for n in walk(l.cond)
                             if isinstance(n, c_ast.UnaryOp) and n.op in INCREMENT
                             and isinstance(n.expr, c_ast.ID)})
    # `Initialized named scalar locals required` is the front end's own sentence, and it is a rule
    # about the declaration, not about the program: `unsigned int i; i = 0;` is closed and still
    # refused. So every local without an initializer is listed here, read later or not.
    uninitialized = sorted({n.name for n in walk(func.body)
                            if isinstance(n, c_ast.Decl) and n.name and n.init is None})
    return {'globals': globals_, 'declaration-between-statements': sorted(set(middle)),
            'declaration-in-loop-body': loop_decls, 'increment-in-expression': cond_increment,
            'uninitialized-declaration': uninitialized}


def classify(source):
    """One verdict per case, with the reasons that produced it."""
    try:
        ast, func = unit(source)
    except Unreadable as exc:
        return {'verdict': 'UNREADABLE', 'reasons': [str(exc)]}
    except Exception as exc:                    # pycparser raises its own parse error type
        return {'verdict': 'UNREADABLE', 'reasons': ['%s: %s' % (type(exc).__name__, str(exc)[:160])]}
    free = free_names(ast, func)
    unassigned = unassigned_reads(func)
    if free or unassigned:
        return {'verdict': 'OPEN',
                'reasons': (['free: ' + n for n in free] +
                            ['read-before-write: ' + n for n in unassigned])}
    frag = {k: v for k, v in fragment_facts(ast, func).items() if v}
    return {'verdict': 'FRAGMENT' if frag else 'CLOSED',
            'reasons': ['%s: %s' % (k, ', '.join(v)) for k, v in sorted(frag.items())]}


# --------------------------------------------------------------------------------------------------
# protocols
# --------------------------------------------------------------------------------------------------
def protocols():
    return sorted((ROOT / 'experiments').glob('**/protocol.json'))


def audit_one(path):
    plan = json.loads(Path(path).read_text(encoding='utf-8'))
    cases = [c for c in (plan.get('cases') or []) if isinstance(c.get('source'), str)]
    rows = []
    for c in cases:
        name = (c.get('corpus') + '/' + c.get('name')) if c.get('corpus') else str(c.get('name'))
        rows.append({'case': name, **classify(c['source'])})
    return {'protocol': Path(path).resolve().relative_to(ROOT).as_posix(),
            'cases': len(rows), 'rows': rows,
            'counts': dict(collections.Counter(r['verdict'] for r in rows))}


def audit():
    out = [audit_one(p) for p in protocols()]
    out = [o for o in out if o['cases']]
    distinct = {}
    for o in out:
        for r in o['rows']:
            distinct.setdefault(r['case'], r)
    verdicts = collections.Counter(r['verdict'] for r in distinct.values())
    primary = collections.Counter()
    for r in distinct.values():
        if r['verdict'] == 'FRAGMENT':
            primary[next(k for k in FRAGMENT_ORDER
                         if any(x.startswith(k + ':') for x in r['reasons']))] += 1
    return {'protocols': out,
            'total': sum(o['cases'] for o in out),
            'distinct': len(distinct),
            'verdicts': dict(verdicts),
            'fragment_by_primary_reason': dict(primary),
            'open_by_name': sorted(k for k, v in distinct.items() if v['verdict'] == 'OPEN')}


def gate(path):
    """The gate itself: a protocol with one OPEN case does not pass."""
    one = audit_one(path)
    open_cases = [r for r in one['rows'] if r['verdict'] == 'OPEN']
    print('%s: %d cases, %d open' % (one['protocol'], one['cases'], len(open_cases)))
    for r in open_cases:
        print('  %-52s %s' % (r['case'], '; '.join(r['reasons'])))
    return 0 if not open_cases else 1


def summary(doc):
    out = ['%-46s %6s %7s %5s %9s %11s' % ('protocol', 'cases', 'closed', 'open', 'fragment', 'unreadable')]
    for o in doc['protocols']:
        c = o['counts']
        out.append('%-46s %6d %7d %5d %9d %11d' % (o['protocol'], o['cases'], c.get('CLOSED', 0),
                                                    c.get('OPEN', 0), c.get('FRAGMENT', 0),
                                                    c.get('UNREADABLE', 0)))
    out.append('')
    out.append('%d cases over %d protocols, %d distinct sources; %d open'
               % (doc['total'], len(doc['protocols']), doc['distinct'], len(doc['open_by_name'])))
    return '\n'.join(out)


def markdown(doc):
    v = doc['verdicts']
    frag = doc['fragment_by_primary_reason']
    open_n, closed_n = v.get('OPEN', 0), v.get('CLOSED', 0)
    L = ['# 冻结前的闭包闸门 / the closure gate', '',
         '> 由 `python scripts/assert_closed.py --write` 生成。数字不手填。', '',
         '## 它拦什么', '',
         '契约臂的 %d 个源里有 **%d 个不是封闭的程序**：v1.04 提取 `_unwindboundN` 时只留了函数体，'
         % (doc['distinct'], open_n),
         '文件作用域的 `int counter;` 被丢掉，正文里于是写着 `while ((counter++) < bound)` 而',
         '`counter` 在全文找不到声明。`pycparser` 不做类型检查，所以它照样解析；最先发现的是表达式',
         '编码器，报 `Unsupported typed C expression or side effect: UnaryOp` —— 一句关于操作符的话，',
         '说的是作用域。', '',
         '事后普查能解释这件事，但不能阻止它。这道闸门阻止它：**文本没有被封闭的用例，不进冻结集。**', '',
         '## 三个判定，只有一个算失败', '',
         '| 判定 | 含义 | 闸门 |', '| --- | --- | --- |',
         '| `OPEN` | 有名字解析不到声明，或有局部在未写过的路径上被读 | **拒绝** |',
         '| `FRAGMENT` | 封闭，但在前端接受的子集之外（循环体内声明、语句间声明、'
         '声明未初始化、文件作用域声明、`while ((i++) < n)`） | 放行，记录 |',
         '| `CLOSED` | 两者都不是 | 放行 |', '',
         '`FRAGMENT` 必须放行：那是**工具的子集**，不是程序的缺陷 —— `unsigned int i; i = 0;` 是合法的 C，',
         '前端仍会因为 `Initialized named scalar locals required` 拒绝它。一道会为工具自己的限制报警的',
         '闸门，一周之内就会被人关掉。', '',
         '## 现在的树', '',
         '| 协议 | 用例 | CLOSED | OPEN | FRAGMENT | UNREADABLE |',
         '| --- | --- | --- | --- | --- | --- |']
    for o in doc['protocols']:
        c = o['counts']
        L.append('| `%s` | %d | %d | %d | %d | %d |' % (o['protocol'], o['cases'], c.get('CLOSED', 0),
                                                        c.get('OPEN', 0), c.get('FRAGMENT', 0),
                                                        c.get('UNREADABLE', 0)))
    L += ['', '%d 个协议共 %d 个单元、%d 个不同的源：**CLOSED %d / OPEN %d / FRAGMENT %d**。'
          % (len(doc['protocols']), doc['total'], doc['distinct'], closed_n, open_n,
             v.get('FRAGMENT', 0)), '',
          '五个协议共用同一批 %d 个源，所以五行的计数相同。这不是五次独立发现，是同一个缺陷在五次冻结里'
          % doc['distinct'],
          '都在，而五次都没有一道闸门问过这个问题。', '',
          '## 三个数怎么对上', '',
          '| | 数 | 出处 |', '| --- | --- | --- |',
          '| `CLOSED` | %d | 与 §4s 的可比较分母同数 —— 一条路读前端消息，一条路读 AST，落在同一个数上 |'
          % closed_n,
          '| `OPEN` | %d | 自由标识符 |' % open_n,
          '| `FRAGMENT` | %d | %s |' % (v.get('FRAGMENT', 0),
                                        '、'.join('%s %d' % (FRAGMENT_LABEL[k], frag.get(k, 0))
                                                 for k in FRAGMENT_ORDER if frag.get(k))),
          '', '按最具体的一条归类，一例只记一次；逐例的全部理由在 `docs/closed_inputs.json` 里。', '',
          '## 修好之后它就不响了', '',
          '普查的 `repair()` 把 %d 例逐条改写（作用域、定值、操作数顺序都先检查再改），改写后的文本'
          % (open_n + v.get('FRAGMENT', 0)),
          '**没有一例还是 `OPEN`**。这一条由 `tests/test_assert_closed.py` 钉住：闸门与修复是两条独立的',
          '判断，要是对不上，必须有人解释。', '',
          '## 边界', '',
          '- **判的是协议里的文本**。`spec_v105.prove` 把 `case[\'source\']` 原样交给 `houdini_loops`，',
          '  所以文本里保留下来的文件作用域声明算已声明。判输入，不判输入的来历。',
          '- **只审带源码的协议**。v1.04 那 265 例只有 `path` 指向一个不在本仓库的外部 checkout，',
          '  闸门读不到它们，也就不假装读得到。',
          '- **不改冻结的数字**。这五个协议已经冻了，`--audit` 对它们只报告、总是退出 0；',
          '  拒绝只发生在 `--protocol` 上，也就是下一次冻结时。', '',
          '## 用法', '',
          '```bash', 'python scripts/assert_closed.py --audit      # 五个协议，总是退出 0',
          'python scripts/assert_closed.py --protocol experiments/v105/spec/protocol.json   # 闸门，',
          '                                            # 有 OPEN 即退出 1',
          'python scripts/assert_closed.py --check      # 提交的侧车文件与一次新审计不符即退出 1',
          '```']
    return '\n'.join(L) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--audit', action='store_true')
    ap.add_argument('--protocol')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    if a.protocol:
        return gate(ROOT / a.protocol if not Path(a.protocol).is_absolute() else Path(a.protocol))
    doc = audit()
    if a.write:
        DOC_JSON.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        DOC_MD.write_text(markdown(doc), encoding='utf-8')
        print('wrote %s and %s' % (DOC_JSON.relative_to(ROOT), DOC_MD.relative_to(ROOT)))
        return 0
    if a.check:
        fresh = json.dumps(doc, indent=1, ensure_ascii=False) + '\n'
        if not DOC_JSON.exists():
            print('missing %s; run --write' % DOC_JSON.relative_to(ROOT))
            return 1
        old = DOC_JSON.read_text(encoding='utf-8')
        if old != fresh:
            print('%s is stale; run --write' % DOC_JSON.relative_to(ROOT))
            return 1
        print('ok: %d protocols, %d cases, %d open'
              % (len(doc['protocols']), doc['total'], len(doc['open_by_name'])))
        return 0
    print(json.dumps(doc, indent=1, ensure_ascii=False) if a.json else summary(doc))
    return 0


if __name__ == '__main__':
    sys.exit(main())
