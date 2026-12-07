# Part B stress-test report

This is a bounded software and traffic stress campaign. It does not establish collision-free traffic, PPO superiority or real-world readiness.

## Results

- Original worker attempts: 228; returned results: 226.
- Completed original episodes: 340; monitored simulation ticks: 197,722.
- Original software/incomplete findings: 2 (retained below).
- Additional completed retry episodes: 2; clean-restart episodes: 30 (separate from original counts).
- Collision episodes: 139; teleport episodes: 76; undrained episodes: 254.
- These episode counts combine distinct test categories and are not a population failure-rate estimate.

## Coverage

- Four real-road areas; zero, 0.25×, 1×, 2×, 4× and 8× provisional demand; local/max-message baselines and frozen PPO.
- Three frozen training checkpoints; third-checkpoint 4×/8× tests; random rule choices; hold-forever and switch storms.
- Arrival bursts, one-hour simulation soaks, 30 reset/close cycles per area, blocked junction and idempotent cleanup.
- Dropped, stale and duplicated messages; 1,000 in-memory messages per junction per tick.
- Eighteen ambulance priority on/off pairs: opposing, convoy and mixed routes at three demand levels and two seeds.
- Corrupt and incompatible checkpoints; single/parallel worker scaling; owned-worker interruption and clean restart.
- Unit regressions include 20,000 randomized shell ticks and 1,000 blocked-clearance ticks.

## Fixed defects

- **action-validation**: Fractional, string and wrongly shaped central PPO actions could be coerced into integer rule choices. Fix: Require a correctly shaped integer vector containing only rule 0 or 1.
- **nonfinite-inputs**: Non-finite demand, drain, cutoff and message values could enter simulation or scoring. Fix: Reject non-finite values, reject invalid shell time steps and phase types, and produce truly empty zero-demand routes.
- **yellow-transition**: A stored yellow phase could retain a green movement before the shell forced all-red. Fix: Synthesize yellow for every currently served G/g movement before all-red.
- **single-green-maximum**: Signals with only one green phase could exceed maximum green; reproduced live in Old Airport Road and Trinity. Fix: Cycle through yellow and protected all-red before reopening the same green.
- **recovery-nan**: NaN queue samples or infinite tolerances could be mistaken for successful queue recovery. Fix: Validate recovery parameters and queue samples before evaluating stability.

Harness issues are separate from the five product fixes: Windows live-file replacement is now nonfatal; retry verdicts distinguish a valid software result from a failed process deadline. Raw attempts remain preserved.

## Original incomplete/software findings

- `078_soak_trinity`: No worker result (E:\final yr project\zorvik-plume-7q\code\experiments\results\brutal_part_b\7d5ab1606c26).
- `119_soak_domlur`: No worker result (E:\final yr project\zorvik-plume-7q\code\experiments\results\brutal_part_b\7d5ab1606c26).

## Extended serial retries

- `078_soak_trinity`: software pass=False, process budget pass=False, return code=1, wall=21.0s, separate 1200s budget. Original 600s concurrent timeout remains a finding.
  Failure detail: PermissionError: [WinError 5] Access is denied: 'E:\\final yr project\\zorvik-plume-7q\\code\\experiments\\results\\brutal_part_b\\7d5ab1606c26\\retests\\078_soak_trinity\\live.json.tmp' -> 'E:\\final yr project\\zorvik-plume-7q\\code\\experiments\\results\\brutal_part_b\\7d5ab1606c26\\retests\\078_soak_trinity\\live.json'
- `119_soak_domlur`: software pass=True, process budget pass=True, return code=0, wall=975.0s, separate 1200s budget. Original 600s concurrent timeout remains a finding.
- `078_soak_trinity`: software pass=True, process budget pass=False, return code=-1, wall=2626.1s, separate 1200s budget. Original 600s concurrent timeout remains a finding.

Extended retries are run one at a time; light training/engineering verification overlapped part of the Domlur retry. They are not isolated throughput benchmarks.

## Engineering and PPO integration

- Engineering checks: 27; passed=True; unit tests: 50; requested backend: libsumo.
- PPO integration passed 256 training steps, finite parameters, checkpoint save/reload and 64 shared-policy decisions. Both Gymnasium environment checks passed.

## PPO load results

Main campaign; each row combines two traffic seeds with their assigned frozen checkpoint. Completion is measured within the finite horizon, including pending demand in the denominator. Latency includes simulation and validation.

| Area | Demand | Completion | Peak queue PCU | Worst decision p95 ms | Peak worker MiB |
|---|---:|---:|---:|---:|---:|
| old_airport_road | 0× | 100.0% | 0.0 | 0.0 | 317.8 |
| old_airport_road | 0.25× | 81.6% | 8.0 | 12.2 | 320.0 |
| old_airport_road | 1× | 84.1% | 18.8 | 38.3 | 320.6 |
| old_airport_road | 2× | 81.1% | 35.1 | 77.3 | 324.2 |
| old_airport_road | 4× | 62.1% | 151.9 | 175.5 | 328.2 |
| old_airport_road | 8× | 33.3% | 273.7 | 476.2 | 336.9 |
| trinity | 0× | 100.0% | 0.0 | 0.0 | 312.6 |
| trinity | 0.25× | 100.0% | 13.2 | 15.6 | 314.8 |
| trinity | 1× | 80.4% | 169.7 | 49.1 | 317.5 |
| trinity | 2× | 55.9% | 372.4 | 175.2 | 322.2 |
| trinity | 4× | 48.7% | 735.3 | 353.9 | 328.0 |
| trinity | 8× | 22.1% | 1087.6 | 607.4 | 342.1 |
| domlur | 0× | 100.0% | 0.0 | 0.0 | 313.2 |
| domlur | 0.25× | 100.0% | 7.5 | 13.3 | 315.7 |
| domlur | 1× | 97.3% | 27.2 | 51.9 | 317.2 |
| domlur | 2× | 90.4% | 81.1 | 226.3 | 321.2 |
| domlur | 4× | 76.2% | 122.2 | 573.7 | 325.7 |
| domlur | 8× | 42.5% | 207.7 | 1777.8 | 340.0 |
| silk_board | 0× | 100.0% | 0.0 | 0.0 | 314.5 |
| silk_board | 0.25× | 100.0% | 7.5 | 26.1 | 316.6 |
| silk_board | 1× | 100.0% | 22.4 | 105.5 | 318.5 |
| silk_board | 2× | 100.0% | 82.4 | 228.7 | 322.4 |
| silk_board | 4× | 84.5% | 145.8 | 573.0 | 328.0 |
| silk_board | 8× | 48.9% | 238.0 | 548.7 | 340.5 |

Zero-demand completion is 100% by convention; no vehicles or decisions are exercised there.

## Parallel execution and recovery

- Four identical jobs: sequential 22.85s; three-worker pool 14.32s; throughput speedup 1.60×; physical signatures match=True.
- Owned worker interrupted after startup: True; clean restart passed=True; 30 cycles; physical signatures match=True.

## Ambulance and coverage evidence

- 18 paired cases; 6 ordinary-cost comparisons censored; 0 recovery values unobserved. Per-ambulance times, ordinary cost and recovery minutes are in `summary.json`.
- `7d5ab1606c26`: {'blocked_junction_exercised': True, 'fallback_checks': [{'fault': 'drop', 'physical_outcome_matches_local': True}, {'fault': 'stale', 'physical_outcome_matches_local': True}], 'concurrency_preserves_outcomes': True, 'positive_load_cases_with_no_scheduled_traffic': [], 'expected_rejections_missing': []}
- `9ab0e4fbce48`: {'blocked_junction_exercised': False, 'fallback_checks': [], 'concurrency_preserves_outcomes': None, 'positive_load_cases_with_no_scheduled_traffic': [], 'expected_rejections_missing': []}

## Evidence and limits

- Original failed smoke evidence is preserved; repaired smoke evidence is a separate campaign.
- Earlier common-protocol experiments used older core code and do not validate these hardening changes.
- See `brutal_test_report.json` for campaign paths, complete load tables, lifecycle RSS trends, retry and restart records.
- See `brutal_test_findings.json` and `adversarial_before.log` for reproduced defects and regression links.
- Original timeouts remain failures of the original concurrent 600-second budget even when a serial extended retry passes
- Retry and restart episodes are separate from original campaign counts
- Demand scales are provisional, message storms are in-memory, latency is instrumented
- Frozen-policy stress checks do not retrain or demonstrate PPO superiority
