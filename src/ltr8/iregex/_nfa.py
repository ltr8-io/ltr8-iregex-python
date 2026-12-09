"""
A ``RegexNode`` tree compiled to a Thompson NFA as a flat program. ``_pike`` simulates it as a set
of active threads advanced in lockstep over the input, so matching is O(input × program) with no
backtracking and hence no catastrophic-backtracking (ReDoS) blow-up. This is the payoff of
I-Regexp being a true regular language (no back-references or lookaround): a pattern like
``(a+)+b`` that hangs a backtracking engine runs in linear time here.

A bounded quantifier is compiled by copying its atom, so a program's size is judged from the tree
before it is built (``size_of``), and a pattern over ``MAX_INSTRUCTIONS`` is refused as a syntax
error at the construct that crosses the limit. The size judged and the builder must count alike,
which ``compile_nfa`` checks.

Nothing here recurses over the pattern: sizing, finding the crossing and building each walk the
tree on a stack of their own, so compiling takes the same call stack however the pattern nests.
A node is remembered by its ``id``, its generated ``__hash__`` being a recursion over its children.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from ._category import GeneralCategorySource
from ._code_point_set import CodePointTest, code_point_set_of
from ._errors import IRegexSyntaxError
from ._parse import (
    Alternation,
    AnyChar,
    CategoryEscape,
    CharClass,
    Group,
    Literal,
    RegexNode,
    Repeat,
    Sequence,
)

CONSUME = 0
"""Advances one input character if its test holds, to the next instruction."""
SPLIT = 1
"""An epsilon transition to either of two instructions."""
JUMP = 2
"""An unconditional epsilon transition."""
MATCH = 3
"""Accepts; the last instruction of every program, and the only one of its kind."""

MAX_INSTRUCTIONS = 200_000
"""Counts every instruction, the final ``MATCH`` included."""

_TOO_LARGE = "pattern expands to too many states to compile"


@dataclass(frozen=True, slots=True)
class NfaProgram:
    """A program as four columns, indexed by instruction."""

    op: tuple[int, ...]
    """One opcode an instruction: ``CONSUME``, ``SPLIT``, ``JUMP`` or ``MATCH``."""
    consume: tuple[CodePointTest | None, ...]
    """The test of a ``CONSUME``; ``None`` at every other instruction."""
    x: tuple[int, ...]
    """The target of a ``JUMP``, the first of a ``SPLIT``; -1 elsewhere."""
    y: tuple[int, ...]
    """The second target of a ``SPLIT``; -1 elsewhere."""


_LINE_ENDS = frozenset("\n\r")


def _any_char(ch: str) -> bool:
    return ch not in _LINE_ENDS


def compile_nfa(
    tree: RegexNode, pattern: str, general_category: GeneralCategorySource
) -> NfaProgram:
    """
    Compiles ``tree`` (parsed from ``pattern``, kept only for the error this raises) to a program
    ending in a ``MATCH``, its ``\\p{..}`` judged by ``general_category``.

    Raises:
        IRegexSyntaxError: if the program would exceed ``MAX_INSTRUCTIONS``, at the position of
            the construct that crosses the limit.
    """
    size = size_of(tree) + 1
    if size > MAX_INSTRUCTIONS:
        raise IRegexSyntaxError(_TOO_LARGE, pattern, _crossing(tree, MAX_INSTRUCTIONS - 1))
    builder = _Builder(size, general_category)
    builder.build(tree)
    builder.emit(MATCH, None)
    built = len(builder.op)
    if built != size:
        raise AssertionError(
            f"built {built} instructions, sized {size}: the size judged and the builder disagree"
        )
    return NfaProgram(tuple(builder.op), tuple(builder.consume), tuple(builder.x), tuple(builder.y))


# ── Size, judged before construction ──────────────────────────────────────


def size_of(root: RegexNode, known: dict[int, int] | None = None) -> int:
    """
    The instructions the builder emits for ``root``, capped at ``MAX_INSTRUCTIONS + 1`` so that
    nested repeats do not build ever larger numbers, summed on a stack of its own.

    Only a refused pattern needs the size of any node but the root, for the crossing, so only then
    are sizes remembered: in ``known``, keyed by the ``id`` of the node.
    """
    if type(root) in _LEAVES:
        return 1
    if known is not None and id(root) in known:
        return known[id(root)]

    # An empty map stands in for no memory, so that a child is looked up the same way either way.
    remembered = {} if known is None else known
    sums = [_Sum(root)]
    while True:
        top = sums[-1]
        total = top.total
        # The children are summed in a loop of their own until one must be sized first.
        for child in top.children:
            if type(child) in _LEAVES:
                total += 1
            elif id(child) in remembered:
                total += remembered[id(child)]
            else:
                top.total = total
                sums.append(_Sum(child))
                break
        else:
            sums.pop()
            total = min(_size_from(top.node, total), MAX_INSTRUCTIONS + 1)
            if known is not None:
                known[id(top.node)] = total
            if not sums:
                return total
            sums[-1].total += total


_LEAVES = frozenset({Literal, AnyChar, CategoryEscape, CharClass})
"""The nodes that emit one instruction, and have no children."""


class _Sum:
    """A compound node being sized: its children still to sum, and the sum of the others."""

    __slots__ = ("children", "node", "total")

    def __init__(self, node: RegexNode) -> None:
        self.node = node
        self.children = iter(_children_of(node))
        self.total = 0


def _children_of(node: RegexNode) -> tuple[RegexNode, ...]:
    match node:
        case Group():
            return (node.body,)
        case Sequence():
            return node.pieces
        case Alternation():
            return node.alternatives
        case Repeat():
            return (node.atom,)
        case _:
            return ()


def _size_from(node: RegexNode, total: int) -> int:
    """A compound node's size from the sum of its children's, uncapped."""
    match node:
        case Alternation():
            return total + 2 * (len(node.alternatives) - 1)
        case Repeat(min=minimum, max=None):
            return minimum * total + total + 2
        case Repeat(min=minimum, max=int(maximum)):
            return minimum * total + (maximum - minimum) * (total + 1)
        case _:
            return total


def _crossing(root: RegexNode, budget: int) -> int:
    """
    The position of the construct during whose emission the program passes ``budget``
    instructions, walking in the builder's order: the quantifier when the excess comes from a copy
    of its atom after the first or from its own ``SPLIT``s and ``JUMP``s, the ``|`` after a branch
    for that branch's ``SPLIT`` and ``JUMP``, and otherwise the atom or class itself. Requires
    ``size_of(root) > budget``, and so descends into one child at most at each node.
    """
    known: dict[int, int] = {}
    node = root
    while True:
        into: RegexNode | None = None
        match node:
            case Literal() | AnyChar() | CategoryEscape() | CharClass():
                return node.position
            case Group():
                into = node.body
            case Sequence():
                for piece in node.pieces:
                    size = size_of(piece, known)
                    if size > budget:
                        into = piece
                        break
                    budget -= size
            case Alternation():
                last = len(node.alternatives) - 1
                for i, branch in enumerate(node.alternatives):
                    # A branch but the last is preceded by its SPLIT and followed by its JUMP, both
                    # the '|' after it.
                    if i < last:
                        if budget == 0:
                            return node.bars[i]
                        budget -= 1
                    size = size_of(branch, known)
                    if size > budget:
                        into = branch
                        break
                    budget -= size
                    if i < last:
                        if budget == 0:
                            return node.bars[i]
                        budget -= 1
            case Repeat():
                # The first copy is the atom's own: a crossing inside it is the atom's. Every later
                # copy, and every SPLIT and JUMP, is the quantifier's.
                first = budget if node.min > 0 else budget - 1
                if first < 0 or size_of(node.atom, known) <= first:
                    return node.position
                into = node.atom
                budget = first
        if into is None:
            raise AssertionError(f"no construct crosses {budget}")
        node = into


# ── Thompson construction ─────────────────────────────────────────────────


class _Phase(IntEnum):
    """How far a repeat is emitted."""

    BEGIN = 0
    MIN_WALKED = 1
    TAIL = 2
    STAR_WALKED = 3
    STAR_END = 4
    OPTIONAL_WALKED = 5
    OPTIONAL_REST = 6


class _Step:
    """A node being emitted, its phase, and the instructions it patches later."""

    __slots__ = ("end", "jumps", "mark", "node", "phase", "start")

    def __init__(self, node: RegexNode) -> None:
        self.node = node
        self.phase = 0
        # An alternation's or a star's pending SPLIT, or the first SPLIT of a bounded repeat's
        # optional copies.
        self.mark = -1
        # A repeat's first copy of its atom, [start, end).
        self.start = -1
        self.end = -1
        # An alternation's JUMPs to its shared end, one a branch but the last.
        self.jumps: list[int] = []


class _Builder:
    """
    Emits into columns that grow to the size judged, walking the tree on a stack of its own. Each
    node is walked once: the first copy of a repeated atom is emitted by walking it and every later
    one is the first's instructions moved, which shares the first's tests and makes the work of a
    copy that of the instructions it adds.
    """

    __slots__ = ("capacity", "consume", "general_category", "op", "x", "y")

    def __init__(self, capacity: int, general_category: GeneralCategorySource) -> None:
        self.capacity = capacity
        self.general_category = general_category
        self.op: list[int] = []
        self.consume: list[CodePointTest | None] = []
        self.x: list[int] = []
        self.y: list[int] = []

    def emit(self, opcode: int, test: CodePointTest | None) -> int:
        at = len(self.op)
        if at == self.capacity:
            raise AssertionError("a program sized within the limit grew past it")
        self.op.append(opcode)
        self.consume.append(test)
        self.x.append(-1)
        self.y.append(-1)
        return at

    def build(self, root: RegexNode) -> None:
        steps: list[_Step] = []
        node: RegexNode | None = root
        while True:
            if node is not None:
                # A leaf is emitted at once, so that only a compound node takes a step.
                if type(node) in _LEAVES:
                    self.leaf(node)
                else:
                    steps.append(_Step(node))
            if not steps:
                return
            node = self.next(steps[-1])
            if node is None:
                steps.pop()

    def leaf(self, node: RegexNode) -> None:
        if isinstance(node, Literal):
            self.emit(CONSUME, chr(node.code_point).__eq__)
        elif isinstance(node, AnyChar):
            self.emit(CONSUME, _any_char)
        elif isinstance(node, CharClass | CategoryEscape):
            self.emit(CONSUME, code_point_set_of(node, self.general_category))
        else:
            raise AssertionError(f"a {type(node).__name__} is no leaf")

    def next(self, step: _Step) -> RegexNode | None:
        """
        Emits what ``step``'s compound node emits before its next child, and returns that child,
        or ``None`` when the node is done.
        """
        node = step.node
        match node:
            case Sequence():
                # The leaves of a sequence, its commonest pieces, are emitted without a step.
                pieces = node.pieces
                while step.phase < len(pieces):
                    piece = pieces[step.phase]
                    step.phase += 1
                    if type(piece) not in _LEAVES:
                        return piece
                    self.leaf(piece)
                return None
            case Group():
                step.phase += 1
                return node.body if step.phase == 1 else None
            case Alternation():
                return self.alternation(step, node.alternatives)
            case Repeat():
                return self.repeat(step, node)
            case _:
                raise AssertionError(f"no step for a {type(node).__name__}")

    def alternation(self, step: _Step, branches: tuple[RegexNode, ...]) -> RegexNode | None:
        """
        ``a|b|c``: each branch but the last guarded by a SPLIT, each branch jumping to a shared
        end. The phase is the number of branches begun.
        """
        last = len(branches) - 1
        if 0 < step.phase <= last:
            step.jumps.append(self.emit(JUMP, None))
            self.y[step.mark] = len(self.op)  # the "try the next branch" path
        if step.phase <= last:
            if step.phase < last:
                step.mark = self.emit(SPLIT, None)
                self.x[step.mark] = len(self.op)  # the branch starts next
            step.phase += 1
            return branches[step.phase - 1]
        end = len(self.op)
        for jump in step.jumps:
            self.x[jump] = end
        return None

    def repeat(self, step: _Step, rep: Repeat) -> RegexNode | None:
        """
        ``min`` copies of the atom, then for ``atom*`` ``L: split BODY, END; BODY: <atom>; jmp L;
        END:`` or for ``{n,m}`` ``m - n`` optional copies, each behind a SPLIT skipping to a shared
        end. The atom is walked for its first copy, wherever that falls, and every other copy is
        the first's instructions moved.
        """
        while True:
            match step.phase:
                case _Phase.BEGIN:
                    if rep.min > 0:
                        step.start = len(self.op)
                        step.phase = _Phase.MIN_WALKED
                        return rep.atom
                    step.phase = _Phase.TAIL
                case _Phase.MIN_WALKED:
                    step.end = len(self.op)
                    self.copy(step, rep.min - 1, guarded=False)
                    step.phase = _Phase.TAIL
                case _Phase.TAIL:
                    if rep.max == rep.min:
                        return None
                    step.mark = self.emit(SPLIT, None)
                    self.x[step.mark] = len(self.op)
                    star = rep.max is None
                    if step.start < 0:
                        step.start = len(self.op)
                        step.phase = _Phase.STAR_WALKED if star else _Phase.OPTIONAL_WALKED
                        return rep.atom
                    self.copy(step, 1, guarded=False)
                    step.phase = _Phase.STAR_END if star else _Phase.OPTIONAL_REST
                case _Phase.STAR_WALKED:
                    step.end = len(self.op)
                    step.phase = _Phase.STAR_END
                case _Phase.OPTIONAL_WALKED:
                    step.end = len(self.op)
                    step.phase = _Phase.OPTIONAL_REST
                case _Phase.STAR_END:
                    jump = self.emit(JUMP, None)
                    self.x[jump] = step.mark
                    self.y[step.mark] = len(self.op)
                    return None
                case _Phase.OPTIONAL_REST:
                    if rep.max is None:
                        raise AssertionError("an unbounded repeat has no optional copies")
                    self.copy(step, rep.max - rep.min - 1, guarded=True)
                    # Every copy is as long as the first, so the SPLITs stand at a fixed stride.
                    end = len(self.op)
                    y = self.y
                    for split in range(step.mark, end, step.end - step.start + 1):
                        y[split] = end
                    return None
                case phase:
                    raise AssertionError(f"no phase {phase}")

    def copy(self, step: _Step, count: int, *, guarded: bool) -> None:
        """
        Emits ``count`` copies of the instructions of the first copy of ``step``'s atom, each after
        a SPLIT to it when ``guarded``. The atom's jumps all land within it or just past its end,
        so moving a copy is adding the distance moved, and the copies are made together as one
        unit repeated: a SPLIT, whose second target the caller patches, and the atom.
        """
        start = step.start
        end = step.end
        # An unguarded copy of an atom that compiles to nothing adds nothing, however many there
        # are. A guarded copy still adds its SPLIT, and the SPLIT before an unguarded optional copy
        # is the caller's.
        if count <= 0 or (end == start and not guarded):
            return
        base = len(self.op)
        lead = 1 if guarded else 0
        stride = end - start + lead
        if base + stride * count > self.capacity:
            raise AssertionError("a program sized within the limit grew past it")

        op = self.op
        consume = self.consume
        x = self.x
        y = self.y
        # The unit's targets relative to its own first instruction, -1 where there is none.
        shift = lead - start
        unit_x = [-1 if t < 0 else t + shift for t in x[start:end]]
        unit_y = [-1 if t < 0 else t + shift for t in y[start:end]]
        unit_op = op[start:end]
        unit_consume = consume[start:end]
        if guarded:
            unit_op.insert(0, SPLIT)
            unit_consume.insert(0, None)
            unit_x.insert(0, 1)
            unit_y.insert(0, -1)

        op.extend(unit_op * count)
        consume.extend(unit_consume * count)
        bases = range(base, base + stride * count, stride)
        x.extend([-1 if t < 0 else at + t for at in bases for t in unit_x])
        y.extend([-1 if t < 0 else at + t for at in bases for t in unit_y])
