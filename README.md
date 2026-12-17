# ltr8-iregex

`ltr8-iregex` is a Python implementation of I-Regexp, the interoperable regular expression format
of [RFC 9485](https://www.rfc-editor.org/rfc/rfc9485). It parses a pattern against the RFC's
grammar and tests whether a whole string matches it.

I-Regexp is a deliberately small dialect: literals, `.`, character classes, Unicode general
categories (`\p{Lu}`), grouping, alternation and quantifiers. It has no captures, back-references,
lookaround or anchors, so every pattern is a regular language. That is what lets this library match
in time linear in the input, with no backtracking, at a cost per character that the size of the
compiled pattern bounds (see [Rules a newcomer meets](#rules-a-newcomer-meets)).

It is not Python's `re`, and does not wrap it. `re` accepts much that I-Regexp refuses yet has no
`\p{..}`, matches some shared constructs differently (its `.` matches a carriage return, and its `^`
and `$` are anchors) and backtracks; this library refuses everything outside the RFC's grammar. It
does not search within a string, capture groups or replace text.

It is the Python port of the ltr8-iregex project, whose hub is
[ltr8-io/ltr8-iregex](https://github.com/ltr8-io/ltr8-iregex). Every port refuses and matches
alike, by RFC 9485 and the project's conformance suite. The other ports are the Java library
[ltr8-iregex](https://github.com/ltr8-io/ltr8-iregex-java), the TypeScript library
[@ltr8/iregex](https://github.com/ltr8-io/ltr8-iregex-typescript), the Go library
[ltr8.io/iregex](https://github.com/ltr8-io/ltr8-iregex-go) and the Rust library
[ltr8-iregex](https://github.com/ltr8-io/ltr8-iregex-rust).

## Requirements

- Python 3.11 or later.
- One dependency, of the ltr8 family:
  [ltr8-unicode-units](https://pypi.org/project/ltr8-unicode-units/), which `pip` installs with it
  and which names a code point in a message.
- Typed: the package carries `py.typed`, and its own types pass `mypy --strict`.

```
pip install ltr8-iregex
```

## A first look

```python
from ltr8.iregex import parse_iregex

sku = parse_iregex("[A-Z]{3}-[0-9]{4}")
sku.matches("ABC-1234")  # True
sku.matches("ABC-1234 ")  # False: the whole string must match
sku.matches("ref ABC-1234")  # False
```

A pattern outside I-Regexp is refused when it is parsed:

```python
from ltr8.iregex import IRegexSyntaxError, parse_iregex

try:
    parse_iregex(r"\d{4}")
except IRegexSyntaxError as error:
    error.position  # 0
    print(error.description)  # invalid I-Regexp escape
    print(error)  # invalid I-Regexp escape (at position 0)
```

## The public surface

| Task                                    | Name and member                                                            |
| --------------------------------------- | -------------------------------------------------------------------------- |
| Parse a pattern                         | `parse_iregex(pattern)`, raising an `IRegexParserError`                    |
| Parse, judging `\p{..}` by your data    | `parse_iregex(pattern, general_category)`                                  |
| Parse with a least or a greatest length | `parse_iregex(pattern, min_length=…, max_length=…)`                        |
| Test a whole string                     | `IRegex.matches(text)`                                                     |
| Get the source back                     | `IRegex.pattern`                                                           |
| Where and why a pattern was refused     | `IRegexSyntaxError.position`, `description`, `str(error)`                  |
| Why a pattern's length was refused      | `IRegexConstraintError.constraint`, `bound`, `description`, `str(error)`   |
| Which limit a pattern passed            | `IRegexLimitError.limit`, `bound`, `position`, `description`, `str(error)` |
| The type of a source of categories      | `GeneralCategorySource`, `Callable[[str], str]`                            |

That is the whole of it, and of `__all__`: one function, the class it returns, four error classes
and two types. The syntax tree and the compiled automaton are not published; a module whose name
begins with `_` is the library's own.

What Python asks of a value besides:

- `IRegexParserError` is a `ValueError`, and the base of every refusal of a pattern. It is an
  `IRegexSyntaxError`, an `IRegexConstraintError` or an `IRegexLimitError`, and no other, so a
  caller catches the base or tells the kinds apart. A later version may add a kind, so a caller
  keeps a default arm.
- An `IRegex` is immutable and hashable, and is equal to another parsed from the same pattern with
  the same source of categories (for a function, the same function), so a parsed pattern serves as
  a dictionary key. Its `repr` is `parse_iregex` called with the pattern alone,
  `parse_iregex('[a-z]+')`, whatever source of categories or lengths it was parsed with.
- An `IRegex` pickles, whatever lengths it was parsed under, and is parsed again from its pattern
  and source when unpickled, so its source must pickle too, as `unicodedata.category` does;
  `copy.copy` and `copy.deepcopy` return the object itself. It may be shared between threads.
- Only `parse_iregex` makes an `IRegex`: calling `IRegex(...)` raises `TypeError`, and the class
  cannot be subclassed.
- A pattern or an input that is not a `str` is a `TypeError`, never converted, and so is a source
  of categories that cannot be called, and a length that is not an `int`.

## The length of a pattern

| What is parsed | Greatest length by default | Upper bound |
| -------------- | -------------------------: | ----------: |
| A pattern      |                      1,024 |       8,192 |

The limit is this library's, and not RFC 9485's, which gives a pattern no greatest length. It
protects a program that takes patterns from elsewhere and sets no limit of its own. A length is the
pattern's in code points, whatever the language of the port, so that every port refuses the same
patterns: a character is one, however many bytes of UTF-8 or units of UTF-16 it takes, and so is a
lone surrogate.
A caller who needs longer patterns says so where one is parsed:

```python
skus = parse_iregex(long_pattern, max_length=4_096)  # up to 4,096 code points
```

- `max_length` is from 1 to 8,192, and `min_length`, 0 by default, from 0 to the `max_length`. Any
  other raises a plain `ValueError`. Both are passed by keyword.
- **A pattern of a refused length is not malformed**, so its refusal is another error.
  `IRegexConstraintError` names the option that refused it, `'MIN_LENGTH'` or `'MAX_LENGTH'`, and
  has no position. A minor version may add a constraint; a caller that matches every constraint
  keeps a default arm. Its `bound` is the figure the length was held to, the `min_length` or the
  `max_length`. Neither it nor `IRegexSyntaxError` is a subclass of the other:

  ```python
  try:
      parse_iregex("a" * 1_025)
  except IRegexConstraintError as error:
      error.constraint  # 'MAX_LENGTH'
      error.description  # 'pattern is longer than the maximum length of 1024 in code points'
  ```

- **The length is judged first**, and then the grammar and the three fixed limits: on
  [how far a pattern expands, how deeply it nests](#rules-a-newcomer-meets) and how large a
  quantifier's count is. No option raises those, and a pattern past one is an `IRegexLimitError`,
  which is no syntax error: its receiver is to use another reader. `limit` is `'EXPANSION'`,
  `'NESTING'` or `'QUANTITY'`, and `bound` its figure, 200,000, 1,000 or 2,147,483,647.
- **A pattern past 8,192 is not read by this library**, and no value lifts the limit. It takes a
  parser of one's own.
- An input to `matches` has no limit.

## Conformance to RFC 9485

- **The grammar is RFC 9485's**, and every pattern is checked against it, which the RFC calls a
  checking implementation. Everything outside the grammar is a syntax error, never reinterpreted:
  the escapes `\d`, `\w`, `\s` and their complements, `\b`, back-references, `(?:` and lookaround,
  non-greedy quantifiers, character-class subtraction (`[a-z-[aeiou]]`), Unicode blocks
  (`\p{IsGreek}`), the short form `\pL`, and an empty class `[]`.
- **A range or quantifier out of order is refused too.** The grammar alone admits `[z-a]` and
  `a{2,1}`, but the RFC gives a pattern the meaning XML Schema gives its regular expressions, and
  XML Schema makes a range whose start is above its end invalid and defines a quantifier `{n,m}`
  only where `n` is at most `m`.
- **The categories are the Unicode general categories the RFC's grammar lists**, case-sensitive:
  `L`, `M`, `N`, `P`, `Z`, `S`, `C` and their two-letter subcategories, except `Cs`, which the RFC
  does not admit. They are listed under [Unicode general categories](#unicode-general-categories).
- **Matching is whole-string.** The RFC defines one operation, whether a whole string matches a
  pattern, so a pattern is never searched for within the input, and `^` and `$` are ordinary
  literal characters.
- **`.` matches any character except line feed and carriage return.**
- **Matching is by code point**, which is what a Python `str` holds, so `.` matches one
  supplementary character.
- **An input holding a lone surrogate matches no pattern.** RFC 9485 matches sequences of Unicode
  scalar values, and a Python `str` may hold a surrogate code point, which is none. `matches`
  returns `False` for such a string, whatever the pattern, and a source of categories is never
  asked about the surrogate.
- **The Unicode version is the Python's.** RFC 9485 names no Unicode version, and `\p{..}` is
  answered by `unicodedata.category`, so choosing a Python chooses the Unicode version a pattern is
  judged by: 14.0 on Python 3.11, 15.0 on 3.12, 15.1 on 3.13, 16.0 on 3.14 and 17.0 on 3.15,
  unless the caller supplies a source of categories. The library carries no table of its own and
  reports no version. See
  [The Unicode version moves with the Python](#the-unicode-version-moves-with-the-python).

## Unicode general categories

`\p{Name}` matches a character in the category, `\P{Name}` one outside it, and either may stand in
a class. These are the 36 names admitted. A one-letter group covers the subcategories it lists, and
a two-letter name is also what `unicodedata.category`, and any other
[category source](#supplying-the-categories), answers. Each example's category is the same in every
Unicode version from 14.0 on, so on every Python from 3.11 on.

| Name | Unicode name          | Covers                             | Example |
| ---- | --------------------- | ---------------------------------- | ------- |
| `L`  | Letter                | `Lu` `Ll` `Lt` `Lm` `Lo`           | `A`     |
| `Lu` | Uppercase_Letter      |                                    | `A`     |
| `Ll` | Lowercase_Letter      |                                    | `a`     |
| `Lt` | Titlecase_Letter      |                                    | U+01C5  |
| `Lm` | Modifier_Letter       |                                    | U+02B0  |
| `Lo` | Other_Letter          |                                    | U+05D0  |
| `M`  | Mark                  | `Mn` `Mc` `Me`                     | U+0300  |
| `Mn` | Nonspacing_Mark       |                                    | U+0300  |
| `Mc` | Spacing_Mark          |                                    | U+0903  |
| `Me` | Enclosing_Mark        |                                    | U+20DD  |
| `N`  | Number                | `Nd` `Nl` `No`                     | `0`     |
| `Nd` | Decimal_Number        |                                    | `0`     |
| `Nl` | Letter_Number         |                                    | U+2160  |
| `No` | Other_Number          |                                    | U+00B2  |
| `P`  | Punctuation           | `Pc` `Pd` `Ps` `Pe` `Pi` `Pf` `Po` | `!`     |
| `Pc` | Connector_Punctuation |                                    | `_`     |
| `Pd` | Dash_Punctuation      |                                    | `-`     |
| `Ps` | Open_Punctuation      |                                    | `(`     |
| `Pe` | Close_Punctuation     |                                    | `)`     |
| `Pi` | Initial_Punctuation   |                                    | U+00AB  |
| `Pf` | Final_Punctuation     |                                    | U+00BB  |
| `Po` | Other_Punctuation     |                                    | `!`     |
| `Z`  | Separator             | `Zs` `Zl` `Zp`                     | U+0020  |
| `Zs` | Space_Separator       |                                    | U+0020  |
| `Zl` | Line_Separator        |                                    | U+2028  |
| `Zp` | Paragraph_Separator   |                                    | U+2029  |
| `S`  | Symbol                | `Sm` `Sc` `Sk` `So`                | `+`     |
| `Sm` | Math_Symbol           |                                    | `+`     |
| `Sc` | Currency_Symbol       |                                    | `$`     |
| `Sk` | Modifier_Symbol       |                                    | `^`     |
| `So` | Other_Symbol          |                                    | U+00A9  |
| `C`  | Other                 | `Cc` `Cf` `Cn` `Co`                | U+0007  |
| `Cc` | Control               |                                    | U+0007  |
| `Cf` | Format                |                                    | U+00AD  |
| `Cn` | Unassigned            |                                    | U+FFFF  |
| `Co` | Private_Use           |                                    | U+E000  |

`Cs` (Surrogate) is not admitted: RFC 9485's character ranges leave the surrogates out, and an
input holding a lone one matches nothing (see [Conformance](#conformance-to-rfc-9485)). So `C`
covers `Cc`, `Cf`, `Cn` and `Co`, and no `\p{..}` or `\P{..}` meets a surrogate. Nor is `LC`
(Cased_Letter) admitted. Any other name, a script such as `\p{Greek}` included, is refused, like
the forms listed under [Conformance](#conformance-to-rfc-9485).

## The Unicode version moves with the Python

Each Python release carries one version of the Unicode Character Database in its `unicodedata`
module, and `unicodedata.unidata_version` names it. A later version assigns code points an earlier
one leaves unassigned, and now and then moves an assigned code point to another category: U+0295 is
`Ll` up to Python 3.14 and `Lo` on 3.15, and U+1171E is `Mn` up to Python 3.13 and `Mc` on 3.14.
Every `\p{..}` is answered from that data:

```python
import unicodedata

from ltr8.iregex import parse_iregex

upper = parse_iregex(r"\p{Lu}")
unassigned = parse_iregex(r"\p{Cn}")

arkab = "\U00016ea0"  # BERIA ERFE CAPITAL LETTER ARKAB, assigned in Unicode 17.0
unicodedata.unidata_version  # Python 3.14: '16.0.0'     Python 3.15: '17.0.0'
unicodedata.category(arkab)  # Python 3.14: 'Cn'         Python 3.15: 'Lu'
upper.matches(arkab)  # Python 3.14: False        Python 3.15: True
unassigned.matches(arkab)  # Python 3.14: True         Python 3.15: False
```

So a string one deployment refuses, another on a newer Python accepts, and the reverse for a
pattern that names `Cn` or a negated category. A pattern holding no `\p{..}` or `\P{..}` answers
the same on every Python. Where two processes must agree on a pattern that does, run them on the
same Python release, or give both the same source.

### Supplying the categories

`parse_iregex(pattern, general_category)` takes a function from a character, a one-character `str`,
to its general category, answered as the two-letter alias the Unicode Character Database gives it:
`'Lu'`, `'Nd'`, `'Cn'` and so on, those [listed with each category](#unicode-general-categories).
That is the signature of `unicodedata.category`, which is the source when none is passed, so a
caller who must judge by one Unicode version on every Python passes another function of the same
shape. The library still carries no table, and since the vocabulary is Unicode's own, the table's
owner and this library need not name each other's types.

Two such functions are ready-made. The standard library's `unicodedata.ucd_3_2_0.category` answers
from Unicode 3.2 on every Python:

```python
import unicodedata

from ltr8.iregex import parse_iregex

unicode32 = unicodedata.ucd_3_2_0.category

dotless_j = "\u0237"  # LATIN SMALL LETTER DOTLESS J, assigned in Unicode 4.1
unicode32(dotless_j)  # 'Cn'
letter32 = parse_iregex(r"\p{L}", unicode32)
letter32.matches(dotless_j)  # False on every Python
parse_iregex(r"\p{L}").matches(dotless_j)  # True on every Python from 3.11 on
letter32 == parse_iregex(r"\p{L}")  # False: another source
```

And `unicodedata2.category`, from the `unicodedata2` package on PyPI, answers from the Unicode
version that package was built for, whichever Python runs it; pass it as it is.

The function must be pure and total over every Unicode scalar value, and safe to call from any
thread an `IRegex` it judges for is shared with. It is called only while matching, only when a
`\p{..}` or `\P{..}`, alone or in a class, is tested against a character of the input, perhaps more
than once for one character, and never for a surrogate. An answer that is a `str` but not one of
the 29 two-letter categories a scalar value can have makes `matches` raise a `ValueError` naming the
code point and the answer: `'Cs'`, a one-letter group such as `'L'`, and any other string alike. An
answer that is not a `str` makes it raise a `TypeError`. A source answering `'L'` or `1` for `é`
gives these:

```
ValueError: the general category source returned 'L' for U+00E9, which is not a two-letter general category other than Cs
TypeError: the general category source returned a value of type int for U+00E9, which is not a two-letter general category other than Cs
```

An exception the function raises propagates from `matches` unchanged.

## Rules a newcomer meets

- **Parse once, match many.** `parse_iregex` validates the pattern and compiles it to an automaton
  that every `matches` reuses. An `IRegex` holds nothing a match changes, so it may be shared
  between threads, and a source of categories may itself match.
- **Errors come only from `parse_iregex`.** `matches` raises no `IRegexParserError`. `position` is
  the index, counted in code points from 0, of the first code point of the construct refused: the
  `\` of an escape, the `[` of a class, the `(` of a group, the first character of a class range,
  the quantifier of a piece. A construct cut short by the end of the pattern is reported at its
  start. `description` is the reason alone, the kind of fault and no character of the pattern;
  `str(error)` adds the position.
- **`position` is an index into the pattern.** A `str` is a sequence of code points, so
  `pattern[error.position]` is the first character of the construct refused, a supplementary
  character before it counting as one:

  ```python
  pattern = "\U0001f600\\d"
  try:
      parse_iregex(pattern)
  except IRegexSyntaxError as error:
      error.position  # 1
      pattern[error.position]  # '\\'
  ```

- **A refusal holds nothing of the pattern, so it can be logged whatever the pattern.** `str(error)`
  is the description and the position, as in `invalid I-Regexp escape (at position 3)`, and a
  refusal for a length is its description alone. No field, note or cause holds a character of the
  pattern or a value made from it. The description is from a fixed set, each naming the kind of
  fault. A caller that shows the pattern with the refusal quotes it itself, with
  `ltr8.unicode_units.quote`:

  ```python
  from ltr8.unicode_units import quote

  pattern = "ok\n\\d"
  try:
      parse_iregex(pattern)
  except IRegexSyntaxError as error:
      print(error)  # invalid I-Regexp escape (at position 3)
      print(quote(pattern))  # "ok\u000A\u005Cd"
  ```

- **A pattern that expands too far is refused at parse.** A bounded quantifier is compiled by
  repeating its atom, and the automaton may hold at most 200,000 instructions, the final accepting
  one included; RFC 9485 allows an implementation to limit bounded quantifiers. A character, `.`, a
  class or a category escape is one instruction, so `a{199999}` is the longest run of one
  character, and `a{200000}`, `a{0,1000000}` and `(a{1000}){1000}` are refused, as the limit
  `'EXPANSION'` ("pattern expands to too many states to compile"), at the quantifier whose
  repetition crosses the limit. The limit is fixed. A quantity above 2,147,483,647 is refused too,
  as the limit `'QUANTITY'` ("quantifier is too large").
- **A pattern that nests too deeply is refused at parse.** Groups nest at most 1,000 deep; a deeper
  pattern is refused, as the limit `'NESTING'` ("groups are nested too deeply"), at the `(` that
  passes the limit. The limit is fixed. Neither `parse_iregex` nor `matches` takes more of the call
  stack for a longer or more deeply nested pattern, so neither meets the interpreter's recursion
  limit.
- **Matching is linear in the input, at a cost per character the expansion limit bounds.** There is
  no backtracking, so no pattern makes matching worse than linear, but each character of the input
  may take a step through every instruction of the automaton, up to 200,000 of them: measured on
  Python 3.13, `(a?){99999}` took about 15 seconds per 1,000 characters of input, a figure that
  depends on the machine and is only indicative. That is more than ten times what the Java library
  (0.5 to 0.8 seconds) and the TypeScript library (0.85 seconds) take for the same pattern, a step
  of pure Python costing that much more. A caller that takes both patterns and inputs from untrusted
  sources must therefore bound the length of the input as well. A typical field pattern costs
  little: `[A-Z]{3}-[0-9]{4}` matched `ABC-1234` in about 1.2 microseconds on the same machine.
- **How a pattern is matched depends on its size.** A pattern that compiles to at most 255
  character tests in an automaton of at most 1,024 instructions, which covers the usual field
  pattern, is matched with its live threads held as the bits of one `int`, and each character costs
  a test for each live thread. A larger pattern is matched by lists of the live threads, and each
  call allocates a list with a slot for each instruction of the automaton, whatever the input, so
  at most 200,000 slots (1.6 MB on a 64-bit build), which is garbage as soon as the call returns.
- **Nothing is remembered.** Where no source is passed, `unicodedata.category` is asked each time a
  category escape is tested against a character. Neither the library nor an `IRegex` keeps an
  answer, or anything else, from one call to the next.
- **A lone surrogate in the input matches nothing**, and one in a pattern is refused: RFC 9485's
  grammar admits only scalar values. A `str` holds one when it is written as `"\ud800"` or decoded
  from bytes with the `surrogateescape` or `surrogatepass` error handler.

## Building

```
python -m pip install --group dev    # pip 25.1 or later
ruff check
ruff format --check
mypy
scripts/fetch-suite.sh               # fetches the project's conformance suite into .suite/
pytest
python -m build
twine check --strict dist/*
scripts/smoke.sh                     # installs the wheel into a fresh environment and imports it
```

The tests run against `src/` on whichever Python runs `pytest`, with that Python's Unicode data.
To test on another, run them with it. `scripts/smoke.sh` makes its environment with the
interpreter `PYTHON` names, `python3` when it names none.

The tests include the project's conformance suite, which `scripts/fetch-suite.sh` fetches from the
hub into `.suite/`, at the hub commit the file `SUITE_PIN` names; without it they fail, saying to
run the script. The sdist carries the tests, `SUITE_PIN` and the script, and not the suite.

## Issues and contributions

This library is the Python port of the ltr8-iregex project, whose hub is
[ltr8-io/ltr8-iregex](https://github.com/ltr8-io/ltr8-iregex). Every port refuses and matches alike.
Every port at the same `MAJOR.MINOR` has the same surface and gives the same answers; the patch is
each port's own. Alike is defined by the project's conformance suite, kept at the hub: this library
passes every case of it, at the hub commit its file `SUITE_PIN` names. The project's documentation
is published at https://ltr8.io.

A problem with this library is reported at the hub's
[issues](https://github.com/ltr8-io/ltr8-iregex/issues). Pull requests are not accepted here: the
ports must stay in conformance, so a change is made by the project across every port at once, from
an issue at the hub, which a pull request to one port cannot do. The hub's
[CONTRIBUTING.md](https://github.com/ltr8-io/ltr8-iregex/blob/main/CONTRIBUTING.md) gives the
policy in full.

## Origin

`ltr8-iregex` was written for [TSON](https://tson.io) (Typed Schema Object Notation), whose schemas
constrain text with I-Regexp patterns. Like every port of the project, it knows nothing of TSON and
is useful without it.

## Licence

Copyright (c) 2026, [Litterat Pty Ltd](https://litterat.io).

Apache License 2.0; see [LICENSE](https://github.com/ltr8-io/ltr8-iregex-python/blob/main/LICENSE).

The grammar is [RFC 9485](https://www.rfc-editor.org/rfc/rfc9485)'s, and the docstrings of
`src/ltr8/iregex/_parse.py` quote ABNF productions from its section 3. Those productions carry the
RFC's own terms:

> Copyright (c) 2023 IETF Trust and the persons identified as authors of the code. All rights
> reserved.
>
> Redistribution and use in source and binary forms, with or without modification, is permitted
> pursuant to, and subject to the license terms contained in, the Revised BSD License set forth in
> Section 4.c of the IETF Trust's Legal Provisions Relating to IETF Documents
> (https://trustee.ietf.org/license-info).

[NOTICE](https://github.com/ltr8-io/ltr8-iregex-python/blob/main/NOTICE) holds that notice, and the published package carries it and the licence.
