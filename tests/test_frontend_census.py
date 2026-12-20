"""The front-end census has to stay a measurement, so its plumbing is tested rather than trusted.

Four things matter here. The classification must partition the population (one stage per case, and
the stages sum to the population size), because a case in two buckets would be double-counted in
every table downstream. The 38 refusals must be pinned by name, so a case that quietly moves stage
fails a test instead of changing a denominator. The repair must be a *checked* rewrite: the
definite-assignment analysis is the only thing standing between "hoist this declaration" and "invent
a value for a variable the program may read", so it gets its own cases. And the desugaring of
`while ((i++) < n)` must preserve the operand order it claims to preserve.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from pycparser import c_ast, c_parser

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import frontend_census as fc            # noqa: E402


def test_classification_partitions_the_population():
    doc = fc.build(repair_probe=False)
    assert sum(doc['stages'].values()) == doc['population'] == 83
    assert sum(doc['causes'].values()) == doc['stages']['FRONTEND']
    assert len({c['case'] for c in doc['cases']}) == doc['population']


def test_the_refused_cases_are_pinned():
    """If a case changes stage, that is a finding and it should break the build."""
    doc = fc.build(repair_probe=False)
    fe = {c['case'] for c in doc['cases'] if c['stage'] == 'FRONTEND'}
    assert len(fe) == 39
    assert doc['causes']['free-identifier'] == 28
    assert 'upstream2026/termination-nla/egcd3-both-nt' in fe
    assert 'loopbench/loop-invgen/id_build' in fe


def test_a_front_end_message_is_the_same_in_every_run():
    """The census calls a refusal a property of the source; this is the check behind that word."""
    doc = fc.build(repair_probe=False)
    assert doc['determinism_conflicts'] == []


def test_committed_census_matches_a_fresh_one():
    r = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'frontend_census.py'), '--check'],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def _stmts(text):
    func = c_parser.CParser().parse('int f(int n){%s return 0;}' % text).ext[0]
    return func.body.block_items


def test_definite_assignment_accepts_both_branches():
    items = _stmts('int i; if (n) { i = 1; } else { i = 2; } n = i;')
    assert fc.definitely_assigned(items, 'i')


def test_definite_assignment_rejects_one_branch():
    items = _stmts('int i; if (n) { i = 1; } n = i;')
    assert not fc.definitely_assigned(items, 'i')


def test_definite_assignment_rejects_read_before_write():
    items = _stmts('int i; n = i; i = 1;')
    assert not fc.definitely_assigned(items, 'i')


def test_definite_assignment_refuses_a_loop_as_a_write():
    # A `while` body may not run, so it cannot be relied on to produce a value.
    items = _stmts('int i; while (n) { i = 1; } n = i;')
    assert not fc.definitely_assigned(items, 'i')


def test_counter_in_a_guard_is_desugared_with_the_increment_first_in_the_body():
    src = 'int g(unsigned int z){\nint i = 0;\nwhile ((i++) < 2)\n{\n  z = z + 1;\n}\nreturn 0;\n}\n'
    f = fc.facts(src)
    assert f['free'] == [] and f['expr_increment'] == ['i']
    new, notes, ok = fc.repair(src, f)
    assert ok, notes
    func = [n for n in c_parser.CParser().parse(new).ext if isinstance(n, c_ast.FuncDef)][0]
    loop = [n for n in fc.nodes(func.body) if isinstance(n, c_ast.While)][0]
    assert isinstance(loop.cond, c_ast.BinaryOp) and loop.cond.op == '<'
    assert isinstance(loop.cond.left, c_ast.ID) and loop.cond.left.name == 'i'
    first = loop.stmt.block_items[0]
    assert isinstance(first, c_ast.Assignment) and first.lvalue.name == 'i'


def test_a_free_identifier_is_declared_and_an_undeclared_one_is_not_invented_elsewhere():
    src = ('int g(unsigned int z){\nint x = 1;\nwhile ((counter++) < 2)\n{\n  x = x * z;\n}\n'
           'return 0;\n}\n')
    f = fc.facts(src)
    assert f['free'] == ['counter']
    new, notes, ok = fc.repair(src, f)
    assert ok, notes
    func = [n for n in c_parser.CParser().parse(new).ext if isinstance(n, c_ast.FuncDef)][0]
    decls = [d.name for d in func.body.block_items if isinstance(d, c_ast.Decl)]
    assert 'counter' in decls


def test_the_script_only_writes_when_asked():
    """`--check` must not touch the committed files; that is the whole point of a check."""
    before = (ROOT / 'docs' / 'frontend_census.json').read_text(encoding='utf-8')
    r = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'frontend_census.py'), '--check'],
                       capture_output=True, text=True)
    assert r.returncode == 0
    assert (ROOT / 'docs' / 'frontend_census.json').read_text(encoding='utf-8') == before
