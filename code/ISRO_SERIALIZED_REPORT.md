# ISRO serialized-movement experiment

Production settings remain unchanged. This candidate is rejected.

Separating links 3, 4 and 5, in addition to the previous isolated link 8, produced zero ISRO collision records in all three tested cohorts. It did not solve corridor-wide traffic behavior.

| Seed/load | Corridor collision records before → after | Completed before → after | Teleports before → after |
|---|---|---|---|
| 000_s4107_d1_current | 0 → 0 | 208 → 208 | 0 → 0 |
| 004_s4107_d4_current | 10 → 8 | 481 → 344 | 4 → 6 |
| 012_s4108_d4_current | 17 → 19 | 553 → 460 | 4 → 8 |

All three workers passed software checks. Frozen inputs remained unchanged. Both heavy-load cases remain undrained at the 900-second horizon. Lower collision totals in the first load case must be interpreted alongside substantially fewer completed trips. The second load case has more collisions as well as fewer completed trips.

The result supports separating conflicting same-approach movements at ISRO, but the proposed signal schedule has unacceptable corridor regressions. It is not a deployable correction. Further work must address shared-lane movement blocking and validate the lane geometry, rather than add more protected phases to this candidate.
