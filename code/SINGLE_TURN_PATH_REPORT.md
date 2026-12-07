# Scoped turn-path correction

Reject default activation: a previously collision-free nominal cohort gained one collision elsewhere and 8x demand regressed. Retain the scoped candidate and all failures for diagnosis.

## Reproduced failure

On the active Wind-only protected plan, traffic seed 4108 reproduces collisions at Yamlur (154–155 seconds) and unsignalized node 10588579709 (578–579 seconds). The latter involves bike h8_223 and car h8_206. Both approach in incoming lane 1135874175#0_1, enter the short 0.2 m connector 1135874175#4, and branch from lane 1 onto two different right-turn internal lanes. Their recorded geometry overlaps during the turn. This supports investigating the fan-out mapping; it does not establish that geometry is the sole cause of every collision.

Two continuations from origin, stopping at 566 and 574 seconds, exactly matched physical/RNG trajectories within the existing replay tolerance and reproduced both target collision ticks. No save/load boundary was used. The initial discovery captured a merge-window seen only with experimental driver settings; it contained no default collision and is preserved as a negative finding.

## Targeted correction

The candidate retains only the inner-to-inner turn connection (incoming lane 1 to outgoing lane 1) at this one node. Internal lane IDs, request indices and connections are updated consistently. Other network elements, driver settings, traffic mix, routes, filtering and collision checks are unchanged. Outgoing lane 0 remains part of the downstream road. This is an experimental network assumption; it is not an observed lane assignment or a default build change.

## Full-corridor regression and load tests

| Traffic seed | Load | Variant | Collision records reference → candidate | Completed reference → candidate | Candidate drained | Target-node records |
|---:|---:|---|---:|---:|---|---:|
| 4107 | 1× | single_turn | 0 → 1 | 208 → 208 | True | 0 |
| 4108 | 1× | single_turn | 2 → 1 | 237 → 237 | True | 0 |
| 4108 | 1× | control | 2 → 2 | 237 → 237 | True | control |
| 4108 | 4× | single_turn | 17 → 13 | 553 → 586 | False | 0 |
| 4108 | 4× | control | 17 → 17 | 553 → 553 | False | control |
| 4108 | 8× | single_turn | 18 → 21 | 610 → 554 | False | 1 |
| 4102 | 1× | single_turn | 1 → 1 | 236 → 236 | True | 0 |

All seven worker runs passed software checks; both unchanged traffic controls matched on collisions, completion, drain state, teleports, completed delay and peak queue. Frozen experiment hashes and default input hashes remained unchanged. All three normal-load candidates drained. Heavy-load results are censored at 900 seconds and must not be treated as all-trip delay comparisons.

The original nominal target pair no longer collides in the single-path candidate. However, seed 4107 gained a collision at ISRO (cluster_4703745979_6884057005), and 8× demand worsened both collisions and completion. These regressions prevent promotion despite the 4× improvement.

## Verification and next gate

75 unit tests passed, including guards that all connection lane references resolve and unrelated XML subtrees are unchanged. These checks establish transformation scope and software behavior, not collision freedom.

Next investigate the new ISRO collision with an exact continuation control and determine which turn/through paths overlap. Any combined correction must then pass the same normal-load and 4×/8× cases without introducing collisions into previously clean cohorts. Production remains on the existing Wind-only protected plan.
