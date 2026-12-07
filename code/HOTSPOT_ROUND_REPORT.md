# Hotspot follow-up, stable-plan fine-tuning and ambulance tests

Completed 94/94 planned worker runs. Failures: 0; integrity findings: 0.
Existing Wind Tunnel protection retained: True. New plans enabled: no. Fine-tuned models promoted: no.

## Collision investigation

- Ranked the remaining Old Airport Road collision records on the accepted protected-turn plan. Counts are not normalized by traffic exposure.
- Reproduced nominal Doddanekundi and heavy-load Yamlur cases with four matching in-process continuation controls.
- Tested each additional protected turn separately and together, then the combined plan at 1×, 2×, 4× and 8× demand on seeds 4107 and 4108.
- Kept the combined plan experimental because local hazard reductions coexist with collisions elsewhere and lower throughput.

| Seed | Demand | Collision records current → combined | Completed current → combined |
|---:|---:|---|---|
| 4107 | 1× | 0 → 0 | 208 → 208 |
| 4107 | 2× | 4 → 2 | 399 → 386 |
| 4107 | 4× | 10 → 9 | 481 → 426 |
| 4107 | 8× | 30 → 12 | 607 → 553 |
| 4108 | 1× | 2 → 1 | 237 → 237 |
| 4108 | 2× | 2 → 3 | 345 → 339 |
| 4108 | 4× | 17 → 18 | 553 → 538 |
| 4108 | 8× | 18 → 17 | 610 → 580 |

## Three-seed fine-tuning pilot

Training uses the accepted Wind Tunnel-only plan. The input route is separate from the 4107/4108 evaluation cohorts. Checkpoints remain in the experiment folder.
- Seed 11: 1024 steps; 8 actionable focused decisions; 183/7168 corridor rule comparisons differed; checkpoint roundtrip passed.
- Seed 22: 1024 steps; 6 actionable focused decisions; 161/7168 corridor rule comparisons differed; checkpoint roundtrip passed.
- Seed 33: 1024 steps; 12 actionable focused decisions; 173/7168 corridor rule comparisons differed; checkpoint roundtrip passed.

## Evaluation on identical cohorts

Cells show completed trips / distinct collision records. Normal-demand runs allow an 1800-second horizon; load tests use 900 seconds. Unfinished traffic remains in the source results.

| Traffic seed | Demand | Local max-pressure | Message-aware max-pressure | Fine-tuned 11 | Fine-tuned 22 | Fine-tuned 33 |
|---:|---:|---|---|---|---|---|
| 4107 | 1× | 208 / 0 | 208 / 0 | 208 / 0 | 208 / 0 | 208 / 0 |
| 4107 | 4× | 449 / 17 | 458 / 19 | 449 / 17 | 458 / 19 | 458 / 19 |
| 4107 | 8× | 607 / 30 | 607 / 30 | 607 / 30 | 607 / 30 | 607 / 30 |
| 4108 | 1× | 237 / 1 | 237 / 2 | 237 / 1 | 237 / 2 | 237 / 2 |
| 4108 | 4× | 510 / 14 | 553 / 17 | 510 / 14 | 553 / 17 | 553 / 17 |
| 4108 | 8× | 604 / 19 | 610 / 18 | 604 / 19 | 610 / 18 | 610 / 18 |

## Decision-focused follow-up

The existing focused environment skips forward between meaningful rule disagreements. The pilot also uses undiscounted event steps (gamma=1, GAE=1) and a fresh optimizer initialized from the original policy weights. Time-limit bootstrap behavior is retained. These differences prevent attributing outcomes to filtering alone.
- Seed 11: 211/256 actionable starts (82.4%); 14315 simulated seconds; visited {'cluster_4703745979_6884057005': 45}.
- Seed 22: 216/256 actionable starts (84.4%); 12795 simulated seconds; visited {'cluster_4703745979_6884057005': 40}.
- Seed 33: 215/256 actionable starts (84.0%); 13110 simulated seconds; visited {'cluster_4703745979_6884057005': 41}.

| Traffic seed | Demand | Focused 11 completed / collisions | Focused 22 | Focused 33 |
|---:|---:|---|---|---|
| 4107 | 1× | 208 / 0 | 208 / 0 | 208 / 0 |
| 4107 | 4× | 458 / 19 | 458 / 19 | 458 / 19 |
| 4107 | 8× | 607 / 30 | 607 / 30 | 607 / 30 |
| 4108 | 1× | 237 / 2 | 237 / 2 | 237 / 2 |
| 4108 | 4× | 553 / 17 | 553 / 17 | 553 / 17 |
| 4108 | 8× | 610 / 18 | 610 / 18 | 610 / 18 |

## Paired ambulance checks

Checkpoint 11 was chosen for this integration check before seeing evaluation outcomes. Priority off/on use the same regular demand and ambulance route. Recovery uses the existing 30-second stability criterion.

| Route | Model | Ambulance duration off → on, s | Ordinary extra loss, s | Collision records off → on | Recovery minutes |
|---|---|---|---:|---|---:|
| wind_tunnel | frozen_s11 | 129.0 → 110.0 | 156.8 | 0 → 0 | 0.0 |
| wind_tunnel | finetuned_s11 | 129.0 → 110.0 | 156.8 | 0 → 0 | 0.0 |
| doddanekundi | frozen_s11 | 93.0 → 93.0 | 0.0 | 0 → 0 | 0.0 |
| doddanekundi | finetuned_s11 | 93.0 → 93.0 | 0.0 | 0 → 0 | 0.0 |
| yamlur | frozen_s11 | 165.0 → 143.0 | 361.1 | 0 → 0 | 1.5666666666666667 |
| yamlur | finetuned_s11 | 165.0 → 143.0 | 361.1 | 0 → 0 | 1.5666666666666667 |

## Interpretation and limits

- Simulation cohort counts are not exposure-normalized real-road collision risk
- Combined-plan local improvements coexist with global collision/throughput regressions; no blanket safety claim
- Fine-tuning is 1024 steps per seed in Old Airport Road only; not convergence, balanced multi-area retraining, or a forgetting check
- Decision-focused training is 256 steps per seed, visiting the one eligible ISRO message-linked junction; training distribution, optimizer and episodic discount settings differ
- The decision-focused pilot uses gamma=1/GAE=1 with SB3 default time-limit bootstrap behavior, not a verified finite-horizon Monte Carlo objective
- Evaluation compares three fine-tuned policies with both rule baselines. Frozen traffic-seed references do not provide a matched initial-policy comparison for every training seed
- Traffic seeds and areas have now been inspected; this is not pristine held-out validation
- Censored delay comparisons must not be treated as all-trip delay; ambulance checks cover three constructed real-network routes

Conventional sampling had very few actionable decisions. Focused sampling increased that fraction, but uses more simulated time and a narrower junction distribution. All evaluated fine-tuned policies matched a classical baseline in completion, collisions, teleport counts, queues, per-vehicle losses, clearance extension and signal changes. The focused policies matched message-aware max-pressure in every tested cohort. No additional performance benefit was demonstrated, and no new policy is promoted.

Machine-readable evidence: `experiments/results/hotspot_round_report.json`. Individual checkpoints and logs: `E:\final yr project\zorvik-plume-7q\code\experiments\results\stable_plan_pilot\5c2d2ca9b28e`.
