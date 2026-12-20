"""Root windows of a function of one variable with interval parameters (added in 0.4.0).

The caller supplies enclosures of p and of its derivative dp over an interval
of x, valid for every value of the parameters (for example the parameter cell
that cover.run passes to the classifier). isolate() splits [lo, hi] at rational
midpoints and decides each piece from strict signs only:

1. p strictly signed on the piece: no root.
2. dp strictly signed on the piece: p is strictly monotone there. Opposite
   strict signs of p at the two endpoint points give exactly one simple root
   inside; equal strict signs give none; an endpoint sign containing 0 leaves
   the piece open.
3. Otherwise split, up to max_depth, then leave the piece open.

Neighbouring open pieces are joined into one window. When every joined piece
has the same strict sign of dp, the window is decided as in step 2 from the
signs of p at its outer endpoints. This handles a root that moves across a
split point as the parameters vary, where no single piece can hold it.

Only a complete result claims anything. Then, for every parameter value, each
window holds exactly one simple root in its open interior, p is nonzero at
both window endpoints, and [lo, hi] holds no other root. An incomplete result
returns no windows and states one ledger reason code, and (from 0.5.0) a short
detail saying where it stopped.

A root that moves with the parameters and crosses lo or hi makes the whole call
incomplete (SIGN): the sign of p at that end is not strict over the parameter
cell. Splitting the cell does not help, because the small cell that holds the
crossing always remains. Choose ends where p is strictly signed; clear_end()
moves an end until it is (added in 0.5.0). shrink() narrows a window from both
ends independently, so it also narrows a window whose root moves inside it.
"""

from dataclasses import dataclass

from ._core import integer, qstr, rational, require, select, typed, work
from .enclose import Interval, interval, point
from .read import Sign, sign

__all__ = ["RootWindow", "Roots1D", "isolate", "shrink", "clear_end"]

_STRICT = (Sign.POS, Sign.NEG)


@dataclass(frozen=True)
class RootWindow:
    """lo < hi are exact rationals. slope is Sign.POS or Sign.NEG, the sign of dp."""
    lo: object
    hi: object
    slope: Sign


@dataclass(frozen=True)
class Roots1D:
    """complete, windows in increasing order, reason (None or a ledger code), evals,
    and detail: None when complete, else one line saying where it stopped (0.5.0)."""
    complete: bool
    windows: tuple
    reason: object
    evals: int
    detail: object = None


class _Limit(Exception):
    pass


class _Calls:
    def __init__(self, backend, limit):
        self.backend, self.limit, self.count = backend, limit, 0

    def sign(self, f, x, name):
        if self.count >= self.limit:
            raise _Limit
        self.count += 1
        value = f(x)
        typed(value, Interval, name)
        require(value.backend == self.backend, "mixed backends")
        return sign(value)


def _ends(calls, p, a, b, slope, where=None):
    """Decide a monotone stretch [a, b] from the signs of p at its endpoints.

    `where`, if given, is a list that receives the first endpoint whose sign of p
    is not strict."""
    left = calls.sign(p, point(a), "p value")
    right = calls.sign(p, point(b), "p value")
    if left not in _STRICT or right not in _STRICT:
        if where is not None:
            where.append(a if left not in _STRICT else b)
        return "open"
    if left == right:
        return "none"
    if (left, right) != ((Sign.NEG, Sign.POS) if slope == Sign.POS else (Sign.POS, Sign.NEG)):
        raise ValueError("enclosures of p and dp are inconsistent")
    return "one"


def _pieces(calls, p, dp, a0, b0, max_depth):
    """Yield (a, b, kind, slope) left to right; kind is none, one or open."""
    stack = [(a0, b0, 0)]
    while stack:
        a, b, depth = stack.pop()
        if calls.sign(p, interval(a, b), "p value") in _STRICT:
            yield a, b, "none", None
            continue
        slope = calls.sign(dp, interval(a, b), "dp value")
        if slope in _STRICT:
            yield a, b, _ends(calls, p, a, b, slope), slope
            continue
        if depth >= max_depth:
            yield a, b, "open", None
            continue
        m = (a + b) / 2
        stack.append((m, b, depth + 1))
        stack.append((a, m, depth + 1))


def _join(calls, p, group):
    """Return (window or None, reason or None, detail or None) for a run of
    neighbouring open pieces."""
    a, b = group[0][0], group[-1][1]
    span = f"[{qstr(a)}, {qstr(b)}]"
    deep = [piece for piece in group if piece[3] is None]
    if deep:
        x, y = deep[0][0], deep[0][1]
        return None, "DEPTH", (f"no strict sign of dp on [{qstr(x)}, {qstr(y)}] "
                               "at the depth limit")
    slopes = {slope for _, _, _, slope in group}
    if len(slopes) != 1:
        return None, "SIGN", f"joined pieces on {span} have different signs of dp"
    slope, = slopes
    where = []
    kind = _ends(calls, p, a, b, slope, where)
    if kind == "open":
        return None, "SIGN", (f"sign of p not strict at x = {qstr(where[0])}, an end of "
                              f"the window {span}")
    return (RootWindow(a, b, slope) if kind == "one" else None), None, None


def _tighten(calls, p, window, times):
    a, b, slope = window.lo, window.hi, window.slope
    left = Sign.NEG if slope == Sign.POS else Sign.POS
    for _ in range(times):
        m = (a + b) / 2
        try:
            s = calls.sign(p, point(m), "p value")
        except _Limit:
            break
        if s not in _STRICT:
            break
        if s == left:
            a = m
        else:
            b = m
    return RootWindow(a, b, slope)


def isolate(lo, hi, p, dp, *, max_depth, max_evals, tighten=0):
    """Isolate the roots of p on [lo, hi]. See the module docstring for the contract.

    p and dp map an Interval of x to an Interval. Each call of p or dp counts
    as one evaluation, including the optional tightening, which halves each
    window up to `tighten` times while keeping strict opposite endpoint signs.
    Running out of evaluations during tightening keeps the result complete.
    """
    backend = select()
    a0, b0 = rational(lo, backend), rational(hi, backend)
    require(a0 < b0, "expected lo < hi")
    integer(max_depth, "max_depth")
    integer(max_evals, "max_evals", 1)
    integer(tighten, "tighten")
    require(callable(p) and callable(dp), "p and dp must be callable")
    calls = _Calls(backend, max_evals)
    windows, group = [], []
    with work(backend):
        try:
            for piece in _pieces(calls, p, dp, a0, b0, max_depth):
                if piece[2] == "open":
                    group.append(piece)
                    continue
                if group:
                    window, reason, detail = _join(calls, p, group)
                    if reason:
                        return Roots1D(False, (), reason, calls.count, detail)
                    if window:
                        windows.append(window)
                    group = []
                if piece[2] == "one":
                    windows.append(RootWindow(piece[0], piece[1], piece[3]))
            if group:
                window, reason, detail = _join(calls, p, group)
                if reason:
                    return Roots1D(False, (), reason, calls.count, detail)
                if window:
                    windows.append(window)
        except _Limit:
            return Roots1D(False, (), "INNER_LIMIT", calls.count,
                           f"max_evals = {max_evals} reached")
        windows = tuple(_tighten(calls, p, w, tighten) for w in windows)
    return Roots1D(True, windows, None, calls.count)


def shrink(window, p, *, times, max_evals):
    """Narrow a window of a complete result from both ends independently (0.5.0).

    The lower end moves up by bisection while p keeps its strict sign there, and
    then the upper end moves down in the same way. Unlike `tighten`, which halves
    the whole window and stops where the root moves across the midpoint, each end
    approaches the range swept by the root over the parameter cell. p must be the
    same enclosure that produced the window, over the same parameters. Each end
    takes at most `times` evaluations, and all of them at most `max_evals`.
    Returns (RootWindow, evals). Running out keeps the window valid.
    """
    typed(window, RootWindow, "window")
    require(window.slope in _STRICT, "window slope must be POS or NEG")
    integer(times, "times")
    integer(max_evals, "max_evals", 1)
    require(callable(p), "p must be callable")
    backend = select()
    lo, hi = rational(window.lo, backend), rational(window.hi, backend)
    require(lo < hi, "expected lo < hi")
    left = Sign.NEG if window.slope == Sign.POS else Sign.POS
    right = Sign.POS if window.slope == Sign.POS else Sign.NEG
    calls = _Calls(backend, max_evals)
    with work(backend):
        try:
            top = hi
            for _ in range(times):
                m = (lo + top) / 2
                if calls.sign(p, point(m), "p value") == left:
                    lo = m
                else:
                    top = m
            bottom = lo
            for _ in range(times):
                m = (bottom + hi) / 2
                if calls.sign(p, point(m), "p value") == right:
                    hi = m
                else:
                    bottom = m
        except _Limit:
            pass
    return RootWindow(lo, hi, window.slope), calls.count


def clear_end(p, q, step, *, max_steps):
    """Find an end where p is strictly signed over the parameter cell (0.5.0).

    Try q, q + step, q + 2*step, ... (step may be negative) and return
    (x, sign, evals) for the first x where the sign of p(point(x)) is strict,
    or (None, None, evals) after max_steps evaluations. Use it before isolate()
    when a root moving with the parameters may cross the intended end. Keeping
    x inside the range that matters is the caller's responsibility.
    """
    require(callable(p), "p must be callable")
    integer(max_steps, "max_steps", 1)
    backend = select()
    x, h = rational(q, backend), rational(step, backend)
    require(h != 0, "step must be nonzero")
    calls = _Calls(backend, max_steps)
    with work(backend):
        try:
            while True:
                s = calls.sign(p, point(x), "p value")
                if s in _STRICT:
                    return x, s, calls.count
                x = x + h
        except _Limit:
            return None, None, calls.count
