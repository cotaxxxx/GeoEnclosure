# RUN_PC — N=9

Order: artificial tests, entrance, solver, reader, identify. Each once.
Production only after audit and Judge approval
(`COORBITAL_N9_CHECK_PREREG_APPROVAL`).

```sh
env --default-signal=INT python3 -B artificial_tests.py
env --default-signal=INT python3 -B entrance_check.py --n 9
env --default-signal=INT python3 -B solver.py --n 9 --outdir runs/n9_solver --cap 100000000
env --default-signal=INT python3 -B reader.py --n 9 --outdir runs/n9_reader --cap 100000000
env --default-signal=INT python3 -B identify.py --n 9 --inputs PLAN_INPUTS.json \
    --solver runs/n9_solver/result.json --reader runs/n9_reader/result.json \
    --out runs/n9_identification.json
```

Exit codes: solver/reader 0 = covered, 3 = cap hit (a recorded
outcome, not a failure to rerun). Ledgers are ledger.jsonl.gz
(id/parent/status/lo/hi); undecided boxes, if any, are in
undecided.jsonl.gz beside result.json.
