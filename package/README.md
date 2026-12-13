# GeoEnclosure 0.2.0

- All output is **DIAGNOSTIC_ONLY**. The package records what interval enclosures establish under the stated assumptions. Passing self-tests or verification does not constitute a mathematical proof.
- The AI using the package chooses what to measure. The header requires `claim`, `excluded`, `conventions` and `limits`. When there are no exclusions or no inner limits, enter the literal string `"なし"` (“none”) in the respective field.
- **Always quote 主張 claimed, 除外 excluded and 未決 undecided together.** The denominator is the entire domain, including any prior exclusions. Report both leaf counts and volumes, and retain the reasons for undecided leaves.

Python 3.10 or later. Arb uses the optional python-flint 0.9.0 dependency. Without it the package runs on the standard library alone. See [API.md](API.md) for interval semantics, outward rounding and assumptions, and [LEDGER_FORMAT.md](LEDGER_FORMAT.md) for the canonical record specification.

## Start with a self-test

From `package/` or the extracted distribution directory, run

```sh
python -m geoenclosure.selftest
python -m geoenclosure.selftest --backend stdlib
```

Without a network connection or pip, place the ZIP itself on `PYTHONPATH` to run on `stdlib`. From the directory holding the ZIP, use `PYTHONPATH=geoenclosure-0.2.0.zip python -S -m geoenclosure.selftest --backend stdlib`. Alternatively, in Python use

```python
import sys
sys.path.insert(0, "geoenclosure-0.2.0.zip")
from geoenclosure import box, check, cover, enclose, krawczyk, ledger, read
```

The tests use temporary directories. Success requires a final `FAILURES 0` and exit status 0.

For Arb, run these commands from the source root.

```sh
python -m pip install '.[arb]'
python -m geoenclosure.selftest --backend arb
```

If the target Python lacks pip or ensurepip, use a different compatible Python with pip, or use uv directly. Choose **one** of the following commands with a fresh local target directory. Use a wheel compatible with the target interpreter and platform.

```sh
python_with_pip -m pip install --target ./flintlib --only-binary=:all: --no-deps python-flint==0.9.0
uv pip install --python /path/to/target/python --target ./flintlib --only-binary :all: --no-deps python-flint==0.9.0
```

Then run `PYTHONPATH="$PWD/flintlib:$PWD/geoenclosure-0.2.0.zip" /path/to/target/python -S -m geoenclosure.selftest --backend arb`. Both approaches keep the installed files in the working directory. Replace `python_with_pip` and `/path/to/target/python` with the appropriate interpreter paths.

`python -m pip install .` has no external dependencies. `python -B build_backend.py` builds a ZIP and a wheel in `dist/` and prints their SHA-256 digests. The build uses only the standard library. The package has not been published to PyPI.

`backend="auto"` prefers Arb. A wrong pinned version or unreadable FLINT version stops the run before classification. `backend="stdlib"` never imports flint. Keep the backend fixed during computation. Parallel runs that change Arb settings are outside the contract.

## Exponential and natural logarithm

Both backends support `enclose.exp` on [−1024,1024] and `enclose.logp` on strictly positive intervals. The interval calls raise `ValueError` outside these domains. Here is a small example using the pure Python backend.

```python
from geoenclosure import enclose as en

with en.precision(4, backend="stdlib"):
    print(en.exp(en.interval(-1, 1)).bounds())       # [5/16, 11/4]
    print(en.logp(en.interval("1/2", 2)).bounds())   # [-3/4, 3/4]
```

The `stdlib` grid has fixed spacing 2^−p. A very small exponential may have lower bound zero. Increase p if you need a strictly positive bound for a subsequent logarithm. [API §2](API.md) explains how integer calculations certify the grid endpoints.

New ledgers use `geoenclosure/0.2`. The probes `["exp",u]` and `["logp",u]` record out-of-domain inputs as `"EXP_RANGE"` and `"LOG_DOMAIN"`. These states supply no evidence. The verifier still reads original `geoenclosure/0.1` records, including published Experiment 2-2 ledgers. It rejects both new operations and both new states in 0.1. Use `logp` as the operation name. There is no `log` alias.

## Commit the header before calculation

A ledger hash alone cannot show when the declaration was made. For the acceptance problems, **commit one header line to Git for each problem, range and backend before computing, and retain the timestamp and digest**. We recommend this procedure for other uses as well. The caller manages Git. The package runs offline and never changes the repository automatically.

For example, consider a scalar equation on a positive interval. Save the following as `problem.py`.

```python
from geoenclosure import box, cover, enclose as en, krawczyk as k, ledger

header = ledger.Header(
    problem=ledger.Problem("Positive roots", ["x"], "F(x) = x² - 2",
                           [["sub", ["sq", ["axis", 0]], ["q", "2"]]]),
    domain=box.Box([(1, 2)], backend="stdlib"),
    claim="Count the zeros of F in the interval.",
    excluded="なし",
    conventions=ledger.Conventions("Include both endpoints.", "なし"),
    budget=1,
    limits="なし",
)

def classify(tile):
    result = k.test(tile, lambda z: (en.sq(z[0]) - en.point(2),),
                    lambda z: ((en.point(2) * z[0],),))
    if result.status == k.KStatus.UNIQUE_ROOT:
        return cover.DECIDED("roots=1")
    if result.status == k.KStatus.NO_ROOT:
        return cover.NO_SOLUTION
    return cover.UNDECIDED("KRAWCZYK")
```

Register the header first. These commands assume new files in the root of your working repository. Make a new registration if the declaration changes.

```sh
python -c 'from problem import header, ledger; open("header.jsonl", "xb").write(ledger.header_bytes(header))'
git add -- header.jsonl problem.py
git commit -m "Register the problem and header before calculation" -- header.jsonl problem.py
git log -1 --format='%H %cI' -- header.jsonl
git show HEAD:header.jsonl | python -c 'import sys, hashlib; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())'
```

Set `GE_REGISTRATION` to the 40-digit commit ID recorded above. Compare the Git blob with the planned header including the terminal LF. If running on a different machine, transfer the exact registered line with the code and perform the same comparison first.

```python
import os
import subprocess
from problem import header, classify, ledger, cover
from geoenclosure import check

ref = os.environ["GE_REGISTRATION"]
registered = subprocess.check_output(["git", "show", ref + ":header.jsonl"])
if registered != ledger.header_bytes(header):
    raise ValueError("The registered header differs from the planned run")
summary = cover.run(header, classify, out="result")
report = check.verify("result", leaves=[0], backend=header.backend)
print(summary.claimed, summary.excluded, summary.undecided)
print(report.replay)
```

`run` validates all required fields and writes the header before the first classifier call. It requires a new output directory. An exception leaves partial files. On success, it rereads the records, checks the tiling and summary, and completes `ledger.jsonl` and `CLAIMS.md`.

## Interpreting counts and volumes

**Outer classification counts are comparable only within the same problem definition.** Moving a position search or other work inside one `classify` call can make the outer count look smaller. Specify inner call and depth limits and the unit they apply to in `limits`. Enforce them in the problem code. The outer `budget` also charges one call for a split at an internal node. On exhaustion, every unvisited box remains undecided with reason `BUDGET`.

- `NO_SOLUTION` is a claimed answer. Use `EXCLUDED` only if the entire box falls within a predeclared exclusion.
- Both adjacent boxes enclose their shared face. Manage root ownership in the problem conventions and classifier. Never add counts obtained for separate parameter ranges.
- `check.verify("result")` checks structure and accounting using only the two files and rational arithmetic. This works even if Arb is absent. Structure-only verification returns rational quantities as Fraction values.
- `leaves=[...]` replays just the selected observations with the same backend, precision and, for Arb, both versions. It distinguishes `INTERVAL_MATCH` from `STATE_MATCH` and reports `NOT_EVALUATED` for unvisited leaves. Review the validity of the classification and the truth of exclusion conditions separately.

Report the fraction of the budget used as `summary.calls / summary.budget`. For example, 47 / 5,000 means 0.94% used and 99.06% unused.

## Singular roots and tangencies

Consider all real solutions of `F1 = x² + y² − 2 = 0` and `F2 = xy − 1 = 0` in [−2, 2]². The Jacobian determinant `2(x² − y²)` vanishes at the points of tangency. There are two ways to handle these roots.

**Keep unresolved leaves.** If the Krawczyk test is inconclusive, split further or leave the box undecided. Use `cover.UNDECIDED("SINGULARITY")` when a possible singularity prevents a decision, or `cover.UNDECIDED("DEPTH")` when the declared depth limit stops the search. If every other leaf is `NO_SOLUTION`, the claim is that there are no solutions outside the undecided leaves. The ledger gives no root count for those leaves.

**Change what you measure by an exact reduction.** Since `F1 − 2F2 = (x − y)²`, every real solution has `x = y = t` and `t² = 1`. Conversely, either value `t = ±1` gives a solution `(t,t)` of both equations. On a box X × Y, the possible t values lie in the intersection I of X and Y. Split at x = 0. The two intersections are [−2, 0] and [0, 2]. On each, `t² − 1` is strictly monotone with opposite signs at the endpoints. Each box therefore has one interior root, for a total of two.

When constructing the header, put the identity and reduced equation in `problem.formula`. State in `conventions` that each diagonal root maps to one solution, both halves include x = 0 and neither root lies on that face. Include the reduced quantities in `problem.probes` for replay.

```python
x, y = ["axis", 0], ["axis", 1]
diagonal = ["clip", x, y]
probes = [["sub", x, y], diagonal, ["sub", ["sq", diagonal], ["q", "1"]]]
```

**The caller must justify the reduction in both directions.** Numerical replay by `check.verify` reproduces the recorded observations. It cannot establish the equivalence of the equations or the classifier's reasoning.

## Common patterns

### Recover the bisection depth

`classify(tile)` receives only a `Box`. Each split halves one side, so the ratio of the original width to the current width on each axis is an exact power of two. Sum the exponents to get the depth, starting at zero. Use `depth(header.domain, tile)` inside the classifier.

```python
def depth(domain, tile):
    level = 0
    for (a, b), (lo, hi) in zip(domain.bounds, tile.bounds, strict=True):
        ratio = (b - a) / (hi - lo)
        n = int(ratio)
        if n < 1 or ratio != n or n & (n - 1):
            raise ValueError("Expected a power-of-two width ratio")
        level += n.bit_length() - 1
    return level
```

### Count distinct roots across leaves

For a partition of the **root search space**, use this conservative rule for shared faces. Assign `roots=k` only after establishing that the closed leaf has exactly k roots and all are strictly inside it. For example, `KStatus.UNIQUE_ROOT` requires a strictly interior Krawczyk image and a contraction bound below 1. Use `NO_SOLUTION` only when the entire closed leaf is root-free. If a root may lie on a shared face, leave the affected leaves undecided until ownership is resolved. Never sum root counts across parameter cells.

`CLAIMS.md` summarizes leaves and volumes. To count roots, use `summary` from `cover.run` or `check.verify("result").summary`. Each group in `summary.breakdown` can represent several leaves. Multiply its `roots=k` value by the number of leaves in that group. `NO_SOLUTION` contributes zero.

```python
import re

roots = 0
for (decision, reason, label), group in summary.breakdown.items():
    if decision == "DECIDED":
        match = re.fullmatch(r"roots=([1-9][0-9]*)", label)
        if match is None:
            raise ValueError("Expected a positive root count")
        roots += int(match[1]) * group.leaves
complete = summary.excluded.leaves == 0 and summary.undecided.leaves == 0
print("Total roots" if complete else "Lower bound from counted leaves", roots)
```

Under the shared-face rule above, the sum is the total only if both excluded and undecided leaf counts are zero. Otherwise it gives a lower bound from the counted leaves alone.

## Registration and scope

The [stage E registration](https://github.com/cotaxxxx/GeoEnclosure/commit/5398d953e03b2ce00398bef46d33e48497412928) fixes the 0.2 headers for [self-tests](prereg/v02_selftests.jsonl) and [Worked Example 1](prereg/v02_lagrange.jsonl). Each file contains three headers per backend, Arb first and stdlib second. The self-tests use the linear example, the original operations and the exponential/logarithm probes. The mass cases use `full`, `small-mass` and `near-equal` in that order. The full ranges are reserved for the research PC after authorization. Use the [0.1 snapshot](https://github.com/cotaxxxx/GeoEnclosure/tree/fc6d09435c97855c55b35a196f253d872b5e7d79/package) to reproduce the earlier registrations and builds.

### Historical stage 2

The [linear example](https://github.com/cotaxxxx/GeoEnclosure/commit/5acbd9a717698e8b54673fc27cdfecebb9f02eb2) and [operation tests](https://github.com/cotaxxxx/GeoEnclosure/commit/9683c8285399b3e7e18df40fc55af920dc431d6d) were preregistered for both backends. Self-tests use these small examples and synthetic failure cases. They do not run the full acceptance problems. The [initial estimate for 2-1](ESTIMATE_STAGE2.md) is subject to revision after small-scale measurements.
