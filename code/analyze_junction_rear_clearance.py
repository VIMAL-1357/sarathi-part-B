"""Find collision snapshots where a vehicle's rear has not cleared its outgoing start."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import sumolib

from triage_collision_locations import triage

ROOT = Path(__file__).resolve().parent


def rear_clearance(snapshot, junction, edges, lengths):
    if snapshot is None or edges.get(snapshot['road']) != junction:
        return None
    length = lengths.get(snapshot['type'])
    if length is None:
        return None
    return dict(vehicle_type=snapshot['type'], road=snapshot['road'],
                front_position_m=snapshot['position'], vehicle_length_m=length,
                rear_distance_past_outgoing_start_m=snapshot['position'] - length,
                rear_not_past_outgoing_start=snapshot['position'] < length)


def main():
    folder = ROOT / 'experiments/results'
    scenario = ROOT / 'scenarios/domlur'
    data = json.loads((folder / 'domlur_original_classic_diagnostic.json').read_text())
    net = ET.parse(scenario / 'corridor.net.xml').getroot()
    edges = {edge.get('id'): edge.get('from') for edge in net.findall('edge') if edge.get('function') != 'internal'}
    lengths = {v.get('id'): float(v.get('length')) for v in ET.parse(scenario / 'vtypes.add.xml').getroot().findall('vType')}
    locations = {row['lane']: row['junction'] for row in triage(scenario / 'corridor.net.xml', data['collision_details'])}
    records = []
    for event in data['collision_details']:
        junction = locations[event['lane']]
        history = event.get('history', [])
        if not junction or not history or history[-1]['time'] != event['time']:
            continue
        for vehicle, snapshot in history[-1]['vehicles'].items():
            finding = rear_clearance(snapshot, junction, edges, lengths)
            if finding:
                records.append(dict(time_s=event['time'], junction=junction, vehicle=vehicle, **finding))
    network = sumolib.net.readNet(str(scenario / 'corridor.net.xml'))
    node = network.getNode('287912215')
    entering = network.getEdge('-105318887').getConnections(network.getEdge('-133881870'))[0]
    exiting = network.getEdge('-1527722112').getConnections(network.getEdge('26284196'))[0]
    a, b = node.getLinkIndex(entering), node.getLinkIndex(exiting)
    conflict = dict(junction=node.getID(), entering_movement_index=a, exiting_movement_index=b,
                    declared_foes=node.areFoes(a, b), entering_yields_to_exiting=node.forbids(exiting, entering),
                    interpretation='Installed SUMO network declares this conflict and yielding relationship; a missing conflict flag is not supported as the cause')
    report = dict(records=records, conflict_declaration=conflict,
                  flagged_samples=sum(r['rear_not_past_outgoing_start'] for r in records),
                  limitation='Lane-position proxy on collision-time snapshots; does not establish exact body-polygon clearance or justify changing yielding parameters')
    (folder / 'domlur_rear_clearance_analysis.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
