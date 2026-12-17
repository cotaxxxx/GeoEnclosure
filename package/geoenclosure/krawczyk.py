"""Sufficient tests for a root of a square system on an exact rational box."""

from dataclasses import dataclass
from enum import Enum

from ._core import normalize_fraction_fields, qtype, rational, require, sequence, typed, work
from .box import Box
from .enclose import Interval, from_box, point

Vector = tuple[Interval, ...]
Matrix = tuple[Vector, ...]


class KStatus(Enum):
    NO_ROOT = "NO_ROOT"
    UNIQUE_ROOT = "UNIQUE_ROOT"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class KResult:
    status: KStatus
    image: Vector | None
    q_upper: object

    def __post_init__(self):
        normalize_fraction_fields(self, "q_upper")

    def __setstate__(self, state):
        self.__init__(**state)


def _inverse(matrix, Q):
    """Gauss-Jordan on exact rationals, including the test for a zero pivot."""
    indices = range(len(matrix))
    rows = [list(row) + [Q(int(i == j)) for j in indices] for i, row in enumerate(matrix)]
    for i in indices:
        pivot = next((j for j in range(i, len(rows)) if rows[j][i] != 0), None)
        if pivot is None:
            return None
        rows[i], rows[pivot] = rows[pivot], rows[i]
        p = rows[i][i]
        rows[i] = [x / p for x in rows[i]]
        for j in indices:
            if i != j and rows[j][i] != 0:
                c = rows[j][i]
                rows[j] = [x - c*y for x, y in zip(rows[j], rows[i])]
    return tuple(tuple(row[len(rows):]) for row in rows)


def _dot(row, col):
    products = (x * y for x, y in zip(row, col))
    return sum(products, next(products))


def test(box, F, jacobian, *, center=None, C=None):
    typed(box, Box, "box")
    n, backend = box.dim, box.backend
    Q = qtype(backend)
    indices = range(n)

    def vector(items, name):
        row = sequence(items, name, n)
        for x in row:
            require(typed(x, Interval, name).backend == backend, "mixed backends")
        return row

    def qvector(items, name):
        return tuple(rational(x, backend) for x in sequence(items, name, n))

    z = box.midpoint() if center is None else qvector(center, "center")
    require(all(a < c < b for (a, b), c in zip(box.bounds, z)), "center must be interior")
    if C is not None:
        C = tuple(qvector(row, "C row") for row in sequence(C, "C", n))

    with work(backend):
        X, Z = from_box(box), tuple(map(point, z))
        f = vector(F(Z), "F")
        J = tuple(vector(row, "jacobian row") for row in sequence(jacobian(X), "jacobian", n))
        if C is None:
            mid = tuple(tuple(sum(x.bounds()) / 2 for x in row) for row in J)
            C = _inverse(mid, Q)
        elif _inverse(C, Q) is None:
            C = None
        if C is None:
            return KResult(KStatus.UNKNOWN, None, None)

        rows = tuple(tuple(map(point, row)) for row in C)
        columns = tuple(zip(*J))
        E = tuple(tuple(point(int(i == j)) - _dot(rows[i], columns[j])
                        for j in indices) for i in indices)
        delta = tuple(x - c for x, c in zip(X, Z))
        image = tuple(Z[i] - _dot(rows[i], f) + _dot(E[i], delta) for i in indices)
        q = max(sum(abs(t).bounds()[1] for t in row) for row in E)
        bounds = tuple(t.bounds() for t in image)
        if any(r < a or b < l for (l, r), (a, b) in zip(bounds, box.bounds)):
            status = KStatus.NO_ROOT
        elif q < 1 and all(a < l and r < b for (l, r), (a, b) in zip(bounds, box.bounds)):
            status = KStatus.UNIQUE_ROOT
        else:
            status = KStatus.UNKNOWN
        return KResult(status, image, q)
