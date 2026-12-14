"""
A character class is tested in its compiled form: in time and stack independent of its length,
shared by every copy a quantifier makes, and agreeing with the class read member by member.
"""

from ltr8.iregex import parse_iregex
from ltr8.iregex._category import REGEX_CATEGORIES
from ltr8.iregex._parse import CategoryEscape, CharClass, ClassRange, Literal, parse_tree
from tests.helpers import Random, longest, matcher_of_any, on_a_small_stack

LEAVES = [name for name in REGEX_CATEGORIES if len(name) == 2]


def source(ch: str) -> str:
    """The category each character is given: a pseudo-random one, the same on every host."""
    code_point = ord(ch)
    return LEAVES[(code_point * 31 + (code_point >> 3)) % len(LEAVES)]


# Where random members are drawn from: each a run of class characters, so ranges overlap and
# adjoin often.
WINDOWS: list[tuple[int, int]] = [
    (0x61, 0x7A),
    (0x100, 0x17F),
    (0x1F600, 0x1F64F),
    (0x10FFF0, 0x10FFFF),
]


def member(rnd: Random) -> int:
    low, high = WINDOWS[rnd.next_int(len(WINDOWS))]
    return low + rnd.next_int(high - low + 1)


def window_of(code_point: int) -> tuple[int, int]:
    for low, high in WINDOWS:
        if low <= code_point <= high:
            return low, high
    raise AssertionError(f"{code_point:x}")


def random_class(rnd: Random) -> str:
    out = "["
    if rnd.next_boolean():
        out += "^"
    count = 1 + rnd.next_int(60 if rnd.next_int(4) == 0 else 8)
    for _ in range(count):
        match rnd.next_int(5):
            case 0:
                escape = "\\p{" if rnd.next_boolean() else "\\P{"
                out += f"{escape}{REGEX_CATEGORIES[rnd.next_int(len(REGEX_CATEGORIES))]}}}"
            case 1:
                out += chr(member(rnd))
            case _:
                low = member(rnd)
                high = min(low + rnd.next_int(4 if rnd.next_boolean() else 40), window_of(low)[1])
                out += f"{chr(low)}-{chr(high)}"
    return out + "]"


def naive(cc: CharClass, code_point: int) -> bool:
    """Whether `code_point` is in `cc`, judged one member at a time from `source`'s names."""
    name = source(chr(code_point))
    found = False
    for m in cc.members:
        match m:
            case Literal():
                found = found or m.code_point == code_point
            case ClassRange():
                found = found or m.low <= code_point <= m.high
            case CategoryEscape():
                found = found or m.complement != name.startswith(m.category)
    return found != cc.negated


def test_is_compiled_once_however_often_a_quantifier_repeats_it() -> None:
    # 1,000 members repeated 99,999 times: one class among the copies, where one each would take
    # gigabytes.
    members = "".join(chr(0x20000 + i) for i in range(1000))
    regex = longest(f"([{members}]?){{99999}}")
    assert regex.matches(chr(0x20000) * 3 + chr(0x203E7)) is True
    assert regex.matches(chr(0x203E8)) is False


def test_of_a_million_members_matches_on_a_small_stack() -> None:
    # A million members, more than any max_length admits, half a million ranges after merging.
    body = "".join(chr(0x10000 + 2 * (i % 500_000)) for i in range(1_000_000))
    members = matcher_of_any(f"[{body}]")
    others = matcher_of_any(f"[^{body}]")

    def task() -> None:
        for code_point in [0x10000, 0x10000 + 2 * 250_000, 0x10000 + 2 * 499_999]:
            assert members(chr(code_point)) is True
            assert members(chr(code_point + 1)) is False
            assert others(chr(code_point)) is False
            assert others(chr(code_point + 1)) is True
        assert members("a") is False

    on_a_small_stack(task)


def test_agrees_with_its_members() -> None:
    # Random classes of literals, overlapping, nested and adjacent ranges, categories and their
    # complements, negated or not, each tested at every member's edges and at random code points
    # and compared with the class read member by member.
    rnd = Random(9485)
    members = 0
    matched = 0
    tested = 0
    for _ in range(2000):
        pattern = random_class(rnd)
        cc = parse_tree(pattern)
        assert isinstance(cc, CharClass)
        regex = parse_iregex(pattern, source)
        probes: list[int] = []
        for m in cc.members:
            if isinstance(m, Literal):
                probes += [m.code_point - 1, m.code_point, m.code_point + 1]
            if isinstance(m, ClassRange):
                probes += [m.low - 1, m.low, m.high, m.high + 1]
        probes += [member(rnd) for _ in range(20)]
        for code_point in probes:
            if code_point < 0 or code_point > 0x10FFFF or 0xD800 <= code_point <= 0xDFFF:
                continue
            expected = naive(cc, code_point)
            assert regex.matches(chr(code_point)) is expected, f"{pattern} at U+{code_point:x}"
            matched += 1 if expected else 0
            tested += 1
        members += len(cc.members)
    assert members > 10_000
    assert matched > tested / 5
    assert matched < tested * 4 / 5
