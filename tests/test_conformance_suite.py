"""
The project's conformance suite, read by `suite_reader` from `.suite/`, which
`scripts/fetch-suite.sh` fills at the hub commit `SUITE_PIN` names.

A test a file of the suite, each judging every case of its file and failing with every case that
failed, by id and with what differed: nearly 15,000 tests of a case each would drown the report of
the port's own tests, and a test of the whole suite would hide which family failed. A test of the
suite as a whole holds what no one file can: the directory and the ids across files. Without
`.suite/` at the pin, every one of them fails, saying to run the script; none is skipped.
"""

from collections import Counter
from dataclasses import replace

import pytest

from tests import suite_reader
from tests.suite_reader import Acceptance, Declined, NoParser, Refusal


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    # The files are discovered, there being no manifest, so they are known only once the suite is
    # fetched. Without it one test stands for them, and fails.
    if "file" in metafunc.fixturenames:
        files: list[str | None] = [*suite_reader.family_files()] or [None]
        metafunc.parametrize("file", files, ids=lambda file: file or "no-suite")


def test_suite() -> None:
    suite_reader.require_suite()
    files, faults = suite_reader.discover()
    ids = Counter(case.id for file in files for case in suite_reader.read_family(file).cases)
    faults.extend(f"the id {id!a} appears {count} times" for id, count in ids.items() if count > 1)
    suite_reader.SUITE_FAULTS[:] = faults
    if faults:
        pytest.fail("\n".join(f"fault: {fault}" for fault in faults), pytrace=False)
    assert files == list(suite_reader.EXPECTED)


def test_family(file: str | None) -> None:
    suite_reader.require_suite()
    if file is None:
        pytest.fail(".suite/cases/ holds no .json file", pytrace=False)
    tally, lines = suite_reader.run_family(file)
    if lines:
        pytest.fail(
            f"{file}: {tally.run - tally.passed} of {tally.run} cases failed,"
            f" {tally.faults} faults\n" + "\n".join(lines),
            pytrace=False,
        )
    assert tally.passed == tally.run == suite_reader.EXPECTED.get(file)


def _first(outcome: type[suite_reader.Outcome]) -> suite_reader.Case:
    """The suite's first case of an outcome, and of an acceptance one with a match and a reject."""
    for file in suite_reader.family_files():
        for case in suite_reader.read_family(file).cases:
            if not isinstance(case.outcome, outcome):
                continue
            if isinstance(case.outcome, Acceptance) and not (
                case.outcome.matches and case.outcome.rejects
            ):
                continue
            return case
    pytest.fail(f"the suite has no case of {outcome.__name__}", pytrace=False)


def _passes(case: suite_reader.Case) -> bool:
    tally, lines = suite_reader.judge_family(suite_reader.Family("planted", [case]))
    assert tally.run == 1
    assert (tally.passed == 1) is (not lines)
    return tally.passed == 1


def test_a_limit_is_a_limit_error_and_nothing_else_is() -> None:
    # The README's list of limits decides: a case refused for one passes only as an
    # IRegexLimitError, and a syntax error that the list names, or that it does not, fails.
    suite_reader.require_suite()
    listed = suite_reader.limit_descriptions()
    assert len(listed) == 3
    found: dict[str, suite_reader.Case] = {}
    plain: suite_reader.Case | None = None
    for file in suite_reader.family_files():
        for case in suite_reader.read_family(file).cases:
            if isinstance(case.outcome, Refusal):
                if case.outcome.description in listed:
                    found.setdefault(case.outcome.description, case)
                elif plain is None:
                    plain = case
    assert set(found) == listed
    assert plain is not None
    assert isinstance(plain.outcome, Refusal)
    for limit in found.values():
        assert isinstance(limit.outcome, Refusal)
        assert _passes(limit)
        # The limit's description given to a syntax refusal, and a syntax description to a limit.
        assert not _passes(
            replace(plain, outcome=replace(plain.outcome, description=limit.outcome.description))
        )
        assert not _passes(
            replace(limit, outcome=replace(limit.outcome, description=plain.outcome.description))
        )


def test_a_planted_wrong_answer_fails() -> None:
    # A reader that finds no difference passes every case, and no count of them shows it.
    suite_reader.require_suite()
    accepted, refused, declined, no_parser = map(_first, (Acceptance, Refusal, Declined, NoParser))
    for case in (accepted, refused, declined, no_parser):
        assert _passes(case), f"{case.id} is not answered as stated"

    right, syntax, length = accepted.outcome, refused.outcome, declined.outcome
    assert isinstance(right, Acceptance)
    assert isinstance(syntax, Refusal)
    assert isinstance(length, Declined)
    other = "MIN_LENGTH" if length.constraint == "MAX_LENGTH" else "MAX_LENGTH"
    planted: list[tuple[str, suite_reader.Case, suite_reader.Outcome]] = [
        (
            "a match said to be a reject",
            accepted,
            replace(right, rejects=right.rejects + right.matches),
        ),
        (
            "a reject said to be a match",
            accepted,
            replace(right, matches=right.matches + right.rejects),
        ),
        ("an accepted pattern said to be refused", accepted, syntax),
        ("an accepted pattern said to be refused for its length", accepted, length),
        ("a refusal said to be accepted", refused, right),
        ("a description one off", refused, replace(syntax, description=syntax.description + ".")),
        ("a position one off", refused, replace(syntax, position=syntax.position + 1)),
        ("a message one off", refused, replace(syntax, message=syntax.message + ".")),
        ("a refusal said to be for its length", refused, length),
        ("a refusal for its length said to be accepted", declined, right),
        ("a constraint of the other option", declined, replace(length, constraint=other)),
        (
            "a length's description one off",
            declined,
            replace(length, description=length.description + "."),
        ),
        ("a length's message one off", declined, replace(length, message=length.message + ".")),
        ("a refusal for its length said to be of the syntax", declined, syntax),
        ("options that make a parser, said to make none", accepted, NoParser()),
        ("options that make no parser, said to make one", no_parser, right),
    ]
    passed = [what for what, case, outcome in planted if _passes(replace(case, outcome=outcome))]
    assert passed == []
