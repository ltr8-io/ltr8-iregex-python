"""
The thread lists and closure stack of a match are bounded by its program and stay within that
bound, so a pattern whose epsilon closure is as deep as the program matches without outgrowing
them, and the two ways of matching a program answer alike.
"""

import unicodedata

import pytest

from ltr8.iregex import parse_iregex
from ltr8.iregex._nfa import MAX_INSTRUCTIONS, compile_nfa, size_of
from ltr8.iregex._parse import Alternation, Group, Literal, RegexNode, Repeat, Sequence, parse_tree
from ltr8.iregex._pike import match_threads
from tests.helpers import Random

QUANTIFIERS = ["", "", "?", "*", "+", "{2}", "{0,2}", "{1,}"]


def random_pattern(rnd: Random, depth: int) -> str:
    out = ""
    branches = 1 + rnd.next_int(3)
    for b in range(branches):
        if b > 0:
            out += "|"
        pieces = rnd.next_int(4)
        for _ in range(pieces):
            atom = rnd.next_int(4 if depth > 0 else 3)
            if atom == 0:
                out += "a"
            elif atom == 1:
                out += "b"
            elif atom == 2:
                out += "()"
            else:
                out += f"({random_pattern(rnd, depth - 1)})"
            out += QUANTIFIERS[rnd.next_int(8)]
    return out


def ends(node: RegexNode, text: str, starts: set[int]) -> set[int]:
    """The positions of `text` at which a match of `node` begun at one of `starts` can end."""
    match node:
        case Literal(code_point=code_point):
            return {s + 1 for s in starts if s < len(text) and ord(text[s]) == code_point}
        case Group(body=body):
            return ends(body, text, starts)
        case Sequence(pieces=pieces):
            reached = set(starts)
            for piece in pieces:
                reached = ends(piece, text, reached)
            return reached
        case Alternation(alternatives=alternatives):
            out: set[int] = set()
            for branch in alternatives:
                out |= ends(branch, text, starts)
            return out
        case Repeat(atom=atom, min=low, max=high):
            reached = set(starts)
            for _ in range(low):
                reached = ends(atom, text, reached)
            out = set(reached)
            optional = len(text) + 1 if high is None else high - low
            for _ in range(optional):
                reached = ends(atom, text, reached)
                out |= reached
            return out
        case _:
            raise AssertionError(f"not generated: {type(node).__name__}")


def all_inputs() -> list[str]:
    inputs = [""]
    for length in range(1, 5):
        for bits in range(1 << length):
            inputs.append("".join("a" if (bits >> i) & 1 == 0 else "b" for i in range(length)))
    return inputs


@pytest.mark.parametrize("choices", [1, 2, 1000, MAX_INSTRUCTIONS - 1])
def test_a_closure_as_deep_as_a_program_of_choices_matches(choices: int) -> None:
    # (()?){k} compiles to k choices whose two arms both lead to the next, then the accepting
    # instruction: each choice expanded leaves the closure stack one deeper, so it reaches the
    # program's size.
    pattern = f"(()?){{{choices}}}"
    assert size_of(parse_tree(pattern)) + 1 == choices + 1
    regex = parse_iregex(pattern)
    assert regex.matches("") is True
    assert regex.matches("a") is False


@pytest.mark.parametrize("beside", ["", "|c{32}", "|c{64}", "|c{256}"], ids=repr)
def test_random_patterns_match_the_language_of_their_tree(beside: str) -> None:
    # Random patterns over a and b rich in empty groups, empty branches and nested quantifiers, the
    # shapes that make deep closures, each matched against every input of up to four characters
    # and compared with the set of positions the pattern's tree reaches. Each is matched alone and
    # as a branch beside a run of c's long enough to carry the program onto each way of matching,
    # and by thread lists whatever its size.
    inputs = all_inputs()
    rnd = Random(9485)
    matched = 0
    for _ in range(1000):
        pattern = random_pattern(rnd, 3) if beside == "" else f"({random_pattern(rnd, 3)}){beside}"
        tree = parse_tree(pattern)
        regex = parse_iregex(pattern)
        program = compile_nfa(tree, pattern, unicodedata.category)
        for text in inputs:
            expected = len(text) in ends(tree, text, {0})
            assert regex.matches(text) is expected, f'"{pattern}" on "{text}"'
            assert match_threads(program, text) is expected, f'"{pattern}" on "{text}" by threads'
            matched += 1 if expected else 0
    assert matched > 1000
    assert matched < 1000 * len(inputs) / 2
