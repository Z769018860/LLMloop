"""The closure gate is only useful if it is precise, so its precision is what gets tested.

A gate has two ways to fail and both are fatal. Too loose and the 28 invalid programs walk into the
next freeze exactly as they walked into the last five. Too tight and it flags the front end's own
subset limits -- `unsigned int i; i = 0;` is closed C that this front end refuses -- and it gets
switched off within a week. So the tests come in pairs: the analysis is checked on small programs
where the right answer is obvious, and the whole population is checked against the census, which
reached its classification by a different route (front-end messages) and must agree on the set.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import assert_closed as ac                 # noqa: E402
from scripts import frontend_census as fc              # noqa: E402

SPEC = ROOT / 'experiments' / 'v105' / 'spec' / 'protocol.json'


def _doc():
    if not hasattr(_doc, 'cache'):
        _doc.cache = ac.audit()
    return _doc.cache


def _verdict(body, return_='0'):
    return ac.classify('int f(int n){%s return %s;}' % (body, return_))


# --------------------------------------------------------------------------------------------------
# the gate on the tree
# --------------------------------------------------------------------------------------------------
def test_the_gate_rejects_the_frozen_contract_arm():
    """This is the point of the script: had it existed in v1.05, the protocol could not have frozen."""
    r = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'assert_closed.py'),
                        '--protocol', 'experiments/v105/spec/protocol.json'],
                       capture_output=True, text=True)
    assert r.returncode == 1, r.stdout + r.stderr
    assert '28 open' in r.stdout


def test_the_audit_passes_the_tree_that_is_already_frozen():
    """A failing `--audit` would make every build red for five studies that are finished. The gate
    refuses the next freeze; it does not rewrite the last one."""
    r = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'assert_closed.py'), '--audit'],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_every_verdict_partitions_its_protocol():
    for o in _doc()['protocols']:
        assert sum(o['counts'].values()) == o['cases'] == 83
        assert len({r['case'] for r in o['rows']}) == 83


def test_the_five_protocols_share_one_population():
    doc = _doc()
    assert doc['distinct'] == 83
    assert len(doc['protocols']) == 5
    assert {o['counts']['OPEN'] for o in doc['protocols']} == {28}


def test_closed_is_the_comparable_denominator_of_the_paper():
    """44 is also `83 - 39` in section 4s. Two paths -- messages there, AST here -- one number."""
    assert _doc()['verdicts'] == {'CLOSED': 44, 'OPEN': 28, 'FRAGMENT': 11}


# --------------------------------------------------------------------------------------------------
# agreement with the census, which classified by a different route
# --------------------------------------------------------------------------------------------------
def test_open_is_exactly_the_free_identifier_cases():
    plan = json.loads(SPEC.read_text(encoding='utf-8'))
    census = {c['corpus'] + '/' + c['name'] for c in plan['cases']
              if fc.cause(fc.facts(c['source'])) == 'free-identifier'}
    assert len(census) == 28
    assert set(_doc()['open_by_name']) == census


def test_fragment_is_exactly_the_other_front_end_refusals():
    plan = json.loads(SPEC.read_text(encoding='utf-8'))
    census = {c['corpus'] + '/' + c['name'] for c in plan['cases']
              if fc.cause(fc.facts(c['source'])) not in (None, 'free-identifier')}
    ours = {r['case'] for o in _doc()['protocols'] for r in o['rows']
            if r['verdict'] == 'FRAGMENT'}
    assert len(census) == 11
    assert ours == census


def test_every_case_the_census_repaired_is_no_longer_open():
    """The repair probe and the gate are separate judgements. If a repaired program were still open,
    either the repair invents a value or the gate is looking at the wrong thing."""
    plan = json.loads(SPEC.read_text(encoding='utf-8'))
    checked = 0
    for c in plan['cases']:
        f = fc.facts(c['source'])
        if not fc.cause(f):
            continue
        source, _, done = fc.repair(c['source'], f)
        assert done, c['name']
        assert ac.classify(source)['verdict'] != 'OPEN', c['name']
        checked += 1
    assert checked == 39


def test_the_committed_sidecar_matches_a_fresh_audit():
    r = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'assert_closed.py'), '--check'],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


# --------------------------------------------------------------------------------------------------
# the analysis, on programs where the answer is not in dispute
# --------------------------------------------------------------------------------------------------
def test_a_read_with_no_write_before_it_is_open():
    assert _verdict('int i;', 'i + n')['verdict'] == 'OPEN'


def test_both_branches_count_as_an_assignment():
    v = _verdict('int i; if(n){i=1;}else{i=2;}', 'i')
    assert v['verdict'] == 'FRAGMENT'          # closed, but the local has no initializer
    assert v['verdict'] != 'OPEN'


def test_one_branch_is_not_enough():
    assert _verdict('int i; if(n){i=1;}', 'i')['verdict'] == 'OPEN'


def test_a_for_init_counts_as_an_assignment():
    v = _verdict('int i; for(i=0;i<n;i++){ }', 'i')
    assert v['verdict'] != 'OPEN'


def test_a_loop_body_is_analysed_from_the_state_at_the_loop_entry():
    """`s` is read on the first iteration, before the body writes it. On the second it would be
    written; the gate exists for the first."""
    assert _verdict('int s; while(n>0){ n = n - s; s = 1; }', '0')['verdict'] == 'OPEN'
    assert _verdict('int s; while(n>0){ s = 0; n = n - s; }', '0')['verdict'] != 'OPEN'


def test_a_condition_that_writes_is_an_assignment():
    assert _verdict('int i; while((i = n) > 0){ }', 'i')['verdict'] != 'OPEN'


def test_a_compound_assignment_reads_its_target():
    assert _verdict('int x; x += 1;', 'x')['verdict'] == 'OPEN'
    assert _verdict('int x; x = 1; x += 1;', 'x')['verdict'] != 'OPEN'


def test_the_harness_vocabulary_is_not_a_free_identifier():
    v = ac.classify('int f(int n){int x=0; __VERIFIER_assert(x==0); return x;}')
    assert v['verdict'] == 'CLOSED'


def test_a_file_scope_declaration_is_declared():
    """The gate judges the text it is given, and this text does declare `counter`. It is still
    outside the subset -- `while ((counter++) < n)` is the operator the encoder refuses -- so the
    verdict is FRAGMENT, not OPEN."""
    v = ac.classify('int counter; int f(int n){ while((counter++) < n){ } return 0;}')
    assert v['verdict'] == 'FRAGMENT'
    assert any(x.startswith('globals: ') for x in v['reasons'])


def test_text_that_is_not_one_function_is_unreadable_rather_than_open():
    v = ac.classify('int g(int n){return n;} int f(int n){return n;}')
    assert v['verdict'] == 'UNREADABLE'
    assert v['verdict'] != 'OPEN'
