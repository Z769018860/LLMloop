# -*- coding: utf-8 -*-
"""Audit the v1.12 re-measurement of the Clang CHC arm: real solver budget and a Spacer option.

v1.11 ran every chc query with `timeout_ms = 5000` while the old arm and Ultimate had 600 s, and
its Spacer ran with default options. v1.12 holds the encoding fixed and measures three things on
the same 441 cases:

  default600   the v1.11 checker at `timeout_ms = 600000`        (budget parity)
  global60     `scripts/overflow_chc_global.py` (`spacer.global=true`) at 60 s
  plus         default 60 s, and only on its timeouts global 60 s (<= 120 s of solver time)

`cases.csv` in each run directory is the outcome table; `cases_t5.csv` / `cases_t60.csv` in the
default directory are the default checker at 5 s / 60 s. Every TRUE must be an uncapped `unsat`
with its exported query intact. `--verify-raw` reads every `outcome.json` and `query.smt2` out of
`checks.tar.xz`, checks the program / source hash (against the frozen `experiments/v104` protocol)
/ timeout / engine / wall clock, and hashes the query. A clang `-Werror` refusal is `frontend rejection`; a caught solver exception (Z3 access
violation on Windows) is `exception` -- both UNKNOWN, neither counted.

Usage:
  python scripts/audit_v112_budget.py --verify-raw --scale-run DIR --holdout-run DIR \
      --global-scale DIR --global-holdout DIR
  python scripts/audit_v112_budget.py --write
  python scripts/audit_v112_budget.py --check
"""
import argparse
import collections
import csv
import hashlib
import json
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import heldout_v104 as h  # noqa: E402

THRESHOLDS = (1, 5, 15, 30, 60, 300, 600)
LIMIT = 600.0
DEFAULT_SCALE = ROOT / 'experiments/v112/scale400'
DEFAULT_HOLD = ROOT / 'experiments/v112/holdout41'
DEFAULT_GSCALE = ROOT / 'experiments/v112/global/scale400'
DEFAULT_GHOLD = ROOT / 'experiments/v112/global/holdout41'
DOC = ROOT / 'docs/V112_BUDGET.md'
JSN = ROOT / 'docs/v112_budget.json'

# The runner collapses any long reason (a clang diagnostic) to this label. A nonzero exit with no
# answer is a worker crash, not a front-end rejection; the archive keeps them apart.
FRONTEND = 'frontend rejection'


def read_csv(path):
    with open(path, newline='') as f:
        return list(csv.DictReader(f))


def load_dir(run_dir):
    run = {r['name']: r for r in read_csv(run_dir / 'cases.csv')}
    assert run, run_dir
    return run


def check_table(run):
    for n, r in run.items():
        if r['chc'] == 'TRUE':
            assert r['reason'] == 'unsat', (n, r['reason'])
            assert not r.get('stop'), (n, r.get('stop'))
            assert r['query_sha256'], n
    negative = [n for n, r in run.items() if r['label'] == 'False' and r['chc'] == 'TRUE']
    assert not negative, negative


def archived(run_dir):
    """`checks.tar.xz` -> {index: {'outcome.json': bytes, 'query.smt2': bytes}}."""
    out = collections.defaultdict(dict)
    with tarfile.open(run_dir / 'checks.tar.xz', mode='r|xz') as tar:
        for item in tar:
            if not item.isfile():
                continue
            parts = item.name.split('/')
            if len(parts) == 3 and parts[0] == 'chc' and parts[2] in ('outcome.json', 'query.smt2'):
                out[parts[1]][parts[2]] = tar.extractfile(item).read()
    return out


def verify_raw(run_dir, run, protocol_path):
    plan = json.loads(protocol_path.read_text())
    cases = {c['name']: c for c in plan['cases']}
    assert set(cases) == set(run)
    summ = json.loads((run_dir / 'summary.json').read_text())
    engine = ('clang-ubsan-spacer-global' if summ.get('checker', '').endswith('overflow_chc_global.py')
              else 'clang-ubsan-spacer')
    archive = archived(run_dir)
    assert set(archive) == {r['index'] for r in run.values()}, run_dir
    for n, r in run.items():
        m = archive[r['index']]
        o = json.loads(m['outcome.json'])
        assert o['program'] == n, n
        assert o['source_sha256'] == cases[n]['source_sha256'], n
        assert o['timeout_ms'] == summ['timeout_ms'], (n, o['timeout_ms'])
        if 'engine' in o:
            assert o['engine'] == engine, (n, o['engine'])
        qdigest = hashlib.sha256(m['query.smt2']).hexdigest() if 'query.smt2' in m else ''
        assert qdigest == r['query_sha256'], n
        assert float(r['chc_s']) == round(o['wall_seconds'], 4), n
        if r['chc'] == 'TRUE':
            assert o['status'] == 'TRUE' and o['reason'] == 'unsat', n
            assert not o['stop_reason'] and o['exit_code'] == 0, n
            assert qdigest, n
        elif r['reason'] == FRONTEND:
            # a row labelled 'frontend rejection' exited cleanly with a clang diagnostic and no query
            assert o['exit_code'] == 0 and o.get('checks') is None, (n, o.get('exit_code'))
            assert not qdigest, n
        elif r['reason'] == 'exception':
            # a solver-side exception caught by the checker: reported as UNKNOWN, not a front-end
            # rejection, and not counted as TRUE
            assert o['status'] == 'UNKNOWN' and o['reason'].startswith('exception:'), n
            assert not o['stop_reason'], n


def combine(proof_status, wall_s, base, limit=LIMIT):
    """600 s shared wall clock: original first, then a chc proof if its wall fits in what is left."""
    proof = {}
    for n in base:
        b = base[n]
        if b['original'] == 'TRUE' and float(b['original_s']) <= limit:
            proof[n] = 'original'
        elif proof_status[n] and float(b['original_s']) + wall_s[n] <= limit:
            proof[n] = 'chc'
        else:
            proof[n] = 'unknown'
    return proof


def compare(names, ours, ultimate):
    a = sum(ours[n] and not ultimate[n] for n in names)
    b = sum(ultimate[n] and not ours[n] for n in names)
    return dict(n=len(names), proved=sum(ours[n] for n in names),
                ultimate=sum(ultimate[n] for n in names),
                only_ours=a, only_theirs=b, p=h.mcnemar_exact(a, b),
                diff_95=list(h.paired_bootstrap([int(ours[n]) for n in names],
                                                [int(ultimate[n]) for n in names])))


def groups(base):
    out = {'all': list(base)}
    for n, r in base.items():
        lab = r['label']
        out.setdefault('label_%s' % (lab if lab != '' else 'None'), []).append(n)
        out.setdefault(r['stratum'], []).append(n)
        out.setdefault(n.split('/')[0], []).append(n)
    return out


def suite_numbers(name, run_dir, global_dir, baseline, raw=False):
    run = load_dir(run_dir)
    grun = load_dir(global_dir)
    base = {r['name']: r for r in read_csv(baseline)}
    assert set(run) == set(grun) == set(base), 'case sets differ'
    for table in (run, grun):
        check_table(table)
    if raw:
        plan = ROOT / 'experiments/v104' / name / 'protocol.json'
        verify_raw(run_dir, run, plan)
        verify_raw(global_dir, grun, plan)

    def table_cmp(field):
        rows = {r['name']: r for r in read_csv(run_dir / field)}
        assert set(rows) == set(base)
        return rows

    t5, t60 = table_cmp('cases_t5.csv'), table_cmp('cases_t60.csv')

    ultimate = {n: r['ultimate'] == 'TRUE' for n, r in base.items()}
    v111_chc = {n: r['chc'] == 'TRUE' for n, r in base.items()}
    v111_ours = {n: combine(v111_chc, {k: float(base[k]['chc_s']) for k in base}, base)[n] != 'unknown'
                 for n in base}

    d600 = {n: r['chc'] == 'TRUE' for n, r in run.items()}
    t60_true = {n: r['chc'] == 'TRUE' for n, r in t60.items()}
    g60 = {n: r['chc'] == 'TRUE' for n, r in grun.items()}
    assert d600 == t60_true, 'default 60 s and 600 s disagree'

    d600_wall = {n: float(run[n]['chc_s']) for n in base}
    t60_wall = {n: float(t60[n]['chc_s']) for n in base}
    g60_wall = {n: float(grun[n]['chc_s']) for n in base}

    # two-config policy: default 60 s first; only its non-TRUE rows get the global check
    plus = {n: t60_true[n] or g60[n] for n in base}
    plus_wall = {n: (t60_wall[n] if t60_true[n] else t60_wall[n] + g60_wall[n]) for n in base}

    curve = {str(t): sum(d600[n] and d600_wall[n] <= t for n in base) for t in THRESHOLDS}
    reasons = dict(collections.Counter(r['reason'] for r in run.values()))
    greasons = dict(collections.Counter(r['reason'] for r in grun.values()))
    special = sorted('%s (%s)' % (n, r['reason']) for n, r in run.items()
                     if r['reason'] in (FRONTEND, 'exception'))
    special_global = sorted('%s (%s)' % (n, r['reason']) for n, r in grun.items()
                            if r['reason'] in (FRONTEND, 'exception'))
    gained = sorted(n for n in base if d600[n] and not v111_chc[n])
    lost = sorted(n for n in base if v111_chc[n] and not d600[n])
    t5_diff = sorted(n for n in base if any(t5[n][k] != base[n][k]
                                            for k in ('chc', 'reason', 'checks')))
    g_gained = sorted(n for n in base if g60[n] and not d600[n])
    g_lost = sorted(n for n in base if d600[n] and not g60[n])
    plus_gained = sorted(n for n in base if plus[n] and not d600[n])
    plus_lost = sorted(n for n in base if d600[n] and not plus[n])
    assert not plus_lost

    proof = combine(plus, plus_wall, base)
    ours = {n: proof[n] != 'unknown' for n in base}
    proof600 = combine(d600, d600_wall, base)
    ours600 = {n: proof600[n] != 'unknown' for n in base}
    proofg = combine(g60, g60_wall, base)
    oursg = {n: proofg[n] != 'unknown' for n in base}

    si = {}
    for g, names in groups(base).items():
        si[g] = dict(chc=compare(names, d600, ultimate),
                     chc_global=compare(names, g60, ultimate),
                     chc_plus=compare(names, plus, ultimate),
                     portfolio=compare(names, ours, ultimate),
                     portfolio_600=compare(names, ours600, ultimate),
                     portfolio_global=compare(names, oursg, ultimate),
                     v111_portfolio=compare(names, v111_ours, ultimate))
    only_theirs = sorted(n for n in base if ultimate[n] and not ours[n])
    only_ours = sorted(n for n in base if ours[n] and not ultimate[n])
    # every TRUE this round adds over v1.11's 210/9: the bounded column must carry no short
    # counterexample for any of them (a bounded witness on a proof would be a contradiction)
    newv = sorted(n for n in base if plus[n] and not v111_chc[n])
    conflicts = [n for n in newv
                 if base[n]['bounded'] == 'COUNTEREXAMPLE' or base[n]['cbmc'] == 'FALSE']
    assert not conflicts, conflicts
    newv_bounded = dict(collections.Counter(base[n]['bounded'] for n in newv))

    summ = json.loads((run_dir / 'summary.json').read_text())
    gsumm = json.loads((global_dir / 'summary.json').read_text())
    return dict(
        suite=name, n=len(base),
        chc=sum(d600.values()), chc_t60=sum(t60_true.values()), chc_global=sum(g60.values()),
        chc_plus=sum(plus.values()),
        portfolio=sum(ours.values()), portfolio_600=sum(ours600.values()),
        portfolio_global=sum(oursg.values()),
        v111_chc=sum(v111_chc.values()), v111_portfolio=sum(v111_ours.values()),
        v111_timeout=sum(r['reason'] == 'timeout' for r in base.values()),
        ultimate=sum(ultimate.values()),
        reasons=reasons, reasons_global=greasons, curve=curve,
        special=special, special_global=special_global,
        gained=gained, lost=lost, t5_agree=len(base) - len(t5_diff), t5_diff=t5_diff,
        g_gained=g_gained, g_lost=g_lost, plus_gained=plus_gained,
        only_theirs=only_theirs, only_ours=only_ours,
        new_vs_v111=newv, new_vs_v111_bounded=newv_bounded,
        plus_gained_portfolio=sorted(n for n in base if ours[n] and not ours600[n]),
        groups=si, sources=summ['sources'],
        sources_global=gsumm['sources'],
        timeout_ms=summ['timeout_ms'], timeout_ms_global=gsumm['timeout_ms'],
    )


def fmt(items):
    return '; '.join('`%s`' % x for x in items) if items else '无'


def render(res):
    s, ho = res['scale400'], res['holdout41']
    L = []
    A = L.append
    A('# v1.12 溢出路径：600 秒预算与一个 Spacer 选项 / the v1.11 overflow path at 600 s and one Spacer option\n')
    A('> 由 `python scripts/audit_v112_budget.py --write` 生成。数字不手填。\n')
    A('## 0. 这次改了什么\n')
    A('v1.11（`experiments/v111/`）的新路径每次 Z3 查询被 `timeout_ms = 5000` 限住，而旧臂与 Ultimate')
    A('的档案是 600 s（`docs/V111_AUDIT.md` §2.1）。本轮**编码、编译参数、用例、clang 调用一个字节')
    A('没改**，只改了两件事，仍在这 441 例上：\n')
    A('1. 把查询超时抬到 %d ms（默认 Spacer 配置），看预算本身值多少证明。' % s['timeout_ms'])
    A('2. 在 `fp.query` 前加一行 `spacer.global=true`（`scripts/overflow_chc_global.py`，其余逐行同')
    A('   `llmloop/overflow_chc.py`），在 60 s 预算下重测；并以"默认 60 s → 超时者再跑 global 60 s"')
    A('   的两段策略（每例 ≤120 s 求解）作为改进臂 `chc+`。\n')
    A('仍是**事后**测量（没有预注册协议）；环境与 v1.11 不同：Windows、clang 19.1.7（`-target')
    A('x86_64-linux-gnu`）、Z3 4.15.8、Python 3.10。任何 UNSAT 都来自同一台 Z3 对同一份 Horn 公式的回答；')
    A('`spacer.global` 是 Spacer 的搜索策略参数，不改变公式，也不改变"只有 UNSAT 才报 TRUE"。')
    A('')
    A('**一处派生表修正。** `overflow_chc_budget.py` 原先把所有长度 ≥40 的 `reason` 都记成')
    A('`frontend rejection`；一个在 global 下被检查器捕获的 Z3 访问冲突因此误标成前端拒绝，现单列为')
    A('`exception`（仍是 UNKNOWN、不计 TRUE）。只重建了 `cases.csv`/`summary.json`（`--from-outcomes`，')
    A('校验每个 `outcome.json` 的 `timeout_ms`），`outcome.json` 与原查询未动。')
    A('')
    A('## 1. 5 s 对照：与 v1.11 逐例一致吗\n')
    A('默认检查器用 5 s 重跑（`cases_t5.csv`）：400 例 **%d/400** 与 `experiments/v111` 逐例一致' % s['t5_agree'])
    A('（`chc`、`reason`、`checks` 三列全同），41 例 **%d/41** 一致。' % ho['t5_agree'])
    for n in (s['t5_diff'] or []) + (ho['t5_diff'] or []):
        A('- 不一致：`%s`（v1.11 记为 `timeout` 且墙钟略高于 5 s，本轮 5 s 内返回；5 s 边界上的机器速度差）' % n)
    A('')
    A('## 2. 预算本身：默认配置的 5 s → 60 s → 600 s\n')
    for key, label in (('scale400', '400 例'), ('holdout41', '41 例')):
        r = res[key]
        A('%s：`chc_s`（进程组墙钟，含约 0.4 s 编译）≤ 预算的 TRUE 数。\n' % label)
        A('| 预算 | ' + ' | '.join('%s s' % t for t in THRESHOLDS) + ' |')
        A('| ' + ' | '.join(['---'] * (len(THRESHOLDS) + 1)) + ' |')
        A('| TRUE ≤ 预算 | ' + ' | '.join(str(r['curve'][str(t)]) for t in THRESHOLDS) + ' |')
        A('')
    A('查询超时 %d ms 的整轮默认配置：400 例 **%d**（v1.11 的 5 s 为 %d，+%d：%s），41 例 **%d**（5 s 为 %d）。'
      % (s['timeout_ms'], s['chc'], s['v111_chc'], len(s['gained']),
         ', '.join('`%s`' % n for n in s['gained']) or '无', ho['chc'], ho['v111_chc']))
    A('60 s 与 600 s 两轮的逐例结果**完全相同**（脚本断言这一点），曲线在 15 s 之后不再上升：')
    A('预算从 5 s 加到 600 s 只多这一个边界用例，剩下 %d 个（+ 41 例的 %d 个）超时与预算无关。'
      % (s['reasons'].get('timeout', 0), ho['reasons'].get('timeout', 0)))
    A('未决原因（默认 600 s）：400 例 %s；41 例 %s。\n' % (
        ' / '.join('%s %d' % (k, v) for k, v in sorted(s['reasons'].items())),
        ' / '.join('%s %d' % (k, v) for k, v in sorted(ho['reasons'].items()))))
    A('非查询行：400 例 %s；41 例 %s。`frontend rejection` 是 clang 用 `-Werror` 拒绝编译该用例'
      '（没有查询、没有解），记 UNKNOWN，不计 TRUE。\n' % (fmt(s['special']), fmt(ho['special'])))
    A('## 3. 改进臂：`spacer.global`\n')
    A('**单独跑 global 60 s**：400 例 **%d**（v1.11 默认 5 s 为 %d；默认 600 s 为 %d）；41 例 **%d**。'
      % (s['chc_global'], s['v111_chc'], s['chc'], ho['chc_global']))
    A('它证出默认配置 60 s 证不出的 **%d** 个：%s；同时丢掉 **%d** 个默认能证的：%s。' % (
        len(s['g_gained']), ', '.join('`%s`' % n for n in s['g_gained']) or '无',
        len(s['g_lost']), ', '.join('`%s`' % n for n in s['g_lost']) or '无'))
    A('41 例：新证出 %d（%s），丢掉 %d（%s）。\n' % (
        len(ho['g_gained']), ', '.join('`%s`' % n for n in ho['g_gained']) or '无',
        len(ho['g_lost']), ', '.join('`%s`' % n for n in ho['g_lost']) or '无'))
    A('**两段策略 `chc+`**（默认 60 s，超时者再 global 60 s；单例求解时间 ≤ 120 s）：400 例 **%d**，'
      '41 例 **%d**。' % (s['chc_plus'], ho['chc_plus']))
    if not s['g_lost'] and not ho['g_lost']:
        A('本轮 global 60 s **没有丢掉任何**默认 60 s 的证明（`g_lost` 两套都是空），所以 `chc+` 的'
          '证明集就是"只跑 global 60 s"的证明集：较默认多 %d / %d。' % (
              s['chc_plus'] - s['chc'], ho['chc_plus'] - ho['chc']))
    else:
        A('（较默认 %d 多 %d：%s），41 例（多 %d：%s）。' % (
            s['chc'], s['chc_plus'] - s['chc'],
            ', '.join('`%s`' % n for n in s['plus_gained']) or '无',
            ho['chc_plus'] - ho['chc'], ', '.join('`%s`' % n for n in ho['plus_gained']) or '无'))
    A('（默认 60 s 的证明集与 600 s 相同，所以这是与 §2 同一组默认证明的并集）。')
    A('global 60 s 单独跑时 400 例的非查询行是 %s，41 例是 %s。`exception` 是检查器捕获到的'
      '求解器异常（Windows 上 Z3 访问冲突，无答案）：按 UNKNOWN 记，**不算证明，也不是前端拒绝**。\n'
      % (fmt(s['special_global']), fmt(ho['special_global'])))
    A('（本轮相对 v1.11 新增的 TRUE：400 例 %d 个、41 例 %d 个；它们在 v1.11 的 `bounded` 列里是 %s，'
      '没有短反例，但也**不是**独立完整复核——只是同一组 CBMC 3 层 10 s 短展开没找到反例。）\n'
      % (len(s['new_vs_v111']), len(ho['new_vs_v111']),
         ' / '.join('%s %d' % (k, v) for k, v in sorted(s['new_vs_v111_bounded'].items()))))
    A('| 400 例 | n | 默认 600 s | global 60 s | chc+ | Ultimate |')
    A('| --- | ---: | ---: | ---: | ---: | ---: |')
    A('| 全部 | %d | %d | %d | %d | %d |' % (s['n'], s['chc'], s['chc_global'], s['chc_plus'], s['ultimate']))
    for gname in ('label_True', 'label_False', 'label_None', 'v103-165', 'added'):
        g = s['groups'][gname]
        A('| %s | %d | %d | %d | %d | %d |' % (gname, g['chc']['n'], g['chc']['proved'],
                                               g['chc_global']['proved'], g['chc_plus']['proved'],
                                               g['chc']['ultimate']))
    A('')
    A('## 4. 组合列（同一条 600 s 墙钟）\n')
    for key, label in (('scale400', '400 例'), ('holdout41', '41 例')):
        g = res[key]['groups']['all']
        A('%s：' % label)
        A('- v1.11 合并 **%d**（旧 + 5 s 新）' % g['v111_portfolio']['proved'])
        A('- 旧 + 默认 600 s：**%d**，仅我们 %d、仅 Ultimate %d，p = %.4g，区间 [%+.4f, %+.4f]' % (
            g['portfolio_600']['proved'], g['portfolio_600']['only_ours'],
            g['portfolio_600']['only_theirs'], g['portfolio_600']['p'],
            g['portfolio_600']['diff_95'][0], g['portfolio_600']['diff_95'][1]))
        A('- 旧 + chc+：**%d**，仅我们 %d、仅 Ultimate %d，p = %.4g，区间 [%+.4f, %+.4f]（chc+ 新增的组合增益 %d：%s）'
          % (g['portfolio']['proved'], g['portfolio']['only_ours'], g['portfolio']['only_theirs'],
             g['portfolio']['p'], g['portfolio']['diff_95'][0], g['portfolio']['diff_95'][1],
             len(res[key]['plus_gained_portfolio']),
             ', '.join(res[key]['plus_gained_portfolio']) or '无'))
        A('- 组合后仅 Ultimate 证出的 %d 个：%s；仅我们 %d 个。' % (
            len(res[key]['only_theirs']),
            ', '.join('`%s`' % n for n in res[key]['only_theirs']) or '无',
            len(res[key]['only_ours'])))
    A('')
    A('| 400 例分组 | 旧+chc+ | Ultimate | 仅我们 | 仅 Ultimate | p |')
    A('| --- | ---: | ---: | ---: | ---: | ---: |')
    for gname in ('all', 'label_True', 'label_False', 'label_None', 'v103-165', 'added'):
        g = s['groups'][gname]['portfolio']
        A('| %s | %d | %d | %d | %d | %.4g |' % (gname, g['proved'], g['ultimate'],
                                                  g['only_ours'], g['only_theirs'], g['p']))
    A('')
    A('## 5. 不声称什么\n')
    A('- 仍是事后测量；`spacer.global` 是在看到 v1.11 的 %d 个 5 s 超时（41 例 %d 个）之后才试的：'
      '先在 60 s 超时者上逐例探测，再在 441 例上整跑，所以"多 %d 个"是**同一批用例上的探索性增益**，'
      '不是留出集上的；配对 p 值只是这批数据的描述，不是预注册的确认性检验。'
      % (s['v111_timeout'], ho['v111_timeout'], s['chc_plus'] - s['chc']))
    A('- 环境是 Windows + clang 19.1.7 Windows 构建 + Z3 4.15.8，不是 Linux；跨工具时间不可比。')
    A('- `chc+` 每例最多用 120 s 求解（默认 60 s + global 60 s）；组合列按 600 s 墙钟记账：旧臂先，')
    A('  chc+ 的墙钟（两段之和）与旧臂墙钟相加 ≤ 600 s 才算。')
    A('- `spacer.global` 是搜索策略开关：它不改变 Horn 公式、不改变 UNSAT 的判定，但也没有独立证书；')
    A('  与默认配置共享同一个信任面（Z3 Spacer 对同一份编码的回答）。')
    A('')
    A('## 6. 用法\n')
    A('```bash')
    A('# 运行（EXT 为 scripts/ci_setup_v103.sh EXT scale 的检出）')
    A('python scripts/overflow_chc_budget.py --suite SUITE --external EXT --output OUT \\')
    A('    --timeout-ms 600000 --workers 12')
    A('python scripts/overflow_chc_budget.py --suite SUITE --external EXT --output OUT \\')
    A('    --checker scripts/overflow_chc_global.py --timeout-ms 60000 --workers 12')
    A('')
    A('# 只从已跑的 outcome.json 重建 cases.csv / summary.json（标签规则变了时）')
    A('python scripts/overflow_chc_budget.py --suite SUITE --external EXT --output OUT \\')
    A('    --timeout-ms 600000 --workers 12 --from-outcomes')
    A('')
    A('# 复核')
    A('python scripts/audit_v112_budget.py --verify-raw --scale-run DIR --holdout-run DIR \\')
    A('    --global-scale DIR --global-holdout DIR')
    A('python scripts/audit_v112_budget.py --write')
    A('python scripts/audit_v112_budget.py --check')
    A('```')
    A('')
    return '\n'.join(L) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--scale-run', type=Path, default=DEFAULT_SCALE)
    ap.add_argument('--holdout-run', type=Path, default=DEFAULT_HOLD)
    ap.add_argument('--global-scale', type=Path, default=DEFAULT_GSCALE)
    ap.add_argument('--global-holdout', type=Path, default=DEFAULT_GHOLD)
    ap.add_argument('--verify-raw', action='store_true')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    res = {
        'scale400': suite_numbers('scale400', a.scale_run, a.global_scale,
                                  ROOT / 'experiments/v111/scale400/cases.csv', a.verify_raw),
        'holdout41': suite_numbers('holdout41', a.holdout_run, a.global_holdout,
                                   ROOT / 'experiments/v111/holdout41/cases.csv', a.verify_raw),
    }
    if a.verify_raw:
        print('raw outcomes verified:', res['scale400']['n'], res['holdout41']['n'])
    js = json.dumps(res, indent=2, sort_keys=True) + '\n'
    if a.write:
        JSN.write_text(js, encoding='utf-8')
        DOC.write_text(render(res), encoding='utf-8')
        print('wrote', DOC.name, JSN.name)
    elif a.check:
        ok = JSN.exists() and DOC.exists() and JSN.read_text(encoding='utf-8') == js
        print('ok' if ok else 'DRIFT: v112_budget.json differs from the data')
        sys.exit(0 if ok else 1)
    elif not a.verify_raw:
        print(render(res))


if __name__ == '__main__':
    main()
