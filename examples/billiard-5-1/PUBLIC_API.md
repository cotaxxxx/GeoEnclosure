# Public API used by the primary billiard 5-1 bundle

The dependency is GeoEnclosure 0.3.2 at commit
`10bfc1eb4b60d84594215f904a4f7efd394906e5`.
The contract is `package/API.md` and `package/LEDGER_FORMAT.md` at that commit.
The package is used without modifications. No module whose name starts with
an underscore, private attribute, or private expression evaluator is used.

## Declarations and horizontal observations

| Public entry point | Purpose |
|---|---|
| `box.Box` | Rational parameter domains with an explicit backend |
| `ledger.Problem` | Formula, axes, and the five fixed replay expressions |
| `ledger.Conventions` | Closed-cell and normal-angle boundary conventions |
| `ledger.Header` | Budget, precision, backend and complete claim declaration |
| `enclose.point`, `enclose.interval` | Exact rational inputs and interval literals |
| `Interval` arithmetic and unary `-`, `abs` | Public interval operations |
| `enclose.sq`, `sqrtp` | Square and nonnegative square root |
| `enclose.sin`, `cos`, `atan` | Angle enclosures in radians |
| `enclose.clip`, `hull` | Intersection and enclosing union |

The local `eval_probe` function implements the documented expression language
through public interval calls. It does not call the package's evaluator.
Its dispatch also accepts the public `enclose.exp` and `enclose.logp`
operations for completeness; neither occurs in this billiard's registered
probes or geometry.

## Search, records, and verification

The bundle's final code inventory must identify the actual uses of the
following documented entry points before release:

| Public entry point | Intended purpose |
|---|---|
| `enclose.precision` | Fixed precision and backend contexts |
| `enclose.from_box`, `Interval.bounds` | Parameter intervals and exact outward endpoints |
| `read.sign`, `read.Sign` | Strict signs with no numerical tolerance |
| `Box.bounds`, `Box.midpoint`, `Box.split` | Rational cell/subcell bookkeeping |
| `cover.run`, `cover.DECIDED`, `cover.SPLIT`, `cover.UNDECIDED` | Complete outer grid and native output |
| `ledger.header_bytes` | Exact preregistered header bytes including final LF |
| `check.verify` | Native tiling, accounting and selected-expression replay |

No root uniqueness API is required by the chosen one-dimensional method:
strict endpoint signs plus a strict derivative sign certify an interior root,
and a strict derivative sign isolates each known endpoint root.

## What the two kinds of records establish

The native `ledger.jsonl` is produced only by `cover.run`. Its five replay
observations are `N0`, `Npi`, `L`, `H0`, and `P0` for the horizontal double
normal. The kernel uses the same expression trees and operation order for
this mandatory orbit. Hence these are actual decision quantities, not
unrelated example probes.

The varying number of angular bands and tightened support intervals cannot
be represented by fixed native probes. Their actual inputs, observation
formula identifiers, outward intervals and decisions belong to the separately
preregistered `certificate-ledger.jsonl`. The problem-specific verifier must
recompute those quantities and check complete angular and parameter coverage,
the support enclosures, root existence and uniqueness, stability and the
count identity. The native verifier alone does not certify those arguments.

Native `DECIDED` means `COUNTED` for the cell; the label `roots=k` stores the
total number of unoriented double normals. The exact tuple is bound to the
same `(i,j)` in `cells.csv` and the companion certificate ledger. No counts
from adjoining parameter boxes are added. Native `UNDECIDED` has blank
counts in the CSV. A convexity or count-identity failure aborts the run;
it is not converted to an undecided cell.
