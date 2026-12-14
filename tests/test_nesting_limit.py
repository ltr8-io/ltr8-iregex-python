"""
Groups nest at most `MAX_NESTING` deep, refused past that where the pattern is parsed, and neither
a pattern nested to the limit nor a long run of any other construct takes more stack than a small
one has: no `RecursionError` escapes a parse or a match.
"""

import pytest

from ltr8.iregex._parse import MAX_NESTING
from tests.helpers import longest, matcher_of_any, on_a_small_stack, refusal

D = MAX_NESTING
N = 100_000

# Nested to the limit, with a quantifier, a branch or a sequence on every level.
NESTED_TO_THE_LIMIT = [
    ("a star on every level", "(" * D + "a" + ")*" * D, "aa"),
    ("an option on every level", "(" * D + "a" + ")?" * D, "a"),
    ("an exact count on every level", "(" * D + "a" + "){1}" * D, "a"),
    ("a range on every level", "(" * D + "a" + "){0,1}" * D, ""),
    ("a branch on every level", "(b" * D + "a" + "|c)*" * D, "bbc"),
    ("a sequence on every level", "(" * D + "a" + "b)*" * D, "bb"),
    ("groups alone", "(" * D + "a" + ")" * D, "a"),
]

# 100,000 of one construct side by side, each pattern within the expansion limit, and an input it
# matches. No `max_length` admits a pattern so long, and one that is admitted could take a little
# stack for each construct unseen.
LONG_RUNS = [
    ("branches", "|" * (N - 1), ""),
    ("pieces of a sequence", "a" * N, "a" * N),
    ("groups", "(a)" * N, "a" * N),
    ("groups compiling to nothing", "()" * N, ""),
    ("quantified pieces", "a?" * (N - 1), "a"),
    ("escapes", "\\." * N, "." * N),
    ("category escapes", "\\p{L}" * N, "a" * N),
    ("class members, categories", "[" + "\\p{Nd}" * N + "a]", "a"),
    ("class members, ranges", "[" + "b-c" * N + "a]", "a"),
]


@pytest.mark.parametrize(
    ("pattern", "text"),
    [(pattern, text) for _, pattern, text in NESTED_TO_THE_LIMIT],
    ids=[name for name, _, _ in NESTED_TO_THE_LIMIT],
)
def test_a_pattern_nested_to_the_limit_parses_and_matches_on_a_small_stack(
    pattern: str, text: str
) -> None:
    def task() -> None:
        regex = longest(pattern)
        assert regex.matches(text) is True
        assert regex.matches("x") is False

    on_a_small_stack(task)


@pytest.mark.parametrize("prefix", ["", "a", "x|", "[a](b)"], ids=repr)
def test_one_level_past_the_limit_is_refused_at_the_group_that_crosses(prefix: str) -> None:
    depth = MAX_NESTING + 1
    e = refusal(prefix + "(" * depth + "a" + ")" * depth, longest)
    assert e.description == "groups are nested too deeply"
    assert e.position == len(prefix) + MAX_NESTING


@pytest.mark.parametrize("siblings", [1, 2, 3])
def test_the_limit_counts_open_groups_not_groups(siblings: int) -> None:
    nested = "(" * D + "a" + ")" * D
    assert longest(nested * siblings).matches("a" * siblings) is True


@pytest.mark.parametrize("depth", [MAX_NESTING + 1, 100_000])
def test_a_nest_is_refused_on_a_small_stack(depth: int) -> None:
    def task() -> None:
        nest = "(" * depth + "a" + ")" * depth
        assert refusal(nest, matcher_of_any).position == MAX_NESTING

    on_a_small_stack(task)


@pytest.mark.parametrize(
    ("pattern", "text"),
    [(pattern, text) for _, pattern, text in LONG_RUNS],
    ids=[name for name, _, _ in LONG_RUNS],
)
def test_no_other_construct_takes_stack_per_element(pattern: str, text: str) -> None:
    def task() -> None:
        assert matcher_of_any(pattern)(text) is True

    on_a_small_stack(task)
