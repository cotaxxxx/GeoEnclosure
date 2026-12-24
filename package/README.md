# GeoEnclosure 1.1.0

- All output is **DIAGNOSTIC_ONLY**. The package records what interval enclosures establish under the stated assumptions. Passing self-tests or verification does not constitute a mathematical proof.
- **No liability.** The package and documents come as is, without warranty. You are responsible for checking any output you use. See [Licenses](#licenses).
- The AI using the package chooses what to measure. The header requires `claim`, `excluded`, `conventions` and `limits`. When there are no exclusions or no inner limits, enter the literal string `"なし"` (“none”) in the respective field.
- **Always quote 主張 claimed, 除外 excluded and 未決 undecided together.** The denominator is the entire domain, including any prior exclusions. Report both leaf counts and volumes, and retain the reasons for undecided leaves.

## Warnings and cautions

### Warning

1. **Every result is `DIAGNOSTIC_ONLY`.** Passing self-tests or `check.verify` does not prove a mathematical claim.
2. **Justify the classifier's decisions, each exclusion and both directions of any reduction.** `check.verify` checks structure and accounting and, on request, replays selected observations.
3. **Report claimed, excluded and undecided together** by leaf count and volume, keeping exclusions in both denominators. An excluded band records a choice made in advance.
4. **Know what a rule shows.** A format 0.4 rule checks local facts of each window (end signs, a derivative sign, domain conditions); `unruled = 0` does not mean that the ledger shows a root count, because "no root outside the windows" is decided inside the classifier. To show a count from the ledger alone, declare a scan and record a cover (format 0.5, LEDGER_FORMAT.md §10). A rule that refers to no witness, such as `w + 1 > 0`, checks nothing found for the leaf; `check.verify` reports such leaves as `ruled_without_witness`.
5. **Leave inconclusive results open.** Neither `KStatus.UNKNOWN` nor any probe state (including `DIV_ZERO`, `EXP_RANGE` and `TRIG_RANGE`) establishes the absence of roots.
6. **Never [add root counts](#when-can-you-add-root-counts) across parameter cells.** For a cover of one position search space under the strict-interior rule, the sum of `roots=k` is the total if no leaf is excluded or undecided, and a lower bound otherwise.
7. **[Commit the header and classifier](#commit-the-header-before-calculation) before computing.** A ledger hash cannot establish when you made the declaration.
8. **Replay only under the recorded version rules, backend and precision**, matching both library versions for Arb. Identical endpoints from another backend do not qualify.
9. **Verify the ledger yourself** because anyone can produce one and nobody is authorized to issue a “GeoEnclosure-certified” result. A ledger, its hash and a passing check confer no certification, signature or endorsement. `INTERVAL_MATCH` checks observations only. Swapped decisions can survive full replay if the summary hash is updated. Compare the ledger with its independently published SHA-256 (for example on Zenodo).
10. **Read the header before the totals**, including the quantities, domain, exclusions, conventions and limits. A narrow domain or a broad exclusion can make a partial answer look complete.
11. **Inspect other people's classifiers and scripts first and run them only in isolation.** `check.verify` reads strict JSON Lines as data, never executes ledger contents and accepts no probes that name Python functions or modules.
12. **[Get releases](#obtaining-and-checking-a-copy) from the Zenodo record identified by its DOI or the GitHub repository linked there.** Compare the ZIP or wheel SHA-256 with the value in **the Zenodo record**, since a file and a nearby hash can be replaced together.
13. **The official `geoenclosure/` modules use only the standard library and optional `python-flint==0.9.0`.** They never open network connections, start other programs or evaluate strings as code, and write files only in the new `cover.run` output directory or the self-test's temporary directory.
14. **Cite and pin version `1.1.0` and its version-specific Zenodo DOI** when published. For a prerelease, retain the full Git commit and the archive's SHA-256.
15. **No liability.** **You are responsible for checking the output of this package, provided with its documents “as is” and without warranty under the [MIT License and CC BY 4.0](#licenses). To the extent permitted by law, the author and contributors accept no responsibility or liability for any use, result, ledger, claim, decision or damage, including use of modified or unofficial copies.**

### Caution

1. **[Singular roots and tangencies](#singular-roots-and-tangencies)** require separate reasoning. Leave the affected boxes undecided with a reason or use an exact reduction.
2. **A root on a shared face or vertex cannot count as strictly interior.** If you shift the grid to avoid a dyadic cut, preserve the original domain and account for any added region.
3. **[Available operations](API.md)** include `+ − × ÷`, `abs`, `sq`, `sqrtp`, `exp`, `logp`, `sin`, `cos` and `atan`, with no `tan`, general power or further special functions. Use radians for angles, inputs in [−1024, 1024] for `exp`, `sin` and `cos`, and strictly positive intervals for `logp`.
4. **On `stdlib`, a small [exponential](#exponential-and-natural-logarithm) can have lower bound zero.** Increase `precision_bits` if you need a positive lower bound.
5. **Cost can grow rapidly with dimension and depth.** Register and try a small pilot before choosing the full budget and depth limits.
6. **[Compare classifier calls](#interpreting-counts-and-volumes) only within the same problem definition.** Include the work done inside each call when interpreting the comparison.
7. **Choose what to measure.** The package records your observations, and your choices of coordinates, reductions, domain and exclusions largely determine what the search can resolve.

## Intended use and out-of-scope use

**Intended use.** Enclose quantities over cells or boxes with interval arithmetic, determine signs and record claimed, excluded and undecided regions. The resulting `DIAGNOSTIC_ONLY` ledger lets another person or AI check the accounting and replay observations.

**Out-of-scope use.** Do not present a ledger as proof or certification, use it to lend authority to an AI answer, or quote totals without the header. Never use it as the sole basis for decisions affecting safety, human life or finances.

## Start with a self-test

Python 3.10 or later. Arb uses the optional python-flint 0.9.0 dependency. Without it the package runs on the standard library alone. See [API.md](API.md) for interval semantics, outward rounding and assumptions, and [LEDGER_FORMAT.md](LEDGER_FORMAT.md) for the canonical record specification.

From `package/` or the extracted distribution directory, run

```sh
python -m geoenclosure.selftest
python -m geoenclosure.selftest --backend stdlib
```

Without a network connection or pip, place the ZIP itself on `PYTHONPATH` to run on `stdlib`. From the directory holding the ZIP, use `PYTHONPATH=geoenclosure-1.1.0.zip python -S -m geoenclosure.selftest --backend stdlib`. Alternatively, in Python use

```python
import sys
sys.path.insert(0, "geoenclosure-1.1.0.zip")
from geoenclosure import box, check, cover, enclose, krawczyk, ledger, read
```

**Isolated Python.** With `python -I`, Python ignores `PYTHONPATH`. In a POSIX shell, pass the path of the trusted ZIP explicitly. Use its actual filename if the attachment was renamed. This example also works with a path containing spaces.

```sh
python -I - "./geoenclosure-1.1.0.zip" <<'PY'
from pathlib import Path
import runpy
import sys

archive = Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0, str(archive))
sys.argv = ["geoenclosure.selftest", "--backend", "stdlib"]
runpy.run_module("geoenclosure.selftest", run_name="__main__")
PY
```

The 117 self-tests exercise the package using built-in examples and temporary directories. The pickle regression tests restore only trusted data created in memory by the tests. Use the JSON Lines ledger to exchange results across versions. Success requires a final `FAILURES 0` and exit status 0. Repeating the suite for another task runs the same checks. Test your own equations, reductions, boundary rules and classifier separately.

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

Then run `PYTHONPATH="$PWD/flintlib:$PWD/geoenclosure-1.1.0.zip" /path/to/target/python -S -m geoenclosure.selftest --backend arb`. Both approaches keep the installed files in the working directory. Replace `python_with_pip` and `/path/to/target/python` with the appropriate interpreter paths.

`python -m pip install .` has no external dependencies. `python -B build_backend.py` builds a ZIP and a wheel in `dist/` and prints their SHA-256 digests. The build uses only the standard library. It refuses symbolic links at the output directory or archive name, then resolves the output directory for both staging and replacement. It replaces an existing regular archive only after the new one is complete. The package has not been published to PyPI.

`backend="auto"` prefers Arb. A wrong pinned version or unreadable FLINT version stops the run before classification. `backend="stdlib"` never imports flint. Keep the backend fixed during computation. Parallel runs that change Arb settings are outside the contract.

The ledger always records `precision_bits`. On `stdlib`, changing it leaves exact rational calculations unchanged. It sets the grid spacing for irrational results of `sqrtp`, `exp`, `logp`, `sin`, `cos` and `atan`. On `arb` it sets the working precision, which can affect even the enclosure of a rational input.

## Exponential and natural logarithm

Both backends support `enclose.exp` on [−1024,1024] and `enclose.logp` on strictly positive intervals. The interval calls raise `ValueError` outside these domains. Here is a small example using the pure Python backend.

```python
from geoenclosure import enclose as en

with en.precision(4, backend="stdlib"):
    print(en.exp(en.interval(-1, 1)).bounds())       # [5/16, 11/4]
    print(en.logp(en.interval("1/2", 2)).bounds())   # [-3/4, 3/4]
```

The `stdlib` grid has fixed spacing 2^−p. A very small exponential may have lower bound zero. Increase p if you need a strictly positive bound for a subsequent logarithm. [API §2](API.md) explains how integer calculations certify the grid endpoints.

The probes `["exp",u]` and `["logp",u]` record out-of-domain inputs as `"EXP_RANGE"` and `"LOG_DOMAIN"`. Use `logp` as the operation name. There is no `log` alias.

## Angles in radians

How many solutions does sin(θ) = 1/2 have on [0,1]? Check the signs of the residual at the endpoints and the sign of its derivative, cos(θ), over the entire interval.

```python
from geoenclosure import enclose as en
from geoenclosure.read import Sign, sign

with en.precision(32, backend="stdlib"):
    half = en.point("1/2")
    left = sign(en.sin(en.point(0)) - half)
    right = sign(en.sin(en.point(1)) - half)
    slope = sign(en.cos(en.interval(0, 1)))
    if (left, right, slope) == (Sign.NEG, Sign.POS, Sign.POS):
        print("Exactly one solution in [0,1].")
```

Continuity gives existence and the positive derivative gives uniqueness. On a wider interval, `en.sin` and `en.cos` include interior extrema. For example, `en.sin(en.interval(1, 2))` has upper bound 1 because the interval contains π/2. Both calls require inputs in [−1024,1024] and raise `ValueError` outside it. `en.atan` accepts any finite interval and returns the principal arctangent in radians.

The writer emits `geoenclosure/0.3`. Use `["sin",u]`, `["cos",u]` and `["atan",u]` in the header for replay. Sine and cosine probes outside the allowed range yield `"TRIG_RANGE"`. A state supplies no evidence about solutions. The verifier reads 0.1 (including published Experiment 2-2 ledgers), 0.2 and 0.3 using their original rules. The angle operations and their state require 0.3. The exponential and logarithm operations and their states require at least 0.2.

## Commit the header before calculation

A ledger hash alone cannot show when the declaration was made. **Commit the classifier and one header line to Git for each problem, range and backend before computing, and retain the timestamp and digest**. The caller manages Git. The package runs offline and never changes the repository automatically.

**Choosing limits.** First register a small pilot range with its own provisional budget and depth limit. Include a difficult boundary if possible. Record the calls used, the depths reached and the reasons for undecided leaves. Use these measurements to choose the full run's `budget` and `limits`. Commit the full header before that run and keep the pilot output separate. If you change a limit, register a new header.

**Multiple tasks.** Give each problem its own header and output directory, for example `task1/header.jsonl` and `task1/result/`, then `task2/header.jsonl` and `task2/result/`. Use separate subdirectories for different ranges or backends. We recommend committing all planned headers together with the problem definitions and classifier code, including shared helpers. In the example below, use the corresponding Git path for each task, such as `ref + ":task1/header.jsonl"`.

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
- `check.verify("result")` checks structure and accounting using only the two files and rational arithmetic. This works even if Arb is absent. Structure-only verification returns rational quantities as Fraction values.
- `leaves=[...]` replays just the selected observations with the same backend, precision and, for Arb, both versions. It distinguishes `INTERVAL_MATCH` from `STATE_MATCH` and reports `NOT_EVALUATED` for unvisited leaves. Review the validity of the classification and the truth of exclusion conditions separately.

Report the fraction of the budget used as `summary.calls / summary.budget`. For example, 47 / 5,000 means 0.94% used and 99.06% unused.

## Singular roots and tangencies

Consider all real solutions of `F1 = x² + y² − 2 = 0` and `F2 = xy − 1 = 0` in [−2, 2]². The Jacobian determinant `2(x² − y²)` vanishes at the points of tangency. There are two ways to handle these roots.

**Keep unresolved leaves.** If the Krawczyk test is inconclusive, split further or leave the box undecided. Record the immediate reason for stopping. We recommend `cover.UNDECIDED("DEPTH")` if the depth cap prevents another split, even when Krawczyk also returned `UNKNOWN`. Use `cover.UNDECIDED("SINGULARITY")` if a singularity check stops the search earlier. An inconclusive Krawczyk test alone cannot establish singularity. If every other leaf is `NO_SOLUTION`, the claim is that there are no solutions outside the undecided leaves. The ledger gives no root count for those leaves.

**Watch the midpoints.** Bisecting [−2, 2] gives a cut at 0, then bisecting [0, 2] gives a cut at 1. Doing this on both axes puts (1, 1) at a vertex shared by four leaves. Further bisection cannot make it an interior point. You can shift the initial box if you still cover the original domain and account for any added region, or change what you measure as below. Moving the grid alone cannot cure a singular Jacobian.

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

### When can you add root counts?

| What the boxes partition | How to read `roots=k` |
|---|---|
| Position space for one fixed problem | Add the counts under the interior-root rule below. The sum is the total only when both excluded and undecided leaf counts are zero. Otherwise it is a lower bound from the counted leaves. |
| Parameter space for a family of problems | Never add counts across cells. Each k applies separately at every parameter in that cell, including shared faces. Two adjacent cells with `roots=2` still describe two roots per parameter. |

For position boxes, assign `roots=k` only after establishing that the closed leaf has exactly k roots and all are strictly inside it. For example, `KStatus.UNIQUE_ROOT` requires a strictly interior Krawczyk image and a contraction bound below 1. Use `NO_SOLUTION` only when the entire closed leaf is root-free. If a root may lie on a shared face, leave the affected leaves undecided until ownership is resolved.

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

## Registration and scope

**Offline use.** The ZIP includes this guide, `API.md`, `LEDGER_FORMAT.md` and the registered headers under `prereg/`. The GitHub links document the history. To check a run offline, keep its registered header and classifier, compare the planned header bytes, then use the ledger and summary together for verification. The example headers describe the package tests and acceptance runs. Create a fresh header for your own problem.

Package 1.1.0 adds no ledger format. It adds `enclose.decimal` and `decimals` (outward decimal strings), `enclose.significant` and `coarsen` (outward rounding to significant bits), the module `matrix` (a positive definiteness test for interval symmetric matrices), the module `expr` (probe expressions written with operators), `check.verify(out, leaves="all")` and the command `python -m geoenclosure.check OUT`, which checks every leaf and recomputes what was recorded for it (API.md §§2, 7, 10, 11; fix log 28, 30, 37, 39 and 40, experiments 6-6, 7-2 and 7-3). Ledgers are written as 0.6.0 wrote them apart from `package_version`. Its ten [self-test headers](prereg/v110_selftests.jsonl) are the 0.6.0 headers with only `package_version` changed. The 1.1.0 reader accepts everything the 0.6.0 reader accepted, and its own version in formats 0.3, 0.4 and 0.5.

Package 0.6.0 adds ledger format 0.5 (LEDGER_FORMAT.md §10): scans and covers, with which a ledger shows by itself that a counted range holds exactly n roots in its windows and none elsewhere; the probe operations `poly_mv`, `clip_ok` and `split`; `ANY` requirements and `counts` in rules; declared undecided codes `U_*`; and, in the package, `roots1d.to_cover`, `Roots1D.trail`, `ledger.scan_functions`, `poly.enclose_split`, `enclose.fraction` and `enclose.exact`, with the report fields `ruled_with_witness`, `ruled_without_witness` and `covered` (fix log 19–26, experiment 6-5). A header opts into format 0.5; formats 0.3 and 0.4 are written as 0.5.0 wrote them apart from `package_version`. Its ten [self-test headers](prereg/v060_selftests.jsonl) are the 0.5.0 headers with only `package_version` changed. The 0.6.0 reader accepts format 0.5 from 0.6.0, format 0.4 from 0.5.0 and 0.6.0, and format 0.3 from 0.3.0 to 0.6.0.

Package 0.5.0 adds `enclose.dyadic`, `roots1d.shrink`, `roots1d.clear_end`, `Roots1D.detail`, the module `poly` and ledger format 0.4 with witnesses, rules and leaf notes (API.md §§2, 5–9; LEDGER_FORMAT.md §9). A header opts into format 0.4; otherwise 0.5.0 writes format 0.3 as 0.4.0 did. Its ten [self-test headers](prereg/v050_selftests.jsonl) are the 0.4.0 headers with only `package_version` changed; the ledgers' SHA-256, and the `ledger_sha256` lines of their summaries, change with it. The 0.5.0 reader accepts format 0.4 from 0.5.0 and format 0.3 from 0.3.0, 0.3.1, 0.3.2, 0.4.0 and 0.5.0. Earlier readers reject ledgers written by 0.5.0. `cover.run` warns (`cover.LedgerWarning`) when a problem declares no rules, because such a ledger cannot confirm its decisions by itself.

Package 0.4.0 added `Interval.midpoint`, `enclose.powi`, `enclose.horner` and the module `roots1d` (API.md §2 and §8). Its ten [self-test headers](prereg/v040_selftests.jsonl) are the 0.3.2 headers with only `package_version` changed. The self-tests compare the 0.4.0 ledgers with the pinned 0.3.2 digests after mapping `package_version` back. The 0.4.0 reader accepts 0.3.0, 0.3.1, 0.3.2 and 0.4.0 under ledger format 0.3. The 0.3.2 reader rejects ledgers written by 0.4.0 because of their `package_version`, so verify them with 0.4.0 or later.

The [0.3.2 registration](https://github.com/cotaxxxx/GeoEnclosure/commit/82662399db44751945f63fd79cf53a26aace5752) fixes ten [self-test headers](prereg/v032_selftests.jsonl) before calculation. Only `package_version` changed from 0.3.1. The 0.3.2 reader accepts 0.3.0, 0.3.1 and 0.3.2 under ledger format 0.3.

The [0.3.1 registration](https://github.com/cotaxxxx/GeoEnclosure/commit/92eb8890554077c5c557ebeb178846b49e954ab1) fixes the ten [self-test headers](prereg/v031_selftests.jsonl) before calculation. Only `package_version` changed from 0.3.0. Ledger format 0.3 covers both packages.

The [0.3.0 registration](https://github.com/cotaxxxx/GeoEnclosure/commit/7b09283d598deba58091fe943005a8cd5ba7bcac) fixes five [self-test headers](prereg/v03_selftests.jsonl) per backend, covering the linear example, arithmetic, exp/logp and the angle probes at 4 and 32 bits. The three [Worked Example 1 headers](prereg/v03_lagrange.jsonl) per backend cover `full`, `small-mass` and `near-equal`. Both files put Arb first. Full runs require separate authorization on the research PC.

### Historical stage E

The [stage E registration](https://github.com/cotaxxxx/GeoEnclosure/commit/5398d953e03b2ce00398bef46d33e48497412928) fixes the 0.2 headers for [self-tests](prereg/v02_selftests.jsonl) and [Worked Example 1](prereg/v02_lagrange.jsonl). Each file contains three headers per backend, Arb first and stdlib second. The self-tests use the linear example, the original operations and the exponential/logarithm probes. The mass cases use `full`, `small-mass` and `near-equal` in that order. The full ranges are reserved for the research PC after authorization. Use the [0.2 snapshot](https://github.com/cotaxxxx/GeoEnclosure/tree/b5cd26f003ff464b86fa157fb08c15423c42ef6c/package) or the [0.1 snapshot](https://github.com/cotaxxxx/GeoEnclosure/tree/fc6d09435c97855c55b35a196f253d872b5e7d79/package) to reproduce the earlier registrations and builds.

### Historical stage 2

The [linear example](https://github.com/cotaxxxx/GeoEnclosure/commit/5acbd9a717698e8b54673fc27cdfecebb9f02eb2) uses `x − 3/8` on [0, 1] to exercise all three accounting categories. The [operation tests](https://github.com/cotaxxxx/GeoEnclosure/commit/9683c8285399b3e7e18df40fc55af920dc431d6d) check interval arithmetic, empty intersections and domain errors. Both sets of original 0.1 headers are included as `prereg/selftest_*.jsonl` and `prereg/probes_*.jsonl`. The self-tests do not run the full acceptance problems. The [initial estimate for 2-1](ESTIMATE_STAGE2.md) is subject to revision after small-scale measurements.

## Obtaining and checking a copy

The [GeoEnclosure research note](https://doi.org/10.5281/zenodo.24421364) identifies the project. Package 0.3.2 is published as GeoEnclosure software 1.0 in the GeoEnclosure 1.0 record ([doi:10.5281/zenodo.25378300](https://doi.org/10.5281/zenodo.25378300)). Package 1.1.0 is GeoEnclosure software 1.1: from this version both carry the same number. It follows 0.6.0 and carries the additions of 0.4.0, 0.5.0 and 0.6.0, which were never published on their own. Until it has a DOI, compare the full commit and the SHA-256 of the ZIP or wheel with the build report. Version `1.1.0` alone cannot distinguish builds.

For a published release, use the DOI of the specific version and keep a copy of the SHA-256 from its Zenodo record. [Zenodo permits limited corrections](https://help.zenodo.org/docs/deposit/manage-files/#modify-files-after-publication). If the digests differ, stop and check the source. A match indicates the same bytes as the reference file. It cannot establish authorship or correctness.

Prefer a verified ZIP or wheel because building from source runs `build_backend.py`. Treat a copy whose modules behave differently from warning 13 as unofficial. The optional Arb dependency and your own Python code run with your privileges. Python's `-I` option alone does not sandbox a script.

## Reporting problems

Report errors and security problems through [GitHub Issues](https://github.com/cotaxxxx/GeoEnclosure/issues). Describe the affected component and potential impact without posting exploit instructions. Reports are welcome, but the author has no obligation to respond or provide a fix.

## Licenses

The code is licensed under the [MIT License](https://github.com/cotaxxxx/GeoEnclosure/blob/8a27cbe3e90973eb0656c4352add47a89f36680b/LICENSE). The full text, including the “AS IS” warranty disclaimer and limitation of liability, is in `LICENSE` at the ZIP root and in `geoenclosure-1.1.0.dist-info/licenses/LICENSE` in the wheel. The documents under `package/` are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode.en#s5).

Modified versions are welcome. Please use a different name or version label, identify your changes and avoid presenting the output as coming from the official package. This naming request is voluntary.
