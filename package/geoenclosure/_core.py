"""Shared validation, exact rationals and backend selection. Never import flint eagerly."""

import re
from collections.abc import Sequence
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from decimal import Decimal
from fractions import Fraction
from math import gcd
from numbers import Integral
from operator import index

PIN = "0.9.0"
_active = ContextVar("geoenclosure_precision", default=None)
_bad_text = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]")
_rational = re.compile(r"0|-?[1-9][0-9]*(?:/[1-9][0-9]*)?")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def typed(value, cls, name):
    if not isinstance(value, cls):
        raise TypeError(f"{name}: expected {cls.__name__}")
    return value


def integer(value, name, minimum=0):
    if type(value) is not int:
        raise TypeError(f"{name}: expected integer")
    require(value >= minimum, f"{name}: minimum {minimum}")
    return value


def sentence(value, name):
    typed(value, str, name)
    require(value and value == value.strip() and not _bad_text.search(value),
            f"{name}: expected nonempty single line without surrounding whitespace")
    return value


def sequence(values, name, size=None):
    if isinstance(values, (str, bytes, bytearray)) or not isinstance(values, Sequence):
        raise TypeError(f"{name}: expected sequence")
    result = tuple(values)
    if size is not None:
        require(len(result) == size, f"{name}: expected {size} entries")
    return result


def flint_module():
    try:
        import flint
    except ImportError as exc:
        raise ValueError(f"arb needs python-flint=={PIN}: {exc}") from exc
    require(getattr(flint, "__version__", None) == PIN, f"arb needs python-flint=={PIN}")
    version = getattr(flint, "__FLINT_VERSION__", None)
    require(isinstance(version, str) and bool(version), "missing FLINT version")
    return flint


def versions(backend):
    if backend == "stdlib":
        return None, None
    module = flint_module()
    return module.__version__, module.__FLINT_VERSION__


def select(backend="auto"):
    typed(backend, str, "backend")
    require(backend in ("auto", "arb", "stdlib"), "unknown backend")
    if backend == "auto":
        if _active.get():
            return _active.get()[0]
        try:
            import flint  # noqa: F401
        except ModuleNotFoundError as exc:
            if exc.name != "flint":
                raise ValueError(f"broken python-flint: {exc}") from exc
            return "stdlib"
        backend = "arb"
    if backend == "arb":
        flint_module()
    return backend


def bits():
    settings = _active.get()
    return settings[1] if settings else 128


@contextmanager
def precision(bits=128, *, backend="auto"):
    integer(bits, "precision_bits", 2)
    backend = select(backend)
    work = flint_module().ctx.workprec(bits) if backend == "arb" else nullcontext()
    with work:
        token = _active.set((backend, bits))
        try:
            yield
        finally:
            _active.reset(token)


def work(backend):
    """Use 128 bits outside a context, without changing the caller's FLINT settings."""
    current = _active.get()
    if current:
        require(current[0] == backend, "mixed backends")
        if backend == "arb":
            require(flint_module().ctx.prec == current[1], "Arb precision changed")
        return nullcontext()
    return precision(backend=backend)


def decimal(n):
    # Avoid the interpreter's decimal string length limit without disabling it.
    return str(n) if n.bit_length() <= 2000 else str(Decimal(n))


def digits(s):
    return int(s) if len(s) <= 600 else int(Decimal(s))


def exact_fraction(q):
    """Keep fixed-width integer arithmetic out of Fraction operations."""
    a, b = q.numerator, q.denominator
    if type(q) is Fraction and type(a) is int and type(b) is int:
        return q
    return Fraction(index(typed(a, Integral, "numerator")),
                    index(typed(b, Integral, "denominator")))


def normalize_fraction_fields(record, *names):
    """Normalize Fraction fields during construction of frozen records."""
    for name in names:
        value = getattr(record, name)
        if isinstance(value, Fraction):
            safe = exact_fraction(value)
            if safe is not value:
                object.__setattr__(record, name, safe)


def qstr(q):
    if isinstance(q, Fraction):
        q = exact_fraction(q)
        a, b = q.numerator, q.denominator
        return decimal(a) if b == 1 else decimal(a) + "/" + decimal(b)
    return str(q)


def qtype(backend):
    return Fraction if backend == "stdlib" else flint_module().fmpq


def rational(value, backend):
    Q = qtype(backend)
    if isinstance(value, Q):
        return exact_fraction(value) if Q is Fraction else value
    if type(value) is int:
        return Q(value)
    if not isinstance(value, str):
        # Fix log 5: say what was passed, what this backend takes and how to write it.
        name = "fractions.Fraction" if Q is Fraction else "flint.fmpq"
        hint = ""
        if isinstance(value, float):
            hint = f' Write {name}(1, 4) or "1/4", not 0.25.'
        elif isinstance(value, (Fraction, int)) or type(value).__name__ in ("fmpq", "Fraction"):
            hint = f' The {backend} backend takes {name}; a string such as "1/4" works on both.'
        raise TypeError(f'rational: expected {name}, int or a rational string such as "1/4", '
                        f"got {type(value).__name__}.{hint}")
    require(_rational.fullmatch(value), "invalid rational syntax")
    num, sep, den = value.partition("/")
    a = digits(num)
    if not sep:
        return Q(a)
    b = digits(den)
    require(b >= 2 and gcd(a, b) == 1, "noncanonical rational")
    return Q(a, b)
