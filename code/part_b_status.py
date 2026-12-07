"""Generate evidence-based implementation/validation status without percentages."""
import hashlib
import json
from pathlib import Path
import platform

ROOT = Path(__file__).resolve().parent


def read(name):
    path = ROOT / 'experiments/results' / name
    return json.loads(path.read_text()) if path.exists() else None


def main():
    stages = read('multi_area/training/progress.json') or []
    ambulance = read('ambulance_validation/summary.json') or []
    files = {}
    for name in ('src/saarathi/controllers.py','src/saarathi/env.py','src/saarathi/local_env.py','src/saarathi/messages.py',
                 'src/saarathi/emergency.py','src/saarathi/signal_plan.py','scenarios/build_corridor.py',
                 'scenarios/old_airport_road/corridor.yaml','scenarios/old_airport_road/corridor.net.xml',
                 'requirements-part-b.lock.txt'):
        files[name] = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
    result = dict(python=platform.python_version(), platform=platform.platform(), code_sha256=files,
        scope_note='Locked B1-B5 scope controls completion. A2 permits stress reporting; A5 is a Part A field check. Research limitations are not newly invented Part B deliverables.',
        implementation=dict(safety_shell=True, shared_local_selector=True, multi_edge_messages=True,
                            multi_area_pipeline=True, ambulance_priority=True, paired_ambulance_metrics=True),
        validation=dict(multi_area_stages=len(stages), expected_stages=117,
                        failed_stages=sum(r.get('status')=='failed' for r in stages),
                        ambulance_pairs=len(ambulance), expected_ambulance_pairs=8,
                        fully_drained_ambulance_pairs=read('ambulance_drain_validation/summary.json'),
                        recovery_sensitivity=read('ambulance_recovery_sensitivity.json'),
                        domlur_width_drain=read('domlur_width_drain.json'),
                        domlur_ablations=read('domlur_ablation_summary.json'),
                        collision_location_triage=read('collision_location_triage.json'),
                        reverse_ambulance=read('ambulance_reverse_s203_d03/results.json'),
                        ambulance_route_coverage=read('ambulance_route_coverage.json'),
                        ppo_ambulance=read('ppo_ambulance_summary.json'),
                        ambulance_trace_comparison=read('ambulance_trace_comparison.json'),
                        turning_priority_fix=read('ambulance_turn_s204_queue_clear/fix_comparison.json'),
                        priority_stress=[json.loads(p.read_text()) for p in sorted(
                            (ROOT / 'experiments/results/priority_stress').glob('*/summary.json'))],
                        network_transition_audit=read('network_transition_audit.json'),
                        short_junction_links=read('short_junction_links.json'),
                        domlur_driving_models=read('domlur_driving_model_comparison.json'),
                        domlur_rear_clearance=read('domlur_rear_clearance_analysis.json'),
                        behavior_safety_audit=read('behavior_safety_audit.json'),
                        domlur_gap1=read('domlur_gap1_comparison.json'),
                        junction_probes=read('junction_probe_summary.json'),
                        wait_for_foes=read('domlur_wait_comparison.json'),
                        localized_wait=read('domlur_local_wait_comparison.json'),
                        calibration_packet=read('calibration/packet.json'),
                        remaining_collision_cases=read('calibration/collision_cases.json'),
                        backend_parity=read('backend_parity.json'),
                        locked_scope_acceptance=read('part_b_acceptance.json'),
                        brutal_testing=[dict(path=str(p), summary=json.loads(p.read_text())) for p in sorted(
                            (ROOT / 'experiments/results/brutal_part_b').glob('*/summary.json'))],
                        brutal_testing_combined=read('brutal_test_report.json'),
                        targeted_testing=read('targeted_test_report.json'),
                        full_context_replay=read('full_state_replay_report.json'),
                        lateral_path_diagnostics=read('lateral_path_report.json'),
                        enabled_selective_protection=read('selective_protection_report.json'),
                        hotspot_followup=read('hotspot_round_report.json'),
                        final_protocol=[json.loads(p.read_text()) for p in sorted(
                            (ROOT / 'experiments/results/final_part_b').glob('*/summary.json'))],
                        domlur_gap_repetitions=[json.loads(p.read_text()) for p in sorted(
                            (ROOT / 'experiments/results/domlur_gap_validation').glob('*/summary.json'))],
                        domlur_osm_source_audit=read('osm_source_audit/domlur/audit.json'),
                        ambulance_drained_pair=read('ambulance_drained_s201_d06/results.json')),
        unresolved=['Held-out collisions and teleports: collision-free operation not established',
                    'Active real-road profiles have a documented subsecond junction-gap risk; the one-second candidate failed across seeds',
                    'Lane-width ablation is not a field-calibrated correction and remains separate',
                    'PPO has not demonstrated added value over message-aware max-pressure',
                    'Historical fixed-horizon comparisons remain censored; drain revalidation is partial',
                    'Recovery sensitivity is measured; outcome depends strongly on the chosen stability criterion',
                    'No real-world deployment or operational safety claim'])
    out = ROOT / 'experiments/results/part_b_status.json'
    out.write_text(json.dumps(result, indent=2))
    print('Implementation modules present:', ', '.join(result['implementation']))
    print('Multi-area stages',len(stages),'/117; ambulance pairs',len(ambulance),'/8')
    for issue in result['unresolved']:
        print('OPEN:',issue)


if __name__ == '__main__':
    main()
