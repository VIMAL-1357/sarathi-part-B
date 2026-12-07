# Part B full-context collision replay

Campaign: `E:\final yr project\zorvik-plume-7q\code\experiments\results\full_state_replay\11021bc2bdc1`

- 18 capture/replay/continuation attempts in the final campaign.
- In-process continuation controls: 4/4 match the original trajectories within 1e-7 numeric tolerance and reproduce the target collision.
- File-load controls: 0/4 match. These failed controls remain preserved; no causal claims use them.
- Removing active surrounding traffic: target-pair collisions persist in 4/4 trusted continuation variants, sometimes on a different internal lane or for a different duration.
- This fixes the diagnostic reproduction method; it does not fix production collisions.

## What the two pairs show

- old_airport_road: `['h8_30', 'h8_137']` collide at 316s. Both were on the same incoming lane four seconds earlier, at different lateral positions; they then enter different internal paths. This supports a sublane/path-interaction investigation rather than a timing-shell-only explanation.
- trinity: `['h8_137', 'h8_164']` collide at 210s. Both were on the same incoming lane four seconds earlier, at different lateral positions; they then enter different internal paths. This supports a sublane/path-interaction investigation rather than a timing-shell-only explanation.

## Controls and variants

| Area | Method | Boundary | Variant | Initial matches | Trajectory matches | Target collision ticks |
|---|---|---:|---|---|---|---:|
| old_airport_road | replay | 308 | control | True | False | 2 |
| old_airport_road | continue | 308 | control | True | True | 2 |
| old_airport_road | replay | 308 | remove_active_surroundings | True | False | 2 |
| old_airport_road | continue | 308 | remove_active_surroundings | True | False | 2 |
| old_airport_road | replay | 312 | control | True | False | 2 |
| old_airport_road | continue | 312 | control | True | True | 2 |
| old_airport_road | replay | 312 | remove_active_surroundings | True | False | 2 |
| old_airport_road | continue | 312 | remove_active_surroundings | True | False | 2 |
| trinity | replay | 202 | control | False | False | 6 |
| trinity | continue | 202 | control | True | True | 6 |
| trinity | replay | 202 | remove_active_surroundings | False | False | 3 |
| trinity | continue | 202 | remove_active_surroundings | True | False | 3 |
| trinity | replay | 206 | control | False | False | 6 |
| trinity | continue | 206 | control | True | True | 6 |
| trinity | replay | 206 | remove_active_surroundings | False | False | 2 |
| trinity | continue | 206 | remove_active_surroundings | True | False | 2 |

## Why file-state replay is insufficient

RNG states and 17-digit precision were saved. Temporary traffic-light overrides were restored explicitly. Loaded trajectories still diverged. SUMO documents that lane-change state and some car-following model state are not saved: [official save/load documentation](https://sumo.dlr.de/docs/Simulation/SaveAndLoad.html).
Two earlier harness campaigns remain archived: `2e6783260e8e` and `54a6032341de`. The final campaign corrects tuple/list comparison and replays controller commands at their recorded positions within each tick.

## Next bounded experiment

Use the validated in-process controls to test one local lateral/path treatment at a time, followed by matched seeds and ordinary-traffic delay checks. Keep any geometry/driving changes in copied diagnostic scenarios until they are justified; collision suppression alone is not calibration.

## Limits

- SUMO save/load omits lane-change and some car-following internal state; loaded controls fail trajectory matching
- Trusted controls continue the origin process; external signal commands are replayed rather than recomputed
- Removal variants remove currently active surrounding vehicles; future scheduled traffic remains and RNG draw order may change
- Two pairs, two boundaries each; repeated collision ticks are not distinct collision events
- No network geometry, driving profile, checkpoint or signal timing was changed in production
