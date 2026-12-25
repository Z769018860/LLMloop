"""Re-measure the Clang CHC arm under a real solver budget.

`overflow_portfolio.horn` gave every chc query a five-second Z3 timeout while the old arms had
600 s. This runner keeps the same inputs, flags and encoding, and only changes the timeout:
`--timeout-ms` is passed to the checker (`llmloop/overflow_chc.py` by default, or the
`spacer.global` variant `scripts/overflow_chc_global.py` via `--checker`) and the host wall cap is
`--timeout-ms/1000 + --slack-s`. The plan's memory cap is charged to each process group, and a
group killed by either cap is recorded as UNKNOWN with the cap as its reason, not dropped.
`cases.csv`'s `reason` is the checker's answer (`sat`/`unsat`/`timeout`), `frontend rejection` for
a long clang diagnostic, and `exception` for a caught solver error (`exception: access violation`
-- a Z3 crash under `spacer.global` on Windows, UNKNOWN and not a front-end refusal).
`--from-outcomes` skips the runs and rebuilds `cases.csv`/`summary.json` from the existing
`chc/NNNN/outcome.json`, checking each one's `timeout_ms`.

Usage:
  python scripts/overflow_chc_budget.py --suite scale400 --external EXT --output OUT \
      --timeout-ms 600000 --workers 10
  python scripts/overflow_chc_budget.py --suite scale400 --external EXT --output OUT \
      --checker scripts/overflow_chc_global.py --timeout-ms 60000 --workers 12
"""
import argparse
import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.overflow_portfolio import prepare, read  # noqa: E402
from scripts import heldout_v104 as h  # noqa: E402
from scripts.resource_capture import capture  # noqa: E402


def one(external, out, plan, i, task, timeout_ms, host_seconds, checker):
    c = task['case']
    d = out / 'chc' / ('%04d' % i)
    d.mkdir(parents=True, exist_ok=False)
    argv = [sys.executable, str(checker),
            str(external / plan['svbench_dir'] / c['path']),
            '--dump', 'query.smt2', '--timeout-ms', str(timeout_ms)]
    stats = capture(argv, d, cwd=d, wall_seconds=host_seconds, memory_bytes=plan['memory_bytes'])
    try:
        result = read(d / 'stdout.txt')
        if not isinstance(result, dict) or 'status' not in result:
            raise ValueError('no result json')
    except Exception as exc:  # killed before printing: a cap, or a crash
        result = {'status': 'UNKNOWN', 'property': 'no-overflow', 'abi': 'LP64',
                  'timeout_ms': timeout_ms, 'reason': 'worker: ' + (stats['stop_reason'] or repr(exc))}
    if stats['stop_reason'] and result.get('status') != 'TRUE':
        result['reason'] = stats['stop_reason'].lower()
    if stats['exit_code'] and result.get('status') != 'TRUE' and 'worker' not in result['reason']:
        result['reason'] = 'worker exit %s' % stats['exit_code']
    h.save(d / 'outcome.json', dict(result, **stats, program=c['name'],
                                    source_sha256=c['source_sha256']))
    return i


def reason_label(o):
    """Collapse a long reason to its kind. A clang diagnostic is a front-end rejection; a caught
    `exception: ...` (e.g. Z3 access violation on Windows) is not -- it is a solver-side error the
    checker reported as UNKNOWN, and must not be filed under the front end."""
    r = o.get('reason') or ''
    if r.startswith('exception:'):
        return 'exception'
    if len(r) < 40:
        return r
    return 'frontend rejection'


def tables(out, args, tasks, checker):
    rows = []
    for i, task in tasks:
        c = task['case']
        o = read(out / 'chc' / ('%04d' % i) / 'outcome.json')
        q = out / 'chc' / ('%04d' % i) / 'query.smt2'
        rows.append(dict(index='%04d' % i, name=c['name'], label=c['expected'],
                         chc=o['status'], reason=reason_label(o),
                         checks=o.get('checks'), chc_s=round(o['wall_seconds'], 4),
                         rss=o['sampled_peak_group_rss_bytes'],
                         stop=o.get('stop_reason') or '',
                         query_sha256=h.sha(q) if q.exists() else ''))
    with (out / 'cases.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        'suite': args.suite, 'n': len(rows), 'timeout_ms': args.timeout_ms,
        'slack_s': args.slack_s, 'host_seconds': args.timeout_ms / 1000.0 + args.slack_s,
        'workers': args.workers,
        'chc': sum(r['chc'] == 'TRUE' for r in rows),
        'reasons': dict(__import__('collections').Counter(r['reason'] for r in rows)),
        'checker': str(checker.relative_to(ROOT)).replace('\\', '/')
        if checker.is_relative_to(ROOT) else str(checker),
        'sources': {str(p.relative_to(ROOT)): h.sha(p) for p in
                    (ROOT / 'llmloop/overflow_chc.py', checker,
                     ROOT / 'scripts/overflow_portfolio.py',
                     ROOT / 'scripts/overflow_chc_budget.py', ROOT / 'scripts/resource_capture.py',
                     ROOT / 'scripts/heldout_v104.py') if p.exists() and p.is_relative_to(ROOT)},
    }
    h.save(out / 'summary.json', summary)
    print(json.dumps({k: summary[k] for k in ('suite', 'n', 'timeout_ms', 'chc', 'reasons')},
                     indent=1), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--suite', choices=['scale400', 'holdout41'], required=True)
    ap.add_argument('--external', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--timeout-ms', type=int, required=True)
    ap.add_argument('--slack-s', type=float, default=20.0,
                    help='host wall cap beyond the solver timeout, for clang and process startup')
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--checker', type=Path, default=ROOT / 'llmloop/overflow_chc.py',
                    help='checker script; default is the v1.11 one, '
                         'scripts/overflow_chc_global.py enables spacer.global')
    ap.add_argument('--from-outcomes', action='store_true',
                    help='do not run: rebuild cases.csv/summary.json from the existing outcome.json')
    args = ap.parse_args()
    external, out = args.external.resolve(), args.output.resolve()
    plan, tasks = prepare(args.suite, external, out)
    host_seconds = args.timeout_ms / 1000.0 + args.slack_s
    checker = args.checker.resolve()
    if not checker.is_file():
        ap.error('checker not found: %s' % checker)

    if not args.from_outcomes:
        def trial(pair):
            i, task = pair
            return one(external, out, plan, i, task, args.timeout_ms, host_seconds, checker)

        with ThreadPoolExecutor(args.workers) as pool:
            list(pool.map(trial, tasks))
    else:
        for i, task in tasks:
            o = read(out / 'chc' / ('%04d' % i) / 'outcome.json')
            if o.get('timeout_ms') != args.timeout_ms:
                raise ValueError('outcome %04d was produced at %s ms, not %s'
                                 % (i, o.get('timeout_ms'), args.timeout_ms))
    tables(out, args, tasks, checker)


if __name__ == '__main__':
    main()
