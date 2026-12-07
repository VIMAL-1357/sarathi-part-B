"""Inventory abrupt connected-lane widths without changing calibrated geometry."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


def audit(path, ratio_threshold=1.5):
    if ratio_threshold <= 1:
        raise ValueError('ratio threshold must exceed one')
    root = ET.parse(path).getroot()
    edges = {e.attrib['id']: e for e in root.findall('edge') if e.get('function') != 'internal'}
    rows = []
    for connection in root.findall('connection'):
        incoming, outgoing = connection.get('from'), connection.get('to')
        if incoming not in edges or outgoing not in edges:
            continue
        before = edges[incoming].findall('lane')[int(connection.attrib['fromLane'])]
        after = edges[outgoing].findall('lane')[int(connection.attrib['toLane'])]
        w1, w2 = float(before.get('width', '3.2')), float(after.get('width', '3.2'))
        if min(w1, w2) <= 0:
            raise ValueError(f'Nonpositive width at {incoming} -> {outgoing}')
        ratio = max(w1, w2) / min(w1, w2)
        if ratio < ratio_threshold:
            continue
        rows.append(dict(from_lane=before.attrib['id'], to_lane=after.attrib['id'],
                         from_width_m=w1, to_width_m=w2, ratio=round(ratio, 4),
                         narrowing=w1 > w2, junction=edges[incoming].get('to'),
                         traffic_light=connection.get('tl'), via=connection.get('via')))
    rows.sort(key=lambda row: (-row['ratio'], row['from_lane'], row['to_lane']))
    return dict(network=str(path), network_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                ratio_threshold=ratio_threshold, flagged_connections=len(rows), transitions=rows,
                interpretation='Screening flags only; source tags and physical measurements are required before correction.')


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--scenarios', nargs='+', default=['old_airport_road', 'trinity', 'domlur', 'silk_board'])
    parser.add_argument('--ratio', type=float, default=1.5)
    args = parser.parse_args()
    results = {name: audit(ROOT / 'scenarios' / name / 'corridor.net.xml', args.ratio)
               for name in args.scenarios}
    out = ROOT / 'experiments/results/network_transition_audit.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2))
    for name, result in results.items():
        print(name, result['flagged_connections'], 'width-transition flags')


if __name__ == '__main__':
    main()
