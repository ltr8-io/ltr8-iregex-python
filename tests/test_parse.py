"""
`parse_tree`: parsing and subset-validating I-Regexp (RFC 9485 §3). Proves the interoperable subset
is accepted, that constructs outside it (the whole point of the pin) are rejected, and that a few
tree shapes and I-Regexp's own semantic quirks (anchors are literals) come out right. Where each
refusal is reported is `test_refusal_position.py`'s.
"""

import pytest

from ltr8.iregex import IRegexSyntaxError, parse_iregex
from ltr8.iregex._parse import (
    Alternation,
    AnyChar,
    CategoryEscape,
    CharClass,
    ClassRange,
    Literal,
    Repeat,
    Sequence,
    parse_tree,
)

VALID = [
    "",  # empty matches the empty string
    "abc",
    "a|b|c",
    "(a|b)c",
    "colou?r",
    "a*",
    "a+",
    "b?",
    "(ab)+",
    "a{3}",
    "a{2,4}",
    "a{2,}",
    "[a-z]",
    "[A-Za-z0-9]",
    "[^0-9]",
    "[abc]",
    "[-a]",
    "[a-]",  # '-' as first/last member is a literal
    "[a.]",  # '.' inside a class is a literal
    ".",
    "\\.",
    "\\(",
    "\\\\",
    "\\?",
    "\\p{L}",
    "\\P{Nd}",
    "\\p{Lu}\\p{Ll}*",
    "[\\p{L}\\p{Nd}_]",
    "192\\.168\\.0\\.1",
    "caf\u00e9",  # combining/accented letters are ordinary literals
    "\U0001f600+",  # a supplementary-plane code point is a single atom
]

INVALID = [
    "\\d",
    "\\w",
    "\\s",
    "\\D",  # no multi-character escapes
    "a**",
    "a*?",
    "*abc",  # stray / non-greedy quantifiers
    "(?:a)",
    "(?=a)",  # no non-capturing groups or lookaround
    "\\1",
    "\\b",  # no back-references or word boundaries
    "[a-z-[aeiou]]",  # no character-class subtraction
    "[]",
    "[^]",  # empty / empty-negated class
    "\\p{IsBasicLatin}",  # no Unicode blocks
    "\\p{Foo}",
    "\\p{ll}",  # not a valid, case-sensitive category
    "\\pL",  # \p must be \p{...}
    "a{2,1}",  # range out of order
    "a{",
    "(",
    "a)",
    "[a",
    "\\",
    "\\p{L",  # malformed
]


@pytest.mark.parametrize("pattern", VALID, ids=ascii)
def test_accepts_every_pattern_in_the_interoperable_subset(pattern: str) -> None:
    parse_tree(pattern)


@pytest.mark.parametrize("pattern", INVALID, ids=ascii)
def test_rejects_every_construct_rfc_9485_excludes_from_the_interoperable_subset(
    pattern: str,
) -> None:
    with pytest.raises(IRegexSyntaxError):
        parse_tree(pattern)


def test_treats_caret_and_dollar_as_ordinary_literal_characters_never_assertions() -> None:
    # I-Regexp has no anchors (RFC 9485 §3.1's ABNF admits no anchor production at all).
    assert parse_tree("^") == Literal(0x5E, 0)
    assert parse_tree("$") == Literal(0x24, 0)


def test_builds_the_expected_tree_shapes_each_node_at_the_position_of_its_first_code_point() -> (
    None
):
    assert parse_tree("a{2,4}") == Repeat(Literal(0x61, 0), 2, 4, 1)

    alternation = parse_tree("ab|cd")
    assert isinstance(alternation, Alternation)
    assert len(alternation.alternatives) == 2
    assert alternation.bars == (2,)
    assert isinstance(alternation.alternatives[0], Sequence)

    cls = parse_tree("[^a-z0]")
    assert isinstance(cls, CharClass)
    assert cls.negated is True
    assert cls.members[0] == ClassRange(0x61, 0x7A)
    assert cls.members[1] == Literal(0x30, 5)

    sequence = parse_tree("x\\P{Nd}")
    assert isinstance(sequence, Sequence)
    assert sequence.pieces[1] == CategoryEscape("Nd", True, 1)
    assert parse_tree(".") == AnyChar(0)
    assert parse_tree("\\n") == Literal(0x0A, 0)
    assert parse_tree("[\\]\\-\\\\]") == CharClass(
        False, (Literal(0x5D, 1), Literal(0x2D, 3), Literal(0x5C, 5)), 0
    )


def test_keeps_the_pattern_as_it_was_passed() -> None:
    assert parse_iregex("[A-Z]{3}-[0-9]{4}").pattern == "[A-Z]{3}-[0-9]{4}"


# Checked at parse time, so a bad category is a syntax error, not a silently empty match set.
@pytest.mark.parametrize(
    "pattern",
    [
        "\\p{Cs}",  # Cs (surrogate) is excluded
        "\\p{LC}",  # nor is Cased_Letter admitted
        "\\p{Greek}",
    ],
)
def test_refuses_a_category_name_outside_the_36_rfc_9485_admits(pattern: str) -> None:
    with pytest.raises(IRegexSyntaxError):
        parse_tree(pattern)
