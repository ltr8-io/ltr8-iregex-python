# ltr8-iregex — RFC 9485 I-Regexp

A Python library, `ltr8.iregex`: `src/ltr8/iregex/_parse.py` reads a pattern into a tree,
`_nfa.py` compiles the tree, and `_pike.py` matches whole strings against the result without
backtracking. It depends on nothing. Never delegate to `re`, not even for a helper scan: it is a
laxer superset of I-Regexp and not ReDoS-safe.

`README.md` is the account a consumer reads.

This repository is a port of the ltr8-iregex project, managed from its hub, `../ltr8-iregex`
(`ltr8-io/ltr8-iregex`), whose `CLAUDE.md` describes the flow across repositories. A change starts
from an issue at the hub, which commits and pull requests reference as `ltr8-io/ltr8-iregex#N` and
never close: the hub closes it once every port it names has released the fix. Issues are off in
this repository, and third parties cannot open pull requests here. The version is the project's, in
lockstep: the same number means the same behaviour in every port, and a release here is part of a
release of every port, on the owner's word.

This is the Python counterpart of the Java library
[ltr8-iregex](https://github.com/ltr8-io/ltr8-iregex-java), written against it at
`v1.0.0-4-ga773d6a` and against its TypeScript counterpart
[@ltr8/iregex](https://github.com/ltr8-io/ltr8-iregex-typescript) at `v1.0.1-rc.0-2-g2fb6944`: it
refuses what they refuse, where they refuse it, and its tests are their tests.

## Build

**This list is the CI job, in order** (`.github/workflows/ci.yml`).

```bash
python -m pip install --upgrade pip  # a dependency group needs pip 25.1 or later
python -m pip install --group dev
ruff check
ruff format --check
mypy                                 # --strict, over src and tests
scripts/fetch-suite.sh               # the conformance suite, into .suite/, at SUITE_PIN
pytest
python -m build
twine check --strict dist/*
scripts/smoke.sh                     # installs the wheel into a fresh environment, imports it
```

CI runs the job on Python 3.11, the oldest `pyproject.toml` admits, and on the newest released
line, each with its own Unicode data.

The tests run against `src/` without installing anything: `pyproject.toml`'s pytest settings put
`src` on the path, so `pytest` from the root of the checkout, or `<python> -m pytest` for a
particular Python with pytest installed, tests on that Python and its Unicode data.
`scripts/smoke.sh` builds nothing: it needs the one wheel `python -m build` left in `dist/`, and
makes its environment with the interpreter `PYTHON` names (`python3` by default).

The tests hold the port to the project's conformance suite, the hub's `conformance/cases/` at the
commit `SUITE_PIN` names. `tests/suite_reader.py`, written to that directory's `README.md`, reads
and judges every case, and `tests/test_conformance_suite.py` runs it as a test a file of the suite,
each failing with every case of its file that failed, and a test of the suite as a whole, its
directory and its ids across files; the run ends with the suite's counts. `scripts/fetch-suite.sh`,
from any directory, copies the suite into `.suite/`, which git ignores and nothing built carries:
from the sibling checkout `../ltr8-iregex` when it holds the commit, read from the commit and not
the working tree, and otherwise from GitHub, with no token. It does nothing when `.suite/` is at
the pin, replaces any other whole, and leaves `.suite/` as it was when it cannot fetch. Without
`.suite/` at the pin the reader fails, saying to run the script, and never skips; nor does it skip
a case, a `str` holding a lone surrogate. It adds about 7 seconds to the tests on Python 3.13. The
sdist ships the tests with `SUITE_PIN` and the script, not the suite, so its tests pass once the
script has run.

## Releasing

A release goes to PyPI, and once published a version is permanent: PyPI never takes a file name
twice, not even after the file or the project is deleted, and the sdist's and the wheel's names are
the version's, so a version published cannot be published anew. No step here is taken without the
owner's word for that version. The version released is the project's, set at the hub, and every
port releases it together (the hub's `CLAUDE.md`); a prerelease is this port's own. No PyPI token
is stored anywhere: `.github/workflows/release.yml` is the project's trusted publisher on PyPI,
through the `pypi` environment.

1. A change sets `version` in `pyproject.toml` to the release, in PEP 440's normal spelling (a
   release candidate is `1.0.0rc1`), and its commit on `main` is tagged `v<version>`.
2. Pushing the tag runs the release workflow. It refuses a tag that is not `v` and the version
   `pyproject.toml` states, or whose commit is not on `main`, runs the steps of the CI job on
   Python 3.11, keeps the sdist and the wheel as the run's `dist` artifact, and then waits at the
   `pypi` environment. A prerelease needs nothing more: PyPI has no tag to put it under, and pip
   prefers any final release that satisfies a requirement to a prerelease.
3. The owner looks at what was built (the `dist` artifact, on the run's page) and approves the
   deployment there. Nothing else publishes it. The upload carries an attestation of each file,
   signed with the workflow's identity. Rejecting the deployment publishes nothing, and the version
   stays free. Pushing the tag again as it stands starts nothing, GitHub already holding it: a
   fault in the repository is fixed by a change on `main`, and the tag is moved to that commit and
   pushed with `--force`, which runs the workflow afresh. A fault outside the repository, in the
   publisher or the environment, is mended there and the run re-run from its page.
4. A change sets `version` to the next development version: after `1.0.0rc1`, `1.0.0rc2.dev0`, not
   `1.0.0.dev0`, which PEP 440 sorts before every release candidate of 1.0.0.

The trusted publisher is in the project's Publishing settings on PyPI: GitHub, owner `ltr8-io`,
repository `ltr8-iregex-python`, workflow `release.yml`, environment `pypi`. It is made again there
from those four. Before the project's first upload it is a *pending* publisher, on the Publishing
page of the owner's account (https://pypi.org/manage/account/publishing/); the first upload through
it creates the project and makes it the project's own publisher. A pending publisher reserves no
name: another account registering `ltr8-iregex` first voids it. A workflow with no matching
publisher, a renamed repository, workflow file or environment among them, builds as usual and fails
at the upload: PyPI refuses to exchange the job's token, answering `invalid-publisher` or
`invalid-pending-publisher`, and nothing is published.

## Conventions

- Python 3.11, and no runtime dependency; the dev tools are the `dev` dependency group, each pinned
  exactly so that a tool's release breaks no build. A change moves a pin.
- `ltr8` is a namespace package, with no `src/ltr8/__init__.py`. Every module under
  `src/ltr8/iregex/` but `__init__.py` is private, its name prefixed `_`.
- **A comment says why, never what.** Present tense, current contract: no dates, no "used to", no
  "no longer". An edit deletes the comments it makes untrue.
- The public surface (`parse_iregex`, `IRegex`, `IRegexSyntaxError`, `GeneralCategorySource`) is
  the one place a docstring says what: what a caller may pass and what comes back.
- A behaviour is pinned by a test that asserts results exactly, and a fix's test is shown to fail
  without the fix.
- No literal control, BOM, NEL, LS or PS character and no lone surrogate in source or tests:
  `\uXXXX` and `\U000XXXXX` escapes.
- `ruff check`, `ruff format --check` and `mypy --strict` are part of the build, over `src` and
  `tests` alike.
- An internal contradiction (the size judged and the size built disagreeing, a phase that cannot
  be) is an explicit `raise AssertionError(...)` with a message, never an `assert` statement, which
  `python -O` strips.

## Invariants

Each is easy to break silently; the test that holds it is named.

- The port passes the project's conformance suite at the hub commit `SUITE_PIN` names, every case
  run and none skipped (`test_conformance_suite.py`). A case that fails is a defect of the port or
  of the case, and either is an issue at the hub: a case is never changed to fit the port, nor the
  reader to pass a case. Moving the pin to another hub commit is a change like any other, from an
  issue at the hub.

- `\p{..}` is answered by `unicodedata.category` unless the caller passes a source of categories,
  a function from a one-character `str` to the two-letter alias. The default is
  `unicodedata.category` itself, with nothing between them: no probe, no cache, and nothing
  remembered from one question to the next (`test_default_source.py`). The library carries no
  category table and neither detects nor reports a Unicode version; a test of a category uses a
  code point whose category is the same in every Unicode version from 14.0 on, the version Python
  3.11 carries (`test_general_category.py`, `test_default_source.py`). A source's answer that is a
  `str` but not one of the 29 two-letter categories a scalar value can have is a `ValueError` from
  `matches`, and one that is no `str` a `TypeError` (`test_category_source.py`).
- The syntax tree and the category vocabulary are not published: `__all__` is exactly
  `GeneralCategorySource`, `IRegex`, `IRegexSyntaxError` and `parse_iregex`; an `IRegex` has
  exactly the public members `pattern` and `matches`, no `__dict__`, cannot be constructed but by
  `parse_iregex`, and cannot be subclassed (`test_surface.py`). Its equality, hash, `repr`,
  pickling and copying, and the `TypeError` for an argument of the wrong type, are held by
  `test_python_contract.py`.
- `parse_iregex` judges the expansion limit and compiles; `matches` never raises
  `IRegexSyntaxError`. `size_of` and the builder count alike, which `compile_nfa` checks on every
  pattern (`test_expansion_limit.py`).
- The builder walks each node once and makes a later copy of an atom by moving the first copy's
  instructions (a slice extended with the distance added), never by walking it again, and skips the
  required copies of an atom that emits nothing: compiling costs the tree and the instructions,
  never a quantity (`test_expansion_limit.py`). Each optional copy is an instruction, its SPLIT,
  whatever its atom, so `(){0,2147483647}` is refused as any atom's range would be, while
  `(){2147483647}` costs nothing and `(){0,}` its loop's two instructions.
- Nothing recurses over the pattern or the tree: the parser keeps its open groups on a list, and
  `size_of`, `_crossing` and the builder iterate. No code in `src/` calls `==`, `hash` or `repr` on
  a tree node, the methods `dataclass` generates for one recursing into its children; where a node
  must be remembered (the sizes `_crossing` asks for), it is keyed by its `id`. A recursive walk
  would fail the small-stack tests, which run with the recursion limit 64 frames above the caller
  (`test_nesting_limit.py`, `helpers.on_a_small_stack`).
- A class or category escape compiles once to a test that every copy shares; a test is a binary
  search (`bisect`) over sorted, disjoint ranges and at most one question to the category source,
  never a pass over the members (`test_code_point_set.py`).
- Whatever a description or message quotes of the pattern goes through `show_code_points`, and the
  message shows at most 64 code points of the pattern (`test_refusal_message.py`).
- `IRegexSyntaxError.position` is the code-point index, which is the `str` index, of the first code
  point of the construct refused, a construct cut short by the end included
  (`test_refusal_position.py`).
- An input holding a lone surrogate matches no pattern, and the category source is never asked
  about one. The surrogate is caught where the step reaches it, never by a scan before the match,
  so a source is asked about the characters before it, and may raise about them, just as it would
  were the input to go on (`test_lone_surrogate.py`).
- The thread lists and the closure stack are lists that grow, never past the program's size, which
  bounds them only while an epsilon instruction has at most two targets and is expanded at most
  once per closure, its generation mark in `seen` saying so (`test_closure_stack.py`).
- A program of at most 256 stopping instructions and 1,024 in all is matched by sets of bits, the
  live set one `int` and the closures taken when built, and a larger one by thread lists. Both must
  answer alike (`test_closure_stack.py` runs each random pattern on both, `test_match_path.py` the
  boundary), and both must ask the category source exactly when a live thread stands at a category
  test: at each step of a match, the same number of questions, each about that step's character.
  The order of the questions within a step may differ, sets of bits testing the live threads in
  program order and thread lists in the order their closures listed them, and is not part of the
  contract (`test_match_path.py` compares the questions step by step on random patterns of
  category escapes). Lifting the 1,024 makes building cost stopping instructions times program.
- `matches` keeps nothing between calls: a category source may match from within a match, and a
  source that raised leaves the next match answering correctly (`test_reentrant_match.py`).

## Where this differs from the Java and the TypeScript

- A category source takes a character, a one-character `str`, and answers the two-letter alias:
  `unicodedata.category`'s own signature. The Java's takes a code point and answers a
  `Character.getType` constant; the TypeScript's takes a code point and answers the alias.
- There is no layer of host categories: no counterpart of the TypeScript's `hostCategories.ts`,
  nothing probed and nothing remembered.
- One bit-set path, on an arbitrary-precision `int`, where the Java has a path of 64-bit words and
  the TypeScript one of 32-bit words, each with another past one word. The thresholds (256
  stopping instructions, 1,024 in all) are theirs.
- A source's bad answer is a `ValueError` for a `str` that is no two-letter category and a
  `TypeError` for an answer that is no `str`, where the Java has `IllegalArgumentException` and the
  TypeScript `RangeError` for both.
- `IRegexSyntaxError` is a `ValueError`, where the Java's is a `RuntimeException` and the
  TypeScript's an `Error`.
- An `IRegex` has the Java's equality and hash contract, as `__eq__` and `__hash__`, and its text
  as `__repr__`, which is the call that makes it where the Java's `toString` is the pattern alone.
  It adds pickling, which parses the pattern again.
- The small-stack tests lower the recursion limit, which is exact, where the Java's start a thread
  with a stack of a chosen size and the TypeScript's use up the stack, leaving a share that varies
  by run.
- The Java's allocation test has no counterpart: an `int` above 256 is a new object, so the bit-set
  path allocates as it goes for all but the smallest programs, and there is no match that allocates
  nothing to hold.
- The suite's random generator is the TypeScript's mulberry32, bit for bit, so the random patterns
  are the same ones (`test_helpers.py`).
