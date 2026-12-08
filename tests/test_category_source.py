"""
A caller's source of general categories judges `\\p{..}` in place of the default; it is asked only
when a category escape is tested, and an answer that is no two-letter category a scalar value can
have is refused by `matches`.
"""

import re
import unicodedata
from typing import cast

import pytest

from ltr8.iregex import GeneralCategorySource, parse_iregex
from ltr8.iregex._category import REGEX_CATEGORIES

LEAVES = [name for name in REGEX_CATEGORIES if len(name) == 2]


def test_judges_in_place_of_the_default() -> None:
    upper = parse_iregex("\\p{Lu}+", lambda ch: "Lu")
    assert upper.matches("abc") is True
    digits = parse_iregex("[\\p{N}x]", lambda ch: "No" if ch == "q" else "Lo")
    assert digits.matches("q") is True
    assert digits.matches("1") is False
    assert digits.matches("x") is True


def test_is_asked_only_when_a_category_escape_is_tested() -> None:
    asked: list[str] = []

    def source(ch: str) -> str:
        asked.append(ch)
        return unicodedata.category(ch)

    regex = parse_iregex("[a-z]+(\\p{Nd})?", source)
    assert asked == []
    assert regex.matches("abc") is True
    assert asked == ["b", "c"]  # at 'a' no thread stands at the escape
    assert regex.matches("1abc") is False
    assert asked == ["b", "c"]


def test_is_handed_one_character() -> None:
    asked: list[str] = []

    def source(ch: str) -> str:
        asked.append(ch)
        return unicodedata.category(ch)

    assert parse_iregex("\\p{So}\\p{L}", source).matches("\U0001f600\u00e9") is True
    assert asked == ["\U0001f600", "\u00e9"]


@pytest.mark.parametrize("answer", LEAVES)
def test_may_answer_every_two_letter_category(answer: str) -> None:
    assert len(LEAVES) == 29
    assert parse_iregex("\\p{Lu}", lambda ch: answer).matches("a") is (answer == "Lu")
    assert parse_iregex("\\P{L}", lambda ch: answer).matches("a") is (not answer.startswith("L"))


@pytest.mark.parametrize("answer", ["Cs", "L", "lu", "", "LC", "Greek"], ids=repr)
def test_is_refused_an_answer_that_is_no_two_letter_category_of_a_scalar_value(
    answer: str,
) -> None:
    regex = parse_iregex("a|b\\p{L}", lambda ch: answer)
    assert regex.matches("a") is True
    message = (
        f"the general category source returned '{answer}' for U+00E9, which is not a two-letter"
        " general category other than Cs"
    )
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$") as caught:
        regex.matches("b\u00e9")
    assert type(caught.value) is ValueError


def test_shows_a_refused_answer_safely() -> None:
    regex = parse_iregex("\\p{L}", lambda ch: "L\n\u202e")
    message = (
        "the general category source returned 'L\\u000A\\u202E' for U+1F600, which is not a"
        " two-letter general category other than Cs"
    )
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$") as caught:
        regex.matches("\U0001f600")
    assert type(caught.value) is ValueError


@pytest.mark.parametrize(
    ("answer", "type_name"), [(1, "int"), (None, "NoneType"), (b"Lu", "bytes")], ids=repr
)
def test_is_refused_an_answer_that_is_no_str(answer: object, type_name: str) -> None:
    regex = parse_iregex("\\p{L}", cast(GeneralCategorySource, lambda ch: answer))
    with pytest.raises(TypeError) as caught:
        regex.matches("z")
    assert type(caught.value) is TypeError
    assert str(caught.value) == (
        f"the general category source returned a value of type {type_name} for U+007A, which is"
        " not a two-letter general category other than Cs"
    )


def test_lets_an_error_from_the_source_propagate() -> None:
    raised: list[BaseException] = []

    def source(ch: str) -> str:
        error = TypeError(f"no table for U+{ord(ch):x}")
        raised.append(error)
        raise error

    regex = parse_iregex("\\p{L}", source)
    with pytest.raises(TypeError) as caught:
        regex.matches("z")
    assert str(caught.value) == "no table for U+7a"
    assert len(raised) == 1
    assert caught.value is raised[0]
