"""Read a sign without a numerical zero tolerance."""

from enum import Enum

from ._core import typed
from .enclose import Interval


class Sign(Enum):
    POS = "POS"
    NEG = "NEG"
    EXACT_ZERO = "EXACT_ZERO"
    CONTAINS_ZERO = "CONTAINS_ZERO"


def sign(x):
    typed(x, Interval, "x")
    if x.lo > 0:
        return Sign.POS
    if x.hi < 0:
        return Sign.NEG
    if x.lo == x.hi == 0:
        return Sign.EXACT_ZERO
    return Sign.CONTAINS_ZERO
