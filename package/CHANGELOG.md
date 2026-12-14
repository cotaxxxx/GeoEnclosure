# Changelog

Versions follow the `package_version` field written to each ledger header. The "Ledger format" line of each entry gives the format the writer emits and the formats the verifier (`geoenclosure.check`) reads at that version. Commit IDs refer to the branch `astra/ge-package-v0-1-20261213` of <https://github.com/cotaxxxx/GeoEnclosure>. All dates are 2026-12-13.

## 0.3.0

- Commit: [`8a27cbe`](https://github.com/cotaxxxx/GeoEnclosure/commit/8a27cbe) "Add certified radian sin, cos and atan in GeoEnclosure 0.3.0".
- Added the radian operations `sin`, `cos` and `atan` (probe grammar `["sin",u]`, `["cos",u]`, `["atan",u]`) and the observed state `TRIG_RANGE` (sine or cosine probe outside the allowed range; the state supplies no evidence about solutions).
- Ledger format: writes `geoenclosure/0.3`; reads `geoenclosure/0.1`, `/0.2` and `/0.3`, each under its original rules. The angle operations and `TRIG_RANGE` require 0.3.
- Preregistration for this version: [`7b09283`](https://github.com/cotaxxxx/GeoEnclosure/commit/7b09283) (headers in `package/prereg/v03_*.jsonl`, committed before calculation; its code was still 0.2.0).

## 0.2.0

- Commit: [`b245c56`](https://github.com/cotaxxxx/GeoEnclosure/commit/b245c56) "Add certified exp and logp for GeoEnclosure 0.2.0 and verify both ledger formats".
- Added `exp` and `logp` (probe grammar `["exp",u]`, `["logp",u]`) and the observed states `EXP_RANGE` and `LOG_DOMAIN`.
- Ledger format: writes `geoenclosure/0.2`; reads `geoenclosure/0.1` and `/0.2`. `exp`, `logp` and their states require at least 0.2.
- Documentation after the first 0.2.0 trial (code unchanged): [`04420b3`](https://github.com/cotaxxxx/GeoEnclosure/commit/04420b3) (singular roots, bisection depth, root totals) and [`b5cd26f`](https://github.com/cotaxxxx/GeoEnclosure/commit/b5cd26f) (isolated ZIP use, root counting; the README's "0.2 snapshot").
- Stage E preregistration (0.2 headers, before calculation): [`5398d95`](https://github.com/cotaxxxx/GeoEnclosure/commit/5398d95). Its code was still 0.1.0 at that commit; the headers are `package/prereg/v02_*.jsonl`.

## 0.1.0

- Commit: [`67f7aaf`](https://github.com/cotaxxxx/GeoEnclosure/commit/67f7aaf) "Implement GeoEnclosure v0.1 stage 2 with Arb and stdlib, strict ledger verification and self-tests" (first commit with package code).
- Specification before implementation (no package code): [`ff28998`](https://github.com/cotaxxxx/GeoEnclosure/commit/ff28998) and the revision [`6c650c6`](https://github.com/cotaxxxx/GeoEnclosure/commit/6c650c6).
- First release: seven modules (`box`, `enclose`, `read`, `krawczyk`, `cover`, `ledger`, `check`), backends `arb` (optional `python-flint==0.9.0`) and `stdlib`, the three-way accounting (claimed, excluded, undecided), and the ledger/`CLAIMS.md` pair.
- Ledger format: writes and reads `geoenclosure/0.1` only.
- README snapshot: [`fc6d094`](https://github.com/cotaxxxx/GeoEnclosure/commit/fc6d094). The acceptance run for Experiment 2-2 used [`e59e5f1`](https://github.com/cotaxxxx/GeoEnclosure/commit/e59e5f1).
