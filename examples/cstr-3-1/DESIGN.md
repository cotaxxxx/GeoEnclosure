# Experiment 3-1 · Primary bundle design and registration

2026-12-13 · Astra · DIAGNOSTIC_ONLY · [Model specification](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/af81e18ae1bfbd555ccd5fe82140c812dd443e69/docs/cstr_3_1_20261213/DESIGN_EXPERIMENT_3_1_20261213.md) · [Request](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/af81e18ae1bfbd555ccd5fe82140c812dd443e69/docs/ge_tool_20261213/REQUEST_ASTRA_GE_PACKAGE_EXP_LOG_AND_3_1_20261213.md)

This design and the complete headers below precede any evaluation of the two models. The stage E audit records prior disclosure of a qualitative clue about a count. The Judge authorized continuation. The classifier takes no reference counts, upper bound on the number of states, candidate list, boundary curve or lookup table as input. No literature search or inspection of the separate checker is part of this work.

## 1. A scalar equation for all real states

Write t = ln Da and c = 1 + β, so Da = exp(t) > 0 and c ≥ 1. The `series` problem uses B = 15, S = 1/20, κ = 1/2 and α = 2. At any real θ set

- u = exp(t+θ), v = exp(t+θ/2)/20,
- X = u/(1+u) = 1/(1+exp(−t−θ)),
- Y = v/(1+v) = 1/(1+20 exp(−t−θ/2)).

The first balance gives (1+u)x1 = u. Its reaction term is x1 = X. The second gives (1+v)x2 = X, hence x2 = X(1−Y) and v x2 = X Y. The heat balance reduces to

**F(θ) = R(θ) − c θ = 0**, where R = 15 X (1+2Y).

Conversely any real zero of F gives these unique concentrations and satisfies all three balances by substitution. Both denominators are strictly positive. No clipping of the original state space is assumed. The `single` model uses only the first reaction and its heat balance. Drop x2 and set Y identically zero in the scalar formulas.

For every finite real θ, 0 < X < 1, and in the series model 0 < Y < 1. Hence 0 < R < T with T = 45 for series and T = 15 for single. Every zero is strictly inside (0,T), since c ≥ 1. The signs F(0) > 0 and F(T) < 0 are uniform. Search the closed interval [0,T]. Each distinct temperature zero counts exactly once.

## 2. Certify a direction only where a zero could lie

The derivatives with t, β fixed are X′ = X(1−X) and Y′ = Y(1−Y)/2, including Y = 0. Thus

- H = R′/R = 1−X + Y(1−Y)/(1+2Y),
- D = θ H − 1,
- **at a zero**, F′ = c D.

Only the last identity uses F = 0. Strict D at every possible zero of a strip fixes the crossing direction there. No monotonicity of F away from those zeros is required.

For a closed parameter cell and a closed temperature strip I, use GeoEnclosure 0.2.0 interval arithmetic on the Arb backend at 128 bits. All exponential arguments are within [−45,12]. Evaluate X and Y by the reciprocal forms above. Let W = c I/15. At any zero W = X(1+2Y). Intersect the interval for X with W/(1+2Y). In series also intersect Y with (W/X−1)/2 using the contracted positive X, then contract X once more with the new Y. An empty intersection certifies no zeros. Otherwise evaluate D with the contracted intervals. Strictly positive D gives an upward strip, strictly negative D a downward strip. An oriented strip may contain no zeros.

For unresolved strips from depth 8, also try the following zero exclusion. F increases in t and is nonincreasing in β on [0,T]. Its minimum and maximum at fixed θ therefore occur at corners (t_lo,β_hi) and (t_hi,β_lo). At either corner, |X′|, |X″| ≤ 1/4, |Y′| ≤ 1/8 and |Y″| ≤ 1/16. In the series case

`|F″| ≤ 15 (3/4 + 4·(1/4)·(1/8) + 2/16) = 15`.

For single use 15/4. For I = [a,b], the linear interpolation error is at most M(b−a)²/8 by the second derivative remainder, where M is the corresponding bound. If both minimum-corner endpoint residuals exceed this error, F is positive throughout. If both maximum-corner endpoint residuals are below its negative, F is negative throughout. Reusing exact dyadic corner arguments is permitted. No sign follows from an inconclusive test.

## 3. Account for all zeros without counting a shared endpoint twice

Bisect unresolved temperature strips at exact midpoints, lower half first. Each accepted strip is empty, upward or downward. Merge adjacent strips of the same kind, forming closed runs. At a join between distinct kinds there can be no zero for any parameter in the cell. One neighbor either excludes zeros there or the two orientations would force opposite strict derivative signs at the same zero. At a join, F is continuous and nonzero over the connected parameter cell. Its sign at the single corner (t_lo,β_lo) therefore suffices for the whole cell. Use a strict interval sign there. At 0 and T use the analytic signs from §1.

Fix any parameter in the cell. In an oriented run all zeros are simple, each with the same crossing direction. They are finite because an accumulation point in this compact run would be a non-simple zero. Two successive crossings in the same direction would require another zero between them. Thus each run contains at most one zero. Opposite endpoint signs give exactly one by continuity, equal signs give none. An empty run gives none. Check orientation against the endpoint signs and stop on any contradiction. These arguments hold on all edges as well. A zero on a seam inside a merged run is counted only once.

A possible multiple zero cannot pass the strict test where it lies. Never infer a count from a change of sign alone on an unresolved strip. Stop the cell at the first unresolved strip at depth 26 (`DEPTH`, root depth 0) or before visit 513 (`INNER_LIMIT`, including internal strip nodes). If a required join sign cannot be certified use `SIGN`. Any such cell is undecided for the whole cell. No point count is assigned to it. Exceptions and logical contradictions stop the run. There are no prior exclusions or supplementary parameter subdivisions.

## 4. Parameter cells, output and budget

The axes in order are t ∈ [−12,−2] and β ∈ [0,5/2]. The exact cell widths are 5/32 and 5/128. Split t to its target width, then β to its target width. The outer search uses the package driver and charges 2 n² − 1 calls for an n by n window, including every internal split. Each full model uses 8,191 calls for 4,096 closed cells, six bisections per axis. Include shared edges in both neighbors. Each ledger has its own denominator. Use `roots=k` for the number of distinct real states and retain every undecided reason. The analytic signs guarantee at least one state.

Use separate output directories for series and single with `ledger.jsonl`, `CLAIMS.md` and `cells.csv`. Order CSV rows by zero-based (i,j) in the original grid. Use the nine columns `i,j,t_lo,t_hi,beta_lo,beta_hi,status,count,reason`, reduced rational strings and LF. Use `COUNTED` with a positive integer and empty reason or `UNDECIDED` with empty count and the ledger reason. Cross-check every row against a leaf and the exact original grid. Record temperature work and the run joins separately for diagnosis. The six declared probes replay Da, c, F(0), F(T/2), D(T/2) and F(T) on each whole cell. They check the formula and scale. Probe agreement alone cannot attest to the strip cover or the count.

## 5. Frozen inputs and timing plan

Use the [stage E package](https://github.com/cotaxxxx/GeoEnclosure/tree/b245c56e4f7412e685147155ce5f130f4c136337/package) at `b245c56e4f7412e685147155ce5f130f4c136337`, python-flint 0.9.0 and FLINT 3.6.0. The declarations in [problem.py](problem.py) use the public package API. Compare generated header bytes including final LF to the registration before any classification.

| Registered input | SHA-256 |
|---|---|
| [series.jsonl](registered/series.jsonl) | `43e8768713dc74eb703fdd38629c314da1d6d3a8e6e57fc89757cd576714d6ec` |
| [single.jsonl](registered/single.jsonl) | `6d7166be0444d93592cdc26e4e3838275ccc6b996968296896e89c2873a87995` |
| [Package source hashes](registered/package.sha256) | `8a4f0fe40ee832cc6b8609fb8b810ffd8f719f6fb0d651e1129500fdaf080411` |

Each JSONL collection contains 22 independent headers. Line 1 is the entire plane for the research PC only. Lines 2–21 are one-cell windows containing the centers of a 5 by 4 stratification, choosing the higher index when a center is on a grid line. In lexicographic order take i in {6,19,32,44,57} and j in {8,24,40,56}. Line 22 is the 2 by 2 patch with lower indices (31,31). These 24 distinct cells per model are fixed in advance. The patch exercises both split axes, shared faces and global indexing.

Time terminal classification separately from ledger production, replay and CSV checks. Project each model from 4,096 times the mean of the 20 stratified terminal times. Add 4,096 times the per-cell nonterminal overhead in the patch, including splits and output verification. Report an alternative using all 24 terminal timings and discuss uncertainty. Never extrapolate counts. Stop after the small run and estimate. Full execution is a separate, single research-PC run by Dig after authorization.
