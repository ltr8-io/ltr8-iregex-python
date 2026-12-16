"""The refusal of a pattern."""

from __future__ import annotations

from typing import Literal, TypeAlias

# A minor version may add a limit; a caller that matches every limit keeps a default arm.
Limit: TypeAlias = Literal["EXPANSION", "NESTING", "QUANTITY"]


class IRegexParserError(ValueError):
    """
    Raised by ``parse_iregex`` when it refuses a pattern. It is always an ``IRegexSyntaxError``, an
    ``IRegexConstraintError`` or an ``IRegexLimitError``, and no other. A later version may add a
    kind, so a caller keeps a default arm.
    """


class IRegexSyntaxError(IRegexParserError):
    """
    Raised by ``parse_iregex`` when a pattern is not an I-Regexp: outside the grammar RFC 9485
    defines. ``IRegex.matches`` never raises it. A pattern refused for its length is an
    ``IRegexConstraintError``, and one that passes the expansion, nesting or quantity limit is an
    ``IRegexLimitError``.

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


class IRegexConstraintError(IRegexParserError):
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
        description: Why the pattern was refused, which states the bound.
        bound: The figure the pattern's length was held to, in code points, an ``int``: the
            ``min_length`` or the ``max_length``, set or by default. It is the bound and nothing of
            the pattern.
    """

    constraint: Literal["MIN_LENGTH", "MAX_LENGTH"]
    description: str
    bound: int

    def __init__(
        self, constraint: Literal["MIN_LENGTH", "MAX_LENGTH"], description: str, bound: int
    ) -> None:
        super().__init__(description)
        self.constraint = constraint
        self.description = description
        self.bound = bound

    def __reduce__(
        self,
    ) -> tuple[
        type[IRegexConstraintError],
        tuple[Literal["MIN_LENGTH", "MAX_LENGTH"], str, int],
        dict[str, object],
    ]:
        # As IRegexSyntaxError's: the message is built from the three again.
        return type(self), (self.constraint, self.description, self.bound), self.__dict__


class IRegexLimitError(IRegexParserError):
    """
    Raised by ``parse_iregex`` when a pattern passes a limit that no option moves: it is no
    I-Regexp that the library declines, but one that it cannot compile, and its receiver is to use
    another reader. ``IRegex.matches`` never raises it.

    ``str(error)`` is ``description``, then the position, as an ``IRegexSyntaxError``'s is. The
    error holds nothing of the pattern, in its message or in any attribute, and has no cause.

    Attributes:
        limit: Which limit. ``'EXPANSION'``: the pattern compiles to more than 200,000
            instructions. ``'NESTING'``: more than 1,000 groups are open at once. ``'QUANTITY'``: a
            quantifier's count is past 2^31 - 1.
        bound: The limit's figure, an ``int``: 200,000, 1,000 or 2,147,483,647.
        description: Why the pattern was refused, without its position.
        position: The index, counted in code points from 0, of the construct that passes the limit:
            the quantifier whose repetition crosses the expansion limit, the ``(`` that passes the
            nesting limit, and the quantifier whose count is too large.
    """

    limit: Limit
    bound: int
    description: str
    position: int

    def __init__(self, limit: Limit, bound: int, description: str, position: int) -> None:
        super().__init__(f"{description} (at position {position})")
        self.limit = limit
        self.bound = bound
        self.description = description
        self.position = position

    def __reduce__(
        self,
    ) -> tuple[type[IRegexLimitError], tuple[Limit, int, str, int], dict[str, object]]:
        # As IRegexSyntaxError's: the message is built from the four again.
        return type(self), (self.limit, self.bound, self.description, self.position), self.__dict__
