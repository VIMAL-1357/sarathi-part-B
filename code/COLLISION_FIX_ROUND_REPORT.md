# Collision correction round

No corridor-wide correction qualified for default activation. Optional demand-aware rotation is shell-owned and remains disabled. Yielding changes remain experimental: reducing collisions also reduced heavy-load throughput. Filtering and collision detection remain enabled.

## Implemented correction

At maximum green, optional `safety.demand_aware_rotation` skips empty protected movements while retaining cyclic service among demanded movements. If only the current movement has demand, it still goes through full yellow/all-red and rear-clearance checks before restarting. Moving vehicles count by their actual next route edge; downstream pressure cannot erase demand. This is implemented in the shared SafetyShell for both Gym and standalone controllers. Default is false, and two-green programs retain legacy rotation.

## Controlled experiments

All 20 rotation cases and 9 yielding cases completed with software checks passing and unchanged frozen source/scenario inputs. Physical failures remain visible. Rotation references use the corresponding Wind-only or three-protected-turn plan; yielding references use the three-protected-turn plan, not the production Wind-only plan.

### Rotation

| Treatment | Seed | Load | Collisions reference â†’ candidate | Completed reference â†’ candidate | Drained candidate |
|---|---:|---:|---:|---:|---|
| wind_rotation | 4107 | 1 | 0 â†’ 0 | 208 â†’ 208 | True |
| legacy_control | 4107 | 1 | 0 â†’ 0 | 208 â†’ 208 | True |
| combined_rotation | 4107 | 1 | 0 â†’ 0 | 208 â†’ 208 | True |
| wind_rotation | 4107 | 2 | 4 â†’ 3 | 399 â†’ 403 | False |
| combined_rotation | 4107 | 2 | 2 â†’ 3 | 386 â†’ 396 | False |
| wind_rotation | 4107 | 4 | 10 â†’ 14 | 481 â†’ 452 | False |
| legacy_control | 4107 | 4 | 10 â†’ 10 | 481 â†’ 481 | False |
| combined_rotation | 4107 | 4 | 9 â†’ 8 | 426 â†’ 429 | False |
| wind_rotation | 4107 | 8 | 30 â†’ 30 | 607 â†’ 607 | False |
| combined_rotation | 4107 | 8 | 12 â†’ 12 | 553 â†’ 553 | False |
| wind_rotation | 4108 | 1 | 2 â†’ 2 | 237 â†’ 237 | True |
| combined_rotation | 4108 | 1 | 1 â†’ 2 | 237 â†’ 237 | True |
| wind_rotation | 4108 | 2 | 2 â†’ 2 | 345 â†’ 348 | False |
| combined_rotation | 4108 | 2 | 3 â†’ 4 | 339 â†’ 341 | False |
| wind_rotation | 4108 | 4 | 17 â†’ 12 | 553 â†’ 633 | False |
| combined_rotation | 4108 | 4 | 18 â†’ 12 | 538 â†’ 553 | False |
| wind_rotation | 4108 | 8 | 18 â†’ 26 | 610 â†’ 578 | False |
| combined_rotation | 4108 | 8 | 17 â†’ 20 | 580 â†’ 543 | False |
| wind_rotation | 4102 | 1 | 1 â†’ 0 | 236 â†’ 236 | True |
| combined_rotation | 4102 | 1 | 1 â†’ 0 | 236 â†’ 236 | True |

### Yielding

| Treatment | Seed | Load | Collisions reference â†’ candidate | Completed reference â†’ candidate | Drained candidate |
|---|---:|---:|---:|---:|---|
| extra_gap | 4107 | 4 | 9 â†’ 13 | 426 â†’ 435 | False |
| extra_gap | 4108 | 1 | 1 â†’ 0 | 237 â†’ 237 | True |
| extra_gap | 4102 | 1 | 1 â†’ 2 | 236 â†’ 236 | True |
| wait_buffer | 4107 | 4 | 9 â†’ 9 | 426 â†’ 425 | False |
| wait_buffer | 4108 | 1 | 1 â†’ 1 | 237 â†’ 237 | True |
| wait_buffer | 4102 | 1 | 1 â†’ 0 | 236 â†’ 236 | True |
| cautious_filtering | 4107 | 4 | 9 â†’ 8 | 426 â†’ 326 | False |
| cautious_filtering | 4108 | 1 | 1 â†’ 0 | 237 â†’ 237 | True |
| cautious_filtering | 4102 | 1 | 1 â†’ 0 | 236 â†’ 236 | True |

## Decision

Do not promote either candidate. The heavy-load cautious-filtering case completed 326 trips against 426 in its reference; an apparent collision reduction at lower throughput is insufficient evidence of improvement. Finite-horizon delay means are censored when demand remains undrained. All original failures are retained.

SUMO documents the experimental `jmAdvance`, `jmExtraGap`, and impatience controls in its [vehicle-type reference](https://sumo.dlr.de/docs/Definition_of_Vehicles,_Vehicle_Types,_and_Routes.html). These changes are provisional driver assumptions, not field calibration. No collision reporting or sublane filtering was disabled.

Next engineering gate: reproduce a remaining collision with a matching control, establish whether the cause is lane geometry, conflict definitions or driver behavior, and validate the correction on fresh traffic and heavy loads before default activation.

## Final verification

73 unit tests passed. All 27 checks in `experiments/results/engineering_checks/20261207T045807899883Z/report.json` passed. These engineering checks do not assert corridor-wide collision freedom. Three native SUMO regression cases matched on all six recorded physical metrics after moving demand collection into the shell; see `experiments/results/path_geometry/b1990ee15059/metric_comparison.json`. Frozen input hashes remained unchanged.
