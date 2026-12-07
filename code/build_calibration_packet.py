"""Build an evidence request packet for the two unresolved collision locations."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import yaml

from calibration_evidence import validate

ROOT = Path(__file__).resolve().parent
MEMBERS = {'cluster_1282881320_287912297': ['1282881320', '287912297'],
           'cluster_13392488509_347261831': ['13392488509', '347261831']}


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--evidence', type=Path, help='Measured evidence JSON; never modified')
    args = parser.parse_args()
    folder = ROOT / 'experiments/results/calibration'
    folder.mkdir(exist_ok=True)
    source = ROOT / 'experiments/results/osm_remaining_junction_nodes.xml'
    osm = {node.get('id'): dict(id=node.get('id'), version=node.get('version'),
            timestamp=node.get('timestamp'), lat=node.get('lat'), lon=node.get('lon'),
            tags={tag.get('k'): tag.get('v') for tag in node.findall('tag')})
           for node in ET.parse(source).getroot().findall('node')}
    network = ROOT / 'scenarios/domlur/corridor.net.xml'
    net = ET.parse(network).getroot()
    edges = {edge.get('id'): edge for edge in net.findall('edge')}
    classes = list(yaml.safe_load((network.parent / 'corridor.yaml').read_text())['vehicles'])
    template, sites = [], []
    for junction, members in MEMBERS.items():
        incoming = [edge for edge in edges.values() if edge.get('to') == junction]
        incoming_ids = {edge.get('id') for edge in incoming}
        connections = [dict(c.attrib) for c in net.findall('connection') if c.get('from') in incoming_ids]
        movements = sorted({(c['from'], c['to']) for c in connections})
        node = next(j for j in net.findall('junction') if j.get('id') == junction)
        sites.append(dict(junction_id=junction, network_type=node.get('type'),
                          network_position_m=[float(node.get('x')), float(node.get('y'))],
                          source_nodes=[osm[n] for n in members],
                          source_control_status=('Cached nodes contain a control hint requiring review' if any(
                              osm[n]['tags'].get('highway') in ('traffic_signals', 'stop', 'give_way')
                              or osm[n]['tags'].get('crossing') == 'traffic_signals' for n in members)
                              else 'No control tags in cached nodes; actual control remains unverified'),
                          incoming=[dict(edge_id=e.get('id'), street_name=e.get('name'),
                              network_lane_widths_m=[float(l.get('width', '3.2')) for l in e.findall('lane')],
                              network_lane_lengths_m=[float(l.get('length')) for l in e.findall('lane')]) for e in incoming],
                          connections=connections,
                          required_evidence=['Measured lane geometry and turning paths',
                                             'Verified right-of-way or signal/stop plan',
                                             'Timed turning counts by vehicle class']))
        template.append(dict(junction_id=junction,
            geometry=dict(source_reference=None, observed_at=None, turning_path_reference=None,
                          approaches=[dict(edge_id=e, lane_widths_m=[]) for e in sorted(incoming_ids)]),
            control=dict(source_reference=None, observed_at=None, type=None, signal_plan_reference=None, right_of_way_description=None),
            traffic=dict(source_reference=None, observed_at=None, interval_s=None,
                         turning_counts=[dict(from_edge=a, to_edge=b, counts_by_class={c: None for c in classes}) for a,b in movements])))
    template_path = folder / 'evidence_template.json'
    if not template_path.exists():
        template_path.write_text(json.dumps(template, indent=2))
    evidence_path = args.evidence or template_path
    evidence = json.loads(evidence_path.read_text())
    if len({r['junction_id'] for r in evidence}) != len(evidence):
        raise ValueError('Duplicate evidence junction IDs')
    evidence_map = {r['junction_id']: r for r in evidence}
    for site in sites:
        movements = {(c['from'], c['to']) for c in site['connections']}
        site['evidence_errors'] = validate(evidence_map.get(site['junction_id'], {}),
            {e['edge_id'] for e in site['incoming']}, movements, classes)
        site['evidence_complete'] = not site['evidence_errors']
    report = dict(network_sha256=hashlib.sha256(network.read_bytes()).hexdigest(),
                  osm_source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  evidence_file=str(evidence_path), sites=sites,
                  ready_for_calibration=all(site['evidence_complete'] for site in sites),
                  limitation='Completeness checks do not verify measurement truth or establish model validity; OSM tag absence is not proof of uncontrolled traffic')
    (folder / 'packet.json').write_text(json.dumps(report, indent=2))
    for site in sites:
        print(site['junction_id'], 'evidence complete:', site['evidence_complete'], 'missing/invalid:', len(site['evidence_errors']))
    print('Packet:', folder / 'packet.json')


if __name__ == '__main__':
    main()
