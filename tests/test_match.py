"""
`IRegex.matches`: full-match (whole-string) I-Regexp matching (RFC 9485 §3, XSD Boolean
semantics). Covers the combinators and quantifiers, Unicode category and code-point handling,
I-Regexp's own quirks (anchors are literals, `.` excludes line terminators), and, the point of a
Thompson NFA / Pike VM, that a pattern which hangs a backtracking engine runs in linear time here.
"""

import time

import pytest

from ltr8.iregex import parse_iregex


def matches(pattern: str, text: str) -> bool:
    return parse_iregex(pattern).matches(text)


def test_matches_the_whole_string_never_a_substring() -> None:
    assert matches("abc", "abc") is True
    assert matches("abc", "abcd") is False
    assert matches("abc", "ab") is False
    assert matches("abc", "xabc") is False


def test_handles_alternation_and_grouping() -> None:
    assert matches("a|b|c", "b") is True
    assert matches("a|b|c", "d") is False
    assert matches("(ab)+", "abab") is True
    assert matches("(ab)+", "aba") is False
    assert matches("(a|b)*c", "aabbc") is True
    assert matches("(a|b)*c", "c") is True
    assert matches("(a|b)*c", "aab") is False


def test_handles_every_quantifier_form() -> None:
    assert matches("a*", "") is True
    assert matches("a*", "aaa") is True
    assert matches("a+", "") is False
    assert matches("a+", "aaa") is True
    assert matches("colou?r", "color") is True
    assert matches("colou?r", "colour") is True
    assert matches("colou?r", "colouur") is False
    assert matches("a{2,3}", "aa") is True
    assert matches("a{2,3}", "aaa") is True
    assert matches("a{2,3}", "a") is False
    assert matches("a{2,3}", "aaaa") is False
    assert matches("a{2,}", "aaaaa") is True
    assert matches("a{3}", "aaa") is True


def test_handles_character_classes_and_dot() -> None:
    assert matches("[a-z]+", "abc") is True
    assert matches("[a-z]+", "abc1") is False
    assert matches("[a-z]+", "") is False
    assert matches("[^0-9]", "a") is True
    assert matches("[^0-9]", "5") is False
    assert matches("a.c", "abc") is True
    assert matches("a.c", "a c") is True
    assert matches("a.c", "a\nc") is False  # '.' excludes line terminators
    assert matches(".", "\n") is False
    assert matches(".", "\r") is False
    assert matches(".", "") is False


def test_resolves_category_escapes_against_unicode_general_categories() -> None:
    assert matches("\\p{Nd}+", "2026") is True
    assert matches("\\p{Nd}", "\u0665") is True  # Arabic-Indic digit five is also Nd
    assert matches("\\p{Nd}+", "12a") is False
    assert matches("\\p{Lu}\\p{Ll}*", "Hello") is True
    assert matches("\\p{Lu}\\p{Ll}*", "hello") is False  # must start uppercase
    assert matches("\\P{Nd}", "a") is True
    assert matches("\\P{Nd}", "5") is False


def test_treats_code_points_as_the_unit_of_matching() -> None:
    assert matches("caf\u00e9", "caf\u00e9") is True  # accented literal
    assert matches("\U0001f600+", "\U0001f600\U0001f600") is True  # supplementary-plane atom
    assert matches("\U0001f600+", "\U0001f600x") is False
    assert matches(".", "\U0001f600") is True  # one atom, not two UTF-16 units


def test_treats_anchors_as_literals_and_matches_the_empty_pattern_only_against_empty() -> None:
    assert matches("^a$", "^a$") is True
    assert matches("^a$", "a") is False
    assert matches("", "") is True
    assert matches("", "x") is False


def test_matches_classes_of_single_characters_categories_and_escapes() -> None:
    assert matches("[a_]+", "a_a") is True
    assert matches("[a_]", "b") is False
    assert matches("[\\p{L}_]+", "Ab_") is True
    assert matches("[\\p{L}_]", "1") is False
    assert matches("[\\]\\-\\\\]+", "]-\\") is True
    assert matches("[\\]\\-\\\\]", "a") is False
    assert matches("[^\\p{Nd}a]", "b") is True
    assert matches("[^\\p{Nd}a]", "7") is False


def test_matches_empty_branches_and_groups_and_nested_quantifiers() -> None:
    assert matches("|", "") is True
    assert matches("|", "a") is False
    assert matches("()", "") is True
    assert matches("()", "a") is False
    assert matches("(a*)*", "") is True
    assert matches("(a*)*", "aaa") is True
    assert matches("(a*)*", "ab") is False
    assert matches("(a{0})*", "") is True
    assert matches("(a{0})*", "a") is False
    assert matches("(a|)*", "") is True
    assert matches("(a|)*", "aa") is True
    assert matches("(a|)*", "b") is False


def test_reads_a_hyphen_first_or_last_in_a_class_as_a_literal() -> None:
    assert matches("[--]", "-") is True
    assert matches("[--]", "a") is False
    assert matches("[--]", "--") is False
    assert matches("[^-]", "a") is True
    assert matches("[^-]", "-") is False
    assert matches("[\\p{L}-]", "-") is True
    assert matches("[\\p{L}-]", "x") is True
    assert matches("[\\p{L}-]", "1") is False


@pytest.mark.parametrize("meta", "()*+-.?[\\]^{|}")
def test_escapes_every_metacharacter_to_itself(meta: str) -> None:
    escaped = f"\\{meta}"
    assert matches(escaped, meta) is True
    assert matches(f"[{escaped}]", meta) is True
    assert matches(escaped, "a") is False


# NormalChar and CCchar run to the surrogates and resume after them; each edge is an ordinary
# character.
@pytest.mark.parametrize(
    "code_point",
    [0x00, 0x27, 0x2C, 0x2F, 0x3E, 0x40, 0x5A, 0x5E, 0x7A, 0x7E, 0xD7FF, 0xE000, 0x10FFFF],
    ids=hex,
)
def test_admits_the_rfcs_character_ranges_at_their_edges(code_point: int) -> None:
    c = chr(code_point)
    assert matches(c, c) is True
    assert matches(f"[a{c}]", c) is True


def test_admits_the_rfcs_class_characters_beside_the_edges() -> None:
    assert matches("[.]", ".") is True
    assert matches("[\\P{L}]+", "1 !") is True
    assert matches("[\\P{L}]", "a") is False
    assert matches("[\ud7ff-\ue000]", "\ue000") is True


def test_decodes_the_control_escapes() -> None:
    assert matches("a\\nb\\rc\\td", "a\nb\rc\td") is True
    assert matches("\\n", "n") is False
    assert matches("[\\t\\n]+", "\t\n\t") is True


def test_reuses_the_compiled_program_across_repeated_calls_to_the_same_iregex() -> None:
    regex = parse_iregex("a{2,4}b")
    assert regex.matches("aaab") is True
    assert regex.matches("ab") is False
    assert regex.matches("aaaab") is True
    assert regex.matches("aaaaab") is False


def test_runs_in_linear_time_on_a_pattern_that_hangs_a_backtracking_engine() -> None:
    # (a+)+b over a long run of 'a' with no 'b' is a classic catastrophic-backtracking case; a
    # Thompson NFA / Pike VM decides it without exponential blow-up. The bound allows for a slow
    # interpreter: backtracking over 2,000 characters would take longer than the universe has.
    text = "a" * 2000
    start = time.perf_counter()
    assert matches("(a+)+b", text) is False
    assert matches("(a+)+b", text + "b") is True
    assert time.perf_counter() - start < 30
