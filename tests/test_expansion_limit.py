"""
The expansion limit is judged where a pattern is parsed, agrees exactly with the automaton the
pattern compiles to, and is refused at the construct that crosses it; `matches` never meets it.
"""

import pytest

from ltr8.iregex import parse_iregex
from ltr8.iregex._nfa import MAX_INSTRUCTIONS, size_of
from ltr8.iregex._parse import parse_tree
from tests.helpers import Random, matcher_of_any, refusal

TOO_LARGE = "pattern expands to too many states to compile"


def sized(pattern: str) -> int:
    """The instructions `pattern` compiles to, the final accepting one included."""
    return size_of(parse_tree(pattern)) + 1


def random_pattern(rnd: Random, depth: int) -> str:
    out = ""
    branches = 1 + rnd.next_int(3)
    for b in range(branches):
        if b > 0:
            out += "|"
        pieces = rnd.next_int(4)
        for _ in range(pieces):
            if depth > 0 and rnd.next_int(3) == 0:
                out += f"({random_pattern(rnd, depth - 1)})"
            else:
                out += ["a", ".", "[a-c]", "\\p{L}"][rnd.next_int(4)]
            match rnd.next_int(7):
                case 0:
                    pass
                case 1:
                    out += "*"
                case 2:
                    out += "+"
                case 3:
                    out += "?"
                case 4:
                    out += f"{{{rnd.next_int(120)}}}"
                case 5:
                    out += f"{{{rnd.next_int(60)},}}"
                case _:
                    low = rnd.next_int(60)
                    out += f"{{{low},{low + rnd.next_int(60)}}}"
    return out


# Each exactly at the limit of 200,000 instructions, the final accepting one included.
@pytest.mark.parametrize(
    "pattern",
    [
        "a{199999}",  # 199,999 copies
        "a{1,100000}",  # 1 + 99,999 optional copies of two instructions each
        "(a{199997})*",  # a star is its atom and two
        "(a{1000}){199}a{999}",
        "a{199996}|b",  # an alternation adds a choice and a jump per branch but the last
        "[a-z]{199999}",
    ],
)
def test_accepts_a_pattern_at_the_limit(pattern: str) -> None:
    regex = parse_iregex(pattern)
    assert sized(pattern) == MAX_INSTRUCTIONS
    assert regex.matches("bbb") is False


@pytest.mark.parametrize(
    ("pattern", "position"),
    [
        ("a{200000}", 1),
        ("a{2,100001}", 1),
        ("(a{199998})*", 11),
        ("(a{1000}){199}a{1000}", 15),
        ("a{199997}|b", 10),  # the last branch's own instruction crosses
        ("a{199999}b", 9),  # a character, not a repetition, crosses
        ("a{199999}.", 9),
        ("a{199999}\\p{L}", 9),
        ("a{199999}[bc]", 9),
        ("[a-z]{200000}", 5),
    ],
)
def test_refuses_one_past_the_limit_at_the_construct_that_crosses(
    pattern: str, position: int
) -> None:
    assert sized(pattern) == MAX_INSTRUCTIONS + 1
    e = refusal(pattern)
    assert e.description == TOO_LARGE
    assert e.position == position


@pytest.mark.parametrize(
    ("pattern", "position"),
    [
        ("(a{1000}){1000}", 9),  # the inner repeat fits; the outer's copies cross
        ("(a{300000}){2}", 2),  # the inner repeat crosses on its own
        ("a{0,1000000}", 1),
        ("x((ab){1000}){1000}", 13),
        ("a{199998}|b", 9),  # the first branch's jump crosses, which is its '|'
        ("(a{199998}|b)", 10),
        ("a{199997}|b|c", 11),  # the second branch's choice crosses, which is its '|'
        ("a{199999}(b)?", 12),  # an optional atom's choice is its quantifier's
        ("a{199998}(bc)?", 10),  # the first copy of an optional atom is the atom's own
        # Capped while sized, so three levels of the largest quantity are judged without
        # multiplying them out.
        ("((a{2147483647}){2147483647}){2147483647}", 3),
    ],
)
def test_refuses_at_the_construct_that_crosses(pattern: str, position: int) -> None:
    e = refusal(pattern)
    assert e.description == TOO_LARGE
    assert e.position == position


def test_compiles_a_repeat_of_zero_to_nothing_however_large_its_atom() -> None:
    regex = parse_iregex("x(a{1000000}){0}((a{1000}){1000}){0}")
    assert regex.matches("x") is True
    assert regex.matches("xa") is False


# An atom that compiles to nothing, repeated an exact number of times, costs nothing however large
# the number: the first three patterns size to at most one instruction, where a builder that walked
# the atom once per copy would walk at least 2,147,483,647 copies. An atom holding only atoms that
# compile to nothing costs its own instructions per copy: `(()|)` is two, so `(()|){99999}` is
# 199,998, within the limit. An optional copy costs its SPLIT whatever its atom, so
# `(){0,2147483647}` is refused as any atom's would be.
@pytest.mark.parametrize(
    "pattern",
    ["(){2147483647}", "((){2147483647}){2147483647}", "x(a{0}){2147483647}", "(()|){99999}"],
)
def test_repeats_an_atom_that_compiles_to_nothing_at_no_cost(pattern: str) -> None:
    regex = parse_iregex(pattern)
    assert regex.matches("x" if pattern.startswith("x") else "") is True
    assert regex.matches("a") is False


def test_charges_a_copy_the_instructions_it_adds_not_the_length_of_its_atom() -> None:
    # Longer than any max_length admits, so that a walk of the atom for each copy would not finish.
    matches = matcher_of_any(f"({'()' * 100_000}a){{199998}}")
    assert matches("a" * 199_998) is True
    assert matches("a" * 199_997) is False


def test_matches_a_pattern_at_the_limit_without_raising() -> None:
    regex = parse_iregex("a{1,100000}")
    assert regex.matches("a") is True
    assert regex.matches("a" * 100_000) is True
    assert regex.matches("a" * 100_001) is False
    assert regex.matches("") is False


def test_builds_the_size_it_judged() -> None:
    # Random patterns of nested groups, alternations and quantifiers, sized about the limit. The
    # compiler raises an AssertionError where the size judged and its builder disagree, so a
    # pattern accepted here compiled to exactly the size judged, and one refused was judged past
    # the limit.
    rnd = Random(9485)
    accepted = 0
    refused = 0
    for _ in range(2000):
        pattern = random_pattern(rnd, 3)
        if sized(pattern) <= MAX_INSTRUCTIONS:
            parse_iregex(pattern).matches("ab")
            accepted += 1
        else:
            assert refusal(pattern).description == TOO_LARGE, pattern
            refused += 1
    assert accepted > 200, f"accepted {accepted}, refused {refused}"
    assert refused > 200, f"accepted {accepted}, refused {refused}"
