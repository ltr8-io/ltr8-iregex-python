"""
The abstract syntax tree of a parsed I-Regexp pattern (RFC 9485), mirroring the RFC's own grammar
productions, and the parser that builds it. Nodes are immutable values with no matching behaviour
of their own: ``_nfa`` compiles them and ``_pike`` runs the result. The tree is the engine's own
and is published nowhere.

I-Regexp has no anchors (``^`` and ``$`` are ordinary literal characters, never assertions), no
capture, and no back-references, so there is no anchor, capture-group, or back-reference node.

A ``position`` is the code-point index in the pattern of the construct's first code point, held so
that ``_nfa`` can refuse the expansion limit at the construct that crosses it.

The generated ``__eq__``, ``__hash__`` and ``__repr__`` of a node recurse into its children, so
the engine never calls them: a tree may be as deep as the nesting limit allows, and deeper than
the interpreter's recursion limit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

from ._category import is_regex_category
from ._errors import IRegexSyntaxError, show_code_points


@dataclass(frozen=True, slots=True)
class Alternation:
    """
    ``a|b|c``: two or more alternative branches; a single branch is never wrapped in one. ``bars``
    holds the position of the ``|`` after each branch but the last.
    """

    alternatives: tuple[RegexNode, ...]
    bars: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Sequence:
    """A concatenation of pieces (a ``branch``); an empty sequence matches the empty string."""

    pieces: tuple[RegexNode, ...]


@dataclass(frozen=True, slots=True)
class Repeat:
    """
    A quantified atom (a ``piece``). ``min`` is the lower bound; a ``max`` of ``None`` means
    unbounded. ``*`` is ``(0, None)``, ``+`` is ``(1, None)``, ``?`` is ``(0, 1)``, ``{n}`` is
    ``(n, n)``, ``{n,}`` is ``(n, None)``, ``{n,m}`` is ``(n, m)``. ``position`` is the
    quantifier's.
    """

    atom: RegexNode
    min: int
    max: int | None
    position: int


@dataclass(frozen=True, slots=True)
class Group:
    """A parenthesised sub-expression ``( ... )``: grouping only, I-Regexp having no capture."""

    body: RegexNode


@dataclass(frozen=True, slots=True)
class AnyChar:
    """``.``: any single character except line feed (U+000A) and carriage return (U+000D)."""

    position: int


@dataclass(frozen=True, slots=True)
class Literal:
    """A single literal code point, a ``NormalChar`` or a ``SingleCharEsc``; also a class member."""

    code_point: int
    position: int


@dataclass(frozen=True, slots=True)
class CharClass:
    """``[...]`` or ``[^...]``: a character class, optionally negated, over one or more members."""

    negated: bool
    members: tuple[ClassMember, ...]
    position: int


@dataclass(frozen=True, slots=True)
class CategoryEscape:
    """
    ``\\p{Cat}`` or ``\\P{Cat}``: a Unicode general-category class (``complement`` for ``\\P``). A
    name the grammar does not admit is refused at parse time, never carried into this node. Also a
    class member.
    """

    category: str
    complement: bool
    position: int


@dataclass(frozen=True, slots=True)
class ClassRange:
    """``a-z`` inside a class: an inclusive code-point range, ``low <= high``; never a bare atom."""

    low: int
    high: int


RegexNode: TypeAlias = (
    Alternation | Sequence | Repeat | Group | AnyChar | Literal | CharClass | CategoryEscape
)
ClassMember: TypeAlias = Literal | ClassRange | CategoryEscape
"""A member of a ``CharClass``: a single ``Literal``, a ``ClassRange`` or a ``CategoryEscape``."""

MAX_NESTING = 1000
"""The deepest nesting of groups admitted."""

_CATEGORY_NAME_SHOWN = 16
"""The code points of an unknown category's name that its description quotes."""

# The characters RFC 9485's code-point ranges carve out. A surrogate is outside every range and is
# tested apart, being a range of its own.
_NOT_NORMAL = frozenset("()*+.?[\\]{|}")
"""The twelve metacharacters ``NormalChar`` leaves out."""
_NOT_CC_CHAR = frozenset("-[\\]")
"""What ``CCchar`` leaves out."""
_SINGLE_CHAR_ESC = {
    "n": "\n",
    "r": "\r",
    "t": "\t",
    **{meta: meta for meta in "()*+-.?[\\]^{|}"},
}
"""What a ``SingleCharEsc`` denotes, by the character after its ``\\``."""
_QUANTIFIER_START = frozenset("*+?{")
_DIGITS = frozenset("0123456789")


class _Level:
    """
    ``i-regexp = branch *( "|" branch )`` and ``branch = *piece``, as far as they are read: the
    whole pattern's, or a group's, opened at ``start``.
    """

    __slots__ = ("bars", "branches", "pieces", "start")

    def __init__(self, start: int) -> None:
        self.start = start
        self.branches: list[RegexNode] = []
        self.bars: list[int] = []
        self.pieces: list[RegexNode] = []

    def end_branch(self) -> None:
        pieces = self.pieces
        self.branches.append(pieces[0] if len(pieces) == 1 else Sequence(tuple(pieces)))
        self.pieces = []

    def close(self) -> RegexNode:
        self.end_branch()
        branches = self.branches
        if len(branches) == 1:
            return branches[0]
        return Alternation(tuple(branches), tuple(self.bars))


def parse_tree(pattern: str) -> RegexNode:
    """
    Parses ``pattern`` as I-Regexp (RFC 9485 §3), returning its ``RegexNode`` tree.

    A ``str`` is indexed by code point, so a supplementary-plane character is one atom. The
    grammar itself is the subset gate: anything the productions don't admit (``\\d``, ``\\w``,
    ``\\s``, character-class subtraction, capture and back-references, lookaround, Unicode blocks,
    non-greedy quantifiers) is an ``IRegexSyntaxError``, no separate rejection pass needed. Each
    refusal is reported at the first code point of the construct refused, which is why a
    production records where it starts before it advances. A fragment of the pattern a
    description quotes is shown as ``show_code_points`` makes it.

    The groups open are kept on a stack of their own rather than the call stack, so that a parse
    takes the same call stack however deeply the pattern nests; ``MAX_NESTING`` bounds that stack
    and the tree's depth.

    The ABNF productions quoted on the methods of the parser are from section 3 of RFC 9485, and
    carry its terms:

    Copyright (c) 2023 IETF Trust and the persons identified as authors of the code. All rights
    reserved.

    Redistribution and use in source and binary forms, with or without modification, is permitted
    pursuant to, and subject to the license terms contained in, the Revised BSD License set forth
    in Section 4.c of the IETF Trust's Legal Provisions Relating to IETF Documents
    (https://trustee.ietf.org/license-info).

    Raises:
        IRegexSyntaxError: if ``pattern`` is not valid I-Regexp, or nests groups deeper than
            ``MAX_NESTING``; ``position`` is a code-point index into ``pattern``.
    """
    return _Parser(pattern).i_regexp()


class _Parser:
    """
    A cursor over the pattern. The character at the cursor is read as ``''`` at the end, which no
    production admits and which is in none of the sets above.
    """

    __slots__ = ("end", "pattern", "pos")

    def __init__(self, pattern: str) -> None:
        self.pattern = pattern
        self.end = len(pattern)
        self.pos = 0

    # ── Cursor ─────────────────────────────────────────────────────────────

    def current(self) -> str:
        pos = self.pos
        return self.pattern[pos] if pos < self.end else ""

    def peek_next(self) -> str:
        """The character after the cursor's, or ``''`` past the end."""
        pos = self.pos + 1
        return self.pattern[pos] if pos < self.end else ""

    def expect(self, ch: str, start: int) -> None:
        """Consumes ``ch``, or refuses the construct begun at ``start`` that needed it."""
        if self.current() != ch:
            raise self.error(f"expected '{show_code_points(ch)}'", start)
        self.pos += 1

    def error(self, description: str, at: int | None = None) -> IRegexSyntaxError:
        return IRegexSyntaxError(description, self.pattern, self.pos if at is None else at)

    # ── Grammar productions ───────────────────────────────────────────────

    def i_regexp(self) -> RegexNode:
        """``i-regexp`` to the end of input, with the ``"(" i-regexp ")"`` of each group."""
        pattern = self.pattern
        end = self.end
        open_levels: list[_Level] = []
        level = _Level(-1)
        while self.pos < end:
            c = pattern[self.pos]
            if c == "|":
                level.end_branch()
                level.bars.append(self.pos)
                self.pos += 1
            elif c == ")":
                if not open_levels:
                    raise self.error("unexpected ')'")
                self.pos += 1
                group = Group(level.close())
                level = open_levels.pop()
                level.pieces.append(self.piece(group))
            elif c == "(":
                if len(open_levels) == MAX_NESTING:
                    raise self.error("groups are nested too deeply")
                open_levels.append(level)
                level = _Level(self.pos)
                self.pos += 1
            elif c not in _NOT_NORMAL and not "\ud800" <= c <= "\udfff":
                # The commonest piece, a lone character, read without a call.
                pos = self.pos
                self.pos = pos + 1
                level.pieces.append(self.piece(Literal(ord(c), pos)))
            else:
                level.pieces.append(self.piece(self.atom()))
        if open_levels:
            raise self.error("expected ')'", level.start)
        return level.close()

    def piece(self, atom: RegexNode) -> RegexNode:
        """``piece = atom [ quantifier ]``, the atom read."""
        start = self.pos
        if start < self.end and self.pattern[start] in _QUANTIFIER_START:
            minimum, maximum = self.quantifier()
            return Repeat(atom, minimum, maximum, start)
        return atom

    def atom(self) -> RegexNode:
        """``atom = NormalChar / charClass``; a group is read by ``i_regexp``."""
        start = self.pos
        c = self.pattern[start]
        if c not in _NOT_NORMAL and not "\ud800" <= c <= "\udfff":
            self.pos = start + 1
            return Literal(ord(c), start)
        if c == ".":
            self.pos = start + 1
            return AnyChar(start)
        if c == "\\":
            return self.escape()
        if c == "[":
            return self.char_class_expr()
        raise self.error(f"unexpected '{show_code_points(c)}' where an atom was expected")

    def escape(self) -> RegexNode:
        """``SingleCharEsc`` (a literal) or ``charClassEsc`` (``\\p`` or ``\\P``)."""
        start = self.pos
        self.pos += 1  # the backslash
        c = self.current()
        if not c:
            raise self.error("trailing '\\' escape", start)
        if c in ("p", "P"):
            return self.category_escape(start)
        return Literal(self.single_char_esc(start), start)

    def category_escape(self, start: int) -> CategoryEscape:
        """
        ``catEsc`` or ``complEsc``, ``\\p{Cat}`` or ``\\P{Cat}``, begun at ``start``; the
        cursor is on the ``p`` or ``P``.
        """
        complement = self.current() == "P"
        self.pos += 1
        self.expect("{", start)
        name_start = self.pos
        name_end = self.pattern.find("}", name_start)
        if name_end < 0:
            name_end = self.end
        self.pos = name_end
        self.expect("}", start)
        # Every name admitted is one or two code points, so a longer one is never copied whole.
        length = name_end - name_start
        name = self.pattern[name_start : name_start + min(length, _CATEGORY_NAME_SHOWN)]
        if length > 2 or not is_regex_category(name):
            shown = f"{name}..." if length > _CATEGORY_NAME_SHOWN else name
            letter = "P" if complement else "p"
            raise self.error(
                f"'\\{letter}{{{show_code_points(shown)}}}' is not a valid I-Regexp Unicode "
                "category",
                start,
            )
        return CategoryEscape(name, complement, start)

    def char_class_expr(self) -> CharClass:
        """``charClassExpr = "[" [ "^" ] ( "-" / CCE1 ) *CCE1 [ "-" ] "]"``"""
        pattern = self.pattern
        end = self.end
        start = self.pos
        self.pos += 1  # '['
        negated = self.current() == "^"
        if negated:
            self.pos += 1
        members: list[ClassMember] = []
        add = members.append
        while True:
            pos = self.pos
            # The commonest members, lone characters, read in a loop of their own.
            while pos < end:
                c = pattern[pos]
                if c in _NOT_CC_CHAR or "\ud800" <= c <= "\udfff":
                    break
                next_pos = pos + 1
                if next_pos < end and pattern[next_pos] == "-":
                    break
                add(Literal(ord(c), pos))
                pos = next_pos
            self.pos = pos
            if pos == end:
                raise self.error("unterminated character class", start)
            c = pattern[pos]
            after = pattern[pos + 1] if pos + 1 < end else ""
            if c == "]":
                if not members:
                    raise self.error("empty character class", start)
                break
            if c == "-" and not after:
                # Only a range or the closing ']' may follow a '-', so the class, not the '-', is
                # cut short.
                raise self.error("unterminated character class", start)
            if c == "-" and (not members or after == "]"):
                # A '-' is a literal only as the first member or immediately before the ']'.
                add(Literal(0x2D, pos))
                self.pos = pos + 1
            elif c == "\\" and after in ("p", "P"):
                self.pos = pos + 1  # '\'
                add(self.category_escape(pos))
            else:
                low = self.cc_char()
                after = self.peek_next()
                if self.current() == "-" and after and after != "]":
                    self.pos += 1  # '-'
                    high = self.cc_char()
                    if high < low:
                        raise self.error(
                            f"character range '{show_code_points(chr(low))}-"
                            f"{show_code_points(chr(high))}' is out of order",
                            pos,
                        )
                    add(ClassRange(low, high))
                else:
                    add(Literal(low, pos))
        self.pos += 1  # ']'
        return CharClass(negated, tuple(members), start)

    def cc_char(self) -> int:
        """``CCchar``, a bare class character, or a ``SingleCharEsc``; its code point."""
        start = self.pos
        c = self.current()
        if c == "\\":
            self.pos += 1
            if self.pos == self.end:
                raise self.error("trailing '\\' in character class", start)
            return self.single_char_esc(start)
        if c and c not in _NOT_CC_CHAR and not "\ud800" <= c <= "\udfff":
            self.pos += 1
            return ord(c)
        raise self.error(f"'{show_code_points(c)}' is not valid inside a character class", start)

    def single_char_esc(self, start: int) -> int:
        """
        A ``SingleCharEsc`` body, the character after the ``\\`` at ``start``; returns the code
        point it denotes.
        """
        c = self.pattern[self.pos]
        decoded = _SINGLE_CHAR_ESC.get(c)
        if decoded is None:
            raise self.error(f"'\\{show_code_points(c)}' is not a valid I-Regexp escape", start)
        self.pos += 1
        return ord(decoded)

    def quantifier(self) -> tuple[int, int | None]:
        """
        ``quantifier``, ``*``, ``+``, ``?`` or a ``range-quantifier``: its bounds, a ``None``
        maximum being unbounded. The cursor is on the quantifier's first character.
        """
        c = self.pattern[self.pos]
        if c == "{":
            return self.range_quantifier()
        self.pos += 1
        if c == "*":
            return 0, None
        if c == "+":
            return 1, None
        return 0, 1

    def range_quantifier(self) -> tuple[int, int | None]:
        """``range-quantifier = "{" QuantExact [ "," [ QuantExact ] ] "}"``"""
        start = self.pos
        self.pos += 1  # '{'
        minimum = self.quant_exact(start)
        maximum: int | None = minimum  # {n}
        if self.current() == ",":
            self.pos += 1
            if self.current() == "}":
                maximum = None  # {n,}
            else:
                maximum = self.quant_exact(start)
                if maximum < minimum:
                    raise self.error(f"quantifier {{{minimum},{maximum}}} is out of order", start)
        self.expect("}", start)
        return minimum, maximum

    def quant_exact(self, start: int) -> int:
        """``QuantExact = 1*DIGIT``, inside the quantifier at ``start``."""
        if self.current() not in _DIGITS:
            raise self.error("expected a decimal quantity", start)
        value = 0
        while (c := self.current()) in _DIGITS:
            value = value * 10 + ord(c) - 0x30
            # The ceiling is the largest 32-bit signed integer, the one the Java and TypeScript
            # libraries refuse past, so a quantity is refused alike by all three; it also keeps a
            # pattern of many digits from building a large number.
            if value > 0x7FFF_FFFF:
                raise self.error("quantifier is too large", start)
            self.pos += 1
        return value
