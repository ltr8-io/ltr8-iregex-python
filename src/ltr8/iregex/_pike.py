"""
Matching a program ``_nfa`` compiled: a set of active threads advanced in lockstep over the input,
so a match is linear in ``len(text) × program size`` with no backtracking, and hence no
catastrophic blow-up (ReDoS) on an adversarial pattern: ``(a+)+b`` runs in linear time.

Matching is full-match (RFC 9485 §3's XSD Boolean semantics): the whole of the input must be
consumed reaching the accepting instruction, never "does some prefix or substring match". A
``str`` is a sequence of code points, so a supplementary-plane character is one step; RFC 9485
matches sequences of Unicode scalar values, so an input holding a lone surrogate matches no
pattern, and a category source is never asked about one. The surrogate is caught as the step
reaches it, so a source is asked about the characters before it just as it would be had the input
gone on.

A program is matched one of two ways, which must answer alike and ask each test the same
questions. A program of at most 256 stopping instructions and 1,024 instructions in all is matched
by sets of bits, its closures taken once when it is built; a larger one by thread lists
(``match_threads``), its closures taken as it runs. Neither keeps anything between calls, so a
category source may itself match from within a match.
"""

from __future__ import annotations

from collections.abc import Callable

from ._code_point_set import CodePointTest
from ._nfa import CONSUME, JUMP, MATCH, SPLIT, NfaProgram

_MAX_STOPPING = 256
"""The most stopping instructions matched as sets of bits."""
_MAX_PROGRAM = 1024
"""The longest program matched as sets of bits."""


def _never(_ch: str) -> bool:
    return False


def matcher_of(program: NfaProgram) -> Callable[[str], bool]:
    """The matcher of ``program``: by sets of bits where it is small enough, else thread lists."""
    return _bits_matcher(program) or _threads_matcher(program)


def match_threads(program: NfaProgram, text: str) -> bool:
    """
    Whether the whole of ``text`` matches ``program``, by thread lists: the way of matching that
    fits a program of any size.
    """
    return _threads_matcher(program)(text)


# ── Thread lists ──────────────────────────────────────────────────────────


class _Closures:
    """
    A program's epsilon instructions in the form a closure walks them. A closure is a walk of the
    epsilon instructions on a stack, each expanded at most once, listing the stopping instructions
    (``CONSUME`` and ``MATCH``) it reaches in the order it reaches them: a ``SPLIT``'s second target
    before its first, the first waiting on the stack. Neither the list nor the stack outgrows the
    program: an instruction joins a step's list at most once, and only a ``SPLIT`` first reached
    leaves the stack deeper than before, by one.
    """

    __slots__ = ("later", "next")

    def __init__(self, program: NfaProgram) -> None:
        # Where a closure goes on from an epsilon instruction (a JUMP's target, a SPLIT's second),
        # -1 at a stopping one; and what a SPLIT leaves on the stack (its first), -1 elsewhere.
        self.next = [
            y if op == SPLIT else x if op == JUMP else -1
            for op, x, y in zip(program.op, program.x, program.y, strict=True)
        ]
        self.later = [x if op == SPLIT else -1 for op, x in zip(program.op, program.x, strict=True)]

    def walk(self, start: int, seen: list[int], gen: int, into: list[int]) -> None:
        """
        Appends to ``into`` the stopping instructions the closure of ``start`` reaches that no
        closure of generation ``gen`` has reached, marking each instruction it expands in
        ``seen``.
        """
        next_ = self.next
        later = self.later
        stack: list[int] = []
        pc = start
        while True:
            while seen[pc] != gen:
                seen[pc] = gen
                follow = next_[pc]
                if follow < 0:
                    into.append(pc)
                    break
                if later[pc] >= 0:
                    stack.append(later[pc])
                pc = follow
            if not stack:
                return
            pc = stack.pop()


def _threads_matcher(program: NfaProgram) -> Callable[[str], bool]:
    closures = _Closures(program)
    tests: list[CodePointTest] = [_never if test is None else test for test in program.consume]

    def match(text: str) -> bool:
        # The columns as locals of this frame, which the inner loop reads fastest.
        next_ = closures.next
        later = closures.later
        tests_ = tests
        # The generation marks: an instruction is in a step's closure when its mark is the step's.
        seen = [0] * len(tests_)
        gen = 1
        current: list[int] = []
        closures.walk(0, seen, gen, current)
        for ch in text:
            if "\ud800" <= ch <= "\udfff":
                return False
            if not current:
                return False  # no live threads and input remains: cannot full-match
            gen += 1
            # The closures of the threads that pass, each in turn as `_Closures.walk` takes it: a
            # closure leaves the stack as it found it, so the next begins where it ends.
            stack = [pc + 1 for pc in current if tests_[pc](ch)]
            stack.reverse()
            push = stack.append
            pop = stack.pop
            current = []
            add = current.append
            while stack:
                pc = pop()
                while seen[pc] != gen:
                    seen[pc] = gen
                    follow = next_[pc]
                    if follow < 0:
                        add(pc)
                        break
                    alternative = later[pc]
                    if alternative >= 0:
                        push(alternative)
                    pc = follow
        # The accepting instruction, the last, is listed exactly when the last closure reached it.
        return seen[-1] == gen

    return match


# ── Sets of bits ──────────────────────────────────────────────────────────


def _bits_matcher(program: NfaProgram) -> Callable[[str], bool] | None:
    """
    ``program`` matched as sets of its stopping instructions, one bit each, with every epsilon
    closure taken once; ``None`` where it is too large to match that way. A step is a test of each
    live thread and the union of the closures of those that pass. It asks each test exactly what
    the thread lists would ask, the live threads being the same set.
    """
    op = program.op
    size = len(op)
    # Each closure is a walk of up to the whole program, so a long program of few stopping
    # instructions would make building cost their product.
    if size > _MAX_PROGRAM:
        return None
    bit_of = [0] * size
    stopping = 0
    for pc, opcode in enumerate(op):
        if opcode in (CONSUME, MATCH):
            if stopping == _MAX_STOPPING:
                return None
            bit_of[pc] = stopping
            stopping += 1

    closures = _Closures(program)
    seen = [0] * size
    reached: list[int] = []

    def closure(pc: int, gen: int) -> int:
        """The bits of the stopping instructions the closure of ``pc`` reaches."""
        reached.clear()
        closures.walk(pc, seen, gen, reached)
        bits = 0
        for stop in reached:
            bits |= 1 << bit_of[stop]
        return bits

    tests: list[CodePointTest] = [_never] * stopping
    follow = [0] * stopping
    for pc, test in enumerate(program.consume):
        if test is not None:
            tests[bit_of[pc]] = test
            follow[bit_of[pc]] = closure(pc + 1, pc + 1)
    start = closure(0, size + 1)
    # The MATCH is the last instruction, so its bit is the highest; the rest pass under it.
    accept = 1 << bit_of[size - 1]
    tested = accept - 1

    def match(text: str) -> bool:
        current = start
        for ch in text:
            if "\ud800" <= ch <= "\udfff":
                return False
            if not current:
                return False
            following = 0
            live = current & tested
            while live:
                lowest = live & -live
                bit = lowest.bit_length() - 1
                if tests[bit](ch):
                    following |= follow[bit]
                live ^= lowest
            current = following
        return current & accept != 0

    return match
