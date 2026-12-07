"""Compare matched diagnostic replays without treating model ablations as fixes."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    folder = ROOT / 'experiments/results/ambulance_reverse_s203_d03'
    records = []
    for path in sorted(folder.glob('ambulance_trace_*.json')):
        data = json.loads(path.read_text())
        metrics = data['metrics']
        events = []
        for event in metrics['collision_details']:
            history = event['history']
            latest = history[-1]['vehicles'] if history else {}
            a, b = latest.get(event['collider']), latest.get(event['victim'])
            lateral_gap = None
            if a and b and a['lane'] == b['lane']:
                lateral_gap = abs(a['lateral_position'] - b['lateral_position']) - (a['width'] + b['width']) / 2
            events.append(dict(time_s=event['time_s'], lane=event['lane'],
                               collider=event['collider'], victim=event['victim'],
                               same_lane_axis_lateral_clearance_m=lateral_gap,
                               note='Axis projection only; vehicle yaw and longitudinal overlap are not evaluated'))
        records.append(dict(source=str(path), routes_sha256=data['routes_sha256'],
                            seed=data['seed'], horizon_s=data['horizon_s'],
                            classic_lanes=data.get('classic_lanes', False),
                            collisions=metrics['collisions'], teleports=metrics['teleports'], events=events))
    keys = {(r['routes_sha256'], r['seed'], r['horizon_s']) for r in records}
    if len(keys) > 1:
        raise ValueError('Replays are not matched on input, seed and horizon')
    report = dict(records=records, limitation='Truncated single-seed driving-model sensitivity, not a calibrated correction or safety validation')
    (ROOT / 'experiments/results/ambulance_trace_comparison.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
