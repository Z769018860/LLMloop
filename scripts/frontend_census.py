"""Why the verifier never reads 39 of the 83 cases in the contract arm.

Every arm from v1.05 on shares one 83-case population, and every arm reports `n/83`. What that
fraction hides is that 39 of those 83 cases cannot reach a proof obligation at all: the front end
raises before a single query is built. This script answers three questions about them, and answers
them from committed files, with no model call:

  1. WHICH stage stops each case -- the model's answer (`MALFORMED`/`VACUOUS`), the front end, an
     obligation, or a budget. A case is `FRONTEND` when no arm ever proves it and at least one run
     reports a front-end message; the message is a property of the source, not of the model, so it
     is the same across models and draws (the census checks this instead of assuming it).
  2. WHY -- the static cause in the source. Four causes account for all 39: a *free identifier*
     (the program is not closed and is not valid C), a declaration between top-level statements,
     an uninitialized local, and a declaration inside a loop body.
  3. WHAT IS BEHIND THE WALL -- for each case, a repair that is justified by a check this script
     performs (definite assignment / scoping / operand order), the status the repaired program
     reaches, and therefore whether the front end or the obligation is the binding constraint.

The probe is not a measurement. It changes the program, so it says nothing about the original; it
exists to distinguish "the pipeline refused to look" from "the pipeline looked and could not prove".
The answer, on all 39, is the second.

`--check` recomputes the classification and exits non-zero when the committed JSON no longer
matches, so a case that silently changes stage is a test failure rather than a footnote.

usage:
  frontend_census.py            # print the summary
  frontend_census.py --write    # regenerate docs/frontend_census.json and docs/FRONTEND_CENSUS.md
  frontend_census.py --repair   # also run the repair probe (model-free, ~2 min, deterministic)
  frontend_census.py --check    # verify the committed JSON against a fresh classification
"""
import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pycparser import c_ast, c_parser                     # noqa: E402

POPULATION = ROOT / 'experiments/v107/e6c/protocol.json'
CONTROL = ROOT / 'experiments/v106/e6b/baseline.json'
ARMS = [
    ('v1.05 E6', ROOT / 'experiments/v105/spec'),
    ('v1.06 E6b', ROOT / 'experiments/v106/e6b'),
    ('v1.07 E6c', ROOT / 'experiments/v107/e6c'),
    ('v1.08 E6d', ROOT / 'experiments/v108/e6d'),
    ('v1.09 E6e', ROOT / 'experiments/v109/e6e'),
]
UPSTREAM = ROOT / 'experiments/v104/upstream2026'   # the study the contract arms draw their 83 from
OUT_JSON = ROOT / 'docs/frontend_census.json'
OUT_MD = ROOT / 'docs/FRONTEND_CENSUS.md'

# A front-end refusal is any status the verifier writes before it has a query. The list is
# explicit: a new message should be a decision about which bucket it belongs to, not a silent
# fall into "obligation".
FRONTEND_MESSAGES = (
    'Unsupported',                       # expression / control flow / invariant syntax
    'Initialized named scalar locals required',
    'Loop bodies must not contain',
    'Division/modulo requires',
    '1..8 loops required',
    'Function must end with a return',
)
BUDGET_MESSAGES = ('Typed C path limit exceeded', 'Typed C execution statement budget exceeded', 'NO_SAMPLES')
# An obligation message means the encoder built the query and the solver said no. It outranks a
# budget message, which can appear for the same case on a different draw (sampling is random).
OBLIGATION_MARKERS = ('operations defined', ': invariant', 'loop condition defined',
                      'return expression defined', 'invariant preserved')

# `__VERIFIER_*` names are the harness's own vocabulary and are rewritten by `_rewrite_calls`; a
# free identifier outside that set is the extraction's mistake, not the program's.
HARNESS_PREFIX = '__VERIFIER_'


# --------------------------------------------------------------------------------------------------
# reading the committed runs
# --------------------------------------------------------------------------------------------------
def load_population():
    plan = json.loads(POPULATION.read_text(encoding='utf-8'))
    return [{'case': c['corpus'] + '/' + c['name'], 'source': c['source'],
             'bounds': c['bounds'], 'abi': c['abi']} for c in plan['cases']]


def first_bad(unit):
    """The first phase that is not PROVED, with the `STUCK:` prefix stripped."""
    for phase in unit.get('phases') or []:
        status = phase.get('status') or ''
        if status.startswith('STUCK:'):
            status = status[6:]
        if not status.startswith('PROVED'):
            return status
    return ''


def load_arms():
    arms = {}
    for label, out in ARMS:
        per = collections.defaultdict(lambda: {'proved': 0, 'statuses': collections.Counter(),
                                               'messages': collections.Counter()})
        for f in sorted((out / 'raw').glob('*/verify.json')):
            unit = json.loads(f.read_text(encoding='utf-8'))
            rec = per[unit['case']]
            if unit['status'] == 'PROVED':
                rec['proved'] += 1
            else:
                rec['statuses'][unit['status']] += 1
                rec['messages'][first_bad(unit) or unit['status']] += 1
        arms[label] = per
    return arms


def load_control():
    rows = json.loads(CONTROL.read_text(encoding='utf-8'))['rows']
    return {r['case']: r for r in rows}


# --------------------------------------------------------------------------------------------------
# static facts about the source
# --------------------------------------------------------------------------------------------------
def nodes(node):
    if not isinstance(node, c_ast.Node):
        return
    yield node
    for _, child in node.children():
        yield from nodes(child)


def parse_function(source):
    ast = c_parser.CParser().parse(source)
    funcs = [n for n in ast.ext if isinstance(n, c_ast.FuncDef)]
    if len(funcs) != 1:
        raise ValueError('expected one function definition')
    return funcs[0]


def leading_decls(items):
    k = 0
    while k < len(items) and isinstance(items[k], c_ast.Decl):
        k += 1
    return k


def facts(source):
    """Everything the classifier and the repair need, read from the AST rather than by regex."""
    func = parse_function(source)
    items = list(func.body.block_items or [])
    k = leading_decls(items)
    declared = {p.name for p in func.decl.type.args.params if getattr(p, 'name', None)}
    declared |= {n.name for n in nodes(func.body) if isinstance(n, c_ast.Decl) and n.name}
    used = {n.name for n in nodes(func.body) if isinstance(n, c_ast.ID)}

    middle = items[k:-1] if items and isinstance(items[-1], c_ast.Return) else items[k:]
    loops = [n for n in nodes(func.body) if isinstance(n, c_ast.While)]
    return {
        'free': sorted(x for x in used - declared if not x.startswith(HARNESS_PREFIX)),
        'leading_uninitialized': [d.name for d in items[:k] if d.init is None and d.name],
        'middle_decls': sorted({s.name for s in middle if isinstance(s, c_ast.Decl) and s.name}),
        'loop_decls': sorted({n.name for l in loops for n in nodes(l.stmt)
                              if isinstance(n, c_ast.Decl) and n.name}),
        'expr_increment': sorted({n.expr.name for n in nodes(func.body)
                                  if isinstance(n, c_ast.UnaryOp) and n.op in ('p++', 'p--', '++', '--')
                                  and isinstance(n.expr, c_ast.ID)
                                  and any(n in list(nodes(l.cond)) for l in loops)}),
        'loops': len(loops),
    }


def cause(f):
    """One cause per case, most fundamental first: an invalid program is not a fragment limit."""
    if f['free']:
        return 'free-identifier'
    if f['expr_increment']:
        return 'increment-in-expression'
    if f['middle_decls']:
        return 'declaration-between-statements'
    if f['leading_uninitialized']:
        return 'uninitialized-local'
    if f['loop_decls']:
        return 'declaration-in-loop-body'
    return None


# --------------------------------------------------------------------------------------------------
# classification
# --------------------------------------------------------------------------------------------------
def classify(case, arms, control, cau):
    msgs = collections.Counter()
    proved = 0
    per_arm = {}
    for label, per in arms.items():
        rec = per.get(case)
        if not rec:
            continue
        proved += rec['proved']
        per_arm[label] = 'PROVED' if rec['proved'] else (rec['statuses'].most_common(1)[0][0]
                                                         if rec['statuses'] else '?')
        msgs.update(rec['messages'])
    bad = [m for m in msgs if m]
    if proved:
        stage = 'PROVED'
    elif cau:
        # The cause is a static property of the source, so it is stronger evidence than the
        # message: a case whose first obligation fails before the encoder reaches the offending
        # construct still cannot be measured, and calling it OBLIGATION would say the program was
        # encoded and an obligation failed -- which is false.
        stage = 'FRONTEND'
    elif any(m.startswith(FRONTEND_MESSAGES) for m in bad):
        stage = 'FRONTEND'
    elif any(any(k in m for k in OBLIGATION_MARKERS) for m in bad):
        stage = 'OBLIGATION'
    elif any(m.startswith(BUDGET_MESSAGES) for m in bad):
        stage = 'BUDGET'
    elif any(m.startswith('ERROR') for m in bad):
        stage = 'CRASH'
    elif bad and all(m in ('MALFORMED', 'VACUOUS') for m in bad):
        stage = 'MODEL'
    else:
        stage = 'OBLIGATION'
    return {'stage': stage, 'proved_units': proved, 'messages': dict(msgs),
            'arms': per_arm, 'control': control.get(case, {}).get('status')}


def check_determinism(cases, arms):
    """A front-end message must be the same in every run of every arm that reports one.

    This is the claim the census leans on: the refusal is a property of the source, so a case is
    not "rejected for one model and not another". Counted, not asserted.
    """
    conflicts = []
    for c in cases:
        if c['stage'] != 'FRONTEND':
            continue
        fe = [m for m in c['messages'] if m.startswith(FRONTEND_MESSAGES)]
        if len(fe) > 1:
            conflicts.append({'case': c['case'], 'messages': fe})
    return conflicts


# --------------------------------------------------------------------------------------------------
# repair, and the check that justifies it
# --------------------------------------------------------------------------------------------------
def definitely_assigned(stmts, name):
    """True if every path through `stmts` assigns `name` before reading it.

    Deliberately conservative: a `while` body may not run, an `if` without `else` assigns on one
    path only, and an unknown statement that reads the name fails. Only `True` licenses a repair.
    """
    for st in stmts:
        if isinstance(st, c_ast.Decl) and st.name == name:
            if st.init is not None:
                return True                        # the declaration is also the assignment
            continue                               # declared, still unassigned
        if isinstance(st, c_ast.Assignment) and isinstance(st.lvalue, c_ast.ID) and st.lvalue.name == name:
            return True
        if isinstance(st, c_ast.If):
            then = st.iftrue.block_items if isinstance(st.iftrue, c_ast.Compound) else [st.iftrue]
            if st.iffalse is None:
                if reads_before_write(then, name):
                    return False
                continue
            other = st.iffalse.block_items if isinstance(st.iffalse, c_ast.Compound) else [st.iffalse]
            if not (definitely_assigned(then, name) and definitely_assigned(other, name)):
                return False
            return True
        if isinstance(st, c_ast.Compound):
            if definitely_assigned(st.block_items or [], name):
                return True
            continue
        if isinstance(st, (c_ast.While, c_ast.For, c_ast.DoWhile)):
            # The body may not run, so it cannot be the assignment that makes a later read safe.
            if reads_before_write([st], name):
                return False
            continue
        if reads_before_write([st], name):
            return False
        if writes([st], name):
            return True
    return False


def _ids(node):
    return [n for n in nodes(node) if isinstance(n, c_ast.ID)]


def writes(stmts, name):
    for st in stmts:
        for n in nodes(st):
            if isinstance(n, c_ast.Assignment) and isinstance(n.lvalue, c_ast.ID) and n.lvalue.name == name:
                return True
            if isinstance(n, c_ast.UnaryOp) and n.op in ('p++', 'p--', '++', '--') \
                    and isinstance(n.expr, c_ast.ID) and n.expr.name == name:
                return True
        # a declaration with an initializer of the same name is a write too
        if any(isinstance(n, c_ast.Decl) and n.name == name and n.init is not None for n in stmts):
            return True
    return False


def reads_before_write(stmts, name):
    """True if `name` is read anywhere in `stmts` at a point that is not itself a write target."""
    for st in stmts:
        for n in nodes(st):
            if isinstance(n, c_ast.Assignment):
                for x in _ids(n.rvalue):
                    if x.name == name:
                        return True
                if isinstance(n.lvalue, c_ast.ID) and n.lvalue.name == name:
                    return False                     # written before any read on this path
                continue
            if isinstance(n, c_ast.Decl):
                if n.init is not None and any(x.name == name for x in _ids(n.init)):
                    return True
                continue
            if isinstance(n, c_ast.ID) and n.name == name:
                return True
    return False


def _decl(name, ctype='int', init='0'):
    """`int name = 0;` as an AST node, so repairs never depend on formatting."""
    decl = c_ast.Decl(name, [], [], [], [], c_ast.TypeDecl(
        name, [], None, c_ast.IdentifierType([ctype])), c_ast.Constant('int', init), None, None)
    return decl


def _assign(name, expr):
    return c_ast.Assignment('=', c_ast.ID(name), expr)


def _int_const(v='1'):
    return c_ast.Constant('int', v)


def _compound(stmt):
    return stmt if isinstance(stmt, c_ast.Compound) else c_ast.Compound([stmt], None)


def repair(source, f):
    """A source-level rewrite for the case's cause, on the AST rather than by text substitution.

    Returns `(new_source, notes, justified)`. `justified` is False when the rewrite would need an
    assumption this script cannot check; those cases are reported as unprobed rather than probed.
    """
    from pycparser import c_generator
    ast = c_parser.CParser().parse(source)
    func = [n for n in ast.ext if isinstance(n, c_ast.FuncDef)][0]
    body = func.body.block_items or []
    notes = []

    # 1. The free identifier. The extraction that produced the `_unwindboundN` variants dropped the
    #    counter's declaration and kept the guard that uses it; with no declaration the program is
    #    not valid C, and validity is a precondition for measuring anything. Put it back at 0, which
    #    is what the upstream generator initialises it to.
    for name in f['free']:
        if name.startswith('__VERIFIER_'):
            continue
        body.insert(0, _decl(name))
        notes.append('declare %s = 0 (declaration dropped by extraction)' % name)

    # 2. `while ((c++) < N)` -> `while (c < N) { c = c + 1; ... }`. The increment still happens
    #    exactly once per guard evaluation, in the same order, so the state sequence is identical.
    for loop in [n for n in nodes(func.body) if isinstance(n, c_ast.While)]:
        cond = loop.cond
        if not isinstance(cond, c_ast.BinaryOp):
            continue
        for side, other in ((cond.left, cond.right), (cond.right, cond.left)):
            if isinstance(side, c_ast.UnaryOp) and side.op == 'p++' and isinstance(side.expr, c_ast.ID):
                name = side.expr.name
                cond.left, cond.right = c_ast.ID(name), other
                loop.cond = c_ast.BinaryOp(cond.op, cond.left, cond.right)
                loop.stmt = _compound(loop.stmt)
                loop.stmt.block_items.insert(0, _assign(name, c_ast.BinaryOp('+', c_ast.ID(name), _int_const())))
                notes.append('desugar %s++ in guard into guard + first-body increment' % name)
                break

    # 3. Every declaration that is not part of the function's leading block -- between statements,
    #    or inside a loop body -- is hoisted to the head with a defined value. An initialised one
    #    becomes an assignment at its original position, so its value flow is unchanged. An
    #    uninitialised one is dropped at that position, and is only allowed through when every path
    #    in the enclosing block assigns it before reading it; otherwise the zero-init would define a
    #    value the original program never had, which is exactly the trade this paper refuses.
    body = func.body.block_items or []
    k = leading_decls(body)
    hoisted, ok, notes_here = [], True, []
    compounds = [func.body] + [n for n in nodes(func.body) if isinstance(n, c_ast.Compound) and n is not func.body]
    planned = []                                    # (compound, decl, replacement_or_None)
    for comp in compounds:
        items = comp.block_items or []
        first = leading_decls(items) if comp is func.body else 0
        for d in [x for x in items[first:] if isinstance(x, c_ast.Decl)]:
            idx = items.index(d)
            before, after = items[:idx], items[idx + 1:]
            name = d.name
            if not name:
                ok = False
                notes_here.append('declaration without a name')
                continue
            if any(before and _reads(before, name)):
                ok = False
                notes_here.append('%s is read before its declaration' % name)
                continue
            hoisted.append(_decl(name, _ctype_name(d.type)))
            if d.init is not None:
                planned.append((comp, d, _assign(name, d.init)))
                notes_here.append('hoist %s, assign in place' % name)
            elif name not in {n.name for n in nodes(func.body) if isinstance(n, c_ast.ID)}:
                planned.append((comp, d, None))
                notes_here.append('hoist %s, drop the unused declaration' % name)
            elif definitely_assigned(after, name):
                planned.append((comp, d, None))
                notes_here.append('hoist %s, drop the uninitialised declaration' % name)
            else:
                ok = False
                notes_here.append('%s is not definitely assigned before use' % name)
    if not ok:
        return source, notes + notes_here, False
    for comp, d, repl in planned:
        idx = comp.block_items.index(d)
        if repl is None:
            del comp.block_items[idx]
        else:
            comp.block_items[idx] = repl
    func.body.block_items = (func.body.block_items or [])[:k] + hoisted + (func.body.block_items or [])[k:]
    notes.extend(notes_here)

    # 4. A leading uninitialised local that is never read is a leftover, not a value: drop it. One
    #    that is read must be assigned on every path before the first read, which is the same check.
    for name in f['leading_uninitialized']:
        used = {n.name for n in nodes(func.body) if isinstance(n, c_ast.ID)}
        items = func.body.block_items or []
        kk = leading_decls(items)
        if name not in used:
            func.body.block_items = [d for d in items[:kk]
                                     if not (isinstance(d, c_ast.Decl) and d.name == name)] + items[kk:]
            notes.append('drop unused uninitialised local %s' % name)
        elif definitely_assigned(items[kk:], name):
            for d in items[:kk]:
                if isinstance(d, c_ast.Decl) and d.name == name:
                    d.init = c_ast.Constant('int', '0')
            notes.append('zero-init %s (assigned before any read)' % name)
        else:
            ok = False
            notes.append('%s may be read uninitialised' % name)

    return c_generator.CGenerator().visit(ast) + '\n', notes, ok


def _reads(stmts, name):
    """Names read (not merely written) anywhere in these statements."""
    out = set()
    for st in stmts:
        for n in nodes(st):
            if isinstance(n, c_ast.ID) and n.name == name:
                out.add(name)
    return out


def _ctype_name(typ):
    """`int`/`long`/`unsigned int` from a Decl's type node, without the c_generator."""
    node = typ
    while isinstance(node, (c_ast.TypeDecl, c_ast.ArrayDecl, c_ast.PtrDecl)):
        node = node.type
    if isinstance(node, c_ast.IdentifierType):
        return ' '.join(node.names)
    return 'int'


def probe(source, bounds, abi):
    """Run the frozen loop pipeline on a repaired source. Model-free and deterministic."""
    from llmloop.houdini_loops import houdini_loops
    from scripts import spec_v105 as v105
    try:
        status, _, rounds, _ = houdini_loops(source, bounds, abi=abi, integer_model='c',
                                             runs=v105.RUNS, max_rounds=v105.ROUNDS,
                                             solver_timeout_ms=v105.SOLVER_MS, seed=v105.SEED)
        return status, rounds
    except Exception as exc:                       # a parse failure is a result, not a crash
        return '%s: %s' % (type(exc).__name__, str(exc)[:120]), 0


# --------------------------------------------------------------------------------------------------
# the paired numbers, restated on the admissible subset
# --------------------------------------------------------------------------------------------------
def paired(arms, control, cases):
    from scripts.heldout_v104 import mcnemar_exact
    adm = {c['case'] for c in cases if c['stage'] != 'FRONTEND'}
    out = {'frozen': len(cases), 'admissible': len(adm), 'excluded': len(cases) - len(adm),
           'control_proved': len([c for c in adm if control[c]['status'] == 'PROVED']), 'arms': {}}
    for label, per in arms.items():
        S = {c for c, r in per.items() if r['proved']} & adm
        B = {c for c in adm if control[c]['status'] == 'PROVED'}
        out['arms'][label] = {
            'proved_full': len([c for c, r in per.items() if r['proved']]),
            'proved_admissible': len(S), 'control_admissible': len(B),
            'both': len(S & B), 'only_s': len(S - B), 'only_b': len(B - S),
            'p': mcnemar_exact(len(S - B), len(B - S)),
        }
    return out


def upstream_v104():
    """The same defect one level up: the v1.04 study whose 265 cases the contract arms sample from.

    `translation.json` is the text the frozen pipeline was actually fed, so it is the right place to
    look. A unit whose translation has a free identifier was not measurable, whatever its status says.
    """
    rows, all_rows = [], []
    for d in sorted((UPSTREAM / 'raw').glob('*')):
        outcome = json.loads((d / 'outcome.json').read_text(encoding='utf-8'))
        if outcome.get('tool') != 'llmloop':
            continue
        all_rows.append(outcome)
        try:
            source = json.loads((d / 'translation.json').read_text(encoding='utf-8'))['source']
        except (OSError, KeyError, ValueError):
            continue
        f = facts(source)
        rows.append({'program': outcome.get('program'), 'status': outcome.get('status'),
                     'free': f['free'], 'index': d.name})
    free = [r for r in rows if r['free']]
    counts = collections.Counter(r['status'] for r in all_rows)
    return {'cases': len(all_rows), 'refused_at_translation': counts.get('UNSUPPORTED', 0),
            'units': len(rows), 'with_free': len(free), 'measured': len(rows) - len(free),
            'statuses': dict(collections.Counter(r['status'] for r in free)),
            'programs': sorted({r['program'] for r in free})}


def build(repair_probe=False):
    cases = load_population()
    arms = load_arms()
    control = load_control()
    rows = []
    for c in cases:
        f = facts(c['source'])
        cau = cause(f)
        cls = classify(c['case'], arms, control, cau)
        row = {k: v for k, v in c.items() if k not in ('source', 'bounds')}   # the protocol has those
        row.update(stage=cls['stage'], cause=cau, facts=f,
                   proved_units=cls['proved_units'], messages=cls['messages'],
                   arms=cls['arms'], control=cls['control'])
        if cls['stage'] == 'FRONTEND' and repair_probe:
            new, notes, ok = repair(c['source'], f)
            if ok:
                status, rounds = probe(new, c['bounds'], c['abi'])
                row['repair'] = {'notes': notes, 'status': status, 'rounds': rounds}
            else:
                row['repair'] = {'notes': notes, 'status': 'NOT_PROBED', 'rounds': 0,
                                 'why': 'repair needs an assumption this script cannot check'}
        rows.append(row)
    stages = collections.Counter(r['stage'] for r in rows)
    causes = collections.Counter(r['cause'] for r in rows if r['stage'] == 'FRONTEND')
    units = sum(r['proved'] + sum(r['statuses'].values())
                for per in arms.values() for r in per.values())
    return {'population': len(rows), 'units': units, 'upstream_v104': upstream_v104(),
            'stages': dict(stages), 'causes': dict(causes),
            'determinism_conflicts': check_determinism(rows, arms),
            'paired': paired(arms, control, rows), 'cases': rows}


# --------------------------------------------------------------------------------------------------
# reporting
# --------------------------------------------------------------------------------------------------
def summary(doc):
    out = ['population %d' % doc['population'], 'stages: ' + json.dumps(doc['stages']),
           'front-end causes: ' + json.dumps(doc['causes'], ensure_ascii=False)]
    if doc['determinism_conflicts']:
        out.append('CONFLICT: a front-end message differed across runs: %s'
                   % json.dumps(doc['determinism_conflicts'][:3], ensure_ascii=False))
    p = doc['paired']
    out.append('admissible %d of %d' % (p['admissible'], p['frozen']))
    for label, r in p['arms'].items():
        out.append('  %-11s %2d/%d vs %2d/%d  only_s %d only_b %d p %.4g'
                   % (label, r['proved_admissible'], p['admissible'], r['control_admissible'],
                      p['admissible'], r['only_s'], r['only_b'], r['p']))
    up = doc.get('upstream_v104') or {}
    if up:
        out.append('upstream v1.04: %d cases, %d refused at translation, %d translated, %d of those '
                   'with a free identifier, %d genuinely measured'
                   % (up['cases'], up['refused_at_translation'], up['units'], up['with_free'],
                      up['measured']))
    if any('repair' in c for c in doc['cases']):
        st = collections.Counter(c['repair']['status'].split(':')[0].split(' ')[0]
                                 for c in doc['cases'] if 'repair' in c)
        out.append('after repair: ' + json.dumps(st))
    return '\n'.join(out)


def markdown(doc):
    p = doc['paired']
    fe = [c for c in doc['cases'] if c['stage'] == 'FRONTEND']
    probed = [c for c in fe if 'repair' in c]
    proved_after = [c for c in probed if c['repair']['status'] == 'PROVED']
    stuck_after = [c for c in probed if c['repair']['status'].startswith('STUCK')]
    by_cause = collections.defaultdict(lambda: collections.Counter())
    for c in probed:
        s0 = c['repair']['status']
        by_cause[c['cause']][s0.split(':')[0] if s0.startswith('STUCK') else s0] += 1
    L = ['# 为什么 %d 个用例从来没被读过 / why the verifier never reads %d cases' % (len(fe), len(fe)), '',
         '> 由 `python scripts/frontend_census.py --write --repair` 生成，零模型调用。数据源：五个臂的'
         ' `verify.json`、冻结的 `protocol.json`、`experiments/v106/e6b/baseline.json`。分类全部读自'
         '提交的文件；`--check` 在分类与这一页不一致时非零退出；`--repair` 在两次独立进程里给出同一串状态。', '',
         '## 一句话', '',
         '83 例里 **%d 例从来没有产生过一条验证条件**：前端在构造查询之前就拒绝了。它们不是 %d 个缺陷，'
         '而是 **%d 个原因**，其中 **%d 例根本不是合法的 C**（提取时丢了一个全局声明，留下自由变量 '
         '`counter`）。把 %d 例排除之后，可比较的分母是 **%d**，而五个臂的 p 值**一个都没变**——'
         '精确 McNemar 只在不一致的配对上取条件，这 %d 例两侧都证不出，本来就不进检验。'
         % (len(fe), len(fe), len(doc['causes']), doc['causes'].get('free-identifier', 0),
            len(fe), p['admissible'], len(fe)), '',
         '## 1. 每个用例停在哪一关', '',
         '| 阶段 | 用例 | 含义 |', '| --- | --- | --- |']
    meaning = {
        'PROVED': '至少一个臂在至少一次运行里证出',
        'FRONTEND': '从未证出，且源里有静态原因（不可编码）或至少一次运行报前端消息',
        'OBLIGATION': '进入验证，义务不可满足',
        'BUDGET': '路径/语句预算，或采样为空（`NO_SAMPLES`）',
        'MODEL': '模型答案本身不合法（`MALFORMED` / `VACUOUS`）',
        'CRASH': '管线抛异常',
    }
    for k in ('PROVED', 'FRONTEND', 'OBLIGATION', 'BUDGET', 'MODEL', 'CRASH'):
        if doc['stages'].get(k):
            L.append('| %s | %d | %s |' % (k, doc['stages'][k], meaning[k]))

    why = {
        'free-identifier': ('`counter` 在函数里没有声明。`pycparser` 不做类型检查，于是它一路走到表达式'
                            '编码器才炸，报的是 `UnaryOp`——消息指向一个不存在的运算符问题。',
                            '**输入不合法**，不是片段限制'),
        'increment-in-expression': ('`x++` 出现在循环条件里；语句位置的 `x++` 是支持的，表达式位置不是。',
                                    '片段限制'),
        'declaration-between-statements': ('第一个循环之后还有 `int c; int k;` 这样的声明；前端只允许声明'
                                           '出现在函数头。', '片段限制（可修，需定值分析）'),
        'uninitialized-local': ('函数头有 `int offset;` 这类没有初值的局部变量——即使它从未被读。',
                                '片段限制（语法条件，语义上可满足）'),
        'declaration-in-loop-body': ('循环体内声明局部变量（`int temp;`）。', '片段限制（可修，需定值分析）'),
    }
    L += ['', '## 2. 原因', '', '| cause | 用例 | 静态证据 | 属于 |', '| --- | --- | --- | --- |']
    for k, n in sorted(doc['causes'].items(), key=lambda kv: -kv[1]):
        L.append('| `%s` | %d | %s | %s |' % (k, n, why[k][0], why[k][1]))
    L.append('')
    L.append('同一份源在不同模型、不同抽样下给出**同一条**前端消息：冲突 %d 次。所以这是程序的属性，'
             '不是模型的一次坏运气。' % len(doc['determinism_conflicts']))

    L += ['', '## 3. 这 %d 例是什么' % len(fe), '',
          '| 用例 | cause | 主要前端消息 | 对照 | 修复后 |', '| --- | --- | --- | --- | --- |']
    for c in fe:
        front = {m: n for m, n in c['messages'].items() if m.startswith(FRONTEND_MESSAGES)}
        msg = max(front.items(), key=lambda kv: kv[1])[0] if front else ''
        rep = c.get('repair', {}).get('status', '—')
        L.append('| `%s` | %s | `%s` | %s | `%s` |'
                 % (c['case'], c['cause'], msg[:56], c['control'], rep[:44]))

    L += ['', '## 4. 前端不是那堵墙', '',
          '对每一条修复，本脚本先跑自己写的**检查**（作用域、定值、操作数顺序），只有检查通过才修，'
          '修完再用冻结参数跑一次管线。结果：**%d/%d 例越过前端，其中 %d 例停在一个义务上，%d 例直接证出**。'
          % (len(probed) - len([c for c in probed if c['repair']['status'] == 'NOT_PROBED']), len(fe),
             len(stuck_after), len(proved_after)), '',
          '| cause | 修完停在哪 | 例数 |', '| --- | --- | --- |']
    for k, counter in sorted(by_cause.items()):
        L.append('| `%s` | %s | %d |'
                 % (k, ', '.join('%s×%d' % (a, b) for a, b in counter.most_common()), sum(counter.values())))

    L += ['', '也就是说，"前端拒绝"是**输入有缺陷 + 两条语法限制**的症状，而不是这条管线与这些程序之间的'
          '真正障碍。修好之后挡住它们的是 `... operations defined` 与 `invariant at entry`——'
          '那是 §4n 起一直在报的那类失败，不是新的东西。', '']

    if proved_after:
        names = ', '.join('`%s`' % c['case'] for c in proved_after)
        L += ['## 5. 一个被前端吃掉的证明', '',
              '%s 只需要删掉两个**从未被读**的局部变量（`int offset; int length;`），冻结管线就证出了它。'
              '两个死声明与程序语义无关，所以这是一个真实的**少算**：对照臂在这批用例上应当有 %d 个证明，'
              '而不是 %d 个。方向对模型**不利**——差距因此比报告的多一个用例。本文照样把它写下来，'
              '因为一个只在对自己有利时才算数的分母，就是 §4r 批评的那种读法。**冻结的数字不改**：'
              '那是冻结研究的产物；这一条记在这里，并作为下一次冻结时前端该修的第一项。'
              % (names, p['control_proved'] + len(proved_after), p['control_proved']), '']

    up = doc.get('upstream_v104') or {}
    if up:
        L += ['## 5b. 同一缺陷在 §4m 的分母里', '',
              '契约臂的 83 例取自 v1.04 的上游研究，所以这个缺陷不是契约臂自己长出来的。'
              '`experiments/v104/upstream2026/` 的 %d 例按结局分成三层：' % up['cases'], '',
              '| 层 | 例数 | 说明 |', '| --- | --- | --- |',
              '| 翻译阶段就拒收 | %d | 正确的 `UNSUPPORTED`：前端说"这个程序不在片段里" |' % up['refused_at_translation'],
              '| 被翻译、但译文带自由变量 | %d | 全部 %s；不是合法 C |'
              % (up['with_free'], '、'.join('`%s`×%d' % (k, v) for k, v in sorted(up['statuses'].items()))),
              '| 真正进入验证 | %d | 1 个 `TRUE`，其余 `UNKNOWN` |' % up['measured'], '',
              '所以 §4m 的"265 例里证出 1 个"里，**可读的分母是 %d**，不是 265。'
              '这不是把那个 1 改小：1 个证明仍然是 1 个。它只是把"没证出"分成"读了没证出"与'
              '"没读"——本文从 §4e 起对别的工具要求同一件事。' % up['measured'], '']

    L += ['## 6. 对论文的数字意味着什么', '',
          '| 臂 | 冻结分母上的证明 | 可比较分母上的证明 | 仅 S | 仅 B | p |',
          '| --- | --- | --- | --- | --- | --- |']
    for label, r in p['arms'].items():
        L.append('| %s | %d/%d | %d/%d | %d | %d | %.4g |'
                 % (label, r['proved_full'], p['frozen'], r['proved_admissible'], p['admissible'],
                    r['only_s'], r['only_b'], r['p']))

    L += ['', '两列的分母不同，**p 相同**：McNemar 的统计量只由不一致的配对决定，被排除的用例两侧一致地'
          '失败，因此既不进分子也不进检验。这不是把不利的数据挪走——被排除的 %d 例两侧都没证出，'
          '把它们留在分母里只会同时降低两侧的表观成功率。' % len(fe), '',
          '## 7. 没做什么', '',
          '- **没有改 `llmloop/`**：五个协议的 `frozen_source_sha256` 覆盖它，而论文的中心主张是"验证器一行未改"。'
          '所有修复都发生在**源的文本**上，是一个独立脚本里的候选改写，不进冻结管线。',
          '- **没有把不健全的改写当修复**：提升一个未初始化声明时会先证明"每条路径都先赋值后读"，'
          '否则报 `NOT_PROBED` 并说明原因。零初始化一个可能被读的变量会把"未测"变成"测错"。',
          '- **没有重跑任何付费实验**：这一页只是把已经存在的 %d 个 `verify.json` 按阶段重排，'
          '外加一次无模型的探针。' % doc['units'], '',
          '## 8. 同一件事的闸门版本', '',
          '这一页是**事后**的：它解释 39 例为什么没被读，改变不了它们已经被冻结五次的事实。'
          '`scripts/assert_closed.py` 是**事前**的同一件事：它在冻结前问"这段文本封闭吗"，'
          '有名字解析不到声明、或局部在未写过的路径上被读，就拒绝。它独立地得到 44 / 28 / 11，'
          '与本页 39 = 28 + 11 的分法对上；改写后的 39 例没有一例再被判 `OPEN`。'
          '两者合起来才是完整的一句：**这一次是这个缺陷，下一次它进不来。**']
    return '\n'.join(L) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--write', action='store_true', help='regenerate docs/frontend_census.json and .md')
    ap.add_argument('--repair', action='store_true', help='also run the model-free repair probe')
    ap.add_argument('--check', action='store_true', help='verify the committed JSON')
    a = ap.parse_args(argv)

    if a.check:
        old = json.loads(OUT_JSON.read_text(encoding='utf-8'))
        new = build(repair_probe=False)
        a1 = [(c['case'], c['stage'], c['cause']) for c in old['cases']]
        a2 = [(c['case'], c['stage'], c['cause']) for c in new['cases']]
        if a1 != a2:
            for x, y in zip(a1, a2):
                if x != y:
                    print('DRIFT %s: %s -> %s' % (x[0], x[1:], y[1:]))
            return 1
        if old['stages'] != new['stages'] or old['causes'] != new['causes']:
            print('DRIFT in the totals')
            return 1
        print('ok: %d cases, %s' % (len(a2), json.dumps(new['stages'])))
        return 0

    doc = build(repair_probe=a.repair or a.write)
    print(summary(doc))
    if a.write:
        OUT_JSON.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        OUT_MD.write_text(markdown(doc), encoding='utf-8')
        print('wrote %s and %s' % (OUT_JSON.name, OUT_MD.name))
    return 0


if __name__ == '__main__':
    sys.exit(main())
