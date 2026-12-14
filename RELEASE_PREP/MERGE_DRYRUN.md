# Merge dry-run: `astra/ge-package-v0-1-20261213` into `main` (nothing merged, nothing pushed)

- main: `b0aa61b74aec92617d7807942f4e392d77534aaa` ("examples/README: add series 3 and Experiment 3-1"). Astra's branch head: `8a27cbe3e90973eb0656c4352add47a89f36680b`. Merge base: `172e91f6be52cab14dcdb14779320d6e48f75f37`.
- Method: a detached throwaway worktree at main, `git merge --no-commit --no-ff 8a27cbe`, then discarded.

## Result

**No conflicts.** Git reports "Automatic merge went well". The merge adds 49 files (6,439 lines), all under `package/`. Astra's branch changed neither `README.md` nor `examples/README.md` since the merge base, and main's later commits (`1518755`, `b0aa61b`, `172e91f`..) touch only `examples/README.md`, so there is nothing to reconcile mechanically. `.gitignore` is identical on both sides.

Files in conflict: none.

## What main's two README files must still get (after the merge, by hand)

### `README.md` (top level)

1. The "収録物" table has no row for `package/`. Add one: GeoEnclosure package 0.3.0 (diagnostic interval covers with exact rational ledgers; Python ≥ 3.10; stdlib and optional arb), status "research software; output is DIAGNOSTIC_ONLY", linking `package/README.md`, `package/API.md`, `package/LEDGER_FORMAT.md`, `package/CHANGELOG.md`.
2. "ライセンス" lists documents as `standard/`, `note/`, `origin/` Markdown (CC BY 4.0) and code as `reader/`, `note/*.py` (MIT). `package/` is not in either list. State that the package code is MIT (`LICENSE`) and the package documents (`README.md`, `API.md`, `LEDGER_FORMAT.md`, `CHANGELOG.md`) are CC BY 4.0, and that the built ZIP and wheel do not carry the LICENSE file. (The licence of the documents in `package/` is the author's decision; `LICENSE-docs` as written does not name them.)
3. The Zenodo paragraph cites only the main record (10.5281/zenodo.24421364). Keep it; the package has no DOI yet, and `CITATION.cff` and `SECURITY.md` say so. Add pointers to `SECURITY.md` and `CITATION.cff`.
4. "収録物" states the Zenodo record contents as research note, standard and GeoEncloseReader 0.6.0. Make clear that the package is not part of that record.

### `examples/README.md`

1. Rows 2-2 and 3-1 cite the package by branch and commit (`astra/ge-package-v0-1-20261213 @ e59e5f1`, "GeoEnclosure の部品 v0.1" / "v0.2.0"). After the merge, the branch will be deleted or stale; add that the current package is 0.3.0 under `package/` and that the ledger formats 0.1 and 0.2 used by those experiments remain readable by it (see `package/CHANGELOG.md`).
2. Row 2-2 says the verifier reads published Experiment 2-2 ledgers; keep the sentence consistent with `package/README.md` (same claim there, not checkable here).
3. The examples directory on main holds only `maclaurin-jacobi-bifurcation/` and `triaxial-four-curves/`; the experiment bundles are cited by branch name. Decide whether to place them under `examples/` or keep branch references. This is not caused by the merge.

## Not done

Nothing was merged into main, no push to main or to Astra's branch, no force-push.
