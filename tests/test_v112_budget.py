"""v1.12 re-measures the v1.11 Clang/CHC arm at a real solver budget and with `spacer.global`.

The claim this pins is narrow: the encoding did not change, so on the same 441 cases the only
question is what the timeout and one Spacer option are worth. These tests recompute the headline
numbers straight from the committed CSV tables (not through `audit_v112_budget.py`), so a table
that drifts from its own numbers fails here rather than being quietly rendered into the report.
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
V112 = ROOT / 'experiments' / 'v112'
V111 = ROOT / 'experiments' / 'v111'
from scripts import heldout_v104 as h  # noqa: E402

LIMIT = 600.0

# what the 400 + 41 re-measurement gives; the report renders the same numbers from the csv files
SCALE = dict(chc_v111=210, chc_600=211, chc_t60=211, global60=222, plus=222,
             portfolio=239, only_ours=17, only_ultimate=2, ultimate=224)
HOLD = dict(chc_v111=9, chc_600=9, chc_t60=9, global60=10, plus=10,
            portfolio=13, only_ours=2, only_ultimate=1, ultimate=12)

G_GAINED = [
    'termination-crafted-lit/AliasDarteFeautrierGonnord-SAS2010-random2d',
    'termination-crafted-lit/ChawdharyCookGulwaniSagivYang-ESOP2008-random2d',
    'termination-crafted-lit/HeizmannHoenickeLeikePodelski-ATVA2013-Fig1',
    'termination-crafted/Benghazi',
    'termination-crafted/Mysore-2',
    'termination-crafted/NestedRecursion_1b',
    'termination-crafted/Singapore-2',
    'termination-restricted-15/NO_13',
    'termination-restricted-15/ex3a',
    'termination-restricted-15/java_Break',
    'termination-restricted-15/java_Continue1',
]


def _csv(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def _by_name(rows):
    return {r['name']: r for r in rows}


def _suite(name):
    base = _by_name(_csv(V111 / name / 'cases.csv'))
    d = _by_name(_csv(V112 / name / 'cases.csv'))
    t5 = _by_name(_csv(V112 / name / 'cases_t5.csv'))
    t60 = _by_name(_csv(V112 / name / 'cases_t60.csv'))
    g = _by_name(_csv(V112 / 'global' / name / 'cases.csv'))
    assert set(base) == set(d) == set(t5) == set(t60) == set(g)
    return base, d, t5, t60, g


def _combined(base, proved, wall):
    out = {}
    for n, r in base.items():
        if r['original'] == 'TRUE' and float(r['original_s']) <= LIMIT:
            out[n] = 'original'
        elif proved[n] and float(r['original_s']) + wall[n] <= LIMIT:
            out[n] = 'chc'
        else:
            out[n] = 'unknown'
    return out


def _paired(base, ours, ultimate):
    names = list(base)
    o = [int(ours[n]) for n in names]
    u = [int(ultimate[n]) for n in names]
    a = sum(x > y for x, y in zip(o, u))
    b = sum(y > x for x, y in zip(o, u))
    return a, b, h.mcnemar_exact(a, b)


def _portfolio(name, g60):
    base, d, t5, t60, g = _suite(name)
    ultimate = {n: r['ultimate'] == 'TRUE' for n, r in base.items()}
    t60_true = {n: r['chc'] == 'TRUE' for n, r in t60.items()}
    t60_wall = {n: float(t60[n]['chc_s']) for n in base}
    g60_wall = {n: float(g[n]['chc_s']) for n in base}
    plus = {n: t60_true[n] or g60[n] for n in base}
    plus_wall = {n: (t60_wall[n] if t60_true[n] else t60_wall[n] + g60_wall[n]) for n in base}
    proof = _combined(base, plus, plus_wall)
    ours = {n: proof[n] != 'unknown' for n in base}
    return base, ours, ultimate


def test_the_tables_carry_only_what_their_reason_says():
    for name in ('scale400', 'holdout41'):
        for sub in (V112 / name, V112 / 'global' / name):
            rows = _csv(sub / 'cases.csv')
            assert rows
            for r in rows:
                if r['chc'] == 'TRUE':
                    assert r['reason'] == 'unsat' and not r['stop'] and r['query_sha256'], r['name']
                assert r['chc'] in ('TRUE', 'UNKNOWN'), r['name']
                if r['label'] == 'False':
                    assert r['chc'] != 'TRUE', r['name']
        summary = json.loads((V112 / name / 'summary.json').read_text(encoding='utf-8'))
        assert summary['timeout_ms'] == 600000
        summary = json.loads((V112 / 'global' / name / 'summary.json').read_text(encoding='utf-8'))
        assert summary['timeout_ms'] == 60000
        assert summary['checker'] == 'scripts/overflow_chc_global.py'


def test_the_five_second_rerun_reproduces_v111():
    for name, diffs in (('scale400', 1), ('holdout41', 0)):
        base, d, t5, t60, g = _suite(name)
        changed = [n for n in base
                   if any(t5[n][k] != base[n][k] for k in ('chc', 'reason', 'checks'))]
        assert len(changed) == diffs, changed
        if changed:
            assert changed == [
                'termination-crafted-lit/AliasDarteFeautrierGonnord-SAS2010-loops']
        assert sum(r['chc'] == 'TRUE' for r in t5.values()) == sum(
            r['chc'] == 'TRUE' for r in base.values()) + diffs


def test_sixty_seconds_are_the_same_proof_set_as_six_hundred():
    for name in ('scale400', 'holdout41'):
        base, d, t5, t60, g = _suite(name)
        assert {n for n, r in d.items() if r['chc'] == 'TRUE'} == {
            n for n, r in t60.items() if r['chc'] == 'TRUE'}
        # the budget curve is flat from 15 s on: the one extra proof over v1.11 is a 5 s boundary
        wall = sorted(float(r['chc_s']) for r in d.values() if r['chc'] == 'TRUE')
        assert not [w for w in wall if 15 < w <= 300], (name, wall[-3:])


def test_headline_counts():
    for name, want in (('scale400', SCALE), ('holdout41', HOLD)):
        base, d, t5, t60, g = _suite(name)
        count = lambda table: sum(r['chc'] == 'TRUE' for r in table.values())
        assert count(base) == want['chc_v111']
        assert count(d) == want['chc_600']
        assert count(t60) == want['chc_t60']
        assert count(g) == want['global60']
        plus = {n for n in base if d[n]['chc'] == 'TRUE' or g[n]['chc'] == 'TRUE'}
        assert len(plus) == want['plus']


def test_spacer_global_gains_without_losing():
    base, d, t5, t60, g = _suite('scale400')
    gained = sorted(n for n in base if g[n]['chc'] == 'TRUE' and t60[n]['chc'] != 'TRUE')
    lost = sorted(n for n in base if t60[n]['chc'] == 'TRUE' and g[n]['chc'] != 'TRUE')
    assert gained == G_GAINED
    assert lost == []

    base, d, t5, t60, g = _suite('holdout41')
    assert sorted(n for n in base if g[n]['chc'] == 'TRUE' and t60[n]['chc'] != 'TRUE') == [
        'termination-crafted-lit/BrockschmidtCookFuhs-CAV2013-Introduction']
    assert not [n for n in base if t60[n]['chc'] == 'TRUE' and g[n]['chc'] != 'TRUE']


def test_non_query_rows_are_labelled_for_what_they_are():
    base, d, t5, t60, g = _suite('scale400')
    for table in (d, t60, g):
        denied = [n for n, r in table.items() if r['reason'] == 'frontend rejection']
        assert denied == ['termination-crafted/Nyala-2lex-1']
    base, d, t5, t60, g = _suite('holdout41')
    exc = [n for n, r in g.items() if r['reason'] == 'exception']
    assert exc == ['termination-crafted-lit/BrockschmidtCookFuhs-CAV2013-Fig9a']
    assert g[exc[0]]['chc'] == 'UNKNOWN'
    assert not [n for n, r in d.items() if r['reason'] == 'exception']


def test_combined_column_against_ultimate():
    for name, want in (('scale400', SCALE), ('holdout41', HOLD)):
        base, d, t5, t60, g = _suite(name)
        g60 = {n: r['chc'] == 'TRUE' for n, r in g.items()}
        base, ours, ultimate = _portfolio(name, g60)
        assert sum(ours.values()) == want['portfolio']
        assert sum(ultimate.values()) == want['ultimate']
        a, b, p = _paired(base, ours, ultimate)
        assert (a, b) == (want['only_ours'], want['only_ultimate'])
        if name == 'scale400':
            assert abs(p - 0.000728607177734375) < 1e-12
            assert b == 2
        else:
            assert p == 1.0


def test_the_report_matches_its_data_and_the_sources_are_the_ones_recorded():
    r = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'audit_v112_budget.py'), '--check'],
                       capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stdout + r.stderr
    for sub in ('scale400', 'holdout41', 'global/scale400', 'global/holdout41'):
        summ = json.loads((V112 / sub / 'summary.json').read_text(encoding='utf-8'))
        for rel, digest in summ['sources'].items():
            rel = rel.replace('\\', '/')
            assert h.sha(ROOT / rel) == digest, (sub, rel)
