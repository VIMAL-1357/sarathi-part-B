"""Export recorded simulator poses for unresolved junctions, with trace integrity checks."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from build_calibration_packet import MEMBERS
from collision_geometry import body_rectangle, overlap
from compare_domlur_driving_models import compare
from triage_collision_locations import triage

ROOT = Path(__file__).resolve().parent


def main():
    results = ROOT / 'experiments/results'
    source = results / 'domlur_remaining_junction_trace_complete.json'
    data = json.loads(source.read_text())
    baseline = json.loads((results / 'domlur_gap1_classic_diagnostic.json').read_text())
    compare(baseline, data)
    for key in ('completed', 'running', 'collision_events', 'teleports', 'fully_drained'):
        if baseline[key] != data[key]:
            raise ValueError(f'Trace replay changed {key}')
    net = ROOT / 'scenarios/domlur/corridor.net.xml'
    locations = {r['lane']: r['junction'] for r in triage(net, data['collision_details'])}
    nodes = [j.get('id') for j in ET.parse(net).getroot().findall('junction') if j.get('type') != 'internal']
    folder = results / 'calibration/cases'
    folder.mkdir(parents=True, exist_ok=True)
    records = []
    for event in data['collision_details']:
        node = locations[event['lane']]
        if node not in MEMBERS:
            continue
        poses = event['collision_poses']
        if set(poses) != {event['collider'], event['victim']}:
            raise ValueError('Collision-time pose is missing; do not infer body geometry')
        polygons = [body_rectangle(poses[v]) for v in (event['collider'], event['victim'])]
        front_nodes = {}
        for vehicle, pose in poses.items():
            matches = [n for n in nodes if pose['road'].startswith(':' + n + '_')]
            front_nodes[vehicle] = max(matches, key=len) if matches else None
        name = f"t{int(event['time'])}"
        out = folder / name
        out.mkdir(exist_ok=True)
        collision = dict(time_s=event['time'], lane=event['lane'], collider=event['collider'], victim=event['victim'],
                         history=[dict(time_s=event['time'], vehicles=poses)])
        (out / 'case.json').write_text(json.dumps(dict(events=[collision]), indent=2))
        records.append(dict(case_file=str(out / 'case.json'), junction=node, time_s=event['time'],
                            **overlap(*polygons), front_internal_junctions=front_nodes,
                            involves_adjacent_junction_front=any(n and n != node for n in front_nodes.values()),
                            complete_current_poses=True))
    report = dict(source=str(source), trace_preserved_baseline_outcomes=True, cases=records,
                  limitation='Simulator poses and rectangle approximation support diagnosis; they do not replace measured lane geometry or calibrated behavior')
    (results / 'calibration/collision_cases.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
