"""Compare the one-second gap candidate against the matched classic-lane replay."""
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from compare_domlur_driving_models import compare
from triage_collision_locations import triage

ROOT = Path(__file__).resolve().parent


def main():
    results = ROOT / 'experiments/results'
    before = json.loads((results / 'domlur_original_classic_diagnostic.json').read_text())
    after = json.loads((results / 'domlur_gap1_classic_diagnostic.json').read_text())
    paths = [ROOT / 'scenarios' / area / 'corridor.net.xml' for area in ('domlur', 'domlur_gap1_experiment')]
    if paths[0].read_bytes() != paths[1].read_bytes():
        raise ValueError('Geometry differs; this is not a one-factor comparison')
    if not before.get('classic_lanes') or not after.get('classic_lanes'):
        raise ValueError('Both diagnostic runs must use the same classic lane model')
    types = [{v.get('id'): dict(v.attrib) for v in ET.parse(path.parent / 'vtypes.add.xml').getroot().findall('vType')}
             for path in paths]
    if types[0].keys() != types[1].keys():
        raise ValueError('Vehicle type IDs changed')
    for key in types[0]:
        a, b = types[0][key].copy(), types[1][key].copy()
        a.pop('jmTimegapMinor', None)
        b.pop('jmTimegapMinor', None)
        if a != b:
            raise ValueError(f'Other vehicle attributes changed for {key}')
    report = compare(before, after)
    report['gap_0_5_s'] = report.pop('baseline')
    report['gap_1_s'] = report.pop('classic_lanes')
    report['network_sha256'] = hashlib.sha256(paths[0].read_bytes()).hexdigest()
    report['remaining_locations'] = triage(paths[1], after['collision_details'])
    report['safety_validation_passed'] = after['fully_drained'] and after['collision_events'] == 0 and after['teleports'] == 0
    report['source'] = 'https://sumo.dlr.de/docs/Simulation/Safety.html'
    report['limitation'] = 'One-factor documented-default gap experiment; diagnostic, not field calibration or unseen-area evidence'
    (results / 'domlur_gap1_comparison.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
