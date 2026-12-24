# GeoEnclosure v1.1 public API

2026-12-24 · Astra (through 0.3.2), Claude (additions from 0.4.0 to 1.1.0) · [Angle design addendum](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/ea8217dc8554f6f4a4e2da1ac869b27cbf14ab75/docs/ge_tool_20261213/DESIGN_GE_TOOL_ADDENDUM_TRIG_20261213.md) · [Exponential and logarithm design addendum](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/af81e18ae1bfbd555ccd5fe82140c812dd443e69/docs/ge_tool_20261213/DESIGN_GE_TOOL_ADDENDUM_EXP_LOG_20261213.md)

**Python 3.10 or later. No mandatory external dependencies.** The distribution and import names are both `geoenclosure`. The package version is `1.1.0`. Version 1.1.0 adds `decimal`, `decimals`, `significant` and `coarsen` (§2), `leaves="all"` and the command `python -m geoenclosure.check` (§7), and the modules `matrix` (§10) and `expr` (§11); the ledger formats are unchanged. Version 0.6.0 added ledger format 0.5 with scans and covers that let a ledger show a root count by itself, the probe operations `poly_mv`, `clip_ok` and `split`, `ANY` requirements and `counts` in rules, declared undecided codes `U_*` (§§5–7), `roots1d.to_cover` and `Roots1D.trail` (§8), `poly.enclose_split` (§9) and `enclose.fraction` and `enclose.exact` (§2); `CheckReport` separates rules that refer to a witness from those that do not (§7). Version 0.4.0 added `Interval.midpoint`, `powi`, `horner` (§2) and the module `roots1d` (§8). Version 0.5.0 adds `dyadic` (§2), `roots1d.shrink`, `roots1d.clear_end` and `Roots1D.detail` (§8), the module `poly` (§9), and ledger format 0.4 with witnesses, rules and leaf notes (§§5–7). Without witnesses or rules the writer still emits format 0.3: each line of `ledger.jsonl` is byte for byte as 0.4.0 wrote it apart from `package_version` in the header, so the ledger's SHA-256, and the `ledger_sha256` line of `CLAIMS.md`, change with the version. The [additional ruling b294a92](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/b294a92eb9bcaebbdb29dc30c475b6029c82adef/docs/ge_tool_20261213/JUDGE_RULING_GE_TOOL_FORM_SCOPE_20261213.md) permits two backends.

- The primary backend `arb` uses the optional extra `geoenclosure[arb]`. Only this extra in `pyproject.toml` specifies `python-flint==0.9.0`. See [distribution information](https://pypi.org/project/python-flint/0.9.0/).
- The fallback `stdlib` is pure Python using only the standard library. The ZIP contains `geoenclosure/` at its root. Add the ZIP or its extracted directory to the Python search path to use it without a network connection, pip or additional C extensions. Importing the package never requires `flint`. Explicit `stdlib` selection does not import `flint`.
- All output carries evidence grade `DIAGNOSTIC_ONLY`. Passing self-tests or ledger verification does not establish a mathematical proof.
- The caller writes the problem definition and `classify(box)` and chooses what to measure, the coordinates and transformations, the scope of the claim, exclusions and boundary conventions.
- If any of `claim`, `excluded`, `conventions` or `limits` is missing, the classifier is never called. Always quote claimed, excluded and undecided together.

This contract follows the [approved design](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/448d435b3ba34dfba82f3b0ffcbe29a75abd1dd3/docs/ge_tool_20261213/DESIGN_GE_TOOL_v0_1_20261213.md) (SHA-256 `dadebcc0c8f55cc2d1fcd85ae16aeb812a8d0870d4a0096f670148a347cd2caa`) with the additional ruling above for dependencies and backends. [LEDGER_FORMAT.md](LEDGER_FORMAT.md) governs file interpretation and verification. This specification gives types and call contracts. Implementation and test records are separate.

**Offline guide to the design decisions.** The ZIP contains the full call contracts here and the record rules in `LEDGER_FORMAT.md`. The external links give their provenance. The original design separates the caller's classification from bisection, accounting and replay. It keeps excluded and undecided boxes in the denominator. The backend ruling permits an offline standard-library run and requires replay on the recorded backend. The stage E addendum adds `exp` and `logp` on both backends (§2) and their probes in format 0.2 (§6). Format 0.3 adds `sin`, `cos` and `atan` in radians, with one range state. The verifier reads all three formats (§7).

## Common mistakes

| Written | Instead |
|---|---|
| `en.roots(...)`, `en.axis`, `en.div` | These do not exist. Roots of one variable: `roots1d.isolate` (§8). Axes: `enclose.from_box(box)`. Division: the `/` operator on intervals |
| `point(0.25)`, `Box([(0, 0.5)])` | A float is rejected. Write `Fraction("1/4")` or `"1/4"` |
| `x.midpoint()` on a tuple of bounds | `Interval.midpoint()` and `Box.midpoint()` exist; a tuple from `bounds()` has none |
| An `isolate` end where a moving root may sit | The whole call returns `SIGN`, and splitting the cell does not help (§8). Use `roots1d.clear_end` |
| An end from `sqrtp` passed straight to `isolate` on `stdlib` | Denominators grow and evaluation slows sharply. Round with `dyadic(q, bits, "down")` or `"up"` (§2) |
| Deciding from a tighter enclosure than the ledger records | With rules (§6), the recorded signs must show the decision. Decide from `ledger.evaluate` |
| Reading `unruled = 0` as "the counts are proved" | Format 0.4 rules check local facts of each window only. To show from the ledger that no root lies outside the windows, use a cover (format 0.5, §6) |
| A rule such as `w + 1 > 0` for a label | It checks nothing found for the leaf. `check.verify` counts such leaves as `ruled_without_witness`; `cover.run` warns (0.6.0) |
| `clip` of a direct and a rationalized form where one side can be undefined | A state on either side is the result. Use `clip_ok` (format 0.5), which keeps the side that is defined |
| `float(x.lo)` or `f"{…:.6f}"` for a printed bound | Rounds to nearest, so the printed interval can miss the value. Use `enclose.decimals(x, places)` (1.1.0) |
| `dyadic` for numbers of very different sizes | Its grid is absolute: near 10⁻⁴⁰ it gives 0 or a huge relative error. Use `enclose.significant` or `coarsen` (1.1.0) |
| Reading a false `matrix.definite` as "not positive definite" | It means that this S did not show it. Try `matrix.suggest`, or a smaller box (§10) |
| Assuming that `cover.run` or a plain `check.verify(out)` replayed the leaves | Both check structure and accounting only. Run `python -m geoenclosure.check OUT` or `check.verify(out, leaves="all")` (1.1.0) |
| Passing a `Fraction` on `arb`, or an `fmpq` between processes | Convert with `enclose.fraction(q)` to a `Fraction` and back with `enclose.exact(q)` (0.6.0) |

## Backend selection

Before computation, `backend="auto"` prefers `arb` if available and selects `stdlib` if python-flint is absent. The caller can explicitly request `"arb"` or `"stdlib"`. Stop before classification with a reason if the selected Arb installation differs from the pinned version, version information is unavailable or an explicitly requested backend is unavailable. Explicit `stdlib` works independently of any Arb installation. Never switch backends during a search or replay. Record the actual backend in the ledger. Never record `"auto"`. New boxes created with `"auto"` during a computation inherit its selected backend.

## Call sequence

1. Set the entire domain with `box.Box`. Register axes, formula and quantities for replay in `ledger.Problem`. Pass the claim, prior exclusions, boundary conventions, outer budget and inner limits to `ledger.Header`.
2. `cover.run(header, classify, out=...)` writes the validated header and passes each box to `classify`. The caller uses `enclose`, `read` and `krawczyk` as needed and returns one decision. The package handles bisection, the budget, leaf records and totals.
3. Check the completed ledger with `check.verify(out, leaves=...)`. No reload of the problem module or `classify` is required.

Here Q means `flint.fmpq` for `arb` and `fractions.Fraction` for `stdlib`. A `QInput` is a Q, a Python integer or a rational string under ledger §2. Reject `bool`, `float`, decimal strings and exponent notation. `PathLike` means a string or `os.PathLike[str]`. Axes and leaves are zero-based. Result attributes are read-only. Input sequences are frozen on ingestion. Use `TypeError` for wrong types, `ValueError` for invalid values, shapes or undeclared reasons, and `OSError` or a subclass for I/O failures. Never silently convert errors to excluded or undecided.

**Exact integer components on `stdlib`.** A `Fraction` can retain a fixed-width numerator or denominator. Before comparison or arithmetic, the package converts such components to built-in `int` with `operator.index` and rebuilds a plain `Fraction`. Components must be instances of `numbers.Integral` that support exact indexing. Otherwise the call raises `TypeError`. This applies to `Box`, `interval`, `point`, direct `Interval` endpoints, Krawczyk `center` and `C`, and the intervals returned by `F` and `jacobian`. Directly constructed `Tiling`, `KResult` and `Totals` also normalize their rational fields. Bare integer inputs still require a built-in `int`. The Arb backend continues to use `flint.fmpq`.

**Restoring objects.** Use the JSON Lines ledger for interchange across versions. Pickle has no cross-version compatibility guarantee. When restoring an `Interval`, `Box`, `KResult`, `Tiling` or `Totals`, the reader runs the same checks and rational normalization as at construction. Only unpickle trusted data.

## 1. `geoenclosure.box` — rational boxes

| Public type or function | Contract |
|---|---|
| `Box(bounds: Sequence[tuple[QInput, QInput]], *, backend="auto")` | Cartesian product of at least one axis, each with lower endpoint strictly below upper. The `backend` attribute names the resolved backend inherited by children. `bounds` is a tuple of pairs of Q values. `dim` is the number of axes. |
| `Box.volume() -> Q` | Exact product of side lengths |
| `Box.midpoint() -> tuple[Q, ...]` | Exact midpoint on each axis |
| `Box.split(axis: int) -> tuple[Box, Box]` | Bisect at the rational midpoint of the given axis. Return lower then upper child, enclosing the shared face in both. |
| `Tile(path, box: Box)` | A leaf for verification. `path` is a sequence of `(axis, side)` pairs from the root. |
| `check_tiling(domain: Box, tiles: Iterable[Tile]) -> Tiling` | Reconstruct boxes from paths. Check a full binary tree, lower-first row order, all endpoints and total volume. Raise `ValueError` on mismatch. |
| `Tiling` | `leaves: int`, `splits: int`, `volume: Q`. Returned only on success. |

Reject duplication or omission even when volume agrees. The problem's boundary conventions and classifier must prevent double counting of roots on shared faces. Treat fixed parameters as problem constants. Do not add zero-volume axes.

## 2. `geoenclosure.enclose` — endpoint enclosures

An `Interval` is a finite closed interval, possibly a point. Its `lo` and `hi` are outward-rounded radius-zero `flint.arb` values on `arb` and `Fraction` values on `stdlib`. Never mix intervals from different backends. For either backend, `precision_bits` is an integer p ≥ 2 with default 128. It means Arb working precision on `arb` and the number of fractional binary grid bits for irrational results of `sqrtp`, `exp`, `logp`, `sin`, `cos` and `atan` on `stdlib`.

The header records p even when every operation on `stdlib` is exact over the rationals. In this case changing p changes the header bytes and ledger digest but leaves the arithmetic results unchanged. On `arb`, even the conversion of a rational such as 1/3 can depend on p.

| Public type or function | Contract |
|---|---|
| `precision(bits: int = 128, *, backend="auto")` | Context manager setting backend and precision. Restore both previous settings on normal exit or exception. |
| `interval(lo: QInput, hi: QInput) -> Interval` | Check rational endpoint order. Convert outwards on `arb` and preserve exact endpoints on `stdlib`. |
| `point(q: QInput) -> Interval` | Enclose a rational point. The Arb enclosure may have width if the input cannot be represented exactly in binary. |
| `from_arb(value: arb) -> Interval` | Arb only. Take the outer endpoints of a finite ball. Calling on `stdlib` is an error. |
| `from_box(box: Box) -> tuple[Interval, ...]` | Convert in header axis order. |
| `Interval.bounds() -> tuple[Q, Q]` | Return the stored lower and upper endpoints as exact rationals in that order. Each is a `flint.fmpq` on `arb` or a `fractions.Fraction` on `stdlib`. Any outward rounding already present in the interval is preserved. |
| `Interval` operations `+`, `-`, `*`, `/`, unary `-`, `abs` | Use intervals for operands. Pass constants via `point`. Raise `ZeroDivisionError` if the divisor contains zero. |
| `Interval.midpoint() -> Q` | Exact rational midpoint `(lo + hi) / 2` of the stored endpoints, as returned by `bounds()` (0.4.0). For Arb any outward rounding of the endpoints is included. `Box.midpoint()` returns one such value per axis. |
| `sq(x: Interval) -> Interval` | Square using both endpoints and zero. For example, [−2,3] gives [0,9]. |
| `powi(x: Interval, n: int) -> Interval` | Enclose xⁿ for a built-in integer 0 ≤ n ≤ 1024 (`POWI_MAX`) from the endpoints (0.4.0). Odd n is monotone. Even n uses \|x\|, so [−2,3] gives [0,9] for n = 2. n = 0 gives [1,1]. Raise `TypeError` for a non-integer n (including `bool`) and `ValueError` for n < 0 or n > 1024. |
| `horner(coefficients: Sequence[Interval or QInput], x: Interval) -> Interval` | Enclose c₀ + c₁x + … + cₙxⁿ by Horner's rule, lowest degree first (0.4.0). A coefficient may be an `Interval`, for example one that depends on parameter intervals, or a QInput converted with `point`. The result encloses the polynomial for every x in the interval and every coefficient value, usually with some overestimation. Raise `ValueError` for no coefficients or for coefficients from another backend. |
| `sqrtp(x: Interval) -> Interval` | Enclose the square root by monotonicity for nonnegative lower bounds. Raise `ValueError` on any negative portion. Callers may explicitly clip first only when nonnegativity is independently established. |
| `exp(x: Interval) -> Interval` | Enclose the exponential on [−1024,1024]. Raise `ValueError` if either endpoint is outside this closed range. |
| `logp(x: Interval) -> Interval` | Enclose the natural logarithm. Raise `ValueError` if the lower endpoint is zero or negative. |
| `sin(x: Interval) -> Interval` | Enclose sine in radians including all extrema. Raise `ValueError` outside [−1024,1024]. |
| `cos(x: Interval) -> Interval` | Enclose cosine in radians including all extrema. Raise `ValueError` outside [−1024,1024]. |
| `atan(x: Interval) -> Interval` | Enclose the principal arctangent in radians. Accept all finite intervals. |
| `clip(x: Interval, y: Interval) -> Interval or None` | Intersection. Return `None` only for an empty intersection. Preserve point contact. |
| `hull(x: Interval, y: Interval) -> Interval` | Smallest closed interval containing both |
| `dyadic(q: QInput, bits: int, direction: str) -> Q` | Round q to the grid 2^−bits, `"down"` or `"up"` (0.5.0). Exact, with equality only for q already on the grid. Use it to keep denominators short, for example for an end from `sqrtp` before `roots1d.isolate` on `stdlib` |
| `fraction(q) -> fractions.Fraction` | The exact value of a `Fraction`, `flint.fmpq`, built-in int or rational string as a `Fraction` (0.6.0). Use it to pass values between processes or backends. Raise `TypeError` for anything else, such as a float |
| `exact(q) -> Q` | A `Fraction`, `flint.fmpq`, int or rational string as an exact rational of the active backend (0.6.0); the inverse of `fraction`. Unlike `point` and `interval`, it accepts a `Fraction` on `arb` |
| `decimal(q, places: int, direction: str) -> str` | q rounded outward to a decimal string with exactly `places` digits after the point, 0 ≤ places ≤ 4096 (1.1.0, fix log 37). `"down"` rounds towards −∞ and `"up"` towards +∞, not towards or away from zero. No exponent, no decimal point when `places` is 0, no sign on zero. Takes what `fraction` takes. `decimal("-1/3", 2, "down")` is `"-0.34"` |
| `decimals(x: Interval, places: int) -> tuple[str, str]` | The endpoints of x, lower rounded down and upper rounded up (1.1.0). The printed interval contains x |
| `significant(q, bits: int, direction: str) -> Q` | Round q to `bits` ≥ 1 significant binary digits, `"down"` or `"up"` (towards −∞ or +∞) (1.1.0, fix log 39). With 2^e ≤ \|q\| < 2^(e+1) the grid is 2^(e+1−bits), so the error is at most \|q\|·2^(1−bits) at any size. Exact, with equality only for q on the grid. The sign is kept, and a nonzero q never becomes 0. Takes what `fraction` takes |
| `coarsen(x: Interval, bits: int) -> Interval` | An interval containing x with endpoints rounded outward to `bits` significant digits (1.1.0). Use it to keep exact endpoints short on `stdlib` in long calculations. On `arb`, an endpoint with more digits than the working precision is rounded outward once more |

### Outward rounding

Both backends follow the order in ledger §7. On `arb`, convert Q by `arb(fmpq)` and take `lower()` on the left and `upper()` on the right. For arithmetic on individual endpoints, use `lower()` once for down and `upper()` once for up. For `exp` and `logp`, evaluate `v.exp()` and `v.log()`, respectively, on each radius-zero Arb endpoint v at p bits. Take the lower bound of the left result and the upper bound of the right result exactly once, without clamping. Comparisons, sign reversal and endpoint selection add no rounding. Nonfinite results raise `ArithmeticError`.

On `stdlib`, input, bisection, volume, comparisons and the four arithmetic operations use exact rationals. Never pass through floating point, approximate denominators or truncate digits. For X = [a,b] and Y = [c,d], use these endpoints.

| Operation | Endpoints and rounding on `stdlib` |
|---|---|
| Addition, subtraction and negation | [a+c,b+d], [a−d,b−c] and [−b,−a] respectively, all exact |
| Product and quotient | Take the minimum and maximum of the four exact endpoint combinations. For division first require 0 ∉ Y. |
| Absolute value and square | Use the minimum and maximum of the endpoint magnitudes. If 0 ∈ X set the lower bound to 0. For the square, square both endpoints of this nonnegative interval exactly. |
| `clip` and `hull` | Intersection [max(a,c),min(b,d)], empty if reversed. Hull [min(a,c),max(b,d)]. Both exact. |
| `sqrtp` | Check a ≥ 0. Use the lower bound for √a and the upper bound for √b as below. |
| `exp` | Check a ≥ −1024 and b ≤ 1024. Use [down(exp(a)), up(exp(b))]. |
| `logp` | Check a > 0. Use [down(ln(a)), up(ln(b))]. |
| `sin`, `cos` | Check a ≥ −1024 and b ≤ 1024. Use the endpoint images and critical points below. |
| `atan` | Use [down(atan(a)), up(atan(b))]. |
| `powi` | Odd n: [down(aⁿ), up(bⁿ)]. Even n: the same from \|x\| = [c,d], with lower endpoint 0 when 0 ∈ x. |
| `horner` | Composed of `*` and `+` as above. |

For a nonnegative reduced fraction u/v, if both u and v are squares, use `Fraction(math.isqrt(u), math.isqrt(v))` for both directions. Otherwise use only integer operations to compute `s = 1 << p` (2 to the power p) and `k = math.isqrt((u*s*s)//v)`. Use `Fraction(k,s)` for down and `Fraction(k+1,s)` for up. Since `k²v ≤ us² < (k+1)²v`, the bounds enclose the true value with rounding width at most 2^−p per endpoint. Matrix operations and Krawczyk tests use the same interval arithmetic.

### Computing the exact grid floor on `stdlib`

The grid spacing is absolute. For the five transcendental functions, return exp(0) = cos(0) = 1 and ln(1) = sin(0) = atan(0) = 0 exactly. In every other admissible case let s = 2^p and k = ⌊s f(q)⌋. Return k/s for down and (k+1)/s for up. In particular, `exp(point(-1024))` at p = 128 gives [0,2^−128]. **Relative precision can be lost** for very small positive exponentials. A following `logp` then raises `ValueError`. Use more fractional bits when a strictly positive lower bound is needed.

The implementation uses only integers and fractions. At a trial precision w ≥ p let S = 2^w. Integer lower and upper bounds L and H enclose S f(q). Every inexact intermediate division rounds down for the lower bound and up for the upper bound. For positive denominators b the integer formulas are `a // b` and `-((-a) // b)`.

1. **Exponential.** Halve the magnitude of q exactly r times until z = abs(q)/2^r ≤ 1/2. Start the sum and term at S. Use the recurrence tⱼ = tⱼ₋₁ z/j to enclose the scaled Taylor terms. When the next term has upper bound U ≤ 1, omit it from the lower sum and add 2U to the upper sum. This covers that term and all later terms since the ratios are at most 1/2. Undo r halvings by squaring positive bounds and dividing by S, rounding out each time. For negative q take the reciprocal, using ⌊S²/H⌋ and ⌈S²/L⌉ in that order.
2. **Logarithm.** If q < 1 use 1/q and negate and exchange the final bounds. For the argument ≥ 1 find the unique integer e ≥ 0 with 2^e ≤ argument < 2^(e+1) by bit lengths and exact comparison. Write the argument as 2^e m, with 1 ≤ m < 2. Enclose e ln(2) + ln(m). For either v = m or v = 2, put z = (v−1)/(v+1), so 0 ≤ z ≤ 1/3. Sum 2 z^j/j for odd j starting at 1. Bound the scaled power S z^j by multiplying the previous bounds by z² with outward rounding. If the first omitted power has upper bound U ≤ 1, add ⌈9U/(4j)⌉ only to the upper sum. Successive term ratios are at most 1/9, so the tail is bounded by (2U/j)/(1−1/9).
3. **Alternating series for the three angle functions.** Reduce to 0 ≤ z ≤ 1/2. For sine and arctangent start the magnitude at S z with exponent j = 1. For cosine start at S with j = 0. Add and subtract alternating terms starting with addition. Bound the next magnitude by multiplying both integer bounds by the exact ratio below and rounding out. Increase j by two. On subtraction exchange the term bounds. Once the next magnitude has upper bound U ≤ 1, include the entire tail by adding U to the upper sum for a positive omitted term or subtracting U from the lower sum for a negative one. The decreasing alternating series bounds the tail by this first omitted magnitude.

   | Series | Ratio of successive magnitudes |
   |---|---|
   | sine or cosine | z² / ((j+1)(j+2)) |
   | arctangent | z² j / (j+2) |

4. **Sine and cosine.** Halve the magnitude exactly r times as for exp (at most 11 halvings). Enclose the series at that argument. Reconstruct using sin(2z) = 2 sin(z) cos(z) and cos(2z) = 2 cos²(z) − 1, using the same old bounds for both new values. For each product take all four corners. For the square include 0 as the minimum if the interval contains 0. Multiply by 2 and divide by S with outward rounding, then subtract S for cosine. For negative inputs negate the sine and exchange its bounds.
5. **π and arctangent.** Use Machin's identity π = 16 atan(1/5) − 4 atan(1/239) with the alternating bounds above. Indeed tan(4 atan(1/5)) = 120/119, and subtracting atan(1/239) gives an angle in (0,π/2) with tangent 1. For x = abs(q) > 1, use atan(x) = π/2 − atan(1/x). For a remaining x in (1/2,1], use atan(x) = π/4 − atan((1−x)/(1+x)) so that the final series argument is at most 1/3. Undo these transformations in reverse order with outward bounds on π/4 and π/2, then apply odd symmetry.
6. **Unique floor.** For the nonexceptional rational endpoints, irrationality of exp, ln, sin and cos follows from Lindemann's theorem. In particular an algebraic sine or cosine at nonzero rational q would make exp(iq) algebraic by a quadratic equation. For ln(q), a nonzero algebraic logarithm would have a transcendental exponential. A rational nonzero arctangent of a rational would contradict Lambert's theorem. Hence L < S f(q) < H. With D = 2^(w−p), compare `L // D` with `(H - 1) // D`. The subtraction is valid because the upper endpoint is strict and D is an integer. Equality certifies k also for negative values. Otherwise double w and recompute from the input. No trial returns an uncertified approximation.

Start with w = p + 32. Add ⌈3 max(q,0)/2⌉ bits for exp, the bit length of e for ln, 2r bits for sine and cosine, and no extra bits for arctangent. These extra bits affect cost only. Each series contracts geometrically, so at most O(w) terms are needed. The accumulated rounding error and the bounded remainder tend to zero after division by S. For each fixed input the finite reconstruction steps preserve convergence. The nonzero distance from the target to the nearest grid boundary then ensures termination in exact integer arithmetic.

### Interval extrema on both backends

All angles are in radians. Use the actual endpoints after input conversion and any preceding operation. For `arb`, evaluate `v.sin()`, `v.cos()` or `v.atan()` at p bits on each radius-zero argument v. Take `lower()` once for down and `upper()` once for up, without clamping. For `stdlib` use the grid bounds above. A point gives its two directed bounds. Arctangent is increasing. For sine and cosine on [a,b] start with the minimum of the two lower bounds and the maximum of the two upper bounds. Replace a bound by exactly −1 or 1 whenever the corresponding extremum belongs to the closed interval.

To locate extrema, use exact rational endpoints, including the `fmpq` values for Arb. Let A = −⌊−2a/π⌋ and B = ⌊2b/π⌋. The critical points are jπ/2 with integer j in [A,B] and the appropriate residue modulo 4. For sine the minimum uses 3 and the maximum 1. For cosine the minimum uses 2 and the maximum 0. Test a residue r by `A + (r - A) % 4 <= B`.

Compute the floor at 0 exactly as 0. For positive q = n/d, enclose Sπ strictly between integers L and H by the Machin series starting at w = 64. Compare `(2*n*S) // (d*H)` with `(2*n*S - 1) // (d*L)`. Both denominators are positive. The subtraction uses strictness of the upper bound for 2q/π. Double w until the floors agree. For −q negate this floor and subtract 1. Since no nonzero rational endpoint is a multiple of π/2, refinement separates every nonzero endpoint, independently of p. This test includes 0 exactly and uses no floating-point approximation of π.

`cover.run` calls `classify` under the header's backend and precision. Interval operations inherit those settings. Replay also uses the recorded settings. Callers must leave them unchanged during computation. Concurrent runs changing settings are outside this version's contract.

## 3. `geoenclosure.read` — signs

`sign(x: Interval) -> Sign` returns exactly one of the following four values. There is no tolerance for approximate zero.

| Condition | Value |
|---|---|
| `lo > 0` | `Sign.POS` |
| `hi < 0` | `Sign.NEG` |
| `lo = hi = 0` | `Sign.EXACT_ZERO` |
| Otherwise, with `lo ≤ 0 ≤ hi` | `Sign.CONTAINS_ZERO` |

Both [0,1] and [−1,0] give `CONTAINS_ZERO`. Empty sets and nonfinite values receive no sign.

## 4. `geoenclosure.krawczyk` — roots in n variables

`test(box: Box, F, jacobian, *, center=None, C=None) -> KResult`. Let n be the dimension of the box. A `Vector` is a tuple of n `Interval` objects. A `Matrix` has n rows of type `Vector`. The caller supplies `F(Vector) -> Vector` enclosing function values and `jacobian(Vector) -> Matrix` enclosing ∂Fᵢ/∂xⱼ in row i and column j. When parameters vary over intervals, both functions must enclose the same parameter range. Assume continuous differentiability throughout the box for each parameter and correct caller-supplied enclosures.

- `center` is a length-n sequence of QInput values defining an interior point z of X. The default is the rational midpoint. `C` is a fixed n×n matrix of QInput values. By default, form a matrix of rational midpoints of the outer endpoints of the entries of J(X) and, if possible, invert it over Q. If inversion fails or a supplied C is singular, return `UNKNOWN`. Wrong types or dimensions, a center outside the interior and caller exceptions are errors.
- Enclose z as intervals for F. Evaluate `E = I − C J(X)`, `K = z − C F(z) + E(X − z)` and an upper bound on `q = max_i Σ_j sup |E_ij|` outwards. Compare endpoints against the original rational box X.
- If any component of K is strictly separated from X, return `KStatus.NO_ROOT`. If every component is strictly inside X and the upper bound on q is below 1, return `KStatus.UNIQUE_ROOT`. Otherwise return `KStatus.UNKNOWN`. Boundary contact alone establishes neither exclusion nor uniqueness.
- `KResult` has `status: KStatus`, `image` (the vector K) and `q_upper` (a rational upper bound on q). Only a stop at inversion sets the latter two to `None`. `UNKNOWN` supplies no conclusion of nonexistence. Uniqueness in one box alone cannot determine a global count.
- A root that moves with interval parameters across a box face cannot give `UNIQUE_ROOT` in either box. In one variable, `roots1d.isolate` (§8) joins such neighbouring boxes into one window.

## 5. `geoenclosure.cover` — box search

`run(header: Header, classify: Callable[[Box], Decision], *, out: PathLike) -> Summary`. `Header` and `Summary` are ledger types. `out` must be a new output directory. The run fixes its absolute path before calling the classifier, even if the classifier changes the working directory. Existing output is never overwritten. Only the following five decisions are allowed.

| Return from `classify(box)` | Action |
|---|---|
| `DECIDED(label: str, *, witness=None, note=None, cover=None)` | Record a claimed leaf with reason `ANSWER`. For a positive root count k use `roots=k`. `witness` and `note` need format 0.4 (below); `cover` needs format 0.5 (§6, 0.6.0). |
| `EXCLUDED(reason: str)` | The code must start with `X_` and be registered in advance. Use only if the whole box satisfies that condition. Stop immediately on undeclared exclusions. |
| `SPLIT(axis: int)` | Bisect this axis and continue depth-first with the lower child. Write no leaf at this node. |
| `UNDECIDED(reason_code: str, *, witness=None, note=None)` | Use one undecided code from ledger §4, or a code `U_*` declared in the header's `undecided_codes` (format 0.5, 0.6.0). `BUDGET` is reserved for the driver. An undeclared `U_*` code stops the run. |
| `NO_SOLUTION` | Constant taking no arguments. Absence of solutions belongs to claimed. `no_solution(*, witness=None, note=None, cover=None)` is the same decision with a witness, note (0.5.0) or cover (0.6.0). |

Each call on one box counts once, including calls on internal nodes. Check the remaining budget before every classification. When exhausted, record every unvisited box as `UNDECIDED`, `BUDGET`, `calls=0`, `observed=null`. Retain both children if the last call splits. Hitting the limit is a normal termination condition. Never discard remaining boxes. Compute T and totals by undecided reason as in ledger §5.

**Witnesses and notes (format 0.4, 0.5.0).** `witness` is a sequence with one entry per witness declared in the problem (§6): an `Interval`, a pair of QInput values or `None` when that witness was not found. `None` for the whole argument means none was found. `note` is one line of text, for example which lemma of the classifier stopped. Neither changes accounting. With a format 0.3 header, passing either raises `ValueError`. A decision that breaks a declared rule stops the run with `ValueError`.

`run` issues a `cover.LedgerWarning` when the problem declares no rules: the ledger is valid, but it cannot confirm any decision by itself (fix log 2). From 0.6.0 it also warns when a `DECIDED` rule refers to no witness and has no counts, such as a rule requiring only `w + 1 > 0`: such a rule checks nothing found for the leaf (fix log 21). Filter the warning with the standard `warnings` module when that is intended.

**Covers (format 0.5, 0.6.0).** `cover` maps scan names (§6) to sequences of pieces, or is a sequence with one entry per scan; an entry may be `None`. The pieces are those of `ledger.cover_values` and LEDGER_FORMAT §10. `run` normalizes them, checks their structure and the rules' `counts`, and recomputes every piece on the box before writing the leaf; a failing cover stops the run with `ValueError`. The usual way to build one:

```python
p, dp, tests = ledger.scan_functions(header, "F", box, witness=None)
r = roots1d.isolate(lo, hi, p, dp, max_depth=14, max_evals=4000)
if r.complete:
    pieces = roots1d.to_cover(r, witnesses=[0, 1], merge=p)
    return cover.DECIDED(f"roots={len(r.windows)}",
                         witness=[(w.lo, w.hi) for w in r.windows], cover={"F": pieces})
```

`scan_functions` evaluates the scan's declared function and derivative exactly as the ledger will, so the pieces pass. Add a `("NEAR_ZERO", eps, s)` first piece or a `("TAIL", X, s)` last piece when the scan starts at `"0+"` or ends at `"oo"`, after checking `poly.near_zero` or `poly.tail` on the scan's `ends` coefficients.

**Running in parallel (fix log 26).** `run` calls `classify` one box at a time. To use several processes, classify first and record afterwards: cut the domain into the cells you intend, classify each cell in a `concurrent.futures.ProcessPoolExecutor` (return plain data: the decision name, label, witnesses as `enclose.fraction` pairs, notes and covers), then call `run` once with a `classify` that splits down to those cells and looks up the stored result for each. The ledger is the same as a serial run that made the same decisions, and `run` still checks every rule and cover as it writes. Keep the pool's workers on the header's backend and precision.

**Counting only some cells.** To run a set of cells that does not form one box, for example cells chosen for a trial, declare an exclusion for the rest, such as `X_NOT_IN_TRIAL`, and return `EXCLUDED("X_NOT_IN_TRIAL")` for every box wholly outside the set. Split boxes that contain both. The excluded volume stays in the denominator, as ledger §1 requires.

Interval operations and auxiliary work inside `classify` consume no extra outer calls. State inner call and depth limits and their units in the required text field `limits`. If neither applies, write `"なし"`. The problem enforces inner limits. `budget` limits only the outer search. If a subsearch also uses `run`, give it a separate header, budget and output directory. Propagate inconclusive results to the parent with `INNER_LIMIT` or another appropriate code. Never combine volumes in different variable spaces.

## 6. `geoenclosure.ledger` — declarations and records

| Public type or function | Contract |
|---|---|
| `Problem(name, axes, formula, probes, witnesses="なし", rules="なし", scans="なし")` | Name, sequence of axis names, formula text and sequence of replay expressions under ledger §7. Expressions are data and cannot designate Python call targets. `witnesses` and `rules` (0.5.0) are `"なし"` or nonempty sequences of `Witness` and `Rule`; either needs format 0.4. `scans` (0.6.0) is `"なし"` or a nonempty sequence of `Scan`; it needs format 0.5. |
| `Witness(name, meaning)` | A rational interval that the classifier finds for each leaf, such as a root window, named and explained in text (0.5.0). Probes refer to witness k as `["wit", k]`. On `arb`, `["wit", k]` converts the recorded endpoints like `["range", lo, hi]`, which rounds an endpoint outward when it is not exact at the header's precision (1/3, say); `lo`, `hi` and `mid` then act on the converted interval, not on the recorded rationals. A rule on `["lo", ["wit", k]]` then certifies a sign at that converted point. To make the two agree, give witness endpoints that are exact at that precision, for example dyadic rationals from `enclose.dyadic`. On `stdlib` the endpoints are used exactly. |
| `Rule(decision, label, require, counts="なし")` | Every leaf with `decision` `"DECIDED"` and this `label`, or `"NO_SOLUTION"` with label `None`, must have the strict signs in `require`, a sequence of `(probe index, "POS" or "NEG")`, on its recorded observations (0.5.0). From 0.6.0 (format 0.5) an entry may be `("ANY", ((i, s), (j, t), …))`, met when one of at least two pairs is; and `counts`, pairs `(scan index, n)`, requires the leaf's cover of that scan to hold exactly n root pieces. `require` may be empty when `counts` is given. Whether the conditions suffice for the decision is reviewed outside the package. |
| `Scan(name, meaning, function, derivative="なし", start="0+", end="oo", tests="なし", roots=(), admit="なし", ends="なし")` | A function of the variable `["var"]` whose roots a leaf can count in a cover (0.6.0, LEDGER_FORMAT §10). `function` and `derivative` are expressions with `["var"]`; `start` is `"0+"` or an expression, `end` `"oo"` or an expression; `tests` a sequence of `ScanTest`; `roots` the witness indices that may be root windows; `admit` pairs `(test index, sign)` every root window must meet; `ends` a `ScanEnds` for NEAR_ZERO and TAIL pieces. The meaning of each declaration is the maker's and is reviewed with the mathematics. |
| `ScanTest(expression, meaning, excludes)` | An expression with `["var"]`; its strict sign `excludes` (`"POS"` or `"NEG"`) on a piece means no root there is counted, for the reason `meaning` gives (0.6.0). Only that sign may mark a TEST piece; `admit` pairs require the other sign |
| `ScanEnds(coefficients, meaning)` | Coefficients, lowest degree first, of a polynomial in the variable whose sign stands for the function near 0 and towards infinity (0.6.0) |
| `UndecidedCode(code, meaning)` | A declared reason `U_[A-Z][A-Z0-9_]*` for `UNDECIDED` leaves, with its meaning (0.6.0, format 0.5) |
| `scan_functions(header, name, box, witness=None) -> (p, dp, tests)` | Callables that enclose the scan's function, derivative (`None` if undeclared) and tests over an `Interval` of the variable, for every point of `box`, exactly as the ledger recomputes a cover (0.6.0). A state raises `ArithmeticError`. Pass p and dp to `roots1d.isolate` |
| `cover_values(cover, header)`, `cover_structure(header, leaf)`, `check_cover(header, leaf)` | Normalize a classifier's cover to its recorded form; check a recorded cover without arithmetic; recompute every piece on the leaf's box (under the header's backend and precision). The last two raise `ValueError` (0.6.0) |
| `rule_for(header, leaf)`, `rule_uses_witness(header, rule)` | The rule covering a leaf or `None`; whether a rule surely checks something found for the leaf: counts, a plain requirement on a witness observation, or an `ANY` whose every member refers to a witness (0.6.0) |
| `Exclusion(code, where, reason)` | Declared code, condition including boundary treatment and reason |
| `Conventions(boundaries, singularities)` | Text fields for boundary counting and treatment of singularities |
| `Header(*, problem, domain, claim, excluded, conventions, budget, limits, evidence_grade="DIAGNOSTIC_ONLY", precision_bits=128, undecided_codes="なし", format="geoenclosure/0.3")` | `format` is `ledger.FORMAT` (0.3), `ledger.FORMAT4` (0.4, 0.5.0) or `ledger.FORMAT5` (0.5, 0.6.0). `undecided_codes` is `"なし"` or a nonempty sequence of `UndecidedCode`; it needs format 0.5. Require a `Problem`, `Box`, claim text, explicit `"なし"` or a nonempty `Exclusion` sequence, `Conventions`, positive integer and inner limits text. The package supplies format and package version and records `domain.backend`. For Arb, obtain `python_flint_version` and `flint_version` from `flint.__version__` and `flint.__FLINT_VERSION__`. On `stdlib` both fields are JSON null. |
| `validate(header: Header) -> None` | Check ledger §§2–3, expression structure, axis indices, duplicate exclusions and consistency of backend, versions and precision. Applied on construction and before search. |
| `Header.backend: str` | Read-only attribute set from `header.domain.backend`. Its value is `"arb"` or `"stdlib"`, even when the box was created with `backend="auto"`. Use `header.backend` when requesting replay of this run. |
| `ledger.header_bytes(header: Header) -> bytes` | Validate the header and return the exact UTF-8 JSON line that `cover.run` will write, including one final LF. Commit these bytes before calculation and compare them directly with the planned header. |
| `Leaf` | `path`, `box`, `decision`, `label`, `reason_code`, `calls`, `observed`, in format 0.4 `witness` and `note`, and in format 0.5 `cover`. Types and combinations follow ledger §§4, 7, 9 and 10. |
| `evaluate(header: Header, box: Box, witness=None) -> tuple[Interval or str, ...]` | Evaluate the header's probes on the box and witnesses exactly as `cover.run` will record them, returning intervals and state strings (0.5.0). It uses the header's backend and `precision_bits`, whatever precision is active. A classifier that decides from these values agrees with the ledger's observations and rules by construction. |
| `Totals` | `leaves: int`, `leaf_fraction: Q`, `volume: Q`, `volume_fraction: Q` |
| `Summary` | `claimed`, `excluded`, `undecided` and `total` are `Totals`. `breakdown` maps `(decision, reason_code, label)` to `Totals`. Also returns `calls: int`, `budget: int` and `ledger_sha256: str`. |
| `render_claims(header: Header, summary: Summary) -> str` | Copy `limits` and `backend` on separate lines and use bilingual category names in both table and breakdown. Return Markdown matching ledger §§6 and 8 including the final LF. |

The writer emits `geoenclosure/0.3` or, when the header asks for it, `geoenclosure/0.4` or `geoenclosure/0.5`, all with `package_version="1.1.0"`. Format 0.5 adds the probe operations `poly_mv` (Horner intersected with the mean-value form, as `poly.enclose`), `clip_ok` (an intersection that keeps the defined side when the other is a state), `split` (hull over n^d equal sub-boxes, 2 ≤ n ≤ 8, n^d ≤ 512; a `split` cannot contain another) and, inside scans only, `var` (LEDGER_FORMAT §10). For `["exp",u]` and `["logp",u]` invalid inputs give `"EXP_RANGE"` and `"LOG_DOMAIN"`, respectively. For `["sin",u]` and `["cos",u]` an endpoint outside [−1024,1024] gives `"TRIG_RANGE"`. The probe `["atan",u]` has no range limit. Always propagate the first child state from left to right. These strings carry no mathematical evidence. The public interval calls raise the errors listed in §2.

`cover.run` manages ordinary output through `ledger`. There is no entry point to inject handwritten leaves or summaries. Fix the header before classification, write leaves in order and check the entire record before completing `ledger.jsonl` and `CLAIMS.md`. A failure leaves incomplete records and returns no successful `Summary`.

**Selecting quantities for replay.** For a linear zero, the `probes` value `[["sub",["axis",0],["q","3/8"]]]` records the interval for axis 0 minus 3/8 on every classified leaf. The caller specifies the formula and quantities to check. The package generates these records, so the five decisions need no additional arguments. Expression evaluation uses the state strings of ledger §7. Exceptions from `classify` propagate to the caller.

## 7. `geoenclosure.check` — independent verification from records

`verify(out: PathLike, *, leaves: Sequence[int] or "all" = (), backend=None) -> CheckReport` reads only the two files in `out`. Number the first leaf 0. Omitting indices requests structure and accounting checks only. `leaves="all"` replays every leaf in one pass and gives the same report as `leaves=range(n)` for a ledger of n leaves (1.1.0, fix log 30). Any other string raises `TypeError`.

**After a production run, replay every leaf.** `cover.run` does not. From the command line (1.1.0):

```
python -m geoenclosure.check OUT [--leaves all|none] [--backend arb|stdlib]
```

It prints the format, package version and backend, the ledger's SHA-256, the claimed, excluded and undecided leaves together, the replayed leaves, the rule counts of `CheckReport`, the number of claimed leaves with a recomputed cover, and `PASS`. The header shown is the one that was checked and hashed; the ledger is read once. The exit code is 0 for a pass, 1 for a `CheckError` or an unreadable file (one line starting with `FAIL` on the standard error), and 2 for a usage error. `PASS` means that the ledger agrees with its own records. It is not a mathematical proof.

**What a full replay does.** It checks every leaf, and for each leaf that the run evaluated it recomputes the declared observations and every recorded cover piece. Leaves the run never evaluated are reported as such. Witnesses are taken as recorded; the classifier is never run, and no witness is searched for again. A root count follows from the ledger only when a format 0.5 rule states it in `counts` and the leaves are replayed. A `PASS` alone says nothing about a count.

Duplicate indices (e.g. `leaves=[0, 0]`) and negative indices raise plain `ValueError` before the files are read. A nonnegative index past the last leaf raises `CheckError`, a subclass of `ValueError`, at the end of the ledger. Catch `ValueError` to handle both cases.

1. Accept `geoenclosure/0.5` with `package_version="1.1.0"` or `"0.6.0"`, `geoenclosure/0.4` with `package_version="1.1.0"`, `"0.6.0"` or `"0.5.0"`, `geoenclosure/0.3` with `package_version="1.1.0"`, `"0.6.0"`, `"0.5.0"`, `"0.4.0"`, `"0.3.2"`, `"0.3.1"` or `"0.3.0"`, `geoenclosure/0.2` with `package_version="0.2.0"` or `geoenclosure/0.1` with `package_version="0.1.0"`. Require the matching summary title. Before replay, reject `sin`, `cos`, `atan` and `TRIG_RANGE` in 0.1 and 0.2. In 0.1 also reject `exp`, `logp`, `EXP_RANGE` and `LOG_DOMAIN`. Check every nesting depth even for structure-only verification. Reject `log` and `tan` in all versions. Read the header, record types, reason codes and their declarations. Reconstruct the binary tree and boxes from paths and check tiling, budget and calls.
2. Recompute all three categories and the breakdown from leaves. Check sums over Q. Hash the original bytes with SHA-256 and compare the regenerated summary with the saved one. Never use the search's running totals as inputs.
3. `backend=None` selects the header backend. Any other value must be a string (`TypeError` for a wrong type, `ValueError` for an unknown name). Explicit `"arb"` or `"stdlib"` differing from the header raises `CheckError`. Replaying selected leaves requires the recorded backend and precision. Arb additionally requires exact matches of both `flint.__version__` and `flint.__FLINT_VERSION__`. On `stdlib` both fields must be null. Explain inability to reproduce with `CheckError`. Even identical endpoints from another backend cannot pass.
4. Only when conditions match, re-evaluate expressions on the selected leaves. Never call the original `classify`, external files or search routine for replay. Report exact endpoint and state matches separately. Structure and accounting alone can be checked over Q and never count as successful numerical replay.

In format 0.4, also check every leaf's witnesses and note, and check every declared rule on the recorded observations of every claimed leaf, with or without replay. `CheckReport.ruled` counts the leaves that a rule covered (0.5.0). Replay of a leaf uses its recorded witnesses as data; it never recomputes them.

In format 0.5, also check every cover's structure and every rule's `counts` on every leaf, and recompute every piece of the cover of each replayed leaf (LEDGER_FORMAT §10).

`CheckReport` has `summary: Summary`, `tiling: Tiling`, `replay`, `ruled: int`, `unruled: int`, and from 0.6.0 `ruled_with_witness`, `ruled_without_witness` (their sum is `ruled`; a rule counts as with witness when it has counts, or one of its plain requirements refers to a witness, or every member of one of its `ANY` requirements does) and `covered` (replayed claimed leaves with at least one recomputed cover; a leaf whose cover entries are all null counts 0 from 1.1.0). `unruled` counts visited claimed leaves (`DECIDED` or `NO_SOLUTION`) that no rule covers, in every format; compare it with zero when every claim is meant to be ruled (0.5.0). The last maps selected leaf indices to tuples of `INTERVAL_MATCH` or `STATE_MATCH` per expression. For an unvisited leaf its value is `"NOT_EVALUATED"`. An empty selection gives an empty mapping. Neither unvisited nor unselected leaves count as successful numerical replays. Invalid ledgers and verification mismatches raise `CheckError`, a `ValueError` subclass identifying location and reason. An unavailable numerical environment never produces a match.

`INTERVAL_MATCH` means the recomputed interval for a registered expression matches the recorded interval. Replay does not rerun the classifier. If two leaves exchange decisions without changing the totals or breakdown, updating the ledger hash in `CLAIMS.md` can make the edited pair pass replay of every leaf. To detect such edits, compare the SHA-256 of `ledger.jsonl` with the digest published independently for that run, for example on Zenodo. Classification reasoning and problem-specific mathematics remain subject to independent verification and review.

## 8. `geoenclosure.roots1d` — root windows in one variable (0.4.0, 0.5.0, 0.6.0)

`isolate(lo: QInput, hi: QInput, p, dp, *, max_depth: int, max_evals: int, tighten: int = 0) -> Roots1D`. The caller supplies `p(Interval) -> Interval` and `dp(Interval) -> Interval` enclosing a function of one variable and its derivative over an interval of x. The function must be continuously differentiable on [lo, hi] for every parameter value, and dp must enclose its derivative; the monotonicity and intermediate-value arguments below rely on this. When parameters vary over intervals, both must enclose the same parameter range, as for `krawczyk`. Correctness of both enclosures is the caller's responsibility. Call `isolate` inside `classify` or under `precision`; it uses the active backend.

- Split [lo, hi] at rational midpoints, at most `max_depth` times along any path. Decide each piece from strict signs only. If p is strictly signed on the piece, it holds no root. Otherwise, if dp is strictly signed, p is strictly monotone: opposite strict signs of p at the two endpoint points give exactly one simple root inside, equal strict signs give none, and an endpoint sign containing zero leaves the piece open. Otherwise split, or leave the piece open at the depth limit.
- Join neighbouring open pieces into one window. If every joined piece has the same strict sign of dp, decide the window from the signs of p at its outer endpoints as above. This counts a root that moves across a split point as the parameters vary.
- `tighten` halves each window up to that many times while p keeps strict opposite signs at its endpoints. It stops early at a point where the sign of p is not strict.
- Each call of p or dp counts as one evaluation, including tightening. Running out during tightening keeps the result complete.
- Raise `ValueError` when opposite strict signs of p at the ends of a monotone stretch contradict the strict sign of dp there, because at least one enclosure is wrong. This is a limited consistency check, not a validation of the caller's enclosures: a stretch that p's own sign already excludes never evaluates dp. Raise `TypeError` if p or dp returns a non-`Interval`. Wrong argument types and values raise as in §2.

`Roots1D` has `complete: bool`, `windows: tuple[RootWindow, ...]`, `reason` and `evals: int`. `RootWindow` has exact rationals `lo < hi` and `slope`, `Sign.POS` or `Sign.NEG`, the sign of dp on the window. Windows are in increasing order. Their open interiors are disjoint, and neighbouring windows may share an endpoint, where p is nonzero.

- **Complete.** For every parameter value, each window holds exactly one simple root in its open interior, p is nonzero at both endpoints of every window, and [lo, hi] holds no other root. `reason` is `None`.
- **Incomplete.** `windows` is empty and nothing is claimed. `reason` is a ledger §4 code naming why the procedure stopped, not what kind of root is present: `DEPTH` when a piece without a strict sign of dp reached the depth limit, `SIGN` when joined pieces have different signs of dp or a sign of p at a window endpoint contains zero (including a root at `lo` or `hi`), and `INNER_LIMIT` when `max_evals` ran out. Return `UNDECIDED` with this code, or split the box, in `classify`.
- For example, the double root of x² at the left end of [0, 1] gives `DEPTH`, because no piece around it has a strict sign of dp. Double roots and tangencies never give a complete result. `isolate` runs outside the ledger's budget. State `max_depth` and `max_evals` in the header's `limits`.
- `Roots1D.detail` (0.5.0) is `None` for a complete result and otherwise one line saying where the procedure stopped, for example `sign of p not strict at x = 1/8, an end of the window [1/8, 1/4]`. Copy it into the leaf's `note` (format 0.4) so the ledger says why the leaf is undecided.

**Window ends are strict (0.5.0 clarifies).** In a complete result, the sign of p at each window end is strict for every parameter value: opposite to the sign of dp at the lower end and equal to it at the upper end. A caller may rely on this, for example to move an end inward by bisection while the sign stays strict, as `shrink` does.

**Choosing lo and hi.** A root that moves with the parameters and crosses `lo` or `hi` makes the whole call incomplete with `SIGN`, because the sign of p at that end is not strict over the parameter cell. Splitting the cell does not help: the small cell that holds the crossing always remains. This happens even when the crossing root is irrelevant to the question. In experiment 6-4 an end chosen as a power of 2 met an unneeded small root of the same polynomial inside one column of cells, which stayed undecided at every depth. Check the sign of p at both ends first and move an end with `clear_end` when it is not strict. On `stdlib`, round ends to short dyadic rationals with `enclose.dyadic`; an end taken straight from `sqrtp` has a long denominator that slows every exact evaluation.

`shrink(window: RootWindow, p, *, times: int, max_evals: int) -> tuple[RootWindow, int]` (0.5.0). Narrow a window of a complete result from both ends independently: the lower end moves up by bisection while p keeps its strict sign there, then the upper end moves down the same way. `tighten` halves the whole window and stops where a moving root crosses the midpoint; `shrink` approaches the range swept by the root over the parameter cell from both sides. p must be the enclosure that produced the window. Each end takes at most `times` evaluations and all of them at most `max_evals`; running out keeps the window valid. Returns the window and the number of evaluations.

`clear_end(p, q: QInput, step: QInput, *, max_steps: int) -> tuple[Q or None, Sign or None, int]` (0.5.0). Try q, q + step, q + 2·step, … (step nonzero, possibly negative) and return the first point where the sign of p is strict, with that sign and the number of evaluations, or `(None, None, n)` after `max_steps` evaluations. Keeping the point inside the range that matters is the caller's responsibility.

`Roots1D.trail` (0.6.0) keeps, for a complete result, the decided stretches of [lo, hi] from left to right: `("SIGN", a, b, s)` where p has the strict sign s, `("MONO", a, b, s, cuts)` where dp has one strict sign on each piece between the cuts and p has the sign s at both ends, and `("WIN", a, b, slope, cuts)` for a window before tightening. It does not take part in equality. `to_cover(result, witnesses, *, windows=None, merge=None) -> list` turns them into the pieces of a ledger cover: `witnesses` gives the witness index of each window; `windows` may replace the result's windows by narrower ones (from `shrink`), the parts cut off becoming MONO pieces; `merge`, the p of the call, joins neighbouring SIGN pieces of one sign while p keeps a strict sign on their union. The ledger recomputes every piece with the scan's declared function and derivative, so pass p and dp from `ledger.scan_functions`. `to_cover` checks only that a narrowed window lies inside its original; it does not check that the narrowed window still holds the root. Pass only windows whose root is still proven for the same function on the same box (as `shrink` gives them, with strict end signs). A cover from `to_cover` is a proposal: `ledger.check_cover`, which the writer runs before each leaf and `check.verify` runs on replay, is what makes it hold (0.6.0 Codex review F-03).

**Ends at multiple roots of the parameters (example, 6-4).** Near the edge w = 0 of a parameter plane where the polynomial in r has a multiple root, enclosures over the cell widen fast and cells there stay undecided (51 cells of one column in experiment 6-4 on `stdlib`). Two habits help. Split the cell toward the edge first (return `SPLIT` on that axis while the cell touches it), so that the widening stays in thin cells. And take the centre of a mean-value form at the midpoint of each small cell, not at the edge itself, where the derivative bound is largest.

## 9. `geoenclosure.poly` — polynomials with interval coefficients (0.5.0, 0.6.0)

Coefficients come lowest degree first, as for `horner`. Each is an `Interval`, for example one that depends on the parameters of a cell, or a QInput. Every function encloses or decides for every value of every coefficient at once.

| Function | Contract |
|---|---|
| `enclose(coefficients, x: Interval) -> Interval` | Horner's rule intersected with the mean-value form centred at the midpoint of x. Narrower than Horner alone where the polynomial is small and x is short, as near a root. A point x takes Horner's rule only, which is the same enclosure without the derivative (0.6.0, fix log 24). Raise `ArithmeticError` if the two enclosures do not meet, which means an enclosure is wrong |
| `enclose_split(coefficients_of, box: Box, x: Interval, parts: int) -> Interval` | The hull of `enclose(coefficients_of(sub), x)` over the parts^d sub-boxes that cut every axis of the parameter box into `parts` equal pieces (at most 512 sub-boxes, 0.6.0, fix log 25). `coefficients_of` maps a `Box` to the coefficients valid on it. Narrows enclosures whose coefficients cancel across the parameters; costs parts^d evaluations. Pass `lambda x: poly.enclose_split(f, cell, x, 4)` to `isolate` as p |
| `derivative(coefficients) -> list[Interval]` | Coefficients of the derivative. A constant gives `[0]` |
| `near_zero(coefficients, eps: QInput) -> Sign or None` | A strict sign of the polynomial on (0, eps], or `None`. Let m be the first index with a strictly signed coefficient, of sign s. If every lower coefficient has the weak sign s and inf\|cₘ\| > Σ_{k>m} sup\|cₖ\| eps^{k−m}, the sign is s. Exact rationals only |
| `tail(coefficients, X: QInput) -> Sign or None` | A strict sign of the polynomial on [X, ∞) for X > 0, or `None`. With n the degree, if cₙ has a strict sign s and inf\|cₙ\| > Σ_{k<n} sup\|cₖ\| X^{k−n}, the sign is s. Exact rationals only |

`near_zero` and `tail` cover the two ends that `isolate` cannot take: an end at 0 where the polynomial vanishes for every parameter (a factor x^m), and a half-infinite interval. For example, with p(r) = r²q(r) and q(0) > 0, call `isolate` on [eps, X] after `near_zero` on (0, eps] and `tail` on [X, ∞).

## 10. `geoenclosure.matrix` — positive definite interval matrices (1.1.0)

Use it to show that a stationary point is a minimum: enclose the Hessian on the whole box and test it (fix log 40, experiment 7-3).

| Function | Contract |
|---|---|
| `definite(H, S=None) -> Definite` | Try to show that **every real symmetric matrix with entries in H** is positive definite. H is an n×n sequence of `Interval`, 1 ≤ n ≤ 32, equal to its transpose; otherwise `ValueError`. S is an n×n matrix of rationals, the identity if omitted. Encloses T = SᵀMS in exact rational arithmetic, adding both coefficients of an entry above the diagonal first, and returns `margin`, the smallest over the rows of (lower bound of Tᵢᵢ) − Σ_{j≠i} (largest \|Tᵢⱼ\|) |
| `Definite` | `margin: Fraction` and `positive`, which is `margin > 0`. `bool(result)` is `positive`. False means that this S did not show it, not that some matrix fails |
| `suggest(H, bits=64) -> tuple of tuples of Fraction, or None` | An upper triangular S from the midpoints of H, with SᵀMS near the identity there. `None` when a pivot is not positive. **No claim rests on it**: `definite` is sound for every S |

Why any S is sound: a positive margin makes every T strictly diagonally dominant with a positive diagonal, hence positive definite. If Sx = 0 then xᵀTx = 0, so x = 0 and S is invertible; then M is positive definite too.

```python
r = matrix.definite(H, matrix.suggest(H))   # suggest may return None; S=None is the identity
if r:                                       # r.margin is the exact margin
    ...
```

A ledger in formats 0.3 to 0.5 has no operation for this test. Record H, S and the margin in a separate file if the claim depends on it.

## 11. `geoenclosure.expr` — probe expressions with operators (1.1.0)

Builds the trees of LEDGER_FORMAT §§7, 9 and 10 without writing nested lists by hand (fix log 28). It computes nothing, simplifies nothing and keeps the order written, because another order can round differently on `arb`.

```python
from geoenclosure.expr import axis, trees, wit, lo, hi, polynomial
a, w = axis(0), wit(0)
probes = trees(a - "3/8", hi(w) - lo(w), polynomial([1, "-2/3", a], w))
problem = ledger.Problem(name, ["a"], formula, probes, witnesses, rules)
```

| Written | Operation | Needs format |
|---|---|---|
| `axis(i)`, `q(v)`, `rng(a, b)` | `axis`, `q`, `range` | 0.3 |
| `x + y`, `x - y`, `x * y`, `x / y`, `-x`, `abs(x)`, `sq(x)`, `sqrtp(x)`, `clip(x, y)`, `hull(x, y)` | `add`, `sub`, `mul`, `div`, `neg`, `abs`, `sq`, `sqrtp`, `clip`, `hull` | 0.3 |
| `exp(x)`, `logp(x)`, `sin(x)`, `cos(x)`, `atan(x)` | the same names | 0.3 |
| `x ** n`, `wit(k)`, `lo(x)`, `hi(x)`, `mid(x)`, `horner(x, c0, c1, …)`, `polynomial([c0, c1, …], x)` | `powi`, `wit`, `lo`, `hi`, `mid`, `horner`, `horner` | 0.4 |
| `poly_mv(x, c0, …)`, `clip_ok(x, y)`, `split(n, x)`; `var()` in scans | the same names | 0.5 |

Build expressions with these functions. `Expr(tree)` itself accepts only nonempty nested tuples of strings and ints (`TypeError` otherwise), so an expression never changes after it is made. An operand may be an `Expr`, an int, a rational string, a `Fraction` or an `fmpq`. Floats and bools raise `TypeError`. `Expr.tree` is the tuple; use it for the expressions of a `Scan`, and `trees(…)` for `probes`. Two expressions are equal when their trees are. `bool(x)` and `x < y` raise `TypeError`, since an expression is data and not a result.

## Self-tests and acceptance scope

On each of Python 3.11 and 3.13, run `python -m geoenclosure.selftest --backend arb` and `python -m geoenclosure.selftest --backend stdlib`. Require `FAILURES 0` in all four combinations. The default `auto` reports the actual backend. Also check ZIP import without python-flint. Both acceptance problems use Arb as primary backend. Worked Example 1 must also pass over its entire range on `stdlib`. Produce separate ledgers per backend and replay each on the same backend.

| Problem | Definition and classification supplied by the caller | Reading the result |
|---|---|---|
| Worked Example 1 | Use the rational box μ ∈ [1/10000,1/2]. Define equations, singularity treatment and global counting conditions. Split or mark undecided if a count cannot be read across the whole interval. | Report ranges of constant count, exclusions and undecided ranges separately. Use the target count only for comparison. |
| Experiment 2-1 | Separate load boxes and ledgers for ① and ②. Bisect each axis six times to form 64×64 closed cells. Classify all loads in each cell. An incomplete position search leaves the cell undecided. | Volume in each ledger is load area. Never add position-box volumes. All cells require 4,095 internal and 4,096 terminal calls, hence 8,191 outer calls per ledger. Compare cells counted by both implementations afterwards. |

The package has no branches by problem name. Published counts, maps and candidate lists are never classification inputs. The 0.1 and 0.2 acceptance records stay fixed. The 0.3.0 rerun of Worked Example 1 used `prereg/v03_lagrange.jsonl`. Register new headers before running that problem with another package version.
