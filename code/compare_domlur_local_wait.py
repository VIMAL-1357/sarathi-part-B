"""Matched local waiting versus sham control, with the untouched baseline retained."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from compare_domlur_driving_models import compare
from triage_collision_locations import triage

ROOT = Path(__file__).resolve().parent


def main():
    folder = ROOT / 'experiments/results'
    before = json.loads((folder / 'domlur_local_sham_diagnostic.json').read_text())
    after = json.loads((folder / 'domlur_local_wait_diagnostic.json').read_text())
    paths = [ROOT / 'scenarios' / name for name in ('domlur_sham_experiment', 'domlur_local_wait_experiment')]
    if (paths[0] / 'corridor.net.xml').read_bytes() != (paths[1] / 'corridor.net.xml').read_bytes():
        raise ValueError('Geometry differs')
    types = [{v.get('id'): dict(v.attrib) for v in ET.parse(p / 'vtypes.add.xml').getroot().findall('vType')} for p in paths]
    if types[0].keys() != types[1].keys():
        raise ValueError('Vehicle types differ')
    for key in types[0]:
        a, b = types[0][key].copy(), types[1][key].copy()
        if key.endswith('@local_wait'):
            if a.pop('jmAdvance') != '1' or b.pop('jmAdvance') != '0':
                raise ValueError('Unexpected waiting values')
        if a != b:
            raise ValueError(f'Other type attributes differ for {key}')
    if before['local_wait_node'] != after['local_wait_node'] or not before['local_wait_diagnostic']['applied'] or not after['local_wait_diagnostic']['applied']:
        raise ValueError('Both arms must apply the same local type-swap mechanism')
    report = compare(before, after)
    report['sham_type_swap'] = report.pop('baseline')
    report['localized_wait'] = report.pop('classic_lanes')
    report['swap_counts'] = [before['local_wait_diagnostic'], after['local_wait_diagnostic']]
    report['target_junction_events'] = [sum(e['lane'].startswith(':287912215_') for e in r['collision_details']) for r in (before, after)]
    report['remaining_locations'] = triage(paths[1] / 'corridor.net.xml', after['collision_details'])
    baseline = json.loads((folder / 'domlur_gap1_classic_diagnostic.json').read_text())
    report['untouched_baseline'] = compare(baseline, before)['baseline']
    report['safety_validation_passed'] = after['fully_drained'] and after['collision_events'] == 0 and after['teleports'] == 0
    report['limitation'] = 'Diagnostic driver manipulation on one simulator seed; not a deployable signal-control capability or calibrated correction'
    (folder / 'domlur_local_wait_comparison.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
