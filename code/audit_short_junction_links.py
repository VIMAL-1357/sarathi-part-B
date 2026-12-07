"""Screen short roads joining unsignalized priority junctions; no geometry edits."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


def audit(path, vehicle_length_m=12.):
    if vehicle_length_m <= 0:
        raise ValueError('Vehicle length must be positive')
    root = ET.parse(path).getroot()
    junctions = {j.get('id'): j.get('type') for j in root.findall('junction')}
    priority = {'priority', 'priority_stop', 'right_before_left', 'allway_stop'}
    links = []
    for edge in root.findall('edge'):
        if edge.get('function') == 'internal':
            continue
        a, b = edge.get('from'), edge.get('to')
        lanes = edge.findall('lane')
        if a == b or junctions.get(a) not in priority or junctions.get(b) not in priority or not lanes:
            continue
        lengths = [float(lane.get('length')) for lane in lanes]
        if max(lengths) < vehicle_length_m:
            links.append(dict(edge=edge.get('id'), from_junction=a, to_junction=b,
                              lane_lengths_m=lengths, shortest_lane_m=min(lengths)))
    links.sort(key=lambda r: (r['shortest_lane_m'], r['edge']))
    return dict(network=str(path), network_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                screening_vehicle_length_m=vehicle_length_m, links=links,
                interpretation='Potential simultaneous occupation of adjacent junctions; not proof of collision causation or a justification to merge nodes')


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--vehicle-length', type=float, default=12.)
    args = parser.parse_args()
    report = {area: audit(ROOT / 'scenarios' / area / 'corridor.net.xml', args.vehicle_length)
              for area in ('old_airport_road', 'trinity', 'domlur', 'silk_board')}
    out = ROOT / 'experiments/results/short_junction_links.json'
    out.write_text(json.dumps(report, indent=2))
    for area, result in report.items():
        print(area, len(result['links']), 'short priority-junction links')


if __name__ == '__main__':
    main()
