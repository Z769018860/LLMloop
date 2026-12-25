"""The v1.11 branch is the first work in this repository that was not written by the author.

That changes what a test is for. `audit_overflow_evidence.py` (shipped with the branch) already
proves the evidence is intact; what it cannot do is say whether the numbers a reader sees are the
numbers the data supports. So these tests pin two things: every number in the branch's README
recomputes from the branch's own csv files, and the three facts the README does not state -- the
five-second solver cap, the 8 short-budget losses, the 22 new-path losses -- stay what they are.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import audit_v111_claims as av      # noqa: E402


def _doc():
    if not hasattr(_doc, 'cache'):
        _doc.cache = av.audit()
    return _doc.cache


def test_every_number_in_the_branch_readme_recomputes():
    doc = _doc()
    assert len(doc['readme_claims']) == 14
    assert [r['claim'] for r in doc['readme_claims'] if not r['ok']] == []


def test_the_headline_numbers_are_pinned():
    a, b = _doc()['suites']['scale400'], _doc()['suites']['holdout41']
    assert (a['frozen'], a['chc'], a['portfolio'], a['ultimate']) == (143, 210, 232, 224)
    assert (b['frozen'], b['chc'], b['portfolio'], b['ultimate']) == (11, 9, 13, 12)
    assert abs(a['p'] - 0.16863754391670227) < 1e-12
    assert b['p'] == 1.0


def test_the_gap_decomposition():
    a = _doc()['suites']['scale400']
    assert a['ultimate_only'] == 96 == a['ultimate_only_frozen']['UNSUPPORTED'] + a['ultimate_only_frozen']['UNKNOWN']
    assert (a['ultimate_only_frozen']['UNSUPPORTED'], a['ultimate_only_frozen']['UNKNOWN']) == (72, 24)
    assert a['gains'] == 89 == a['gains_from']['UNSUPPORTED'] + a['gains_from']['UNKNOWN'] == 71 + 18
    assert a['ultimate_only_chc'] == 87 and a['only_ultimate'] == 9


def test_no_negative_label_is_ever_proved():
    for c in _doc()['suites'].values():
        assert c['negative_label_true'] == 0
        assert c['negative_labels'] > 0


def test_the_new_column_was_measured_at_five_seconds():
    """Not stated anywhere in the branch, and it changes what the column may be compared to."""
    for suite, c in _doc()['suites'].items():
        assert list(c['timeout_caps']) == ['5000'], suite
        assert c['timeout_caps']['5000'] == c['n']


def test_the_eight_short_budget_losses_are_order_and_budget():
    oe = _doc()['suites']['scale400']['order_effect']
    assert len(oe['lost']) == 8
    assert len(oe['recovered_if_old_first']) == 6
    assert oe['lost_if_old_first'] == ['termination-crafted-lit/AliasDarteFeautrierGonnord-SAS2010-nestedLoop-1',
                                       'termination-restricted-15/PastaC7']
    # the losses the swap cannot recover are exactly the two the old pipeline needed > 15 s for
    assert sorted(set(oe['lost']) - set(oe['recovered_if_old_first'])) == [
        'termination-crafted/2Nested-1', 'termination-crafted/Copenhagen_disj-2']
    assert max(x['original_s'] for x in oe['lost_times']) < 23
    assert max(x['chc_s'] for x in oe['lost_times']) < 6


def test_the_new_path_alone_loses_22_old_proofs_to_a_five_second_timeout():
    c = _doc()['suites']['scale400']
    assert c['lost_chc_alone'] == 22
    assert c['lost_chc_alone_reason'] == {'timeout': 21, 'sat': 1}


def test_the_committed_sidecar_matches_a_fresh_recomputation():
    r = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'audit_v111_claims.py'), '--check'],
                       capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stdout + r.stderr
