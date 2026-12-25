import pytest

pytest.importorskip('psutil')
pytest.importorskip('yaml')
from scripts.overflow_portfolio import combine
from scripts.overflow_refute import classify


def arm(status, seconds, stop=None):
    return dict(status=status, wall_seconds=seconds, exit_code=0, stop_reason=stop)


def test_original_first_and_shared_cap():
    assert combine(arm('TRUE', 20), arm('TRUE', 1), 20) == 'original'
    assert combine(arm('UNKNOWN', 19), arm('TRUE', 1), 20) == 'chc'
    assert combine(arm('UNSUPPORTED', 19), arm('TRUE', 1.01), 20) == 'unknown'
    assert combine(arm('UNKNOWN', 1), arm('TRUE', 1, 'MEMORY_LIMIT'), 20) == 'unknown'


def test_recursion_is_truncation():
    def failures(*names):
        return [{'result': [{'property': name, 'status': 'FAILURE'} for name in names]}]
    assert classify(failures('g.recursion'), 10) == 'TRUNCATED'
    assert classify(failures('main.unwind.0'), 10) == 'TRUNCATED'
    assert classify(failures('g.recursion', 'g.overflow.2'), 10) == 'COUNTEREXAMPLE'
    assert classify(failures('g.other'), 10) == 'UNKNOWN'
    assert classify([], 0) == 'UNKNOWN'
