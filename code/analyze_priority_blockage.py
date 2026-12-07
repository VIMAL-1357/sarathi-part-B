"""Separate requested priority from active green and clearance blockage."""
import argparse
from collections import Counter
import json
from pathlib import Path


def summarize(requests):
    counts = Counter()
    clearing = Counter()
    stopped_active = 0
    leader_links = Counter()
    for row in requests:
        if 'target_active' not in row:
            raise ValueError('Replay needs current shell diagnostics')
        state = 'target_active' if row['target_active'] else row['transition_stage'] or 'other_green'
        counts[state] += 1
        clearing.update(row.get('clearing_vehicle_ids', []))
        if row['target_active'] and row['vehicle_speed_mps'] < 0.1:
            stopped_active += 1
            leader = row.get('leader')
            if leader:
                for signal in leader['next_signals']:
                    if signal['tls'] == row['tls']:
                        leader_links[signal['link_index']] += 1
    return dict(request_samples=len(requests), state_samples=dict(counts),
                stopped_with_target_active_samples=stopped_active,
                stopped_active_leader_movement_samples=dict(leader_links),
                most_frequent_clearing_vehicles=clearing.most_common(10),
                interpretation='Per-step request samples; active green does not imply an unobstructed approach')


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('trace', type=Path)
    args = parser.parse_args()
    trace = json.loads(args.trace.read_text())
    if not trace['priority']:
        parser.error('Requires a priority-enabled replay')
    result = dict(source=str(args.trace), horizon_s=trace['horizon_s'],
                  routes_sha256=trace['routes_sha256'], **summarize(trace['metrics']['priority_requests']))
    out = args.trace.parent / (args.trace.stem + '_blockage.json')
    out.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
