# Independent Lagrange research-PC result registration

**The two sign ledgers remain on the research PC. This Git tree is not a complete offline reproduction archive.**

- Registration approval: `a83f248550b25cce3704de068aaaebd3f95641d5`.
- Original execution approval: `73875f005b8692936571c454658dee456b4ae332`.
- Fixed independent bundle/base: `3f173e8b8328a6a462a95049be9eff15dd2e1a7b`.
- Result branch: `dig/lagrange-points-check-result-20261208`.
- Original operator status: `COMPLETED_PENDING_CHAT`; the stopped sequence status is `PARTIAL`.
- Both producer variants ended BUDGET at the fixed 2,000,000 evaluated-box limit. Their checker records are VERIFIED with mathematical_coverage=false. Full-domain coverage is incomplete.
- No result status, calculation setting, budget, or emitted scientific file has been changed. No calculation or checker was rerun.

## PC-only sign ledgers

`EXTERNAL_SIGN_LEDGERS.json` lists the original absolute paths, exact byte counts and SHA-256 digests of both `SIGN_LEDGER.jsonl` files. They are retained on the PC and are neither copied to Git nor included in any result archive. No result archive was created.

| Variant | Bytes | SHA-256 |
|---|---:|---|
| geo | 1561789475 | `d6c463ff2947d6756c5738ed95385348804ed86df9908a58fc748a13d1e0680e` |
| naive | 1796692321 | `c0f2c85320552e5f0c2ebe1e78cd8d3dc89d1b76a147067f20c93c814a49bf89` |

On the research PC, `sha256sum -c EXTERNAL_SIGN_LEDGER_SHA256SUMS.txt` checks these absolute original paths.

## Registered evidence and byte verification

Result JSON, root certificates, checker results, original SHA-256 manifests, classical comparison records, build records, approvals and operational sources/logs are copied exactly. `RAW_SOURCE_INVENTORY.json` distinguishes registered exact copies from PC-only originals.

From this registered result directory:

```bash
sha256sum -c RESULT_SHA256SUMS.txt
```

The outer manifest covers every registered file except itself. Original inner manifests are preserved unchanged; some reference the excluded sign ledgers and cannot be fully checked from this Git tree alone. Full certificate rechecking needs the PC-retained sign ledgers as well.

## Stopped sequence and approved operational change

The original sequence stopped at LAGRANGE_CHECK_FINISH with `PermissionError: /proc/5121/cwd` before packaging, registration or E4 RUN2. Its immutable records and original controller are under `ops/stopped-sequence/`.

This packaging helper omits the failed global /proc/cwd inspection. It retains final-record agreement and checks only recorded operator/control/remaining-child PID identities via /proc/<pid>/stat. This is an operational registration change; no scientific code is executed.

The earlier complete-archive packaging plan is superseded for this registration by the Judge-approved PC-only ledger policy. Old operational source files remain as provenance and are not instructions to rerun them.

## Interpretation

Preservation and registration success do not establish the five-point theorem. BUDGET and mathematical_coverage=false remain recorded. The Judge approval assigns mathematical interpretation to the primary result and chat audit; this independent run neither confirms nor refutes that full claim.
