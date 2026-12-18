"""Reachability of Clang signed-overflow/shift checks in a single C translation unit.

No executions or benchmark labels enter the encoding. Relations carry live integers
and private stack slots. Memory through pointers is deliberately nondeterministic.
A reachable check may be spurious: only UNSAT produces a proof.
"""
from pathlib import Path
import hashlib
import re
import subprocess

import llvmlite.binding as llvm
import z3


class Unsupported(ValueError):
    pass


def width(v):
    match = re.fullmatch(r'i(\d+)', str(v.type))
    return int(match[1]) if match else 0


def limits(bits):
    return (0, 1) if bits == 1 else (-(1 << (bits-1)), (1 << (bits-1))-1)


def private_slots(blocks):
    """Track only non-escaping entry allocas with direct, same-width accesses."""
    slots = {}
    for i in blocks[0].instructions:
        m = re.search(r'= alloca i(\d+)\b', str(i))
        if i.opcode == 'alloca' and m:
            slots[i] = int(m[1])
    for b in blocks:
        for i in b.instructions:
            args = list(i.operands)
            for k, a in enumerate(args):
                if a in slots:
                    read = i.opcode == 'load' and k == 0 and width(i) == slots[a]
                    write = i.opcode == 'store' and k == 1 and width(args[0]) == slots[a]
                    if not (read or write) or 'volatile' in str(i) or 'atomic' in str(i):
                        del slots[a]
    return slots


def guarded_reads(blocks, slots):
    """Reuse *p or a[i] on a single incoming edge with no intervening writes.

    Require an entry store and a fixed address or constant element of a local array.
    A store, call, volatile or atomic access breaks the match, even for other pointers.
    """
    bases = {i for i in blocks[0].instructions if i.opcode == 'alloca'}
    # A pointer variable may stand for a fixed address only if written once at
    # entry and never passed by reference. A malloc alone does not initialize *p.
    mutable = set()
    assigned = set()
    preds = {b: [] for b in blocks}
    for b in blocks:
        for i in b.instructions:
            for n, x in enumerate(i.operands):
                if i.opcode == 'br' and x in preds:
                    preds[x].append(b)
                if x not in bases or i.opcode == 'load':
                    continue
                if i.opcode == 'store' and n == 1 and b == blocks[0] and x not in assigned:
                    assigned.add(x)
                else:
                    mutable.add(x)
    fixed = assigned - mutable

    def address(ptr, local):
        if ptr in bases:
            return ptr
        return local.get(ptr)

    initialized = set()
    tails, heads = {}, {}
    for b in blocks:
        local, tails[b], heads[b] = {}, {}, {}
        clean = True
        for i in b.instructions:
            op, args = i.opcode, list(i.operands)
            if op == 'store' and b == blocks[0] and width(args[0]):
                target = address(args[1], local)
                if target is not None and args[0].value_kind.name not in ('undef_value', 'poison_value'):
                    initialized.add((width(args[0]), target))
            if op in ('store', 'call', 'fence', 'atomicrmw', 'cmpxchg') or (
                    op == 'load' and ('volatile' in str(i) or 'atomic' in str(i))):
                clean = False
                tails[b].clear()
                continue
            if op == 'load' and str(i.type) == 'ptr' and args[0] in fixed:
                local[i] = ('load', args[0])
            elif (op == 'getelementptr' and args[0] in bases
                  and all(x.value_kind.name == 'constant_int' for x in args[1:])):
                # Include the stride for opaque pointers.
                prefix = str(i).split('getelementptr', 1)[1].split(', ptr ', 1)[0]
                local[i] = ('gep', prefix, tuple(args))
            if op == 'load' and width(i) and args[0] not in slots:
                cell = (width(i), address(args[0], local))
                if cell in initialized:
                    tails[b][cell] = i
                    if clean:
                        heads[b][i] = cell
    reuse = {}
    for b, incoming in preds.items():
        if len(incoming) == 1 and incoming[0] != b:
            previous = tails[incoming[0]]
            for i, cell in heads[b].items():
                if cell in previous:
                    reuse[i] = previous[cell]
    return reuse


def live_inputs(blocks, reuse):
    """PHI destinations are block parameters. Their inputs are used on incoming edges."""
    live, defs, edges, incoming = {}, {}, {}, {}
    for b in blocks:
        live[b], defs[b], edges[b] = set(), set(), []
        for i in b.instructions:
            if i.opcode == 'phi':
                if width(i):
                    incoming[i] = (b, dict(zip(i.incoming_blocks, i.operands)))
                    live[b].add(i)
                continue
            if i in reuse:
                live[b].add(reuse[i])
            for a in i.operands:
                if a.value_kind.name == 'basic_block':
                    edges[b].append(a)
                if width(a) and a.value_kind.name == 'instruction' and a not in defs[b]:
                    live[b].add(a)
            defs[b].add(i)
    changed = True
    while changed:
        changed = False
        for b in reversed(blocks):
            n = len(live[b])
            for dst in edges[b]:
                for x in list(live[dst]):
                    a = incoming[x][1][b] if x in incoming and incoming[x][0] == dst else x
                    if a.value_kind.name == 'instruction' and a not in defs[b]:
                        live[b].add(a)
            changed |= n != len(live[b])
    order = {i: k for k, i in enumerate(i for b in blocks for i in b.instructions)}
    return {b: sorted(xs, key=order.get) for b, xs in live.items()}, incoming


class Encoding:
    def __init__(self, module, timeout_ms):
        self.fp = z3.Fixedpoint()
        self.fp.set(engine='spacer', timeout=timeout_ms)
        self.serial = 0
        self.bad = self.relation('overflow', 0)
        self.functions = {f.name: f for f in module.functions if not f.is_declaration}
        if 'main' not in self.functions or '@llvm.global_ctors' in str(module):
            raise Unsupported('requires a single main entry')
        self.entry, self.ret = {}, {}
        self.checks = 0
        for k, (name, f) in enumerate(self.functions.items()):
            arity = sum(bool(width(a)) for a in f.arguments)
            self.entry[name] = self.relation('entry%d' % k, arity)
            result = str(f.global_value_type.get_function_return()).startswith('i')
            self.ret[name] = self.relation('ret%d' % k, arity + int(result))
        for k, f in enumerate(self.functions.values()):
            self.encode(f, k)

    def relation(self, name, count):
        r = z3.Function(name, *([z3.IntSort()] * count), z3.BoolSort())
        self.fp.register_relation(r)
        return r

    def fresh(self, bits):
        self.serial += 1
        x = z3.Int('v%d' % self.serial)
        self.fp.declare_var(x)
        lo, hi = limits(bits)
        self.body.extend([lo <= x, x <= hi])
        return x

    def rule(self, head, *guards):
        self.fp.rule(head, self.body + list(guards))

    def value(self, a):
        if a in self.env:
            return self.env[a]
        bits = width(a)
        if a.value_kind.name == 'constant_int':
            n = a.get_constant_value()
            return z3.IntVal(n if n <= limits(bits)[1] else n - 2**bits)
        if not bits:
            raise Unsupported('non-integer operand')
        return self.fresh(bits)

    def encode(self, f, k):
        blocks = list(f.blocks)
        slots = private_slots(blocks)
        reuse = guarded_reads(blocks, slots)
        live, phi = live_inputs(blocks, reuse)
        params = [a for a in f.arguments if width(a)]
        rel = {b: self.relation('b%d_%d' % (k, j), len(params)+len(slots)+len(live[b]))
               for j, b in enumerate(blocks)}
        for b in blocks:
            self.body = []
            self.env = {a: self.fresh(width(a)) for a in params + live[b]}
            self.mem = {a: self.fresh(w) for a, w in slots.items()}
            args = [self.env[a] for a in params]
            if b == blocks[0]:
                if f.name == 'main':
                    self.rule(self.entry[f.name](*args))
                self.body.append(self.entry[f.name](*args))
            else:
                self.body.append(rel[b](*args, *self.mem.values(), *(self.env[x] for x in live[b])))

            def jump(dst, guard):
                xs = [self.value(phi[x][1][b] if x in phi and phi[x][0] == dst else x)
                      for x in live[dst]]
                self.rule(rel[dst](*args, *self.mem.values(), *xs), guard)

            for i in b.instructions:
                op, a = i.opcode, list(i.operands)
                if op == 'br':
                    if len(a) == 1:
                        jump(a[0], True)
                    else:  # LLVM operand order is condition, false, true.
                        cond = self.value(a[0])
                        jump(a[2], cond == 1)
                        jump(a[1], cond == 0)
                elif op == 'ret':
                    values = [self.value(x) for x in a if width(x)]
                    self.rule(self.ret[f.name](*args, *values))
                elif op == 'store':
                    if a[1] in self.mem:
                        self.mem[a[1]] = self.value(a[0])
                elif op == 'call':
                    self.call(i, a)
                elif op in ('unreachable', 'alloca', 'phi', 'getelementptr', 'fence'):
                    continue
                elif op in ('switch', 'indirectbr', 'invoke', 'callbr', 'resume', 'catchswitch',
                            'catchret', 'cleanupret', 'landingpad', 'atomicrmw', 'cmpxchg'):
                    raise Unsupported(op)
                elif i in reuse:
                    self.env[i] = self.env[reuse[i]]
                elif width(i):
                    self.env[i] = self.expression(i, a)
                elif str(i.type) != 'ptr':
                    raise Unsupported('non-scalar ' + op)

    def call(self, i, operands):
        callee = operands[-1]
        if callee.value_kind.name != 'function':
            raise Unsupported('indirect call')
        name = callee.name
        if name in self.functions:
            f = self.functions[name]
            if [str(a.type) for a in operands[:-1]] != [str(a.type) for a in f.arguments]:
                raise Unsupported('mismatched arguments')
            args = [self.value(x) for x in operands[:-1] if width(x)]
            if str(i.type) != str(f.global_value_type.get_function_return()):
                raise Unsupported('mismatched return type')
            self.rule(self.entry[name](*args))
            if width(i):
                self.env[i] = self.fresh(width(i))
                args.append(self.env[i])
            self.body.append(self.ret[name](*args))
            return
        if name.startswith('__ubsan_handle_'):
            self.checks += 1
            self.rule(self.bad())
            return
        m = re.fullmatch(r'llvm\.s(add|sub|mul)\.with\.overflow\.i(\d+)', name)
        if m:
            x, y = map(self.value, operands[:2])
            bits = int(m[2])
            v = {'add': x+y, 'sub': x-y, 'mul': x*y}[m[1]]
            lo, hi = limits(bits)
            ov = z3.Or(v < lo, v > hi)
            self.env[i] = (z3.If(ov, self.fresh(bits), v), z3.If(ov, 1, 0))
            return
        if name not in {'malloc', 'calloc', 'realloc', 'free', 'abort', 'exit', 'alloca',
                        '__VERIFIER_assume', '__VERIFIER_error'} and not name.startswith(
                ('__VERIFIER_nondet_', 'llvm.lifetime.', 'llvm.memcpy.', 'llvm.memset.',
                 'llvm.memmove.', 'llvm.stacksave', 'llvm.stackrestore')):
            raise Unsupported('external call ' + name)
        if width(i):
            self.env[i] = self.fresh(width(i))

    def expression(self, i, a):
        op, bits = i.opcode, width(i)
        if op == 'load' and a[0] in self.mem:
            return self.mem[a[0]]
        if op == 'extractvalue':
            m = re.search(r', ([01])(?:,|$)', str(i))
            if m and a[0] in self.env:
                return self.env[a[0]][int(m[1])]
        if op == 'icmp' and width(a[0]):
            x, y = map(self.value, a)
            pred = re.search(r'icmp (\w+) ', str(i))[1]
            if pred.startswith('u'):
                n = 2**width(a[0])
                x, y = (z3.If(z < 0, z+n, z) for z in (x, y))
            if width(a[0]) == 1 and pred.startswith('s'):
                x, y = -x, -y
            test = {'eq': x == y, 'ne': x != y, 'gt': x > y, 'ge': x >= y,
                    'lt': x < y, 'le': x <= y}[pred[-2:]]
            return z3.If(test, 1, 0)
        if op in ('sext', 'zext'):
            x = self.value(a[0])
            if op == 'sext':
                return -x if width(a[0]) == 1 else x
            return z3.If(x < 0, x + 2**width(a[0]), x)
        if op == 'select' and width(a[0]) == 1:
            c, x, y = map(self.value, a)
            return z3.If(c == 1, x, y)
        if bits == 1 and op in ('xor', 'and', 'or'):
            x, y = map(self.value, a)
            test = {'xor': x != y, 'and': x+y == 2, 'or': x+y >= 1}[op]
            return z3.If(test, 1, 0)
        if op in ('sdiv', 'srem'):
            x, y = map(self.value, a)
            self.checks += 1
            self.rule(self.bad(), x == limits(bits)[0], y == -1)
            if op == 'sdiv' and z3.is_int_value(y) and y.as_long() > 0:
                # C truncates toward zero. Linear bounds avoid nonlinear div terms.
                q = self.fresh(bits)
                self.body.append(z3.Or(
                    z3.And(x >= 0, q*y <= x, x < (q+1)*y),
                    z3.And(x < 0, (q-1)*y < x, x <= q*y)))
                return q
        if op in ('add', 'sub', 'mul') and ' nsw ' in str(i):
            x, y = map(self.value, a)
            v = {'add': x+y, 'sub': x-y, 'mul': x*y}[op]
            lo, hi = limits(bits)
            self.checks += 1
            self.rule(self.bad(), z3.Or(v < lo, v > hi))
            return v
        # Every other integer computation, including aliased loads, is havoc.
        return self.fresh(bits)


def check(path, *, clang='clang', timeout_ms=5000, dump=None):
    """Check LP64, GNU C11, main entry. Not a memory-safety or termination verdict."""
    if timeout_ms < 1:
        raise ValueError('positive timeout required')
    flags = ['-x', 'c', '-std=gnu11', '-target', 'x86_64-linux-gnu', '-O0',
             '-fsanitize=signed-integer-overflow,shift', '-fno-sanitize-recover=all',
             '-Werror=uninitialized', '-Werror=integer-overflow', '-S', '-emit-llvm', '-o', '-']
    result = {'status': 'UNKNOWN', 'flags': flags, 'property': 'no-overflow',
              'abi': 'LP64', 'engine': 'clang-ubsan-spacer', 'timeout_ms': timeout_ms}
    try:
        if re.search(rb'no_sanitize|disable_sanitizer_instrumentation|__ubsan_|#\s*pragma', Path(path).read_bytes()):
            raise Unsupported('custom instrumentation or pragma')
        proc = subprocess.run([clang, *flags, str(Path(path).resolve())],
                              capture_output=True, timeout=20)
        if proc.returncode:
            raise Unsupported(proc.stderr.decode(errors='replace')[:400])
        result['ir_sha256'] = hashlib.sha256(proc.stdout).hexdigest()
        module = llvm.parse_assembly(proc.stdout.decode())
        if not module.triple.startswith('x86_64-') or 'linux' not in module.triple:
            raise Unsupported('unexpected target')
        module.verify()
        enc = Encoding(module, timeout_ms)
        result['checks'] = enc.checks
        if dump:
            rules = enc.fp.sexpr()
            # sexpr omits registered relations without occurrences in the rules.
            if not enc.checks:
                rules = '(declare-rel overflow ())\n' + rules
            Path(dump).write_text(rules + '\n(query overflow)\n')
        answer = enc.fp.query(enc.bad())
        result['reason'] = str(answer)
        if answer == z3.unsat:
            result['status'] = 'TRUE'
    except (Unsupported, OSError, subprocess.TimeoutExpired, RuntimeError, z3.Z3Exception) as e:
        result['reason'] = ('timeout' if 'canceled' in str(e) else str(e)[:400])
    return result


def main():
    import argparse
    import json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--clang', default='clang')
    p.add_argument('--timeout-ms', type=int, default=5000)
    p.add_argument('--dump', type=Path, help='export the Horn query for Z3 replay')
    args = p.parse_args()
    if args.dump and args.dump.resolve() == args.source.resolve():
        p.error('dump must differ from the source')
    print(json.dumps(check(args.source, clang=args.clang, timeout_ms=args.timeout_ms, dump=args.dump)))


if __name__ == '__main__':
    main()
