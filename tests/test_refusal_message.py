"""
A refusal's message and description can be logged whatever the pattern: what they quote of it
cannot break a line or reorder one, and the message is of bounded length, while `pattern` is the
pattern whole.
"""

from typing import Any

import pytest

from ltr8.iregex import IRegexConstraintError, IRegexSyntaxError, parse_iregex
from tests.helpers import matcher_of_any, refusal


def escape_of(code_point: int) -> str:
    return f"\\u{code_point:04X}"


MESSAGES = [
    (
        "ok\n[INFO] forged log line\n\\d",
        (
            "'\\d' is not a valid I-Regexp escape (at position 26 in"
            ' "ok\\u000A[INFO] forged log line\\u000A\\d")'
        ),
    ),
    # RFC 9485's character ranges exclude the surrogates, so a lone one is no character of a
    # pattern.
    ("\ud800", "unexpected '\\uD800' where an atom was expected (at position 0 in \"\\uD800\")"),
    ("a\udc00", "unexpected '\\uDC00' where an atom was expected (at position 1 in \"a\\uDC00\")"),
    (
        "[\ud800]",
        "'\\uD800' is not valid inside a character class (at position 1 in \"[\\uD800]\")",
    ),
    ("\\\u2028", "'\\\\u2028' is not a valid I-Regexp escape (at position 0 in \"\\\\u2028\")"),
    (
        "[\\t-\u0001]",
        "character range '\\u0009-\\u0001' is out of order (at position 1 in \"[\\t-\\u0001]\")",
    ),
    (
        "\\p{L\r}",
        (
            "'\\p{L\\u000D}' is not a valid I-Regexp Unicode category"
            ' (at position 0 in "\\p{L\\u000D}")'
        ),
    ),
    (
        "\\p{" + "X" * 1000 + "}",
        (
            "'\\p{" + "X" * 16 + "...}' is not a valid I-Regexp Unicode category (at position 0 in"
            ' "\\p{' + "X" * 61 + '...")'
        ),
    ),
    # A right-to-left override would display what follows it backwards, the rest of the message
    # included.
    ("\u202e\\d", "'\\d' is not a valid I-Regexp escape (at position 1 in \"\\u202E\\d\")"),
    # Printable characters outside ASCII are shown as they are.
    (
        "\u00e9\u00a0\U0001f600\\d",
        "'\\d' is not a valid I-Regexp escape (at position 3 in \"\u00e9\u00a0\U0001f600\\d\")",
    ),
]


@pytest.mark.parametrize(("pattern", "message"), MESSAGES, ids=range(len(MESSAGES)))
def test_quotes_the_pattern_shown_safely(pattern: str, message: str) -> None:
    e = refusal(pattern)
    assert str(e) == message
    assert e.pattern == pattern


# Each code point that can end or forge a line of a log, in a pattern and in a description.
@pytest.mark.parametrize(
    "code_point",
    [0x00, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x1B, 0x1F, 0x7F, 0x80, 0x85, 0x9F, 0x2028, 0x2029],
    ids=escape_of,
)
def test_shows_a_code_point_which_can_break_a_line_as_its_escape(code_point: int) -> None:
    c = chr(code_point)
    shown = escape_of(code_point)
    e = refusal(f"{c}\\{c}")
    assert e.description == f"'\\{shown}' is not a valid I-Regexp escape"
    assert str(e) == f'{e.description} (at position 1 in "{shown}\\{shown}")'
    assert c not in str(e)


# Each code point with Unicode's Bidi_Control property, which changes the order the text about it
# is shown in.
@pytest.mark.parametrize(
    "code_point",
    [
        0x061C,
        0x200E,
        0x200F,
        0x202A,
        0x202B,
        0x202C,
        0x202D,
        0x202E,
        0x2066,
        0x2067,
        0x2068,
        0x2069,
    ],
    ids=escape_of,
)
def test_shows_a_bidirectional_control_as_its_escape(code_point: int) -> None:
    c = chr(code_point)
    shown = escape_of(code_point)
    e = refusal(f"{c}\\{c}")
    assert e.description == f"'\\{shown}' is not a valid I-Regexp escape"
    assert str(e) == f'{e.description} (at position 1 in "{shown}\\{shown}")'
    assert c not in str(e)


# The code points on either side of the bidirectional controls, none of which reorders text.
@pytest.mark.parametrize(
    "code_point", [0x061B, 0x061D, 0x200D, 0x2010, 0x202F, 0x2065, 0x206A], ids=escape_of
)
def test_shows_a_code_point_beside_a_bidirectional_control_as_it_is(code_point: int) -> None:
    c = chr(code_point)
    e = refusal(f"{c}\\{c}")
    assert e.description == f"'\\{c}' is not a valid I-Regexp escape"
    assert str(e) == f'{e.description} (at position 1 in "{c}\\{c}")'


SMILE = "\U0001f600"
LONG_PATTERNS = [
    ("a" * 62 + "\\d", 62, "a" * 62 + "\\d"),
    ("a" * 63 + "\\d", 63, "..." + "a" * 62 + "\\d"),
    ("\\d" + "b" * 100, 0, "\\d" + "b" * 62 + "..."),
    ("a" * 100 + "\\d" + "b" * 100, 100, "..." + "a" * 32 + "\\d" + "b" * 30 + "..."),
    (SMILE * 100 + "\\d", 100, "..." + SMILE * 62 + "\\d"),
    ("a" * 1_000_000 + "\\d", 1_000_000, "..." + "a" * 62 + "\\d"),
]


# A pattern longer than 64 code points is shown as 64 about the position, a cut end marked; the last
# is longer than any max_length admits.
@pytest.mark.parametrize(
    ("pattern", "position", "shown"), LONG_PATTERNS, ids=range(len(LONG_PATTERNS))
)
def test_shows_a_long_pattern_about_the_position(pattern: str, position: int, shown: str) -> None:
    e = refusal(pattern, matcher_of_any)
    assert e.position == position
    assert str(e) == f"'\\d' is not a valid I-Regexp escape (at position {position} in \"{shown}\")"
    assert e.pattern == pattern


def test_shows_the_end_of_a_long_pattern_refused_for_its_expansion() -> None:
    e = refusal("x" * 70 + "a{200000}")
    assert str(e) == (
        "pattern expands to too many states to compile (at position 71 in"
        ' "...' + "x" * 55 + 'a{200000}")'
    )


class _Odd(str):
    """A ``str`` whose own methods say what is not so: a ``str`` subclass such as ``Markup``."""

    __slots__ = ()

    def __getitem__(self, key: Any) -> Any:
        return "X" if isinstance(key, int) else _Odd("X" * len(range(*key.indices(len(self)))))

    def __repr__(self) -> str:
        return "<Odd>"

    def translate(self, table: Any) -> str:
        return "<translate>"


@pytest.mark.parametrize("pattern", ["a(b", "\\d", "a" * 80 + "(", "[a-", "ok\n\\d"])
def test_a_str_subclass_is_read_as_the_str_it_is(pattern: str) -> None:
    plain = refusal(pattern)
    odd = refusal(_Odd(pattern))
    assert str(odd) == str(plain)
    assert (odd.description, odd.position) == (plain.description, plain.position)
    assert type(odd.pattern) is str
    assert odd.pattern == pattern
    assert "Odd" not in str(odd)
    assert "translate" not in str(odd)


def test_a_pattern_that_is_a_str_subclass_is_held_as_a_str() -> None:
    regex = parse_iregex(_Odd("a(b|c)"))
    assert type(regex.pattern) is str
    assert regex.pattern == "a(b|c)"
    assert repr(regex) == "parse_iregex('a(b|c)')"
    assert regex.matches("ab")
    assert not regex.matches("ad")
    assert regex == parse_iregex("a(b|c)")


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


def test_the_pattern_that_is_held_is_whole_and_a_plain_str_as_the_docs_say() -> None:
    overriding = _overridden()
    assert type(parse_iregex(overriding("a(b|c)")).pattern) is str
    with pytest.raises(IRegexSyntaxError) as syntax:
        parse_iregex(overriding("a(b"))
    with pytest.raises(IRegexConstraintError) as constraint:
        parse_iregex(overriding("a" * 2_000))
    for held, pattern in ((syntax.value.pattern, "a(b"), (constraint.value.pattern, "a" * 2_000)):
        assert type(held) is str
        assert held == pattern
