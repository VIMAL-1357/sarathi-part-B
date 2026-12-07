"""Paired exploratory statistics and topology-based collision classification."""
import json
from pathlib import Path
import statistics as st
import xml.etree.ElementTree as ET
from collections import Counter
import sumolib


def main():
    root = Path(__file__).resolve().parent
    folder = root / 'experiments/results/old_airport_road/paired_evaluation'
    rows = json.loads((folder / 'results.json').read_text())
    net_path = root / 'scenarios/old_airport_road/corridor.net.xml'
    net = sumolib.net.readNet(str(net_path))
    xml = ET.parse(net_path).getroot()
    nodes = {n.get('id'): n.get('type') for n in xml.findall('junction') if not n.get('id').startswith(':')}
    node_tls = {}
    for tls in net.getTrafficLights():
        for incoming, outgoing, index in tls.getConnections():
            node_tls[incoming.getEdge().getToNode().getID()] = tls.getID()
    summaries = []
    for demand in (0.6, 1.0):
        by = {(r['seed'], r['controller']): r for r in rows if r.get('demand') == demand and r['status'] == 'ok'}
        result = {'demand': demand, 'direction': 'message-aware minus local', 'metrics': {}}
        for metric in ('completed_trips', 'delay_s', 'insertion_backlog', 'running_vehicles', 'junction_collisions'):
            differences = [by[(seed, 'message_maxp')][metric] - by[(seed, 'maxp')][metric]
                           for seed in range(101, 106) if (seed, 'maxp') in by and (seed, 'message_maxp') in by]
            mean = st.mean(differences)
            half_width = 2.776 * st.stdev(differences) / len(differences)**0.5 if len(differences) == 5 else None
            result['metrics'][metric] = dict(pairs=len(differences), differences=differences,
                mean_difference=mean, exploratory_95_t_interval=[mean-half_width, mean+half_width] if half_width is not None else None)
        summaries.append(result)
    events = []
    for row in rows:
        for event in row.get('collision_details', []):
            lane = event['lane']
            matches = [node for node in nodes if lane.startswith(':' + node + '_')]
            node = max(matches, key=len) if matches else None
            tls = node_tls.get(node)
            permissions = {}
            if tls:
                state = event['signals'].get(tls, '')
                for vehicle, snapshot in event.get('vehicle_edges', {}).items():
                    route = snapshot['route']
                    pairs = set(zip(route, route[1:]))
                    candidates = []
                    for incoming, outgoing, index in net.getTLS(tls).getConnections():
                        movement = (incoming.getEdge().getID(), outgoing.getEdge().getID())
                        if movement in pairs:
                            candidates.append(dict(incoming=movement[0], outgoing=movement[1],
                                                   link_index=index, permission=state[index]))
                    permissions[vehicle] = candidates
            events.append(dict(controller=row['controller'], seed=row['seed'], demand=row['demand'],
                time=event['time_s'], lane=lane, node=node, node_type=nodes.get(node),
                controlled_signal=tls, signal_state=event['signals'].get(tls),
                vehicles=(event['collider'], event['victim']), permission_candidates=permissions))
    output = dict(limitations=['700-second pilot, no demand cutoff/drain protocol',
        'Five paired seeds per demand; intervals exploratory and uncorrected for multiple comparisons',
        'delay_s includes time loss truncated at simulation end for unfinished vehicles',
        'Collision topology classification does not establish the cause'],
        paired=summaries, collision_locations=dict(Counter(e['node'] for e in events)),
        controlled_events=sum(e['controlled_signal'] is not None for e in events),
        other_events=sum(e['controlled_signal'] is None for e in events), collision_events=events)
    (folder / 'analysis.json').write_text(json.dumps(output, indent=2))
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
