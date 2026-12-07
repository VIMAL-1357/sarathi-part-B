"""Keep reduced collision probes distinct by initialization time and parameters."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    records = []
    for path in sorted((ROOT / 'experiments/results/junction_pair').glob('*/summary.json')):
        data = json.loads(path.read_text())
        records.append(dict(source=str(path), initialization_source_time_s=data['source_snapshot']['time'],
                            network_sha256=data['network_sha256'],
                            cases=[dict(gap_s=r['gap_s'], no_advance=r.get('no_advance', False),
                                        local_mode=r.get('local_mode'),
                                        collision_events=r['collision_events']) for r in data['results']]))
    report = dict(records=records, limitation='Reduced probes with imposed initial speed and sampled type factors; different lead times are not independent validation trials')
    (ROOT / 'experiments/results/junction_probe_summary.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
