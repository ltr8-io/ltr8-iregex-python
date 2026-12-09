import pytest

from tests import suite_reader


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter) -> None:
    # The suite's counts are its report whether or not a case failed, so they are shown on a pass
    # too, where pytest shows nothing of a test that passed.
    lines = suite_reader.summary()
    if lines:
        terminalreporter.write_sep("-", "conformance suite")
        for line in lines:
            terminalreporter.write_line(line)
