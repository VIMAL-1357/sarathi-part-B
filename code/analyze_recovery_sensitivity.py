"""Recompute recovery from saved paired queues; no rerunning or policy tuning."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from saarathi.recovery import queue_recovery

ROOT = Path(__file__).resolve().parent / 'experiments/results'


def recovery(off, on, tolerance, stable_s, horizon=600):
    ambulance = on['ambulance']
    if not ambulance or float(ambulance['arrival']) < 0:
        return None
    return queue_recovery(off['metrics']['queue_series'], on['metrics']['queue_series'],
        float(ambulance['arrival']), horizon, stable_s=stable_s, relative_tolerance=tolerance,
        reference_drained=off['metrics']['unfinished_vehicles']==0,
        treatment_drained=on['metrics']['unfinished_vehicles']==0)


def main():
    sources = list((ROOT / 'ambulance_validation').glob('*/results.json'))
    sources += list(ROOT.glob('ambulance_drained*/results.json'))
    sources += list((ROOT / 'ambulance_drain_validation').glob('*/results.json'))
    rows = []
    for path in sources:
        data = json.loads(path.read_text())
        off, on = data['runs']
        measurements = []
        for tolerance in (0., .1, .2):
            for duration in (15,30,60):
                value = recovery(off, on, tolerance, duration, data.get('max_seconds',600))
                measurements.append(dict(relative_tolerance=tolerance, absolute_tolerance_pcu=1.,
                    stable_seconds=duration, recovery_s=value, censored=value is None))
        rows.append(dict(source=str(path.relative_to(ROOT)), measurements=measurements))
    (ROOT / 'ambulance_recovery_sensitivity.json').write_text(json.dumps(rows, indent=2))
    print('CASES',len(rows))
    for row in rows:
        print(row['source'], [m['recovery_s'] for m in row['measurements']])


if __name__ == '__main__':
    main()
