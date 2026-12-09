"""
The reader of the project's conformance suite, written to the contract of the suite's README
(the hub's `conformance/cases/README.md`). `scripts/fetch-suite.sh` brings the suite into
`.suite/`, at the hub commit `SUITE_PIN` names; the reader reads `.suite/cases/` and no other
place, and refuses a `.suite/` at another commit.

A file or a case the README does not describe is a fault of the suite, reported beside the cases,
never passed over: a reader that ignored it could pass a suite it does not understand.
"""

from __future__ import annotations

import itertools
import json
import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import pytest

from ltr8.iregex import IRegex, IRegexSyntaxError, parse_iregex

ROOT = Path(__file__).resolve().parent.parent
SUITE = ROOT / ".suite"
CASES = SUITE / "cases"
FETCH = "scripts/fetch-suite.sh"

_PIN = re.compile(r"[0-9a-f]{40}\n")
_NAME = r"[a-z0-9-]+(?:\.[a-z0-9-]+)*"
_SURROGATE = re.compile("[\ud800-\udfff]")
# Every byte a file may hold: printable ASCII and the line feed.
_ALLOWED_BYTES = bytes([0x0A, *range(0x20, 0x7F)])
_FILE_KEYS = frozenset({"family", "about", "cases"})
_CASE_KEYS = frozenset({"id", "pattern", "categories", "refused", "accepted"})
_REFUSED_KEYS = frozenset({"description", "position", "message"})
_ACCEPTED_KEYS = frozenset({"matches", "rejects"})
# What a failure shows of a pattern or an input, the suite's reaching 200,000 code points.
_SHOWN = 80

CATS29 = (
    "Lu", "Ll", "Lt", "Lm", "Lo", "Mn", "Mc", "Me", "Nd", "Nl", "No", "Pc", "Pd", "Ps", "Pe",
    "Pi", "Pf", "Po", "Zs", "Zl", "Zp", "Sm", "Sc", "Sk", "So", "Cc", "Cf", "Cn", "Co",
)  # fmt: skip


class SharedSource:
    """
    The suite's shared source of categories, in this port's terms: a one-character `str` to its
    two-letter alias. The README says it is asked only while matching and never about a
    surrogate, so a question at any other time raises, and fails the case, rather than answering.
    """

    __slots__ = ("matching",)

    def __init__(self) -> None:
        self.matching = False

    def __call__(self, character: str) -> str:
        if not self.matching:
            raise AssertionError(f"the shared source was asked about {character!a} outside a match")
        if len(character) != 1:
            raise AssertionError(f"the shared source was asked about {character!a}")
        code_point = ord(character)
        if 0xD800 <= code_point <= 0xDFFF:
            raise AssertionError(f"the shared source was asked about U+{code_point:04X}")
        return CATS29[(code_point * 7919 + code_point // 13) % 29]


@dataclass(frozen=True)
class Refusal:
    description: str
    position: int
    message: str


@dataclass(frozen=True)
class Acceptance:
    matches: tuple[str, ...]
    rejects: tuple[str, ...]


@dataclass(frozen=True)
class Case:
    id: str
    pattern: str
    shared: bool
    outcome: Refusal | Acceptance
    # Whether the pattern or an input is written as an array, holding a lone surrogate: a case a
    # port whose strings cannot hold one skips. A Python `str` holds one, so this port skips none.
    holds_array: bool


@dataclass
class Family:
    """A file of the suite as read: its well-formed cases and its faults."""

    file: str
    cases: list[Case] = field(default_factory=list)
    faults: list[str] = field(default_factory=list)


@dataclass
class Tally:
    run: int = 0
    passed: int = 0
    holding_arrays: int = 0
    faults: int = 0


# What the tests read and ran, by file, for the summary the run ends with (`conftest.py`).
REPORT: dict[str, Tally] = {}
SUITE_FAULTS: list[str] = []


def suite_problem() -> str | None:
    """Why `.suite/` cannot be read as the suite `SUITE_PIN` names, or None when it can."""
    fetch = f"run {FETCH} to fetch the conformance suite at the hub commit SUITE_PIN names"
    try:
        pin = (ROOT / "SUITE_PIN").read_text(encoding="ascii")
    except (OSError, UnicodeDecodeError) as error:
        return f"SUITE_PIN cannot be read ({error}), so no suite can be read"
    if _PIN.fullmatch(pin) is None:
        return f"SUITE_PIN holds {pin!a}, not one line of one commit"
    if not SUITE.is_dir():
        return f".suite/ is absent: {fetch}"
    try:
        fetched = (SUITE / "PIN").read_text(encoding="ascii")
    except (OSError, UnicodeDecodeError):
        return f".suite/PIN cannot be read: {fetch}"
    if fetched != pin:
        return (
            f".suite/ holds the suite at {fetched.strip()!a} and SUITE_PIN names {pin.strip()}:"
            f" {fetch}"
        )
    if not CASES.is_dir():
        return f".suite/cases/ is absent: {fetch}"
    return None


def require_suite() -> None:
    problem = suite_problem()
    if problem is not None:
        pytest.fail(problem, pytrace=False)


def pin() -> str:
    return (ROOT / "SUITE_PIN").read_text(encoding="ascii").strip()


def discover() -> tuple[list[str], list[str]]:
    """The files of the suite, by name, and the faults of the directory."""
    files: list[str] = []
    faults: list[str] = []
    for entry in sorted(CASES.iterdir()):
        if not entry.name.endswith(".json"):
            continue
        if entry.is_file():
            files.append(entry.name)
        else:
            faults.append(f"{entry.name} is named as a file of the suite and is no file")
    if not files:
        faults.append(".suite/cases/ holds no .json file")
    return files, faults


def family_files() -> list[str]:
    """The files of the suite, for collection: none when `.suite/` cannot be read."""
    if suite_problem() is not None:
        return []
    return discover()[0]


class _Fault(Exception):
    pass


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise _Fault(f"key {key!a} appears twice in one object")
        result[key] = value
    return result


def _no_constant(name: str) -> object:
    raise _Fault(f"{name} is not JSON")


def _shown(text: str) -> str:
    if len(text) <= _SHOWN:
        return ascii(text)
    return f"{text[:_SHOWN]!a}... ({len(text)} code points)"


def _keys(value: dict[str, object], allowed: frozenset[str], where: str, faults: list[str]) -> None:
    for key in value:
        if key not in allowed:
            faults.append(f"{where}: unknown key {key!a}")


def _text(value: object, where: str, faults: list[str]) -> tuple[str, bool] | None:
    """A text value as a `str`, and whether it was written as an array; None on a fault."""
    if isinstance(value, str):
        if _SURROGATE.search(value) is not None:
            faults.append(f"{where}: a string holds a lone surrogate")
            return None
        return value, False
    if isinstance(value, list):
        code_points: list[int] = []
        for item in value:
            if type(item) is not int or not 0 <= item <= 0x10FFFF:
                faults.append(f"{where}: {item!a} is no code point")
                return None
            code_points.append(item)
        if not any(0xD800 <= c <= 0xDFFF for c in code_points):
            faults.append(f"{where}: an array holds no lone surrogate")
            return None
        for high, low in itertools.pairwise(code_points):
            if 0xD800 <= high <= 0xDBFF and 0xDC00 <= low <= 0xDFFF:
                faults.append(f"{where}: an array holds a high surrogate before a low one")
                return None
        return "".join(map(chr, code_points)), True
    faults.append(f"{where}: a text value is a string or an array, not {type(value).__name__}")
    return None


def _texts(value: object, where: str, faults: list[str]) -> tuple[tuple[str, ...], bool] | None:
    if not isinstance(value, list):
        faults.append(f"{where}: not an array")
        return None
    texts: list[str] = []
    holds_array = False
    for index, item in enumerate(value):
        text = _text(item, f"{where}[{index}]", faults)
        if text is None:
            return None
        texts.append(text[0])
        holds_array = holds_array or text[1]
    return tuple(texts), holds_array


def _case(value: object, family: str, index: int, faults: list[str]) -> Case | None:
    where = f"cases[{index}]"
    if not isinstance(value, dict):
        faults.append(f"{where}: a case is an object, not {type(value).__name__}")
        return None
    count = len(faults)
    identifier = value.get("id")
    if isinstance(identifier, str):
        where = f"{where} ({identifier!a})"
        if re.fullmatch(re.escape(family) + r"\." + _NAME, identifier) is None:
            faults.append(f"{where}: the id is not of the form {family}.NAME")
    else:
        faults.append(f"{where}: the id is absent or no string")
    _keys(value, _CASE_KEYS, where, faults)

    pattern = _text(value["pattern"], f"{where}.pattern", faults) if "pattern" in value else None
    if "pattern" not in value:
        faults.append(f"{where}: no pattern")

    shared = "categories" in value
    if shared and value["categories"] != "shared":
        faults.append(f"{where}: categories is {value['categories']!a}, not 'shared'")

    outcome: Refusal | Acceptance | None = None
    holds_array = pattern is not None and pattern[1]
    if ("refused" in value) == ("accepted" in value):
        faults.append(f"{where}: holds both or neither of refused and accepted")
    elif "refused" in value:
        refused = value["refused"]
        if not isinstance(refused, dict):
            faults.append(f"{where}.refused: not an object")
        else:
            _keys(refused, _REFUSED_KEYS, f"{where}.refused", faults)
            description = refused.get("description")
            position = refused.get("position")
            message = refused.get("message")
            if not isinstance(description, str):
                faults.append(f"{where}.refused: the description is no string")
            if type(position) is not int:
                faults.append(f"{where}.refused: the position is no integer")
            if not isinstance(message, str):
                faults.append(f"{where}.refused: the message is no string")
            if isinstance(description, str) and type(position) is int and isinstance(message, str):
                outcome = Refusal(description, position, message)
    else:
        accepted = value["accepted"]
        if not isinstance(accepted, dict):
            faults.append(f"{where}.accepted: not an object")
        else:
            _keys(accepted, _ACCEPTED_KEYS, f"{where}.accepted", faults)
            matches = _texts(accepted.get("matches"), f"{where}.accepted.matches", faults)
            rejects = _texts(accepted.get("rejects"), f"{where}.accepted.rejects", faults)
            if matches is not None and rejects is not None:
                outcome = Acceptance(matches[0], rejects[0])
                holds_array = holds_array or matches[1] or rejects[1]

    if len(faults) > count or not isinstance(identifier, str) or pattern is None or outcome is None:
        return None
    return Case(identifier, pattern[0], shared, outcome, holds_array)


@cache
def read_family(file: str) -> Family:
    """Reads one file of the suite, its faults included; reads it once however often asked."""
    family = Family(file)
    data = (CASES / file).read_bytes()
    if data.translate(None, _ALLOWED_BYTES):
        offset = next(i for i, byte in enumerate(data) if byte not in _ALLOWED_BYTES)
        family.faults.append(f"byte {offset} is 0x{data[offset]:02X}, not printable ASCII")
        return family
    try:
        document: object = json.loads(
            data.decode("ascii"), object_pairs_hook=_unique_keys, parse_constant=_no_constant
        )
    except (_Fault, ValueError) as error:
        family.faults.append(f"not JSON as the README describes it: {error}")
        return family
    if not isinstance(document, dict):
        family.faults.append(f"a file is an object, not {type(document).__name__}")
        return family
    _keys(document, _FILE_KEYS, "the file", family.faults)
    for key in sorted(_FILE_KEYS - document.keys()):
        family.faults.append(f"the file has no {key}")
    name = file.removesuffix(".json")
    if "family" in document and document["family"] != name:
        family.faults.append(f"family is {document['family']!a}, and the file is {file}")
    if "about" in document and not isinstance(document["about"], str):
        family.faults.append("about is no string")
    cases = document.get("cases", [])
    if not isinstance(cases, list):
        family.faults.append("cases is no array")
        return family
    for index, value in enumerate(cases):
        case = _case(value, name, index, family.faults)
        if case is not None:
            family.cases.append(case)
    return family


def _compare(what: str, expected: object, actual: object) -> list[str]:
    if expected == actual and type(expected) is type(actual):
        return []
    return [f"{what}: expected {expected!a}, got {actual!a}"]


def judge(case: Case) -> list[str]:
    """What differed between the case and the library; empty when the case passes."""
    source = SharedSource() if case.shared else None
    regex: IRegex
    try:
        regex = parse_iregex(case.pattern) if source is None else parse_iregex(case.pattern, source)
    except IRegexSyntaxError as error:
        if not isinstance(case.outcome, Refusal):
            return [f"refused, and the case accepts it: {str(error)!a}"]
        return [
            *_compare("description", case.outcome.description, error.description),
            *_compare("position", case.outcome.position, error.position),
            *_compare("message", case.outcome.message, str(error)),
        ]
    except Exception as error:
        return [f"parsing raised {type(error).__name__}: {str(error)!a}"]
    if isinstance(case.outcome, Refusal):
        return [f"accepted, and the case refuses it with {case.outcome.message!a}"]

    differences: list[str] = []
    for expected, kind, texts in (
        (True, "matches", case.outcome.matches),
        (False, "rejects", case.outcome.rejects),
    ):
        for index, text in enumerate(texts):
            where = f"{kind}[{index}] {_shown(text)}"
            if source is not None:
                source.matching = True
            try:
                answer = regex.matches(text)
            except Exception as error:
                differences.append(f"{where}: matching raised {type(error).__name__}: {error!a}")
                continue
            finally:
                if source is not None:
                    source.matching = False
            if answer is not expected:
                differences.append(f"{where}: matches returned {answer!a}, expected {expected}")
    return differences


def run_family(file: str) -> tuple[Tally, list[str]]:
    """Judges every case of a file: the tally, and a line for each fault and each failure."""
    family = read_family(file)
    tally = Tally(faults=len(family.faults))
    lines = [f"fault: {fault}" for fault in family.faults]
    for case in family.cases:
        tally.run += 1
        tally.holding_arrays += case.holds_array
        differences = judge(case)
        if differences:
            lines.append(f"{case.id}: pattern {_shown(case.pattern)}")
            lines.extend(f"    {difference}" for difference in differences)
        else:
            tally.passed += 1
    REPORT[file] = tally
    return tally, lines


def summary() -> list[str]:
    """The run's report of the suite, or nothing when no file of it was run."""
    if not REPORT:
        return []
    tallies = REPORT.values()
    run = sum(t.run for t in tallies)
    passed = sum(t.passed for t in tallies)
    arrays = sum(t.holding_arrays for t in tallies)
    faults = sum(t.faults for t in tallies) + len(SUITE_FAULTS)
    return [
        f"conformance suite at {pin()}: {len(REPORT)} files read, {run} cases run,"
        f" {passed} passed, {run - passed} failed, 0 skipped"
        f" ({arrays} holding a lone surrogate run), {faults} faults",
    ]
