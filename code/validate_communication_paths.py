"""Validate multi-edge communication paths against SUMO vehicle connectivity."""
import json
from pathlib import Path
import argparse
import sumolib
import yaml


def validate(manifest):
    data = yaml.safe_load(manifest.read_text())
    net = sumolib.net.readNet(str(manifest.parent / 'corridor.net.xml'))
    tls = {t.getID(): t for t in net.getTrafficLights()}
    results = []
    for link in data['network'].get('communication_paths', []):
        source, destination = tls[link['from']], tls[link['to']]
        edges = [net.getEdge(e) for e in link['edges']]
        if not edges:
            raise ValueError('Communication path cannot be empty')
        source_nodes = {c[0].getEdge().getToNode().getID() for c in source.getConnections()}
        destination_nodes = {c[0].getEdge().getToNode().getID() for c in destination.getConnections()}
        if (edges[0].getFromNode().getID() not in source_nodes
                or edges[-1].getToNode().getID() not in destination_nodes):
            raise ValueError('Path endpoints do not match controlled signal nodes')
        if link['from_node'] not in source_nodes or link['to_node'] not in destination_nodes:
            raise ValueError('Explicit node mapping does not match signal connections')
        for first, second in zip(edges, edges[1:]):
            if second not in first.getOutgoing():
                raise ValueError(f'Disconnected path: {first.getID()} -> {second.getID()}')
        for vehicle_class in ('passenger', 'motorcycle', 'bus'):
            if not all(e.allows(vehicle_class) for e in edges):
                raise ValueError(f'Path disallows {vehicle_class}')
            for first, second in zip(edges, edges[1:]):
                if not any(c.getFromLane().allows(vehicle_class) and c.getToLane().allows(vehicle_class)
                           for c in first.getOutgoing()[second]):
                    raise ValueError(f'No {vehicle_class} lane connection')
        results.append(dict(source=link['from'], destination=link['to'],
                            edges=len(edges), distance_m=sum(e.getLength() for e in edges),
                            free_flow_s=sum(e.getLength() / e.getSpeed() for e in edges)))
    return results


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('manifest', type=Path)
    args = ap.parse_args()
    print(json.dumps(validate(args.manifest), indent=2))
