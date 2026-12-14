"""
The least and the greatest length of a pattern, in what the conformance suite's `lengths` family
leaves to the port: how a length is counted, the refusals' classes, and the options a
caller gets wrong.
"""

import itertools
import unicodedata
from typing import Any, cast

import pytest

from ltr8.iregex import IRegexConstraintError, IRegexSyntaxError, parse_iregex

SMILE = "\U0001f600"


def test_is_at_most_1024_by_default_and_8192_at_most() -> None:
    # The figures README.md states, in bytes of UTF-8, of which a supplementary character is four.
    assert len(parse_iregex(SMILE * 256).pattern.encode()) == 1_024
    assert len(parse_iregex(SMILE * 2_048, max_length=8_192).pattern.encode()) == 8_192
    with pytest.raises(ValueError, match="max_length"):
        parse_iregex("a", max_length=8_193)


@pytest.mark.parametrize(
    ("limit", "options"),
    [
        (1_024, {}),
        (1_024, {"general_category": unicodedata.category}),
        (8_192, {"max_length": 8_192}),
    ],
    ids=repr,
)
def test_is_refused_past_the_limit_the_pattern_shown_from_its_start(
    limit: int, options: dict[str, Any]
) -> None:
    pattern = SMILE * (limit // 4) + "a"
    with pytest.raises(IRegexConstraintError) as caught:
        parse_iregex(pattern, **options)
    assert caught.value.constraint == "MAX_LENGTH"
    description = f"pattern is longer than the maximum length of {limit} in UTF-8 bytes"
    assert caught.value.description == description
    assert str(caught.value) == f'{caught.value.description} (in "{SMILE * 64}...")'
    assert caught.value.pattern is pattern


def test_is_counted_in_bytes_of_utf_8() -> None:
    # Every text of up to four characters, of one to four bytes and the lone surrogate's three,
    # under every limit about its length: the count is the same whether the text's `len` or its
    # encoding judges it. A high and a low surrogate are two code points here, and six bytes.
    characters = {"a": 1, "\u00e9": 2, "\u20ac": 3, SMILE: 4, chr(0xD800): 3, chr(0xDC00): 3}

    def constraint(pattern: str, **options: Any) -> str | None:
        # One with a lone surrogate is no I-Regexp, whatever its length.
        try:
            parse_iregex(pattern, **options)
        except IRegexConstraintError as error:
            return error.constraint
        except IRegexSyntaxError:
            pass
        return None

    for size in range(5):
        for text in itertools.product(characters, repeat=size):
            pattern = "".join(text)
            length = sum(characters[c] for c in text)
            for limit in range(1, 19):
                too_long = constraint(pattern, max_length=limit) == "MAX_LENGTH"
                too_short = constraint(pattern, min_length=limit) == "MIN_LENGTH"
                assert (pattern, limit, too_long) == (pattern, limit, length > limit)
                assert (pattern, limit, too_short) == (pattern, limit, length < limit)


def test_is_refused_by_an_error_beside_the_syntax_error() -> None:
    # So that a caller tells a pattern the library declines from text that is no I-Regexp.
    assert IRegexConstraintError.__bases__ == (ValueError,)
    assert IRegexSyntaxError.__bases__ == (ValueError,)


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
