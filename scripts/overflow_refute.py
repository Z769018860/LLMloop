"""Bounded counterexample search only. An unwinding failure is never a refutation."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.overflow_portfolio import prepare, read
from scripts.resource_capture import capture


def classify(blocks, code):
    props = [p for b in blocks for p in b.get('result', []) if p.get('status') == 'FAILURE']
    errors = [p['property'] for p in props if '.overflow.' in p.get('property', '')]
    if code == 10 and errors:
        return 'COUNTEREXAMPLE'
    if code == 10 and props and all(
            '.unwind.' in p.get('property', '') or p.get('property', '').endswith('.recursion')
            for p in props):
        return 'TRUNCATED'
    if code == 0 and not props and any(b.get('cProverStatus') == 'success' for b in blocks):
        return 'COMPLETE'
    return 'UNKNOWN'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--external', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--suite', choices=['scale400', 'holdout41'], required=True)
    parser.add_argument('--unwind', type=int, choices=[3, 64], default=3)
    args = parser.parse_args()
    external, out = args.external.resolve(), args.output.resolve()
    plan, tasks = prepare(args.suite, external, out)

    if args.unwind == 64:
        # Audit every historical CBMC refutation opposed by a proof or a positive label.
        historical = read(Path(__file__).resolve().parents[1] / 'experiments/v104' /
                          args.suite / 'results.json')['rows']
        positive = {r['program'] for r in historical if r['expected'] is True or r['status'] == 'TRUE'}
        audit = {r['program'] for r in historical if r['tool'] == 'cbmc'
                 and r['program'] in positive and r['status'] == 'FALSE'}
        tasks = [(i, t) for i, t in tasks if t['case']['name'] in audit]

    def trial(it):
        i, task = it
        d = out / ('bounded' if args.unwind == 3 else 'audit64') / ('%04d' % i)
        d.mkdir(exist_ok=False, parents=True)
        path = external / plan['svbench_dir'] / task['case']['path']
        cmd = [str(external/'native/usr/bin/cbmc'), str(path), '--64', '--no-standard-checks',
               '--signed-overflow-check', '--unwind', str(args.unwind), '--unwinding-assertions', '--json-ui']
        stats = capture(cmd, d, cwd=d, wall_seconds=10 if args.unwind == 3 else 600)
        verdict = stats['stop_reason']
        if not verdict:
            try:
                verdict = classify(read(d/'stdout.txt'), stats['exit_code'])
            except (ValueError, KeyError):
                verdict = 'UNKNOWN'
        (d/'result.json').write_text(json.dumps({'program': task['case']['name'], 'status': verdict}))

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(trial, tasks))


if __name__ == '__main__':
    main()
