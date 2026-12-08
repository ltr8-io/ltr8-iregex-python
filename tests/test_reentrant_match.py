"""
A category source runs inside `matches` and may itself match, on the same pattern or another: the
inner match and the outer one each answer as if alone, and an error from the source leaves the next
match answering correctly. The patterns run on both the set-of-bits and the thread-list path.
"""

import unicodedata

import pytest

from ltr8.iregex import IRegex, parse_iregex

OTHER = parse_iregex("(\\p{L}|[0-9]){0,70}")


def inputs(alphabet: str, max_length: int) -> list[str]:
    """Every string over `alphabet` of at most `max_length` characters."""
    out = [""]
    longest = [""]
    for _ in range(max_length):
        longest = [prefix + c for prefix in longest for c in alphabet]
        out += longest
    return out


@pytest.mark.parametrize(
    "pattern",
    [
        "(\\p{Lu}|[a-z])+[0-9]?",
        "(\\p{L}\\p{N}?){1,3}",
        "\\p{Lu}[a-z]*|[a-z]\\p{Ll}{0,70}",
        "(\\p{Lu}|[a-z]){0,40}[0-9]?\\p{Ll}?",
        "(\\p{Lu}|[a-z]){0,300}[0-9]?\\p{Ll}?",
    ],
)
def test_a_source_that_matches_within_a_match_changes_no_answer(pattern: str) -> None:
    plain = parse_iregex(pattern)
    depth = 0
    itself: list[IRegex] = []

    def source(ch: str) -> str:
        nonlocal depth
        if depth < 2:
            depth += 1
            try:
                assert itself[0].matches("Ab1") is plain.matches("Ab1")
                assert OTHER.matches("b1A") is True
            finally:
                depth -= 1
        return unicodedata.category(ch)

    regex = parse_iregex(pattern, source)
    itself.append(regex)
    for text in inputs("Ab1", 4):
        assert regex.matches(text) is plain.matches(text), f'"{pattern}" on "{text}"'


@pytest.mark.parametrize("pattern", ["(\\p{Lu}|[a-z])+[0-9]?", "\\p{Lu}[a-z]*|[a-z]\\p{Ll}{0,70}"])
def test_a_match_after_the_source_raises_answers_correctly(pattern: str) -> None:
    plain = parse_iregex(pattern)

    def source(ch: str) -> str:
        if ch == "!":
            raise TypeError("no table")
        return "Cs" if ch == "?" else unicodedata.category(ch)

    raising = parse_iregex(pattern, source)
    for text in inputs("Ab1", 4):
        with pytest.raises(TypeError):
            raising.matches(f"a!{text}")
        with pytest.raises(
            ValueError, match=r"^the general category source returned 'Cs' "
        ) as caught:
            raising.matches(f"a?{text}")
        assert type(caught.value) is ValueError
        assert raising.matches(text) is plain.matches(text), f'"{pattern}" on "{text}"'
