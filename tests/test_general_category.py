"""
Every category RFC 9485's `IsCategory` admits, judged by the default source against one code point
of each two-letter category. Each code point's category is the same in every Unicode version a
supported Python carries, so the expectations hold whichever version that is.
"""

import pytest

from ltr8.iregex import parse_iregex
from ltr8.iregex._category import REGEX_CATEGORIES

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


def test_are_the_two_letter_categories_and_their_seven_groups() -> None:
    assert len(REGEX_CATEGORIES) == len(SAMPLES) + 7


@pytest.mark.parametrize("category", REGEX_CATEGORIES)
def test_each_match_exactly_their_own_code_points(category: str) -> None:
    within = parse_iregex(f"\\p{{{category}}}")
    outside = parse_iregex(f"\\P{{{category}}}")
    for name, code_point in SAMPLES.items():
        member = name.startswith(category)
        text = chr(code_point)
        assert within.matches(text) is member, f"{category} against {name}"
        assert outside.matches(text) is not member, f"{category} against {name}"
