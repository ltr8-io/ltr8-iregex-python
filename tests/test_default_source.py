"""
The source of general categories a pattern is judged by when its caller passes none: the Unicode
data of the running Python, as `unicodedata.category` answers, which speaks the two-letter aliases
a source speaks. A caller who means another version passes that version's `category`.
"""

import inspect
import unicodedata

import pytest

from ltr8.iregex import parse_iregex
from ltr8.iregex._category import REGEX_CATEGORIES

LEAVES = [name for name in REGEX_CATEGORIES if len(name) == 2]

# Each of these has had its category since long before Unicode 14.0.
SAMPLES: dict[str, int] = {
    "Lu": 0x0041,
    "Ll": 0x0061,
    "Lt": 0x01C5,
    "Lm": 0x02B0,
    "Lo": 0x05D0,
    "Mn": 0x0300,
    "Mc": 0x0903,
    "Me": 0x20DD,
    "Nd": 0x0030,
    "Nl": 0x2160,
    "No": 0x00B2,
    "Pc": 0x005F,
    "Pd": 0x002D,
    "Ps": 0x0028,
    "Pe": 0x0029,
    "Pi": 0x00AB,
    "Pf": 0x00BB,
    "Po": 0x0021,
    "Zs": 0x0020,
    "Zl": 0x2028,
    "Zp": 0x2029,
    "Sm": 0x002B,
    "Sc": 0x0024,
    "Sk": 0x005E,
    "So": 0x00A9,
    "Cc": 0x0007,
    "Cf": 0x00AD,
    "Cn": 0xFFFF,
    "Co": 0xE000,
}

# LATIN SMALL LETTER DOTLESS J, assigned in Unicode 4.1: unassigned in 3.2, a lowercase letter in
# every version a supported Python carries.
DOTLESS_J = "\u0237"


def test_is_unicodedata_category() -> None:
    default = inspect.signature(parse_iregex).parameters["general_category"].default
    assert default is unicodedata.category


@pytest.mark.parametrize(("category", "code_point"), SAMPLES.items())
def test_answers_a_code_point_of_every_two_letter_category_with_that_category(
    category: str, code_point: int
) -> None:
    assert sorted(SAMPLES) == sorted(LEAVES)
    assert unicodedata.category(chr(code_point)) == category
    assert parse_iregex(f"\\p{{{category}}}").matches(chr(code_point)) is True


@pytest.mark.parametrize(
    ("code_point", "category"),
    [(0x0, "Cc"), (0x10FFFF, "Cn"), (0x1F600, "So"), (0x10400, "Lu"), (0xF0000, "Co")],
    ids=str,
)
def test_answers_the_first_and_the_last_code_point_and_code_points_beyond_the_first_plane(
    code_point: int, category: str
) -> None:
    assert unicodedata.category(chr(code_point)) == category
    assert parse_iregex(f"\\p{{{category}}}").matches(chr(code_point)) is True
    assert parse_iregex(f"\\P{{{category}}}").matches(chr(code_point)) is False


def test_answers_a_two_letter_category_for_every_scalar_value() -> None:
    # So a pattern judged by default is never refused an answer, whichever Unicode Python carries.
    leaves = frozenset(LEAVES)
    wrong: list[str] = []
    for code_point in range(0x110000):
        if 0xD800 <= code_point <= 0xDFFF:
            continue
        answer = unicodedata.category(chr(code_point))
        if answer not in leaves:
            wrong.append(f"U+{code_point:04X} answered {answer}")
            if len(wrong) == 8:
                break
    assert wrong == []


@pytest.mark.parametrize(
    "code_point", [0x41, 0x61, 0x30, 0x5D0, 0x2160, 0x20, 0x1F600, 0xE000, 0x378], ids=hex
)
def test_is_what_a_pattern_is_judged_by_when_its_caller_passes_no_source(code_point: int) -> None:
    text = chr(code_point)
    answer = unicodedata.category(text)
    for category in ["Lu", "L", "Nd", "N", "So", "Co", "Cn", "C"]:
        expected = answer.startswith(category)
        assert parse_iregex(f"\\p{{{category}}}").matches(text) is expected, category
        assert parse_iregex(f"[\\P{{{category}}}]").matches(text) is not expected, category


def test_gives_way_to_the_category_of_another_unicode_version() -> None:
    old = unicodedata.ucd_3_2_0.category
    assert old(DOTLESS_J) == "Cn"
    assert unicodedata.category(DOTLESS_J) == "Ll"
    assert parse_iregex("\\p{L}", old).matches(DOTLESS_J) is False
    assert parse_iregex("\\p{Cn}", old).matches(DOTLESS_J) is True
    assert parse_iregex("\\p{L}").matches(DOTLESS_J) is True
    assert parse_iregex("\\p{Cn}").matches(DOTLESS_J) is False
