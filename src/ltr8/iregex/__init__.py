"""
An implementation of I-Regexp, the interoperable regular expression format of RFC 9485.

It names no type of any other library, carries no Unicode data, and depends on ltr8-unicode-units
alone.

``parse_iregex`` validates a pattern against the RFC's grammar, rejecting anything outside the
interoperable subset (``\\d``, ``\\w``, ``\\s``, character-class subtraction, capture and
back-references, lookaround, Unicode blocks, non-greedy quantifiers) as an ``IRegexSyntaxError``,
no separate rejection pass needed, and compiles it. The resulting ``IRegex`` matches in time
linear in the input, with no backtracking, so no ReDoS. What is published is the pattern, the
match and the refusal: the syntax tree and the automaton are the library's own.

**A pattern is bounded where it is parsed, never where it is matched.** It is at most 1,024 code
points long, or up to 8,192 where ``max_length`` says so, and a longer one is refused, as an
``IRegexConstraintError``, before its grammar is judged. A bounded quantifier repeats its atom when
compiled, so ``a{0,1000000}`` or the nested ``(a{1000}){1000}`` would compile to an enormous
automaton; RFC 9485 allows an implementation to limit such quantifiers, and a pattern whose
automaton would pass 200,000 instructions is refused, as an ``IRegexLimitError``. So is one whose
groups nest more than 1,000 deep, or whose quantifier's count is past 2^31 - 1. Neither parsing nor
matching takes more of the call stack for a longer or more deeply nested pattern. Matching costs
each character of the input at most one step through each instruction of the automaton, so a caller
that takes both patterns and inputs from untrusted sources bounds the length of the input as well.

**``\\p{...}`` and ``\\P{...}`` are judged by a source of general categories**, a function from a
character to its two-letter General_Category. The engine carries no table of its own: where a
caller passes no source, ``unicodedata.category`` answers from the running Python's Unicode data,
and a caller for whom two Pythons must agree passes the table it means, such as
``unicodedata2.category``. RFC 9485 pins no Unicode version, so a category test can disagree with
another conforming implementation judging by a different Unicode release, for a code point
reassigned between the two versions.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable
from functools import partial
from typing import Any, NoReturn, Self, final

from ._category import GeneralCategorySource
from ._errors import (
    IRegexConstraintError,
    IRegexLimitError,
    IRegexParserError,
    IRegexSyntaxError,
    Limit,
)
from ._nfa import compile_nfa
from ._parse import parse_tree
from ._pike import matcher_of

__all__ = [
    "GeneralCategorySource",
    "IRegex",
    "IRegexConstraintError",
    "IRegexLimitError",
    "IRegexParserError",
    "IRegexSyntaxError",
    "Limit",
    "parse_iregex",
]

# Shown, and pickled, by the name a caller imports it by.
IRegexSyntaxError.__module__ = __name__
IRegexConstraintError.__module__ = __name__
IRegexLimitError.__module__ = __name__
IRegexParserError.__module__ = __name__

_DEFAULT_MAX_LENGTH = 1_024
_GREATEST_MAX_LENGTH = 8_192


@final
class IRegex:
    """
    A parsed I-Regexp pattern (RFC 9485), ready to match input. Returned by ``parse_iregex``;
    there is no other way to construct one, so ``pattern`` is always what actually parsed. It
    holds nothing a match changes, so one may be matched from within another's match, and from
    several threads at once.

    Two are equal when their patterns are equal and their category sources are equal (for a
    function, the same function), whatever lengths each was parsed under. A copy is the same
    object, and a pickle parses the pattern again with the same source, which must itself pickle.
    """

    __slots__ = ("_general_category", "_matcher", "_pattern")

    _pattern: str
    _general_category: GeneralCategorySource
    _matcher: Callable[[str], bool]

    def __new__(cls, *args: object, **kwargs: object) -> Self:
        raise TypeError("cannot create 'IRegex' instances")

    def __init_subclass__(cls, **kwargs: object) -> NoReturn:
        raise TypeError("type 'IRegex' is not an acceptable base type")

    @property
    def pattern(self) -> str:
        """
        The pattern text this was parsed from, as a plain ``str``: an instance of a subclass of
        ``str`` is held as the ``str`` it is.
        """
        return self._pattern

    def matches(self, text: str, /) -> bool:
        """
        Whether ``text`` matches this pattern in its entirety (RFC 9485 §3's full-match
        semantics): the pattern is never searched for within the input. RFC 9485 matches
        sequences of Unicode scalar values, so an input holding a lone surrogate matches no
        pattern. Time is linear in the length of the input, at a cost per character the expansion
        limit bounds.

        Raises:
            TypeError: if ``text`` is not a ``str``, or the category source answers with a value
                that is not a ``str``.
            ValueError: if the category source answers with a ``str`` that is not one of the 29
                two-letter general categories a scalar value can have (``'Cs'`` included).
        """
        if not isinstance(text, str):
            raise TypeError(f"matches() argument must be str, not {type(text).__name__}")
        return self._matcher(text)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, IRegex):
            return NotImplemented
        return self._pattern == other._pattern and self._general_category == other._general_category

    def __hash__(self) -> int:
        return hash((self._pattern, self._general_category))

    def __repr__(self) -> str:
        return f"parse_iregex({self._pattern!r})"

    def __reduce__(self) -> tuple[Any, ...]:
        arguments = (self._pattern, self._general_category)
        # Only a pattern past the default needs the option, and without it 1.0.0, which has no such
        # option, reads the pickle too.
        if len(self._pattern) <= _DEFAULT_MAX_LENGTH:
            return parse_iregex, arguments
        return partial(parse_iregex, max_length=_GREATEST_MAX_LENGTH), arguments

    def __copy__(self) -> IRegex:
        return self

    def __deepcopy__(self, memo: object, /) -> IRegex:
        return self


def parse_iregex(
    pattern: str,
    general_category: GeneralCategorySource = unicodedata.category,
    *,
    min_length: int = 0,
    max_length: int = _DEFAULT_MAX_LENGTH,
) -> IRegex:
    """
    Parses ``pattern`` as I-Regexp (RFC 9485 §3) and compiles it, returning an ``IRegex`` ready
    to match. Every refusal a pattern can meet is met here: an ``IRegex`` that was returned
    matches without raising an ``IRegexParserError``.

    ``general_category`` judges ``\\p{..}`` and ``\\P{..}``: a function from a one-character
    ``str`` to its two-letter General_Category alias, as ``unicodedata.category`` is, which
    answers when none is passed. It lets a caller judge by the Unicode version it means. It is
    called only while matching, only when a category escape is tested against a character of the
    input, and never about a surrogate; an exception it raises propagates from ``matches``.

    ``min_length`` is the least length of a pattern, 0 or more, and ``max_length`` the greatest,
    1 to 8,192, in code points, a lone surrogate one. They are judged
    first, before the grammar is. No value lifts the limit.

    Raises:
        IRegexConstraintError: if ``pattern`` is shorter than ``min_length`` or longer than
            ``max_length``.
        IRegexSyntaxError: if ``pattern`` is not valid I-Regexp; ``position`` is a code-point index
            into ``pattern``.
        IRegexLimitError: if ``pattern`` passes the expansion, the nesting or the quantity limit;
            ``position`` is a code-point index into ``pattern``.
        TypeError: if ``pattern`` is not a ``str``, ``general_category`` is not callable, or
            ``min_length`` or ``max_length`` is not an ``int``.
        ValueError: if ``min_length`` is below 0, ``max_length`` is below 1 or above 8,192, or
            ``min_length`` is above ``max_length``, set or by default. The two errors of a refused
            pattern are ``ValueError`` too, as is their base, ``IRegexParserError``.
    """
    if not isinstance(pattern, str):
        raise TypeError(f"pattern must be str, not {type(pattern).__name__}")
    # The ``str`` it is, by ``str``'s own method: a subclass's ``__getitem__``, ``__len__`` and
    # ``__repr__`` are its own, and neither the parse, the length nor the pattern held takes them.
    pattern = str.__getitem__(pattern, slice(None))
    if not callable(general_category):
        raise TypeError(f"general_category must be callable, not {type(general_category).__name__}")
    for option, length in (("min_length", min_length), ("max_length", max_length)):
        if not isinstance(length, int):
            raise TypeError(f"{option} must be int, not {type(length).__name__}")
    if min_length < 0:
        raise ValueError(f"min_length is {min_length}, and is 0 or more")
    if not 1 <= max_length <= _GREATEST_MAX_LENGTH:
        raise ValueError(f"max_length is {max_length}, and is from 1 to {_GREATEST_MAX_LENGTH}")
    if min_length > max_length:
        raise ValueError(f"min_length is {min_length}, above the max_length of {max_length}")
    length = len(pattern)
    if length < min_length:
        description = f"pattern is shorter than the minimum length of {min_length} in code points"
        raise IRegexConstraintError("MIN_LENGTH", description, min_length)
    if length > max_length:
        description = f"pattern is longer than the maximum length of {max_length} in code points"
        raise IRegexConstraintError("MAX_LENGTH", description, max_length)
    matcher = matcher_of(compile_nfa(parse_tree(pattern), general_category))
    regex: IRegex = object.__new__(IRegex)
    regex._pattern = pattern
    regex._general_category = general_category
    regex._matcher = matcher
    return regex
