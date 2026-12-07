"""Summarize route coverage and safety independently of ambulance time savings."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def assess(result):
    rows = result['runs']
    clean = all(r['metrics']['collisions'] == 0 and r['metrics'].get('junction_collisions', 0) == 0
                and r['metrics']['teleports'] == 0 for r in rows)
    drained = all(r['metrics']['unfinished_vehicles'] == 0 and r['regular_unfinished'] == 0 for r in rows)
    paired = set(rows[0]['regular_loss']) == set(rows[1]['regular_loss'])
    arrived = all(r['ambulance'] is not None and float(r['ambulance']['arrival']) >= 0 for r in rows)
    return dict(safety_clean=clean, fully_drained=drained, regular_populations_match=paired,
                ambulance_arrived_both=arrived, acceptance_passed=clean and drained and paired and arrived)


def main():
    folder = ROOT / 'experiments/results'
    records = []
    paths = sorted(set(folder.glob('ambulance_reverse_*/results.json')) |
                   set(folder.glob('ambulance_turn_*/results.json')) |
                   set(folder.glob('priority_stress/*/*/results.json')))
    for path in paths:
        result = json.loads(path.read_text())
        records.append(dict(source=str(path), route=result['ambulance_route_edges'],
                            seed=result['seed'], demand=result['demand'], **assess(result),
                            ambulance_time_off_s=result['ambulance_time_off_s'],
                            ambulance_time_on_s=result['ambulance_time_on_s'],
                            regular_extra_time_loss_s=result['extra_time_loss_s'],
                            regular_common_trips=result['regular_common_trips'],
                            recovery_s=result['recovery_s'], recovery_censored=result['recovery_censored'],
                            collisions=[r['metrics']['collisions'] for r in result['runs']],
                            junction_collisions=[r['metrics'].get('junction_collisions', 0) for r in result['runs']],
                            teleports=[r['metrics']['teleports'] for r in result['runs']]))
    report = dict(records=records, interpretation='Single-seed diagnostic route checks; benefit and safety are separate outcomes')
    (folder / 'ambulance_route_coverage.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
