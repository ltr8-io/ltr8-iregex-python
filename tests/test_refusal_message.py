"""
A refusal holds nothing of the pattern: its message is the description and the position, and no
field, note or cause holds a code point of it. It can be logged whatever the pattern.
"""

from typing import Any

import pytest

from ltr8.iregex import IRegexConstraintError, IRegexSyntaxError, parse_iregex
from tests.helpers import refusal
from tests.test_refusal_position import REFUSALS

# Code points that no description or message of the library holds.
SECRET = "\u2603\U0001f600\ud800\u202e\n"


def everything_of(error: BaseException) -> str:
    """Each text an error shows or holds, joined: its message, repr, arguments and fields."""
    parts = [str(error), repr(error), repr(error.args), repr(vars(error))]
    parts += [repr(note) for note in getattr(error, "__notes__", [])]
    parts += [repr(error.__cause__), repr(error.__context__)]
    return " | ".join(parts)


def assert_holds_nothing_of(error: BaseException) -> None:
    held = everything_of(error)
    for c in SECRET:
        assert c not in held, hex(ord(c))
    assert error.__cause__ is None
    assert error.__context__ is None
    assert not getattr(error, "__notes__", [])


@pytest.mark.parametrize(
    ("pattern", "message"),
    [
        ("ok\n[INFO] forged log line\n\\d", "invalid I-Regexp escape (at position 26)"),
        ("\ud800", "unexpected character where an atom was expected (at position 0)"),
        ("[\ud800]", "invalid character inside a character class (at position 1)"),
        ("\\\u2028", "invalid I-Regexp escape (at position 0)"),
        ("[\\t-\u0001]", "character range is out of order (at position 1)"),
        ("\\p{L\r}", "invalid I-Regexp Unicode category (at position 0)"),
        ("\\p{" + "X" * 1000 + "}", "invalid I-Regexp Unicode category (at position 0)"),
        ("\u202e\\d", "invalid I-Regexp escape (at position 1)"),
        ("\u00e9\u00a0\U0001f600\\d", "invalid I-Regexp escape (at position 3)"),
        ("x" * 70 + "a{200000}", "pattern expands to too many states to compile (at position 71)"),
    ],
    ids=range(10),
)
def test_is_the_description_and_the_position_alone(pattern: str, message: str) -> None:
    error = refusal(pattern)
    assert str(error) == message
    assert str(error) == f"{error.description} (at position {error.position})"


# A pattern that begins with a quantifier would quantify the secret before it.
BEHIND_THE_SECRET = [row for row in REFUSALS if not row[0].startswith(("*", "{"))]


@pytest.mark.parametrize(("pattern", "description", "position"), BEHIND_THE_SECRET)
def test_holds_nothing_of_a_pattern_that_has_the_secret_before_the_fault(
    pattern: str, description: str, position: int
) -> None:
    # The secret is read as literals, then the fault: each refusing path, with text in front of it.
    prefix = "\u2603\U0001f600\u202e"
    error = refusal(prefix + pattern)
    assert error.description == description
    assert error.position == position + len(prefix)
    assert_holds_nothing_of(error)


@pytest.mark.parametrize(
    "pattern",
    [
        "\\\u2603",
        "\\\U0001f600",
        "\\\n",
        "\\\u202e",
        "[\\\u2603]",
        "[\u2603-\U0001f600-",
        "[\U0001f600-\u2603]",
        "[\u2603--]",
        "\\p{\u2603}",
        "\\P{\U0001f600\n}",
        "[\\p{\u2603\u202e}]",
        "\ud800",
        "[\ud800]",
        "\\\ud800",
        "\\p{\ud800}",
        "[\u2603",
        "(\u2603",
        "\u2603)",
        "\u2603{2,1}",
        "\u2603{" + "\u2603" * 20,
    ],
    ids=range(20),
)
def test_holds_nothing_of_a_pattern_whose_fault_is_the_secret(pattern: str) -> None:
    error = refusal(pattern)
    assert_holds_nothing_of(error)


@pytest.mark.parametrize("options", [{}, {"max_length": 8_192}])
def test_holds_nothing_of_a_pattern_refused_for_its_length(options: dict[str, Any]) -> None:
    limit = options.get("max_length", 1_024)
    with pytest.raises(IRegexConstraintError) as caught:
        parse_iregex(SECRET * limit, **options)
    assert caught.value.description == (
        f"pattern is longer than the maximum length of {limit} in code points"
    )
    assert str(caught.value) == caught.value.description
    assert_holds_nothing_of(caught.value)
    with pytest.raises(IRegexConstraintError) as shorter:
        parse_iregex(SECRET, min_length=len(SECRET) + 1)
    assert str(shorter.value) == (
        f"pattern is shorter than the minimum length of {len(SECRET) + 1} in code points"
    )
    assert_holds_nothing_of(shorter.value)


class _Odd(str):
    """A ``str`` whose own methods say what is not so: a ``str`` subclass such as ``Markup``."""

    __slots__ = ()

    def __getitem__(self, key: Any) -> Any:
        return "X" if isinstance(key, int) else _Odd("X" * len(range(*key.indices(len(self)))))

    def __repr__(self) -> str:
        return "<Odd>"

    def __len__(self) -> int:
        return 1


@pytest.mark.parametrize("pattern", ["a(b", "\\d", "a" * 80 + "(", "[a-", "ok\n\\d"])
def test_a_str_subclass_is_read_as_the_str_it_is(pattern: str) -> None:
    plain = refusal(pattern)
    odd = refusal(_Odd(pattern))
    assert str(odd) == str(plain)
    assert (odd.description, odd.position) == (plain.description, plain.position)
    assert "Odd" not in str(odd)


def test_a_pattern_that_is_a_str_subclass_is_held_as_a_str() -> None:
    regex = parse_iregex(_Odd("a(b|c)"))
    assert type(regex.pattern) is str
    assert regex.pattern == "a(b|c)"
    assert repr(regex) == "parse_iregex('a(b|c)')"
    assert regex.matches("ab")
    assert not regex.matches("ad")
    assert regex == parse_iregex("a(b|c)")
    # Its own __len__ says 1, which is no length of the pattern.
    with pytest.raises(IRegexConstraintError):
        parse_iregex(_Odd("a" * 2_000))


def _overridden() -> type[str]:
    """A ``str`` subclass that overrides every method of ``str`` that it can: each raises."""

    def raises(name: str) -> Any:
        def method(self: str, *given: Any, **keywords: Any) -> Any:
            raise AssertionError(f"the subclass's {name} was run")

        return method

    kept = {
        "__new__", "__init__", "__class__", "__getattribute__", "__init_subclass__",
        "__subclasshook__", "__dir__", "__sizeof__", "__reduce__", "__reduce_ex__",
        "__getnewargs__", "__setattr__", "__delattr__", "__doc__", "__format__",
    }  # fmt: skip
    members = {
        name: raises(name) for name in dir(str) if name not in kept and callable(getattr(str, name))
    }
    members["__format__"] = lambda self, spec: "<Odd>"
    return type("Overriding", (str,), members)


def test_the_pattern_that_is_held_is_a_plain_str_as_the_docs_say() -> None:
    overriding = _overridden()
    assert type(parse_iregex(overriding("a(b|c)")).pattern) is str
    with pytest.raises(IRegexSyntaxError):
        parse_iregex(overriding("a(b"))
    with pytest.raises(IRegexConstraintError):
        parse_iregex(overriding("a" * 2_000))
