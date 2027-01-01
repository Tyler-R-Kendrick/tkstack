# Hill-climb search benchmark

[`search_benchmark.py`](../hill-climb/search_benchmark.py) simulates arms with a
known true effect and runs the real comparison, planner and controller. The
control is the version before this change. Seeds from 9000 were not used while
tuning. The [full record](2026-12-31-hill-climb-search.json) holds every cell.

Run it from revision `72e990d`. The script has since moved to planned trials for
both versions.

```sh
python3 evals/hill-climb/search_benchmark.py --control a29fde9 --seed 9000 --climbs 60
```

## True gain reached with 4,000 trials

A quarter of the proposed arms truly help by 1.5 to 5. The rest do nothing or harm.
Values are means over 60 climbs with a 95% interval.

| Cases × reps, arms, noise SD | Old rule | New rule | New rule with `next` |
| --- | ---: | ---: | ---: |
| 12 × 4, 4 arms, 1 | 36.3 ± 1.8 | 36.7 ± 1.8 | **95.3 ± 2.2** |
| 12 × 4, 4 arms, 3 | 8.1 ± 1.4 | 32.6 ± 2.0 | **67.9 ± 2.8** |
| 20 × 3, 8 arms, 3 | 2.5 ± 0.8 | 21.7 ± 1.1 | **61.6 ± 1.8** |
| 30 × 5, 8 arms, 6 | 0.0 | 6.0 ± 0.7 | **21.5 ± 1.2** |

Planned trials promoted no useless or harmful arm in 3,966 promotions, or when no
arm helped. The new rule with full trials promoted two arms whose true effect was
zero or negative, both at 12 × 4 and SD 3. The old rule promoted none. These climbs
skip confirmation, which exists to catch such cases.

## Decision rule

The old rule compared the mean gain with the noise of a single trial, so more
trials could not help. At noise SD 4 and a required gain of 1, a true gain of 5
over 60 × 5 trials was accepted 0% of the time. It is now accepted 100%. With no
true gain, acceptance stayed at 0%. With a true gain equal to the requirement it
is at most 3.7%.

One setting got slightly worse: with 5 × 2 trials at SD 1, a gain of 3 is
accepted 77% of the time, down from 84%.

## Guardrails: a trade-off

Share of candidates blocked, with tolerance 0.5 and noise SD 0.4:

| Cases × reps | No loss, old → new | One case loses 1 | One case loses 3 |
| --- | ---: | ---: | ---: |
| 5 × 3 | 28% → 23% | 96% → 93% | 100% → 100% |
| 20 × 3 | 70% → 3% | 98% → 50% | 100% → 100% |
| 60 × 5 | 74% → 2% | 100% → 73% | 100% → 100% |

The old rule caught moderate losses because it blocked most candidates,
including harmless ones. The new rule can miss a moderate loss in one of many
cases. It lists those cases in `guardrail_watch`. Fresh retests later
[removed this trade-off](2026-12-31-hill-climb-looks.md).

## Repeated promotion

From one frozen configuration with six holdout cases, the old controller
completed 1 of 3 confirmed promotions, then refused the used cases. With
`per_round: 2` the new one completed 3 of 3.

## Limits

Noise is Gaussian and independent, and case effects vary with SD 0.5. Real
evaluators can have correlated or heavy-tailed noise. This measures the search
machinery, not the quality of proposals or an improvement in any application.
