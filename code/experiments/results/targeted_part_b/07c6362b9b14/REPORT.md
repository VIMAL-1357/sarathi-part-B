# Targeted Part B failure investigation

Attempted 52/52; returned 52; process/software failures 0; reproducibility mismatches 0.

## Collision reproduction

- 001_collision_trace_old_airport_road: 2 distinct collisions; exact physical counts match=True; 0 under stable green throughout available history; lanes={':cluster_11155831177_11228965364_11228965365_11228965373_5_0': 1, ':cluster_12134224862_12134224863_3806514512_3806514513_2_0': 1}.
- 003_collision_trace_trinity: 6 distinct collisions; exact physical counts match=True; 0 under stable green throughout available history; lanes={':cluster_10560858054_11707460716_1698055324_2694706126_6_2': 1, ':cluster_10560858054_11707460716_1698055324_2694706126_9_0': 2, ':cluster_10075533183_11432437448_11432458994_11432458996_2_0': 2, ':cluster_12460840938_12460840939_0_0': 1}.
- 005_collision_trace_trinity: 6 distinct collisions; exact physical counts match=True; 0 under stable green throughout available history; lanes={'124316968#2-AddedOffRampEdge_0': 2, ':cluster_10075533183_11432437448_11432458994_11432458996_8_1': 1, ':cluster_10075533183_11432437448_11432458994_11432458996_8_2': 1, ':cluster_10560858054_11707460716_1698055324_2694706126_6_2': 1, ':cluster_10560858054_11707460716_1698055324_2694706126_9_0': 1}.
- 007_collision_trace_domlur: 4 distinct collisions; exact physical counts match=True; 0 under stable green throughout available history; lanes={':cluster_1282881320_287912297_3_0': 1, ':cluster_11337846009_11337846011_3_0': 3}.
- 009_collision_trace_domlur: 2 distinct collisions; exact physical counts match=True; 0 under stable green throughout available history; lanes={':cluster_13392488509_347261831_9_0': 2}.
- 011_collision_trace_silk_board: 2 distinct collisions; exact physical counts match=True; 0 under stable green throughout available history; lanes={':6521888739_4_0': 1, ':cluster_10282796511_1723795924_3_0': 1}.
- Junction types from net XML: {'traffic_light': 10, 'priority': 10, 'ordinary edge or unresolved': 2}. Uncontrolled priority-junction collisions must not be attributed to a PPO signal command without further evidence.

## Runtime profiling

- 012_profile_trinity: worker wall 16.8s, CPU 14.8s, outcomes match=True.
  - shell_step: 4.57s cumulative wall, 8100 calls.
  - SUMO_native_step: 4.15s cumulative wall, 900 calls.
  - local_pressure: 1.18s cumulative wall, 10084 calls.
  - PPO_predict: 1.15s cumulative wall, 1512 calls.
  - local_observation: 0.96s cumulative wall, 1513 calls.
  - release_message_step: 0.56s cumulative wall, 900 calls.
  - corridor_observation: 0.54s cumulative wall, 1069 calls.
- 013_profile_trinity: worker wall 123.0s, CPU 119.3s, outcomes match=True.
  - SUMO_native_step: 53.46s cumulative wall, 900 calls.
  - shell_step: 42.47s cumulative wall, 8100 calls.
  - local_pressure: 6.50s cumulative wall, 10084 calls.
  - release_message_step: 4.45s cumulative wall, 900 calls.
  - local_observation: 4.11s cumulative wall, 1513 calls.
  - corridor_observation: 3.14s cumulative wall, 1069 calls.
  - PPO_predict: 1.31s cumulative wall, 1512 calls.
- 014_profile_domlur: worker wall 5.2s, CPU 4.8s, outcomes match=True.
  - SUMO_native_step: 1.57s cumulative wall, 900 calls.
  - shell_step: 0.43s cumulative wall, 1800 calls.
  - PPO_predict: 0.19s cumulative wall, 336 calls.
  - release_message_step: 0.18s cumulative wall, 900 calls.
  - local_pressure: 0.14s cumulative wall, 2692 calls.
  - local_observation: 0.12s cumulative wall, 337 calls.
  - corridor_observation: 0.09s cumulative wall, 1069 calls.
- 015_profile_domlur: worker wall 59.6s, CPU 57.7s, outcomes match=True.
  - SUMO_native_step: 46.47s cumulative wall, 900 calls.
  - shell_step: 6.17s cumulative wall, 1800 calls.
  - release_message_step: 2.47s cumulative wall, 900 calls.
  - local_pressure: 0.63s cumulative wall, 2692 calls.
  - corridor_observation: 0.45s cumulative wall, 1069 calls.
  - local_observation: 0.44s cumulative wall, 337 calls.
  - PPO_predict: 0.20s cumulative wall, 336 calls.

## Longer drains

- 000_extended_drain_old_airport_road: 184 → 217 completed; drained=True; remaining=0; original queue prefix matches=True.
- 002_extended_drain_old_airport_road: 197 → 236 completed; drained=True; remaining=0; original queue prefix matches=True.
- 004_extended_drain_trinity: 259 → 419 completed; drained=True; remaining=0; original queue prefix matches=True.
- 006_extended_drain_trinity: 445 → 450 completed; drained=True; remaining=0; original queue prefix matches=True.
- 008_extended_drain_domlur: 375 → 388 completed; drained=True; remaining=0; original queue prefix matches=True.
- 010_extended_drain_domlur: 370 → 378 completed; drained=True; remaining=0; original queue prefix matches=True.

## Intermediate load tests

| Area | Demand | Seed | Completed | Drained | Peak PCU | Pending | Collisions |
|---|---:|---:|---:|---|---:|---:|---:|
| old_airport_road | 1.5× | 4101 | 81.9% | False | 35.1 | 0 | 6 |
| old_airport_road | 3× | 4101 | 74.8% | False | 102.6 | 0 | 17 |
| old_airport_road | 6× | 4101 | 31.9% | False | 542.2 | 1 | 10 |
| old_airport_road | 1.5× | 4102 | 82.8% | False | 37.1 | 0 | 4 |
| old_airport_road | 3× | 4102 | 75.1% | False | 99.7 | 0 | 9 |
| old_airport_road | 6× | 4102 | 36.2% | False | 251.2 | 1 | 17 |
| trinity | 1.5× | 4101 | 80.3% | False | 255.9 | 0 | 5 |
| trinity | 3× | 4101 | 56.1% | False | 568.7 | 74 | 23 |
| trinity | 6× | 4101 | 11.9% | False | 1111.7 | 635 | 38 |
| trinity | 1.5× | 4102 | 87.2% | False | 166.4 | 0 | 9 |
| trinity | 3× | 4102 | 38.8% | False | 610.1 | 77 | 32 |
| trinity | 6× | 4102 | 26.9% | False | 982.9 | 439 | 42 |
| domlur | 1.5× | 4101 | 87.2% | False | 26.2 | 1 | 8 |
| domlur | 3× | 4101 | 78.8% | False | 118.4 | 0 | 57 |
| domlur | 6× | 4101 | 57.4% | False | 173.1 | 8 | 132 |
| domlur | 1.5× | 4102 | 97.7% | False | 34.8 | 0 | 10 |
| domlur | 3× | 4102 | 78.2% | False | 94.8 | 4 | 85 |
| domlur | 6× | 4102 | 46.1% | False | 194.7 | 13 | 136 |
| silk_board | 1.5× | 4101 | 100.0% | True | 38.6 | 0 | 1 |
| silk_board | 3× | 4101 | 93.5% | False | 103.2 | 0 | 6 |
| silk_board | 6× | 4101 | 54.4% | False | 208.7 | 66 | 19 |
| silk_board | 1.5× | 4102 | 100.0% | True | 32.7 | 0 | 0 |
| silk_board | 3× | 4102 | 95.9% | False | 71.8 | 0 | 5 |
| silk_board | 6× | 4102 | 53.3% | False | 187.8 | 29 | 7 |

## Extended ambulance pairs

- opposing seed 4501: censored=False; fully drained off/on=[True, True]; ordinary extra loss=-86549.8s; recovery=1.4666666666666666 minutes.
- opposing seed 4502: censored=False; fully drained off/on=[True, True]; ordinary extra loss=-52499.7s; recovery=0.5333333333333333 minutes.
- convoy seed 4501: censored=False; fully drained off/on=[True, True]; ordinary extra loss=-49865.3s; recovery=0.23333333333333334 minutes.
- convoy seed 4502: censored=False; fully drained off/on=[True, True]; ordinary extra loss=-74629.2s; recovery=0.13333333333333333 minutes.
- mixed seed 4501: censored=False; fully drained off/on=[True, True]; ordinary extra loss=34539.4s; recovery=0.38333333333333336 minutes.
- mixed seed 4502: censored=False; fully drained off/on=[True, True]; ordinary extra loss=-49937.2s; recovery=1.9333333333333333 minutes.

## Limits

- Stable-green 21-tick histories are mechanism candidates, not proof of collision cause
- Component timings overlap; cProfile overhead prevents treating these as production latency
- Finite demand batches with fixed drains do not measure steady-state road capacity
- Unfinished capacity cases remain censored; fully drained ambulance costs do not establish vehicle safety
