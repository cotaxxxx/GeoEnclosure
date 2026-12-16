# Billiard 5-1 — primary bundle

The four preregistered small trials and all-record replays are complete.
See [TRIAL_REPORT.md](TRIAL_REPORT.md) for results, hashes and the handoff.
The [full small-trial output](evidence/smoke_e5fbb83_full_output.zip) includes
all native and companion ledgers. No full-grid execution has been performed.

GeoEnclosure **0.3.2**, parent `10bfc1eb4b60d84594215f904a4f7efd394906e5`.
Evidence grade: **DIAGNOSTIC_ONLY**.

This bundle counts unoriented two-bounce orbits of the convex polar table

    r(phi)=1+a*cos(2phi)+b*cos(4phi)+c*cos(3phi),
    a in [0,1/10], b in [-1/40,1/40], on 64 by 64 closed cells.

`main` uses c=1/50; `check` uses c=0. Both use the same width-stationary-point
algorithm. This is a classical billiard calculation, not a quantum spectrum
or eigenfunction calculation. The check model's published closed-form count
is not used by the solver. A full execution is not included in this handoff.

## Documents and inputs

- `REGISTRATION.md`: fixed method, budgets, 24 cells and scope.
- `METHOD.md`: complete geometric reduction, stability derivation, boundaries.
- `CERTIFICATE_FORMAT.md`: the variable geometric evidence and replay rules.
- `PUBLIC_API.md`: documented package functions actually used.
- `SOFTWARE_FINDINGS.md`: API limitations and small-trial findings.
- `prereg/*_*.header.jsonl`: four exact, precommitted native headers.
- `prereg/smoke_cells.json`: the common 24-cell selection.
- `prereg/SOURCE_SHA256SUMS.txt`: calculation and replay source hashes, relative
  to the repository root. Includes unchanged dependency source files.

The original design and explicitly named ruling were read. The ruling
unintentionally revealed aggregate sealed-answer counts; this exposure is
disclosed in REGISTRATION.md. The sealed file, its generator, all previews,
the audit scripts and Muse's bundle were not read.

## Environment

Run from this repository checkout with Python 3.10 or later. `run.py` adds
only its own directory and this checkout's `package/` directory explicitly,
so use `python -I`. No package install or Internet access is needed at run
time. `stdlib` has no external dependency. `arb` requires the registered
python-flint **0.9.0**, FLINT **3.6.0**; no backend fallback is allowed.
Both use API precision 128 bits and outward geometric coarsening to 80 bits.

Before execution, check the exact source commit and run, from the repo root:

```bash
sha256sum -c examples/billiard-5-1/prereg/SOURCE_SHA256SUMS.txt
```

Every output directory must be new. Do not repair or overwrite incomplete
results. An exception stops the run and leaves a separate FAILED record.
Record any source amendment and its pre-run commit before a new small trial.

## Small trial

For each model and backend, run once in sequence:

```bash
python -I examples/billiard-5-1/run.py smoke \
  --model main --backend stdlib \
  --source-commit COMMITTED_SOURCE_SHA \
  --out /absolute/new/output/main_stdlib
python -I examples/billiard-5-1/run.py verify \
  --out /absolute/new/output/main_stdlib
```

Repeat the command with `check/stdlib`,
`main/arb`, and `check/arb`, always with distinct directories. The source SHA
must be the actual 40-character commit used, not a branch name. The `headers`
subcommand only generates a header and never evaluates a parameter cell.

Smoke mode calls the solver on exactly the registered 24 cells. The native
cover represents all other regions by coarse `INCOMPLETE` leaves. Therefore
native leaf totals and volumes are not a 4096-cell result. Use `cells.csv`
and `summary.json` for the actual smoke outcome. Backend times refer to the
same PC and selected cells, and exclude the subsequent replay time.

## Full execution — Dig, only after a new Judge approval

The registered production backend is **stdlib**. The full command refuses a
different backend, a host other than `daybreak-works`, a missing approval
identifier or a reused output directory. Dig must read and verify the actual
Judge authorization document; a syntactically valid SHA alone is not approval.

```bash
python -I examples/billiard-5-1/run.py full \
  --model main --backend stdlib \
  --source-commit COMMITTED_SOURCE_SHA \
  --judge-execution JUDGE_APPROVAL_COMMIT_SHA \
  --out /absolute/new/full-output/main
python -I examples/billiard-5-1/run.py verify \
  --out /absolute/new/full-output/main
```

Then, in the approved order and in a new directory, do `--model check`.
One bundle at a time, one full execution, no retries. Both models belong to
the same approved bundle. Stop on convexity failure or either count identity
failure. A normal UNDECIDED cell is retained and does not abort.

## Output interpretation

Each model/backend directory contains:

| File | Meaning |
|---|---|
| `cells.csv` | i,j,status,n_e,n_h,n_i,reason; undecided counts are blank |
| `ledger.jsonl` | Native GE 0.3 record, generated only by public cover.run |
| `CLAIMS.md` | Native geometric-domain accounting and declarations |
| `certificate-ledger.jsonl` | Convexity, supports, angular cover, root and type evidence |
| `timing.json` | Environment and scope-specific wall/CPU time |
| `summary.json` | Computed-cell counts, native accounting and artifact SHA-256 |

The mandatory horizontal orbit contributes the five fixed native replay
observations. The public native format cannot attach dynamically sized inner
certificates. Its verifier alone does not check the whole orbit-count proof;
the companion and problem-specific replay are necessary. The `verify`
command replays every native leaf and every recorded geometric witness,
checks all closed covers and CSV decisions, and derives the counts again.
This is self replay with the same implementation; Muse's independent replay
is a separate future validation.

COUNTED means one tuple for **every** (a,b) in the closed cell, including its
faces; all its orbits satisfy g1g2 neither 0 nor 1. Every counted result must
have n_h=n_e+n_i and n_h>=1. UNDECIDED does not mean no orbit or an unstable
table. A cell containing a type transition is legitimately undecided.
