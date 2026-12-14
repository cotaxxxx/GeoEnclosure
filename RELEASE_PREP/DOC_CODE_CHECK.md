# Doc–code check for GeoEnclosure 0.3.0 (DIAGNOSTIC_ONLY)

- Checked: `package/README.md`, `package/API.md`, `package/LEDGER_FORMAT.md` against `package/geoenclosure/` at `8a27cbe` (head of `astra/ge-package-v0-1-20261213`). Nothing was fixed; mismatches and cautions are only listed. Version stays 0.3.0.
- Method: read every module in full and compared each stated contract; ran every runnable README / LEDGER_FORMAT example on both backends and compared numbers and text; recomputed the SHA-256 values and commit links quoted in the documents.
- This is a self-check by the author of this note, not an audit. Reads: 一致 = same as the code/run; 不一致 = differs; 注意 = true as written but easy to misread, or a gap outside the three documents' claims.

## Result in numbers

| Item | Count |
|---|---|
| 不一致 (document and code disagree) | **0** |
| 注意 (items 1–5 below) | 5 |
| Self-tests, stdlib, Python 3.10 / 3.11 / 3.12 / 3.13 | each 50 tests, `FAILURES 0` |
| Self-tests, arb (python-flint 0.9.0, FLINT 3.6.0), Python 3.10 / 3.11 / 3.13 | each 50 tests, `FAILURES 0` |
| Numeric examples compared (51 rows) | stdlib 0 differences; arb 0 differences once the one stdlib-scoped sentence (注意 1) is read as scoped |

Not covered: Python 3.12 with arb (no matching python-flint wheel was installed), PyPI installation (the package is not published), `pip install '.[arb]'` (plain `pip install .` and `--target` were tested), and the README statement about "published Experiment 2-2 ledgers" (those ledgers were not available here).

## 注意 items (for chat to decide doc-side or code-side)

1. **LEDGER_FORMAT §7**: `["logp",["exp",["q","-1024"]]]` "gives `LOG_DOMAIN` because the inner interval starts at 0". True at p = 4 on stdlib (the bullet is scoped "on stdlib"). On arb the result is a finite interval (p = 4: [−1280, −832]; p = 32: [−1073741825/1048576, −4294967293/4194304]). Reading the sentence without the scope gives a wrong expectation on arb.
2. **Duplicate leaf indices in `check.verify(leaves=...)`**: `leaves=[0,0]` raises `ValueError`, while unknown indices (`[99]`) raise `CheckError` (a subclass of `ValueError`). Callers catching only `CheckError` miss the first case. Check whether API.md says which error applies; it does not distinguish them.
3. **Title/format mismatch message**: a CLAIMS.md whose title belongs to another version (0.1 format with the 0.3 title, 0.2 with the 0.3 title) is rejected, but only with the generic text "CLAIMS.md: summary or ledger SHA-256 mismatch"; the message does not name the title. LEDGER_FORMAT only says such a pair is rejected, so this is consistent but the reason is not shown to the user.
4. **ZIP and wheel carry no LICENSE file.** `build_backend.py` builds `geoenclosure-0.3.0.zip` (29 entries, SHA-256 8737db29196411b5364944914350c471026b67bdb3efdba735d6581b6bf8157e in my scratch build) and a wheel; the MIT text exists only at the repository top level.
5. **"Warnings and cautions" section does not exist yet in `package/README.md`** (Astra's request `REQUEST_ASTRA_GE_WARNINGS_CAUTIONS_20261213.md` was not yet applied at `8a27cbe`). `SECURITY.md`, `CITATION.cff`, `CHANGELOG.md` and the Issue templates were written from the request items alone and should be compared once that section lands.

(Observation, not a mismatch: a README exp/log example run with the stdlib backend prints Fraction(5,16), Fraction(11,4) and (−3/4, 3/4) as written; the same code on arb gives (9/32, 3). The README says "using the pure Python backend".)

## Table

Locations are section names (README = `package/README.md`, API = `package/API.md`, LF = `package/LEDGER_FORMAT.md`).

| # | Location | Document says | Code / run | Result |
|---|---|---|---|---|
| 1 | README top | Version 0.3.0; Python ≥ 3.10; arb optional `python-flint==0.9.0` | `__version__ = "0.3.0"`; `pyproject.toml` same; self-tests pass on 3.10–3.13 | 一致 |
| 2 | README, self-test | `python -m geoenclosure.selftest` and `--backend stdlib` run 50 tests, print `FAILURES n` | 50 tests; `main()` prints `FAILURES 0`, exit 0 | 一致 |
| 3 | README, ZIP use | `PYTHONPATH=geoenclosure-0.3.0.zip python -S -m geoenclosure.selftest --backend stdlib`; the `runpy` block | Both run, `FAILURES 0`, also from a path with a space | 一致 |
| 4 | README, ZIP import | All seven modules import from the ZIP without flint | Import works without flint | 一致 |
| 5 | README exp/log example | Prints Fraction(5,16), Fraction(11,4) / (−3/4, 3/4) on pure Python | As written (stdlib) | 一致 |
| 6 | README angle example | "Exactly one solution in [0,1]." | Printed on both backends | 一致 |
| 7 | README, commit the header | `header.jsonl` written, committed, blob compared with `GE_REGISTRATION`; totals and replay printed | Runs end to end on both backends | 一致 |
| 8 | README, singular roots | Reduction probes block builds a valid header; `depth()` helper gives depths 0–3; "Total roots 1" | Reproduced (header 630 bytes stdlib, 633 arb) | 一致 |
| 9 | README, budget | `summary.calls` / `budget`; split at an internal node costs one call; exhausted boxes undecided with reason `BUDGET` | Attributes exist; `cover` charges and marks as stated | 一致 |
| 10 | README, prereg files | v03 selftest 5 headers per backend, v03 lagrange 3 per backend, arb first; v02 and 0.1 files exist | Counted; same order | 一致 |
| 11 | README, verifier | Reads 0.1, 0.2, 0.3 under their original rules; angle ops need 0.3; exp/log need ≥ 0.2 | `check.py` enforces per format (counterexample rows below) | 一致 |
| 12 | README, structure-only check | Works without flint and returns `Fraction` quantities; replay needs the same backend, precision and FLINT version | Structure-only on an arb ledger works without flint; replay raises `CheckError` ("arb needs python-flint==0.9.0…") | 一致 |
| 13 | API, Box/Tile/Tiling | Field names, `check_tiling`, closed boxes and shared faces | `box.py` matches | 一致 |
| 14 | API, Interval ops and errors | `ValueError` for out-of-range sin/cos/exp (±1024), `ZeroDivisionError` for a divisor containing 0, `sq([-2,3]) = [0,9]`, `sign()` values | All reproduced, including ±1024 accepted | 一致 |
| 15 | API, `sqrtp` | √2 at p = 4 → [11/8, 23/16]; √(1/9) → [1/3, 1/3] | Reproduced on both backends | 一致 |
| 16 | API, exp/log/sin/cos/atan | Grid 2^−p on stdlib; extra bits; π by Machin; sin([1,2]) upper bound exactly 1; cos on an interval containing 0 has upper bound 1; atan accepts huge intervals; logp lower endpoint 0 → `ValueError` | All reproduced; arb and stdlib agree on every listed value; arb sin([1,3/2]) at p = 4 = [11/16, 9/8] | 一致 |
| 17 | API, replay tables (exp/log 4 probes at p = 32; angle 12 probes at p = 4 and 32) | Listed endpoints | Reproduced on both backends | 一致 |
| 18 | API, Krawczyk | `NO_ROOT` needs strict separation; `UNIQUE_ROOT` needs q < 1 and strict interior; `image` / `q_upper` `None` only on an inversion stop | `krawczyk.py` matches | 一致 |
| 19 | API, `cover.run` | Lower-first depth-first splitting; `EXCLUDED` must be a registered `X_…`; `UNDECIDED` never uses `BUDGET`; budget leaves have calls 0 and observed null; new output directory required; partial files renamed after the self-check | `cover.py` matches (an exception leaves only `ledger.jsonl.partial`; an existing directory raises `FileExistsError`) | 一致 |
| 20 | API, header validation | `excluded` is "なし" or a non-empty tuple; `limits` a non-empty sentence; budget ≥ 1; precision ≥ 2 | `ledger.py` matches | 一致 |
| 21 | API, design record | SHA-256 of the v0.1 design record = dadebcc0…2cd26f | Matches the file in the research repository | 一致 |
| 22 | API / LF, external records ea8217dc, af81e18a, b294a92e | Exist as cited | Exist | 一致 |
| 23 | LF §1–§6, field names | Header, leaf and summary fields, their order and meanings | `ledger.py`, `_wire.py` match | 一致 |
| 24 | LF §6, `render_claims` | Section order and the CLAIMS.md template | `render_claims` matches | 一致 |
| 25 | LF §7, probes grammar | Probes refer to an axis first; ops list; ±1024 limit | A single-probe header without an axis probe is rejected as documented | 一致 |
| 26 | LF §7, `logp(exp(−1024))` | `LOG_DOMAIN` | Stdlib yes; arb gives a finite interval | 注意 (item 1) |
| 27 | LF §7, `exp(point(−1024))` at p = 128 on stdlib | Enclosure [0, 2^−128]; a following `logp` raises `ValueError` | Reproduced | 一致 |
| 28 | LF §7, states `EXP_RANGE`, `LOG_DOMAIN`, `TRIG_RANGE` examples (p = 4, 32) | Listed observations | Reproduced on both backends | 一致 |
| 29 | LF §8, complete example | `ledger.jsonl` and `CLAIMS.md` byte for byte; SHA-256 arb 93c9ce5e…01ded3, stdlib c32b7550…080e07a | Reproduced byte for byte on both backends | 一致 |
| 30 | LF §8, legacy 0.2 / 0.1 test vectors | Four SHA-256 tables | Recomputed; all match | 一致 |
| 31 | LF §8, replay of leaves 0–3 | `INTERVAL_MATCH` ×3 and `NOT_EVALUATED` | Reproduced | 一致 |
| 32 | LF §8, counterexample table (14 rows) | Each modification is rejected; the observation edit passes structure-only and fails on replay | Every row rejected for the documented kind of reason; observation edit: structure-only ACCEPTED, replay "probe 0 observed mismatch" | 一致 |
| 33 | LF §8, wrong title for the format | Rejected | Rejected, generic message | 注意 (item 3) |
| 34 | LF, frozen files and hashes | Japanese source @ 6c650c6 5e9178fe…; English 0.1 spec @ fc6d094 57493b59…; 0.2 spec @ b5cd26f ed5360b1… | `git show` recomputation matches | 一致 |
| 35 | README / API / LF, commit links (5398d95, 5acbd9a, 6c650c6, 7b09283, 9683c82, b5cd26f, fc6d094) | Exist | All exist | 一致 |
| 36 | `check.verify` arguments | `leaves` selects leaves; unknown index is an error | `[99]` → `CheckError`; `[0,0]` → plain `ValueError` | 注意 (item 2) |
| 37 | Wheel / ZIP contents | Built by `python -B build_backend.py` | ZIP 29 entries, wheel with METADATA/WHEEL/RECORD, no LICENSE | 注意 (item 4) |
| 38 | README, "Warnings and cautions" | (Section requested from Astra) | Not present at `8a27cbe` | 注意 (item 5) |
| 39 | Offline claims (SECURITY basis) | Package runs offline; never changes the repository | No `subprocess`, socket, urllib, `eval`/`exec`, `pickle`, `ctypes` in `geoenclosure/*.py`; writes only via `cover.py` (new output directory) and the self-test temp folder | 一致 |
