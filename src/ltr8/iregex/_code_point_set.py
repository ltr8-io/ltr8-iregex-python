"""Character classes and category escapes in the form a match tests."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Callable
from typing import TypeAlias

from ._category import ALL_CATEGORIES, GeneralCategorySource, category_bit_of, category_mask
from ._parse import CategoryEscape, CharClass, ClassRange, Literal

CodePointTest: TypeAlias = Callable[[str], bool]
"""Whether a character of the input passes: what a consuming instruction of the program asks."""

_HIGH_BITS = 21
"""A code point's bits, below which a packed range holds its high end."""
_HIGH = (1 << _HIGH_BITS) - 1
_SAME = _HIGH + 2
"""A code point times this is the packed range of it alone."""


def code_point_set_of(
    node: CharClass | CategoryEscape, general_category: GeneralCategorySource
) -> CodePointTest:
    """
    A character class or category escape in the form a match tests: its characters and ranges as
    sorted, disjoint, non-adjacent ranges, its categories as one set of bits. A test is a binary
    search and at most one question to the category source, whatever the class's length, and a
    class repeated by a quantifier shares one test among its copies.

    The categories are one mask over the two-letter categories: ``\\p{X}`` adds the categories of
    ``X`` and ``\\P{X}`` adds every category but those, since a code point outside ``X`` is exactly
    one whose own category is among the rest.
    """
    if isinstance(node, CategoryEscape):
        escape_mask = _mask_of(node)

        def in_category(ch: str) -> bool:
            return escape_mask & category_bit_of(ch, general_category) != 0

        return in_category

    # A range packed as low << 21 | high sorts by its low end, and a million of them are a list
    # of ints rather than of tuples. A lone character, the commonest member, is the range of
    # itself: its code point times 2 ** 21 + 1.
    members = node.members
    packed = [member.code_point * _SAME for member in members if type(member) is Literal]
    mask = 0
    if len(packed) < len(members):
        for member in members:
            if type(member) is ClassRange:
                packed.append(member.low << _HIGH_BITS | member.high)
            elif type(member) is CategoryEscape:
                mask |= _mask_of(member)
    packed.sort()

    # Each range as its low end and one past its high end, so that a code point is in a range
    # exactly when an odd number of bounds are at or below it. A range is merged into the run
    # before it when it overlaps or adjoins it, and a run is written once it is closed.
    bounds: list[int] = []
    if packed:
        low_run = packed[0] >> _HIGH_BITS
        stop_run = (packed[0] & _HIGH) + 1
        for range_ in packed:
            low = range_ >> _HIGH_BITS
            if low > stop_run:
                bounds += (low_run, stop_run)
                low_run = low
                stop_run = (range_ & _HIGH) + 1
            else:
                stop = (range_ & _HIGH) + 1
                if stop > stop_run:
                    stop_run = stop
        bounds += (low_run, stop_run)

    negated = node.negated
    if mask == 0:
        # A class naming no category never asks the source, and its complement is its ranges'
        # complement: a bound at 0 added, or the one there taken away, flips every answer.
        if negated:
            bounds = bounds[1:] if bounds and bounds[0] == 0 else [0, *bounds]

        def in_ranges(ch: str) -> bool:
            return bisect_right(bounds, ord(ch)) & 1 == 1

        return in_ranges

    def in_class(ch: str) -> bool:
        if bisect_right(bounds, ord(ch)) & 1:
            return not negated
        return negated != (mask & category_bit_of(ch, general_category) != 0)

    return in_class


def _mask_of(escape: CategoryEscape) -> int:
    mask = category_mask(escape.category)
    return ALL_CATEGORIES & ~mask if escape.complement else mask
