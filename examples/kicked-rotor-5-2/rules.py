"""Integer sign decisions and topology of the registered circular cover."""
from declarations import GRID


class InvariantError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise InvariantError(message)


def sign(pair, level=0):
    lo, hi = pair
    require(type(lo) is int and type(hi) is int and lo <= hi, "bad outward pair")
    return 1 if lo > level*GRID else (-1 if hi < level*GRID else 0)


def classify_band(branch, values):
    """A signed exclusion (int), (orientation, type index) or None."""
    side = sign(values[:2])
    if side:
        return side
    witness = values[2:4]
    if branch == "f":
        s, t = sign(witness), sign(witness, -4)
        if s and t:
            return s, (1 if s > 0 else 2 if t < 0 else 0)
        return None
    s, t = sign(witness, 4), sign(witness)
    if branch == "B":
        s *= sign(values[4:6])
    if not s or not t:
        return None
    return s, (1 if sign(witness, 4) > 0 else 2 if t < 0 else 0)


def crossings(tags):
    """Count across maximal cyclic groups. No count on incompatible labels."""
    counts = [0, 0, 0]
    require(tags and None not in tags, "incomplete circle")
    anchor = next((i for i, t in enumerate(tags) if type(t) is int), None)
    if anchor is None:
        # All possible zeros have one orientation on the entire circle.
        return counts if len(set(tags)) == 1 else None
    left, candidate = tags[anchor], None
    for offset in range(1, len(tags)+1):
        current = tags[(anchor+offset) % len(tags)]
        if type(current) is not int:
            if candidate is not None and current != candidate:
                return None
            candidate = current
        else:
            if left != current:
                require(candidate is not None and candidate[0] == current,
                        "inconsistent sign change across closed bands")
                counts[candidate[1]] += 1
            left, candidate = current, None
    return counts


def branches(omit_winding):
    return ["f", "B", "1:0"] + ([] if omit_winding else
                                  ["0:-1", "1:-1", "0:1", "1:1"])


def fixed_check(f):
    require(f[1] == f[0]+f[2], "f_h != f_e + f_i")


def invariant(counts):
    require(len(counts) == 6 and all(type(t) is int and t >= 0 for t in counts),
            "invalid six-tuple")
    fe, fh, fi, ne, nh, ni = counts
    fixed_check((fe, fh, fi))
    require(nh == ne+ni-fi, "n_h != n_e + n_i - f_i")
    require(sum(counts) > 0, "zero fixed points for a continuous zero-mean kick")


def pair(oriented):
    fixed_check(oriented["f"])
    for name in ("B", "1:0"):
        require(all(v % 2 == 0 for v in oriented[name]), "odd m=0 count")
    for m in (-1, 1):
        require(oriented.get(f"0:{m}") == oriented.get(f"1:{m}"),
                "unmatched reverse lift")
    points = [v for k, v in oriented.items() if k != "f"]
    result = oriented["f"] + [sum(col)//2 for col in zip(*points)]
    invariant(result)
    return result
