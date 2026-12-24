# GeoEnclosure ledger format (formats 0.1–0.5)

2026-12-15 · Astra (formats 0.1–0.3) · 2026-12-20 · Claude (format 0.4, §9; format 0.5, §10) · Formats `geoenclosure/0.3`, `geoenclosure/0.4` and `geoenclosure/0.5` · Reads `geoenclosure/0.1` and `geoenclosure/0.2`

This is the canonical English specification. The [frozen Japanese source](https://github.com/cotaxxxx/GeoEnclosure/blob/6c650c6e595e4ff9d3312ade595e7ad9abc7626c/package/LEDGER_FORMAT.md) has SHA-256 `5e9178feed618335e26bcf72e4e03f50664ec06b2be9459543381111ae8fdfeb`. The [English 0.1 specification](https://github.com/cotaxxxx/GeoEnclosure/blob/fc6d09435c97855c55b35a196f253d872b5e7d79/package/LEDGER_FORMAT.md) remains fixed at SHA-256 `57493b5929dd76e52e3c0c863ab57bc74a35a8084df88b7b291f20faadb1e4f2`. The [0.2 specification](https://github.com/cotaxxxx/GeoEnclosure/blob/b5cd26f003ff464b86fa157fb08c15423c42ef6c/package/LEDGER_FORMAT.md) has SHA-256 `ed5360b15d7054eee53184f3c6ddf9c4ddcdbd7897f3afc5d3eb1e05ccb7d00f`. Format 0.2 added `exp` and `logp` and their failure states. Format 0.3 adds only `sin`, `cos`, `atan` and the state `TRIG_RANGE` (§7). The 0.3.1 package retains format 0.3 and enforces the existing ASCII integer rule across JSON decoders. No field, decision, reason code or accounting rule changes. Format 0.4 (package 0.5.0, §9) adds per-leaf witnesses, six probe operations, declared sign rules and leaf notes. It changes no accounting rule. A format 0.3 `ledger.jsonl` written by 0.5.0 differs from one written by 0.4.0 only in the header's `package_version`; its SHA-256, and so the `ledger_sha256` line of `CLAIMS.md`, differ accordingly.

**This document alone specifies the inputs, decisions, accounting and checks needed to build an independent verifier.** Report format verification and verification of the problem-specific mathematical claims separately. The evidence grade is `DIAGNOSTIC_ONLY`.

## 1. What is counted

The header's `domain` fixes the denominator. Parts excluded from the claim at the outset remain in that denominator. One ledger covers one problem, one rational box and one budget. Each leaf belongs to exactly one category.

| Category | Decisions | Meaning |
|---|---|---|
| 主張 claimed | `DECIDED`, `NO_SOLUTION` | An answer was obtained for the box. Absence of solutions is an answer. |
| 除外 excluded | `EXCLUDED` | The box falls within an exclusion declared in the header. |
| 未決 undecided | `UNDECIDED` | No determination was made. Includes boxes left unvisited when the budget ran out. |

Suppose the volume fraction of a predeclared excluded band is 17/4096 and every other box was decided. The three volume fractions are **4079/4096, 17/4096, 0**, respectively. Rounded to two decimal places, the percentages are 99.58%, 0.42% and 0%. Never assign the band to undecided or renormalize after subtracting exclusions. Quote all three categories together.

The count is the **number of leaves**. Root counts, calls to the classifier and volume are separate quantities. For example, if two adjoining parameter boxes each yield the same root count, do not add those root counts.

## 2. Files and values

A complete pair consists of `ledger.jsonl` and `CLAIMS.md`. The first file contains one header line followed by one line per leaf. The second is a summary generated from that ledger. Both files use UTF-8 without a BOM and LF line endings, with exactly one final LF. Interrupted, incomplete output is never a complete pair. On budget exhaustion, finish writing all undecided leaves as specified in §5.

- Each JSON line contains one object. Reject blank lines, comments, duplicate keys, missing or unknown keys, trailing values, nonfinite numbers, floating-point numbers and unpaired surrogates. Object key order and syntactic JSON whitespace are immaterial. Keys and enumeration values are case-sensitive. Every key shown in the examples is required.
- JSON integers are nonnegative. Match the full token against `0|[1-9][0-9]*` using ASCII digits only before conversion. A mixed token such as `12８` is invalid. Booleans, `-0` and exponent notation are forbidden. Read counts and other integers without loss of precision.
- A rational Q is a **JSON string** in ASCII. It is `0` or a positive integer optionally prefixed by `-` and optionally followed by `/denominator`. The denominator is a positive integer at least 2 and coprime to the numerator. Neither part has leading zeros. Omit the denominator for integers. Valid examples include `"0"`, `"-3"` and `"7/12"`. Reject `"-0"`, `"2/4"`, `"1/1"`, `"0/7"`, `"0.5"` and `"2^-14"`. Never accept an invalid spelling by reducing it during parsing.
- A **text field** is a one-line Unicode string. Reject empty or whitespace-only strings, leading or trailing whitespace, control characters U+0000–001F and U+007F–009F, and line separators U+2028 and U+2029. Use the Unicode White_Space property. Compare decoded code point sequences without normalization or translation.
- A box is `[[lo,hi], ...]` with dimension d ≥ 1. Each endpoint is Q and each axis has lo < hi. Only measured intervals allow lo = hi. Axis numbers start at 0.

## 3. Header

Packages 0.6.0 and 1.1.0 write format 0.3, or format 0.4 or 0.5 when the header asks for it (§§9, 10), each with its own package version. Package 0.5.0 wrote format 0.3 or 0.4; package 0.4.0 wrote only format 0.3. A reader must accept all fourteen pairs below and reject any other pairing. Select the grammar from the header even when no replay is requested. Retain the original bytes of older records.

| `format` | `package_version` | First line of `CLAIMS.md` |
|---|---|---|
| `geoenclosure/0.5` | `1.1.0` | `# GeoEnclosure 0.5` |
| `geoenclosure/0.4` | `1.1.0` | `# GeoEnclosure 0.4` |
| `geoenclosure/0.3` | `1.1.0` | `# GeoEnclosure 0.3` |
| `geoenclosure/0.5` | `0.6.0` | `# GeoEnclosure 0.5` |
| `geoenclosure/0.4` | `0.6.0` | `# GeoEnclosure 0.4` |
| `geoenclosure/0.3` | `0.6.0` | `# GeoEnclosure 0.3` |
| `geoenclosure/0.4` | `0.5.0` | `# GeoEnclosure 0.4` |
| `geoenclosure/0.3` | `0.5.0` | `# GeoEnclosure 0.3` |
| `geoenclosure/0.3` | `0.4.0` | `# GeoEnclosure 0.3` |
| `geoenclosure/0.3` | `0.3.2` | `# GeoEnclosure 0.3` |
| `geoenclosure/0.3` | `0.3.1` | `# GeoEnclosure 0.3` |
| `geoenclosure/0.3` | `0.3.0` | `# GeoEnclosure 0.3` |
| `geoenclosure/0.2` | `0.2.0` | `# GeoEnclosure 0.2` |
| `geoenclosure/0.1` | `0.1.0` | `# GeoEnclosure 0.1` |

The examples in this document were written by package 0.3.2. A 0.4.0 record of the same run differs only in `package_version`. The following line specifies the 0.3 header shape. Section 8 follows the same example through the last leaf.

```json
{"type":"header","format":"geoenclosure/0.3","problem":{"name":"一次式の零","axes":["x"],"formula":"F(x) = x - 3/8","probes":[["sub",["axis",0],["q","3/8"]]]},"domain":[["0","1"]],"claim":"対象とする各区間で F の零の個数を数える。","excluded":[{"code":"X_BAND","where":"3/4 <= x < 7/8","reason":"比較の対象から帯を外す。"}],"conventions":{"boundaries":"左閉右開、全体の右端だけ含む。","singularities":"なし"},"evidence_grade":"DIAGNOSTIC_ONLY","budget":6,"limits":"なし","package_version":"0.3.2","backend":"arb","python_flint_version":"0.9.0","flint_version":"3.6.0","precision_bits":128}
```

| Key | Required value |
|---|---|
| `type`, `format` | The string `header` and the format string from the version table, respectively |
| `problem` | `name` and `formula` are text fields giving the name and formula. `axes` is an array of d distinct axis names, each a text field, in box order. `probes` is a nonempty array of expressions for replay under §7. |
| `domain` | The box in §2 before any exclusions |
| `claim` | A text field stating the intended claim and its subject. Distinguish intent from the region actually decided. |
| `excluded` | The string `"なし"` if there are no exclusions. Otherwise a nonempty array of objects with the three keys `code`, `where` and `reason`. The text field `where` specifies the condition including equality at boundaries. The text field `reason` explains the exclusion. Each `code` is a distinct ASCII string matching `X_[A-Z][A-Z0-9_]*` in full. Omission, an empty array and null are invalid. |
| `conventions` | The text fields `boundaries` and `singularities` state open/closed and shared-face conventions and the treatment of singularities. Write `"なし"` for no singularities. |
| `evidence_grade` | `DIAGNOSTIC_ONLY` in this version. Successful verification does not raise the grade. |
| `budget` | A positive integer limiting the total number of outer classifier calls for this ledger |
| `limits` | Required text field stating the inner call and depth limits and the unit to which they apply. If only one has a limit, explicitly mark the other as `なし`. If neither has a limit, write `"なし"`. An example is `"At most 1000 position tests per load cell and a maximum depth of 20 with the root at depth 0."` |
| `package_version` | The matching package version string in the version table |
| `backend` | Actual backend, either the primary `"arb"` or the standard-library fallback `"stdlib"`. It stays fixed throughout the ledger. `"auto"` is invalid here. |
| `python_flint_version` | For `arb`, the string `"0.9.0"` from `flint.__version__`. For `stdlib`, JSON null. |
| `flint_version` | For `arb`, the nonempty string returned unchanged by `flint.__FLINT_VERSION__`. Section 8 uses `"3.6.0"` as an example. For `stdlib`, JSON null. |
| `precision_bits` | Integer p ≥ 2, default 128. For `arb`, the Arb working precision. For `stdlib`, the number of binary fractional bits on the grid used to enclose irrational results of `sqrtp`, `exp`, `logp`, `sin`, `cos` and `atan`. See §7. |

Both version keys are mandatory even for `stdlib`. The string `"null"` is invalid. Do not start if an Arb version cannot be obtained or the backend and version fields are inconsistent. Validate every field and write the fixed header before calculation. In particular, never implicitly fill in `claim`, `excluded`, `conventions` or `limits`. Missing fields, wrong types, version mismatches and invalid expressions must stop execution before the first classifier call. Do not add exclusions during calculation. The mathematical adequacy of the text requires separate review.

## 4. Leaves and reason codes

Here `path` is the path from the root of the binary tree, `box` is checked against the reconstructed box, `calls` counts classifications at this terminal box and `observed` stores the interval records of §7.

```json
{"type":"leaf","path":[[0,0]],"box":[["0","1/2"]],"decision":"DECIDED","label":"roots=1","reason_code":"ANSWER","calls":1,"observed":[["-3/8","1/8"]]}
```

The `type` must be `leaf`. Allow only the combinations below. Here null means JSON null.

| `decision` | `label` | `reason_code` | `calls` |
|---|---|---|---:|
| `DECIDED` | A text field giving the answer | `ANSWER` | 1 |
| `NO_SOLUTION` | null | `NO_SOLUTION` | 1 |
| `EXCLUDED` | null | One declared code beginning with `X_` | 1 |
| `UNDECIDED` | null | One code below other than `BUDGET` | 1 |
| `UNDECIDED` | null | `BUDGET` | 0 |

`SPLIT` is allowed only at internal nodes and never written as a leaf. Treat `label` as an opaque string. When reporting a count, use `roots=k` for positive k in decimal without leading zeros and `NO_SOLUTION` for zero. Do not move a leaf between categories based on label contents.

| Undecided code | Meaning |
|---|---|
| `BOUNDARY` | Could not separate an exclusion edge, membership boundary or possible change in count |
| `SINGULARITY` | Could not rule out contact with a singularity or bound the distance strictly away from zero |
| `SIGN` | Required strict sign or equality could not be established |
| `KRAWCZYK` | Sufficient conditions for a unique root or absence of roots were inconclusive |
| `OVERLAP` | Could not separate candidates or remove duplication |
| `DEPTH` | Reached the depth limit set by the problem |
| `INNER_LIMIT` | Reached the separately managed call limit for a subproblem |
| `INCOMPLETE` | Other required coverage or certificates are incomplete |
| `BUDGET` | The ledger's call limit prevented a visit. Only the search driver assigns this code. |

Record one immediate cause of stopping. Exceptions, corrupt inputs, unregistered exclusions and unknown codes are errors. Stop without converting them to undecided.

Apply an exclusion only if the whole box, under the boundary conventions, satisfies the declared condition. If several apply, choose the first declaration containing the whole box. Split a mixed box and mark it undecided if it cannot be separated. Because conditions are text, the verifier checks only registration and record consistency.

## 5. Independent verification of bisection, tiling and budget

1. The root path is `[]`. Each step `[axis,side]` has 0 ≤ axis < d, with side 0 for the lower child and 1 for the upper child. Form the midpoint `m = (lo + hi)/2` exactly over Q. Replace the upper endpoint by m in the lower child and the lower endpoint by m in the upper child. Leave every other axis unchanged. Every reconstructed endpoint must agree with `box` at every leaf.
2. Group paths by common prefixes to reconstruct one tree from the root. Each node is either a terminal node with exactly one leaf record or an internal node with both children on one split axis. Reject an empty body, duplicate paths, descendants of a leaf, different split axes at the same parent, missing siblings and extra root occurrences. The file order must equal depth-first leaf order with the lower child first.
3. The children then fill their parent with disjoint interiors. Include shared faces on both sides for safe interval enclosure. Shared faces have zero volume. Assign points and roots according to `conventions`. For closed load cells on both sides, each cell's claim must hold at the same shared boundary loads.
4. Visit nodes from the root in lower-first depth-first order. Each internal node consumes one call. A leaf consumes `calls` calls. With L leaves there are L−1 internal nodes. The total is `T = (L−1) + Σ calls`. Count common ancestors only once. Interval operations and subsequent verification consume no classification calls.
5. During verification, check the used count on entry to every node in the same order. Below the limit, consume one call and allow only an internal node or a leaf with `calls=1`. At the limit, allow only an `UNDECIDED / BUDGET / calls=0` terminal node. If the final call splits a node, retain both children in this form and retain every other unvisited box at its current size. Never subdivide an unvisited parent. If the final call completes all work, add no budget leaves.
6. Check both `T ≤ budget` and the volume identities in §6. Volume alone can hide a missing leaf offset by a duplicate of equal volume. Step 2 rejects such a ledger even if the sum is correct.

## 6. Summary in `CLAIMS.md`

The volume is `V(B) = ∏(hi − lo)`. Let D denote the domain and C, E and U the three categories. For each G, report leaf count `N_G`, leaf fraction `N_G/L`, volume `V_G = Σ V(B)` and volume fraction `V_G/V(D)`. Write four zeros for an empty category. Check the following identities exactly, with no floating point or tolerance.

- `N_C + N_E + N_U = L`
- `V_C + V_E + V_U = V(D)`
- `Σ N_G/L = 1` and `Σ V_G/V(D) = 1`
- The counts and volumes in each category's breakdown sum to the corresponding category totals.

Use the fixed template in §8 with the title from §3 for the recorded format. Match its headings, table order, delimiters, blank lines, indentation, spaces and final LF exactly. Substitute data as follows.

- Each indented line after the title starts with four ASCII spaces. `problem` and `formula` give the problem name and formula. Next write one line per axis in numerical order as `axis i = NAME [lo,hi]`. Use the decimal axis number i, the axis name NAME and unquoted rational endpoints from the header. State open/closed conventions on the conventions line.
- Copy `claim` and both conventions verbatim. Write one `excluded = なし` line if none are declared. Otherwise write `excluded CODE = WHERE ・ REASON` once per declaration in declaration order. Use the header's `evidence_grade`. Write `calls` as `T / budget`, immediately followed by `limits = TEXT` and `backend = NAME` on separate lines in that order, using unquoted header values. For `ledger_sha256`, use the 64 lowercase hexadecimal digits of SHA-256 over the original bytes of `ledger.jsonl`, including the final LF. Never hash a reserialization.
- The four table rows are `主張 claimed`, `除外 excluded`, `未決 undecided` and `全体 total`, in order, each with a single ASCII space between the two names. Print the leaf count in decimal and the other values as unquoted Q from §2. The total row contains `L, 1, V(D), 1`. Rounded percentages cannot replace these values.
- Include one breakdown line per combination that occurred. Use the same bilingual category name as in the table. After four ASCII spaces, print the category name, decision, reason code, leaf count, volume, volume fraction and label separated by single ASCII spaces. The label occupies the rest of the line. Use `-` for null. The denominator of the volume fraction is the volume of D. Group `DECIDED` by label, `NO_SOLUTION` as one group, `EXCLUDED` by code and `UNDECIDED` by reason.
- Order the groups as `DECIDED` (ascending Unicode code point sequence of label), `NO_SOLUTION`, `EXCLUDED` (declaration order), `UNDECIDED` (ascending ASCII code order). Omit combinations that did not occur. Merely declaring an exclusion does not add to the measured excluded volume.
- Rebuild the summary from only the header and leaves and compare it byte for byte with the distributed summary. The hash detects mismatched files. It provides neither a signature nor a guarantee of mathematical correctness.

## 7. Replaying selected leaves from the ledger alone

Record quantities for replay as an array of expressions in `problem.probes`. Their order is the order in `observed`. At least one expression must reference a box axis. In the problem definition, explain how the expressions relate to the measured quantities. Allow only finite nested arrays of the following forms. Never execute strings or import a module named by the ledger.

| Array | Enclosed quantity |
|---|---|
| `["axis",i]` | Axis i of the reconstructed box, with zero-based integer i |
| `["q",q]`, `["range",a,b]` | A rational point or closed rational interval with a ≤ b |
| `["neg",u]`, `["abs",u]`, `["sq",u]`, `["sqrtp",u]` | Negation, absolute value, square, square root on a nonnegative interval |
| `["exp",u]` | Exponential, formats 0.2 and 0.3 |
| `["logp",u]` | Natural logarithm, formats 0.2 and 0.3 |
| `["sin",u]`, `["cos",u]` | Sine and cosine in radians, format 0.3 only |
| `["atan",u]` | Principal arctangent in radians, format 0.3 only |
| `["add",u,v]`, `["sub",u,v]`, `["mul",u,v]`, `["div",u,v]` | Sum, difference, product, quotient |
| `["clip",u,v]`, `["hull",u,v]` | Intersection, smallest enclosing interval |

Here u and v are expressions. **Validate the entire tree before evaluation**, including the right child of an expression whose left child would return a state. In 0.1 and 0.2 reject `sin`, `cos` and `atan` at any depth and reject `"TRIG_RANGE"` in observations. In 0.1 also reject `exp` and `logp` at any depth and reject `"EXP_RANGE"` and `"LOG_DOMAIN"`. The remaining states, common to all three versions, are `"DIV_ZERO"`, `"SQRT_DOMAIN"` and `"EMPTY"`. Operations outside the table, including `log` and `tan`, are always invalid. Validate operation names, arity, types, axes, endpoints and endpoint order in the header. For `calls=1`, `observed` is an array of as many results as there are expressions. Each result is a pair of Q values `[lo,hi]` or a state string as defined below. Require `observed:null` exactly when `calls=0`. Never credit unvisited budget leaves with numerical evaluation.

### Reproducing the operations

Replay a selected leaf only at the recorded `backend` and `precision_bits`. For `arb`, `flint.__version__` and `flint.__FLINT_VERSION__` must also match the respective recorded version strings exactly. For `stdlib`, both version fields must be null and FLINT must not be used. Report any backend, version or precision mismatch or inability to reproduce the calculation. In these cases numerical verification cannot pass. Identical endpoints from another backend do not qualify. Tiling, budget and accounting can be checked independently.

**Endpoint construction.** Neither backend may pass through strings or binary64 during arithmetic. The terms “down” and “up” have the following meanings.

- With `arb`, compute endpoint values at working precision p and apply `lower()` for down or `upper()` for up exactly once. Retain two radius-zero Arb numbers. Convert an input Q by `arb(fmpq)`, taking the lower bound on the left and the upper bound on the right.
- With `stdlib`, keep Q endpoints. For all operations except `sqrtp`, `exp`, `logp`, `sin`, `cos` and `atan`, down and up use exact rational arithmetic. Never approximate because a denominator is large.
- For a nonnegative reduced fraction a/b with both a and b perfect squares, both square-root endpoints in `stdlib` are exactly `isqrt(a)/isqrt(b)`. Otherwise set `s = 2^p` and `k = isqrt(⌊a s² / b⌋)`. Use `k/s` for down and `(k+1)/s` for up. Use integer division for the floor and exact fractions elsewhere. The inequality `k² b ≤ a s² < (k+1)² b` guarantees containment. At p = 4, √2 gives [11/8,23/16] and √(1/9) gives [1/3,1/3].

**Exponential and natural logarithm (0.2 and 0.3).** First evaluate the child, propagating a state unchanged. Test its resulting endpoints [a,b], including any rounding from previous operations.

- `exp` gives `"EXP_RANGE"` if a < −1024 or b > 1024. Both limits themselves are allowed. Otherwise use [down(exp(a)), up(exp(b))].
- `logp` gives `"LOG_DOMAIN"` if a ≤ 0. Otherwise use [down(ln(a)), up(ln(b))]. Never clip a nonpositive input.
- On `arb`, evaluate `v.exp()` or `v.log()` at working precision p on each radius-zero endpoint v. Apply `lower()` to the left result and `upper()` to the right result exactly once. Do not take a second bound or clamp.
- On `stdlib`, exp(0) is exactly 1 and ln(1) exactly 0 in both directions. For each other admissible rational endpoint q let f be exp or ln, s = 2^p and k = ⌊s f(q)⌋. Use k/s for down and (k+1)/s for up. This is a mathematical floor, also for negative values. The scaled value is irrational by Lindemann's theorem. A verifier may refine rigorous bounds until this floor is unique. The resulting rational endpoints must agree exactly. A very small positive exponential can have lower bound 0.
- For example, at p = 4 on `stdlib`, `["exp",["range","-1","1"]]` gives `["5/16","11/4"]` and `["logp",["range","1/2","2"]]` gives `["-3/4","3/4"]`.
- At p = 4, `["logp",["exp",["q","-1024"]]]` gives `"LOG_DOMAIN"` only on `stdlib`, where the inner interval starts at 0. On `arb` the inner interval stays positive and the result is a finite interval (`["-1280","-832"]` with FLINT 3.6.0). Replacing −1024 by −1025 propagates `"EXP_RANGE"` on both backends.

**Angles in radians (0.3 only).** Propagate a child state unchanged. Use the child's actual interval [a,b] after all previous rounding. For `sin` and `cos`, a < −1024 or b > 1024 gives `"TRIG_RANGE"`. The two limits are inclusive. The principal `atan` accepts all finite inputs and has values between −π/2 and π/2.

For a rational endpoint q, write d(q) and u(q) for down and up for the operation in question.

- On `arb`, apply `v.sin()`, `v.cos()` or `v.atan()` at p bits to the radius-zero endpoint v. Take `lower()` for d and `upper()` for u exactly once in each required direction. Never round again or clamp an endpoint image to [−1,1].
- On `stdlib`, sin(0) = atan(0) = 0 and cos(0) = 1 exactly in both directions. For every other allowed rational q, let s = 2^p and k = ⌊s f(q)⌋. Use d(q) = k/s and u(q) = (k+1)/s. For nonzero rational q, sin(q) and cos(q) are irrational by Lindemann's theorem. A rational nonzero atan(q) would contradict Lambert's theorem on the tangent of a nonzero rational. Refine rigorous bounds until the floor is unique, including for negative values.

A point input gives [d(a),u(a)]. For a < b, use the following rules. Each extremum replaces only its own bound.

| Function | Lower endpoint | Upper endpoint |
|---|---|---|
| `atan` | d(a) | u(b) |
| `sin` | −1 if [a,b] contains −π/2 + 2kπ for some integer k, else min(d(a),d(b)) | 1 if it contains π/2 + 2kπ, else max(u(a),u(b)) |
| `cos` | −1 if [a,b] contains π + 2kπ, else min(d(a),d(b)) | 1 if it contains 2kπ, else max(u(a),u(b)) |

**Critical points on both backends.** Use the exact rational values of a and b, including for radius-zero Arb endpoints. The integers j with a ≤ jπ/2 ≤ b run from −⌊−2a/π⌋ to ⌊2b/π⌋ inclusive. A sine minimum and maximum have residues 3 and 1 modulo 4, respectively. A cosine minimum and maximum have residues 2 and 0. A residue r occurs if the first index plus the least nonnegative remainder of (r − first) modulo 4 is at most the last index. At an endpoint q = 0 the floor is exactly 0. In particular a ≤ 0 ≤ b includes the cosine maximum at 0 even at a shared boundary. For q ≠ 0 refine a rigorous enclosure of π until the floor of 2q/π is determined. No nonzero multiple of π/2 equals a rational. A fixed approximation of π or a floating-point comparison cannot decide containment.

An independent implementation can bound π by 16 atan(1/5) − 4 atan(1/239), bounding each alternating series by successive partial sums. If 0 < L < Sπ < H with integer bounds and q = n/d > 0, the floor is determined when `(2*n*S) // (d*H)` and `(2*n*S - 1) // (d*L)` agree. The subtraction uses the strict upper bound on the ratio. For −q the floor is the negative of this integer minus one. The precision needed for this test is independent of p.

**Common order of operations**

- For addition, round the sum of left endpoints down and the sum of right endpoints up. For subtraction, round left minus the other right down and right minus the other left up. For products and quotients, evaluate all four endpoint combinations individually. Use the minimum of the lower bounds and the maximum of the upper bounds. Division by an interval containing zero gives `"DIV_ZERO"`.
- Negate both endpoints exactly and exchange them. Absolute value uses the minimum and maximum of the endpoint magnitudes with an exact lower bound of 0 when the input contains 0. Square this absolute-value interval by multiplying each endpoint by itself, rounding down on the left and up on the right and clamping the lower bound to at least 0. For square root, a negative lower endpoint gives `"SQRT_DOMAIN"`. Otherwise use the lower bound of the left square root and upper bound of the right square root, clamping the lower bound to at least 0.
- For `clip`, take the greater left endpoint and lesser right endpoint. Only reversed endpoints give `"EMPTY"`. Keep a single point of contact. For `hull`, take the lesser left endpoint and greater right endpoint. Comparisons and endpoint selection add no rounding.
- If any child returns a state string, propagate the first state from left to right. Other nonfinite values or arithmetic failures are errors. Convert final endpoints of each expression exactly to Q. State strings provide no evidence of a zero or of absence of solutions.
- Number the first leaf of the body 0. Recompute in the same order and require exact agreement of every endpoint or state. Report state matches separately from finite interval matches. Report `NOT_EVALUATED` for unvisited leaves. If the versions or precision cannot be reproduced, replay cannot pass.

**Exponential and logarithm replay examples (0.2 and 0.3).** Take a single axis x = [1/2,2] at p = 32. The table gives the exact observed pairs for the first two probes and illustrates why nested operations must use the rounded child. The Arb examples use python-flint 0.9.0 and FLINT 3.6.0.

| Probe | `arb` | `stdlib` |
|---|---|---|
| `["exp",["axis",0]]` | `["1770300983/1073741824","495871161/67108864"]` | `["7081203937/4294967296","15867877147/2147483648"]` |
| `["logp",["axis",0]]` | `["-2977044473/4294967296","2977044473/4294967296"]` | `["-372130559/536870912","372130559/536870912"]` |
| `["logp",["exp",["axis",0]]]` | `["2147483643/4294967296","1073741825/536870912"]` | `["2147483647/4294967296","8589934593/4294967296"]` |
| `["exp",["logp",["axis",0]]]` | `["1073741823/2147483648","1073741825/536870912"]` | `["2147483647/4294967296","8589934593/4294967296"]` |

**Angle replay examples (0.3).** Use axis 0 = [1,2], containing π/2. The constant interval [3,4] contains π. The Arb columns use python-flint 0.9.0 and FLINT 3.6.0. Use the indicated p for every child as well as the enclosing operation.

| p | Probe | `arb` | `stdlib` |
|---:|---|---|---|
| 4 | `["sin",["axis",0]]` | `["11/16","1"]` | `["13/16","1"]` |
| 4 | `["cos",["range","3","4"]]` | `["-1","-1/2"]` | `["-1","-5/8"]` |
| 4 | `["atan",["axis",0]]` | `["3/4","5/4"]` | `["3/4","9/8"]` |
| 4 | `["cos",["axis",0]]` | `["-15/32","5/8"]` | `["-7/16","9/16"]` |
| 4 | `["sin",["range","3","4"]]` | `["-7/8","11/64"]` | `["-13/16","3/16"]` |
| 4 | `["atan",["sin",["axis",0]]]` | `["15/32","7/8"]` | `["5/8","13/16"]` |
| 32 | `["sin",["axis",0]]` | `["1807045179/2147483648","1"]` | `["451761295/536870912","1"]` |
| 32 | `["cos",["range","3","4"]]` | `["-1","-701844493/1073741824"]` | `["-1","-1403688987/2147483648"]` |
| 32 | `["atan",["axis",0]]` | `["3373259425/4294967296","2377583769/2147483648"]` | `["1686629713/2147483648","4755167535/4294967296"]` |
| 32 | `["cos",["axis",0]]` | `["-893668527/2147483648","2320580735/4294967296"]` | `["-893668527/2147483648","1160290367/2147483648"]` |
| 32 | `["sin",["range","3","4"]]` | `["-203152623/268435456","2424423279/17179869184"]` | `["-3250441967/4294967296","151526455/1073741824"]` |
| 32 | `["atan",["sin",["axis",0]]]` | `["3004422581/4294967296","3373259427/4294967296"]` | `["3004422585/4294967296","3373259427/4294967296"]` |

At p = 4 the Arb result of `["sin",["range","1","3/2"]]` is `["11/16","9/8"]`. No point in this interval has sine 1, so retain the outward upper endpoint even though it exceeds 1. Extending the right endpoint to 2 includes π/2 and sets the upper bound to exactly 1 as in the table.

At both precisions and on both backends, `["sin",["q","2048"]]` and `["atan",["cos",["q","-2048"]]]` give `"TRIG_RANGE"`. In contrast, `["cos",["exp",["q","2048"]]]` gives `"EXP_RANGE"`. For `add` with `sin(2048)` on the left and `logp(0)` on the right, the result is `"TRIG_RANGE"`. Reversing the children gives `"LOG_DOMAIN"`.

**Scope of verification.** Tiling, budget and totals can be checked with rational arithmetic alone. `INTERVAL_MATCH` means the recomputed interval for a registered expression matches the recorded interval. Replay does not rerun the classifier. If two leaves exchange decisions without changing the totals or breakdown, updating the ledger hash in `CLAIMS.md` can make the edited pair pass replay of every leaf. To detect such edits, compare the SHA-256 of `ledger.jsonl` with the digest published independently for that run, for example on Zenodo. Check the derivation of a count and the truth of exclusions separately. Report checks of totals separately from the replay selection and its results.

## 8. Complete example

Consider the zero of a linear function. Of six calls, three split internal nodes and three visit terminal leaves. The rightmost box remains unvisited. Together leaves 0 and 1 have leaf fraction 1/2 and volume fraction 3/4.

**ledger.jsonl**

```jsonl
{"type":"header","format":"geoenclosure/0.3","problem":{"name":"一次式の零","axes":["x"],"formula":"F(x) = x - 3/8","probes":[["sub",["axis",0],["q","3/8"]]]},"domain":[["0","1"]],"claim":"対象とする各区間で F の零の個数を数える。","excluded":[{"code":"X_BAND","where":"3/4 <= x < 7/8","reason":"比較の対象から帯を外す。"}],"conventions":{"boundaries":"左閉右開、全体の右端だけ含む。","singularities":"なし"},"evidence_grade":"DIAGNOSTIC_ONLY","budget":6,"limits":"なし","package_version":"0.3.2","backend":"arb","python_flint_version":"0.9.0","flint_version":"3.6.0","precision_bits":128}
{"type":"leaf","path":[[0,0]],"box":[["0","1/2"]],"decision":"DECIDED","label":"roots=1","reason_code":"ANSWER","calls":1,"observed":[["-3/8","1/8"]]}
{"type":"leaf","path":[[0,1],[0,0]],"box":[["1/2","3/4"]],"decision":"NO_SOLUTION","label":null,"reason_code":"NO_SOLUTION","calls":1,"observed":[["1/8","3/8"]]}
{"type":"leaf","path":[[0,1],[0,1],[0,0]],"box":[["3/4","7/8"]],"decision":"EXCLUDED","label":null,"reason_code":"X_BAND","calls":1,"observed":[["3/8","1/2"]]}
{"type":"leaf","path":[[0,1],[0,1],[0,1]],"box":[["7/8","1"]],"decision":"UNDECIDED","label":null,"reason_code":"BUDGET","calls":0,"observed":null}
```

**CLAIMS.md**

```markdown
# GeoEnclosure 0.3

    problem = 一次式の零
    formula = F(x) = x - 3/8
    axis 0 = x [0,1]
    claim = 対象とする各区間で F の零の個数を数える。
    boundaries = 左閉右開、全体の右端だけ含む。
    singularities = なし
    excluded X_BAND = 3/4 <= x < 7/8 ・ 比較の対象から帯を外す。
    evidence_grade = DIAGNOSTIC_ONLY
    calls = 6 / 6
    limits = なし
    backend = arb
    ledger_sha256 = cf68da97b1bd4d32691b5064940ab5ce2420604f2d8dda3d41e54981f9f2c52c

| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |
|---|---:|---:|---:|---:|
| 主張 claimed | 2 | 1/2 | 3/4 | 3/4 |
| 除外 excluded | 1 | 1/4 | 1/8 | 1/8 |
| 未決 undecided | 1 | 1/4 | 1/8 | 1/8 |
| 全体 total | 4 | 1 | 1 | 1 |

## 内訳

    主張 claimed DECIDED ANSWER 1 1/2 1/2 roots=1
    主張 claimed NO_SOLUTION NO_SOLUTION 1 1/4 1/4 -
    除外 excluded EXCLUDED X_BAND 1 1/8 1/8 -
    未決 undecided UNDECIDED BUDGET 1 1/8 1/8 -
```

**Separate standard-library example.** Replace only `"backend":"arb","python_flint_version":"0.9.0","flint_version":"3.6.0"` in the JSONL header above by `"backend":"stdlib","python_flint_version":null,"flint_version":null`. Since this example uses only subtraction of dyadic rationals, the four leaf lines are unchanged. The two affected summary lines contain `backend = stdlib` and `ledger_sha256 = 09613510797ce01a1c8b723866fc0a2abce118f140cbc0602eb68c89863ad488`. Verify each ledger on its own backend.

**Legacy test vectors.** For either backend set the format and package version to the matching pair in §3. With package 0.3.0 or 0.3.1 the format and title remain unchanged. Keep the four leaf lines identical. In the summary change the title and ledger hash to those of the selected version.

| Backend | SHA-256 of 0.3 with package 0.3.1 |
|---|---|
| `arb` | `1d489abd357e146db94f6a3d9c2cafb250608f8177f1c311d96ab29ac9340b41` |
| `stdlib` | `f08523991a5e3cabb1a470fd8c36e60b70b4158eaf3a089b5eef3eb4532230b9` |

| Backend | SHA-256 of 0.3 with package 0.3.0 |
|---|---|
| `arb` | `93c9ce5e0a123cf85185873d1db556440ef0cfeac4955d3daa980dcbca01ded3` |
| `stdlib` | `c32b7550674599607952023abdad01442daac2a960ca8cc532c4ac55e080e07a` |

| Backend | SHA-256 of 0.2 `ledger.jsonl` |
|---|---|
| `arb` | `1957d002a21f035ac1235536529b439777655edfa3f6f3b08b170db33f9aab07` |
| `stdlib` | `7cabed49037eca614688dadf5e3c53bd22e4f96075651e44276d651d10ba07f8` |

| Backend | SHA-256 of 0.1 `ledger.jsonl` |
|---|---|
| `arb` | `15dbf4e79d18ab7188799d258e6d4a3eb10ba6e5adf6b4d20ecf4d0d6c5140e5` |
| `stdlib` | `8f22229c256e72475b633cbb6113fac52807f2ba7dab40526b7eb8a13dca1461` |

An independent verifier must distinguish the following counterexamples. They remain invalid after recomputing the hash.

| Modification | Reason to reject |
|---|---|
| Pair `geoenclosure/0.1` with `0.2.0` or the 0.2 title | The identifiers in §3 must agree |
| Wrap an axis in `exp` or `logp` in a 0.1 probe | Reject before replay even for an unvisited leaf |
| Use `"LOG_DOMAIN"` or `"EXP_RANGE"` in a 0.1 leaf | These states first appear in 0.2 |
| Nest `sin`, `cos` or `atan` in any 0.1 or 0.2 probe, even after a failing left child | Reject the header before replay |
| Put `"TRIG_RANGE"` in a 0.1 or 0.2 leaf | This state first appears in 0.3 |
| Use a 0.3 title or package version in 0.2 | The identifiers in §3 must agree |
| Replace the final digit of `"precision_bits":128` with fullwidth ８ | JSON integer digits must all be ASCII |
| Delete `excluded` or set it to an empty array | No valid prior declaration |
| Delete `limits` or set it to an empty string | Even an absence of inner limits requires `"なし"` |
| Change `backend` to `"stdlib"` while retaining FLINT version strings | Both versions must be null |
| Replace `X_BAND` by undeclared `X_OTHER` only in a leaf | No prior declaration of that exclusion |
| Replace leaf 3 with a copy of leaf 2 | The volume sum agrees but one path is duplicated and another is missing |
| Change `calls` on leaf 3 to 1 | The budget and reason no longer agree |
| Subtract `NO_SOLUTION` from claimed and add it to excluded | The three categories still sum correctly but disagree with recomputation from decisions |
| Change only the upper endpoint of the observation on leaf 1 to `"1/2"` | Tiling alone cannot detect this. Replaying leaf 1 detects the mismatch. |

If only the `CLAIMS.md` title disagrees with the ledger format, `check.verify` rejects the pair with the general message `CLAIMS.md: summary or ledger SHA-256 mismatch`.

## 9. Format 0.4 (package 0.5.0)

Format 0.4 keeps every rule of §§1–8 and adds the following. It exists because the decision of a leaf often rests on a quantity that depends on the leaf, such as a window holding the root of an equation, which an expression of the box axes alone cannot record. Experiments 6-3 and 6-4 met this: their ledgers could replay the axis quantities but not the decisions.

**Header.** `problem` has two more required keys.
- `witnesses`: the string `"なし"` or a nonempty array of objects with the keys `name` and `meaning`, both text fields. Names are distinct. Witness k is the k-th entry, numbered from 0.
- `rules`: the string `"なし"` or a nonempty array of objects with the keys `decision`, `label` and `require`. `decision` is `"DECIDED"` with a text-field `label`, or `"NO_SOLUTION"` with `label` null. `require` is a nonempty array of pairs `[i, "POS"]` or `[i, "NEG"]` with i a probe index. No two rules share the same decision and label.

A format 0.3 header has neither key. Declaring witnesses or rules requires format 0.4.

**Leaves.** Every leaf has two more required keys.
- `witness`: for `calls=1`, an array with one entry per declared witness (empty if none), each a pair `[lo,hi]` of Q with lo ≤ hi or null when the classifier did not find that witness; for `calls=0`, null. A witness is data supplied by the classifier. The verifier never recomputes it.
- `note`: for `calls=1`, a text field or null; for `calls=0`, null. It explains the leaf, for example which lemma stopped. It never changes a decision, a category or a total.

**Probe operations (format 0.4 only).** Reject them in formats 0.1–0.3 at any depth.

| Array | Enclosed quantity |
|---|---|
| `["wit",k]` | Witness k of this leaf as a closed interval, converted like `["range",lo,hi]`. A null witness gives the state `"NO_WITNESS"`. On `arb` a witness endpoint not exact at precision p is rounded outward, so `lo`, `hi` and `mid` below act on the converted endpoints, not on the recorded rationals; on `stdlib` they agree |
| `["lo",u]`, `["hi",u]` | The lower or upper endpoint of u's interval as a point, converted like `["q",…]` from the exact rational endpoint |
| `["mid",u]` | The exact rational midpoint of u's endpoints as a point, converted like `["q",…]` |
| `["powi",u,n]` | uⁿ for a JSON integer 0 ≤ n ≤ 1024: n = 0 gives [1,1]; odd n gives [down(aⁿ), up(bⁿ)]; even n applies the same rule to the absolute-value interval of u and clamps the lower end to at least 0 |
| `["horner",x,c0,c1,…,cn]` | c0 + c1·x + … + cn·xⁿ by Horner's rule with at least one coefficient: start from cn, then repeatedly multiply by x and add the next lower coefficient, each step under the common order of operations |

States propagate from left to right as in §7; for `horner` the variable comes first, then the coefficients in order. The states of format 0.4 are those of format 0.3 and `"NO_WITNESS"`. At least one expression must still refer to a box axis.

**Rules.** For every leaf with `calls=1` whose decision and label match a rule, each pair `[i, s]` requires the recorded observation i to be an interval with lower endpoint > 0 for `"POS"` or upper endpoint < 0 for `"NEG"`. A state fails. Check rules on the recorded observations during every verification, with or without replay. Replay then shows that the recorded observations are the real values on the recorded box and witnesses. Together they show that each claimed leaf covered by a rule satisfies the declared sign conditions. Whether those conditions suffice for the decision is problem-specific mathematics and is reviewed separately. A leaf matched by no rule is checked as in format 0.3. A verifier should report how many visited claimed leaves no rule covers, so that a reader can see whether every claim was ruled.

**Summary.** `CLAIMS.md` follows §§6 and 8 with the title `# GeoEnclosure 0.4`. Witnesses, rules and notes do not appear in it.

**Example (illustrative bytes).** The linear zero of §8 with one witness, the window that holds the root. The header's `problem` becomes:

```json
{"name":"一次式の零（証人つき）","axes":["x"],"formula":"F(x) = x - 3/8","probes":[["sub",["axis",0],["q","3/8"]],["sub",["lo",["wit",0]],["q","3/8"]],["sub",["hi",["wit",0]],["q","3/8"]]],"witnesses":[{"name":"root_window","meaning":"F の根を含む区間"}],"rules":[{"decision":"DECIDED","label":"roots=1","require":[[1,"NEG"],[2,"POS"]]},{"decision":"NO_SOLUTION","label":null,"require":[[0,"POS"]]}]}
```

The first two leaves become:

```jsonl
{"type":"leaf","path":[[0,0]],"box":[["0","1/2"]],"decision":"DECIDED","label":"roots=1","reason_code":"ANSWER","calls":1,"observed":[["-3/8","1/8"],["-3/8","-3/8"],["1/8","1/8"]],"witness":[["0","1/2"]],"note":"根の窓は区画そのもの"}
{"type":"leaf","path":[[0,1],[0,0]],"box":[["1/2","3/4"]],"decision":"NO_SOLUTION","label":null,"reason_code":"NO_SOLUTION","calls":1,"observed":[["1/8","3/8"],"NO_WITNESS","NO_WITNESS"],"witness":[null],"note":"F は正"}
```

The rule for `roots=1` reads observations 1 and 2: F is negative at the lower end of the window and positive at the upper end. Together with a sign of F′ on the window, which a third rule could require, that is the certificate of exactly one root inside. The self-test `test_format_04` builds a ledger of this form, with three more probes, on the selected backend and checks it, including a tampered observation that breaks a rule.

## 10. Format 0.5 (package 0.6.0)

Format 0.5 keeps every rule of §§1–9 and adds the following. It exists because format 0.4 rules support local facts only: a rule can show that each root window holds a root, but not that no root lies outside the windows, so a count "exactly n" was decided inside the classifier and not in the ledger (experiment 6-5, fix log 20). Format 0.5 lets a leaf record a **cover**: a chain of pieces that spans the whole range of a declared scan, each piece checkable from the ledger alone.

**Header.** The header has one more required key, and `problem` has one more.
- `undecided_codes` (header): the string `"なし"` or a nonempty array of objects with the keys `code` and `meaning`. A code matches `U_[A-Z][A-Z0-9_]*`; `meaning` is a text field; codes are distinct. An `UNDECIDED` leaf may use a declared code as its `reason_code`, besides those of §4 (fix log 23).
- `scans` (problem): the string `"なし"` or a nonempty array of scan objects with the keys `name`, `meaning`, `function`, `derivative`, `start`, `end`, `tests`, `roots`, `admit` and `ends`:
  - `name`, `meaning`: text fields; names are distinct.
  - `function`: an expression that may use `["var"]`, the scanned variable, besides axes and witnesses. `derivative`: such an expression, or `"なし"`. The verifier does not check that `derivative` is the derivative of `function`; it is the maker's declaration, reviewed with the mathematics.
  - `start`: `"0+"` (the open end 0) or an expression without `var`. `end`: `"oo"` or an expression without `var`.
  - `tests`: `"なし"` or a nonempty array of objects with the keys `expression` (with `var`), `meaning` and `excludes` (`"POS"` or `"NEG"`). The strict sign `excludes` of a test on a piece states that no root in that piece is counted, for the reason the meaning gives (for example that the piece lies outside the counted domain). Only that sign may mark a TEST piece.
  - `roots`: an array of distinct witness indices that may serve as root windows of this scan.
  - `admit`: `"なし"` or a nonempty array of pairs `[t, s]`: every root window must give test t the strict sign s, which must be the sign opposite to test t's `excludes`.
  - `ends`: `"なし"` or an object with the keys `coefficients` (a nonempty array of expressions without `var`, lowest degree first) and `meaning`: a polynomial in the variable whose sign stands for the function near 0 and towards infinity.
- A rule (§9) has one more required key, `counts`: `"なし"` or a nonempty array of pairs `[scan, n]` with distinct scan indices. An entry of `require` may also be `["ANY", [[i, s], [j, t], …]]` with at least two pairs: it holds when at least one pair holds. A rule may have an empty `require` when `counts` is not `"なし"`. When a rule has `counts`, every witness that a counted scan's `function`, `derivative`, `start`, `end`, `tests` or `ends` refers to must also be referred to by a plain (not `ANY`) requirement of the rule; otherwise the ledger is rejected. Root windows (`roots`) need no such requirement, since each ROOT piece equals its witness. Without this, an unpinned witness would let each leaf choose its own counted range (found by the second outside review of 0.6.0: a start at the end of a horizon window recorded where there is no horizon passed replay with one light ring where there are two).

Formats 0.1–0.4 have none of these. Declaring scans, undecided codes, `ANY` or `counts` requires format 0.5.

**Leaves.** Every leaf has one more required key, `cover`: null, or (only for a claimed leaf with `calls=1`) an array with one entry per declared scan, each null or a nonempty array of pieces. Rationals are Q strings (§2); s is `"POS"` or `"NEG"`.

| Piece | Spans | Holds when |
|---|---|---|
| `["SIGN", lo, hi, s]` | [lo, hi] | the function, with var = [lo, hi], has the strict sign s |
| `["MONO", lo, hi, s, cuts]` | [lo, hi] | the derivative has one common strict sign on every piece between lo, the cuts and hi, and the function has the strict sign s at the point lo and at the point hi |
| `["ROOT", lo, hi, k, cuts]` | [lo, hi] | witness k is exactly [lo, hi] and k is in `roots`; lo ≥ the upper endpoint of `start` (0 for `"0+"`) and hi ≤ the lower endpoint of `end` (no bound for `"oo"`), so the window lies in the counted range for every parameter point; the derivative has one common strict sign σ on every piece between the cuts; the function is strictly negative at lo and positive at hi if σ is POS (the reverse if NEG); every `admit` pair holds with var = [lo, hi] |
| `["TEST", lo, hi, t, s]` | [lo, hi] | s is test t's `excludes`, and test t has the strict sign s |
| `["NEAR_ZERO", eps, s]` | (0, eps] | the `ends` polynomial, coefficients enclosed on the box, passes the near-zero lemma below with sign s |
| `["TAIL", X, s]` | [X, ∞) | the `ends` polynomial passes the tail lemma below with sign s |

Every check is made on the leaf's box with its recorded witnesses, as in §7, with var the stated interval or point. Cuts increase strictly inside (lo, hi). A SIGN or MONO piece holds no root of the function; a ROOT piece holds exactly one simple root (strict monotonicity and opposite end signs); a TEST piece holds none that is counted, by the test's declared meaning.

**Structure (checked on every verification, without arithmetic).** A TEST piece's sign must be its test's `excludes`. Within one scan's cover: each piece has the shape above; lo < hi, eps > 0, X > 0; consecutive pieces meet exactly (hi of one is lo of the next; NEAR_ZERO ends at eps, TAIL starts at X); NEAR_ZERO only first and TAIL only last; NEAR_ZERO needs `start = "0+"` (its lemma gives the sign on (0, eps] only, so with a closed start the point 0 would go unchecked: found by the third outside review of 0.6.0, where x on [0, 1] passed with no root); with `start = "0+"` the cover starts at 0; with `end = "oo"` it ends with TAIL, and TAIL needs `end = "oo"`; NEAR_ZERO and TAIL need `ends`; MONO and ROOT need a derivative; a witness serves at most one ROOT piece in the leaf and equals it exactly. A rule's `counts` pair `[scan, n]` requires that cover to be present and to hold exactly n ROOT pieces.

**Arithmetic (checked on replay, and by the writer before each leaf is written).** Every piece holds as in the table. With a `start` expression, the cover's first end is ≤ the lower endpoint of `start` enclosed on the box; with an `end` expression, its last end is ≥ the upper endpoint of `end`. The endpoints of `start` and `end` are those of their enclosures on the box with the leaf's witnesses. When `start` or `end` is a constant `["q",r]` or `["lo"|"hi"|"mid",["wit",k]]`, compare with its exact rational value instead (r, or the end or midpoint of the recorded witness): on `arb` its conversion rounds a non-dyadic value outward, and a cover that starts or ends exactly there must not fail. A state fails any check.

**Lemmas.** For coefficients c₀ … cₙ enclosed as intervals: near zero, let m be the first index whose coefficient has a strict sign s; every lower coefficient must have the weak sign s, and inf|c_m| > Σ_{k>m} sup|c_k| eps^{k−m}; then the polynomial has the sign s on (0, eps]. Tail: the leading coefficient has a strict sign s and inf|cₙ| > Σ_{k<n} sup|c_k| X^{k−n}; then the sign s holds on [X, ∞). Exact rationals only (as `poly.near_zero` and `poly.tail`).

**What a cover shows.** For a leaf whose rule has `counts`, the cover shows from the ledger alone that, for every parameter point of the box, the scanned range from `start` to `end` holds exactly n simple roots of the function in the root windows, each window inside the range, and none elsewhere outside the TEST pieces. Pieces are closed and neighbours share an end, where the function (or, for TEST, the test) has a strict sign, so no root sits between two pieces. What remains outside the ledger is the meaning of the declarations: that `function` and `derivative` are the intended quantity and its derivative, that `start` and `end` bound the counted range, that every witness a scan refers to is pinned to its meaning by the rule's requirements that name it (the verifier checks only that they name it), that a test's `excludes` sign really means "not counted" and the `ends` polynomial has the function's sign near 0 and ∞, and, wherever `clip_ok` is used, that its two sides enclose the same quantity. A reviewer reads those once, in the header. A scan with `tests` should also declare `admit`, so that no root window lies where a test excludes it; without `admit` a ROOT piece is counted whatever the tests give on it.

**Probe operations (format 0.5 only).** Reject them in formats 0.1–0.4 at any depth.

| Array | Enclosed quantity |
|---|---|
| `["poly_mv",x,c0,…,cn]` | The same polynomial as `horner`, enclosed as `poly.enclose` does. Let [a, b] be the stored endpoints of x's interval (on `arb` after outward conversion). If a = b or n = 0: Horner's rule as for `horner`. Otherwise H = Horner's rule on x; m = (a + b)/2 exactly, converted like `["q", m]`; the derivative's coefficients d_{k−1} = k·c_k, each the product of the point k (converted like `["q", k]`) and c_k; M = horner(c, m) + horner(d, x)·(x − m), with interval addition, multiplication and subtraction as in §7; the result is H ∩ M, or the state `"EMPTY"` if they do not meet |
| `["clip_ok",u,v]` | Two enclosures of one quantity: their intersection when both are intervals (`"EMPTY"` if disjoint); the other one when exactly one is a state; u's state when both are |
| `["split",n,e]` | For an integer 2 ≤ n ≤ 8 with n^d ≤ 512 (d the number of axes): e enclosed on each of n^d sub-boxes, and their hull. For each axis, let [a, b] be the stored endpoints of that axis's interval (on `arb`, the outward conversion of the box's rational bounds); the k-th part (k = 0 … n−1) is [a + k(b − a)/n, a + (k+1)(b − a)/n] computed exactly (the last part ends at b), converted like `["range",…]`. Sub-boxes run with axis 0 slowest. Witnesses and var are not cut. The first state in that order is the result. A `split` cannot contain another `split` |
| `["var"]` | The scanned variable. Only inside scan expressions |

No new state. `clip` keeps its meaning (§7): a state on either side is the result. `clip_ok` is sound only when both sides enclose the same quantity, which is the maker's declaration.

**Reporting.** A verifier should report, besides the count of unruled claims (§9): the claimed leaves covered by a rule that refers to at least one witness or has counts, those covered by a rule that refers to none (such a rule checks nothing found for the leaf, for example `w + 1 > 0`), and the replayed leaves whose cover was recomputed. `check.verify` reports them as `ruled_with_witness`, `ruled_without_witness` and `covered`; format 0.4 ledgers get the first two as well. A rule counts as with witness when it has `counts`, or one of its plain requirements refers to a witness, or every member of one of its `ANY` requirements does.

**Summary.** `CLAIMS.md` follows §§6, 8 and 9 with the title `# GeoEnclosure 0.5`. After the `excluded` lines comes `undecided_codes = なし` or one line `undecided U_… = meaning` per declared code. Declared codes sort after exclusions in the breakdown order. Scans and covers do not appear in it.

**Example.** The self-test `test_format_05_cover` counts Kerr's equatorial light rings, r(r − 3)² = 4a², on r ∈ [1, 8] for a ∈ [1/4, 1/2] with one scan whose function is `["poly_mv",["var"],-4a²,9,-6,1]`, two root witnesses, and the rule `{"decision":"DECIDED","label":"rings=2","require":[[1,"POS"]],"counts":[[0,2]]}`. Its cover is a chain of SIGN, MONO and ROOT pieces from 1 to 8 with two ROOT pieces. `test_format_05_cover_rejects` and `test_format_05_ends` show the pieces that fail: a gap, a short end, a wrong sign, a root hidden in a SIGN piece, a root window that differs from its witness, a witness used twice, a TAIL whose X is too small, a NEAR_ZERO that is not first.
