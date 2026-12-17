# Changelog

What each version of `ltr8-iregex` changed. Its `MAJOR.MINOR` is the project's, the same in every
port; its patch is this port's own.

## Unreleased

## 1.1.0 - 2026-12-17

What breaks:

- **A limit is its own kind of refusal.** A pattern that expands to more than 200,000 instructions
  (`'EXPANSION'`), nests groups more than 1,000 deep (`'NESTING'`), or has a quantifier whose count
  is past 2^31 - 1 (`'QUANTITY'`) is refused with the new `IRegexLimitError`, with `limit`, `bound`,
  `description` and `position`, and 1.0.0 refused it with an `IRegexSyntaxError`. A caller that
  caught the syntax error for one of them catches `IRegexLimitError`, or the new base
  `IRegexParserError`. A description and a position are as they were
  ([ltr8-io/ltr8-iregex#38](https://github.com/ltr8-io/ltr8-iregex/issues/38)).
- **A pattern longer than 1,024 code points is refused**, and 1.0.0 reads it. A higher limit
  reads it, up to 8,192: `parse_iregex(pattern, max_length=8_192)`. The refusal is the new
  `IRegexConstraintError`, a `ValueError` that is no `IRegexSyntaxError`. A pattern longer than
  8,192 is not read ([#18](https://github.com/ltr8-io/ltr8-iregex/issues/18)).
- **A refusal holds nothing of the pattern**, so that it is safe to log whatever the pattern holds
  ([#31](https://github.com/ltr8-io/ltr8-iregex/issues/31)). `str(error)` of an `IRegexSyntaxError`
  is the description and the position, as in `invalid I-Regexp escape (at position 0)`, where 1.0.0
  quoted the pattern and its pieces. `IRegexSyntaxError.pattern` is gone, and so is the `pattern`
  argument of its constructor, which is `IRegexSyntaxError(description, position)`. A description
  names the kind of fault and no character, so these are reworded: `unexpected closing parenthesis`,
  `expected a closing parenthesis`, `expected an opening brace`, `expected a closing brace`,
  `trailing backslash`, `trailing backslash in character class`, `unexpected character where an atom
  was expected`, `invalid character inside a character class`, `invalid I-Regexp escape`, `invalid
  I-Regexp Unicode category`, `character range is out of order` and `quantifier bounds are out of
  order`. A caller that compares a message compares the new wording, and one that showed the pattern
  quotes it with `ltr8.unicode_units.quote`.
- **A pickle that 1.0.0 made of a pattern longer than 1,024 does not load**, for the same reason: it
  calls `parse_iregex` with no limit stated. Unpickling raises `IRegexConstraintError`; the
  pattern is not in the pickle's error, and is parsed again by the caller who has it. Every other
  pickle that 1.0.0 made of an `IRegex` loads
  ([#18](https://github.com/ltr8-io/ltr8-iregex/issues/18)). A refusal that 1.0.0 pickled does not
  load: its constructor took the pattern, and unpickling raises `TypeError`. A refusal's pickle is
  kept within one version, not between versions.

What else changes:

- Added: `IRegexParserError`, a `ValueError`, the base of every refusal of a pattern, named after
  the parser that raises it. It is an `IRegexSyntaxError`, an `IRegexConstraintError` or an
  `IRegexLimitError`, and no other; a later version may add a kind, so a caller keeps a default
  arm. `Limit` is the type of a limit's name.
- Added: `IRegexConstraintError` has `constraint`, `description` and `bound`, the figure the length
  was held to, the `min_length` or the `max_length`, an `int`. Its constructor takes the three, in
  that order.
- Changed: the conformance suite is pinned to hub commit `13bdee3`, tagged `v1.1.0`. The reader
  maps the hub README's list of limits onto `IRegexLimitError`.
- Changed: the message of a category source's bad answer escapes the answer by the units library's
  set (`ltr8.unicode_units.escape`), where it was escaped by this library's own list, and names the
  code point by `code_point_name`.
- Added: a dependency on ltr8-unicode-units (`ltr8-unicode-units>=1.0,<2`), which names a code
  point in the message of a category source's bad answer. A length counts code points, a lone
  surrogate one, as every length bound of the ltr8 libraries does
  ([#31](https://github.com/ltr8-io/ltr8-iregex/issues/31)).
- Added: `parse_iregex` takes the least and the greatest length of a pattern, `min_length` and
  `max_length`, by keyword. A pickle that this version makes of a pattern longer than 1,024 loads in
  this version and not in 1.0.0, whose `parse_iregex` has no `max_length`
  ([#18](https://github.com/ltr8-io/ltr8-iregex/issues/18)). A pickle of a pattern of 1,024 or fewer
  is the pickle 1.0.0 makes, and either version reads the other's.
- Fixed: a refusal that is pickled or copied keeps what a caller added to it, its notes and its
  attributes ([#24](https://github.com/ltr8-io/ltr8-iregex/issues/24)).
- Fixed: a pattern that is an instance of a subclass of `str` is read as the `str` it is. Its own
  `__getitem__`, `__repr__` and `translate` were run, so that a refusal's message and the `repr`
  of the pattern showed what the subclass says, and `markupsafe.Markup` gave its own. `pattern`
  of an `IRegex` is now a plain `str`.

## 1.0.0 - 2026-12-09

The first release. It parses a pattern of I-Regexp, RFC 9485, and tests whether a whole string
matches it, in linear time. The prerelease 1.0.0rc1, of the same day, has the same code.
