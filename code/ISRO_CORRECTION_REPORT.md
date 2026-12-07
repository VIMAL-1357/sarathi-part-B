# ISRO collision correction

## Reproduced cause

On the earlier single-turn-path candidate, seed 4107 reproduces the ISRO collision at 686–687 seconds. Both vehicles are bikes, h8_172 (turning, link 8) and h8_193 (straight, link 7), starting side by side in lane 1259587206_1. They overlap immediately after the signal changes to GGGrrrGGg. This is a same-approach diverging-movement conflict, not an oncoming-traffic collision or a missing all-red transition.

Two in-process continuations from 674 and 682 seconds matched the initial state and full recorded trajectory and reproduced both collision ticks. The diagnostic worker now binds an explicitly validated experimental manifest before importing scenario configuration; default diagnostics retain their original selection.

## Correction tested

Link 8 receives an isolated protected green, separating it from all straight movements. Existing yellow, all-red, rear-clearance checks and maximum-green enforcement remain active. The original static cycle length is retained. No driver parameters, filtering, collision checking, class mix or routes are changed. Two variants were tested: ISRO protection on the production Wind-only plan, and the same protection on the previous single-path candidate. These remain experimental pending the results below.

## Identical-cohort regression and load results

| Seed | Load | Variant | Corridor collisions production → candidate | Completed production → candidate | Candidate drained | ISRO collision records |
|---:|---:|---|---:|---:|---|---:|
| 4107 | 1× | isro | 0 → 0 | 208 → 208 | True | 0 |
| 4107 | 1× | single_isro | 0 → 0 | 208 → 208 | True | 0 |
| 4107 | 4× | isro | 10 → 18 | 481 → 436 | False | 3 |
| 4107 | 4× | single_isro | 10 → 13 | 481 → 438 | False | 1 |
| 4107 | 8× | isro | 30 → 24 | 607 → 596 | False | 4 |
| 4107 | 8× | single_isro | 30 → 17 | 607 → 564 | False | 1 |
| 4108 | 1× | isro | 2 → 1 | 237 → 237 | True | 0 |
| 4108 | 1× | single_isro | 2 → 1 | 237 → 237 | True | 0 |
| 4108 | 1× | control | 2 → 2 | 237 → 237 | True | control |
| 4108 | 4× | isro | 17 → 15 | 553 → 518 | False | 1 |
| 4108 | 4× | single_isro | 17 → 17 | 553 → 398 | False | 1 |
| 4108 | 4× | control | 17 → 17 | 553 → 553 | False | control |
| 4108 | 8× | isro | 18 → 18 | 610 → 473 | False | 0 |
| 4108 | 8× | single_isro | 18 → 19 | 610 → 564 | False | 0 |
| 4102 | 1× | isro | 1 → 1 | 236 → 236 | True | 0 |
| 4102 | 1× | single_isro | 1 → 1 | 236 → 236 | True | 0 |

## Promotion checks

isro: rejected for default activation
- 002_isro_s4107_d4: ISRO collision remains
- 002_isro_s4107_d4: corridor collision increase
- 002_isro_s4107_d4: fewer completed trips
- 004_isro_s4107_d8: ISRO collision remains
- 004_isro_s4107_d8: fewer completed trips
- 004_isro_s4107_d8: more teleports
- 009_isro_s4108_d4: ISRO collision remains
- 009_isro_s4108_d4: fewer completed trips
- 012_isro_s4108_d8: fewer completed trips
- 012_isro_s4108_d8: more teleports

single_isro: rejected for default activation
- 003_single_isro_s4107_d4: ISRO collision remains
- 003_single_isro_s4107_d4: corridor collision increase
- 003_single_isro_s4107_d4: fewer completed trips
- 005_single_isro_s4107_d8: ISRO collision remains
- 005_single_isro_s4107_d8: fewer completed trips
- 005_single_isro_s4107_d8: more teleports
- 010_single_isro_s4108_d4: ISRO collision remains
- 010_single_isro_s4108_d4: fewer completed trips
- 013_single_isro_s4108_d8: corridor collision increase
- 013_single_isro_s4108_d8: fewer completed trips
- 013_single_isro_s4108_d8: more teleports
- 015_single_isro_s4102_d1: more teleports

All failed physical outcomes are retained. Heavy-load cases stop at 900 seconds, so completed-trip delay is censored while vehicles remain. Collision counts are cohort measurements, not real-road safety probabilities. Passing software checks does not imply collision-free traffic. This campaign uses already-inspected traffic seeds; it is regression testing, not pristine held-out validation.

## Turn-aware alignment follow-up

The scenario builder now renders `lc_turn_alignment_distance_m` as SUMO `lcTurnAlignmentDistance`. Missing keys preserve the default behavior; explicit zero is rendered correctly. Unit tests cover zero and 60 m values. SUMO [documents this option](https://sumo.dlr.de/docs/Definition_of_Vehicles,_Vehicle_Types,_and_Routes.html) as adapting lateral alignment near an upcoming turn. The 60 m value is an exploratory assumption, not field calibration.

Two in-process probes failed before a treatment could be compared: installed SUMO 1.29.0 does not expose this parameter through `vehicle.getParameter` for SL2015. Both failures and logs remain in `experiments/results/isro_correction/3dedc976f1cf/alignment_probe.json`; neither is counted as a passing physical test. The follow-up uses native vehicle-type XML from the start instead.

Only the alignment attribute changes in generated vehicle types; the experiment asserts that all other vehicle attributes and the traffic-class distribution match their source. Both the production Wind-only network and the earlier single-path network are tested, without an extra ISRO signal phase. Explicit-zero profiles provide unchanged controls.

| Seed | Load | Profile | Corridor collisions production → candidate | Completed production → candidate | Candidate drained | ISRO collision records |
|---:|---:|---|---:|---:|---|---:|
| 4107 | 1× | wind_alignment_60 | 0 → 0 | 208 → 208 | True | 0 |
| 4107 | 1× | single_alignment_60 | 0 → 0 | 208 → 208 | True | 0 |
| 4107 | 1× | alignment_sham | 0 → 0 | 208 → 208 | True | 0 |
| 4107 | 4× | wind_alignment_60 | 10 → 9 | 481 → 442 | False | 1 |
| 4107 | 4× | single_alignment_60 | 10 → 13 | 481 → 445 | False | 1 |
| 4107 | 8× | wind_alignment_60 | 30 → 22 | 607 → 594 | False | 1 |
| 4107 | 8× | single_alignment_60 | 30 → 22 | 607 → 602 | False | 0 |
| 4108 | 1× | wind_alignment_60 | 2 → 2 | 237 → 237 | True | 0 |
| 4108 | 1× | single_alignment_60 | 2 → 1 | 237 → 237 | True | 0 |
| 4108 | 4× | wind_alignment_60 | 17 → 18 | 553 → 553 | False | 3 |
| 4108 | 4× | single_alignment_60 | 17 → 19 | 553 → 585 | False | 3 |
| 4108 | 4× | alignment_sham | 17 → 17 | 553 → 553 | False | 4 |
| 4108 | 8× | wind_alignment_60 | 18 → 20 | 610 → 502 | False | 0 |
| 4108 | 8× | single_alignment_60 | 18 → 22 | 610 → 657 | False | 1 |
| 4102 | 1× | wind_alignment_60 | 1 → 4 | 236 → 236 | True | 0 |
| 4102 | 1× | single_alignment_60 | 1 → 0 | 236 → 236 | True | 0 |

## Final outcome

The isolated link-8 green removes the reproduced ISRO divergence conflict in the nominal regression. Neither signal nor alignment candidates qualify for default activation because the full-corridor heavy-load regressions remain. Production stays unchanged.

All 16/16 native alignment workers passed software checks. Explicit-zero controls matched all six recorded physical metrics: True. Frozen alignment input changes: []. There are 32 completed signal/alignment cohort workers, two exact continuation controls and one diagnostic capture; the two failed runtime probes are retained separately. All 77 unit tests passed.

The separate-green correction addresses one reproduced same-approach overlap. Under heavy demand other ISRO collisions involve links 3–5, which this link-8 correction does not separate. A corridor-wide collision-free claim is therefore unsupported. Follow-up needs movement-by-movement geometry and lateral-position checks on those remaining conflicts; additional PPO training alone would not establish correct microscopic vehicle behavior.

All 27 final engineering checks passed; source report: `experiments/results/engineering_checks/20261207T053935813325Z/report.json`. Final rechecking of both campaign input manifests found no changed inputs. Engineering checks passing do not override the recorded physical load-test failures.
