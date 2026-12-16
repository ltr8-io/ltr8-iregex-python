"""
What the library publishes: a pattern, whether an input matches it, the refusal of a pattern that
is not I-Regexp, that of one for its length, and the type of a source of general categories. The
syntax tree, the automaton and the vocabulary of general categories are its own, so that none of
them is a promise to a caller.
"""

from typing import Any, cast

import pytest

import ltr8
import ltr8.iregex as library
from ltr8.iregex import (
    IRegex,
    IRegexConstraintError,
    IRegexLimitError,
    IRegexSyntaxError,
    parse_iregex,
)


def test_is_parse_iregex_its_errors_its_result_and_the_type_of_a_source() -> None:
    assert sorted(library.__all__) == [
        "GeneralCategorySource",
        "IRegex",
        "IRegexConstraintError",
        "IRegexLimitError",
        "IRegexParserError",
        "IRegexSyntaxError",
        "Limit",
        "parse_iregex",
    ]


def test_gives_a_parsed_pattern_its_text_and_its_match_alone() -> None:
    regex = parse_iregex("[a-z]+(\\p{Nd})?")
    assert sorted(name for name in dir(type(regex)) if not name.startswith("_")) == [
        "matches",
        "pattern",
    ]
    assert regex.pattern == "[a-z]+(\\p{Nd})?"
    assert regex.matches("abc1") is True
    assert regex.matches("abc12") is False


def test_keeps_a_parsed_pattern_as_it_was_parsed() -> None:
    regex = parse_iregex("[a-z]+")
    with pytest.raises(AttributeError):
        regex.pattern = "[0-9]+"  # type: ignore[misc]
    assert not hasattr(regex, "__dict__")
    assert regex.pattern == "[a-z]+"
    assert regex.matches("abc") is True


def test_makes_a_parsed_pattern_only_by_parsing() -> None:
    with pytest.raises(TypeError) as caught:
        cast(Any, IRegex)("a")
    assert str(caught.value) == "cannot create 'IRegex' instances"


def test_refuses_a_subclass_of_a_parsed_pattern() -> None:
    # A subclass could override `matches` or `pattern`, so a value of type IRegex would no longer
    # be what parsed. Built with type(), which a class statement compiles to, since a type checker
    # rejects the statement against a final class before it runs.
    with pytest.raises(TypeError) as caught:
        type("Sub", (IRegex,), {})
    assert type(caught.value) is TypeError
    assert str(caught.value) == "type 'IRegex' is not an acceptable base type"


def test_names_its_error_for_a_traceback() -> None:
    with pytest.raises(IRegexSyntaxError) as caught:
        parse_iregex("(")
    assert isinstance(caught.value, ValueError)
    assert type(caught.value).__name__ == "IRegexSyntaxError"


def test_gives_its_error_a_description_and_a_position_alone() -> None:
    with pytest.raises(IRegexSyntaxError) as caught:
        parse_iregex("(")
    plain = {name for name in dir(ValueError("x")) if not name.startswith("_")}
    own = {name for name in dir(caught.value) if not name.startswith("_")} - plain
    assert own == {"description", "position"}


def test_gives_the_error_of_a_length_no_position() -> None:
    # No character of a pattern refused for its length is at fault.
    with pytest.raises(IRegexConstraintError) as caught:
        parse_iregex("(", min_length=2)
    plain = {name for name in dir(ValueError("x")) if not name.startswith("_")}
    own = {name for name in dir(caught.value) if not name.startswith("_")} - plain
    assert own == {"bound", "constraint", "description"}

    with pytest.raises(IRegexLimitError) as limited:
        parse_iregex("a{2147483648}")
    own = {name for name in dir(limited.value) if not name.startswith("_")} - plain
    assert own == {"bound", "description", "limit", "position"}


def test_is_published_in_a_namespace_package() -> None:
    # Another distribution may publish its own module under ltr8, which a regular package would
    # shadow.
    assert getattr(ltr8, "__file__", None) is None
    assert ltr8.__spec__ is not None
    assert ltr8.__spec__.origin is None
    assert ltr8.__spec__.submodule_search_locations is not None
