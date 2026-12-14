# Changelog

What each version of `ltr8-iregex` changed. The versions are the project's, the same in every port.

## Unreleased

What breaks:

- **A pattern longer than 1,024 bytes of UTF-8 is refused**, and 1.0.0 reads it. A higher limit
  reads it, up to 8,192: `parse_iregex(pattern, max_length=8_192)`. The refusal is the new
  `IRegexConstraintError`, a `ValueError` that is no `IRegexSyntaxError`. A pattern longer than
  8,192 is not read ([#18](https://github.com/ltr8-io/ltr8-iregex/issues/18)).
- **A pickle that 1.0.0 made of a pattern longer than 1,024 does not load**, for the same reason: it
  calls `parse_iregex` with no limit stated. Unpickling raises `IRegexConstraintError`, whose
  `pattern` may be parsed again with a higher limit. Every other pickle of 1.0.0 loads
  ([#18](https://github.com/ltr8-io/ltr8-iregex/issues/18)).

What else changes:

- Added: `parse_iregex` takes the least and the greatest length of a pattern, `min_length` and
  `max_length`, by keyword. A pickle of a pattern longer than 1,024 loads in this version and not in
  1.0.0 ([#18](https://github.com/ltr8-io/ltr8-iregex/issues/18)).
- Fixed: a refusal that is pickled or copied keeps what a caller added to it, its notes and its
  attributes ([#24](https://github.com/ltr8-io/ltr8-iregex/issues/24)).
- Fixed: a pattern that is an instance of a subclass of `str` is read as the `str` it is. Its own
  `__getitem__`, `__repr__` and `translate` were run, so that a refusal's message and the `repr`
  of the pattern showed what the subclass says, and `markupsafe.Markup` gave its own. `pattern`
  of an `IRegex` and of a refusal is now a plain `str`.

## 1.0.0 - 2026-12-09

The first release. It parses a pattern of I-Regexp, RFC 9485, and tests whether a whole string
matches it, in linear time. The prerelease 1.0.0rc1, of the same day, has the same code.
