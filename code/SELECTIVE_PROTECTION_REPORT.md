# Enabled selective protected turn

The default Old Airport Road simulation now gives Wind Tunnel turn link 5 its own protected green. It is no longer served concurrently with the reproduced through movement. Yellow, all-red and minimum/maximum green remain owned by the safety shell.

- Target junction: **8/8 tested cases with zero collisions**.
- Default scenario matches the tested copy: True; all other network semantics unchanged: True.
- Eight default-scenario runs exactly match the tested copy’s queues, per-vehicle losses, signal changes and accounting.
- All 66 unit tests and all 27 live engineering checks pass.
- This fixes one reproduced conflict. Collisions elsewhere remain; whole-corridor collision-free operation is not established.

## Safety and throughput tradeoff

| Seed | Demand | Corridor collision records before → after | Completed before → after | Target collisions after | Extra ordinary loss, seconds |
|---:|---:|---|---|---:|---:|
| 4101 | 1× | 0 → 0 | 217 → 217 | 0 | 350.19 |
| 4102 | 1× | 2 → 1 | 236 → 236 | 0 | 34.53 |
| 4105 | 4× | 21 → 13 | 657 → 589 | 0 | censored |
| 4105 | 8× | 40 → 33 | 654 → 539 | 0 | censored |
| 4106 | 4× | 15 → 15 | 638 → 636 | 0 | censored |
| 4106 | 8× | 39 → 37 | 555 → 543 | 0 | censored |
| 4105 | 1× | 0 → 0 | 186 → 186 | 0 | 447.50 |
| 4106 | 1× | 1 → 0 | 205 → 205 | 0 | 66.17 |

The protection is enabled to remove a reproduced simultaneous-permission hazard. This is an explicit safety/throughput tradeoff, not a Pareto improvement: high-load completion in the 900-second window fell by roughly 0.3–17.6%. At normal demand, all trips cleared in the extended runs; average extra ordinary loss ranged from about 0.15 to 2.41 seconds per trip in the four tested cases.

## Physics-step investigation and fixed warmup bug

The old reset loop warmed up for 60 ticks, which meant only 30 seconds at step 0.5 and 12 seconds at step 0.2. The failing regression log is preserved in `experiments/results/warmup_before.log`. Reset now warms up for at least 60 seconds, preserving the original behavior at the default one-second step.

| Area | Seed | Physics step | Collision records | Fully drained |
|---|---:|---:|---:|---|
| old_airport_road | 4101 | 1.0 | 0 | True |
| old_airport_road | 4102 | 1.0 | 2 | True |
| old_airport_road | 4101 | 0.5 | 1 | True |
| old_airport_road | 4102 | 0.5 | 0 | True |
| old_airport_road | 4101 | 0.2 | 1 | True |
| old_airport_road | 4102 | 0.2 | 0 | True |
| trinity | 4101 | 1.0 | 7 | True |
| trinity | 4102 | 1.0 | 6 | True |
| trinity | 4101 | 0.5 | 5 | True |
| trinity | 4102 | 0.5 | 5 | True |
| trinity | 4101 | 0.2 | 6 | True |
| trinity | 4102 | 0.2 | 5 | True |

Smaller steps did not consistently remove collisions and can create collisions in a previously clean seed. The default physics step remains one second.

## Reproducible implementation

- Manifest: `scenarios/old_airport_road/corridor.yaml`, `network.protected_permissive_links`.
- Generator: `src/saarathi/signal_plan.py`; scenario rebuild integration: `scenarios/build_corridor.py`.
- Only the target signal program changes. Connections, foe tables, vehicle profiles and lane geometry are preserved. The static program cycle remains 90 seconds; live PPO timing still follows the shell.
- Machine-readable results: `experiments/results/selective_protection_report.json`.

## Remaining limits

- Targeted simulator signal-plan correction; not proof of real-road timing or whole-network vehicle safety
- High-load throughput is lower than the old permissive plan; collision counts are exposure-dependent
- Frozen local PPO has not been retrained for the added protected green
- Other junction and unsignalized/ordinary-edge collisions remain unresolved
- Physics-resolution sensitivity was tested before default activation; smaller steps did not universally eliminate collisions
- Earlier reports remain historical and their source/scenario hashes differ from this enabled default
