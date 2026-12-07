"""Report documented unsafe junction-gap settings without altering research profiles."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
SOURCE = 'https://sumo.dlr.de/docs/Simulation/Safety.html'


def audit(vtypes):
    findings = []
    for vehicle in ET.parse(vtypes).getroot().findall('vType'):
        value = vehicle.get('jmTimegapMinor')
        if value is not None and float(value) < 1.:
            findings.append(dict(vehicle_type=vehicle.get('id'), parameter='jmTimegapMinor',
                                 value_s=float(value), documented_reference_s=1.))
    return dict(findings=findings, conservative_gap_check_passed=not findings,
                source=SOURCE, interpretation='Values below one second are documented intersection-collision risk factors; a clean audit would not establish calibrated or collision-free behavior')


def main():
    report = {area: audit(ROOT / 'scenarios' / area / 'vtypes.add.xml')
              for area in ('old_airport_road', 'trinity', 'domlur', 'silk_board', 'corridor4')}
    (ROOT / 'experiments/results/behavior_safety_audit.json').write_text(json.dumps(report, indent=2))
    for area, result in report.items():
        print(area, len(result['findings']), 'documented gap-risk settings')


if __name__ == '__main__':
    main()
