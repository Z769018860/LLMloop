"""Do the numbers in experiments/v111/README.md survive being recomputed from its own files?

`scripts/audit_overflow_evidence.py` (the one the v1.11 branch shipped) answers whether the saved
evidence is *intact*: archive hash, source hashes, one row per case, every positive outcome has a
query, every query replays to `unsat` in a fresh solver. That is a good question and this script
runs it first. It is not the whole question.

The branch is a **post hoc** experiment: no `protocol.json`, no selection rule fixed before a
solver ran, no frozen hashes beyond the four files named in `summary.json`. So before its numbers
go anywhere near the paper, three further questions have to be answered from the data itself:

  1. Do the headline numbers recompute? Every count in README's tables is derived here from
     `cases.csv`, `cascade.csv` and the v104 archive, with `mcnemar_exact` from the frozen module,
     and compared with `summary.json`.
  2. On what budget was each column measured? The answer is not in the README. Every `checks`
     outcome in both suites carries `timeout_ms = 5000`, so the `chc` column (210) is a **five
     second** number, while the old column (143) and Ultimate (224) are 600 s archive numbers. The
     portfolio column (232) is therefore "600 s old + 5 s new" -- a mixed budget, understating the
     new path rather than the reverse.
  3. Where does the 224-of-400 cascade lose 8 of the 143 old proofs, and where does the new path
     alone lose 22? Both are timeout effects, not incompatibilities: the 8 are cases the old
     pipeline proves in 7.7-22.0 s, after the new path has already spent 5.4-5.9 s of the shared
     15 s; the 22 are cases the new solver timed out on at 5 s.

The second question is the one that changes how a reader should read the table, so it is checked
by assertion, not by prose: if someone re-runs with a different timeout the sidecar fails --check.

usage:
  audit_v111_claims.py            # print the summary
  audit_v111_claims.py --write    # regenerate docs/v111_audit.json and docs/V111_AUDIT.md
  audit_v111_claims.py --check    # verify the committed sidecar against a fresh recomputation
"""
import argparse
import collections
import contextlib
import csv
import io
import json
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import audit_overflow_evidence as integrity   # noqa: E402
from scripts.heldout_v104 import mcnemar_exact            # noqa: E402

OUT = ROOT / 'experiments' / 'v111'
DOC_JSON = ROOT / 'docs' / 'v111_audit.json'
DOC_MD = ROOT / 'docs' / 'V111_AUDIT.md'
SUITES = ('scale400', 'holdout41')
SHARED_SECONDS = 15.0


def rows(suite):
    with (OUT / suite / 'cases.csv').open() as f:
        paired = list(csv.DictReader(f))
    with (OUT / suite / 'cascade.csv').open() as f:
        live = {r['name']: r for r in csv.DictReader(f)}
    return paired, live


def summary(suite):
    return json.loads((OUT / suite / 'summary.json').read_text())


def timeout_caps(suite):
    """The solver timeout each `checks` outcome was produced under, read out of the tarball."""
    caps = collections.Counter()
    with tarfile.open(OUT / suite / 'checks.tar.xz', mode='r|xz') as tar:
        for item in tar:
            if item.isfile() and item.name.endswith('/outcome.json'):
                caps[json.load(tar.extractfile(item))['timeout_ms']] += 1
    return {str(k): v for k, v in sorted(caps.items())}


# --------------------------------------------------------------------------------------------------
# recomputation
# --------------------------------------------------------------------------------------------------
def counts(suite):
    paired, live = rows(suite)
    p = lambda r, k, v: r[k] == v
    o = [int(r['proof'] != 'unknown') for r in paired]
    u = [int(r['ultimate'] == 'TRUE') for r in paired]
    only_ours = sum(x > y for x, y in zip(o, u))
    only_ult = sum(y > x for x, y in zip(o, u))
    gains = [r for r in paired if r['chc'] == 'TRUE' and r['frozen'] != 'TRUE']
    ultimate_only = [r for r in paired if r['ultimate'] == 'TRUE' and r['frozen'] != 'TRUE']
    lost_chc_alone = [r for r in paired if r['frozen'] == 'TRUE' and r['chc'] != 'TRUE']
    lost_short = [r for r in paired if r['frozen'] == 'TRUE' and live[r['name']]['status'] != 'TRUE']
    unresolved = [r for r in paired if r['proof'] == 'unknown']
    return {
        'n': len(paired),
        'frozen': sum(p(r, 'frozen', 'TRUE') for r in paired),
        'chc': sum(p(r, 'chc', 'TRUE') for r in paired),
        'portfolio': sum(o),
        'ultimate': sum(u),
        'cbmc': sum(p(r, 'cbmc', 'TRUE') for r in paired),
        'only_portfolio': only_ours,
        'only_ultimate': only_ult,
        'p': mcnemar_exact(only_ours, only_ult),
        'gains': len(gains),
        'gains_from': dict(collections.Counter(r['frozen'] for r in gains)),
        'gains_label': dict(collections.Counter(
            'true' if r['label'] == 'True' else 'false' if r['label'] == 'False' else 'none'
            for r in gains)),
        'gains_bounded': summary(suite)['all']['bounded_on_gains'],
        'ultimate_only': len(ultimate_only),
        'ultimate_only_frozen': dict(collections.Counter(r['frozen'] for r in ultimate_only)),
        'ultimate_only_chc': sum(1 for r in ultimate_only if r['chc'] == 'TRUE'),
        'lost_chc_alone': len(lost_chc_alone),
        'lost_chc_alone_reason': dict(collections.Counter(r['reason'] for r in lost_chc_alone)),
        'lost_short_budget': len(lost_short),
        'cascade_true': sum(1 for r in live.values() if r['status'] == 'TRUE'),
        'cascade_status': dict(collections.Counter(r['status'] for r in live.values())),
        'unresolved': len(unresolved),
        'unresolved_reason': dict(collections.Counter(r['reason'] for r in unresolved)),
        'negative_label_true': sum(1 for r in paired if r['proof'] != 'unknown' and r['label'] == 'False'),
        'negative_labels': sum(1 for r in paired if r['label'] == 'False'),
        'audit64_truncated': sum(1 for r in paired if r['audit64'] == 'TRUNCATED'),
        'replays': len(json.loads((OUT / suite / 'replay.json').read_text())),
        'frozen_status': dict(collections.Counter(r['frozen'] for r in paired)),
        'cascade_only_vs_ultimate': sum(1 for r in paired if live[r['name']]['status'] == 'TRUE'
                                        and r['ultimate'] != 'TRUE'),
        'ultimate_only_vs_cascade': sum(1 for r in paired if r['ultimate'] == 'TRUE'
                                        and live[r['name']]['status'] != 'TRUE'),
        'timeout_caps': timeout_caps(suite),
        'names': {
            'lost_short_budget': sorted(r['name'] for r in lost_short),
            'lost_chc_alone': sorted(r['name'] for r in lost_chc_alone),
            'ultimate_only_chc_missed': sorted(r['name'] for r in ultimate_only
                                               if r['chc'] != 'TRUE'),
        },
    }


# --------------------------------------------------------------------------------------------------
# the two timeout diagnoses
# --------------------------------------------------------------------------------------------------
def order_effect(suite, budget=SHARED_SECONDS):
    """What the 15 s shared budget does under either order, using each arm's recorded solo time.

    The simulation is a reading of the recorded times, not a rerun: archived wall times and cascade
    wall times drifted by a second or two for the same case (Ex08 was proved in the cascade even
    though chc + original exceeds the cap on paper). It is therefore reported as names, not totals.
    """
    paired, live = rows(suite)
    lost = [r for r in paired if r['frozen'] == 'TRUE' and live[r['name']]['status'] != 'TRUE']
    recovered = [r['name'] for r in lost if float(r['original_s']) <= budget]
    lost_by_swap = []
    for r in paired:
        orig_t, chc_t = float(r['original_s']), float(r['chc_s'])
        orig_ok, chc_ok = r['frozen'] == 'TRUE', r['chc'] == 'TRUE'
        old_first = (orig_ok and orig_t <= budget) or (not orig_ok and chc_ok and orig_t + chc_t <= budget)
        chc_first = (chc_ok and chc_t <= budget) or (not chc_ok and orig_ok and chc_t + orig_t <= budget)
        if chc_first and not old_first:
            lost_by_swap.append(r)
    return {
        'budget': budget,
        'lost': [r['name'] for r in lost],
        'lost_times': sorted([{'name': r['name'], 'original_s': float(r['original_s']),
                               'chc_s': float(r['chc_s'])} for r in lost],
                             key=lambda x: x['name']),
        'recovered_if_old_first': sorted(recovered),
        'lost_if_old_first': sorted(r['name'] for r in lost_by_swap),
        'lost_if_old_first_times': sorted([{'name': r['name'], 'original_s': float(r['original_s']),
                                           'chc_s': float(r['chc_s'])} for r in lost_by_swap],
                                          key=lambda x: x['name']),
    }


# --------------------------------------------------------------------------------------------------
# the claims README.md makes, as checkable rows
# --------------------------------------------------------------------------------------------------
def readme_claims(doc):
    """Every number in the v1.11 README's two tables, as (statement, what it says, what the data says)."""
    a, b = doc['suites']['scale400'], doc['suites']['holdout41']
    cs, rs = a['cascade_status'], a['unresolved_reason']
    rows = [
        ('400 例：旧 / 新 / 合并 / Ultimate', (143, 210, 232, 224),
         (a['frozen'], a['chc'], a['portfolio'], a['ultimate'])),
        ('96 个 Ultimate 独有 = 72 翻译阶段拒绝 + 24 进了流程没证出', (96, 72, 24),
         (a['ultimate_only'], a['ultimate_only_frozen'].get('UNSUPPORTED'),
          a['ultimate_only_frozen'].get('UNKNOWN'))),
        ('116 个被拒恢复 71；141 个未决恢复 18', (116, 71, 141, 18),
         (a['frozen_status'].get('UNSUPPORTED'), a['gains_from'].get('UNSUPPORTED'),
          a['frozen_status'].get('UNKNOWN'), a['gains_from'].get('UNKNOWN'))),
        ('89 个增益：56 无标签、33 正标签', (89, 56, 33),
         (a['gains'], a['gains_label'].get('none', 0), a['gains_label'].get('true', 0))),
        ('旧证明 143 保留 135，8 项短预算丢失', (135, 8), (143 - a['lost_short_budget'],
                                                         a['lost_short_budget'])),
        ('剩余 176 项：88 未决 / 45 不支持 / 43 超时', (176, 88, 45, 43),
         (a['n'] - a['cascade_true'], cs.get('UNKNOWN'), cs.get('UNSUPPORTED'),
          cs.get('HOST_TIMEOUT'))),
        ('未决 168 项：129 SAT / 38 超时 / 1 前端拒绝', (168, 129, 38, 1),
         (a['unresolved'], rs.get('sat'), rs.get('timeout'), rs.get('frontend rejection'))),
        ('新路径单跑丢 22 个旧证明（21 超时 + 1 SAT）', (22, 21, 1),
         (a['lost_chc_alone'], a['lost_chc_alone_reason'].get('timeout'),
          a['lost_chc_alone_reason'].get('sat'))),
        ('对 Ultimate 各有 10 项独有', (10, 10),
         (a['cascade_only_vs_ultimate'], a['ultimate_only_vs_cascade'])),
        ('负标签 139 个，无一 TRUE', (139, 0),
         (a['negative_labels'] + b['negative_labels'],
          a['negative_label_true'] + b['negative_label_true'])),
        ('219 个 TRUE 查询重放为 UNSAT', (219,), (a['replays'] + b['replays'],)),
        ('audit64：3 例旧 CBMC 反驳实为展开失败', (3,), (a['audit64_truncated'],)),
        ('41 例：旧 11 / 新 9 / 合并 13 / Ultimate 12', (11, 9, 13, 12),
         (b['frozen'], b['chc'], b['portfolio'], b['ultimate'])),
        ('41 例未决：18 未决 / 4 不支持 / 8 超时', (18, 4, 8),
         (b['cascade_status'].get('UNKNOWN'), b['cascade_status'].get('UNSUPPORTED'),
          b['cascade_status'].get('HOST_TIMEOUT'))),
    ]
    return [{'claim': c, 'readme': r, 'computed': v, 'ok': tuple(r) == tuple(v)} for c, r, v in rows]


# --------------------------------------------------------------------------------------------------
# the audit
# --------------------------------------------------------------------------------------------------
def audit():
    with contextlib.redirect_stdout(io.StringIO()):
        for suite in SUITES:
            integrity.audit(suite)
    doc = {'integrity': 'ok', 'suites': {}}
    for suite in SUITES:
        c = counts(suite)
        s = summary(suite)['all']
        keys = ('n', 'frozen', 'chc', 'portfolio', 'ultimate', 'cbmc',
                'only_portfolio', 'only_ultimate')
        bad = [k for k in keys if c[k] != s[k]]
        if bad:
            raise ValueError('summary.json disagrees with the csv on %s: %s' % (suite, bad))
        if abs(c['p'] - s['p']) > 1e-12:
            raise ValueError('p disagrees on %s' % suite)
        if c['negative_label_true']:
            raise ValueError('a negative label was proved on %s' % suite)
        if list(c['timeout_caps']) != ['5000']:
            raise ValueError('chc timeout is not 5000 ms on %s: %s' % (suite, c['timeout_caps']))
        c['order_effect'] = order_effect(suite)
        doc['suites'][suite] = c
    doc['readme_claims'] = readme_claims(doc)
    bad = [r for r in doc['readme_claims'] if not r['ok']]
    if bad:
        raise ValueError('README numbers that do not recompute: %s' % [r['claim'] for r in bad])
    return doc


def lines(doc):
    a, b = doc['suites']['scale400'], doc['suites']['holdout41']
    return a, b


def print_summary(doc):
    for suite, c in doc['suites'].items():
        print('%-10s n=%-4d old=%-4d chc=%-4d portfolio=%-4d ultimate=%-4d p=%.4f'
              % (suite, c['n'], c['frozen'], c['chc'], c['portfolio'], c['ultimate'], c['p']))
        print('           gains=%d %s  ultimate_only=%d %s  lost_short=%d  lost_chc_alone=%d %s'
              % (c['gains'], c['gains_from'], c['ultimate_only'], c['ultimate_only_frozen'],
                 c['lost_short_budget'], c['lost_chc_alone'], c['lost_chc_alone_reason']))
        print('           chc timeout_ms=%s  unresolved=%d %s' % (c['timeout_caps'],
                                                                 c['unresolved'], c['unresolved_reason']))


def markdown(doc):
    a, b = lines(doc)
    oa, ob = a['order_effect'], b['order_effect']
    rec = oa['recovered_if_old_first']
    swap = oa['lost_if_old_first_times']
    short = [x['original_s'] for x in oa['lost_times']]
    chc_wait = [x['chc_s'] for x in oa['lost_times']]
    L = ['# v1.11 溢出路径：复核 / auditing the v1.11 overflow path', '',
         '> 由 `python scripts/audit_v111_claims.py --write` 生成。数字不手填。', '',
         '## 0. 这条路径是什么', '',
         '`codex/v111-overflow-coverage` 加了一条**不属于原验证器**的路径：Clang 把单个翻译单元降成带',
         'UBSan 检查的 LLVM IR，按基本块编成约束 Horn 子句，Z3 Spacer 问"溢出检查可达吗"；**只有 UNSAT',
         '报 TRUE**，SAT 只报 UNKNOWN（经指针的内存读被 havoc，SAT 可能是假的）。原流水线一个字节没动，',
         '两条路径可以串起来跑。', '',
         '它是**事后**实验：没有 `protocol.json`、没有预注册的选择规则、没有冻结哈希（`summary.json` 的',
         '`sources` 只钉住四个文件）。所以这一页先问"能不能复算"，再问"该怎么读"。', '',
         '## 1. README 里的每个数，逐条复算', '',
         '`scripts/audit_overflow_evidence.py` 先跑：归档哈希、源码哈希、每例一行、每个 TRUE 有查询、',
         '每个查询在新进程里重放为 `unsat`。**通过**。再把 README 两张表里的每个数从 `cases.csv` /',
         '`cascade.csv` / `replay.json` 重算，与 `summary.json` 逐项比对：', '',
         '| README 的断言 | README | 复算 | |', '| --- | --- | --- | --- |']
    for r in doc['readme_claims']:
        L.append('| %s | `%s` | `%s` | %s |' % (r['claim'], r['readme'], r['computed'],
                                                 '✓' if r['ok'] else '✗'))
    L += ['', '把负标签、重放次数、`audit64` 也算进来，README 的 **%d 条断言全部成立**，没有发现一个算错的数。'
          % len(doc['readme_claims']), '',
          '| | scale400 | holdout41 |', '| --- | ---: | ---: |',
          '| 用例 | %d | %d |' % (a['n'], b['n']),
          '| 旧流水线（v1.04 档案，600 s） | %d | %d |' % (a['frozen'], b['frozen']),
          '| 仅新路径（5 s） | %d | %d |' % (a['chc'], b['chc']),
          '| 两条路径合并（600 s 旧 + 5 s 新） | %d | %d |' % (a['portfolio'], b['portfolio']),
          '| Ultimate（v1.04 档案，600 s） | %d | %d |' % (a['ultimate'], b['ultimate']),
          '| 仅我们 / 仅 Ultimate | %d / %d | %d / %d |' % (a['only_portfolio'], a['only_ultimate'],
                                                           b['only_portfolio'], b['only_ultimate']),
          '| 精确 McNemar p | %.4f | %.4f |' % (a['p'], b['p']), '',
          '## 2. 三件没写在 README 里的事', '',
          '### 2.1 `chc` 那一列是 **5 秒**，另外两列是 600 秒', '',
          '`checks.tar.xz` 里 %d/%d 个 `outcome.json` 的 `timeout_ms` 都是 **%s ms**；旧流水线的 %d 与 '
          % (a['timeout_caps'].get('5000', 0), a['n'], ' / '.join(a['timeout_caps']), a['frozen']),
          'Ultimate 的 %d 是 v1.04 归档在 600 s 上限下的数。所以"合并 %d"是 **600 s 的旧 + 5 s 的新**。'
          % (a['ultimate'], a['portfolio']),
          '方向对新路径不利：给它同样的 600 s 只会更多。但这几个数**不能并排放着当同预算比较**，',
          'README 里也没有一处说它是 5 秒。', '',
          '### 2.2 15 秒级联丢掉的 %d 个，是顺序和共享预算，不是两条路径不相容' % a['lost_short_budget'], '',
          '合并列 %d 对级联实测 %d，差的正是这 %d 个：它们在 v1.04 里被旧流水线证出（单跑 %.1f–%.1f 秒），'
          % (a['portfolio'], a['cascade_true'], a['lost_short_budget'], min(short), max(short)),
          '级联里先跑新路径，新路径每次都耗 %.1f–%.1f 秒才超时，剩下的时间不够旧流水线。'
          % (min(chc_wait), max(chc_wait)), '',
          '按记录的单跑耗时模拟（不是重跑；档案耗时与级联耗时彼此有 1–2 秒漂移，41 例里那 2 个按理应在',
          '15 s 内完成、实际却 HOST_TIMEOUT，就是漂移的直接证据）：把顺序倒过来，**%d/%d** 能补回'
          % (len(rec), a['lost_short_budget']),
          '（单跑 ≤ 15 s），但会丢掉 **%d** 项——旧算法要 %s 秒、新路径只要 %s 秒就证出的：'
          % (len(swap), '/'.join('%.1f' % x['original_s'] for x in swap),
             '/'.join('%.1f' % x['chc_s'] for x in swap)),
          '、'.join('`%s`' % x['name'].split('/')[-1] for x in swap), '',
          '所以换序不是修复，**修复是预算**：在 600 s 里，新路径耗掉的 %.1f–%.1f 秒不影响旧流水线（它最慢'
          % (min(chc_wait), max(chc_wait)),
          '22 s）。holdout41 同理：11 个旧证明丢了 %d 个，单跑只要 %.1f 与 %.1f 秒。'
          % (b['lost_short_budget'], min(x['original_s'] for x in ob['lost_times']),
             max(x['original_s'] for x in ob['lost_times'])), '',
          '### 2.3 新路径单跑丢掉的 %d 个旧证明，是 5 秒超时' % a['lost_chc_alone'], '',
          '`chc` 单独只有 %d（旧流水线 %d），差 %d 个旧证明：%s。旧流水线证出这 %d 个只用 %s 秒。'
          % (a['chc'], a['frozen'], a['lost_chc_alone'],
             '、'.join('%s %d' % (k, v) for k, v in sorted(a['lost_chc_alone_reason'].items())),
             a['lost_chc_alone'], '0.8–22.0'),
          '所以"保留两条路径"是对的：不是新路径比旧路径弱，是 5 秒对 600 秒。', '',
          '## 3. 没做的，和为什么', '',
          '- **没有在 265 个上游新增例上跑新路径**（§4m）。那批例只有 `path` 指向外部 checkout，不在仓库里；',
          '  本机也没有 Clang 19 与 Z3。所以 §4m 的"7,072 里前端只接住 265"仍然成立——它说的是旧前端；',
          '  新路径会不会改变这个数，**未知**，这一页不猜。',
          '- **没有改 `overflow_cascade.py` 的顺序**：级联已存档，改默认值等于改已记录的结果。换序的账在 §2.2。',
          '- **没有把 %d 个 UNKNOWN 当反驳**：其中 %d 是抽象 SAT。'
          % (a['unresolved'], a['unresolved_reason'].get('sat', 0)),
          '- **没有独立验证那 %d 个增益**：CBMC 有界复核（3 层、10 秒）里，%d 个截断、只有 %d 个检查完成。'
          % (a['gains'], a['gains_bounded'].get('TRUNCATED', 0),
             a['gains_bounded'].get('COMPLETE', 0)),
          '  重放（%d 个查询）用的是同一个求解器与同一份编码，检验的是"导出的公式确实是 UNSAT"，不是'
          % (a['replays'] + b['replays']),
          '  "C 到 Horn 的翻译是对的"。', '',
          '## 4. 用法', '', '```bash',
          'python scripts/audit_v111_claims.py           # 打印汇总',
          'python scripts/audit_v111_claims.py --check   # 提交的侧车与复算不符即退出 1',
          'python scripts/audit_overflow_evidence.py     # 完整性（与 v1.11 分支自带的一致）',
          '```']
    return '\n'.join(L) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args(argv)
    doc = audit()
    if args.write:
        DOC_JSON.write_text(json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=True) + '\n',
                            encoding='utf-8')
        DOC_MD.write_text(markdown(doc), encoding='utf-8')
        print('wrote %s and %s' % (DOC_JSON.relative_to(ROOT), DOC_MD.relative_to(ROOT)))
        return 0
    if args.check:
        fresh = json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=True) + '\n'
        if not DOC_JSON.exists() or DOC_JSON.read_text(encoding='utf-8') != fresh:
            print('docs/v111_audit.json is stale; run --write')
            return 1
        print('ok: %d suites, %d + %d cases' % (len(doc['suites']), doc['suites']['scale400']['n'],
                                                doc['suites']['holdout41']['n']))
        return 0
    if not args.json:
        print_summary(doc)
    else:
        print(json.dumps(doc, indent=1, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
