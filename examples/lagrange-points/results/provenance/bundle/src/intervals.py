"""Outward binary-128 interval primitives using only exact stdlib arithmetic.

This is the INDEPENDENT_CHECK implementation.  No model evaluation occurs on
import.  Rational input and each arithmetic primitive are rounded outwards;
integer square root proves both directed square-root endpoints.  Binary floats
are rejected in proof arithmetic.
"""

from fractions import Fraction
from math import isqrt

PRECISION_BITS = 128


class IntervalError(ValueError):
    """A reversed interval or a contradictory intersection."""


class UndefinedInterval(ArithmeticError):
    """A denominator or square root is not defined on the entire box."""


def as_fraction(value):
    if type(value) not in (int, str, Fraction):
        raise TypeError("proof numbers must be exact integers, fractions, or strings")
    return Fraction(value)


def power_two(exponent):
    return Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)


def floor_log2_positive(value):
    value = as_fraction(value)
    if value <= 0:
        raise ValueError("positive rational required")
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    if value < power_two(exponent):
        exponent -= 1
    return exponent


def round_binary(value, upward=False):
    value = as_fraction(value)
    if not value:
        return Fraction(0)
    unit = power_two(floor_log2_positive(abs(value)) - PRECISION_BITS + 1)
    scaled = value / unit
    integer = (-(-scaled.numerator // scaled.denominator) if upward
               else scaled.numerator // scaled.denominator)
    return integer * unit


def sqrt_endpoint(value, upward=False):
    value = as_fraction(value)
    if value < 0:
        raise UndefinedInterval("negative square-root argument")
    if not value:
        return Fraction(0)
    exponent = floor_log2_positive(value) // 2
    unit = power_two(exponent - PRECISION_BITS + 1)
    scaled = value / (unit * unit)
    integer = isqrt(scaled.numerator // scaled.denominator)
    lower = integer * unit
    if upward and lower * lower != value:
        return (integer + 1) * unit
    return lower


class Interval:
    __slots__ = ("lo", "hi")

    def __init__(self, lo, hi=None):
        lo, hi = as_fraction(lo), as_fraction(lo if hi is None else hi)
        if lo > hi:
            raise IntervalError("reversed interval")
        self.lo = round_binary(lo, False)
        self.hi = round_binary(hi, True)

    @staticmethod
    def coerce(value):
        return value if isinstance(value, Interval) else Interval(value)

    def __add__(self, other):
        other = self.coerce(other)
        return Interval(self.lo + other.lo, self.hi + other.hi)

    __radd__ = __add__

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + (-self.coerce(other))

    def __rsub__(self, other):
        return self.coerce(other) - self

    def __mul__(self, other):
        other = self.coerce(other)
        products = (self.lo * other.lo, self.lo * other.hi,
                    self.hi * other.lo, self.hi * other.hi)
        return Interval(min(products), max(products))

    __rmul__ = __mul__

    def reciprocal(self):
        if self.contains_zero():
            raise UndefinedInterval("division by an interval containing zero")
        return Interval(1 / self.hi, 1 / self.lo)

    def __truediv__(self, other):
        return self * self.coerce(other).reciprocal()

    def __rtruediv__(self, other):
        return self.coerce(other) / self

    def square(self):
        values = (self.lo * self.lo, self.hi * self.hi)
        return Interval(0 if self.contains_zero() else min(values), max(values))

    def __pow__(self, exponent):
        if type(exponent) is not int or exponent < 0:
            raise TypeError("only nonnegative integer interval powers are supported")
        result, base = Interval(1), self
        while exponent:
            if exponent & 1:
                result = result * base
            exponent //= 2
            if exponent:
                base = base.square()
        return result

    def sqrt(self):
        if self.lo < 0:
            raise UndefinedInterval("square root is undefined on the entire interval")
        return Interval(sqrt_endpoint(self.lo, False), sqrt_endpoint(self.hi, True))

    def abs(self):
        if self.lo >= 0:
            return Interval(self.lo, self.hi)
        if self.hi <= 0:
            return -self
        return Interval(0, max(-self.lo, self.hi))

    def intersect(self, other):
        other = self.coerce(other)
        return Interval(max(self.lo, other.lo), min(self.hi, other.hi))

    def contains_zero(self):
        return self.lo <= 0 <= self.hi

    def strict_sign(self):
        return 1 if self.lo > 0 else -1 if self.hi < 0 else 0

    def midpoint(self):
        return (self.lo + self.hi) / 2

    def width(self):
        return round_binary(self.hi - self.lo, True)

    def magnitude(self):
        return max(abs(self.lo), abs(self.hi))

    def to_json(self):
        return [str(self.lo), str(self.hi)]

    def __repr__(self):
        return f"Interval({str(self.lo)!r}, {str(self.hi)!r})"


I = Interval
