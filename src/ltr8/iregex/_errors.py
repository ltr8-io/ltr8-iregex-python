"""The refusal of a pattern."""

from __future__ import annotations

from typing import Literal


class IRegexSyntaxError(ValueError):
    """
    Raised by ``parse_iregex`` when a pattern is not an I-Regexp: outside the grammar RFC 9485
    defines, or within it and compiling to more than the expansion limit allows or nesting groups
    deeper than the nesting limit. ``IRegex.matches`` never raises it, and a pattern refused for
    its length is an ``IRegexConstraintError``.

    ``str(error)`` is ``description``, then the position, as in
    ``invalid I-Regexp escape (at position 0)``. The error holds nothing of the pattern, in its
    message or in any attribute, and has no cause, so it can be logged whatever the pattern holds.
    A caller that shows the pattern with the refusal quotes it itself, with
    ``ltr8.unicode_units.quote``.

    Attributes:
        description: Why the pattern was refused, without its position: the kind of fault, naming
            no character of the pattern.
        position: The index, counted in code points from 0 (the ``str`` index), of the first code
            point of the construct refused: the ``\\`` of an escape, the ``[`` of a class, the
            ``(`` of a group, the first character of a class range, the quantifier of a piece, or
            the character the grammar admits nowhere. A construct cut short by the end of the
            pattern is reported at its start, never at the end.
    """

    description: str
    position: int

    def __init__(self, description: str, position: int) -> None:
        super().__init__(f"{description} (at position {position})")
        self.description = description
        self.position = position

    def __reduce__(
        self,
    ) -> tuple[type[IRegexSyntaxError], tuple[str, int], dict[str, object]]:
        # The message is built from the two; unpickling passes them to the constructor again. The
        # rest, such as the notes, is what a caller added.
        return type(self), (self.description, self.position), self.__dict__


class IRegexConstraintError(ValueError):
    """
    Raised by ``parse_iregex`` when a pattern is shorter than ``min_length`` or longer than
    ``max_length``. Such a pattern is not malformed, and may be an I-Regexp: the library declines
    it before its grammar is judged, so this is no ``IRegexSyntaxError`` and has no position.
    ``IRegex.matches`` never raises it.

    ``str(error)`` is ``description``, as in ``pattern is shorter than the minimum length of 3 in
    code points``. The error holds nothing of the pattern, and has no cause.

    Attributes:
        constraint: The option that refused the pattern: ``'MIN_LENGTH'``, or ``'MAX_LENGTH'``, set
            or by default. A minor version may add a constraint; a caller that matches every
            constraint keeps a default arm.
        description: Why the pattern was refused, which states the limit.
    """

    constraint: Literal["MIN_LENGTH", "MAX_LENGTH"]
    description: str

    def __init__(self, constraint: Literal["MIN_LENGTH", "MAX_LENGTH"], description: str) -> None:
        super().__init__(description)
        self.constraint = constraint
        self.description = description

    def __reduce__(
        self,
    ) -> tuple[
        type[IRegexConstraintError],
        tuple[Literal["MIN_LENGTH", "MAX_LENGTH"], str],
        dict[str, object],
    ]:
        # As IRegexSyntaxError's: the message is built from the two again.
        return type(self), (self.constraint, self.description), self.__dict__
