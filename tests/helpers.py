import sys
import unicodedata
from collections.abc import Callable
from types import FrameType

import pytest

from ltr8.iregex import IRegex, IRegexLimitError, IRegexSyntaxError, parse_iregex
from ltr8.iregex._nfa import compile_nfa
from ltr8.iregex._parse import parse_tree
from ltr8.iregex._pike import matcher_of

_MASK = 0xFFFFFFFF


def longest(pattern: str) -> IRegex:
    """`pattern` parsed under the greatest `max_length` there is."""
    return parse_iregex(pattern, max_length=8_192)


def matcher_of_any(pattern: str) -> Callable[[str], bool]:
    """
    The match of `pattern` whatever its length, for a test that needs a pattern longer than any
    `max_length` admits.
    """
    return matcher_of(compile_nfa(parse_tree(pattern), unicodedata.category))


def refusal(
    pattern: str, read: Callable[[str], object] = parse_iregex
) -> IRegexSyntaxError | IRegexLimitError:
    """The syntax error or the limit error `read` makes of `pattern`; fails where it makes none."""
    try:
        read(pattern)
    except (IRegexSyntaxError, IRegexLimitError) as error:
        return error
    pytest.fail(f"expected {pattern[:80]!r} to be refused")


def _imul(a: int, b: int) -> int:
    return (a * b) & _MASK


class Random:
    """
    A deterministic source of pseudo-random numbers (mulberry32), so that a test over random
    patterns generates the same ones on every run and every host. Each step is kept to 32 unsigned
    bits, which makes the sequence for a seed mulberry32's own, the one the TypeScript port's tests
    draw from the same generator, so a seed names the same random patterns in both.
    """

    def __init__(self, seed: int) -> None:
        self._state = seed & _MASK

    def next(self) -> float:
        """A number in `[0, 1)`, a multiple of 2**-32."""
        self._state = (self._state + 0x6D2B79F5) & _MASK
        t = self._state
        t = _imul(t ^ (t >> 15), t | 1)
        t ^= (t + _imul(t ^ (t >> 7), t | 61)) & _MASK
        return (t ^ (t >> 14)) / 0x100000000

    def next_int(self, bound: int) -> int:
        """An integer in `[0, bound)`."""
        return int(self.next() * bound)

    def next_boolean(self) -> bool:
        return self.next() < 0.5


def on_a_small_stack(task: Callable[[], None]) -> None:
    """
    Runs `task` with the recursion limit 64 frames above the depth it is called at, so that a test
    of stack depth fails here with a `RecursionError` rather than passing on whatever limit the
    test runner leaves: a walk that recurses once per group of a 1,000-deep nest, or once per
    element of a long run, cannot finish in 64 frames.
    """
    depth = 0
    frame: FrameType | None = sys._getframe()
    while frame is not None:
        depth += 1
        frame = frame.f_back
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(depth + 64)
    try:
        task()
    finally:
        sys.setrecursionlimit(limit)
