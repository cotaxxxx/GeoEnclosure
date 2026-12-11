# Equal-mass 1+7 coorbital primary bundle

**Current status: v2 ENTRY PASS, all 18 conditions. Awaiting audit and separate research-PC execution approval.**
AMENDMENT.md records Judge ruling 12a36b88ce6186d5441ce97ca7d305139535452b:
the fixed regular-heptagon entry radius is 2^-18 turns in both charts A and O.
The complete v1 code, preregistration, STOP observations and original archive are preserved
unchanged in development/v1_entry_stop/. The artificial tests are not rerun.
The v2 entry was measured once under frozen code commit b33e32bb077bbb4e5ff16dedd489dda4a6d33c6a.
Both paths certify the regular heptagon at radius 2^-18 with contraction bounds
0.5832268917928047 (A) and 0.1717684755532609 (O), with strict inclusion.
REPORT.md contains the 18 results; CODE_NOTES.md retains the v1 artificial-test history.
The commands below still require an audit and a separate Judge execution approval.

DIAGNOSTIC_ONLY. This bundle tests whether there are exactly five collision-free angular classes modulo rotation, reflection and relabeling. It does not address positive satellite masses or dynamical stability.

Read LITERATURE.json, PLAN.md, DERIVATION.md, PLAN_INPUTS.json and CODE_NOTES.md. The literature and preregistration were separate commits before code. The Newtonian N=7 global search has not been run on the preparation machine.

## Local validation

The preserved artificial records are in synthetic_results/. Known Newtonian N=3: naive 362 and Geo 38 decisions, both three classes and VERIFIED by the reader. The additional manufactured seven-satellite linear model completed for Geo in 198 decisions but stopped at 8192 for naive. The aggregate synthetic test honestly remains FAIL for that unmet completion forecast; its partial tree is verified and no total count is asserted.

The one-time entry checks the five local six-dimensional witnesses, their separation, the bracket for theta_a, the regular heptagon in both charts, and one fixed force comparison. entry.py verify only checks saved records; it does not remeasure. The measured result and code commit are recorded in entry_results/ after the frozen code commit.

## Research-PC procedure

Run only after the independent audit and a separate Judge execution ruling. One bundle at a time, each of the four stages exactly once, in the order below. Do not rerun entry.py measure. Use a fresh output directory for each stage. Set JUDGE_EXECUTION to the approved full 40-character execution-ruling commit, not the preregistration ruling.

```bash
sha256sum -c SHA256SUMS.txt
env --default-signal=INT OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B entry.py verify
env --default-signal=INT OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B n7_pc_runner.py solver naive results/naive --judge-execution "$JUDGE_EXECUTION"
env --default-signal=INT OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B n7_pc_runner.py reader naive results/naive_reader --source results/naive --judge-execution "$JUDGE_EXECUTION"
env --default-signal=INT OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B n7_pc_runner.py solver geo results/geo --judge-execution "$JUDGE_EXECUTION"
env --default-signal=INT OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B n7_pc_runner.py reader geo results/geo_reader --source results/geo --judge-execution "$JUDGE_EXECUTION"
```

Create the parent results directory before running. Each result includes status, decision count, CPU/wall time, remaining boxes and their depth/volume statistics. COVERED plus VERIFIED is required for a total class count. BUDGET and PARTIAL_VERIFIED have count=null. BUDGET is an expected possible comparison outcome and exits 0 so the next approved stage can proceed. Interrupted/invalid runs exit 2 and must be retained. A 40-character string check is an operator guard, not verification of the Judge ruling's contents; the operator must read the ruling before launch.

No automatic retry, parallel stage execution or run on the preparation machine is authorized by these commands. Do not alter settings after seeing results. Preserve all failures and raw ledgers.
