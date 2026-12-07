"""Compare diagnostics on original Domlur geometry, distinct from width tuning."""
import json
from pathlib import Path
from triage_collision_locations import triage

ROOT = Path(__file__).resolve().parent


def compare(before, after):
    for key in ('routes_sha256', 'eval_seed', 'seconds', 'seed', 'demand'):
        if before[key] != after[key]:
            raise ValueError(f'Mismatched {key}; cannot compare replays')
    keys = ('seconds', 'completed', 'completed_delay_s', 'running', 'insertion_backlog',
            'collision_events', 'teleports', 'emergency_stops', 'fully_drained')
    return dict(baseline={k: before.get(k) for k in keys},
                classic_lanes={k: after.get(k) for k in keys},
                routes_sha256=before['routes_sha256'],
                limitation='Post-evaluation single-seed driving-model sensitivity on original geometry; not a calibrated correction or new unseen-area evidence')


def main():
    folder = ROOT / 'experiments/results'
    before = json.loads((folder / 'domlur_drain_recheck.json').read_text())
    after = json.loads((folder / 'domlur_original_classic_diagnostic.json').read_text())
    report = compare(before, after)
    report['remaining_collision_locations'] = triage(ROOT / 'scenarios/domlur/corridor.net.xml', after['collision_details'])
    (folder / 'domlur_driving_model_comparison.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
