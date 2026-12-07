"""Repeatable Part B engineering checks, distinct from research acceptance.

Use --live to additionally start SUMO in all four areas. No network downloads.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out = ROOT / 'experiments/results/engineering_checks' / stamp
    out.mkdir(parents=True)
    commands = [('unit_tests', ['-m', 'unittest', 'discover', '-s', 'tests']),
                ('area_preflight', ['validate_training_areas.py'] + (['--live'] if args.live else [])),
                ('width_transitions', ['audit_network_transitions.py']),
                ('short_junction_links', ['audit_short_junction_links.py']),
                ('behavior_safety_audit', ['audit_behavior_safety.py']),
                ('osm_sources', ['audit_osm_widths.py'])]
    for area in ('old_airport_road', 'trinity', 'domlur', 'silk_board'):
        commands.append((f'paths_{area}', ['validate_communication_paths.py',
                                          f'scenarios/{area}/corridor.yaml']))
    commands.append(('collision_triage', ['triage_collision_locations.py']))
    commands.append(('domlur_driving_models', ['compare_domlur_driving_models.py']))
    commands.append(('domlur_rear_clearance', ['analyze_junction_rear_clearance.py']))
    commands.append(('domlur_gap1', ['compare_domlur_gap1.py']))
    commands.append(('domlur_wait', ['compare_domlur_wait.py']))
    commands.append(('domlur_local_wait', ['compare_domlur_local_wait.py']))
    commands.append(('junction_probes', ['summarize_junction_probes.py']))
    commands.append(('ambulance_route_coverage', ['summarize_ambulance_routes.py']))
    commands.append(('ambulance_traces', ['summarize_ambulance_traces.py']))
    commands.append(('ppo_ambulance', ['summarize_ppo_ambulance.py']))
    commands.append(('calibration_packet', ['build_calibration_packet.py']))
    commands.append(('remaining_collision_cases', ['export_remaining_collision_cases.py']))
    commands.append(('locked_scope_acceptance', ['build_part_b_acceptance.py']))
    commands.append(('status', ['part_b_status.py']))
    if args.live:
        probe_index = next(i for i, (name, _) in enumerate(commands) if name == 'junction_probes')
        commands.insert(probe_index, ('reduced_junction_probe', ['reproduce_junction_pair.py', '--no-advance', '--require-no-collisions']))
        commands.insert(probe_index + 1, ('localized_wait_probe', ['reproduce_junction_pair.py', '--local-mode', 'wait', '--require-no-collisions']))
        commands.insert(probe_index + 2, ('localized_sham_control', ['reproduce_junction_pair.py', '--local-mode', 'sham', '--require-collision']))
    report = dict(started_utc=stamp, live=args.live, checks=[],
                  requested_backend='libsumo' if os.environ.get('LIBSUMO_AS_TRACI') else 'socket',
                  interpretation='Passing engineering checks does not establish collision-free operation or PPO benefit.')
    for name, command in commands:
        try:
            run = subprocess.run([sys.executable, *command], cwd=ROOT, capture_output=True,
                                 encoding='utf-8', errors='replace', timeout=300)
            code, log = run.returncode, run.stdout + run.stderr
        except subprocess.TimeoutExpired as error:
            code, log = -1, f'Check exceeded 300 seconds: {error}'
        (out / f'{name}.log').write_text(log, encoding='utf-8')
        report['checks'].append(dict(name=name, exit_code=code, passed=code == 0))
        report['passed'] = all(check['passed'] for check in report['checks'])
        (out / 'report.json').write_text(json.dumps(report, indent=2))
        print(name, 'PASS' if code == 0 else 'FAIL', flush=True)
    print('Report:', out / 'report.json')
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
