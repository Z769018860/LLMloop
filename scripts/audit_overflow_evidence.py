"""Check the saved paired evidence and short-budget run offline, without a solver."""
import collections
import csv
import hashlib
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def audit(suite):
    d = ROOT / 'experiments/v111' / suite
    frozen = ROOT / 'experiments/v104' / suite
    summary = json.loads((d/'summary.json').read_text())
    require(digest(frozen/'results.json') == summary['archive_sha256'], 'archive drift')
    for src, sha in summary['sources'].items():
        require(digest(ROOT / src) == sha, src)
    schedule = json.loads((frozen/'schedule.json').read_text())
    expected = {t['case']['name']: (i, t['case']) for i, t in enumerate(schedule)
                if t['tool'] == 'llmloop'}
    with (d/'cases.csv').open() as f:
        paired = list(csv.DictReader(f))
    with (d/'cascade.csv').open() as f:
        live = list(csv.DictReader(f))
    by_name = {r['name']: r for r in paired}
    for rows in (paired, live):
        require(collections.Counter(r['name'] for r in rows) == collections.Counter(expected.keys()),
                'case mismatch')
    replay = json.loads((d/'replay.json').read_text())
    require(collections.Counter(r['program'] for r in replay) == collections.Counter(
        r['name'] for r in paired if r['chc'] == 'TRUE'), 'missing or duplicate replays')
    for r in replay:
        require(r['answer'] == 'unsat' and r['code'] == 0 and not r['stderr']
                and r['sha256'] == by_name[r['program']]['query_sha256'], r['program'])
    queries, results = {}, {}
    for package in ('checks', 'cascade'):
        with tarfile.open(d/(package + '.tar.xz'), mode='r|xz') as tar:
            for item in tar:
                if not item.isfile():
                    continue
                path = Path(item.name)
                if path.name == 'query.smt2' and path.parts[0] == 'chc':
                    queries[int(path.parent.name)] = hashlib.sha256(tar.extractfile(item).read()).hexdigest()
                if path.name == 'outcome.json':
                    results[package, int(path.parent.name)] = json.load(tar.extractfile(item))
    for r in live:
        name = r['name']
        i, c = expected[name]
        old = by_name[name]
        chc = results['checks', i]
        require(int(old['index']) == i == int(r['index']) and chc['program'] == name and
                chc['source_sha256'] == c['source_sha256'] and chc['status'] == old['chc'] and
                queries.get(i, '') == old['query_sha256'], name)
        saved = results['cascade', i]
        require(all(str(v) == r[k] or (v is None and not r[k]) for k, v in saved.items()), name)
        if r['status'] == 'TRUE' or old['proof'] != 'unknown':
            require(c['expected'] is not False and old['ultimate'] != 'FALSE'
                    and old['bounded'] != 'COUNTEREXAMPLE'
                    and (old['cbmc'] != 'FALSE' or old['audit64'] == 'TRUNCATED'), name)
        if r['status'] == 'TRUE':
            require(float(r['wall_s']) <= 15 and int(r['rss']) <= 2*1024**3, name)
    require(sum(r['proof'] != 'unknown' for r in paired) == summary['all']['portfolio'], suite)
    print(suite, 'replays', len(replay), 'cascade', dict(collections.Counter(r['status'] for r in live)))


if __name__ == '__main__':
    for study in ('scale400', 'holdout41'):
        audit(study)
