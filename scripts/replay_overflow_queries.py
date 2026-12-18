"""Replay positive CHC results with a fresh Z3 CLI process. This checks the exported
formulas and solver reproducibility, not the C-to-CHC translation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess


def replay(d):
    task = json.loads(d.read_text())
    if task['status'] != 'TRUE':
        return None
    query = d.parent / 'query.smt2'
    attempts = []
    for option in ('fp.spacer.random_seed=0', 'fp.spacer.iuc=0', 'fp.spacer.random_seed=1',
                   'fp.spacer.use_euf_gen=true'):
        p = subprocess.run(['z3', '-T:15', option, str(query)],
                           capture_output=True, text=True, timeout=20)
        attempts.append({'option': option, 'answer': p.stdout.strip()})
        if p.stdout.strip() != 'timeout' or p.returncode or p.stderr:
            break
    return {'program': task['program'], 'sha256': sha256(query.read_bytes()).hexdigest(),
            'answer': p.stdout.strip(), 'code': p.returncode, 'stderr': p.stderr.strip(),
            'attempts': attempts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    root = args.directory
    files = sorted((root / 'chc').glob('*/outcome.json'))
    if len(files) != len(json.loads((root/'protocol.json').read_text())['cases']):
        raise ValueError('incomplete results')
    with ThreadPoolExecutor(2) as pool:
        rows = [x for x in pool.map(replay, files) if x]
    (root / 'replay.json').write_text(json.dumps(rows, indent=2) + '\n')
    failed = [r for r in rows if r['answer'] != 'unsat' or r['code'] != 0 or r['stderr']]
    print('Replayed', len(rows), 'failures', len(failed))
    if failed:
        raise SystemExit(str(failed))


if __name__ == '__main__':
    main()
