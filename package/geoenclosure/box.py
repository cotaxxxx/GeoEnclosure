"""Exact rational boxes and a streaming check of a lower-child-first partition."""

from dataclasses import dataclass
from math import prod

from ._core import (integer, normalize_fraction_fields, qtype, rational, require,
                    select, sequence, typed)


@dataclass(frozen=True, init=False)
class Box:
    bounds: tuple
    backend: str

    def __init__(self, bounds, *, backend="auto"):
        backend = select(backend)
        pairs = []
        for pair in sequence(bounds, "bounds"):
            a, b = sequence(pair, "bounds pair", 2)
            lo, hi = rational(a, backend), rational(b, backend)
            require(lo < hi, "box must have positive widths")
            pairs.append((lo, hi))
        require(pairs, "empty box")
        object.__setattr__(self, "bounds", tuple(pairs))
        object.__setattr__(self, "backend", backend)

    def __setstate__(self, state):
        # Older pickles contain the instance dictionary, including raw bounds.
        self.__init__(**state)

    @property
    def dim(self):
        return len(self.bounds)

    def volume(self):
        return prod(b - a for a, b in self.bounds)

    def midpoint(self):
        return tuple((a + b) / 2 for a, b in self.bounds)

    def split(self, axis):
        require(integer(axis, "axis") < self.dim, "axis outside box")
        a, b = self.bounds[axis]
        m = (a + b) / 2
        before, after = self.bounds[:axis], self.bounds[axis + 1:]
        return (Box(before + ((a, m),) + after, backend=self.backend),
                Box(before + ((m, b),) + after, backend=self.backend))


@dataclass(frozen=True)
class Tile:
    path: tuple
    box: Box

    def __post_init__(self):
        typed(self.box, Box, "box")
        path = []
        for step in sequence(self.path, "path"):
            axis, side = sequence(step, "path step", 2)
            require(integer(axis, "axis") < self.box.dim, "invalid path axis")
            require(integer(side, "side") <= 1, "invalid path side")
            path.append((axis, side))
        object.__setattr__(self, "path", tuple(path))


@dataclass(frozen=True)
class Tiling:
    leaves: int
    splits: int
    volume: object

    def __post_init__(self):
        normalize_fraction_fields(self, "volume")

    def __setstate__(self, state):
        self.__init__(**state)


class _Partition:
    """The stack holds exactly the maximal subtrees still due in DFS order."""

    def __init__(self, domain):
        self.domain = typed(domain, Box, "domain")
        self.stack = [((), domain)]
        self.leaves = self.splits = 0
        self.volume = qtype(domain.backend)(0)

    def add(self, tile):
        typed(tile, Tile, "tile")
        require(self.stack, "extra tile")
        prefix, box = self.stack.pop()
        path = tile.path
        require(path[:len(prefix)] == prefix, "missing, duplicated or reordered tile")
        old_splits = self.splits
        for axis, side in path[len(prefix):]:
            require(side == 0, "missing lower child")
            low, high = box.split(axis)
            self.stack.append((prefix + ((axis, 1),), high))
            prefix, box = prefix + ((axis, 0),), low
            self.splits += 1
        require(tile.box == box, "path and box disagree")
        self.volume += box.volume()
        self.leaves += 1
        return self.splits - old_splits

    def finish(self):
        require(not self.stack and self.splits == self.leaves - 1, "incomplete tiling")
        require(self.volume == self.domain.volume(), "incorrect volume")
        return Tiling(self.leaves, self.splits, self.volume)


def check_tiling(domain, tiles):
    partition = _Partition(domain)
    for tile in tiles:
        partition.add(tile)
    return partition.finish()
