"""
RFC 9485 matches sequences of Unicode scalar values, so an input holding a lone surrogate matches
no pattern, however permissive, and the category source is never asked about one. A Python `str`
is a sequence of code points, so a surrogate in one is always lone: two surrogates side by side are
two code points, never a pair.
"""

import unicodedata

import pytest

from ltr8.iregex import parse_iregex

PERMISSIVE = [".", ".*", "\\p{C}", "\\P{L}", "[^a]", "[\\p{C}a]*", ".*a", "a?.?"]


INPUTS = [
    "\ud800",
    "\udfff",
    "a\ud800",
    "\udc00a",
    "\udc00\ud83d",
    "a\ud83d",
    "\ud83d\ud83d",
    "\ud83d\ude00",  # the halves of U+1F600 in UTF-16, as two code points
]


@pytest.mark.parametrize("text", INPUTS, ids=ascii)
def test_matches_no_pattern(text: str) -> None:
    for pattern in PERMISSIVE:
        assert parse_iregex(pattern).matches(text) is False, pattern


def test_reads_a_supplementary_character_as_one_code_point() -> None:
    assert parse_iregex(".").matches("\U0001f600") is True
    assert parse_iregex("\\p{So}").matches("\U0001f600") is True
    assert parse_iregex("..").matches("\U0001f600") is False


def test_never_asks_the_category_source_about_one() -> None:
    asked: set[str] = set()

    def source(ch: str) -> str:
        asked.add(ch)
        return unicodedata.category(ch)

    regex = parse_iregex("\\p{L}*\\p{C}*", source)
    assert regex.matches("ab\ud800c") is False
    assert regex.matches("\udc00") is False
    assert sorted(asked) == ["a", "b"]
