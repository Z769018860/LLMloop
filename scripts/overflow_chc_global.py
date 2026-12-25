"""Clang CHC checker variant with Spacer global guidance enabled.

Same source guards, clang flags, IR parsing, Horn encoding (`llmloop.overflow_chc.Encoding`) and
answer rule as `llmloop/overflow_chc.py`; the single difference is `fp.set(spacer.global=True)`
before the query. Only UNSAT is TRUE. The option changes Spacer's search strategy, not the
formula and not what counts as a proof; `spacer.global` is a documented Z3 Spacer parameter.

Usage: python scripts/overflow_chc_global.py SOURCE [--dump query.smt2] [--timeout-ms 60000]
"""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import llvmlite.binding as llvm  # noqa: E402
import z3  # noqa: E402
from llmloop import overflow_chc as oc  # noqa: E402

SPACER = {'spacer.global': True}
FLAGS = ['-x', 'c', '-std=gnu11', '-target', 'x86_64-linux-gnu', '-O0',
         '-fsanitize=signed-integer-overflow,shift', '-fno-sanitize-recover=all',
         '-Werror=uninitialized', '-Werror=integer-overflow', '-S', '-emit-llvm', '-o', '-']


def check(path, *, clang='clang', timeout_ms=5000, dump=None):
    if timeout_ms < 1:
        raise ValueError('positive timeout required')
    result = {'status': 'UNKNOWN', 'flags': FLAGS, 'property': 'no-overflow', 'abi': 'LP64',
              'engine': 'clang-ubsan-spacer-global', 'timeout_ms': timeout_ms, 'spacer': SPACER}
    try:
        if re.search(rb'no_sanitize|disable_sanitizer_instrumentation|__ubsan_|#\s*pragma',
                     Path(path).read_bytes()):
            raise oc.Unsupported('custom instrumentation or pragma')
        proc = subprocess.run([clang, *FLAGS, str(Path(path).resolve())],
                              capture_output=True, timeout=20)
        if proc.returncode:
            raise oc.Unsupported(proc.stderr.decode(errors='replace')[:400])
        result['ir_sha256'] = hashlib.sha256(proc.stdout).hexdigest()
        module = llvm.parse_assembly(proc.stdout.decode())
        if not module.triple.startswith('x86_64-') or 'linux' not in module.triple:
            raise oc.Unsupported('unexpected target')
        module.verify()
        enc = oc.Encoding(module, timeout_ms)
        enc.fp.set(**SPACER)
        result['checks'] = enc.checks
        if dump:
            rules = enc.fp.sexpr()
            if not enc.checks:
                rules = '(declare-rel overflow ())\n' + rules
            Path(dump).write_text(rules + '\n(query overflow)\n')
        answer = enc.fp.query(enc.bad())
        result['reason'] = str(answer)
        if answer == z3.unsat:
            result['status'] = 'TRUE'
    except (oc.Unsupported, OSError, subprocess.TimeoutExpired, RuntimeError,
            z3.Z3Exception) as e:
        result['reason'] = ('timeout' if 'canceled' in str(e) else str(e)[:400])
    return result


def main():
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--clang', default='clang')
    p.add_argument('--timeout-ms', type=int, default=5000)
    p.add_argument('--dump', type=Path, help='export the Horn query for Z3 replay')
    args = p.parse_args()
    if args.dump and args.dump.resolve() == args.source.resolve():
        p.error('dump must differ from the source')
    print(json.dumps(check(args.source, clang=args.clang, timeout_ms=args.timeout_ms,
                           dump=args.dump)))


if __name__ == '__main__':
    main()
