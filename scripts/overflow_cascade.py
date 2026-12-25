"""Run the Clang CHC checker first, then the original deterministic portfolio on UNKNOWN.
Both stages share the same process group, wall time and memory limit.
"""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.overflow_portfolio import prepare, read
from scripts import heldout_v104 as h
from scripts.resource_capture import capture


def worker(external, out, index):
    from llmloop.overflow_chc import check
    c = read(out/'schedule.json')[index]['case']
    d = out/'raw'/f'{index:04d}'
    src = external / h.plan_dir(out) / c['path']
    if c['abi'] != 'LP64' or c['property'] != 'no-overflow' or h.sha_source(src) != c['source_sha256']:
        raise ValueError('unsupported task or changed source')
    result = check(src, dump=d/'query.smt2')
    h.save(d/'chc.json', result)
    if result['status'] == 'TRUE':
        h.save(d/'result.json', result)
    else:
        h.worker(external, out, index)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--external', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--suite', choices=['scale400', 'holdout41'], required=True)
    parser.add_argument('--seconds', type=int, default=600)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--index', type=int)
    args = parser.parse_args()
    external, out = args.external.resolve(), args.output.resolve()
    if args.index is not None:
        return worker(external, out, args.index)
    plan, tasks = prepare(args.suite, external, out)
    if not 0 < args.seconds <= plan['host_seconds']:
        parser.error('time budget outside protocol range')

    def trial(pair):
        index, task = pair
        d = out/'raw'/f'{index:04d}'
        d.mkdir(parents=True, exist_ok=False)
        cmd = [sys.executable, str(Path(__file__).resolve()), '--external', str(external),
               '--output', str(out), '--suite', args.suite, '--index', str(index)]
        stats = capture(cmd, d, cwd=d, wall_seconds=args.seconds, memory_bytes=plan['memory_bytes'])
        status = stats['stop_reason']
        if not status:
            if stats['exit_code'] or not (d/'result.json').is_file():
                raise RuntimeError('failed worker: ' + str(d))
            status = read(d/'result.json')['status']
            if stats['wall_seconds'] > args.seconds:
                status = 'HOST_TIMEOUT'
        chc = read(d/'chc.json')['status'] if (d/'chc.json').exists() else 'INCOMPLETE'
        c = task['case']
        row = dict(index=index, name=c['name'], status=status, chc=chc, label=c['expected'],
                   wall_s=round(stats['wall_seconds'], 4), rss=stats['sampled_peak_group_rss_bytes'])
        h.save(d/'outcome.json', row)
        return row

    with ThreadPoolExecutor(args.workers) as pool:
        rows = list(pool.map(trial, tasks))
    with (out/'cascade.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(args.suite, len(rows), sum(r['status'] == 'TRUE' for r in rows), flush=True)
    if any(r['status'] == 'TRUE' and r['label'] is False for r in rows):
        raise ValueError('upstream label conflict')


if __name__ == '__main__':
    main()
