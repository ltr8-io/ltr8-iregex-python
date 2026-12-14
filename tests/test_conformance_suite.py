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

import pytest

from tests import suite_reader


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
    assert tally.run == suite_reader.EXPECTED.get(file)
