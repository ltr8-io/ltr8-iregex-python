# ltr8-iregex — RFC 9485 I-Regexp

A Python library, `ltr8.iregex`: `src/ltr8/iregex/_parse.py` reads a pattern into a tree,
`_nfa.py` compiles the tree, and `_pike.py` matches whole strings against the result without
backtracking. Its one dependency is of the ltr8 family, ltr8-unicode-units, which names a code point
in a message: a `str` is code points already, so the length is `len`, and this library holds no copy
of what that one answers. Never delegate to `re`, not even for a helper scan: it is a laxer superset
of I-Regexp and not ReDoS-safe.

`README.md` is the account a consumer reads. Outstanding work is the hub's issues, and this
repository keeps no list of its own.

This repository is the Python port of the ltr8-iregex project, one library in several languages,
managed from its hub, `../ltr8-iregex`
([ltr8-io/ltr8-iregex](https://github.com/ltr8-io/ltr8-iregex)), whose `CLAUDE.md` describes the
flow across repositories. The Java library
[ltr8-iregex-java](https://github.com/ltr8-io/ltr8-iregex-java), the TypeScript library
[ltr8-iregex-typescript](https://github.com/ltr8-io/ltr8-iregex-typescript), the Go library
[ltr8-iregex-go](https://github.com/ltr8-io/ltr8-iregex-go) and the Rust library
[ltr8-iregex-rust](https://github.com/ltr8-io/ltr8-iregex-rust) are the other ports, and every port
refuses and matches alike. The hub holds what every port shares:

- the issues, for every port: this repository takes none;
- `conformance/` — the project's conformance suite, `conformance/cases/`, which the tests here read
  at the hub commit `SUITE_PIN` names, and the differential harness that compares two ports'
  answers, `conformance/differential/`;
- `docs/differences.md` — the differences between ports that are deliberate, in one list;
- `docs/surface.md` — each public name in each language;
- `docs/adding-a-port.md` — how a port joins the project;
- `docs/releasing.md` — the rules every release keeps.

Of the project's rules, three bear on every change here:

- **No port is the reference; RFC 9485 is.** Two ports that differ are settled by reading the RFC,
  and never by what another port answers. The conformance suite finds a disagreement; it does not
  say which port is wrong.
- **A change starts from an issue at the hub**, which a commit and a pull request name as
  `Refs ltr8-io/ltr8-iregex#N` and never close: the hub closes an issue, by the rule of its
  `CLAUDE.md`, Issues. A change of prose alone, the README, `CLAUDE.md` or a comment, needs no
  issue and does not move the project version; it goes through a pull request like any other, and
  what a registry shows of it changes with the next release.
  Issues are off in this repository, and third parties cannot open pull requests here
  (`CONTRIBUTING.md`): a change is made in every port at once.
- **The ports agree on `MAJOR.MINOR`, and the patch is this port's own.** A minor or major
  version is released in every port together, on the owner's word, and this port with nothing to
  change still releases the number. A patch is this port's alone: a fix to a defect against the
  suite, to the cost or to the build, or packaging Python alone needs. It changes no surface and
  no answer the suite asks for, and moves no other port's number. A prerelease is this port's own
  and claims no alignment.

The library was first written beside the Java library, at its `v1.0.0-4-ga773d6a`, and the
TypeScript library, at its `v1.0.1-rc.0-2-g2fb6944`, and its tests were first drawn from theirs.
That is its history; what it answers is held to RFC 9485 and the conformance suite.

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

CI runs the job on Python 3.11.0, the oldest `pyproject.toml` admits, on `ubuntu-24.04`, since
`actions/setup-python` has no 3.11 before 3.11.15 for `ubuntu-26.04`, and on the newest released
line, 3.15, on `ubuntu-26.04`. The job is named `Python 3.11`, as `main`'s protection asks. CPython
3.11.0 to 3.11.4 has a fault in `re` that a pattern may meet. Each Python has its own Unicode data.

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

## Shipping a change

Every change reaches `main` through a pull request, prose included, and nothing is committed to
`main` directly. `main` is protected: the protection requires a pull request, and the checks
`Python 3.11` and `Python 3.15` passed on it, the CI job by the names its matrix gives it; it
refuses a force push and the branch's deletion. The checks required move when the matrix does. A
commit to a branch waits for nothing.

1. The change serves an issue at the hub, which says what is wanted, unless it is of prose alone
   (the README, `CLAUDE.md` or a comment), which needs none. It is made on a branch from an
   up-to-date `main`.
2. A fix starts from its test, run before the fix and seen to fail for the reason the issue gives.
3. Before the pull request is opened, the whole of Build, in order, passes on Python 3.11 and on the
   newest line CI runs, 3.15, each in an environment of its own with the `dev` group installed and
   the conformance suite fetched (`scripts/fetch-suite.sh`): the tests answer from each Python's own
   Unicode data. `scripts/smoke.sh` takes the one wheel in `dist/`, so `dist/` holds only what the
   build just left there.
4. `README.md` and the Invariants below are true of the branch: an edit deletes what it makes
   untrue, and a new invariant names the test that holds it.
5. The hub's open issues (`gh issue list -R ltr8-io/ltr8-iregex`) are swept for any the branch
   settles, and the pull request names those too.
6. Each commit and the pull request name each issue as `Refs ltr8-io/ltr8-iregex#N`, never with a
   closing keyword (`Closes`, `Fixes`), which would close it at the merge.
7. A CI result is believed only once its run is matched to the pull request's head commit: the
   run's SHA is the one `git rev-parse HEAD` gives for the branch pushed (`gh pr checks <n>`,
   `gh run list --commit <sha>`).
8. A pull request of code is assessed by an agent that did not write it, given the project and the
   pull request and nothing else. A pull request of documentation alone needs no assessment. A
   finding goes back to the writer, and the pull request is assessed again.
9. The manager merges it with a merge commit, `gh pr merge <n> --merge`: a pull request of code
   once its assessment is clean and its checks passed, and one of documentation alone once its
   checks passed.
10. The manager then deletes the merged branch, on GitHub and in the local clone, and only a branch
    that `origin/main` holds. Neither command alone guards that: `git push origin --delete` deletes
    any branch, and `git branch -d` deletes, with a warning, an unmerged branch whose own pushed
    branch it is level with. So each deletion follows the list that names the branch merged,
    `branch` holding its name:

    ```bash
    git switch main && git pull --ff-only && git fetch --prune origin
    if [ -n "$(git branch -r --merged origin/main --list "origin/$branch")" ]; then
      git push origin --delete "$branch"
    fi
    if [ -n "$(git branch --merged origin/main --list "$branch")" ]; then
      git branch -d "$branch"
    fi
    ```

    A branch the lists do not name is left, on GitHub and here. `main` is pulled first: once the
    branch on GitHub is gone, `git branch -d` judges by the current branch, and refuses one that a
    `main` behind `origin/main` does not hold.

A release waits for the owner's word: its tag, and its publishing, which is the owner's own act
(Releasing). So does a change of this repository's settings, the checks `main` requires among
them. Nothing else waits, and the word for one of these is not the word for the next.

## Releasing

A release goes to PyPI, and once published a version is permanent: PyPI never takes a file name
twice, not even after the file or the project is deleted, and the sdist's and the wheel's names are
the version's, so a version published cannot be published anew. The tag waits for the owner's word
for that version, and the publishing is the owner's own act. The ports agree on
`MAJOR.MINOR`, set at the hub, and the patch is this port's own (the hub's `docs/releasing.md`): a
minor or major version is released in every port together, and a patch in this port alone. A
prerelease is this port's own. No PyPI token is stored anywhere: `.github/workflows/release.yml` is
the project's trusted publisher on PyPI, through the `pypi` environment.

1. A pull request (Shipping a change) sets `version` in `pyproject.toml` to the release, in PEP
   440's normal spelling (a release candidate is `1.0.0rc1`). On the owner's word, the pull
   request's merge commit on `main` is tagged `v<version>`.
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
4. A pull request sets `version` to the next development version: after `1.0.0rc1`,
   `1.0.0rc2.dev0`, not `1.0.0.dev0`, which PEP 440 sorts before every release candidate of 1.0.0.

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

- Python 3.11, and no runtime dependency outside the ltr8 libraries: `ltr8-unicode-units>=1.0,<2`
  alone. The dev tools are the `dev` dependency group, each pinned
  exactly so that a tool's release breaks no build. A change moves a pin.
- `ltr8` is a namespace package, with no `src/ltr8/__init__.py`. Every module under
  `src/ltr8/iregex/` but `__init__.py` is private, its name prefixed `_`.
- **A comment says why, never what.** Present tense, current contract: no dates, no "used to", no
  "no longer". An edit deletes the comments it makes untrue.
- The public surface (`parse_iregex`, `IRegex`, `IRegexParserError`, `IRegexSyntaxError`,
  `IRegexConstraintError`, `IRegexLimitError`, `Limit`, `GeneralCategorySource`) is the one place a
  docstring says what: what a caller may pass and what comes back.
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
  issue at the hub, and moves the number of cases of each file, which `EXPECTED` in
  `suite_reader.py` states.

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
  `GeneralCategorySource`, `IRegex`, `IRegexConstraintError`, `IRegexLimitError`,
  `IRegexParserError`, `IRegexSyntaxError`, `Limit` and `parse_iregex`; an `IRegex` has exactly the
  public members `pattern` and `matches`, no `__dict__`, cannot be constructed but by
  `parse_iregex`, and cannot be subclassed (`test_surface.py`). Its equality and hash, its `repr`
  when no source is passed, its pickling and copying, and the `TypeError` for an argument of the
  wrong type, are held by `test_python_contract.py`.
- `parse_iregex` judges the pattern's length first, in code points, a lone surrogate one: 1,024 by
  default and 8,192 at most, by the `str`'s own `len` (`test_pattern_length.py`, and the suite's
  `lengths` family). A test that needs a pattern longer than any
  `max_length` admits uses `helpers.matcher_of_any`.
- `IRegexConstraintError` has no position (`test_surface.py`), and none of `IRegexSyntaxError`,
  `IRegexConstraintError` and `IRegexLimitError` is a subclass of another; each is a subclass of
  `IRegexParserError` (`test_pattern_length.py`).
- A pickle of an `IRegex` is read again whatever lengths it was parsed under. One of at most 1,024
  is the pickle 1.0.0 makes, to the byte, so that either version reads the other's
  (`test_python_contract.py`).
- `parse_iregex` judges the expansion limit and compiles; `matches` raises none of the parse's
  errors. `size_of` and the builder count alike, which `compile_nfa` checks on every pattern
  (`test_expansion_limit.py`).
- The builder walks each node once and makes a later copy of an atom by moving the first copy's
  instructions (a slice extended with the distance added), never by walking it again. A copy of an
  atom that emits nothing adds nothing but the SPLIT before an optional copy: compiling costs the
  tree and the instructions, never a quantity (`test_expansion_limit.py`, which accepts
  `(){2147483647}`). Each optional copy is an instruction, its SPLIT, whatever its atom: `(()?){k}`
  is sized `k` instructions (`test_closure_stack.py`), and `(){0,199999}` and `(){7,199999}` are
  accepted while `(){0,200000}`, `(){1,200001}` and `(){0,2147483647}` are refused, as any atom's
  range would be (the suite's `quantifiers.ceiling.15` to `19`, through
  `test_conformance_suite.py`).
- Nothing recurses over the pattern or the tree: the parser keeps its open groups on a list, and
  `size_of`, `_crossing` and the builder iterate. No code in `src/` calls `==`, `hash` or `repr` on
  a tree node, the methods `dataclass` generates for one recursing into its children; where a node
  must be remembered (the sizes `_crossing` asks for), it is keyed by its `id`. A recursive walk
  would fail the small-stack tests, which run with the recursion limit 64 frames above the caller
  (`test_nesting_limit.py`, `helpers.on_a_small_stack`).
- A class or category escape compiles once to a test that every copy shares; a test is a binary
  search (`bisect`) over sorted, disjoint ranges and at most one question to the category source,
  never a pass over the members (`test_code_point_set.py`).
- A refusal holds nothing of the pattern: its message is the description and the position, a
  length's the description alone, and no field, note or cause holds a character of the pattern
  (`test_refusal_message.py`, which plants a pattern of marker characters in every refusing path).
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

## Its design in Python

These are this port's own choices, in Python's idiom. Where one makes the ports differ, the
difference is the project's to record: the differences between ports, deliberate ones, are one
list at the hub, `docs/differences.md`, which says of each whether it changes an answer.

- A category source takes a character, a one-character `str`, and answers the two-letter alias:
  `unicodedata.category`'s own signature, so that function is the default and
  `unicodedata.ucd_3_2_0.category` or `unicodedata2.category` serves as it is.
- There is no layer of host categories: `unicodedata.category`, or the caller's source, answers
  each question, nothing probed and nothing remembered.
- One bit-set path, on an arbitrary-precision `int`, which has no word to split a set at: a program
  of at most 256 stopping instructions and 1,024 in all is one `int` of live threads, and a larger
  one is matched by thread lists. The thresholds are the same in every port.
- A source's bad answer is a `ValueError` for a `str` that is no two-letter category and a
  `TypeError` for an answer that is no `str`, Python's line between a wrong value and a wrong type.
- `IRegexParserError` is a `ValueError`, and `IRegexSyntaxError`, `IRegexConstraintError` and
  `IRegexLimitError` are each an `IRegexParserError`: a pattern is a `str` the function refuses.
- The options are keyword arguments of `parse_iregex`, and there is no parser object.
- An `IRegex` is equal to another, and hashes alike, when both were parsed from the same pattern
  with the same source, as `__eq__` and `__hash__`. Its `__repr__` is `parse_iregex` called with
  the pattern alone, `parse_iregex('[a-z]+')`, whatever source and lengths it was parsed with. It
  pickles, and is parsed again from its pattern and source when unpickled.
- The small-stack tests lower the recursion limit, which is exact: a recursive walk fails at a depth
  known in advance, the same on every run (`helpers.on_a_small_stack`).
- No test holds that a match allocates nothing: an `int` above 256 is a new object, so the bit-set
  path allocates as it goes for all but the smallest programs, and there is no such match to hold.
- The tests' random generator is mulberry32, bit for bit, the generator of the TypeScript port's
  tests, so a seed draws the same random patterns in both (`test_helpers.py`).
