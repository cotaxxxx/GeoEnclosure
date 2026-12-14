---
name: Error report
about: A wrong result, a crash, or a document that disagrees with the code
title: "[error] "
labels: ""
---

**Version** (`geoenclosure.__version__`):

**Backend** (`arb` or `stdlib`; for `arb`, the FLINT and python-flint versions):

**Precision** (`p`, bits):

**Python version and operating system:**

**SHA-256 of the ledger header line** (the first line of `ledger.jsonl`, including the final LF; `head -n 1 ledger.jsonl | sha256sum`). Write "none" if there is no ledger:

**Steps to reproduce** (a short script or the exact commands; keep it minimal):

**Expected result:**

**Actual result** (error text, or the numbers you got):

Please do not paste secrets or personal data. All output of this package is DIAGNOSTIC_ONLY.
