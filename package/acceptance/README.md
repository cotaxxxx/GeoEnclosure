# Acceptance cases · stage 3

The [registration commit](https://github.com/cotaxxxx/GeoEnclosure/commit/51bfcc7847edf69f90b0f7bc811ecc060ef33e16) at 2026-12-13 18:44:29 JST fixes every header before computation. See [the sampling plan and header digests](REGISTRATION.md). Both problems use the installed public package without modifying its modules. Each problem supplies only definitions and a classifier, including the mathematical predicates it needs.

- [Worked Example 1](lagrange/README.md) counts distinct planar equilibria for each mass. Use `lagrange.cases(backend="stdlib")` on a host without flint. Its three headers are lines 4 through 6 of the registered mass collection.
- [Experiment 2-1](truss_2_1/README.md) counts positions for all loads in each closed cell. In the body of a full ledger, compute the zero-based indices from the lower endpoints by `i=32+32*Px_lo/wx` and `j=32+32*Py_lo/wy`, where wx and wy are the half-widths in the problem definition. File order is lower-child-first DFS.

## Reproduce stage 4 only

Run the Python block from `package/` using python-flint 0.9.0 with FLINT 3.6.0. It checks the registration before any classification, skips every full case, measures the public calls and replays all smoke observations. It needs a fresh output directory. The timer wraps the classifier without changing its decisions. The two mass ranges use separate ledgers per backend.

```python
from functools import partial
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import csv

from geoenclosure import check, cover, ledger
from acceptance.lagrange import problem as lagrange
from acceptance.truss_2_1 import problem as truss

out = Path("stage4-smoke")
collections = [
    (lagrange, "39b84b8cf2d410573d3acc80652027d22d2959c4b048f4dfdb940057ef1e5d6a"),
    (truss, "889fbd0cbcbb42db209a267024cd42ecebef6dbfe5a5619fa4d7801434dad0a0"),
]
jobs = []
for module, digest in collections:
    registered = Path(module.__file__).with_name("headers.jsonl").read_bytes()
    definitions = list(module.cases())
    if (sha256(registered).hexdigest() != digest or
            registered != b"".join(ledger.header_bytes(h) for _, h in definitions)):
        raise ValueError("registration mismatch")
    for name, header in definitions:
        if name.endswith("-full"):
            continue
        classify = module.classify
        if module is truss:
            classify = partial(classify, region=int(name[1]))
        jobs.append((name, header, classify))

out.mkdir()
with (out / "measurements.csv").open("x", newline="", encoding="utf-8") as f:
    rows = csv.writer(f, lineterminator="\n")
    rows.writerow(["case", "calls", "leaves", "claimed", "excluded", "undecided",
                   "classify_ns", "run_ns", "replay_ns", "matches", "ledger_sha256"])
    for name, header, classify in jobs:
        elapsed = []

        def timed(tile):
            start = perf_counter_ns()
            decision = classify(tile)
            elapsed.append(perf_counter_ns() - start)
            return decision

        directory = out / name
        start = perf_counter_ns()
        s = cover.run(header, timed, out=directory)
        middle = perf_counter_ns()
        r = check.verify(directory, leaves=range(s.total.leaves), backend=header.backend)
        end = perf_counter_ns()
        if (directory / "ledger.jsonl").read_bytes().splitlines(True)[0] != ledger.header_bytes(header):
            raise ValueError("output header differs from registration")
        if r.summary != s or len(elapsed) != s.calls or s.calls != header.budget:
            raise ValueError("summary or budget mismatch")
        if any(v != ("INTERVAL_MATCH",)*len(header.problem.probes) for v in r.replay.values()):
            raise ValueError("expected finite observations on every visited leaf")
        rows.writerow([name, s.calls, s.total.leaves, s.claimed.leaves, s.excluded.leaves,
                       s.undecided.leaves, sum(elapsed), middle-start, end-middle,
                       sum(map(len, r.replay.values())), s.ledger_sha256])
        f.flush()
```

## Scope

The four full ledger names are `arb-full`, `stdlib-full`, `r1-full` and `r2-full`. Their declarations are included solely for preregistration and review. Only the research PC may execute them after audit and a separate Judge authorization. The full cases use the same classifiers, header comparison, package driver and verification procedure. Compare outputs with published results only after calculation. Never feed those results back to the classifier. Independent verification and mathematical review remain separate from the built-in checks.
