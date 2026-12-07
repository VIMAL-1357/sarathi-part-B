# Part B engineering status

**Current default:** Wind Tunnel turn link 5 in the Old Airport Road simulation
now has a separate protected green. This closes the reproduced simultaneous
through/turn conflict at that junction in all eight tested cases. It is not a
whole-corridor collision-free claim. Earlier reports below remain tied to
their original pre-activation source and network hashes.
See `SELECTIVE_PROTECTION_REPORT.md` for the active fix, costs and verification.

## Additional ISRO serialization test

A three-case experiment removed ISRO collision records by separately serving links 3–5 and 8. It is rejected: heavy-load completion fell from 481→344 and 553→460, teleports increased, and the second cohort increased corridor collision records from 17→19. Default settings are unchanged. See `ISRO_SERIALIZED_REPORT.md`.

## ISRO correction and turn-alignment follow-up

The reproduced ISRO overlap involves two bikes diverging from the same incoming lane (turn link 8 and straight link 7). Two in-process controls matched the complete trajectory and reproduced the collision. Isolating link 8 removes ISRO collisions in all six normal-load candidate runs, but 4×/8× tests retain other ISRO conflicts and show corridor throughput/teleport regressions. Native turn-aware alignment at 60 m was also tested, with matched explicit-zero controls; results remain mixed. Neither candidate is enabled by default. The builder now supports optional `lc_turn_alignment_distance_m`; missing keys retain existing behavior. All 77 unit tests and 27 engineering checks passed. The 32 cohort workers passed software checks; two separate runtime-parameter probes failed and are preserved, alongside all physical load failures. See `ISRO_CORRECTION_REPORT.md` and `experiments/results/isro_correction_report.json`.

## Scoped turn-path follow-up

An experimental single-turn path at unsignalized node 10588579709 removed the reproduced normal-load bike/car collision. Two unchanged in-process continuations exactly matched the control trajectory. Seven normal/heavy-load workers and 75 unit tests passed software checks. The 4× cohort improved (17→13 collisions, 553→586 completed trips), but a previously clean nominal cohort gained an ISRO collision and 8× demand regressed (18→21 collisions, 610→554 completed). One target-node collision also remained at 8× demand. The candidate is rejected for default activation; production inputs are unchanged. See `SINGLE_TURN_PATH_REPORT.md`.

## Latest collision correction checks

The optional demand-aware maximum-green rotation is implemented in the shared safety shell and remains disabled by default. All 73 unit tests and 27 live engineering checks passed. Three native SUMO regression cases matched the previous implementation on collision counts, completed trips, drain state, teleports, completed delay and peak queue. The broader 20-case rotation and 9-case yielding experiments had mixed physical results; neither qualifies for default activation. Production corridor collisions remain unresolved. See `COLLISION_FIX_ROUND_REPORT.md` and `experiments/results/collision_fix_round.json`.

## Verified components

- Safety shell enforces maximum green itself and restores the actual SUMO
  program ID. Minimum green, yellow and minimum all-red remain enforced.
- All-red extends while tracked vehicles remain inside the intersection or
  their rear is still crossing the exit. No timeout forces a conflicting green;
  blocked intersections can therefore extend all-red indefinitely.
- `SharedLocalEnv` applies one 16-feature, two-rule policy at every junction.
  It collects choices sequentially at the same simulation instant, then advances
  the corridor once. Reward is supplied on the final junction's collection step.
- `FocusLocalTrainingEnv` trains one junction per episode with local queue
  feedback and rotates junctions. Sequential transfer needs forgetting checks.
- `ReleaseMessages` measures entry from a junction onto configured corridor
  edges, excluding direct insertions, and retains releases in a five-second
  window. ETA uses remaining distance/current speed, with a 1 m/s speed floor.
- Baseline and PPO use the same release-message manager. Multiple upstream
  messages are supported; local observations currently summarize only the
  message with the shortest ETA.

## Collision diagnosis

At seed 9101 a 12 m turning bus had its front 4.9 m along the outgoing edge
when cross traffic received green, leaving its rear inside the conflict area.
The original fixed all-red was insufficient for this event. Signal link 2
(north approach turning east) and links 4/5 (westbound through) are green
in different phase groups. This supports a clearance diagnosis, not a finding
of simultaneous green permissions for these movements.

`diagnose_collisions.py --seconds 700` records each collision and the previous
20 seconds of vehicle positions and signal states. After rear-clearance
protection, the seed-9101 max-pressure rerun reported zero collisions across
700 seconds. This is a single scenario/seed check, not a general safety claim.

`check_local_policy.py --seconds 700` checks a saved local-policy checkpoint
and records collisions at every SUMO step, including warm-up. Old centralized
52-feature and earlier 10-feature checkpoints are incompatible with the current
16-feature local policy.

## Implemented experiments and remaining validation

- Broader safety checks including blocked junctions, clearance extension cost,
  and multiple seeds/demand levels. The stored network program bypasses the
  Python shell and does not gain its adaptive clearance behavior.
- Messaging is configured on Old Airport Road, Trinity and Domlur. Silk Board
  has one signal. The three-seed multi-area pipeline completed 117 stages,
  including 90 held-out runs. No PPO advantage over message-aware max-pressure
  was established; historical fixed-horizon results remain censored.
- Ambulance insertion, route-ahead requests through the timing shell, paired
  traffic-cost measurement and queue recovery are implemented. Late-arrival
  cases are explicitly censored. Recovery-threshold sensitivity is reported.
- Demand cutoff/drain separates completion from timeout. A difficult Domlur
  replay still had 95 running vehicles and 18 collision events after drain.
  A separate uncalibrated width-transition ablation reduced these to 38 and
  four on identical routes. This remains diagnostic, not an adopted correction
  or a new unseen-area test. Original scenario geometry remains unchanged.
- Remaining validation: field-supported widths/behavior, broader drain runs,
  collision/teleport resolution, ambulance routes and recovery robustness.
- Exact dependency snapshot: `requirements-part-b.lock.txt`. Run
  `part_b_status.py` for code hashes, available evidence and open issues.

## Reproducible source and engineering checks

`audit_osm_widths.py --fetch` caches three public OSM way records with versions,
timestamps and hashes. Domlur approaches 638531682 and 1199674749 are tagged
`width=15`, `lanes=2`, `oneway=yes`, consistent with the imported 7.5-metre
lanes. Outgoing way 1202767853 has no width tag and uses 3.2-metre lanes.
This does not establish a faulty import or justify replacing widths with 3.2.
The original area.osm is absent; cached current tags are not field measurements.

`audit_network_transitions.py` screens connected external lanes at width ratios
of at least 1.5. It flags six connections in Trinity and three in Domlur;
Old Airport Road and Silk Board have no flags at that threshold. Flags are
inspection priorities, not proof of collision causation or network safety.

Run `.venv\Scripts\python.exe validate_part_b.py --live` for unit tests,
four-area SUMO observation/action preflight, communication-path validation,
width/source audits and status generation. Without `--live`, it performs
offline checks. Logs and a machine-readable pass/fail report are saved in a
unique `experiments/results/engineering_checks/` directory. Failures produce
a nonzero exit code. Passing these checks does not close the research issues
listed above or turn diagnostic geometry variants into validated corrections.

`triage_collision_locations.py` maps replay collision lanes to physical junctions
(including clustered IDs and internal sub-junctions) and width-screening flags.
The original Domlur replay has 13 of 18 events at the flagged signal junction.
This is location overlap, not proof that width caused each event.

The ambulance pilot now accepts `--route-id` and records route edges, an input
hash and unique run labels. A reverse-direction check at seed 203, load 0.3
drained both paired runs: ambulance duration was 218 seconds without priority
and 117 with priority. The baseline recorded one collision; the priority run
recorded none, and neither teleported. Therefore the pair fails the clean
safety criterion despite the time saving. `summarize_ambulance_routes.py`
records safety, population matching, completion and arrival separately.

Further diagnostic checks: the reverse-route collision reproduced at t=239
between an auto and the nearly stopped ambulance on J3_J2_1. Disabling only
sublanes on identical input/seed eliminated the event up to t=260. This short
driving-model sensitivity check is not an adopted fix or a full safety test.
Trace replays and their input hashes are recorded by
`trace_ambulance_collision.py` and `summarize_ambulance_traces.py`.

A side-road turn (N4_J4 to J4_E5), seed 204/load 0.3, failed validation:
ambulance duration increased from 652 to 1166 seconds with priority, and yield
teleports increased from 2 to 19. Both runs drained. Priority requests alone
therefore do not demonstrate successful service. New request telemetry records
active/pending greens, transition stage, elapsed green and clearing-vehicle
count. Next focus is tracing this turning-route blockage before extending the
evaluation matrix. No priority benefit or safety claim is made for this case.

### Shared-lane priority correction

The diagnostic replay confirmed the ambulance needs movement 2 while its
stopped leader needs movement 1 on the single N4_J4 lane. With movement 2
green, it remained stopped for 100 samples. This was not an all-red clearance
hold. Priority now requests the front vehicle's movement while the ambulance
is stopped behind it, then returns to the ambulance's movement after the lane
head clears. Both requests use the unchanged minimum/maximum-green shell.

On the matched seed-204 rerun, priority ambulance duration changed from 1166
to 111 seconds; the corrected priority run drained with zero collisions,
junction collisions and teleports. Its paired baseline still had two yield
teleports, so the pair does not pass clean-safety acceptance. The input route
hash matches the original failed case. Historical results remain preserved.

Safety acceptance now explicitly counts junction collisions as well as lane
collisions and teleports. Regression coverage checks serving the blocking
movement and returning to the ambulance movement.

Independent SUMO seed 205 on the same turn/load also drained both runs:
ambulance duration was 422 seconds without priority and 105 with corrected
priority. Both runs had zero lane collisions, junction collisions and
teleports, so this pair passes the recorded completion/safety checks. The
generated route XML matches seed 204 (flow randomness comes from the SUMO
seed); this extends simulator-randomness coverage, not route diversity.
Broader routes, loads and real-road geometry still need validation.

### Heavier-load route checks

`validate_priority_stress.py` runs paired priority off/on checks at load 0.6
with SUMO seed 206 for the side-road turn (r84) and cross-road movement (r49).
It preserves each pair, logs and code/network hashes under a unique
`experiments/results/priority_stress/` directory. Engineering completion and
research acceptance are recorded separately; failed safety cases remain visible.

For r84, both paired runs drained without lane/junction collisions or
teleports. Ambulance duration changed from 462 to 118 seconds. Ordinary-traffic
total time loss increased by 2420.70 seconds, and recovery took 194 seconds
under the existing 10% + 1 PCU / 30-second criterion. This is an explicit
priority-versus-ordinary-traffic tradeoff, not a universal improvement.

The r49 cross-road pair also drained with zero lane/junction collisions and
teleports. Ambulance duration changed from 67 to 52 seconds, ordinary-traffic
total time loss decreased by 6015.12 seconds, and recovery took 105 seconds.
All four heavy-load runs passed the recorded completion/safety checks; tracked
code/network hashes stayed unchanged during the batch. These are two synthetic
routes at one simulator seed, not broad operational validation. Evidence:
`experiments/results/priority_stress/20261206T073312Z_3ffe586a/summary.json`.

### PPO and ambulance priority integration

The local PPO environment now supports optional ambulance priority through the
same shell. It updates priority each simulation step, advances each shell only
once and suppresses PPO requests at junctions with an active emergency target.
Default priority remains off; observation dimensions and action choices stay
unchanged. Unit coverage verifies normal fallback and priority override.

`evaluate_ppo_ambulance.py` loads a compatible 16-feature checkpoint and runs
paired priority off/on on immutable ambulance routes. It records all-step
collisions/teleports, trip outcomes, ordinary-traffic cost, recovery, action
counts and model/input hashes. Seed 207 at load 0.6 on the turning route drained
both runs without collisions or teleports: ambulance duration changed from
476 to 117 seconds; ordinary-traffic total time loss decreased by 873.46
seconds; recovery took 151 seconds. The policy chose local rule 0 throughout.
This verifies integration, not an advantage from learned rule selection.

The separate rule-based repeat at seed 207 also passed completion/safety:
417 to 112 seconds, ordinary-traffic total time loss decreased by 3431 seconds,
and recovery took 57 seconds. PPO and runner warm-up/control schedules differ;
these paired checks are not a controlled PPO-versus-rule performance ranking.
Reports: `experiments/results/ppo_ambulance/c70e8f6b9037/results.json` and
`experiments/results/priority_stress/20261206T074359Z_542d7d7d/summary.json`.

### Original-geometry Domlur driving-model diagnosis

A matched 1300-second replay at traffic seed 9005 kept the original geometry,
vehicle types, route XML and saved policy, disabling only sublanes. Completed
trips changed from 842 to 894, collision events from 18 to 6, and running
vehicles from 95 to 43. The diagnostic still had two teleports and did not
drain. This is not an adopted driving profile or new unseen-area evidence.
The original report lacks machine-readable teleport/emergency-stop counters;
comparison preserves those as unknown rather than treating them as zero.

Four remaining collisions occurred at unsignalized priority junction
287912215. At each event the exiting vehicle's front was less than one vehicle
length along edge 26284196 while another movement entered. The lane-position
proxy flags a rear-clearance concern, not exact body-polygon overlap. SUMO's
network explicitly declares these movements conflicting and requires entering
movement 3 to yield to movement 1; a missing conflict flag is not supported.
The traffic-light shell cannot enforce clearance at this unsignalized node.
Next investigation must distinguish connection geometry/body clearance from
yielding behavior without inventing signals or adopting arbitrary gap settings.

`audit_short_junction_links.py` also inventories external links shorter than
a 12-metre screening vehicle between priority junctions: 36 in Old Airport
Road, 2 in Trinity, 12 in Domlur and 24 in Silk Board. These are screening flags,
not measured defects or instructions to merge nodes. New comparisons and rear
clearance findings are included in `validate_part_b.py` and the status report.

### Documented junction-gap risk and isolated candidate

SUMO's Safety documentation lists `jmTimegapMinor < 1` as a possible cause of
intersection collisions: https://sumo.dlr.de/docs/Simulation/Safety.html.
`audit_behavior_safety.py` finds this setting at 0.5 seconds in all six active
vehicle types in each real-road scenario. The synthetic reference has no such
explicit setting. This is a documented risk factor, not proof that it causes
every observed collision. Historical filtering/literature profiles are retained.

`experiment_domlur_gap1.py` builds a separate scenario with identical network
bytes, changing only the active vehicle-type minor gap from 0.5 to 1 second.
Matched classic-lane seed-9005 results: completed 894 -> 907, running 43 -> 30,
collisions 6 -> 5, teleports 2 -> 1. Target-junction collisions fell from four
to one, but an external-lane collision appeared. The run did not drain and
fails safety validation; the candidate is not adopted as a complete correction.
`compare_domlur_gap1.py` checks geometry, other vehicle attributes and replay
matching before reporting results. This differs from the earlier 2-second gap
experiment, which also used the uncalibrated width variant.

The independent simulator-seed 9006 repeat did not reproduce an improvement:
both runs completed 885 trips with 52 still running and one teleport. Collision
events increased from three (0.5-second gap) to six (1-second gap). Therefore
the candidate fails cross-seed validation and is not adopted as a general fix.
This does not make the original documented-risk setting safe. Both behavior
calibration and the remaining geometric/vehicle-body conflict need resolution.
Fixed route XML is shared; the independent variation is SUMO's random seed,
not independently sampled OD demand. Report:
`experiments/results/domlur_gap_validation/39025a54aefb/summary.json`.

Evaluation workers now write `_live.json` progress snapshots every 60 simulated
seconds, including completion, running vehicles, collisions and teleports.

### Reduced junction reproduction and body geometry

`reproduce_junction_pair.py` initializes the recorded bike and bus from a
pre-collision snapshot on the original network, imposes their initial speeds
once, then resumes normal SUMO control. The 11-second lead probe did not
reproduce the event; the 4-second lead probe did at both 0.5/1-second minor
gaps. Surrounding traffic and the original sampled speed factors are omitted,
so this is a reduced diagnostic, not an exact replay or independent trial.

The probe records actual yaw, dimensions and front-bumper coordinates.
`collision_geometry.py` reconstructs oriented body rectangles; the recorded
collision frame has a positive-area rectangle overlap. The inspected diagram
is `experiments/results/junction_pair/34570b402a3d/gap_0.5/body_overlap.png`.
This supports a vehicle-body conflict without proving a faulty road layout.
Coordinate convention reference: SUMO Simulation/Output/FCDOutput.

Setting `jmAdvance=0` (wait rather than advance toward an existing foe) removed
the collision in both short probes. SUMO's junction-model documentation
describes this setting; it is a behavioral candidate, not a geometric edit.
`experiment_domlur_wait.py` creates an isolated candidate atop the 1-second
gap diagnostic. The builder now serializes the explicit `jm_advance` setting.
Main scenarios remain unchanged. `validate_part_b.py --live` includes the
reduced no-advance probe and fails that check if it records a collision; this
does not establish full-corridor completion or safety.

Plotting dependencies are recorded separately in `requirements-analysis.lock.txt`.
The original simulation dependency snapshot remains preserved. Pip's dependency
check passed after installing the plotting dependencies.

Full-traffic seed-9005 result for wait-for-foes versus the matching 1-second-gap
baseline: target-junction collisions 1 -> 0 and total events 5 -> 3. However,
completed trips decreased 907 -> 898, remaining vehicles increased 30 -> 39,
and teleports increased 1 -> 2. Neither run drained. The global candidate fails
safety validation and is not adopted. This supports investigating a localized
intervention at the reproduced conflict rather than changing every vehicle's
junction behavior. Remaining collisions are at two other priority junctions.
`compare_domlur_wait.py` verifies network and other vehicle attributes before
reporting this tradeoff in `experiments/results/domlur_wait_comparison.json`.

### Localized waiting with a matched sham control

`junction_wait_diagnostic.py` applies cloned vehicle types only on incoming
roads and internal lanes of junction 287912215, restoring the original type
after rear clearance. Swaps preserve individual speed factors; the `@` type
suffix preserves existing PCU class lookup. This is diagnostic manipulation of
driver behavior, not a deployable signal-control feature. Main scenarios and
normal PPO operation remain unchanged. The experimental CLI is evaluation-only.

`experiment_domlur_local_wait.py` creates two scenarios with the same network
and type-swap mechanism: clone `jmAdvance=0` versus an unchanged `jmAdvance=1`
sham. In the reduced pair, localized waiting recorded zero collisions at both
minor gaps; the sham reproduced one collision at each gap. Speed-factor,
restoration and PCU-preservation regression tests pass.

Full traffic at seed 9005: sham results exactly matched the untouched 1-second
gap baseline (907 completed, 30 running, five collisions, one teleport).
Localized waiting produced 898 completed, 39 running, three collisions and
one teleport. Target-junction events changed 1 -> 0. Each arm applied 198 swaps,
restored 195, and had three vehicles depart before restoration; none remained
swapped at the horizon. The candidate still fails corridor safety/completion
validation and is not adopted. Remaining collisions occur at two other
priority junctions. Report: `experiments/results/domlur_local_wait_comparison.json`.

Live engineering validation now checks both the localized no-collision probe
and its collision-reproducing sham. These controls validate the reduced test,
not real-road safety. An attempted OSM control-tag lookup for node 287912215
was rate-limited (HTTP 429); no missing signal or stop tag was inferred.

## Locked-scope clarification and final evaluation

`PROJECT_DEFINITION.md` and `FINAL_PLAN.md` are authoritative. A2 permits Domlur
to be reported as a stress test with every failure retained. A5 assigns one
Old Airport Road field check to Part A. The extra two-junction Domlur
calibration packet is useful optional evidence, not a new B1-B5 completion
gate. Earlier diagnostic sections do not expand the locked project scope.
PPO ties/losses are valid project outcomes. Signal-timing enforcement does not
constitute a claim of collision-free vehicle behavior.

The completed multi-junction trace preserves the baseline outcomes and exports
actual collision-time yaw/dimensions, including vehicles outside the selected
trace roads. Three unresolved cases and source-node records are under
`experiments/results/calibration/`. The four cached OSM nodes have no control
tags, so actual right-of-way remains unverified. The evidence template requires
source references, observation dates, lane/turn geometry, verified control and
timed class-specific turning counts. It intentionally remains incomplete;
the validator never substitutes simulated values for measured evidence.

`build_part_b_acceptance.py` maps implementation and evaluation evidence to B1-B5
and produces a paired ambulance-cost table with recovery in minutes.
`run_final_part_b.py` provides a resumable 100-run comparison: ten traffic seeds,
two loads, three frozen PPO checkpoints and two deduplicated rule baselines,
using the same routes, 60-second warm-up, 700-second demand cutoff and up to
600 seconds of drain. It uses original Domlur geometry and mixed behavior,
without any experimental waiting or width modification. Failed physical
outcomes are retained; operational/accounting failures remain distinguishable.

The matching optional `libsumo==1.29.0` backend is pinned separately in
`requirements-fast.lock.txt`. On one archived diagnostic it exactly matched
the checked socket-backend outputs. Exact completed-trip delay now comes from
SUMO tripinfo (including final-step loss), and scheduled accounting includes
vehicles loaded before the first simulation step. The old pilot reports remain
preserved with their original metric limitations.

Final intervals average training seeds within each traffic seed before using
the ten paired differences; incomplete operational batches do not receive a
full ten-seed interval. Completed-delay statistics remain conditional where
trips are censored. New traffic seeds extend frozen-policy evidence on an area
already inspected diagnostically; they are not a new pristine unseen-area test.
The final Part B comparison does not complete the separate A1-A7 program.

### Completed common-protocol Part B matrix

**Historical code boundary:** the matrix below predates the brutal-test
hardening of action validation, input validation, full-yellow transitions and
single-green maximum enforcement. Its original hashes remain preserved;
`build_part_b_acceptance.py` now explicitly reports that its inputs differ
from the current workspace. It does not validate the newer source.

`experiments/results/final_part_b/12e85dc42846/summary.json` records all 100/100
planned runs with no operational, pairing or scheduled-accounting failures.
Frozen core inputs and checkpoints passed the end-of-run hash check; a resume
check found zero pending jobs. All ten traffic seeds and both loads are
represented for each baseline and all three PPO training seeds.

Every Domlur run recorded a collision; 78 were undrained and 67 recorded a
teleport. These are retained stress outcomes under A2, not successful
vehicle-safety validation. All four completion-effect intervals (two loads,
two rule baselines) include zero; the data do not establish a PPO completion
advantage. Delay intervals are explicitly conditional on arriving vehicles.
Training remains preliminary, and the area was previously inspected.

The acceptance report maps implementation evidence for all B1-B5 requirements
and lists 20 paired ambulance records across labeled cohorts. Seven ordinary
traffic-cost comparisons remain censored. Recovery is also reported in
minutes. Cohorts and controller schedules are not pooled into a superiority
claim. `part_b_acceptance.json` does not assert completion of Part A.

Rebuild the final statistics, ambulance cost table and scope report with:

```powershell
.\.venv\Scripts\python.exe rebuild_part_b_reports.py --require-final-complete
```

The four-area field/robustness/release requirements remain in Part A; optional
Domlur geometry measurements do not add a new Part B feature requirement.

### Brutal software and load campaign

`BRUTAL_TEST_REPORT.md` and `experiments/results/brutal_test_report.json`
contain the bounded stress campaign, load/resource tables and retained
failures. Five reproduced product defects were fixed, with regressions in
`test_adversarial_inputs.py`, `test_brutal_safety.py` and `test_recovery.py`.
The original failed smoke campaign remains separate from its repaired rerun.

Main campaign `7d5ab1606c26` attempted 216 workers: 214 returned results,
covering 328 episodes and 187,307 monitored ticks. The Trinity and Domlur
one-hour soaks exceeded their original 600-second concurrent wall budgets;
extended serial retries are separate evidence and do not erase these limits.
Domlur completed its extended retry in 975 seconds. Trinity also produced a
complete 3,600-second software-pass artifact, but the retry process exceeded
its 1,200-second budget (2,626 seconds observed) and returned timeout code -1.
Thus an all-passed performance verdict is explicitly withheld. An earlier
Trinity retry failed in the added live-progress observer on Windows file
replacement; that failed attempt is preserved separately from the corrected
observer run. No matching owned simulation worker remained after cleanup.
Supplemental campaign `9ab0e4fbce48` passed all 12 software checks for the
third frozen PPO checkpoint at 4Ã—/8Ã— demand and randomized rule requests.

The main campaign retained 127 collision episodes, 71 teleport episodes and
244 undrained episodes across heterogeneous categories. Software timing
checks passing does not imply successful vehicle safety or adequate traffic
capacity. At 8Ã— provisional demand, mean PPO completion within the finite
horizon was 33.3% (Old Airport Road), 22.1% (Trinity), 42.5% (Domlur), and
48.9% (Silk Board). Instrumented decision p95 is not inference-only latency.

Other evidence includes 120 lifecycle reset/close episodes, 18 ambulance
priority pairs (six ordinary-cost comparisons censored), fallback under
dropped/stale messages, a 6.3-million-sample in-memory message storm, and
177 seconds of blocked-clearance extension. Four identical jobs were 1.60Ã—
faster in a three-worker pool, with matching physical outcome signatures.
The owned-worker interruption check recovered a clean deterministic 30-cycle
restart; it does not resume an interrupted simulation state.

The final live libsumo engineering suite passed all 27 checks, including
50 unit tests. A separate 256-step PPO integration check passed finite
parameter, checkpoint roundtrip and shared evaluation checks. These are
compatibility checks, not training convergence or research superiority.

### Targeted follow-up and shared clearance snapshot

`TARGETED_TEST_REPORT.md` and `experiments/results/targeted_test_report.json`
supersede the earlier unit-test count for the current code. The follow-up
completed 52 diagnostic workers without software/process failures or
reproducibility mismatches. It reproduced 22 distinct nominal-demand collision
records: ten at signalized junctions, ten at unsignalized priority junctions,
and two on a normal road segment. Eight reduced-pair probes did not reproduce
the selected crashes. Collision mechanism remains unresolved; the reduced
probe results must not be treated as a successful safety fix.

All six nominal-demand cases that were undrained at 900 seconds cleared with
the extended drain. All six previously censored ambulance pairs also cleared
both treatments under the longer horizon, with original queue prefixes
matching exactly. Several pairs still recorded collisions. Intermediate
1.5Ã—, 3Ã— and 6Ã— demand tests cover four areas and two seeds; these are finite
batch/drain observations, not a calibrated steady-state capacity estimate.

Profiling identified repeated per-shell fleet scans. The environment now
builds one road-ID snapshot after each physical simulation step and shares it
with all shells, including priority calls. No snapshot survives a tick or
reset. Standalone controllers retain direct reads. Rear-clearance behavior is
covered by three new tests: all 53 unit tests and all 27 live engineering
checks pass. Twenty-two post-change scenarios exactly match the original
queue histories, per-vehicle losses, signal-change counts and ambulance trips.
The matched ABBA scan benchmark and noisy cProfile comparisons are reported
separately. Earlier campaigns remain tied to their pre-optimization source.

### Full-context collision continuation

`FULL_STATE_REPLAY_REPORT.md` records a follow-up on the Old Airport Road
316-second pair and Trinity 210-second pair. Four in-process controls (two
boundaries per pair) match original full trajectories within 1e-7 numeric
tolerance and reproduce the collisions. In all four variants that remove
currently active surrounding vehicles, a collision between the same pair
persists, sometimes at a different internal lane or duration. These are
diagnostic interventions, not a production safety correction.

SUMO file-state controls failed trajectory matching despite RNG capture,
17-digit precision and restored signal overrides. The documented omission of
lane-change and some car-following internal state prevents treating a state
file as a complete driver-process checkpoint. Failed controls remain archived.
The trusted method runs deterministically from time zero, then continues the
same simulator process with recorded external signal commands.

Both pairs occupied the same incoming lane at different lateral positions
before entering different internal paths. This is a candidate sublane/path
interaction; it does not prove a calibrated geometry or driving fix. Production
network, driving profile, signal timing and checkpoints remain unchanged in
this follow-up. All 57 unit tests pass, including four comparator regressions.

### Isolated lateral/path treatment checks

`LATERAL_PATH_TEST_REPORT.md` and `experiments/results/lateral_path_report.json`
record 96 diagnostic runs with no software/process or evidence-integrity
failures. All experiments are separate workers or copied scenarios; production
network, profile, checkpoints and controller source hashes remain unchanged.
All 63 unit tests pass, including treatment scope/restoration and path/bitset
checks. Passing software checks does not mean the treatments passed safety.

All 16 active late-boundary treatments retained the target collision; all
12 boundary controls/shams matched. Earlier local treatment on two seeds in
each area produced mixed outcomes. The Trinity sublane-preference candidate
regressed in additional seed/load comparisons and was rejected as a general
fix. Both signed 0.25-m internal-path offsets created a collision in a seed
that was previously clean and were also rejected.

A copied Old Airport Road request-table counterfactual adds the missing
straight/turn conflict relation and requires the turn to wait at entry. Adding
only the conflict relation did not remove the known collision. The combined
candidate reduced collision counts in five of six fresh-seed/load comparisons
and tied one, but fewer trips completed within 900 seconds in every pair.
Lower throughput can reduce collision opportunities. At normal demand, both
extended fresh-seed pairs fully drained; total ordinary extra loss was +221.26
seconds in one pair and -135.55 seconds in the other. The candidate remains
experimental and is not enabled in the production scenario. A source-pipeline
network correction and further safety/throughput validation would be needed.

### Enabled selective signal protection

The separate protected-turn plan, rather than the experimental request-table
edit, is now enabled for Wind Tunnel link 5. The selected turn never shares
green with the reproduced through movement. Its static 90-second cycle is
preserved; the live safety shell continues to enforce minimum/maximum green,
full yellow and protected all-red. Lane geometry, connections, foe tables,
vehicle profiles and checkpoints are unchanged.

All eight test cases had zero collision records at the targeted junction.
Eight runs using the default scenario exactly matched the tested copy's queue
histories, per-vehicle losses, accounting and signal changes. All 66 unit tests
and all 27 live engineering checks pass. The manifest declares the selected
movement, and `scenarios/build_corridor.py` applies the same generator on
future scenario builds.

This is an explicit safety/throughput tradeoff. Across four heavy-load tests,
900-second completion fell by roughly 0.3â€“17.6% against the original permissive
plan. Across four fully drained nominal tests, average extra loss was about
0.15â€“2.41 seconds per ordinary trip. Other junction collisions remain; the
frozen PPO has not been retrained for the additional protected phase.

The physics-step check found a real reset bug: 60 ticks were incorrectly
treated as 60 seconds. Reset now uses `ceil(60 / step_length)` ticks, retaining
the original default-step behavior. Half-second and 0.2-second resolution
trials did not universally eliminate collisions, so the default physics step
remains one second. Those trials predate activation of the protected plan.

### Subsequent hotspot, policy and ambulance review

`HOTSPOT_ROUND_REPORT.md` and `experiments/results/hotspot_round_report.json`
record 94 completed worker runs: hotspot captures/continuations, additional
signal-plan experiments, new seed/load validation, two three-seed training
pilots and paired ambulance checks. There were no worker or input-integrity
failures. This is software execution evidence, not collision-free traffic.

The remaining nominal Doddanekundi case and the high-count Yamlur stress case
were reproduced with four matching full-context continuation controls.
Additional protected turns reduced local conflicts, but the combined plan had
global collision and throughput regressions in new 1Ã—/2Ã—/4Ã—/8Ã— comparisons.
Those plans remain experimental. The accepted Wind Tunnel-only default is
unchanged; reported cohort counts are not real-road crash rates.

Three conventional fine-tuning seeds ran 1024 steps each and visited all
junctions. Only 6â€“12 starts per seed were actionable rule disagreements.
Three decision-focused pilots then ran 256 steps each: 211â€“216 starts were
actionable (82â€“84%). These focused visits occur at the one eligible ISRO
message-linked junction, use a different optimizer/discount objective and
consume more simulated time. They are not balanced multi-area retraining or
convergence evidence. All checkpoints passed numerical and reload checks.

Both training methods matched classical-baseline outcomes in the tested
cohorts. No learned-policy advantage is established and no checkpoint was
promoted. The original model files remain preserved.

Six paired ambulance integrations cover three constructed routes in the real
network with frozen and conventionally fine-tuned seed-11 policies. Both
models produced identical paired outcomes: priority reduced Wind Tunnel
duration from 129 to 110 seconds, Yamlur from 165 to 143 seconds, and left the
Doddanekundi duration at 93 seconds. All ambulance and ordinary trips cleared;
the six pairs recorded no collisions or teleports. Total extra ordinary loss
was 156.8 seconds (Wind Tunnel), 361.1 seconds (Yamlur), and zero (Doddanekundi).
These are small paired integration cohorts, not a general ambulance-benefit
or deployment-safety claim.
