# RUN_PC — N=8

Order: artificial tests, entrance, solver, reader, identify. Each once.
Production only after audit and Judge approval
(`COORBITAL_N8_CHECK_PREREG_APPROVAL`).

```sh
env --default-signal=INT python3 -B artificial_tests.py
env --default-signal=INT python3 -B entrance_check.py --n 8
env --default-signal=INT python3 -B solver.py --n 8 --outdir runs/n8_solver --cap 100000000
env --default-signal=INT python3 -B reader.py --n 8 --outdir runs/n8_reader --cap 100000000
env --default-signal=INT python3 -B identify.py --n 8 --inputs PLAN_INPUTS.json \
    --solver runs/n8_solver/result.json --reader runs/n8_reader/result.json \
    --out runs/n8_identification.json
```

Exit codes: solver/reader 0 = covered, 3 = cap hit (a recorded
outcome, not a failure to rerun). Ledgers are ledger.jsonl.gz
(id/parent/status/lo/hi); undecided boxes, if any, are in
undecided.jsonl.gz beside result.json.
