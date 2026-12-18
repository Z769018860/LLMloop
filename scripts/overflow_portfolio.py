"""Replay the v1.04 no-overflow suites without modifying frozen drivers or records.

Measure both arms independently for ablation. No oracle or other tool verdict
is passed to the Horn solver. For the portfolio, keep the original arm first.
"""
import argparse
import collections
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import heldout_v104 as h
from scripts.resource_capture import capture


def read(p):
    return json.loads(p.read_text())


def prepare(suite, external, out):
    frozen = ROOT / 'experiments/v104' / suite
    plan = read(frozen / 'protocol.json')
    sv = external / plan['svbench_dir']
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=sv, text=True).strip() != h.PIN:
        raise ValueError('unexpected SV-Benchmarks revision')
    out.mkdir(exist_ok=True, parents=True)
    for file in ('protocol.json', 'schedule.json'):
        if (out / file).exists() and read(out / file) != read(frozen / file):
            raise ValueError('output belongs to another study')
        shutil.copyfile(frozen / file, out / file)
    tasks = [(i, t) for i, t in enumerate(read(out / 'schedule.json')) if t['tool'] == 'llmloop']
    if collections.Counter(t['case']['name'] for _, t in tasks) != collections.Counter(
            c['name'] for c in plan['cases']):
        raise ValueError('incomplete task list')
    for _, t in tasks:
        c = t['case']
        if c['property'] != 'no-overflow' or c['abi'] != 'LP64':
            raise ValueError('only LP64 no-overflow is supported')
        if h.sha_source(sv / c['path']) != c['source_sha256']:
            raise ValueError('source mismatch: ' + c['name'])
    return plan, tasks


def horn(sv, out, plan, i, task):
    c = task['case']
    d = out / 'chc' / ('%04d' % i)
    d.mkdir(parents=True, exist_ok=False)
    argv = [sys.executable, str(ROOT / 'llmloop/overflow_chc.py'), str(sv / c['path']),
            '--dump', 'query.smt2', '--timeout-ms', '5000']
    stats = capture(argv, d, cwd=d, wall_seconds=plan['host_seconds'], memory_bytes=plan['memory_bytes'])
    if stats['stop_reason'] or stats['exit_code']:
        raise RuntimeError('Horn worker failed: ' + str(d))
    result = read(d / 'stdout.txt')
    if result['status'] == 'TRUE' and (result['reason'] != 'unsat' or not (d/'query.smt2').exists()):
        raise ValueError('missing proof query')
    h.save(d / 'outcome.json', dict(result, **stats, program=c['name'], source_sha256=c['source_sha256']))



def accept(arm, limit):
    return (arm['status'] == 'TRUE' and not arm['stop_reason'] and arm['exit_code'] == 0
            and arm['wall_seconds'] <= limit)


def combine(original, chc, limit):
    """Charge an unsuccessful first attempt to the same wall budget as its fallback."""
    if accept(original, limit):
        return 'original'
    if accept(chc, limit - original['wall_seconds']):
        return 'chc'
    return 'unknown'


def summarize(rows):
    count = lambda key: sum(r[key] == 'TRUE' for r in rows)
    our = [int(r['proof'] != 'unknown') for r in rows]
    ult = [int(r['ultimate'] == 'TRUE') for r in rows]
    a = sum(x > y for x, y in zip(our, ult))
    b = sum(y > x for x, y in zip(our, ult))
    return dict(n=len(rows), frozen=count('frozen'), original=count('original'), chc=count('chc'),
                portfolio=sum(our), ultimate=sum(ult), cbmc=count('cbmc'),
                only_portfolio=a, only_ultimate=b, p=h.mcnemar_exact(a, b),
                recovered=dict(collections.Counter(r['original'] for r in rows if r['proof'] == 'chc')),
                bounded=dict(collections.Counter(r['bounded'] for r in rows)),
                bounded_on_gains=dict(collections.Counter(r['bounded'] for r in rows if r['proof'] == 'chc')),
                upstream_conflicts=[r['name'] for r in rows if r['proof'] != 'unknown'
                                    and r['label'] is False],
                tool_conflicts=[r['name'] for r in rows if r['proof'] != 'unknown' and (
                    r['ultimate'] == 'FALSE' or r['bounded'] == 'COUNTEREXAMPLE' or
                    (r['cbmc'] == 'FALSE' and r['audit64'] != 'TRUNCATED'))])


def report(suite, out, tasks, plan, archived=False):
    import csv
    archive = ROOT / 'experiments/v104' / suite / 'results.json'
    past = {(r['tool'], r['program']): r for r in read(archive)['rows']}
    rows = []
    for i, t in tasks:
        c = t['case']
        name, index = c['name'], '%04d' % i
        chc = read(out / 'chc' / index / 'outcome.json')
        raw = past['llmloop', name] if archived else read(out / 'raw' / index / 'outcome.json')
        if (raw['program'] != name or chc['program'] != name or
                chc['source_sha256'] != c['source_sha256'] or
                (not archived and read(out / 'raw' / index / 'request.json') != t)):
            raise ValueError('wrong evidence for ' + name)
        for arm in (raw, chc):
            if arm['sampled_peak_group_rss_bytes'] > plan['memory_bytes'] and arm['status'] == 'TRUE':
                raise ValueError('memory limit exceeded')
        def optional(folder):
            path = out / folder / index / 'result.json'
            if not path.exists():
                return 'N/A'
            data = read(path)
            if data['program'] != name:
                raise ValueError('wrong audit result for ' + name)
            return data['status']
        original = past['llmloop', name]
        if original['expected'] != c['expected']:
            raise ValueError('label changed for ' + name)
        query = out / 'chc' / index / 'query.smt2'
        if chc['status'] == 'TRUE' and (chc['reason'] != 'unsat' or not query.exists()):
            raise ValueError('missing query for ' + name)
        rows.append(dict(index=index, name=name, label=c['expected'], stratum=c['stratum'],
                         frozen=original['status'], original=raw['status'], chc=chc['status'],
                         proof=combine(raw, chc, plan['host_seconds']),
                         ultimate=past['ultimate', name]['status'], cbmc=past['cbmc', name]['status'],
                         bounded=optional('bounded'), audit64=optional('audit64'),
                         reason=chc['reason'] if len(chc['reason']) < 40 else 'frontend rejection',
                         checks=chc.get('checks'), original_s=round(raw['wall_seconds'], 4),
                         chc_s=round(chc['wall_seconds'], 4), original_rss=raw['sampled_peak_group_rss_bytes'],
                         chc_rss=chc['sampled_peak_group_rss_bytes'],
                         query_sha256=h.sha(query) if query.exists() else ''))
    with (out/'cases.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    summary = {'all': summarize(rows)}
    for label in (True, False, None):
        group = [r for r in rows if r['label'] is label]
        if group:
            summary['label_' + str(label)] = summarize(group)
    for k in sorted({r['stratum'] for r in rows} | {r['name'].split('/')[0] for r in rows}):
        summary[k] = summarize([r for r in rows if r['stratum'] == k or r['name'].split('/')[0] == k])
    summary['all']['diff_95'] = h.paired_bootstrap(
        [int(r['proof'] != 'unknown') for r in rows], [int(r['ultimate'] == 'TRUE') for r in rows])
    summary['original_origin'] = 'v104 archives' if archived else 'local rerun'
    summary['archive_sha256'] = h.sha(archive)
    summary['sources'] = {str(p.relative_to(ROOT)): h.sha(p) for p in
                          (ROOT/'llmloop/overflow_chc.py', ROOT/'scripts/overflow_portfolio.py',
                           ROOT/'scripts/overflow_refute.py', ROOT/'scripts/heldout_v104.py')}
    h.save(out/'summary.json', summary)
    print(json.dumps(summary['all'], indent=2))
    if summary['all']['upstream_conflicts'] or summary['all']['tool_conflicts']:
        raise ValueError('inspect conflicts before reporting coverage')


def run(args):
    external, out = args.external.resolve(), args.output.resolve()
    plan, tasks = prepare(args.suite, external, out)

    def trial(it):
        i, task = it
        if args.arm in ('original', 'both'):
            if (out / 'raw' / ('%04d' % i)).exists():
                raise ValueError('original result directory exists; use fresh output')
            h.trial(external, out, plan, i, task)
        if args.arm in ('chc', 'both'):
            horn(external / plan['svbench_dir'], out, plan, i, task)
    with ThreadPoolExecutor(plan['workers']) as pool:
        list(pool.map(trial, tasks))
    if args.arm in ('both', 'report', 'archive'):
        report(args.suite, out, tasks, plan, archived=args.arm == 'archive')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--suite', choices=['scale400', 'holdout41'], required=True)
    p.add_argument('--external', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--arm', choices=['original', 'chc', 'both', 'report', 'archive'], default='both')
    run(p.parse_args())
