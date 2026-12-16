"""
What Python asks of a value beyond the I-Regexp contract: an `IRegex` is equal to another parsed
from the same text and judged by the same source, and hashes alike; its `repr` is `parse_iregex`
called with the pattern alone, safe to log; it refuses an argument of the wrong type rather than
misreading it; and it and its refusal survive `pickle` and `copy`.
"""

import copy
import pickle
import unicodedata
from typing import Any, cast

import pytest

from ltr8.iregex import (
    IRegex,
    IRegexConstraintError,
    IRegexLimitError,
    IRegexParserError,
    IRegexSyntaxError,
    parse_iregex,
)
from tests.helpers import refusal


def _category(ch: str) -> str:
    return unicodedata.category(ch)


def _another_category(ch: str) -> str:
    return unicodedata.category(ch)


def test_is_equal_when_pattern_and_category_source_are_equal() -> None:
    assert parse_iregex("[a-z]+") == parse_iregex("[a-z]+")
    assert hash(parse_iregex("[a-z]+")) == hash(parse_iregex("[a-z]+"))
    assert parse_iregex("[a-z]+") != parse_iregex("[a-z]*")
    assert parse_iregex("\\p{L}", unicodedata.category) == parse_iregex("\\p{L}")

    assert parse_iregex("\\p{L}", _category) == parse_iregex("\\p{L}", _category)
    assert hash(parse_iregex("\\p{L}", _category)) == hash(parse_iregex("\\p{L}", _category))
    # A function is equal only to itself, so another one names another source, whatever it answers.
    assert parse_iregex("\\p{L}") != parse_iregex("\\p{L}", _category)
    assert parse_iregex("\\p{L}", _category) != parse_iregex("\\p{L}", _another_category)
    # A bound method is equal to another binding of the same method to the same object.
    old = unicodedata.ucd_3_2_0
    assert parse_iregex("\\p{L}", old.category) == parse_iregex("\\p{L}", old.category)
    assert hash(parse_iregex("\\p{L}", old.category)) == hash(parse_iregex("\\p{L}", old.category))

    assert parse_iregex("a") != cast(Any, "a")


def test_serves_as_a_key() -> None:
    by_pattern = {parse_iregex("[a-z]+"): "letters", parse_iregex("[0-9]+"): "digits"}
    assert by_pattern[parse_iregex("[a-z]+")] == "letters"
    assert by_pattern[parse_iregex("[0-9]+")] == "digits"
    assert parse_iregex("[a-z]+", _category) not in by_pattern


def test_shows_the_call_that_makes_it() -> None:
    assert repr(parse_iregex("[a-z]+")) == "parse_iregex('[a-z]+')"


def test_shows_a_line_break_and_a_bidirectional_control_as_escapes() -> None:
    shown = repr(parse_iregex("a\u202e\nb"))
    assert shown == "parse_iregex('a\\u202e\\nb')"
    assert "\u202e" not in shown
    assert "\n" not in shown


@pytest.mark.parametrize("pattern", [None, b"a", 1], ids=repr)
def test_refuses_a_pattern_that_is_no_str(pattern: object) -> None:
    with pytest.raises(TypeError):
        parse_iregex(cast(Any, pattern))


@pytest.mark.parametrize("source", [None, "Lu"], ids=repr)
def test_refuses_a_category_source_that_cannot_be_called(source: object) -> None:
    with pytest.raises(TypeError):
        parse_iregex("\\p{L}", cast(Any, source))


@pytest.mark.parametrize("text", [None, b"a"], ids=repr)
def test_refuses_an_input_that_is_no_str(text: object) -> None:
    regex = parse_iregex("a")
    with pytest.raises(TypeError):
        regex.matches(cast(Any, text))


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_pickles_by_its_pattern_and_source(protocol: int) -> None:
    regex = parse_iregex("[a-z]+(\\p{Nd})?")
    restored = pickle.loads(pickle.dumps(regex, protocol))
    assert isinstance(restored, IRegex)
    assert restored == regex
    assert restored.pattern == regex.pattern
    for text in ["abc1", "abc12", "", "a", "1", "abc\u0665"]:
        assert restored.matches(text) is regex.matches(text), text


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
@pytest.mark.parametrize(
    "pattern", ["a" * 1_024, "a" * 1_025, "\u00e9" * 513, "a" * 8_192], ids=range(4)
)
def test_pickles_whatever_lengths_it_was_parsed_under(pattern: str, protocol: int) -> None:
    regex = parse_iregex(pattern, _category, min_length=2, max_length=8_192)
    restored = pickle.loads(pickle.dumps(regex, protocol))
    assert isinstance(restored, IRegex)
    assert restored == regex
    assert restored.matches(pattern) is True
    assert restored.matches("a") is False


# As 1.0.0 pickled `parse_iregex("[a-z]+(\\p{Nd})?")`, by protocol 2 and by protocol 5.
PICKLED = [
    b"\x80\x02cltr8.iregex\nparse_iregex\nq\x00X\x0f\x00\x00\x00[a-z]+(\\p{Nd})?q\x01"
    b"cunicodedata\ncategory\nq\x02\x86q\x03Rq\x04.",
    b"\x80\x05\x95Q\x00\x00\x00\x00\x00\x00\x00\x8c\x0bltr8.iregex\x94\x8c\x0cparse_iregex"
    b"\x94\x93\x94\x8c\x0f[a-z]+(\\p{Nd})?\x94\x8c\x0bunicodedata\x94\x8c\x08category\x94\x93"
    b"\x94\x86\x94R\x94.",
]


@pytest.mark.parametrize(("protocol", "pickled"), [(2, PICKLED[0]), (5, PICKLED[1])])
def test_shares_the_pickle_of_1_0_0_within_the_default_length(
    protocol: int, pickled: bytes
) -> None:
    regex = parse_iregex("[a-z]+(\\p{Nd})?")
    assert pickle.loads(pickled) == regex
    assert pickle.dumps(regex, protocol) == pickled


def test_is_its_own_copy() -> None:
    regex = parse_iregex("[a-z]+")
    assert copy.copy(regex) is regex
    assert copy.deepcopy(regex) is regex
    assert copy.deepcopy([regex])[0] is regex


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_pickles_a_refusal_whole(protocol: int) -> None:
    error = refusal("ab\\d")
    restored = pickle.loads(pickle.dumps(error, protocol))
    assert type(restored) is IRegexSyntaxError
    assert restored.description == "invalid I-Regexp escape"
    assert restored.position == 2
    assert str(restored) == str(error)
    assert str(restored) == "invalid I-Regexp escape (at position 2)"


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_pickles_a_refusal_of_a_length_whole(protocol: int) -> None:
    with pytest.raises(IRegexConstraintError) as caught:
        parse_iregex("a\nb", max_length=2)
    restored = pickle.loads(pickle.dumps(caught.value, protocol))
    assert type(restored) is IRegexConstraintError
    assert restored.constraint == "MAX_LENGTH"
    assert restored.description == "pattern is longer than the maximum length of 2 in code points"
    assert restored.bound == 2
    assert str(restored) == restored.description


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_pickles_a_refusal_of_a_limit_whole(protocol: int) -> None:
    with pytest.raises(IRegexLimitError) as caught:
        parse_iregex("ab{2147483648}")
    restored = pickle.loads(pickle.dumps(caught.value, protocol))
    assert type(restored) is IRegexLimitError
    assert (restored.limit, restored.bound, restored.position) == ("QUANTITY", 2**31 - 1, 2)
    assert restored.description == "quantifier is too large"
    assert str(restored) == "quantifier is too large (at position 2)"
    assert restored.args == caught.value.args


@pytest.mark.parametrize(
    ("pattern", "limit", "bound", "position"),
    [
        ("a{200000}", "EXPANSION", 200_000, 1),
        ("(" * 1_001, "NESTING", 1_000, 1_000),
        ("a{2147483648}", "QUANTITY", 2**31 - 1, 1),
    ],
)
def test_a_limit_names_itself_its_figure_and_its_place(
    pattern: str, limit: str, bound: int, position: int
) -> None:
    with pytest.raises(IRegexLimitError) as caught:
        parse_iregex(pattern)
    error = caught.value
    assert (error.limit, error.bound, error.position) == (limit, bound, position)
    assert type(error) is IRegexLimitError


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
@pytest.mark.parametrize("pattern", [")", "a" * 1_025], ids=["syntax", "constraint"])
def test_keeps_what_a_caller_added_to_a_refusal(pattern: str, protocol: int) -> None:
    with pytest.raises(IRegexParserError) as caught:
        parse_iregex(pattern)
    error: Any = caught.value
    error.add_note("in the third rule")
    error.rule = 3
    for restored in [
        pickle.loads(pickle.dumps(error, protocol)),
        copy.copy(error),
        copy.deepcopy(error),
    ]:
        assert type(restored) is type(error)
        assert restored.__notes__ == ["in the third rule"]
        assert restored.rule == 3
        assert str(restored) == str(error)


def test_unpickles_a_refusal_by_constructing_it() -> None:
    error = refusal("ab\\d")
    reduced = error.__reduce__()
    assert isinstance(reduced, tuple)
    assert reduced[:2] == (IRegexSyntaxError, ("invalid I-Regexp escape", 2))


def test_constructs_a_refusal_from_a_description_and_a_position() -> None:
    error = IRegexSyntaxError("not wanted", 1)
    assert error.description == "not wanted"
    assert error.position == 1
    assert str(error) == "not wanted (at position 1)"
