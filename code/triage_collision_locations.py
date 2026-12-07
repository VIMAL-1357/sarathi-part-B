"""Join recorded collision lanes to network junctions and width screening flags.

Counts are within each replay; variants are never pooled as independent trials.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from audit_network_transitions import audit

ROOT = Path(__file__).resolve().parent


def triage(net_path, events):
    root = ET.parse(net_path).getroot()
    junctions = {j.attrib['id']: j.attrib for j in root.findall('junction') if j.get('type') != 'internal'}
    internal_to_node = {lane: node for node, attrs in junctions.items()
                        for lane in attrs.get('intLanes', '').split()}
    lane_to_edge = {lane.attrib['id']: edge.attrib['id'] for edge in root.findall('edge')
                    for lane in edge.findall('lane')}
    widths = audit(net_path)['transitions']
    flagged = {r['junction'] for r in widths}
    counts = Counter()
    for event in events:
        lane = event['lane']
        # Internal sub-junctions may repeat intLanes; use physical nodes only.
        node = internal_to_node.get(lane)
        if node is None and lane.startswith(':'):
            matches = [j for j in junctions if lane.startswith(':' + j + '_')]
            node = max(matches, key=len) if matches else None
        counts[(node, lane, lane_to_edge.get(lane))] += 1
    rows = []
    for (node, lane, edge), count in counts.most_common():
        rows.append(dict(junction=node, lane=lane, edge=edge, events=count,
                         junction_type=junctions.get(node, {}).get('type'),
                         width_transition_at_same_junction=node in flagged if node else False,
                         classification='junction' if node else 'external_lane' if edge else 'unmapped',
                         action=('Inspect trajectory and connected-lane geometry; width flag is not causal proof'
                                 if node in flagged else 'Inspect trajectory, yielding and lane-changing interactions')))
    return rows


def main():
    results = ROOT / 'experiments/results'
    records = []
    for filename, scenario in [('domlur_drain_recheck', 'domlur'),
                               ('domlur_width_drain', 'domlur_width_experiment'),
                               ('domlur_gap_drain', 'domlur_gap_experiment')]:
        path = results / f'{filename}.json'
        result = json.loads(path.read_text())
        net = ROOT / 'scenarios' / scenario / 'corridor.net.xml'
        records.append(dict(experiment=filename, scenario=scenario,
                            result_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                            network_sha256=hashlib.sha256(net.read_bytes()).hexdigest(),
                            locations=triage(net, result['collision_details'])))
    report = dict(scope='Diagnostic replays of one traffic seed, not independent held-out trials',
                  records=records)
    (results / 'collision_location_triage.json').write_text(json.dumps(report, indent=2))
    for record in records:
        print(record['experiment'], [(r['lane'], r['events']) for r in record['locations']])


if __name__ == '__main__':
    main()
