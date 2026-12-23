# Paired strength inference

`arena/run.py` runs each opening with the candidate playing both colors. Engine executables, network bytes, options and opening manifests are frozen. A crash, protocol failure, illegal move or time loss is an outcome, not a removable outlier. Each game is journaled before its pair, allowing an interrupted second game to resume without repeating the completed first game. Unfinished ply-limit games remain visible and prevent a complete-sample claim.

`arena/statistics.py` converts each completed pair to its mean candidate score. When an opening is repeated, all its pairs form one bootstrap cluster. Treating repeated deterministic openings as new independent evidence would narrow the interval incorrectly. Bootstrap resampling draws opening clusters with replacement and divides summed scores by summed pair counts, preserving the observed game weighting. Twenty thousand resamples with seed 104729 define the percentile interval.

For score probability p, relative Elo is `400 log10(p/(1-p))`. This monotone transformation carries score uncertainty into rating uncertainty. At score endpoints the interval is unbounded. The first neural diagnostic yielded a relative estimate of -416.6 Elo, with an unbounded lower limit and upper limit -254.7, over twelve independent opening clusters. These are conditional diagnostic differences at a 2000-node budget, not an absolute rating or a full campaign result.

`verification/verify.py` independently replays games and recomputes cluster statistics. Summary pass flags have no authority. Stockfish's configured strength settings are reference conditions; they do not automatically calibrate an absolute rating for another engine or time control.

## Independent replay of complete campaigns

`verification/strength.py` streams paired journals, independently checks opening schedule, actual move observations, result colors and every recorded principal variation, then recomputes opening-cluster statistics. New journals retain the exact UCI position/history and go command with monotonic start/end timestamps. Full verification checks those commands against the frozen time and resource policy and the actual preflight option declarations. The classical control must use the same executable and unrelated search options with neural evaluation disabled.

Derived floating-point Elo transforms allow 1e-8 absolute arithmetic tolerance; counts and censored endpoint strings remain exact. This accommodates independent summation rounding without changing any statistically meaningful endpoint. Full contribution verification refuses protocols below 2000 pairs, estimated gain 50 or a strictly positive lower limit. A censored all-win estimate can satisfy the endpoint only when its independently guarded lower interval does. Failed contribution is an explicit rejection with its observed statistics retained.

The checker separately reproduced the warm unrestricted Stockfish all-loss sample, the strength-limited sample and the negative larger neural pilot. Synthetic integration campaigns exercise rejections for malformed PVs, changed actual go budgets, swapped colors and missing raw observations. Synthetic games remain integration evidence and never count as measured engine strength.

## Contrasts between two matched campaigns

The standalone, read-only `arena.compare` diagnostic compares the match
scores of two finished campaigns evaluated on the same openings. It checks
the declared pair counts, journal identities, complete color-reversed games, opening identities,
initial positions, opening moves and repeat counts. It refuses missing
or mismatched clusters instead of silently comparing a favorable subset.
It streams each journal, retaining opening-cluster totals rather than all
recorded moves in memory.
First independently replay each campaign as usual; this tool does not
authenticate the source or verify played moves.

For each shared opening, let L and R be the summed game points and n the
number of games in each campaign. The contrast is sum(L − R) / sum(n).
A bootstrap draw keeps both campaigns' scores and all repeats of an opening
together. The existing 20,000-resample, seed-104729 convention applies; if
the distribution collapses, the guard uses a weighted Hoeffding radius for
a contrast in [−1, 1]. This is a conditional opening-sample interval, not
a guarantee of population coverage or an absolute Elo measurement.

The report also includes:

- A counterfactual independent-campaign bootstrap standard deviation, solely
  to reveal the effect of shared openings. This is not a second valid interval.
- The minimum and maximum contrast after omitting one opening family, an
  influence diagnostic (not a confidence interval).
- Exact score contrast bounds if every time-loss game could instead be a
  win or loss. Actual forfeits remain in the observed result; this is not
  evidence of what would have happened without time losses.

### Reproduction with the v0.1.0 release data

Unpack the published [strength archive](https://github.com/Aneesh495/caissa/releases/tag/v0.1.0)
and check its SHA-256 against the release's SHA256SUMS
(`70a79ed74fce151dcc7e3d36a237d5526f046ec09d87d759515a158ae8095cee`).
After the existing independent replay, run:

```sh
evidence=caissa-0.1.0-strength
python -m arena.compare "$evidence/skill0" "$evidence/full"
```

Reanalysis of all 192 recorded games (48 matched opening families, two
colors per setting):

| Diagnostic | Result |
|---|---:|
| Score, Skill Level 0 | 96.875% |
| Score, unrestricted | 16.146% |
| Matched contrast | +80.729 percentage points |
| Matched 95% percentile interval | [71.875, 88.542] pp |
| Paired bootstrap standard deviation | 4.310 pp |
| Counterfactual independent standard deviation | 4.002 pp |
| Leave-one-opening-out range | [80.319, 82.447] pp |
| Score contrast under arbitrary time-loss recoding | [80.729, 84.896] pp |

The independent resampling calculation understated the matched bootstrap
standard deviation by about 7% in this dataset. This is not a universal
direction: positive correlation between the two campaigns can instead make
matched comparisons more precise. The four unrestricted-opponent time losses
cannot erase the observed contrast under any binary recoding. No new games
were played; the reported conditions, original summaries, acceptance
criteria and calibration limitations are unchanged.
