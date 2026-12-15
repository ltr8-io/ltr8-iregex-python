"""
Every refusal the parser makes, each reported at the code-point index of the first code point of
the construct refused, a construct cut short by the end of the pattern included.
"""

import pytest

from tests.helpers import refusal

REFUSALS = [
    ("a)", "unexpected closing parenthesis", 1),
    ("*abc", "unexpected character where an atom was expected", 0),
    ("a**", "unexpected character where an atom was expected", 2),
    ("a\\", "trailing backslash", 1),
    ("\\d", "invalid I-Regexp escape", 0),
    ("ab\\d", "invalid I-Regexp escape", 2),
    ("[\\d]", "invalid I-Regexp escape", 1),
    ("\\&", "invalid I-Regexp escape", 0),  # below the lowest metacharacter
    ("[\\~]", "invalid I-Regexp escape", 1),  # above the highest
    ("\\pL", "expected an opening brace", 0),
    ("\\p{L", "expected a closing brace", 0),
    ("\\p{", "expected a closing brace", 0),
    ("\\P{L", "expected a closing brace", 0),
    ("[\\p{L]", "expected a closing brace", 1),
    ("\\p{IsGreek}", "invalid I-Regexp Unicode category", 0),
    ("[a\\p{Foo}]", "invalid I-Regexp Unicode category", 2),
    ("\\P{Foo}", "invalid I-Regexp Unicode category", 0),
    ("[a\\P{Foo}]", "invalid I-Regexp Unicode category", 2),
    ("[a", "unterminated character class", 0),
    ("[", "unterminated character class", 0),
    ("x[a-", "unterminated character class", 1),
    ("[--", "unterminated character class", 0),
    ("[^-", "unterminated character class", 0),
    ("[a-b-", "unterminated character class", 0),
    ("[\\p{L}-", "unterminated character class", 0),
    ("[a-\\", "trailing backslash in character class", 3),
    ("[\\p", "expected an opening brace", 1),
    ("[\\p{", "expected a closing brace", 1),
    # Refused whatever follows: no range ends at a bare '-'.
    ("[a--]", "invalid character inside a character class", 3),
    ("[]", "empty character class", 0),
    ("[^]", "empty character class", 0),
    ("x[z-a]", "character range is out of order", 2),
    ("[\\--!]", "character range is out of order", 1),
    ("[\\", "trailing backslash in character class", 1),
    ("[a[]", "invalid character inside a character class", 2),
    ("a{2,1}", "quantifier bounds are out of order", 1),
    ("a{", "expected a decimal quantity", 1),
    ("a{,3}", "expected a decimal quantity", 1),
    ("a{2,x}", "expected a decimal quantity", 1),
    ("a{2,", "expected a decimal quantity", 1),
    ("a{2147483648}", "quantifier is too large", 1),
    ("a{2", "expected a closing brace", 1),
    ("a{2,3", "expected a closing brace", 1),
    ("(a", "expected a closing parenthesis", 0),
    ("a(b(c)", "expected a closing parenthesis", 1),
    ("((a)", "expected a closing parenthesis", 0),
    # Counted in code points, so a supplementary character is one.
    ("\U0001f600\\d", "invalid I-Regexp escape", 1),
    ("a{200000}", "pattern expands to too many states to compile", 1),
]


@pytest.mark.parametrize(
    ("pattern", "description", "position"), REFUSALS, ids=[ascii(row[0]) for row in REFUSALS]
)
def test_refuses_at_the_first_code_point_of_the_construct(
    pattern: str, description: str, position: int
) -> None:
    e = refusal(pattern)
    assert e.description == description
    assert e.position == position
    assert str(e) == f"{description} (at position {position})"
