"""The general categories ``\\p{..}`` names, and the questions put to a source of them."""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeAlias

from ltr8.unicode_units import code_point_name, escape

REGEX_CATEGORIES: tuple[str, ...] = (
    "L",
    "Lu",
    "Ll",
    "Lt",
    "Lm",
    "Lo",
    "M",
    "Mn",
    "Mc",
    "Me",
    "N",
    "Nd",
    "Nl",
    "No",
    "P",
    "Pc",
    "Pd",
    "Ps",
    "Pe",
    "Pi",
    "Pf",
    "Po",
    "Z",
    "Zs",
    "Zl",
    "Zp",
    "S",
    "Sm",
    "Sc",
    "Sk",
    "So",
    "C",
    "Cc",
    "Cf",
    "Cn",
    "Co",
)
"""
The Unicode general categories RFC 9485's grammar admits in ``\\p{..}`` and ``\\P{..}``: the seven
one-letter groups and their two-letter subcategories, without ``Cs``, which the RFC's character
ranges leave out. Each name is the case-sensitive token of the grammar.
"""

GeneralCategorySource: TypeAlias = Callable[[str], str]
"""
A source of general categories: a function from a character (a one-character ``str``) to its
General_Category as the two-letter alias the Unicode Character Database gives it (``'Lu'``,
``'Nd'``, ``'Cn'`` and so on), which is the signature of ``unicodedata.category``. The vocabulary
is Unicode's own, so the owner of a table and this engine need not name each other's types.

The function must be pure and total over every Unicode scalar value. It is called only while a
pattern is matched, only when a category escape, alone or in a class, is tested against a
character of the input; it may be called more than once for one character and not at all for
another, and it is never asked about a surrogate. An answer that is not one of the 29 two-letter
categories a scalar value can have makes the match raise: ``'Cs'``, a one-letter group and any
other string alike a ``ValueError``, and an answer that is no string a ``TypeError``. An exception
the function raises propagates from the match.
"""

_LEAF_BITS: dict[str, int] = {
    name: 1 << index
    for index, name in enumerate(name for name in REGEX_CATEGORIES if len(name) == 2)
}
"""The 29 two-letter categories as one bit each: a one-letter group is the bits of its members."""

ALL_CATEGORIES: int = sum(_LEAF_BITS.values())
"""Every two-letter category's bit: the mask of a set every scalar value is in."""

_MASKS: dict[str, int] = {
    group: sum(bit for leaf, bit in _LEAF_BITS.items() if leaf.startswith(group))
    for group in REGEX_CATEGORIES
}
"""By name: a two-letter category's own bit, a one-letter group's members' bits."""


def is_regex_category(name: str) -> bool:
    """Whether ``name`` is a category the grammar admits, as written and in its own case."""
    return name in _MASKS


def category_mask(name: str) -> int:
    """The two-letter categories ``name`` covers, as bits: itself, or the members of its group."""
    return _MASKS[name]


def category_bit_of(ch: str, general_category: GeneralCategorySource) -> int:
    """
    The bit of the two-letter category holding ``ch``, asking ``general_category`` once.

    A source is asked only about Unicode scalar values, an input holding a lone surrogate being
    refused before its surrogate is tested, and no scalar value is a surrogate in any Unicode
    version. So ``'Cs'`` is refused as an answer, as is any value that is no two-letter category.

    Raises:
        ValueError: if the source's answer is a string that is not one of the 29 two-letter
            categories.
        TypeError: if the source's answer is not a string.
    """
    # The answer is data from outside this engine: it is judged for what a caller's function can
    # return at run time rather than for what its signature promises, and only a string is looked
    # up, so that an unhashable answer is reported as the wrong type rather than failing the lookup.
    answer: object = general_category(ch)
    if isinstance(answer, str):
        bit = _LEAF_BITS.get(answer)
        if bit is not None:
            return bit
        raise ValueError(
            f"the general category source returned '{escape(answer)}' for "
            f"{code_point_name(ord(ch))}, which is not a two-letter general category other than Cs"
        )
    raise TypeError(
        f"the general category source returned a value of type {type(answer).__name__} for "
        f"{code_point_name(ord(ch))}, which is not a two-letter general category other than Cs"
    )
