"""The refusal of a pattern, and the safe showing of what it quotes."""

from __future__ import annotations

from typing import Literal

_EXCERPT = 64
"""The code points of the pattern a message shows at most."""


def _escape(code_point: int) -> str:
    return f"\\u{code_point:04X}"


def _shown_code_points() -> dict[int, str]:
    """
    Each code point that could break, forge or reorder a line of a log, mapped to its escape: a
    control character (U+0000 to U+001F and U+007F to U+009F), a line or paragraph separator
    (U+2028, U+2029), a code point with Unicode's Bidi_Control property, which is invisible and
    changes the order in which a terminal or a log viewer displays the text about it, the rest of
    the message included, and a lone surrogate.
    """
    shown = [
        *range(0x20),
        *range(0x7F, 0xA0),
        0x2028,
        0x2029,
        0x061C,
        0x200E,
        0x200F,
        *range(0x202A, 0x202F),
        *range(0x2066, 0x206A),
        *range(0xD800, 0xE000),
    ]
    return {code_point: _escape(code_point) for code_point in shown}


_SHOWN = _shown_code_points()


def show_code_points(text: str) -> str:
    """
    ``text`` with each code point that could break, forge or reorder a line of a log shown as
    ``\\uXXXX``, its code in four hexadecimal digits: a control character, a line or paragraph
    separator, a bidirectional control and a lone surrogate. Whatever a description or a message
    quotes of a pattern goes through here.
    """
    return text.translate(_SHOWN)


def _excerpt(pattern: str, position: int) -> str:
    """
    The pattern as a message shows it: whole when it is at most 64 code points, and otherwise the
    64 about ``position``, a cut end marked ``...``. Only the code points shown are copied, so a
    refusal costs no more memory for a longer pattern.
    """
    length = len(pattern)
    if length <= _EXCERPT:
        return show_code_points(pattern)
    start = max(0, min(position - _EXCERPT // 2, length - _EXCERPT))
    stop = start + _EXCERPT
    head = "..." if start > 0 else ""
    tail = "..." if stop < length else ""
    return f"{head}{show_code_points(pattern[start:stop])}{tail}"


class IRegexSyntaxError(ValueError):
    """
    Raised by ``parse_iregex`` when a pattern is not an I-Regexp: outside the grammar RFC 9485
    defines, or within it and compiling to more than the expansion limit allows or nesting groups
    deeper than the nesting limit. ``IRegex.matches`` never raises it, and a pattern refused for
    its length is an ``IRegexConstraintError``.

    ``str(error)`` is ``description``, then the position and the pattern, as in
    ``'\\d' is not a valid I-Regexp escape (at position 0 in "\\d{4}")``. It can be logged whatever
    the pattern: a pattern longer than 64 code points is shown as the 64 around the position
    refused, each end cut off marked ``...``, and a code point that could break, forge or reorder a
    line of a log is shown as ``\\uXXXX``. The message is for reading; ``pattern`` is the pattern
    whole, and a plain ``str``: an instance of a subclass of ``str`` is held as the ``str`` it is.

    Attributes:
        description: Why the pattern was refused, without its position or the pattern, for a
            caller that words its own message. A fragment of the pattern it quotes is shown as the
            message shows the pattern.
        pattern: The pattern refused, whole, as a plain ``str``: an instance of a subclass of
            ``str`` is held as the ``str`` it is.
        position: The index, counted in code points from 0 (the ``str`` index), of the first code
            point of the construct refused: the ``\\`` of an escape, the ``[`` of a class, the
            ``(`` of a group, the first character of a class range, the quantifier of a piece, or
            the character the grammar admits nowhere. A construct cut short by the end of the
            pattern is reported at its start, never at the end.
    """

    description: str
    pattern: str
    position: int

    def __init__(self, description: str, pattern: str, position: int) -> None:
        super().__init__(
            f'{description} (at position {position} in "{_excerpt(pattern, position)}")'
        )
        self.description = description
        self.pattern = pattern
        self.position = position

    def __reduce__(
        self,
    ) -> tuple[type[IRegexSyntaxError], tuple[str, str, int], dict[str, object]]:
        # The message is built from the three; unpickling passes them to the constructor again. The
        # rest, such as the notes, is what a caller added.
        return type(self), (self.description, self.pattern, self.position), self.__dict__


class IRegexConstraintError(ValueError):
    """
    Raised by ``parse_iregex`` when a pattern is shorter than ``min_length`` or longer than
    ``max_length``. Such a pattern is not malformed, and may be an I-Regexp: the library declines
    it before its grammar is judged, so this is no ``IRegexSyntaxError`` and has no position.
    ``IRegex.matches`` never raises it.

    ``str(error)`` is ``description``, then the pattern, as in ``pattern is shorter than the minimum
    length of 3 in UTF-8 bytes (in "ab")``. It can be logged whatever the pattern: the pattern is
    shown as an ``IRegexSyntaxError`` shows one, but from its start, so that one longer than 64 code
    points is its first 64 and ``...``. The message is for reading; ``pattern`` is the pattern
    whole, and a plain ``str``: an instance of a subclass of ``str`` is held as the ``str`` it is.

    Attributes:
        constraint: The option that refused the pattern: ``'MIN_LENGTH'``, or ``'MAX_LENGTH'``, set
            or by default. A minor version may add a constraint; a caller that matches every
            constraint keeps a default arm.
        description: Why the pattern was refused, without the pattern, for a caller that words its
            own message.
        pattern: The pattern refused, whole, as a plain ``str``: an instance of a subclass of
            ``str`` is held as the ``str`` it is.
    """

    constraint: Literal["MIN_LENGTH", "MAX_LENGTH"]
    description: str
    pattern: str

    def __init__(
        self, constraint: Literal["MIN_LENGTH", "MAX_LENGTH"], description: str, pattern: str
    ) -> None:
        super().__init__(f'{description} (in "{_excerpt(pattern, 0)}")')
        self.constraint = constraint
        self.description = description
        self.pattern = pattern

    def __reduce__(
        self,
    ) -> tuple[
        type[IRegexConstraintError],
        tuple[Literal["MIN_LENGTH", "MAX_LENGTH"], str, str],
        dict[str, object],
    ]:
        # As IRegexSyntaxError's: the message is built from the three again.
        return type(self), (self.constraint, self.description, self.pattern), self.__dict__
