# Isolated lateral and path testing

Completed 96/96 diagnostic runs. Software failures: 0; integrity failures: 0.
Production treatment enabled: **no**. Collision-free operation established: **no**.

## Results

- Boundary interventions changed one setting on the two vehicles, four/eight seconds before collision. All 12 controls/shams matched; none of the 16 active treatments prevented the target collision.
- Earlier local application preserved vehicle type, route, dimensions and speed factor, and restored original parameters after the vehicle rear exited the junction.
- Some local improvements failed across seeds or loads. The Trinity sublane-preference candidate was rejected as a general fix after new comparisons increased collisions.
- Both signed 0.25-m path shifts introduced a collision in the previously clean Old Airport Road seed. Neither was promoted.
- A copied conflict-plus-entry-yield candidate was tested after adding conflict information alone failed. Its separate fresh-seed/load results are below.

## Matched comparisons

| Area | Seed | Demand | Treatment | Collisions before → after | Completed before → after | Ordinary extra loss, seconds |
|---|---:|---:|---|---|---|---:|
| old_airport_road | 4101 | 1× | pushy_zero | 0 → 1 | 217 → 217 | -192.1 |
| old_airport_road | 4101 | 1× | sublane_zero | 0 → 1 | 217 → 217 | 339.9 |
| old_airport_road | 4101 | 1× | assertive_one | 0 → 0 | 217 → 217 | 392.5 |
| old_airport_road | 4101 | 1× | no_sublane_changes | 0 → 3 | 217 → 217 | 46538.7 |
| old_airport_road | 4102 | 1× | pushy_zero | 2 → 3 | 236 → 236 | 211.7 |
| old_airport_road | 4102 | 1× | sublane_zero | 2 → 1 | 236 → 236 | -213.7 |
| old_airport_road | 4102 | 1× | assertive_one | 2 → 3 | 236 → 236 | 142.5 |
| old_airport_road | 4102 | 1× | no_sublane_changes | 2 → 2 | 236 → 236 | -47.2 |
| trinity | 4101 | 1× | pushy_zero | 7 → 13 | 419 → 419 | -67806.7 |
| trinity | 4101 | 1× | sublane_zero | 7 → 3 | 419 → 419 | -72783.0 |
| trinity | 4101 | 1× | assertive_one | 7 → 8 | 419 → 419 | -68029.1 |
| trinity | 4101 | 1× | no_sublane_changes | 7 → 8 | 419 → 336 | censored |
| trinity | 4102 | 1× | pushy_zero | 6 → 11 | 450 → 450 | 2680.7 |
| trinity | 4102 | 1× | sublane_zero | 6 → 6 | 450 → 450 | -3220.3 |
| trinity | 4102 | 1× | assertive_one | 6 → 16 | 450 → 450 | -1032.2 |
| trinity | 4102 | 1× | no_sublane_changes | 6 → 8 | 450 → 450 | -1733.7 |
| trinity | 4103 | 1× | sublane_zero | 4 → 5 | 420 → 418 | censored |
| trinity | 4103 | 4× | sublane_zero | 58 → 64 | 749 → 775 | censored |
| trinity | 4104 | 1× | sublane_zero | 8 → 3 | 436 → 435 | censored |
| trinity | 4103 | 8× | sublane_zero | 37 → 44 | 566 → 567 | censored |
| trinity | 4104 | 4× | sublane_zero | 43 → 50 | 764 → 736 | censored |
| trinity | 4104 | 8× | sublane_zero | 82 → 71 | 702 → 771 | censored |
| old_airport_road | 4101 | 1× | offset_-0.25 | 0 → 1 | 217 → 217 | 8.6 |
| old_airport_road | 4101 | 1× | offset_0.25 | 0 → 1 | 217 → 217 | -30.0 |
| old_airport_road | 4102 | 1× | offset_-0.25 | 2 → 3 | 236 → 236 | 297.9 |
| old_airport_road | 4102 | 1× | offset_0.25 | 2 → 1 | 236 → 236 | -0.1 |
| old_airport_road | 4101 | 1× | foes_only | 0 → 0 | 217 → 217 | 0.0 |
| old_airport_road | 4101 | 1× | foes_entry_yield | 0 → 0 | 217 → 217 | -99.3 |
| old_airport_road | 4102 | 1× | foes_only | 2 → 2 | 236 → 236 | 0.0 |
| old_airport_road | 4102 | 1× | foes_entry_yield | 2 → 1 | 236 → 236 | 211.5 |
| old_airport_road | 4105 | 1× | foes_entry_yield | 0 → 0 | 155 → 152 | censored |
| old_airport_road | 4105 | 4× | foes_entry_yield | 21 → 14 | 657 → 520 | censored |
| old_airport_road | 4106 | 1× | foes_entry_yield | 1 → 0 | 175 → 174 | censored |
| old_airport_road | 4105 | 8× | foes_entry_yield | 40 → 38 | 654 → 607 | censored |
| old_airport_road | 4106 | 4× | foes_entry_yield | 15 → 12 | 638 → 637 | censored |
| old_airport_road | 4106 | 8× | foes_entry_yield | 39 → 22 | 555 → 551 | censored |
| old_airport_road | 4105 | 1× | foes_entry_yield | 0 → 0 | 186 → 186 | 221.3 |
| old_airport_road | 4106 | 1× | foes_entry_yield | 1 → 0 | 205 → 205 | -135.6 |

## Decision

No treatment is enabled by default. Lateral-preference changes and both path offsets produced collision regressions in matched tests. The Trinity-only candidate also regressed on additional seeds/loads.
The Old Airport Road conflict-plus-entry-yield copy reduced collision records in five of six 900-second fresh-seed/load comparisons and tied the sixth, but completed fewer trips in all six. Lower flow can reduce collision opportunities, so the counts alone do not establish a safer operating policy.
At normal demand, extended pairs fully drained. Extra ordinary-traffic time loss was about +221 seconds for seed 4105 and -136 seconds for seed 4106 (totals across all ordinary vehicles). These mixed delay outcomes and the heavy-load throughput tradeoff prevent a blanket production-fix claim.

## Acceptance boundaries

- All late-boundary single-factor treatments retained the target collision
- Seed 4103 was previously inspected in stress tests; 4104 is additional traffic randomness, not an unseen-area holdout
- Conflict candidate validation uses fresh traffic seeds 4105 and 4106 in an already inspected area
- Collision records are distinct collider/victim/lane triples, not accident frequency estimates
- Ordinary cost is uncensored only when both runs drain and trip populations match
- Network edits exist only in experimental copies; a production correction must be regenerated through the network source pipeline and validated

## Source references

- [TraCI vehicle lane-change parameter behavior](https://sumo.dlr.de/docs/TraCI/Change_Vehicle_State.html)
- [SUMO junction requests and conflict-bit ordering](https://sumo.dlr.de/docs/Networks/SUMO_Road_Networks.html)
- Full machine-readable evidence: `experiments/results/lateral_path_report.json`.
