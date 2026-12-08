"""
A program is matched by a set of bits while it has at most 256 stopping instructions, and by
thread lists past that: each side of the boundary answers alike. The counts about 32 and 64 are
where a set of bits held in machine words would move to another word, the accepting instruction
landing on the last bit of a word included, which an arbitrary-precision set must not notice.
`test_closure_stack.py` compares the paths on random patterns.
"""

from collections.abc import Callable
from functools import partial

import pytest

from ltr8.iregex import parse_iregex
from ltr8.iregex._category import REGEX_CATEGORIES
from ltr8.iregex._nfa import CONSUME, MATCH, compile_nfa
from ltr8.iregex._parse import parse_tree
from ltr8.iregex._pike import match_threads
from tests.helpers import Random

LEAVES = [name for name in REGEX_CATEGORIES if len(name) == 2]
QUANTIFIERS = ["", "", "?", "*", "+", "{2}", "{0,2}", "{1,3}"]
ALPHABET = "aA1"


def category_of(ch: str) -> str:
    """The category each character is given: a pseudo-random one, the same on every host."""
    code_point = ord(ch)
    return LEAVES[(code_point * 31 + (code_point >> 3)) % len(LEAVES)]


def random_escape(rnd: Random) -> str:
    escape = "\\p" if rnd.next_boolean() else "\\P"
    return f"{escape}{{{REGEX_CATEGORIES[rnd.next_int(len(REGEX_CATEGORIES))]}}}"


def random_class(rnd: Random) -> str:
    out = "[^" if rnd.next_int(4) == 0 else "["
    for _ in range(1 + rnd.next_int(3)):
        match rnd.next_int(3):
            case 0:
                out += ALPHABET[rnd.next_int(len(ALPHABET))]
            case 1:
                out += "b-z"
            case _:
                out += random_escape(rnd)
    return out + "]"


def random_pattern(rnd: Random, depth: int) -> str:
    out = ""
    for b in range(1 + rnd.next_int(3)):
        if b > 0:
            out += "|"
        for _ in range(1 + rnd.next_int(3)):
            match rnd.next_int(6 if depth > 0 else 5):
                case 0:
                    out += ALPHABET[rnd.next_int(len(ALPHABET))]
                case 1:
                    out += "."
                case 2 | 3:
                    out += random_escape(rnd)
                case 4:
                    out += random_class(rnd)
                case _:
                    out += f"({random_pattern(rnd, depth - 1)})"
            out += QUANTIFIERS[rnd.next_int(len(QUANTIFIERS))]
    return out


def every_input(max_length: int) -> list[str]:
    """Every string over `ALPHABET` of at most `max_length` characters, shorter first."""
    out = [""]
    longest = [""]
    for _ in range(max_length):
        longest = [prefix + c for prefix in longest for c in ALPHABET]
        out += longest
    return out


class Asked:
    """A category source that records each character it is asked about."""

    def __init__(self) -> None:
        self.log: list[str] = []

    def __call__(self, ch: str) -> str:
        self.log.append(ch)
        return category_of(ch)


def ask_each(
    match: Callable[[str], bool], asked: Asked, inputs: list[str]
) -> tuple[dict[str, bool], dict[str, list[str]]]:
    """By input, the verdict of `match` and the characters `asked` was asked about meanwhile."""
    verdicts: dict[str, bool] = {}
    logs: dict[str, list[str]] = {}
    for text in inputs:
        asked.log.clear()
        verdicts[text] = match(text)
        logs[text] = list(asked.log)
    return verdicts, logs


def last_step(logs: dict[str, list[str]], text: str) -> list[str]:
    """
    The questions the last step of matching `text` asked: what it asked beyond the match of `text`
    less its last character, all of whose questions it asked first, in the same order.
    """
    before = logs[text[:-1]]
    assert logs[text][: len(before)] == before, text
    return logs[text][len(before) :]


@pytest.mark.parametrize("count", [1, 30, 31, 32, 33, 62, 63, 64, 65, 127, 128, 254, 255, 256, 257])
def test_a_run_of_one_character_matches_its_length_only(count: int) -> None:
    regex = parse_iregex(f"a{{{count}}}")
    assert regex.matches("a" * count) is True
    assert regex.matches("a" * (count - 1)) is False
    assert regex.matches("a" * (count + 1)) is False
    assert regex.matches("a" * (count - 1) + "b") is False


@pytest.mark.parametrize("count", [30, 31, 32, 62, 63, 64, 126, 127, 254, 255, 256])
def test_an_optional_tail_matches_every_length_it_allows(count: int) -> None:
    regex = parse_iregex(f"b[a-c]{{0,{count}}}")
    assert regex.matches("") is False
    for length in range(count + 1):
        assert regex.matches("b" + "c" * length) is True, f"length {length}"
    assert regex.matches("b" + "c" * (count + 1)) is False


def test_both_ways_ask_the_category_source_the_same_questions_at_each_step() -> None:
    # Random patterns of category escapes, alone and in classes among characters and ranges, under
    # groups, branches and quantifiers, each small enough to be matched by sets of bits, are
    # matched that way through parse_iregex and by thread lists, on every input of up to four
    # characters, and the source's questions recorded. Matching a text and matching it less its
    # last character run the same steps but the last, and a match asks nothing after its last
    # step, so the questions of each step are what the longer match asked beyond the shorter one.
    # For each step of each input this asserts that both ways asked the same number of questions,
    # each about that step's character, and for each input the same verdict. It does not compare
    # the order of the questions within a step, which may differ: sets of bits test the live
    # threads in program order, thread lists in the order their closures listed them. Questions
    # the source cannot tell apart, being about one character, are all a test can see of them.
    inputs = every_input(4)
    rnd = Random(9485)
    asking = 0
    asked_in_all = 0
    crowded_steps = 0
    matched = 0
    for _ in range(300):
        pattern = random_pattern(rnd, 2)
        by_bits = Asked()
        by_threads = Asked()
        regex = parse_iregex(pattern, by_bits)
        program = compile_nfa(parse_tree(pattern), pattern, by_threads)
        assert len(program.op) <= 1024, pattern
        assert sum(1 for op in program.op if op in (CONSUME, MATCH)) <= 256, pattern

        bits_verdicts, bits_logs = ask_each(regex.matches, by_bits, inputs)
        threads_verdicts, threads_logs = ask_each(
            partial(match_threads, program), by_threads, inputs
        )
        assert bits_verdicts == threads_verdicts, pattern
        assert bits_logs[""] == threads_logs[""] == [], pattern
        for text in inputs[1:]:
            bits_step = last_step(bits_logs, text)
            threads_step = last_step(threads_logs, text)
            assert set(bits_step) <= {text[-1]}, f'"{pattern}" on "{text}"'
            assert set(threads_step) <= {text[-1]}, f'"{pattern}" on "{text}"'
            assert len(bits_step) == len(threads_step), (
                f'"{pattern}" on "{text}": the last step asked {len(bits_step)} questions by sets'
                f" of bits, of {bits_logs[text]}, and {len(threads_step)} by thread lists, of"
                f" {threads_logs[text]}"
            )
            crowded_steps += 1 if len(bits_step) > 1 else 0
        total = sum(len(log) for log in bits_logs.values())
        asking += 1 if total > 0 else 0
        asked_in_all += total
        matched += sum(bits_verdicts.values())
    assert asking > 250
    assert asked_in_all > 200_000
    assert crowded_steps > 10_000
    assert 1_000 < matched < 300 * len(inputs) / 2
