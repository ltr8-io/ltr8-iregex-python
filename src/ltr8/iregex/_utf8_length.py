"""
The length of a text in UTF-8, in bytes, against a limit. A code point is one to four of them, and a
lone surrogate, which UTF-8 does not have, counts as three. A text whose ``len`` does not settle it
is encoded whole: at most four times the limit, and faster than a loop that stops at the limit.
"""

from __future__ import annotations


def is_longer_than(text: str, max_bytes: int) -> bool:
    """Whether ``text`` is more than ``max_bytes`` bytes of UTF-8."""
    return len(text) > max_bytes or len(text.encode("utf-8", "surrogatepass")) > max_bytes


def is_shorter_than(text: str, min_bytes: int) -> bool:
    """Whether ``text`` is fewer than ``min_bytes`` bytes of UTF-8."""
    return len(text) < min_bytes and len(text.encode("utf-8", "surrogatepass")) < min_bytes
