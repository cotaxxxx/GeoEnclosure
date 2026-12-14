# Experiment 4-1 · Registration for the primary bundle

2026-12-14 JST · DIAGNOSTIC_ONLY · Parent [GeoEnclosure b744520](https://github.com/cotaxxxx/GeoEnclosure/commit/b7445206e534aeaeeff3de729df30db742ed0607).

The [method](METHOD.md), classifier and driver are fixed with the [six headers](headers.jsonl). No cell was computed before this registration. Header SHA-256 includes the terminating LF. Both Arb jobs and their pilots use python-flint 0.9.0 and FLINT 3.6.0. Precision is 128 bits. Only public package interfaces are used.

| Line | Scope | Backend | κ | SHA-256 |
|---:|---|---|---|---|
| 1 | Full | arb | 1/2 | `5778ae1b5c0f13a1c7776cb5b981cb928f6c689e8a68166b155400abab393aed` |
| 2 | Full | arb | 0 | `4ad435114f6c8d785f3c232c6389a7afedb166d67b1948309b53dff3b1271512` |
| 3 | Pilot | stdlib | 1/2 | `24963f5df8da900d42ae11bd5dbdbd9f15a9160f64888b0491adbcb15c887cee` |
| 4 | Pilot | stdlib | 0 | `90dc1ceefd8cc81faef780050be243993d5a52ada7120e9991e109cbfa7f9b16` |
| 5 | Pilot | arb | 1/2 | `2741f20bfa9af32271382af9531b7046a0fec6915d5707484e10d7010ab01773` |
| 6 | Pilot | arb | 0 | `585e71591923636065e65a5ccd96e4cdd6647327287e3797d09babc80da5d87b` |

The concatenated file has SHA-256 `ea6bc039eaec29b521b66abb3ef4218d3ddcbf3cc6b3b1363d2d5e725261c1db`.

## Shared 24-cell pilot

Use the same indices for each of the two models and each backend. Four corner cells, four central cells and one further cell in each of the 16 blocks of size 16×16 are selected before running.

| Group | Indices (i,j) |
|---|---|
| Corners | (0,0), (0,63), (63,0), (63,63) |
| Central | (31,31), (31,32), (32,31), (32,32) |
| Block row 1 | (4,12), (8,20), (12,35), (6,50) |
| Block row 2 | (24,5), (20,26), (28,42), (17,60) |
| Block row 3 | (35,9), (46,28), (39,37), (43,57) |
| Block row 4 | (53,3), (58,23), (50,44), (61,53) |

For each i,j from 0 through 63 take the closed intervals [−8+i/4,−8+(i+1)/4] and [−4+j/8,−4+(j+1)/8]. Compare the two pilot CSV files per model byte for byte, including reasons and counts. Keep the outer ledger and the CSV separate. The full runs are reserved for Dig on the research PC after explicit Judge approval.
