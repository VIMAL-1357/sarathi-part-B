"""Keep exploratory geometry/behavior results distinct from held-out evidence."""
import json
from pathlib import Path


def main():
    folder = Path(__file__).resolve().parent / 'experiments/results'
    records = []
    for name in ('domlur_drain_recheck','domlur_width_drain','domlur_gap_drain'):
        result = json.loads((folder / (name + '.json')).read_text())
        records.append(dict(experiment=name, **{k:result.get(k) for k in
            ('routes_sha256','seconds','completed','completed_delay_s','running','collision_events',
             'teleports','fully_drained','shell_clearance')},
             locations=[event['lane'] for event in result['collision_details']]))
        records[-1]['lane_collision_events'] = sum(not event['lane'].startswith(':') for event in result['collision_details'])
        records[-1]['junction_overlap_events'] = sum(event['lane'].startswith(':') for event in result['collision_details'])
    assert len({r['routes_sha256'] for r in records}) == 1
    assert len({r['seconds'] for r in records}) == 1
    output = dict(records=records,
        conclusions=['Width-transition correction improved this one diagnostic case but remains uncalibrated',
            'Larger minor-road gap introduced two lane collisions and worsened remaining vehicles, teleports and delay; reject as default',
            'Neither variant is adopted; original held-out results remain unchanged',
            'Post-evaluation experiments on Domlur are diagnostic tuning, not new unseen-area evidence'],
        required_evidence=['Road/lane width measurements or original OSM width/lane tags',
            'Connection geometry at remaining priority junctions',
            'Matched repetitions on independent traffic seeds before adopting a correction'])
    (folder / 'domlur_ablation_summary.json').write_text(json.dumps(output, indent=2))
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
