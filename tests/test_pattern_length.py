"""
The least and the greatest length of a pattern, in what the conformance suite's `lengths` family
leaves to the port: the figures, the refusals' classes, and the options a
caller gets wrong.
"""

import unicodedata
from typing import Any, cast

import pytest

from ltr8.iregex import (
    IRegexConstraintError,
    IRegexLimitError,
    IRegexParserError,
    IRegexSyntaxError,
    parse_iregex,
)

SMILE = "\U0001f600"


# One code point of each width in UTF-8 and UTF-16: one, two, three and four octets, and a lone
# surrogate, which has none and counts one.
CHARACTERS = ["a", "\u00e9", "\u20ac", SMILE, "\ud800"]


def test_is_at_most_1024_by_default_and_8192_at_most() -> None:
    assert len(parse_iregex("a" * 1_024).pattern) == 1_024
    assert len(parse_iregex("a" * 8_192, max_length=8_192).pattern) == 8_192
    with pytest.raises(ValueError, match="max_length"):
        parse_iregex("a", max_length=8_193)


@pytest.mark.parametrize("character", CHARACTERS, ids=ascii)
@pytest.mark.parametrize(
    ("limit", "options"),
    [
        (1_024, {}),
        (1_024, {"general_category": unicodedata.category}),
        (8_192, {"max_length": 8_192}),
        (3, {"max_length": 3}),
    ],
    ids=repr,
)
def test_counts_code_points_at_the_limit_one_under_and_one_over(
    character: str, limit: int, options: dict[str, Any]
) -> None:
    # A literal is no I-Regexp for a lone surrogate, so it is read to its refusal as a syntax error:
    # the length is judged first, and a pattern within it reaches the grammar.
    lone = character == "\ud800"
    for count, refused in ((limit - 1, False), (limit, False), (limit + 1, True)):
        pattern = character * count
        if refused:
            with pytest.raises(IRegexConstraintError) as caught:
                parse_iregex(pattern, **options)
            assert caught.value.constraint == "MAX_LENGTH"
            description = f"pattern is longer than the maximum length of {limit} in code points"
            assert caught.value.description == description
            assert str(caught.value) == description
            assert caught.value.bound == limit
        elif lone:
            with pytest.raises(IRegexSyntaxError):
                parse_iregex(pattern, **options)
        else:
            assert parse_iregex(pattern, **options).pattern == pattern


@pytest.mark.parametrize("character", CHARACTERS, ids=ascii)
def test_counts_the_least_length_in_code_points(character: str) -> None:
    for count, refused in ((2, True), (3, False), (4, False)):
        pattern = character * count
        if refused:
            with pytest.raises(IRegexConstraintError) as caught:
                parse_iregex(pattern, min_length=3)
            assert caught.value.constraint == "MIN_LENGTH"
            assert str(caught.value) == (
                "pattern is shorter than the minimum length of 3 in code points"
            )
            assert caught.value.bound == 3
        elif character == "\ud800":
            with pytest.raises(IRegexSyntaxError):
                parse_iregex(pattern, min_length=3)
        else:
            parse_iregex(pattern, min_length=3)


def test_counts_a_high_and_a_low_surrogate_as_two_code_points() -> None:
    # A UTF-16 count would see the one character they encode in a host that joins them.
    with pytest.raises(IRegexConstraintError):
        parse_iregex("\ud83d\ude00" * 513)


def test_is_refused_by_an_error_beside_the_syntax_error() -> None:
    # So that a caller tells a pattern the library declines from text that is no I-Regexp, and each
    # from a limit, by the kind and with no message read. The three share one base.
    assert IRegexParserError.__bases__ == (ValueError,)
    for kind in (IRegexConstraintError, IRegexLimitError, IRegexSyntaxError):
        assert kind.__bases__ == (IRegexParserError,)


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"min_length": -1}, "min_length is -1, and is 0 or more"),
        ({"max_length": 0}, "max_length is 0, and is from 1 to 8192"),
        ({"max_length": 8_193}, "max_length is 8193, and is from 1 to 8192"),
        ({"min_length": 1_025}, "min_length is 1025, above the max_length of 1024"),
    ],
    ids=repr,
)
def test_refuses_options_that_admit_nothing(options: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=f"^{message}$") as caught:
        parse_iregex(")", **options)
    assert type(caught.value) is ValueError


@pytest.mark.parametrize("option", ["min_length", "max_length"])
@pytest.mark.parametrize("length", [None, 2.0, "2"], ids=repr)
def test_refuses_a_length_that_is_no_int(option: str, length: object) -> None:
    with pytest.raises(TypeError):
        parse_iregex("a", **cast(Any, {option: length}))


def test_is_no_part_of_the_parsed_pattern() -> None:
    regex = parse_iregex("[a-z]+", min_length=1, max_length=8_192)
    assert regex == parse_iregex("[a-z]+")
    assert hash(regex) == hash(parse_iregex("[a-z]+"))
    assert repr(regex) == "parse_iregex('[a-z]+')"


def test_is_set_by_keyword_alone() -> None:
    with pytest.raises(TypeError):
        cast(Any, parse_iregex)("a", unicodedata.category, 0, 1_024)
