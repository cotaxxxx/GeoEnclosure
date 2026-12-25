# Changelog

Versions follow the `package_version` field written to each ledger header. The "Ledger format" line of each entry gives the format the writer emits and the formats the verifier (`geoenclosure.check`) reads at that version. Commit IDs up to 0.3.2 refer to the branch `astra/ge-package-v0-1-20261213` of <https://github.com/cotaxxxx/GeoEnclosure>. Dates are given with each entry (JST).

## 1.1.0 (2026-12-24) — GeoEnclosure software 1.1, published 2026-12-25

- **Published** on Zenodo as its own record, DOI [10.5281/zenodo.25619928](https://doi.org/10.5281/zenodo.25619928). The published `geoenclosure-1.1.0.zip` (SHA-256 `4b1ec6ec4b6f0e17c2cb8d2c98cd269db95dffab13b6ebd73be536fb7db6d82b`) was built from commit `7a3a38cf49793baf8c9adacaa6337ada935cc108`; this line was added afterwards and is not in the ZIP.

- **One number.** From this version the package and the published software carry the same number (Judge's ruling of 2026-12-24): package 1.1.0 is GeoEnclosure software 1.1. The version after 0.6.0 is 1.1.0; there is no 0.7.0, 0.8.0, 0.9.0 or package 1.0. GeoEnclosure software 1.0 is package 0.3.2.
- Written by Claude (audit) on the Judge's ruling of 2026-12-24, from the GE fix log items 28, 30, 37, 39 and 40 (experiments 6-6, 7-2 and 7-3). Specification: `docs/ge_software_0_7_0_20261224/SPEC_GE_0_7_0_20261224.md` in the experimental-mathematics-ai-collaboration repository. It carries the additions of 0.4.0, 0.5.0 and 0.6.0, which were never published on their own.
- `enclose.decimal` and `enclose.decimals`: outward decimal strings (fix log 37).
- `enclose.significant` and `enclose.coarsen`: outward rounding to significant binary digits, for numbers of any size (fix log 39).
- New module `matrix`: `definite` shows that every symmetric matrix in an interval matrix is positive definite, with exact rational arithmetic and any rational S; `suggest` proposes S (fix log 40).
- `check.verify(out, leaves="all")` and the command `python -m geoenclosure.check OUT` replay every leaf (fix log 30).
- New module `expr`: probe expressions written with operators (fix log 28).
- Otherwise unchanged: every existing call, the ledger formats, and each line of a ledger apart from the header's `package_version`.
- Corrections of 0.6.0 behaviour found by the outside review: `CheckReport.covered` no longer counts a leaf whose cover entries are all null, since nothing is recomputed for it (fix log 45); `enclose.exact` accepts a `Fraction` or `fmpq` with more digits than the interpreter's limit on decimal strings, where it raised `ValueError` (fix log 46).
- Outside review of the first candidate by Codex (OpenAI, 2026-12-24): no wrong conclusion found; the argument for `matrix.definite` was confirmed, with 1,127 cases compared vertex by vertex. Fixed before release: the command read the header a second time after the check (fix log 43); `expr.rng` compared fixed-width integers before normalizing them, `Expr` could be built around a list and change later, and a wrong type of direction raised `ValueError` (fix log 44); the command failed on a precision of more than 4,300 digits (fix log 43); five planted errors that the self-test missed now have tests (fix log 47); the counterexample script (fix log 48); and the wording on what a replay shows.
- Self-test: 93 earlier tests and 24 new ones (117). The ten self-test headers are `prereg/v110_selftests.jsonl` (the 0.6.0 headers with `package_version` 1.1.0). Written without running the package in the audit's environment (Judge's ruling); the self-test runs on the research PC.
- Ledger format: writes `geoenclosure/0.3`, or `/0.4` or `/0.5` on request; reads `/0.1`, `/0.2`, `/0.3` (package 0.3.0–0.6.0 and 1.1.0), `/0.4` (0.5.0, 0.6.0 and 1.1.0) and `/0.5` (0.6.0, 1.1.0).

## 0.6.0 (2026-12-20) — candidate for GeoEnclosure software 1.1

- Written by Claude (audit) on the Judge's ruling of 2026-12-20, from the GE fix log items 19–26 (experiment 6-5). Design: `docs/ge_software_0_6_0_20261220/DESIGN_GE_0_6_0_20261220.md` in the experimental-mathematics-ai-collaboration repository. Not yet published. Software 1.1 is to carry 0.4.0, 0.5.0 and 0.6.0.
- Ledger format 0.5 (LEDGER_FORMAT.md §10), opted into with `Header(format=ledger.FORMAT5)`:
  - **Scans and covers (fix log 20).** `ledger.Scan` declares a function of `["var"]` with its derivative, range, tests, root witnesses and end polynomial. A leaf may record a cover, a chain of SIGN, MONO, ROOT, TEST, NEAR_ZERO and TAIL pieces spanning the range; the writer recomputes it before writing and `check.verify` checks its structure on every leaf and recomputes it on replay. A rule's `counts` require exactly n ROOT pieces. Together they let a ledger show by itself that the range holds exactly n roots in its windows and none elsewhere, which format 0.4 rules could not.
  - Probe operations `poly_mv` (fix log 19), `clip_ok` (fix log 22) and `split` (fix log 25), and `var` inside scans.
  - `ANY` requirements in rules (fix log 22).
  - Declared undecided codes `U_*` in `Header(undecided_codes=…)`, accepted by `cover.UNDECIDED` and listed in `CLAIMS.md` (fix log 23).
- `CheckReport.ruled_with_witness`, `ruled_without_witness` and `covered`; `cover.run` warns about a `DECIDED` rule that refers to no witness and has no counts (fix log 21).
- `roots1d`: `Roots1D.trail` records the decided stretches of a complete result (not compared); `to_cover` turns them into cover pieces, with narrowed windows and merging. `ledger.scan_functions` gives p, dp and tests that evaluate as the ledger does.
- `poly.enclose` takes Horner's rule alone at a point (fix log 24); `poly.enclose_split` takes the hull over equal sub-boxes of the parameters (fix log 25).
- `enclose.fraction` and `enclose.exact` convert between backend rationals and `Fraction` (fix log 26). API.md shows how to run classification in parallel and record once.
- README warning 4 and API.md common mistakes: what a format 0.4 rule shows and what it does not.
- Unchanged: every existing call, and each line of format 0.3 and 0.4 ledgers apart from the header's `package_version`. `Roots1D` equality ignores the new `trail`.
- Outside review by Claude Code (Anthropic; the author's model family), 2026-12-20, with counterexample scripts: two soundness holes in covers were fixed before release — a cover could reach past `start` and count a root outside the range (ROOT windows must now lie inside [start, end]), and a TEST piece of the wrong sign could hide a counted root (`ScanTest` now declares the sign it `excludes`, and `admit` must require the other). Also: `ANY` with a witness-free member no longer counts as a witness rule; a `split` cannot contain another `split` (unbounded replay work); LEDGER_FORMAT §10 now defines `split` and `poly_mv` endpoint by endpoint on arb and states the premise of `clip_ok`; `CHANGELOG.md` is in the ZIP.
- Second outside review by Claude Code, 2026-12-20: a counted scan could refer to a witness that the rule does not pin, so each leaf could move its own counted range (a start at the end of a horizon window recorded where there is no horizon counted one light ring where there are two, and passed replay). Every witness that a counted scan's expressions refer to must now be named by a plain requirement of the rule (`Problem` rejects the ledger otherwise). API.md: the `ANY` accounting and the nesting limit of `split`; LEDGER_FORMAT §10 recommends `admit` for scans with tests.
- Third outside review by Codex (ChatGPT 6.2, a different model family), 2026-12-21: a NEAR_ZERO piece, whose lemma gives the sign on (0, eps] only, was allowed with a closed start, so x on [0, 1] passed with no root (the root at 0 went unchecked); NEAR_ZERO now needs `start = "0+"`, as TAIL needs `end = "oo"`. API.md: `to_cover` does not check that a narrowed window still holds its root; `check_cover` does.
- Fourth outside review by Gemini, 2026-12-21: ACCEPT, no soundness or specification finding; two stale document lines fixed (LEDGER_FORMAT §3 now lists the eleven format/version pairs a reader accepts; README gives 93 self-tests).
- A `start` or `end` that is a constant or a witness end is compared exactly (found on arb by the first counterexample search: a cover starting exactly at a non-dyadic constant failed against its outward-rounded conversion).
- Self-test: 79 earlier tests and 14 new ones (93). The ten self-test headers are `prereg/v060_selftests.jsonl` (the 0.5.0 headers with `package_version` 0.6.0). Written without running the package in the audit's environment (Judge's ruling); the self-test runs on the research PC.
- Ledger format: writes `geoenclosure/0.3`, or `/0.4` or `/0.5` on request; reads `/0.1`, `/0.2`, `/0.3` (package 0.3.0–0.6.0), `/0.4` (0.5.0, 0.6.0) and `/0.5` (0.6.0).

## 0.5.0 (2026-12-20) — candidate for GeoEnclosure software 1.1

- Written by Claude (audit) on the Judge's ruling of 2026-12-20, from the GE fix log items 2, 4–6 and 8–18 (experiments 6-1, 6-3 and 6-4 and the local-model trials). Not yet published. Software 1.1 is to carry both 0.4.0 and 0.5.0.
- Ledger format 0.4 (LEDGER_FORMAT.md §9), opted into with `Header(format=ledger.FORMAT4)`: per-leaf witnesses (`ledger.Witness`, `["wit",k]`), the probe operations `lo`, `hi`, `mid`, `powi` and `horner`, the state `NO_WITNESS`, declared sign rules (`ledger.Rule`) that `check.verify` checks on every claimed leaf, and leaf notes. `cover.DECIDED`, `cover.UNDECIDED` and the new `cover.no_solution` take `witness` and `note`. `ledger.evaluate` evaluates the probes exactly as they will be recorded. `CheckReport.ruled` counts the leaves a rule covered. Fix log 8, 12, 14.
- `cover.run` issues `cover.LedgerWarning` when no rules are declared (fix log 2).
- `roots1d`: `Roots1D.detail` says where an incomplete call stopped; `shrink` narrows a window from both ends independently (fix log 9); `clear_end` finds an end where p is strictly signed (fix log 18). API.md §8 states that window ends have strict signs (fix log 13) and explains why a root crossing an end makes the whole call `SIGN` (fix log 18, found in experiment 6-4).
- New module `poly`: `enclose` (Horner intersected with the mean-value form), `derivative`, `near_zero` and `tail` (fix log 10, 11).
- `enclose.dyadic` rounds to a dyadic grid (fix log 15).
- Messages: a non-rational input now says what was passed, which type the active backend takes (`fractions.Fraction` or `flint.fmpq`) and how to write it (fix log 5; the backend-specific wording came from the counterexample search, where a `Fraction` passed on arb gave the confusing "expected Fraction … got Fraction"); a wrong evidence grade names the accepted value (fix log 16).
- API.md: a table of common mistakes (fix log 6), counting only some cells by registered exclusion (fix log 4), and habits near an edge with a multiple root (fix log 17).
- Outside review by ChatGPT (GPT-6.2, OpenAI; requested of Codex), 2026-12-20: no soundness problem in `poly`, `shrink`, `clear_end`, `isolate` or format 0.4 rule checks. Fixed before release: `ledger.evaluate` now uses the header's precision (F-01, reproduced by the reviewer; new test); documents on witness endpoints rounded on arb (F-02) and on which bytes change with `package_version` (F-03); `CheckReport.unruled` counts claims no rule covers (F-04).
- Unchanged: every existing call, and each line of format 0.3 `ledger.jsonl` apart from the header's `package_version` (the ledger digest changes with it).
- Self-test: 68 earlier tests and 11 new ones (79). The ten self-test headers are `prereg/v050_selftests.jsonl` (the 0.4.0 headers with `package_version` 0.5.0).
- Ledger format: writes `geoenclosure/0.3`, or `/0.4` on request; reads `/0.1`, `/0.2`, `/0.3` (package 0.3.0–0.5.0) and `/0.4` (package 0.5.0).

## 0.4.0 (2026-12-19) — candidate for GeoEnclosure software 1.1

- Written by Claude (audit) on the Judge's ruling of 2026-12-19, from weaknesses that AI builders hit in experiment 6-1 and in the local-model trials (fix log items 1, 3 and 7). Not yet published.
- New module `roots1d`: `isolate(lo, hi, p, dp, *, max_depth, max_evals, tighten=0)` returns root windows of a one-variable function with interval parameters, joining neighbouring open pieces so that a root moving across a split point can still be counted. Only a complete result claims anything.
- `Interval.midpoint()` returns the exact rational midpoint of the stored endpoints, matching `Box.midpoint()`.
- `enclose.powi(x, n)` encloses integer powers 0 ≤ n ≤ 1024 from the endpoints, and `enclose.horner(coefficients, x)` evaluates a polynomial with Interval or rational coefficients of the same backend by Horner's rule.
- Unchanged: every existing call, the ledger format and the bytes of records apart from `package_version`.
- Self-test: 68 tests. The ten self-test headers are `prereg/v040_selftests.jsonl` (the 0.3.2 headers with `package_version` 0.4.0); the self-test also checks each against its pinned 0.3.2 digest after mapping `package_version` back. Ledger digests stay pinned to the 0.3.2 bytes.
- An outside review by Claude Code (2026-12-19) found no soundness problem. Its five findings were fixed before release: a bound on `n` in `powi` (Arb crashed the interpreter for n = 10¹²), a backend check on single `horner` coefficients, the header-relation test, the C¹ assumption in API.md §8, and the API.md byline. It also listed untested paths in `roots1d`, now covered by tests. A second outside review (2026-12-19) also found no soundness problem; its findings led to `_as_032` touching only the header's `package_version` field, more boundary tests (zero function, triple root, tightening that meets an exact zero, an odd power of a negative non-dyadic point), and clearer API.md wording on the consistency check and on incomplete reasons.
- Ledger format: writes `geoenclosure/0.3`; reads `/0.1`, `/0.2` and `/0.3` under their original rules, accepting `package_version` 0.3.0, 0.3.1, 0.3.2 and 0.4.0 for `/0.3`.

## 0.3.2 (2026-12-15) — published as GeoEnclosure software 1.0

- Commit: [`10bfc1e`](https://github.com/cotaxxxx/GeoEnclosure/commit/10bfc1e) "Fix restoration of rational fields and archive staging paths in GeoEnclosure 0.3.2". Preregistration of ten self-test headers: [`8266239`](https://github.com/cotaxxxx/GeoEnclosure/commit/8266239).
- Unpickling `Interval`, `Box`, `KResult`, `Tiling` and `Totals` now goes through the same checks and normalization as construction (`__setstate__`).
- `build_backend`: after refusing symbolic links, the output directory is resolved once and used for both the temporary staging folder and the replacement.
- Self-test: 60 tests. ZIP `geoenclosure-0.3.2.zip` SHA-256 `055a53360e608d067c0d60872e25d4397ca800e18df5061497fd794571a83596` (275,411 bytes; published under the name `GeoEnclosure_software_1.0_geoenclosure-0.3.2.zip`); wheel SHA-256 `028f41c24e821bb63cb9d12a86346f0ed0a15692dce60451a103cb45ed6f74e1`.
- Ledger format: writes `geoenclosure/0.3`; reads `/0.1`, `/0.2` and `/0.3` under their original rules, accepting `package_version` 0.3.0, 0.3.1 and 0.3.2 for `/0.3`.

## 0.3.1 (2026-12-15)

- Commit: [`6bc8748`](https://github.com/cotaxxxx/GeoEnclosure/commit/6bc8748) "Fix fixed-width Fraction overflow and harden verification and output in GeoEnclosure 0.3.1". Preregistration: [`92eb889`](https://github.com/cotaxxxx/GeoEnclosure/commit/92eb889). Fixes from an external software review (2026-12-15) of 0.3.0:
- Rationals are rebuilt from built-in integers when a `Fraction` (or subclass) holds non-built-in integers, so fixed-width integer numerators and denominators can no longer overflow an enclosure (the only defect found that could make an enclosure miss the true value).
- Ledger integers must match `0|[1-9][0-9]*` exactly before conversion.
- `cover.run` uses the absolute output path; `build_backend` refuses symbolic links at the output directory or archive name and writes through a temporary file; `check.verify` checks that `backend` is a string.
- Documents: `INTERVAL_MATCH` checks observations only; swapped decisions can survive replay if the summary hash is rewritten, so compare a ledger with its published SHA-256.
- Self-test: 56 tests.

## 0.3.0 beta (2026-12-14)

- Commit: [`b744520`](https://github.com/cotaxxxx/GeoEnclosure/commit/b744520) "Prepare the GeoEnclosure 0.3.0 beta with warnings and licensed archives": the README's warnings and cautions, `LICENSE` in the ZIP and wheel, and document clarifications. Code unchanged from 0.3.0.

## 0.3.0 (2026-12-13)

- Commit: [`8a27cbe`](https://github.com/cotaxxxx/GeoEnclosure/commit/8a27cbe) "Add certified radian sin, cos and atan in GeoEnclosure 0.3.0".
- Added the radian operations `sin`, `cos` and `atan` (probe grammar `["sin",u]`, `["cos",u]`, `["atan",u]`) and the observed state `TRIG_RANGE` (sine or cosine probe outside the allowed range; the state supplies no evidence about solutions).
- Ledger format: writes `geoenclosure/0.3`; reads `geoenclosure/0.1`, `/0.2` and `/0.3`, each under its original rules. The angle operations and `TRIG_RANGE` require 0.3.
- Preregistration for this version: [`7b09283`](https://github.com/cotaxxxx/GeoEnclosure/commit/7b09283) (headers in `package/prereg/v03_*.jsonl`, committed before calculation; its code was still 0.2.0).

## 0.2.0 (2026-12-13)

- Commit: [`b245c56`](https://github.com/cotaxxxx/GeoEnclosure/commit/b245c56) "Add certified exp and logp for GeoEnclosure 0.2.0 and verify both ledger formats".
- Added `exp` and `logp` (probe grammar `["exp",u]`, `["logp",u]`) and the observed states `EXP_RANGE` and `LOG_DOMAIN`.
- Ledger format: writes `geoenclosure/0.2`; reads `geoenclosure/0.1` and `/0.2`. `exp`, `logp` and their states require at least 0.2.
- Documentation after the first 0.2.0 trial (code unchanged): [`04420b3`](https://github.com/cotaxxxx/GeoEnclosure/commit/04420b3) (singular roots, bisection depth, root totals) and [`b5cd26f`](https://github.com/cotaxxxx/GeoEnclosure/commit/b5cd26f) (isolated ZIP use, root counting; the README's "0.2 snapshot").
- Stage E preregistration (0.2 headers, before calculation): [`5398d95`](https://github.com/cotaxxxx/GeoEnclosure/commit/5398d95). Its code was still 0.1.0 at that commit; the headers are `package/prereg/v02_*.jsonl`.

## 0.1.0 (2026-12-13)

- Commit: [`67f7aaf`](https://github.com/cotaxxxx/GeoEnclosure/commit/67f7aaf) "Implement GeoEnclosure v0.1 stage 2 with Arb and stdlib, strict ledger verification and self-tests" (first commit with package code).
- Specification before implementation (no package code): [`ff28998`](https://github.com/cotaxxxx/GeoEnclosure/commit/ff28998) and the revision [`6c650c6`](https://github.com/cotaxxxx/GeoEnclosure/commit/6c650c6).
- First release: seven modules (`box`, `enclose`, `read`, `krawczyk`, `cover`, `ledger`, `check`), backends `arb` (optional `python-flint==0.9.0`) and `stdlib`, the three-way accounting (claimed, excluded, undecided), and the ledger/`CLAIMS.md` pair.
- Ledger format: writes and reads `geoenclosure/0.1` only.
- README snapshot: [`fc6d094`](https://github.com/cotaxxxx/GeoEnclosure/commit/fc6d094). The acceptance run for Experiment 2-2 used [`e59e5f1`](https://github.com/cotaxxxx/GeoEnclosure/commit/e59e5f1).
