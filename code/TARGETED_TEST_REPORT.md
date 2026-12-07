# Part B targeted testing and clearance-scan optimization

Software checks passed: True. Collision-free traffic established: **no**.

## Completed investigation

- 52/52 diagnostic workers; 0 software/process failures; 0 reproducibility mismatches.
- Reproduced 22 distinct collision records: {'traffic_light': 10, 'priority': 10, 'ordinary edge/unresolved': 2}. Full 21-tick vehicle/signal histories are retained.
- All six nominal-demand runs that were unfinished at 900 seconds cleared with the longer, bounded drain. Original queue prefixes match exactly.
- All six previously censored ambulance comparisons now fully drain both treatments; original queue prefixes match. Several pairs retain collisions; numerical completeness is not safety validation.
- Intermediate 1.5×, 3× and 6× demand tested across four areas and two traffic seeds (24 workers). Detailed counts, queue peaks and censoring are in the investigation report.
- Eight reduced-pair probes at two initial lead times and two step sizes did not reproduce the selected collisions. This is inconclusive isolation evidence, not a validated fix.

## Implemented performance change

- Each corridor tick now reads active vehicle roads once and shares that snapshot across signal shells, including ambulance-priority calls.
- Snapshots are rebuilt after every simulation step and never reused across resets/ticks. Standalone controllers retain direct reads.
- Rear-clearance tests retain long buses until their rear exits and release removed vehicles correctly. Tuple prefix matching removes repeated generator overhead.
- All 22/22 post-change scenarios match original queue histories, per-vehicle losses, signal-change counts and ambulance trips exactly.
- All 53 unit tests and all 27 live engineering checks passed after the change.

## Matched scan-strategy benchmark

- Same-core ABBA order: per-shell reads, shared snapshot, shared snapshot, per-shell reads. Each uses the same 600-second high-load Trinity episode.
- Physical outputs match: True; median wall-time speedup 1.10×; median CPU-time speedup 1.09×.
- Raw timing samples: {'per_shell': {'wall_s': [30.99945520001347, 32.481367500004126], 'cpu_s': [29.546875, 31.234375]}, 'shared': {'wall_s': [29.273912400007248, 28.524841800011927], 'cpu_s': [28.1875, 27.46875]}}.

The separate before/after cProfile runs had different native SUMO runtimes; their total wall times are not a clean speed comparison. The matched ABBA test isolates snapshot sharing.

## Remaining work

- Collision cause remains unresolved at several signalized, unsignalized and ordinary-edge locations. A future full-state replay must preserve surrounding vehicles and random driving state before testing localized changes.
- High-load queues and incomplete trips remain; this change reduces scan work without improving traffic policy.
- Longer soaks and wider seed coverage remain necessary before any deployment or safety claim.

## Evidence

- investigation: `E:\final yr project\zorvik-plume-7q\code\experiments\results\targeted_part_b\07c6362b9b14\summary.json`
- regression: `E:\final yr project\zorvik-plume-7q\code\experiments\results\clearance_snapshot\de490cb76815\summary.json`
- pair_probes: `E:\final yr project\zorvik-plume-7q\code\experiments\results\current_pair_probes\fb1754fb069e\summary.json`
- benchmark: `E:\final yr project\zorvik-plume-7q\code\experiments\results\clearance_abba\916ffe747a06\summary.json`
- engineering: `E:\final yr project\zorvik-plume-7q\code\experiments\results\engineering_checks\20261206T180958494626Z\report.json`

## Limits

- Historical stress outputs remain pre-optimization evidence; post-change equivalence is bounded to the 22 verified scenarios
- Collision traces reproduce counts but do not establish a single causal mechanism
- Eight reduced-pair probes did not reproduce the collisions; exact random state and surrounding traffic were not preserved
- Intermediate finite-batch loads do not establish steady-state capacity
- Fully drained ambulance costs can coexist with unsafe collision/teleport outcomes
- ABBA timing is four local instrumented runs, not a production SLA or general hardware capacity estimate
