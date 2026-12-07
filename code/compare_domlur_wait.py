"""Compare full-traffic wait-for-foes candidate with its one-second-gap baseline."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from compare_domlur_driving_models import compare
from triage_collision_locations import triage

ROOT = Path(__file__).resolve().parent


def main():
    folder = ROOT / 'experiments/results'
    before = json.loads((folder / 'domlur_gap1_classic_diagnostic.json').read_text())
    after = json.loads((folder / 'domlur_wait_classic_diagnostic.json').read_text())
    paths = [ROOT / 'scenarios' / area for area in ('domlur_gap1_experiment', 'domlur_wait_experiment')]
    if (paths[0] / 'corridor.net.xml').read_bytes() != (paths[1] / 'corridor.net.xml').read_bytes():
        raise ValueError('Geometry differs')
    types = [{v.get('id'): dict(v.attrib) for v in ET.parse(p / 'vtypes.add.xml').getroot().findall('vType')} for p in paths]
    if types[0].keys() != types[1].keys():
        raise ValueError('Vehicle IDs differ')
    for key in types[0]:
        a, b = types[0][key].copy(), types[1][key].copy()
        a.pop('jmAdvance', None)
        if b.pop('jmAdvance', None) != '0' or a != b:
            raise ValueError(f'Unexpected attribute changes for {key}')
    report = compare(before, after)
    report['advance_enabled'] = report.pop('baseline')
    report['wait_for_foes'] = report.pop('classic_lanes')
    report['target_junction_events_before'] = sum(e['lane'].startswith(':287912215_') for e in before['collision_details'])
    report['target_junction_events_after'] = sum(e['lane'].startswith(':287912215_') for e in after['collision_details'])
    report['remaining_locations'] = triage(paths[1] / 'corridor.net.xml', after['collision_details'])
    report['safety_validation_passed'] = after['fully_drained'] and after['collision_events'] == 0 and after['teleports'] == 0
    report['limitation'] = 'Single-seed full-traffic diagnostic after reduced-pair reproduction; no default change or calibration claim'
    (folder / 'domlur_wait_comparison.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
