"""
The test helpers themselves: the random source draws the sequence its siblings draw, so the random
patterns are theirs, and the small stack is small enough to fail a recursive walk.
"""

import sys

import pytest

from tests.helpers import Random, on_a_small_stack


def test_random_draws_the_mulberry32_sequence() -> None:
    # Computed by the TypeScript suite's own helper under Node for seed 9485.
    rnd = Random(9485)
    drawn = [round(rnd.next() * 0x100000000) for _ in range(6)]
    assert drawn == [477124106, 4101692280, 602717440, 648294827, 3914934658, 75028886]


def test_random_draws_integers_and_booleans_from_the_same_sequence() -> None:
    rnd = Random(9485)
    assert [rnd.next_int(1000) for _ in range(8)] == [111, 954, 140, 150, 911, 17, 533, 474]
    assert [rnd.next_boolean() for _ in range(8)] == [
        False,
        True,
        False,
        False,
        False,
        False,
        True,
        True,
    ]


def _recurse(remaining: int) -> int:
    return 0 if remaining == 0 else 1 + _recurse(remaining - 1)


def test_a_small_stack_fails_a_recursion_200_deep() -> None:
    def task() -> None:
        _recurse(200)

    limit = sys.getrecursionlimit()
    with pytest.raises(RecursionError):
        on_a_small_stack(task)
    assert sys.getrecursionlimit() == limit
    assert _recurse(200) == 200


def test_a_small_stack_runs_a_shallow_task() -> None:
    reached: list[int] = []
    on_a_small_stack(lambda: reached.append(_recurse(32)))
    assert reached == [32]
