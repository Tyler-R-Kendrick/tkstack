# Early looks and guardrail retests

[`search_benchmark.py`](../hill-climb/search_benchmark.py) simulates arms with a
known true effect and runs the real comparison and planner. The control is the
version before this change, and both versions plan their trials. The settings
were fixed on seeds from 700. The results use unseen seeds from 20000. The
[full record](2026-12-31-hill-climb-looks.json) holds every cell.

```sh
python3 evals/hill-climb/search_benchmark.py --control 72e990d --seed 20000 --climbs 40 --runs 1000
```

## True gain reached with 4,000 trials

A quarter of the arms truly help by 1.5 to 5. Means over 40 climbs, with a 95%
interval.

| Cases × reps, arms, noise SD | Before | After | Change |
| --- | ---: | ---: | ---: |
| 12 × 4, 4 arms, 1 | 95.4 ± 2.9 | 146.8 ± 4.6 | +54% |
| 12 × 4, 4 arms, 3 | 72.5 ± 3.2 | 84.1 ± 4.7 | +16% |
| 20 × 3, 8 arms, 3 | 61.3 ± 1.8 | 87.9 ± 4.1 | +43% |
| 30 × 5, 8 arms, 6 | 21.6 ± 1.7 | 36.7 ± 2.5 | +70% |
| 15 × 10, 4 arms, 3 | 25.0 ± 2.2 | 53.7 ± 4.3 | +115% |

With a guardrail, and a quarter of the arms breaking one case by three times the
tolerance:

| Cases × reps, arms, noise SD | Before | After | Broken cases accepted |
| --- | ---: | ---: | ---: |
| 12 × 4, 4 arms, 1 | 69.3 ± 2.6 | 66.2 ± 3.6 | 3 → 0 |
| 12 × 4, 4 arms, 3 | 51.9 ± 3.1 | 49.0 ± 3.8 | 1 → 0 |
| 20 × 3, 8 arms, 3 | 46.6 ± 3.2 | 41.9 ± 2.0 | 12 → 0 |
| 30 × 5, 8 arms, 6 | 16.2 ± 1.6 | 21.2 ± 1.8 | 0 → 0 |
| 15 × 10, 4 arms, 3 | 19.7 ± 1.9 | 30.2 ± 3.0 | 0 → 0 |

Retests cost trials, so small guarded runs climb 4% to 10% slower in exchange for
the 16 broken cases they no longer accept. No useless or harmful arm was accepted
in either version, including when no arm helped.

## One case gets worse

Share of candidates blocked, with tolerance 0.5 and noise SD 0.4. Higher is
better except in the first column.

| Cases × reps | No loss | Loses 0.75 | Loses 1 | Loses 1.5 |
| --- | ---: | ---: | ---: | ---: |
| 5 × 3 | 28% → 37% | 82% → 93% | 93% → 99% | 100% → 100% |
| 20 × 3 | 1% → 1% | 23% → 70% | 50% → 95% | 93% → 100% |
| 60 × 5 | 2% → 0% | 32% → 65% | 73% → 94% | 99% → 100% |

## Error and power

With a true gain exactly at the requirement, the highest acceptance in any of
eight designs was 1.6%, under the declared 2.5%. Before, it was 2.4%. Clear gains
now need far fewer trials: 89 instead of 400 for a gain of 5 over 20 × 10 at SD 4.

Marginal gains are found slightly less often, because part of the allowed error
moved to the early looks. The largest drop was 50% to 39%, for a gain of 5 over
5 × 3 at SD 4. The worst drop at 20 cases or more was 70% to 63%.

## Tried and dropped

- Splitting the error equally across looks: weaker on marginal gains.
- Falling back to the runner-up when the leader fails: no gain in any design.
- Six retests instead of ten: faster climbs, but it missed a loss of twice the
  tolerance in 23% of runs at 20 × 3, against 6% with ten.

## Limits

Noise is Gaussian and independent, and case effects vary with SD 0.5. Real
evaluators can have correlated or heavy-tailed noise. This measures the search
machinery, not the quality of proposals or an improvement in any application.
